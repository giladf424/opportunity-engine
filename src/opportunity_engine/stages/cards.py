"""Card stage: merges the evidence of a cluster, counts its independent sources, applies
the card gates and writes the header fields of the candidates that passed."""

from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor

from opportunity_engine.config import Limits, SectorConfig, StageLLM, Thresholds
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
    counts_as_evidence,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider
from opportunity_engine.sources import group_sources

STAGE_SYNTHESIS = "synthesis"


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
    if not checked:
        failed.append(Gate.NOT_CHECKED)
    if candidate.independent_sources < thresholds.min_independent_sources:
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
) -> list[Candidate]:
    """Return one candidate per cluster, in cluster order, with the gates it fails.

    `pages` maps a URL to its search result, for the pages of both search passes. The
    evidence is the member evidence, then the evidence of the cluster's check, without
    duplicate ids (the first one kept). The independent sources come from
    `group_sources` with `thresholds.near_duplicate_overlap`. With a check, the cost
    signal, the existing solutions, the gap and the unverified solutions come from it,
    and the cost level is the level of its cost signal. Without a check they stay empty
    and the cost level is that of the cluster. Raises ValueError when a cost signal
    cites an id that is not in the merged evidence.

    The gates, in order: `not_checked` (no check), `sources` (fewer independent sources
    than `min_independent_sources`), `cost` (cost level none), `granularity` (actor,
    process or cost missing or blank) and `solution_gap` (the gap is solved).
    """
    by_cluster = {check.cluster_id: check for check in checks}
    texts = {url: page.text for url, page in pages.items()}
    candidates: list[Candidate] = []
    for cluster in clusters:
        check = by_cluster.get(cluster.id)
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
            evidence=evidence,
            source_groups=sources.groups,
            independent_sources=len(sources.groups),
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
    actor, process and cost, and a solution gap that is not solved (no gap is allowed).
    Quantified leads come first, then the others, each in input order.
    """
    leads = [
        candidate
        for candidate in candidates
        if candidate.independent_sources == 1
        and candidate.cost_level is not CostLevel.NONE
        and all(_filled(value) for value in (candidate.actor, candidate.process, candidate.cost))
        and candidate.solution_gap is not SolutionGap.SOLVED
    ]
    leads.sort(key=lambda lead: lead.cost_level is not CostLevel.QUANTIFIED)
    return leads[:max_leads], len(leads)
