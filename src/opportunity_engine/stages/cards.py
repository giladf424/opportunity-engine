"""Card stage: merges the evidence of a cluster, counts its independent sources, applies
the card gates and writes the header fields of the candidates that passed."""

from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor

from opportunity_engine.config import Limits, ScoreWeights, SectorConfig, StageLLM, Thresholds
from opportunity_engine.costs import UsageTracker
from opportunity_engine.domains import site_of
from opportunity_engine.models import (
    OTHER_STAGE,
    Candidate,
    Cluster,
    CostLevel,
    EvidenceItem,
    Gate,
    SearchResult,
    SolutionCheck,
    SolutionGap,
    StrictModel,
    VentureFit,
    counts_as_evidence,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider
from opportunity_engine.ranking import order_key, score
from opportunity_engine.sources import group_sources

STAGE_SYNTHESIS = "synthesis"


class GroupAnswer(StrictModel):
    """One group of the grouping answer: the ids of entries that are the same problem."""

    reason: str
    ids: list[str]


class GroupingAnswer(StrictModel):
    """The LLM answer of the grouping call."""

    groups: list[GroupAnswer]


class DuplicateGroup(StrictModel):
    """Passed candidates that describe the same problem. `kept` is the best-ranked one,
    and `merged` holds the others in ranking order."""

    kept: str
    merged: list[str]
    reason: str


class GroupingOutcome(StrictModel):
    """The candidates after grouping, the groups, the ids of the answer that were
    ignored, and the error of a failed call."""

    candidates: list[Candidate]
    groups: list[DuplicateGroup]
    ignored_ids: list[str]
    error: str | None = None


class CardAnswer(StrictModel):
    """The LLM answer with the header fields of one card."""

    title: str
    value_chain_stage: str
    affected_actors: list[str]
    why_now: str | None


class FailedSynthesis(StrictModel):
    """A synthesis call that raised LLMError or gave a blank title."""

    cluster_id: str
    error: str


class UnlistedStage(StrictModel):
    """A value-chain stage answer that is neither a stage of the sector nor "other"."""

    cluster_id: str
    answer: str


class SynthesisOutcome(StrictModel):
    """The candidates after synthesis, the failed calls and the unlisted stage answers."""

    candidates: list[Candidate]
    failed: list[FailedSynthesis]
    unlisted_stages: list[UnlistedStage]


def _filled(value: str | None) -> bool:
    """Return True when a value is present and not blank."""
    return value is not None and bool(value.strip())


def member_evidence(cluster: Cluster, pages: Mapping[str, SearchResult]) -> list[EvidenceItem]:
    """Return one evidence item per excerpt of each member whose source type counts as
    evidence, without duplicate ids, in member and excerpt order.

    The URL and the source type come from the member, and the domain, the published
    date and the retrieved time from its page in `pages`. Raises ValueError when the page
    of such a member is not in `pages`.
    """
    items: dict[str, EvidenceItem] = {}
    for member in cluster.members:
        if not counts_as_evidence(member.source_type):
            continue
        page = pages.get(member.source_url)
        if page is None:
            raise ValueError(f"no page for evidence member {member.source_url}")
        for quote in member.quotes:
            item = EvidenceItem(
                url=member.source_url,
                domain=page.domain,
                quote=quote,
                published_date=page.published_date,
                source_type=member.source_type,
                retrieved_at=page.retrieved_at,
            )
            items.setdefault(item.id, item)
    return list(items.values())


def _gates(candidate: Candidate, checked: bool, thresholds: Thresholds) -> list[Gate]:
    """Return every gate the candidate fails, in gate order."""
    failed: list[Gate] = []
    if candidate.addressable is False:
        failed.append(Gate.NOT_ADDRESSABLE)
    if candidate.specific is False:
        failed.append(Gate.NOT_SPECIFIC)
    if not checked:
        failed.append(Gate.NOT_CHECKED)
    if candidate.counted_sources < thresholds.min_independent_sources:
        failed.append(Gate.SOURCES)
    if candidate.cost_level is CostLevel.NONE:
        failed.append(Gate.COST)
    if not all(_filled(value) for value in (candidate.actor, candidate.process, candidate.cost)):
        failed.append(Gate.GRANULARITY)
    if candidate.solution_gap is SolutionGap.SOLVED:
        failed.append(Gate.SOLUTION_GAP)
    return failed


def build_candidates(
    clusters: list[Cluster],
    checks: list[SolutionCheck],
    pages: Mapping[str, SearchResult],
    sector: SectorConfig,
    thresholds: Thresholds,
    fits: Sequence[VentureFit] = (),
) -> list[Candidate]:
    """Return one candidate per cluster, in cluster order, with the gates it fails.

    `pages` maps a URL to its search result, for the pages of both search passes. The
    evidence is the member evidence, then the evidence of the cluster's check, without
    duplicate ids (the first one kept). The independent sources come from
    `group_sources` with `thresholds.near_duplicate_overlap`, and the counted sources
    are those that are not academic papers plus at most `thresholds.max_paper_sources`
    papers. With a check, the cost
    signal, the existing solutions, the gap and the unverified solutions come from it,
    and the cost level is the level of its cost signal. Without a check they stay empty
    and the cost level is that of the cluster. Raises ValueError when a cost signal
    cites an id that is not in the merged evidence. `fits` holds the venture-fit labels;
    a cluster with a label carries both values and their reasons.

    The gates, in order: `not_addressable` (labeled as a problem that no company can
    solve), `not_specific` (labeled as a list of difficulties or a broad theme),
    `not_checked` (no check), `sources` (fewer counted sources
    than `min_independent_sources`), `cost` (cost level none), `granularity` (actor,
    process or cost missing or blank) and `solution_gap` (the gap is solved).
    """
    by_cluster = {check.cluster_id: check for check in checks}
    fit_of = {fit.cluster_id: fit for fit in fits}
    texts = {url: page.text for url, page in pages.items()}
    candidates: list[Candidate] = []
    for cluster in clusters:
        check = by_cluster.get(cluster.id)
        fit = fit_of.get(cluster.id)
        merged: dict[str, EvidenceItem] = {}
        for item in [*member_evidence(cluster, pages), *(check.evidence if check else [])]:
            merged.setdefault(item.id, item)
        evidence = list(merged.values())
        if check is not None:
            cited = check.cost_signal.evidence_id
            if cited is not None and cited not in merged:
                raise ValueError(
                    f"cluster {cluster.id}: cost signal cites {cited}, which is not an "
                    "evidence item"
                )
        sources = group_sources(evidence, texts, thresholds.near_duplicate_overlap)
        candidate = Candidate(
            cluster_id=cluster.id,
            statement=cluster.statement,
            actor=cluster.actor,
            process=cluster.process,
            cost=cluster.cost,
            cost_level=check.cost_signal.level if check else cluster.cost_level,
            mixed=cluster.mixed,
            addressable=fit.addressable if fit else None,
            addressable_reason=fit.reason if fit else None,
            specific=fit.specific if fit else None,
            specific_reason=fit.scope if fit else None,
            evidence=evidence,
            source_groups=sources.groups,
            independent_sources=len(sources.groups),
            counted_sources=sources.counted(thresholds.max_paper_sources),
            sources_without_near_duplicates=sources.without_near_duplicates,
            cost_signal=check.cost_signal if check else None,
            existing_solutions=list(check.existing_solutions) if check else [],
            solution_gap=check.solution_gap if check else None,
            unverified_solutions=list(check.unverified_solutions) if check else [],
            sector_tags=list(sector.sector_tags),
        )
        candidate.rejected_by = _gates(candidate, check is not None, thresholds)
        candidates.append(candidate)
    return candidates


def grouping_system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the grouping call, filled with the sector name."""
    return load_prompt("card_grouping").format(sector_name=sector.name)


def grouping_user_message(candidates: Sequence[Candidate]) -> str:
    """Return the user message of the grouping call: one `<pain_point>` block per
    candidate, with its cluster id, statement, actor and process."""
    lines = ["<pain_points>"]
    for candidate in candidates:
        lines += [
            f'<pain_point id="{candidate.cluster_id}">',
            f"statement: {candidate.statement}",
            f"actor: {candidate.actor or 'not stated'}",
            f"process: {candidate.process or 'not stated'}",
            "</pain_point>",
        ]
    lines.append("</pain_points>")
    return "\n".join(lines)


def group_duplicates(
    candidates: list[Candidate],
    weights: ScoreWeights,
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    tracker: UsageTracker,
) -> GroupingOutcome:
    """Group the passed candidates that describe the same problem, with one LLM call.

    The call sees every passed candidate, in ranking order. With fewer than two passed
    candidates no call is made. In the answer, an id that is not a passed candidate or
    that already sits in an earlier group is ignored and recorded, and a group left
    with fewer than two ids is dropped. In each group the best-ranked candidate is kept
    and gets the other ids as `related_clusters`. The others get the `duplicate` gate
    and `duplicate_of`. The returned candidates are copies, in input order. A call that
    raises LLMError is recorded in `error`, and the candidates stay unchanged. The usage
    is tracked under the synthesis stage.
    """
    passed = [candidate for candidate in candidates if candidate.passed]
    passed.sort(
        key=lambda candidate: order_key(
            score(candidate, weights).total, candidate.counted_sources, candidate.cluster_id
        )
    )
    unchanged = [candidate.model_copy() for candidate in candidates]
    if len(passed) < 2:
        return GroupingOutcome(candidates=unchanged, groups=[], ignored_ids=[])
    try:
        with tracker.stage(STAGE_SYNTHESIS):
            answer, usage = llm.complete(
                grouping_system_prompt(sector),
                grouping_user_message(passed),
                GroupingAnswer,
                stage_llm.model,
                stage_llm.effort,
            )
    except LLMError as error:
        tracker.add(STAGE_SYNTHESIS, error.usage)
        return GroupingOutcome(candidates=unchanged, groups=[], ignored_ids=[], error=str(error))
    tracker.add(STAGE_SYNTHESIS, usage)

    rank = {candidate.cluster_id: place for place, candidate in enumerate(passed)}
    seen: set[str] = set()
    ignored: list[str] = []
    groups: list[DuplicateGroup] = []
    for group in answer.groups:
        ids: list[str] = []
        for raw in group.ids:
            cluster_id = raw.strip()
            if cluster_id not in rank or cluster_id in seen:
                ignored.append(cluster_id)
                continue
            seen.add(cluster_id)
            ids.append(cluster_id)
        if len(ids) < 2:
            seen.difference_update(ids)
            continue
        ids.sort(key=rank.__getitem__)
        groups.append(DuplicateGroup(kept=ids[0], merged=ids[1:], reason=group.reason.strip()))

    related = {group.kept: group.merged for group in groups}
    kept_of = {cluster_id: group.kept for group in groups for cluster_id in group.merged}
    out: list[Candidate] = []
    for candidate in candidates:
        if candidate.cluster_id in related:
            out.append(
                candidate.model_copy(update={"related_clusters": related[candidate.cluster_id]})
            )
        elif candidate.cluster_id in kept_of and candidate.passed:
            out.append(
                candidate.model_copy(
                    update={
                        "duplicate_of": kept_of[candidate.cluster_id],
                        "rejected_by": [Gate.DUPLICATE],
                    }
                )
            )
        else:
            out.append(candidate.model_copy())
    return GroupingOutcome(candidates=out, groups=groups, ignored_ids=ignored)


def card_system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the synthesis call, filled with the sector name and
    its value-chain stages."""
    return load_prompt("card_synthesis").format(
        sector_name=sector.name,
        value_chain_stages=", ".join(sector.value_chain_stages),
    )


def card_user_message(candidate: Candidate) -> str:
    """Return the user message of the synthesis call: the pain point with its evidenced
    cost, the solution gap, the existing solutions and the evidence excerpts.

    A missing actor, process, cost or evidenced cost is written as "not stated", a
    missing gap or date as "unknown". Empty blocks are still written.
    """
    signal = candidate.cost_signal
    evidenced = signal.text if signal is not None and signal.text is not None else "not stated"
    gap = candidate.solution_gap.value if candidate.solution_gap is not None else "unknown"
    lines = [
        "<pain_point>",
        f"statement: {candidate.statement}",
        f"actor: {candidate.actor or 'not stated'}",
        f"process: {candidate.process or 'not stated'}",
        f"cost: {candidate.cost or 'not stated'}",
        f"evidenced_cost: {evidenced}",
        "</pain_point>",
        f"<solution_gap>{gap}</solution_gap>",
        "<solutions>",
    ]
    for solution in candidate.existing_solutions:
        lines.append(
            f'<solution name="{solution.name}" type="{solution.type.value}">'
            f"{solution.gap}</solution>"
        )
    lines += ["</solutions>", "<evidence>"]
    for item in candidate.evidence:
        published = item.published_date.isoformat() if item.published_date else "unknown"
        lines.append(
            f'<excerpt site="{site_of(item.domain)}" source_type="{item.source_type.value}" '
            f'published="{published}">{item.quote}</excerpt>'
        )
    lines.append("</evidence>")
    return "\n".join(lines)


def _stage_of(answer: str, sector: SectorConfig) -> str | None:
    """Return the sector stage that matches an answer ignoring case, `OTHER_STAGE` for
    "other", or None for any other answer."""
    wanted = answer.strip().casefold()
    for stage in sector.value_chain_stages:
        if stage.casefold() == wanted:
            return stage
    if wanted == OTHER_STAGE:
        return OTHER_STAGE
    return None


def _actors(values: list[str]) -> list[str]:
    """Return the stripped values without blanks and case-insensitive duplicates."""
    seen: set[str] = set()
    actors: list[str] = []
    for value in values:
        actor = value.strip()
        if actor and actor.casefold() not in seen:
            seen.add(actor.casefold())
            actors.append(actor)
    return actors


def synthesize(
    candidates: list[Candidate],
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    limits: Limits,
    tracker: UsageTracker,
) -> SynthesisOutcome:
    """Write the header fields of each passed candidate, one LLM call each, in a thread
    pool.

    Candidates that did not pass get no call and are returned unchanged. The returned
    candidates are copies, in input order. For each answer:

    - The title is stripped. A blank title is a failed synthesis.
    - The value-chain stage is matched against the sector stages ignoring case and stored
      in the spelling of the sector config. "other" gives `OTHER_STAGE`, and so does any
      other answer, which is also recorded in `unlisted_stages`.
    - The affected actors are stripped, without blanks and case-insensitive duplicates.
    - `why_now` is stripped, and None when missing or blank.

    A call that raises LLMError, or gives a blank title, is recorded in `failed`; the
    candidate gets the `synthesis` gate and no header fields. The usage of every call is
    tracked, also of a failed one.
    """
    system = card_system_prompt(sector)

    def run_one(candidate: Candidate) -> CardAnswer | FailedSynthesis:
        try:
            answer, usage = llm.complete(
                system, card_user_message(candidate), CardAnswer, stage_llm.model, stage_llm.effort
            )
        except LLMError as error:
            tracker.add(STAGE_SYNTHESIS, error.usage)
            return FailedSynthesis(cluster_id=candidate.cluster_id, error=str(error))
        tracker.add(STAGE_SYNTHESIS, usage)
        return answer

    passed = [index for index, candidate in enumerate(candidates) if candidate.passed]
    with tracker.stage(STAGE_SYNTHESIS), ThreadPoolExecutor(max_workers=limits.workers) as pool:
        answers = pool.map(run_one, [candidates[index] for index in passed])
        results = dict(zip(passed, answers, strict=True))

    out: list[Candidate] = []
    failed: list[FailedSynthesis] = []
    unlisted: list[UnlistedStage] = []
    for index, candidate in enumerate(candidates):
        result = results.get(index)
        if result is None:
            out.append(candidate.model_copy())
            continue
        if isinstance(result, CardAnswer) and not result.title.strip():
            result = FailedSynthesis(cluster_id=candidate.cluster_id, error="blank title")
        if isinstance(result, FailedSynthesis):
            failed.append(result)
            out.append(
                candidate.model_copy(
                    update={"rejected_by": [*candidate.rejected_by, Gate.SYNTHESIS]}
                )
            )
            continue
        stage = _stage_of(result.value_chain_stage, sector)
        if stage is None:
            unlisted.append(
                UnlistedStage(cluster_id=candidate.cluster_id, answer=result.value_chain_stage)
            )
            stage = OTHER_STAGE
        why_now = result.why_now.strip() if result.why_now is not None else ""
        out.append(
            candidate.model_copy(
                update={
                    "title": result.title.strip(),
                    "value_chain_stage": stage,
                    "affected_actors": _actors(result.affected_actors),
                    "why_now": why_now or None,
                }
            )
        )
    return SynthesisOutcome(candidates=out, failed=failed, unlisted_stages=unlisted)


def single_source_leads(
    candidates: Sequence[Candidate], max_leads: int
) -> tuple[list[Candidate], int]:
    """Return the single-source leads, at most `max_leads`, and how many qualify.

    A lead has exactly one independent source, a cost level that is not none, a filled
    actor, process and cost, a solution gap that is not solved (no gap is allowed), and
    no label as not addressable or as not specific.
    Quantified leads come first, then the others, each in input order.
    """
    leads = [
        candidate
        for candidate in candidates
        if candidate.independent_sources == 1
        and candidate.cost_level is not CostLevel.NONE
        and all(_filled(value) for value in (candidate.actor, candidate.process, candidate.cost))
        and candidate.solution_gap is not SolutionGap.SOLVED
        and candidate.addressable is not False
        and candidate.specific is not False
    ]
    leads.sort(key=lambda lead: lead.cost_level is not CostLevel.QUANTIFIED)
    return leads[:max_leads], len(leads)
