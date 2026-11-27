"""Tests for the pipeline: a whole run with fake providers, offline."""

import json
from pathlib import Path

import pytest

from opportunity_engine.cache import DiskCache
from opportunity_engine.costs import BudgetExceededError
from opportunity_engine.diagnostics import RunDiagnostics
from opportunity_engine.models import (
    Candidate,
    Cluster,
    Gate,
    PageRecord,
    PainStatement,
    ProgressEvent,
    ProgressStatus,
    SearchQuery,
    SolutionCheck,
    VentureFit,
)
from opportunity_engine.pipeline import STAGE_SEARCH_1, STEPS, run_discovery
from opportunity_engine.providers.cached import CachedLLMProvider, CachedSearchProvider
from opportunity_engine.runstore import (
    CANDIDATES_FILE,
    CARDS_FILE,
    CHECKS_FILE,
    CLUSTERS_FILE,
    CONFIG_FILE,
    DIAGNOSTICS_FILE,
    FIT_FILE,
    NOTES_FILE,
    PAGES_FILE,
    PASS2_PAGES_FILE,
    PASS2_QUERIES_FILE,
    QUERIES_FILE,
    STATEMENTS_FILE,
    SUMMARY_FILE,
    USAGE_FILE,
    RunStore,
)
from opportunity_engine.stages.solutions import PageNote
from pipeline_fakes import (
    LLM_CALLS,
    PASS1_QUERIES,
    PASS2,
    PASS2_QUERIES,
    TITLE,
    FakeLLM,
    FakeSearch,
    make_config,
    make_providers,
)

RUN_ID = "run-a"


def files_of(store: RunStore) -> set[str]:
    return {path.name for path in store.path.iterdir()}


def test_run_returns_the_ranked_cards(tmp_path: Path) -> None:
    config = make_config(tmp_path)

    cards = run_discovery(config, providers=make_providers(), run_id=RUN_ID)

    assert [card.id for card in cards] == ["cl001"]
    assert cards[0].title == TITLE
    assert cards[0].independent_sources == 3
    assert cards[0].existing_solutions[0].url == PASS2
    assert cards[0].run.run_id == RUN_ID
    assert RunStore.open(config.runs_dir, RUN_ID).read_cards() == cards


def test_run_writes_every_file_of_the_run_folder(tmp_path: Path) -> None:
    config = make_config(tmp_path)

    run_discovery(config, providers=make_providers(), run_id=RUN_ID)

    store = RunStore.open(config.runs_dir, RUN_ID)
    assert files_of(store) == {
        CONFIG_FILE,
        QUERIES_FILE,
        PAGES_FILE,
        STATEMENTS_FILE,
        CLUSTERS_FILE,
        FIT_FILE,
        PASS2_QUERIES_FILE,
        PASS2_PAGES_FILE,
        NOTES_FILE,
        CHECKS_FILE,
        CANDIDATES_FILE,
        CARDS_FILE,
        SUMMARY_FILE,
        USAGE_FILE,
        DIAGNOSTICS_FILE,
    }
    assert store.read_config()[0] == config
    assert len(store.read_jsonl(QUERIES_FILE, SearchQuery)) == PASS1_QUERIES
    assert len(store.read_jsonl(PAGES_FILE, PageRecord)) == 2
    assert len(store.read_jsonl(STATEMENTS_FILE, PainStatement)) == 3
    clusters = store.read_jsonl(CLUSTERS_FILE, Cluster)
    assert [(cluster.id, len(cluster.members)) for cluster in clusters] == [
        ("cl001", 2),
        ("cl002", 1),
    ]
    fits = store.read_jsonl(FIT_FILE, VentureFit)
    assert [(fit.cluster_id, fit.addressable) for fit in fits] == [("cl001", True), ("cl002", True)]
    pass2_queries = store.read_jsonl(PASS2_QUERIES_FILE, SearchQuery)
    assert [query.cluster_id for query in pass2_queries] == ["cl001"] * 3 + ["cl002"] * 4
    assert store.read_jsonl(PASS2_PAGES_FILE, PageRecord)[0].cluster_ids == ["cl001", "cl002"]
    assert len(store.read_jsonl(NOTES_FILE, PageNote)) == 2
    assert len(store.read_jsonl(CHECKS_FILE, SolutionCheck)) == 2
    candidates = store.read_jsonl(CANDIDATES_FILE, Candidate)
    assert [candidate.rejected_by for candidate in candidates] == [[], [Gate.SOURCES]]
    summary = (store.path / SUMMARY_FILE).read_text(encoding="utf-8")
    assert TITLE in summary
    assert "Single-source leads" in summary


def test_usage_and_diagnostics_cover_every_stage(tmp_path: Path) -> None:
    config = make_config(tmp_path)

    run_discovery(config, providers=make_providers(), run_id=RUN_ID)

    store = RunStore.open(config.runs_dir, RUN_ID)
    usage = store.read_usage()
    assert list(usage.stages) == list(STEPS)
    assert usage.total.usage.calls == PASS1_QUERIES + PASS2_QUERIES + LLM_CALLS
    assert usage.total.usage.cost_usd == pytest.approx(0.182)
    diagnostics = store.read_json(DIAGNOSTICS_FILE, RunDiagnostics)
    assert all(section is not None for _, section in diagnostics)
    assert diagnostics.search_pass1 is not None
    assert diagnostics.search_pass1.failed == []


def test_cached_rerun_pays_nothing_and_gives_the_same_cards(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    cache = DiskCache(config.cache_dir)
    search, llm = FakeSearch(), FakeLLM()
    providers = make_providers(
        CachedSearchProvider(search, cache, "exa"), CachedLLMProvider(llm, cache)
    )

    run_discovery(config, providers=providers, run_id="first")
    paid = (search.calls, llm.calls)
    run_discovery(config, providers=providers, run_id="second")

    assert (search.calls, llm.calls) == paid
    second = RunStore.open(config.runs_dir, "second")
    usage = second.read_usage().total.usage
    assert usage.calls == 0
    assert usage.cost_usd == 0.0
    assert usage.cached_calls == PASS1_QUERIES + PASS2_QUERIES + LLM_CALLS

    def cards_without_run_identity(run_id: str) -> list[dict[str, object]]:
        cards = json.loads((config.runs_dir / run_id / CARDS_FILE).read_text(encoding="utf-8"))
        for card in cards:
            del card["run"]["run_id"]
            del card["run"]["timestamp"]
        return list(cards)

    assert cards_without_run_identity("first") == cards_without_run_identity("second")
    assert cards_without_run_identity("first")


def test_budget_stop_during_search_keeps_a_partial_folder(tmp_path: Path) -> None:
    config = make_config(tmp_path, max_cost_usd=0.05)
    search = FakeSearch()

    with pytest.raises(BudgetExceededError, match="passed the limit of"):
        run_discovery(config, providers=make_providers(search), run_id=RUN_ID)

    assert search.calls < PASS1_QUERIES
    store = RunStore.open(config.runs_dir, RUN_ID)
    assert files_of(store) == {CONFIG_FILE, QUERIES_FILE, USAGE_FILE, DIAGNOSTICS_FILE}
    assert list(store.read_usage().stages) == [STAGE_SEARCH_1]
    assert store.read_json(DIAGNOSTICS_FILE, RunDiagnostics) == RunDiagnostics()


def test_budget_stop_between_llm_stages(tmp_path: Path) -> None:
    config = make_config(tmp_path, max_cost_usd=0.1015)
    llm = FakeLLM()

    with pytest.raises(BudgetExceededError):
        run_discovery(config, providers=make_providers(llm=llm), run_id=RUN_ID)

    assert llm.calls == 2
    store = RunStore.open(config.runs_dir, RUN_ID)
    assert STATEMENTS_FILE in files_of(store)
    assert CLUSTERS_FILE not in files_of(store)
    assert CARDS_FILE not in files_of(store)
    diagnostics = store.read_json(DIAGNOSTICS_FILE, RunDiagnostics)
    assert diagnostics.extraction is not None
    assert diagnostics.clustering is None


def test_progress_events(tmp_path: Path) -> None:
    events: list[ProgressEvent] = []

    run_discovery(make_config(tmp_path), events.append, providers=make_providers(), run_id=RUN_ID)

    marks = [
        (event.stage, event.status) for event in events if event.status is not ProgressStatus.CALL
    ]
    assert marks == [
        (stage, status)
        for stage in STEPS
        for status in (ProgressStatus.STARTED, ProgressStatus.FINISHED)
    ]
    assert [event.step for event in events if event.status is ProgressStatus.STARTED] == list(
        range(1, len(STEPS) + 1)
    )
    assert all(event.steps == len(STEPS) for event in events)
    finished = {event.stage: event for event in events if event.status is ProgressStatus.FINISHED}
    assert finished[STAGE_SEARCH_1].calls_done == PASS1_QUERIES
    assert finished[STAGE_SEARCH_1].detail == "10 queries, 2 pages, 0 failed queries"
    assert finished[STEPS[-1]].detail == "2 candidates, 1 passed, 1 cards"
    assert finished[STEPS[-1]].cost_usd == pytest.approx(0.182)
    calls = [event for event in events if event.status is ProgressStatus.CALL]
    assert len(calls) == PASS1_QUERIES + PASS2_QUERIES + LLM_CALLS
    costs = [event.cost_usd for event in events]
    assert costs == sorted(costs)


def test_run_with_no_pain_point_gives_no_card(tmp_path: Path) -> None:
    config = make_config(tmp_path)

    cards = run_discovery(config, providers=make_providers(llm=FakeLLM(pains=False)), run_id=RUN_ID)

    assert cards == []
    store = RunStore.open(config.runs_dir, RUN_ID)
    assert store.read_cards() == []
    assert store.read_jsonl(CANDIDATES_FILE, Candidate) == []
    assert store.read_jsonl(PASS2_QUERIES_FILE, SearchQuery) == []
    assert "No cluster passed the card gates." in (store.path / SUMMARY_FILE).read_text()


def test_existing_run_folder_is_an_error(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    run_discovery(config, providers=make_providers(), run_id=RUN_ID)

    with pytest.raises(FileExistsError):
        run_discovery(config, providers=make_providers(), run_id=RUN_ID)


def test_run_id_defaults_to_the_start_time(tmp_path: Path) -> None:
    config = make_config(tmp_path)

    run_discovery(config, providers=make_providers())

    (folder,) = config.runs_dir.iterdir()
    assert len(folder.name) == 15


def test_llm_provider_that_is_not_in_the_set(tmp_path: Path) -> None:
    config = make_config(tmp_path)
    providers = make_providers()
    providers = type(providers)(search=providers.search, embedder=providers.embedder, llm={})

    with pytest.raises(ValueError, match="no LLM provider named fake"):
        run_discovery(config, providers=providers, run_id=RUN_ID)
