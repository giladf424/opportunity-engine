"""Pydantic data models passed between pipeline stages and written to disk."""

import hashlib
import math
from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

SCHEMA_VERSION = "1.1"

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
UnitFloat = Annotated[float, Field(ge=0.0, le=1.0)]


class StrictModel(BaseModel):
    """Base model that rejects unknown fields."""

    model_config = ConfigDict(extra="forbid")


class SourceType(StrEnum):
    """Kind of publisher behind a page."""

    INDUSTRY_PRESS = "industry_press"
    TRADE_ASSOCIATION = "trade_association"
    GOVERNMENT_REPORT = "government_report"
    ACADEMIC_PAPER = "academic_paper"
    NGO_REPORT = "ngo_report"
    COMPANY_REPORT = "company_report"
    FORUM = "forum"
    VENDOR_MARKETING = "vendor_marketing"
    OTHER = "other"


LEAD_ONLY_SOURCE_TYPES = frozenset({SourceType.FORUM, SourceType.VENDOR_MARKETING})
"""Source types that can surface a pain point but do not count as evidence."""

NON_EVIDENCE_SOURCE_TYPES = LEAD_ONLY_SOURCE_TYPES | {SourceType.OTHER}
"""Source types that do not count as evidence: the lead-only types, and pages that fit no type."""


def counts_as_evidence(source_type: SourceType) -> bool:
    """Return True when a page of this source type counts as evidence for a card."""
    return source_type not in NON_EVIDENCE_SOURCE_TYPES


class CostLevel(StrEnum):
    """How concretely a source states the cost or impact of a pain point."""

    QUANTIFIED = "quantified"
    QUALITATIVE = "qualitative"
    NONE = "none"


class SolutionGap(StrEnum):
    """How much of a pain point the existing solutions leave unsolved."""

    OPEN = "open"
    PARTIAL = "partial"
    SOLVED = "solved"


class SolutionType(StrEnum):
    """Kind of existing solution."""

    STARTUP = "startup"
    PRODUCT = "product"
    RESEARCH = "research"


class SearchPass(StrEnum):
    """Search pass a query belongs to: broad discovery, or follow-up per cluster."""

    DISCOVERY = "discovery"
    FOLLOWUP = "followup"


class QueryPurpose(StrEnum):
    """What a follow-up query looks for: existing solutions, the cost, or other reports."""

    SOLUTIONS = "solutions"
    COST = "cost"
    CORROBORATION = "corroboration"


class SearchQuery(StrictModel):
    """One search request. An empty `include_domains` means the open web.

    A follow-up query has a `cluster_id` and a `purpose`. A discovery query has neither.
    """

    text: NonEmptyStr
    include_domains: list[str] = Field(default_factory=list)
    start_published_date: date | None = None
    num_results: int = Field(gt=0)
    search_pass: SearchPass
    cluster_id: str | None = None
    purpose: QueryPurpose | None = None

    @model_validator(mode="after")
    def _cluster_id_and_purpose_match_pass(self) -> Self:
        if self.search_pass is SearchPass.FOLLOWUP:
            if self.cluster_id is None:
                raise ValueError("a follow-up query needs a cluster_id")
            if self.purpose is None:
                raise ValueError("a follow-up query needs a purpose")
        else:
            if self.cluster_id is not None:
                raise ValueError("a discovery query must not have a cluster_id")
            if self.purpose is not None:
                raise ValueError("a discovery query must not have a purpose")
        return self


class SearchResult(StrictModel):
    """One page returned by a search, with its text."""

    url: NonEmptyStr
    domain: NonEmptyStr
    title: str
    published_date: date | None = None
    retrieved_at: AwareDatetime
    text: str


class PageRecord(StrictModel):
    """A fetched page without its text, as written to the run folder.

    `source_type` is set when the sector config knows the domain. `query_texts` holds
    the queries that returned the page, and `cluster_ids` the clusters it was fetched
    for in search pass 2.
    """

    url: NonEmptyStr
    domain: NonEmptyStr
    title: str
    published_date: date | None = None
    retrieved_at: AwareDatetime
    text_chars: int = Field(ge=0)
    source_type: SourceType | None = None
    query_texts: list[str] = Field(min_length=1)
    cluster_ids: list[str] = Field(default_factory=list)


class PainStatement(StrictModel):
    """One pain point extracted from one page, with 1 to 3 verbatim excerpts that support it."""

    statement: NonEmptyStr
    actor: str | None = None
    process: str | None = None
    cost: str | None = None
    cost_level: CostLevel
    quotes: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1, max_length=3)
    source_url: NonEmptyStr
    source_type: SourceType


class Cluster(StrictModel):
    """A group of pain statements that describe the same pain point.

    `mixed` is the LLM's report that the members describe more than one problem. It is
    None for a cluster with one member, which gets no LLM call.
    """

    id: NonEmptyStr
    statement: NonEmptyStr
    actor: str | None = None
    process: str | None = None
    cost: str | None = None
    cost_level: CostLevel
    members: list[PainStatement] = Field(min_length=1)
    preliminary_score: float = Field(ge=0.0)
    mixed: bool | None = None


def evidence_id(url: str, quote: str) -> str:
    """Return the id of an evidence item: a short hash of its URL and quote."""
    digest = hashlib.sha256(f"{url}\n{quote}".encode()).hexdigest()
    return digest[:8]


class EvidenceItem(StrictModel):
    """A verbatim quote from one page. The id is derived from the URL and the quote."""

    id: str = ""
    url: NonEmptyStr
    domain: NonEmptyStr
    quote: str = Field(min_length=1)
    published_date: date | None = None
    source_type: SourceType
    retrieved_at: AwareDatetime

    @model_validator(mode="after")
    def _set_or_check_id(self) -> Self:
        expected = evidence_id(self.url, self.quote)
        if not self.id:
            self.id = expected
        elif self.id != expected:
            raise ValueError("id does not match the hash of url and quote")
        return self


class CostSignal(StrictModel):
    """The cost or impact of a pain point, with the evidence item that states it."""

    level: CostLevel
    text: NonEmptyStr | None = None
    evidence_id: NonEmptyStr | None = None

    @model_validator(mode="after")
    def _fields_match_level(self) -> Self:
        if self.level is CostLevel.NONE:
            if self.text is not None or self.evidence_id is not None:
                raise ValueError("a cost signal with level none has no text and no evidence_id")
        elif self.text is None or self.evidence_id is None:
            raise ValueError("a cost signal with a level needs text and an evidence_id")
        return self


class ExistingSolution(StrictModel):
    """A startup, product or research effort that addresses a pain point."""

    name: NonEmptyStr
    url: NonEmptyStr
    type: SolutionType
    gap: NonEmptyStr


class SolutionCheck(StrictModel):
    """Result of the existing-solutions and cost check for one cluster.

    `evidence` holds the evidence items found in search pass 2. `unverified_solutions`
    holds names that the LLM knows from its own knowledge and that no page showed; they
    do not affect the gap.
    """

    cluster_id: NonEmptyStr
    existing_solutions: list[ExistingSolution] = Field(default_factory=list)
    solution_gap: SolutionGap
    cost_signal: CostSignal
    evidence: list[EvidenceItem] = Field(default_factory=list)
    unverified_solutions: list[NonEmptyStr] = Field(default_factory=list)


class VentureFit(StrictModel):
    """The label of one cluster. `addressable` says whether a company could solve or
    reduce its problem with a product, a service or a technology, with `reason` in one
    sentence. `specific` says whether the statement is one difficulty that one offer
    could work on, and not a list of difficulties or a broad theme, with `scope` in one
    sentence."""

    cluster_id: NonEmptyStr
    addressable: bool
    reason: str
    specific: bool
    scope: str


class Gate(StrEnum):
    """A card gate. `not_addressable` fails for a cluster labeled as a problem that no
    company can solve, `not_specific` for a cluster labeled as a list of difficulties or
    a broad theme, `not_checked` for a cluster without a solutions check, and
    `duplicate` for a candidate that repeats the problem of a better-ranked one, and
    `synthesis` for a candidate whose header fields could not be written."""

    NOT_ADDRESSABLE = "not_addressable"
    NOT_SPECIFIC = "not_specific"
    NOT_CHECKED = "not_checked"
    SOURCES = "sources"
    COST = "cost"
    GRANULARITY = "granularity"
    SOLUTION_GAP = "solution_gap"
    DUPLICATE = "duplicate"
    SYNTHESIS = "synthesis"


OTHER_STAGE = "other"
"""The value-chain stage of a card whose problem fits no stage of the sector taxonomy."""


def _check_source_groups(
    independent_sources: int, source_groups: list[list[str]], counted_sources: int
) -> None:
    """Raise ValueError when the source count is not the number of source groups, or
    when more sources are counted than exist."""
    if independent_sources != len(source_groups):
        raise ValueError("independent_sources is not the number of source_groups")
    if counted_sources > independent_sources:
        raise ValueError("counted_sources is above independent_sources")


class Candidate(StrictModel):
    """A cluster on its way to a card, with the gates that rejected it.

    `cost_level` is the level of the cost signal when the cluster was checked, and the
    cost level of the cluster otherwise. `source_groups` holds the page URLs of each
    independent source, and `sources_without_near_duplicates` the count when
    near-duplicate pages are not merged. `counted_sources` is the number of independent
    sources that count toward the source gate and the score: every source that is not
    an academic paper, plus the papers up to the limit of the run config. `duplicate_of`
    names the better-ranked candidate whose problem this one repeats, and
    `related_clusters` the candidates that repeat the problem of this one.
    `cost_signal` and `solution_gap` are None when the cluster was not checked.
    `addressable`, `addressable_reason`, `specific` and `specific_reason` come from the
    venture-fit label and are None for a cluster without a label. `rejected_by` lists
    every gate that failed; an empty list means the candidate passed.
    """

    cluster_id: NonEmptyStr
    statement: NonEmptyStr
    actor: str | None = None
    process: str | None = None
    cost: str | None = None
    cost_level: CostLevel
    mixed: bool | None = None
    addressable: bool | None = None
    addressable_reason: str | None = None
    specific: bool | None = None
    specific_reason: str | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)
    source_groups: list[list[str]] = Field(default_factory=list)
    independent_sources: int = Field(ge=0)
    counted_sources: int = Field(ge=0)
    sources_without_near_duplicates: int = Field(ge=0)
    duplicate_of: str | None = None
    related_clusters: list[str] = Field(default_factory=list)
    cost_signal: CostSignal | None = None
    existing_solutions: list[ExistingSolution] = Field(default_factory=list)
    solution_gap: SolutionGap | None = None
    unverified_solutions: list[NonEmptyStr] = Field(default_factory=list)
    title: str | None = None
    value_chain_stage: str | None = None
    affected_actors: list[str] = Field(default_factory=list)
    sector_tags: list[str] = Field(default_factory=list)
    why_now: str | None = None
    rejected_by: list[Gate] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        """True when no gate failed."""
        return not self.rejected_by

    @model_validator(mode="after")
    def _sources_match_groups(self) -> Self:
        _check_source_groups(self.independent_sources, self.source_groups, self.counted_sources)
        return self


class ScoreBreakdown(StrictModel):
    """The three score components, their weights and the weighted total."""

    sources: UnitFloat
    cost: UnitFloat
    gap: UnitFloat
    w_sources: float = Field(ge=0.0)
    w_cost: float = Field(ge=0.0)
    w_gap: float = Field(ge=0.0)
    total: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _total_is_weighted_sum(self) -> Self:
        expected = self.w_sources * self.sources + self.w_cost * self.cost + self.w_gap * self.gap
        if not math.isclose(self.total, expected, abs_tol=1e-9):
            raise ValueError("total is not the weighted sum of the components")
        return self


class RunMetadata(StrictModel):
    """Identifies the run that produced a card. `models` maps a stage name to a model name."""

    run_id: NonEmptyStr
    timestamp: AwareDatetime
    config_hash: NonEmptyStr
    models: dict[str, str]
    schema_version: NonEmptyStr = SCHEMA_VERSION


class Usage(StrictModel):
    """Calls, tokens, cost and call time of one call, or the sum over many calls.

    `calls` counts the calls sent to a provider, and `cached_calls` counts the calls
    answered from the cache. `seconds` is the sum of the call durations.
    """

    calls: int = Field(default=0, ge=0)
    cached_calls: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    seconds: float = Field(default=0.0, ge=0.0)

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            calls=self.calls + other.calls,
            cached_calls=self.cached_calls + other.cached_calls,
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cost_usd=self.cost_usd + other.cost_usd,
            seconds=self.seconds + other.seconds,
        )


class StageUsage(StrictModel):
    """Summed usage of one stage, with the wall time the stage took."""

    usage: Usage = Field(default_factory=Usage)
    wall_seconds: float = Field(default=0.0, ge=0.0)


class RunUsage(StrictModel):
    """Usage of a run: one entry per stage, in the order the stages ran, and the total."""

    stages: dict[str, StageUsage]
    total: StageUsage


class ProgressStatus(StrEnum):
    """What a progress event reports: a stage started, one of its calls ended, or the
    stage finished."""

    STARTED = "started"
    CALL = "call"
    FINISHED = "finished"


class ProgressEvent(StrictModel):
    """One progress report of a run, passed to the progress callback.

    `step` counts the stages from 1 and `steps` is their number. `calls_done` counts the
    search or LLM calls of the stage that ended so far, cached ones included. `cost_usd`
    is the estimated spend of the run so far. `detail` is a short summary of the stage
    result, set only on a finished event.
    """

    stage: NonEmptyStr
    status: ProgressStatus
    step: int = Field(ge=1)
    steps: int = Field(ge=1)
    calls_done: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0.0)
    detail: str = ""


class OpportunityCard(StrictModel):
    """A ranked pain point backed by evidence. This is the deliverable of a run.

    `source_groups` holds the page URLs of each independent source. `counted_sources`
    is the number of them that counts toward the score: every source that is not an
    academic paper, plus the papers up to the limit of the run config.
    `related_clusters` holds the ids of clusters that passed the gates with the same
    problem and were merged into this card. `unverified_solutions` holds names that the
    LLM knows and that no page showed, to verify by hand. `mixed` is True when the LLM
    reported that the statements behind the card describe more than one problem, and
    None when the card rests on one statement.
    """

    id: NonEmptyStr
    title: NonEmptyStr
    statement: NonEmptyStr
    actor: NonEmptyStr
    process: NonEmptyStr
    cost: NonEmptyStr
    evidence: list[EvidenceItem] = Field(min_length=1)
    source_groups: list[list[str]] = Field(min_length=1)
    independent_sources: int = Field(ge=1)
    counted_sources: int = Field(ge=1)
    related_clusters: list[str] = Field(default_factory=list)
    cost_signal: CostSignal
    existing_solutions: list[ExistingSolution] = Field(default_factory=list)
    solution_gap: SolutionGap
    unverified_solutions: list[NonEmptyStr] = Field(default_factory=list)
    affected_actors: list[str] = Field(default_factory=list)
    value_chain_stage: NonEmptyStr
    sector_tags: list[str] = Field(default_factory=list)
    why_now: str | None = None
    mixed: bool | None = None
    score: ScoreBreakdown
    run: RunMetadata

    @model_validator(mode="after")
    def _cost_signal_points_to_evidence(self) -> Self:
        ref = self.cost_signal.evidence_id
        if ref is not None and ref not in {item.id for item in self.evidence}:
            raise ValueError("cost_signal.evidence_id is not the id of an evidence item")
        return self

    @model_validator(mode="after")
    def _sources_match_groups(self) -> Self:
        _check_source_groups(self.independent_sources, self.source_groups, self.counted_sources)
        return self
