"""The diagnostics of a run: what each stage skipped, dropped, cut or failed on."""

from opportunity_engine.models import StrictModel
from opportunity_engine.stages.cards import (
    DuplicateGroup,
    FailedSynthesis,
    GroupingOutcome,
    SynthesisOutcome,
    UnlistedStage,
)
from opportunity_engine.stages.cluster import ClusteringOutcome, FailedClusterCall
from opportunity_engine.stages.extract import (
    DemotedPage,
    ExtractionOutcome,
    FailedCall,
    RejectedExcerpt,
    TrimmedExcerpt,
)
from opportunity_engine.stages.fit import FailedFitCall, FitOutcome
from opportunity_engine.stages.queries import FailedQueryCall, FollowupOutcome
from opportunity_engine.stages.search import FailedQuery, SearchOutcome
from opportunity_engine.stages.solutions import (
    CheckOutcome,
    DemotedNotePage,
    DroppedSolution,
    FailedCheck,
    FailedRead,
    InvalidCostSignal,
    ReadingOutcome,
    RejectedNoteExcerpt,
    SkippedCluster,
)


class SearchDiagnostics(StrictModel):
    """The failed queries of a search pass and the number of results dropped as too short."""

    failed: list[FailedQuery]
    dropped_short: int

    @classmethod
    def of(cls, outcome: SearchOutcome) -> "SearchDiagnostics":
        return cls(failed=outcome.failed, dropped_short=outcome.dropped_short)


class ExtractionDiagnostics(StrictModel):
    """The rejected and cut excerpts, the failed calls and the demoted pages of extraction."""

    rejected: list[RejectedExcerpt]
    trimmed: list[TrimmedExcerpt]
    failed: list[FailedCall]
    demoted: list[DemotedPage]

    @classmethod
    def of(cls, outcome: ExtractionOutcome) -> "ExtractionDiagnostics":
        return cls(
            rejected=outcome.rejected,
            trimmed=outcome.trimmed,
            failed=outcome.failed,
            demoted=outcome.demoted,
        )


class ClusteringDiagnostics(StrictModel):
    """The canonical statement calls that failed."""

    failed: list[FailedClusterCall]

    @classmethod
    def of(cls, outcome: ClusteringOutcome) -> "ClusteringDiagnostics":
        return cls(failed=outcome.failed)


class FitDiagnostics(StrictModel):
    """The venture-fit label calls that failed."""

    failed: list[FailedFitCall]

    @classmethod
    def of(cls, outcome: FitOutcome) -> "FitDiagnostics":
        return cls(failed=outcome.failed)


class FollowupDiagnostics(StrictModel):
    """The query-writing calls that gave no query."""

    failed: list[FailedQueryCall]

    @classmethod
    def of(cls, outcome: FollowupOutcome) -> "FollowupDiagnostics":
        return cls(failed=outcome.failed)


class ReadingDiagnostics(StrictModel):
    """The rejected excerpts, the failed calls and the demoted pages of the pass-2 page read."""

    rejected: list[RejectedNoteExcerpt]
    failed: list[FailedRead]
    demoted: list[DemotedNotePage]

    @classmethod
    def of(cls, outcome: ReadingOutcome) -> "ReadingDiagnostics":
        return cls(rejected=outcome.rejected, failed=outcome.failed, demoted=outcome.demoted)


class CheckDiagnostics(StrictModel):
    """The skipped clusters, the failed calls, the dropped solutions and the invalid cost
    signals of the solutions and cost check."""

    skipped: list[SkippedCluster]
    failed: list[FailedCheck]
    dropped_solutions: list[DroppedSolution]
    invalid_cost: list[InvalidCostSignal]

    @classmethod
    def of(cls, outcome: CheckOutcome) -> "CheckDiagnostics":
        return cls(
            skipped=outcome.skipped,
            failed=outcome.failed,
            dropped_solutions=outcome.dropped_solutions,
            invalid_cost=outcome.invalid_cost,
        )


class GroupingDiagnostics(StrictModel):
    """The groups of passed candidates with the same problem, the ids of the answer that
    were ignored, and the error of a failed grouping call."""

    groups: list[DuplicateGroup]
    ignored_ids: list[str]
    error: str | None

    @classmethod
    def of(cls, outcome: GroupingOutcome) -> "GroupingDiagnostics":
        return cls(groups=outcome.groups, ignored_ids=outcome.ignored_ids, error=outcome.error)


class SynthesisDiagnostics(StrictModel):
    """The failed synthesis calls and the stage answers that are not in the taxonomy."""

    failed: list[FailedSynthesis]
    unlisted_stages: list[UnlistedStage]

    @classmethod
    def of(cls, outcome: SynthesisOutcome) -> "SynthesisDiagnostics":
        return cls(failed=outcome.failed, unlisted_stages=outcome.unlisted_stages)


class RunDiagnostics(StrictModel):
    """The diagnostics of every stage of a run. This is the content of `diagnostics.json`.

    A section is None when its stage did not finish, for example after a budget stop.
    """

    search_pass1: SearchDiagnostics | None = None
    extraction: ExtractionDiagnostics | None = None
    clustering: ClusteringDiagnostics | None = None
    venture_fit: FitDiagnostics | None = None
    pass2_queries: FollowupDiagnostics | None = None
    search_pass2: SearchDiagnostics | None = None
    pass2_reading: ReadingDiagnostics | None = None
    solutions_check: CheckDiagnostics | None = None
    card_grouping: GroupingDiagnostics | None = None
    synthesis: SynthesisDiagnostics | None = None
