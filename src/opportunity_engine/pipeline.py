"""The pipeline: `run_discovery` runs the stages in order, writes the run folder, reports
progress and stops a run that passes its budget."""

import threading
from collections.abc import Callable
from datetime import UTC, datetime

from pydantic import BaseModel

from opportunity_engine.cache import DiskCache
from opportunity_engine.config import (
    RunConfig,
    SectorConfig,
    StageLLM,
    load_sector_config,
    load_settings,
    run_metadata,
)
from opportunity_engine.costs import UsageTracker
from opportunity_engine.diagnostics import (
    CheckDiagnostics,
    ClusteringDiagnostics,
    ExtractionDiagnostics,
    FitDiagnostics,
    FollowupDiagnostics,
    GroupingDiagnostics,
    ReadingDiagnostics,
    RunDiagnostics,
    SearchDiagnostics,
    SynthesisDiagnostics,
)
from opportunity_engine.models import (
    OpportunityCard,
    ProgressEvent,
    ProgressStatus,
    SearchQuery,
    SearchResult,
    Usage,
)
from opportunity_engine.providers.base import LLMProvider, SearchProvider
from opportunity_engine.providers.registry import ProviderSet, build_providers
from opportunity_engine.ranking import EvidenceRanker
from opportunity_engine.runstore import (
    CANDIDATES_FILE,
    CHECKS_FILE,
    CLUSTERS_FILE,
    DIAGNOSTICS_FILE,
    FIT_FILE,
    NOTES_FILE,
    PAGES_FILE,
    PASS2_PAGES_FILE,
    PASS2_QUERIES_FILE,
    QUERIES_FILE,
    STATEMENTS_FILE,
    RunStore,
    new_run_id,
)
from opportunity_engine.stages import cluster as cluster_stage
from opportunity_engine.stages import extract as extract_stage
from opportunity_engine.stages import fit as fit_stage
from opportunity_engine.stages.cards import (
    STAGE_SYNTHESIS,
    GroupingOutcome,
    build_candidates,
    group_duplicates,
    single_source_leads,
    synthesize,
)
from opportunity_engine.stages.queries import (
    STAGE_FOLLOWUP,
    build_discovery_queries,
    write_followup_queries,
)
from opportunity_engine.stages.search import run_searches
from opportunity_engine.stages.solutions import (
    STAGE_CHECK,
    STAGE_READING,
    check_clusters,
    read_pages,
)
from opportunity_engine.summary import render_summary

STAGE_SEARCH_1 = "search_pass1"
STAGE_SEARCH_2 = "search_pass2"

STEPS = (
    STAGE_SEARCH_1,
    extract_stage.STAGE,
    cluster_stage.STAGE,
    fit_stage.STAGE,
    STAGE_FOLLOWUP,
    STAGE_SEARCH_2,
    STAGE_READING,
    STAGE_CHECK,
    STAGE_SYNTHESIS,
)
"""The stage names that progress events report, in run order. They are also the stage
names of `usage.json`."""

ProgressCallback = Callable[[ProgressEvent], None]
"""Receives the progress events of a run, one at a time. A call event comes from a worker
thread."""


class _Reporter:
    """Sends the progress events of a run and checks the budget before every call.

    The stages run one after the other, so one current stage is enough. The events are
    sent under a lock, so the callback never runs twice at the same time.
    """

    def __init__(
        self, callback: ProgressCallback | None, tracker: UsageTracker, max_cost_usd: float
    ) -> None:
        self._callback = callback
        self._tracker = tracker
        self._max_cost_usd = max_cost_usd
        self._lock = threading.Lock()
        self._stage = STEPS[0]
        self._calls = 0

    def _send(self, status: ProgressStatus, detail: str = "") -> None:
        if self._callback is None:
            return
        self._callback(
            ProgressEvent(
                stage=self._stage,
                status=status,
                step=STEPS.index(self._stage) + 1,
                steps=len(STEPS),
                calls_done=self._calls,
                cost_usd=self._tracker.total_cost(),
                detail=detail,
            )
        )

    def start(self, stage: str) -> None:
        """Report that a stage started."""
        with self._lock:
            self._stage = stage
            self._calls = 0
            self._send(ProgressStatus.STARTED)

    def finish(self, detail: str) -> None:
        """Report that the current stage finished, with a summary of its result."""
        with self._lock:
            self._send(ProgressStatus.FINISHED, detail)

    def before_call(self) -> None:
        """Raise BudgetExceededError when the estimated spend is above the limit."""
        self._tracker.check_budget(self._max_cost_usd)

    def after_call(self) -> None:
        """Count one ended call of the current stage and report it."""
        with self._lock:
            self._calls += 1
            self._send(ProgressStatus.CALL)


class _GuardedSearch:
    """A search provider that checks the budget before each call and reports it after."""

    def __init__(self, inner: SearchProvider, reporter: _Reporter) -> None:
        self._inner = inner
        self._reporter = reporter

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        self._reporter.before_call()
        try:
            return self._inner.search(query)
        finally:
            self._reporter.after_call()


class _GuardedLLM:
    """An LLM provider that checks the budget before each call and reports it after."""

    def __init__(self, inner: LLMProvider, reporter: _Reporter) -> None:
        self._inner = inner
        self._reporter = reporter

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        self._reporter.before_call()
        try:
            return self._inner.complete(system, user, schema, model, effort)
        finally:
            self._reporter.after_call()


def _run_stages(
    config: RunConfig,
    sector: SectorConfig,
    providers: ProviderSet,
    store: RunStore,
    tracker: UsageTracker,
    reporter: _Reporter,
    diagnostics: RunDiagnostics,
    started: datetime,
) -> list[OpportunityCard]:
    """Run the stages in order and write each stage file as soon as its stage ends."""
    limits = config.limits
    search = _GuardedSearch(providers.search, reporter)

    def llm_for(stage_llm: StageLLM) -> LLMProvider:
        if stage_llm.provider not in providers.llm:
            raise ValueError(f"no LLM provider named {stage_llm.provider}")
        return _GuardedLLM(providers.llm[stage_llm.provider], reporter)

    reporter.start(STAGE_SEARCH_1)
    queries = build_discovery_queries(sector, config)
    store.write_jsonl(QUERIES_FILE, queries)
    pass1 = run_searches(
        queries, search, tracker, STAGE_SEARCH_1, limits.workers, limits.min_page_chars
    )
    store.write_jsonl(PAGES_FILE, pass1.records(sector))
    diagnostics.search_pass1 = SearchDiagnostics.of(pass1)
    pages = pass1.pages()
    reporter.finish(
        f"{len(queries)} queries, {len(pages)} pages, {len(pass1.failed)} failed queries"
    )

    reporter.start(extract_stage.STAGE)
    extraction = extract_stage.extract_statements(
        pages, sector, llm_for(config.llm.extraction), config.llm.extraction, limits, tracker
    )
    store.write_jsonl(STATEMENTS_FILE, extraction.statements)
    diagnostics.extraction = ExtractionDiagnostics.of(extraction)
    reporter.finish(
        f"{len(extraction.statements)} statements, {len(extraction.failed)} failed calls"
    )

    reporter.start(cluster_stage.STAGE)
    clustering = cluster_stage.cluster_statements(
        extraction.statements,
        sector,
        providers.embedder,
        llm_for(config.llm.cluster_statement),
        config.llm.cluster_statement,
        config.thresholds,
        config.weights,
        limits,
        tracker,
    )
    clusters = clustering.clusters
    store.write_jsonl(CLUSTERS_FILE, clusters)
    diagnostics.clustering = ClusteringDiagnostics.of(clustering)
    reporter.finish(f"{len(clusters)} clusters, {len(clustering.failed)} failed calls")

    reporter.start(fit_stage.STAGE)
    fit = fit_stage.label_clusters(
        clusters,
        sector,
        llm_for(config.llm.venture_fit),
        config.llm.venture_fit,
        limits,
        tracker,
    )
    store.write_jsonl(FIT_FILE, fit.labels)
    diagnostics.venture_fit = FitDiagnostics.of(fit)
    selected = fit_stage.select_for_pass2(clusters, fit.labels, limits.top_k_clusters)
    not_addressable = sum(not label.addressable for label in fit.labels)
    not_specific = sum(not label.specific for label in fit.labels)
    reporter.finish(
        f"{len(fit.labels)} labels, {not_addressable} not addressable, "
        f"{not_specific} not specific, {len(fit.failed)} failed calls"
    )

    reporter.start(STAGE_FOLLOWUP)
    followup = write_followup_queries(
        selected, sector, config, llm_for(config.llm.pass2_queries), tracker
    )
    store.write_jsonl(PASS2_QUERIES_FILE, followup.queries)
    diagnostics.pass2_queries = FollowupDiagnostics.of(followup)
    reporter.finish(f"{len(followup.queries)} queries, {len(followup.failed)} failed calls")

    reporter.start(STAGE_SEARCH_2)
    pass2 = run_searches(
        followup.queries, search, tracker, STAGE_SEARCH_2, limits.workers, limits.min_page_chars
    )
    store.write_jsonl(PASS2_PAGES_FILE, pass2.records(sector))
    diagnostics.search_pass2 = SearchDiagnostics.of(pass2)
    reporter.finish(f"{len(pass2.pages())} pages, {len(pass2.failed)} failed queries")

    reporter.start(STAGE_READING)
    reading = read_pages(
        clusters,
        pass2,
        sector,
        llm_for(config.llm.pass2_reading),
        config.llm.pass2_reading,
        limits,
        tracker,
    )
    store.write_jsonl(NOTES_FILE, reading.notes)
    diagnostics.pass2_reading = ReadingDiagnostics.of(reading)
    reporter.finish(f"{len(reading.notes)} page notes, {len(reading.failed)} failed calls")

    reporter.start(STAGE_CHECK)
    checking = check_clusters(
        clusters,
        pass2,
        reading.notes,
        sector,
        llm_for(config.llm.solutions_check),
        config.llm.solutions_check,
        limits,
        tracker,
    )
    store.write_jsonl(CHECKS_FILE, checking.checks)
    diagnostics.solutions_check = CheckDiagnostics.of(checking)
    reporter.finish(
        f"{len(checking.checks)} checks, {len(checking.skipped)} skipped, "
        f"{len(checking.failed)} failed calls"
    )

    reporter.start(STAGE_SYNTHESIS)
    by_url: dict[str, SearchResult] = {}
    for page in [*pages, *pass2.pages()]:
        by_url.setdefault(page.url, page)
    gated = build_candidates(
        clusters, checking.checks, by_url, sector, config.thresholds, fit.labels
    )
    if config.group_duplicate_cards:
        grouping = group_duplicates(
            gated,
            config.weights,
            sector,
            llm_for(config.llm.card_grouping),
            config.llm.card_grouping,
            tracker,
        )
    else:
        grouping = GroupingOutcome(candidates=gated, groups=[], ignored_ids=[])
    diagnostics.card_grouping = GroupingDiagnostics.of(grouping)
    synthesis = synthesize(
        grouping.candidates,
        sector,
        llm_for(config.llm.synthesis),
        config.llm.synthesis,
        limits,
        tracker,
    )
    candidates = synthesis.candidates
    store.write_jsonl(CANDIDATES_FILE, candidates)
    diagnostics.synthesis = SynthesisDiagnostics.of(synthesis)

    metadata = run_metadata(config, sector, store.run_id, started)
    cards = EvidenceRanker(config.weights, limits.max_cards, metadata).rank(candidates)
    leads, total_leads = single_source_leads(candidates, limits.max_leads)
    store.write_cards(cards)
    store.write_summary(
        render_summary(cards, candidates, leads, total_leads, metadata, sector.name)
    )
    passed = sum(candidate.passed for candidate in candidates)
    reporter.finish(f"{len(candidates)} candidates, {passed} passed, {len(cards)} cards")
    return cards


def run_discovery(
    config: RunConfig,
    progress: ProgressCallback | None = None,
    *,
    providers: ProviderSet | None = None,
    run_id: str | None = None,
) -> list[OpportunityCard]:
    """Run the pipeline for one run config and return the ranked cards.

    The sector config is read from `config.sector_file`. With `providers` set to None,
    the providers are built from the run config, the API keys in `.env` and the cache
    in `config.cache_dir`. `run_id` names the run folder; None gives an id made of the
    start time. An existing run folder raises FileExistsError.

    Each stage file is written when its stage ends. `diagnostics.json` and `usage.json`
    are written also when the run stops with an error, and they then cover the stages
    that ran. `cards.json` and `summary.md` exist only for a run that finished.

    The budget is checked before every search and LLM call. A run whose estimated spend
    is above `limits.max_cost_usd` stops with BudgetExceededError; the calls that were
    already sent still end. `progress` gets a started and a finished event per stage,
    and a call event after every search or LLM call.
    """
    sector = load_sector_config(config.sector_file)
    if providers is None:
        providers = build_providers(config, load_settings(), DiskCache(config.cache_dir))
    started = datetime.now(UTC)
    store = RunStore.create(config.runs_dir, run_id or new_run_id(started))
    store.write_config(config, sector)
    tracker = UsageTracker()
    reporter = _Reporter(progress, tracker, config.limits.max_cost_usd)
    diagnostics = RunDiagnostics()
    try:
        return _run_stages(
            config, sector, providers, store, tracker, reporter, diagnostics, started
        )
    finally:
        store.write_json(DIAGNOSTICS_FILE, diagnostics)
        store.write_usage(tracker.snapshot())
