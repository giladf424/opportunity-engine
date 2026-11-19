"""The pass-2 page read and the existing-solutions and cost check."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from enum import StrEnum

from pydantic import AwareDatetime

from opportunity_engine.config import Limits, SectorConfig, StageLLM
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    CostSignal,
    EvidenceItem,
    ExistingSolution,
    QueryPurpose,
    SearchResult,
    SolutionCheck,
    SolutionGap,
    SolutionType,
    SourceType,
    StrictModel,
    counts_as_evidence,
    evidence_id,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider
from opportunity_engine.stages.extract import (
    RejectReason,
    check_excerpt,
    merge_page_types,
    normalize_with_map,
    resolve_source_type,
    split_text,
    user_message,
)
from opportunity_engine.stages.queries import pain_point_lines
from opportunity_engine.stages.search import SearchOutcome

STAGE_READING = "pass2_reading"
STAGE_CHECK = "solutions_check"
MAX_PROBLEM_QUOTES = 2


class NotedSolution(StrictModel):
    """One solution that a page presents, as the LLM returns it, before the quote check."""

    name: str
    type: SolutionType
    what_it_does: str
    limitation: str | None
    quote: str


class PageAnswer(StrictModel):
    """The LLM answer for one page, or one part of a page, read for one cluster."""

    page_type: SourceType
    states_problem: bool
    problem_quotes: list[str]
    cost_level: CostLevel
    cost_text: str | None
    cost_quote: str | None
    solutions: list[NotedSolution]


class NoteSolution(StrictModel):
    """A solution whose quote passed the check. `quote` is the verbatim kept span."""

    name: str
    type: SolutionType
    what_it_does: str
    limitation: str | None
    quote: str


class PageNote(StrictModel):
    """What one pass-2 page says about one cluster, after the quote check.

    `purposes` holds the purposes of the cluster's queries that returned the page, in
    the order they were first seen. Every quote is a verbatim span of the page. A
    `cost_level` of none comes with no text and no quote.
    """

    cluster_id: str
    url: str
    domain: str
    title: str
    published_date: date | None
    retrieved_at: AwareDatetime
    source_type: SourceType
    purposes: list[QueryPurpose]
    problem_quotes: list[str]
    cost_level: CostLevel
    cost_text: str | None
    cost_quote: str | None
    solutions: list[NoteSolution]


class ExcerptKind(StrEnum):
    """What an excerpt of a page note supports: the problem, the cost or a solution."""

    PROBLEM = "problem"
    COST = "cost"
    SOLUTION = "solution"


class RejectedNoteExcerpt(StrictModel):
    """An excerpt of a page read that failed the quote check. `quote` is as the LLM gave it."""

    cluster_id: str
    url: str
    kind: ExcerptKind
    quote: str
    reason: RejectReason


class FailedRead(StrictModel):
    """A page read call that raised LLMError. `part` counts from 1."""

    cluster_id: str
    url: str
    part: int
    parts: int
    error: str


class DemotedNotePage(StrictModel):
    """A pass-2 page whose domain has an evidence type, but which the LLM classified as
    lead-only when it was read for a cluster."""

    cluster_id: str
    url: str
    domain_type: SourceType
    page_type: SourceType


class ReadingOutcome(StrictModel):
    """Result of the pass-2 page read: the notes, the rejected excerpts, the failed calls
    and the demoted pages."""

    notes: list[PageNote]
    rejected: list[RejectedNoteExcerpt]
    failed: list[FailedRead]
    demoted: list[DemotedNotePage]


class JudgedSolution(StrictModel):
    """One existing solution as the check LLM returns it, before validation."""

    name: str
    url: str
    type: SolutionType
    gap: str


class CheckAnswer(StrictModel):
    """The LLM answer of the solutions and cost check for one cluster."""

    existing_solutions: list[JudgedSolution]
    solution_gap: SolutionGap
    cost_level: CostLevel
    cost_text: str | None
    cost_evidence_id: str | None
    unverified_solutions: list[str]


class SkippedCluster(StrictModel):
    """A top-K cluster that got no check call, with the reason."""

    cluster_id: str
    reason: str


class FailedCheck(StrictModel):
    """A check call that raised LLMError. The cluster gets no SolutionCheck."""

    cluster_id: str
    error: str


class DroppedSolution(StrictModel):
    """A solution of the check answer that the code discarded, with the reason."""

    cluster_id: str
    name: str
    url: str
    reason: str


class InvalidCostSignal(StrictModel):
    """A cost signal of the check answer that was replaced by level none, with the reason.

    `cost_level` and `evidence_id` are the values the LLM returned.
    """

    cluster_id: str
    cost_level: CostLevel
    evidence_id: str | None
    reason: str


class CheckOutcome(StrictModel):
    """Result of the solutions and cost check, with everything that was skipped or dropped."""

    checks: list[SolutionCheck]
    skipped: list[SkippedCluster]
    failed: list[FailedCheck]
    dropped_solutions: list[DroppedSolution]
    invalid_cost: list[InvalidCostSignal]


_COST_RANK = {CostLevel.NONE: 0, CostLevel.QUALITATIVE: 1, CostLevel.QUANTIFIED: 2}


def _clean(value: str | None) -> str | None:
    """Return the stripped value, or None for a missing or blank value."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def page_system_prompt(sector: SectorConfig, limits: Limits) -> str:
    """Return the system prompt of the page read, filled with the sector name and quote limits."""
    return load_prompt("pass2_page").format(
        sector_name=sector.name,
        min_quote_chars=limits.min_quote_chars,
        max_quote_chars=limits.max_quote_chars,
    )


def page_user_message(
    cluster: Cluster, page: SearchResult, text: str, part: int, parts: int
) -> str:
    """Return the user message of a page read: the pain point, then one part of the page.

    The `<page>` block is the one the extraction stage builds. `part` counts from 1.
    """
    return "\n".join([*pain_point_lines(cluster), user_message(page, text, part, parts)])


class _NoteBuilder:
    """Merges the answers for the parts of one page into a note, checking every excerpt."""

    def __init__(self, cluster_id: str, page: SearchResult, limits: Limits) -> None:
        self.cluster_id = cluster_id
        self.page = page
        self.limits = limits
        self.normalized = normalize_with_map(page.text)
        self.rejected: list[RejectedNoteExcerpt] = []

    def verify(self, quote: str, kind: ExcerptKind) -> str | None:
        """Return the kept span of an excerpt, or None after recording the rejection."""
        result = check_excerpt(quote, self.page, self.normalized, self.limits)
        if isinstance(result, RejectReason):
            self.rejected.append(
                RejectedNoteExcerpt(
                    cluster_id=self.cluster_id,
                    url=self.page.url,
                    kind=kind,
                    quote=quote,
                    reason=result,
                )
            )
            return None
        return result[1]

    def build(
        self, answers: list[PageAnswer], source_type: SourceType, purposes: list[QueryPurpose]
    ) -> PageNote:
        """Return the note of the page from the answers for its parts, in part order."""
        problem_quotes: list[str] = []
        for answer in answers:
            if not answer.states_problem:
                continue
            for quote in answer.problem_quotes:
                kept = self.verify(quote, ExcerptKind.PROBLEM)
                if kept is not None and kept not in problem_quotes:
                    problem_quotes.append(kept)

        cost: tuple[CostLevel, str, str] | None = None
        for answer in answers:
            if answer.cost_level is CostLevel.NONE or answer.cost_quote is None:
                continue
            kept = self.verify(answer.cost_quote, ExcerptKind.COST)
            text = _clean(answer.cost_text)
            if kept is None or text is None:
                continue
            if cost is None or _COST_RANK[answer.cost_level] > _COST_RANK[cost[0]]:
                cost = (answer.cost_level, text, kept)

        solutions: list[NoteSolution] = []
        names: set[str] = set()
        for answer in answers:
            for solution in answer.solutions:
                kept = self.verify(solution.quote, ExcerptKind.SOLUTION)
                name = solution.name.strip()
                what = solution.what_it_does.strip()
                if kept is None or not name or not what or name.casefold() in names:
                    continue
                names.add(name.casefold())
                solutions.append(
                    NoteSolution(
                        name=name,
                        type=solution.type,
                        what_it_does=what,
                        limitation=_clean(solution.limitation),
                        quote=kept,
                    )
                )

        return PageNote(
            cluster_id=self.cluster_id,
            url=self.page.url,
            domain=self.page.domain,
            title=self.page.title,
            published_date=self.page.published_date,
            retrieved_at=self.page.retrieved_at,
            source_type=source_type,
            purposes=purposes,
            problem_quotes=problem_quotes[:MAX_PROBLEM_QUOTES],
            cost_level=cost[0] if cost is not None else CostLevel.NONE,
            cost_text=cost[1] if cost is not None else None,
            cost_quote=cost[2] if cost is not None else None,
            solutions=solutions,
        )


def _purposes_by_page(search: SearchOutcome) -> dict[tuple[str, str], list[QueryPurpose]]:
    """Return, per (cluster id, URL), the purposes of the queries that returned the page."""
    purposes: dict[tuple[str, str], list[QueryPurpose]] = {}
    for hit in search.hits:
        cluster_id, purpose = hit.query.cluster_id, hit.query.purpose
        if cluster_id is None or purpose is None:
            continue
        for result in hit.results:
            seen = purposes.setdefault((cluster_id, result.url), [])
            if purpose not in seen:
                seen.append(purpose)
    return purposes


def read_pages(
    clusters: list[Cluster],
    search: SearchOutcome,
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    limits: Limits,
    tracker: UsageTracker,
) -> ReadingOutcome:
    """Read every pass-2 page of each cluster for that cluster, in a thread pool.

    The pages come from `search.pages_by_cluster()`, for the clusters in `clusters`. A
    page longer than `limits.max_chunk_chars` is sent in parts, one call per part. A call
    that raises LLMError is recorded in `failed`, its usage is still tracked, and the
    other parts are kept; a page with no answered part gives no note. The answers for the
    parts of a page are merged into one note:

    - The source type is the domain type, unless the LLM calls a part lead-only. Such
      a page on a domain with an evidence type is recorded in `demoted`.
    - Every excerpt is checked against the full page text and stored as the kept span. A
      failed excerpt is recorded in `rejected` with its kind.
    - Problem excerpts come only from parts that state the problem, without duplicates,
      at most `MAX_PROBLEM_QUOTES`.
    - The cost is the strongest level among the parts with a verified quote and a text,
      the first part winning a tie; otherwise level none.
    - A solution needs a verified quote, a name and a description, and the first one of
      each name (case-insensitive) is kept.

    The notes are ordered by the order of `clusters`, then by page order.
    """
    system = page_system_prompt(sector, limits)
    by_cluster = search.pages_by_cluster()
    purposes = _purposes_by_page(search)
    work: list[tuple[Cluster, SearchResult]] = [
        (cluster, page) for cluster in clusters for page in by_cluster.get(cluster.id, [])
    ]
    tasks: list[tuple[int, int, int, str]] = []
    for work_index, (_, page) in enumerate(work):
        parts = split_text(page.text, limits.max_chunk_chars)
        for part_index, text in enumerate(parts, start=1):
            tasks.append((work_index, part_index, len(parts), text))

    def run_one(task: tuple[int, int, int, str]) -> PageAnswer | FailedRead:
        work_index, part, parts, text = task
        cluster, page = work[work_index]
        try:
            answer, usage = llm.complete(
                system,
                page_user_message(cluster, page, text, part, parts),
                PageAnswer,
                stage_llm.model,
                stage_llm.effort,
            )
        except LLMError as error:
            tracker.add(STAGE_READING, error.usage)
            return FailedRead(
                cluster_id=cluster.id, url=page.url, part=part, parts=parts, error=str(error)
            )
        tracker.add(STAGE_READING, usage)
        return answer

    with tracker.stage(STAGE_READING), ThreadPoolExecutor(max_workers=limits.workers) as pool:
        results = list(pool.map(run_one, tasks))

    answers: dict[int, list[PageAnswer]] = {}
    failed: list[FailedRead] = []
    for (work_index, _, _, _), result in zip(tasks, results, strict=True):
        if isinstance(result, FailedRead):
            failed.append(result)
        else:
            answers.setdefault(work_index, []).append(result)

    notes: list[PageNote] = []
    rejected: list[RejectedNoteExcerpt] = []
    demoted: list[DemotedNotePage] = []
    for work_index, (cluster, page) in enumerate(work):
        page_answers = answers.get(work_index)
        if not page_answers:
            continue
        page_type = merge_page_types([answer.page_type for answer in page_answers])
        domain_type = sector.source_type_for(page.domain)
        source_type, was_demoted = resolve_source_type(domain_type, page_type)
        if was_demoted and domain_type is not None:
            demoted.append(
                DemotedNotePage(
                    cluster_id=cluster.id,
                    url=page.url,
                    domain_type=domain_type,
                    page_type=source_type,
                )
            )
        builder = _NoteBuilder(cluster.id, page, limits)
        notes.append(
            builder.build(page_answers, source_type, purposes.get((cluster.id, page.url), []))
        )
        rejected.extend(builder.rejected)
    return ReadingOutcome(notes=notes, rejected=rejected, failed=failed, demoted=demoted)


def check_system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the solutions and cost check, filled with the sector name."""
    return load_prompt("solutions_check").format(sector_name=sector.name)


def _notes_of(cluster: Cluster, notes: list[PageNote]) -> list[PageNote]:
    """Return the notes of one cluster, in their order."""
    return [note for note in notes if note.cluster_id == cluster.id]


def cost_candidates(cluster: Cluster, notes: list[PageNote]) -> dict[str, str]:
    """Return the excerpts the check may pick a cost from, as evidence id to quote.

    The member excerpts come first, then the problem and cost excerpts of the cluster's
    notes. Members and notes whose source type does not count as evidence are left out.
    When two excerpts have the same id, the first one is kept.
    """
    candidates: dict[str, str] = {}
    for member in cluster.members:
        if not counts_as_evidence(member.source_type):
            continue
        for quote in member.quotes:
            candidates.setdefault(evidence_id(member.source_url, quote), quote)
    for note in _notes_of(cluster, notes):
        if not counts_as_evidence(note.source_type):
            continue
        quotes = [*note.problem_quotes]
        if note.cost_quote is not None:
            quotes.append(note.cost_quote)
        for quote in quotes:
            candidates.setdefault(evidence_id(note.url, quote), quote)
    return candidates


def check_user_message(cluster: Cluster, notes: list[PageNote]) -> str:
    """Return the user message of the check: the pain point, the noted solutions of the
    cluster's pages, and the cost candidates with their ids. Empty blocks are still
    written."""
    lines = [*pain_point_lines(cluster), "<solutions>"]
    for note in _notes_of(cluster, notes):
        for solution in note.solutions:
            lines += [
                "<solution>",
                f"url: {note.url}",
                f"source_type: {note.source_type.value}",
                f"name: {solution.name}",
                f"type: {solution.type.value}",
                f"what_it_does: {solution.what_it_does}",
                f"limitation: {solution.limitation or 'not stated'}",
                f"quote: {solution.quote}",
                "</solution>",
            ]
    lines += ["</solutions>", "<cost_excerpts>"]
    for excerpt_id, quote in cost_candidates(cluster, notes).items():
        lines.append(f'<excerpt id="{excerpt_id}">{quote}</excerpt>')
    lines.append("</cost_excerpts>")
    return "\n".join(lines)


def _evidence(notes: list[PageNote]) -> list[EvidenceItem]:
    """Return one evidence item per problem and cost excerpt of the notes that count as
    evidence, without duplicates."""
    items: dict[str, EvidenceItem] = {}
    for note in notes:
        if not counts_as_evidence(note.source_type):
            continue
        quotes = [*note.problem_quotes]
        if note.cost_quote is not None:
            quotes.append(note.cost_quote)
        for quote in quotes:
            item = EvidenceItem(
                url=note.url,
                domain=note.domain,
                quote=quote,
                published_date=note.published_date,
                source_type=note.source_type,
                retrieved_at=note.retrieved_at,
            )
            items.setdefault(item.id, item)
    return list(items.values())


class _Verdict:
    """A validated check answer, with what was dropped or replaced on the way."""

    def __init__(
        self,
        check: SolutionCheck,
        dropped: list[DroppedSolution],
        invalid_cost: InvalidCostSignal | None,
    ) -> None:
        self.check = check
        self.dropped = dropped
        self.invalid_cost = invalid_cost


def _validate(
    cluster: Cluster, notes: list[PageNote], answer: CheckAnswer, candidates: dict[str, str]
) -> _Verdict:
    """Turn a check answer into a SolutionCheck, dropping what the notes do not support."""
    solution_urls = {note.url for note in notes if note.solutions}
    kept: list[ExistingSolution] = []
    dropped: list[DroppedSolution] = []
    for judged in answer.existing_solutions:
        name, gap = judged.name.strip(), judged.gap.strip()
        reason = None
        if not name:
            reason = "blank name"
        elif not gap:
            reason = "blank gap"
        elif judged.url not in solution_urls:
            reason = "url is not a page with a noted solution"
        if reason is not None:
            dropped.append(
                DroppedSolution(
                    cluster_id=cluster.id, name=judged.name, url=judged.url, reason=reason
                )
            )
            continue
        kept.append(ExistingSolution(name=name, url=judged.url, type=judged.type, gap=gap))

    invalid_cost: InvalidCostSignal | None = None
    cost_signal = CostSignal(level=CostLevel.NONE)
    if answer.cost_level is not CostLevel.NONE:
        text = _clean(answer.cost_text)
        cited = answer.cost_evidence_id
        if text is not None and cited is not None and cited in candidates:
            cost_signal = CostSignal(level=answer.cost_level, text=text, evidence_id=cited)
        else:
            invalid_cost = InvalidCostSignal(
                cluster_id=cluster.id,
                cost_level=answer.cost_level,
                evidence_id=cited,
                reason="blank cost text" if text is None else "evidence id is not a cost excerpt",
            )

    known = {solution.name.casefold() for solution in kept}
    unverified: list[str] = []
    for value in answer.unverified_solutions:
        name = value.strip()
        if name and name.casefold() not in known:
            known.add(name.casefold())
            unverified.append(name)

    check = SolutionCheck(
        cluster_id=cluster.id,
        existing_solutions=kept,
        solution_gap=answer.solution_gap,
        cost_signal=cost_signal,
        evidence=_evidence(notes),
        unverified_solutions=unverified,
    )
    return _Verdict(check, dropped, invalid_cost)


def check_clusters(
    clusters: list[Cluster],
    search: SearchOutcome,
    notes: list[PageNote],
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    limits: Limits,
    tracker: UsageTracker,
) -> CheckOutcome:
    """Check each cluster of search pass 2 for existing solutions and its cost, in a
    thread pool.

    A cluster is checked when a pass-2 query was issued for it (in `search.hits` or
    `search.failed`). A cluster with no successful solutions query is recorded in
    `skipped` and gets no call. A call that raises LLMError is recorded in `failed`, its
    usage is still tracked, and the cluster gets no SolutionCheck. In the answer:

    - A solution is kept when its name and gap are not blank and its url is a page of
      this cluster with a noted solution. Others are recorded in `dropped_solutions`.
    - The cost signal must cite one of `cost_candidates` and have a text. Otherwise it is
      replaced by level none and recorded in `invalid_cost`.
    - The unverified solutions are stripped, without blanks, duplicates or names of kept
      solutions.

    The evidence of a check holds the problem and cost excerpts of the cluster's notes
    whose source type counts as evidence. The checks follow the order of `clusters`.
    """
    queried = {
        query.cluster_id
        for query in [*(hit.query for hit in search.hits), *(f.query for f in search.failed)]
        if query.cluster_id is not None
    }
    with_solutions = {
        hit.query.cluster_id for hit in search.hits if hit.query.purpose is QueryPurpose.SOLUTIONS
    }
    skipped: list[SkippedCluster] = []
    to_check: list[Cluster] = []
    for cluster in clusters:
        if cluster.id not in queried:
            continue
        if cluster.id not in with_solutions:
            skipped.append(
                SkippedCluster(cluster_id=cluster.id, reason="no solutions query succeeded")
            )
        else:
            to_check.append(cluster)

    system = check_system_prompt(sector)

    def check_one(cluster: Cluster) -> _Verdict | FailedCheck:
        cluster_notes = _notes_of(cluster, notes)
        candidates = cost_candidates(cluster, cluster_notes)
        try:
            answer, usage = llm.complete(
                system,
                check_user_message(cluster, cluster_notes),
                CheckAnswer,
                stage_llm.model,
                stage_llm.effort,
            )
        except LLMError as error:
            tracker.add(STAGE_CHECK, error.usage)
            return FailedCheck(cluster_id=cluster.id, error=str(error))
        tracker.add(STAGE_CHECK, usage)
        return _validate(cluster, cluster_notes, answer, candidates)

    with tracker.stage(STAGE_CHECK), ThreadPoolExecutor(max_workers=limits.workers) as pool:
        results = list(pool.map(check_one, to_check))

    checks: list[SolutionCheck] = []
    failed: list[FailedCheck] = []
    dropped: list[DroppedSolution] = []
    invalid_cost: list[InvalidCostSignal] = []
    for result in results:
        if isinstance(result, FailedCheck):
            failed.append(result)
            continue
        checks.append(result.check)
        dropped.extend(result.dropped)
        if result.invalid_cost is not None:
            invalid_cost.append(result.invalid_cost)
    return CheckOutcome(
        checks=checks,
        skipped=skipped,
        failed=failed,
        dropped_solutions=dropped,
        invalid_cost=invalid_cost,
    )
