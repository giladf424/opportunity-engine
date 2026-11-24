"""Tests for the evaluation of a run folder, on a run of the fake pipeline."""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from evaluation_fakes import WordEmbedder
from opportunity_engine import cli
from opportunity_engine.cache import DiskCache
from opportunity_engine.evaluation.consistency import ConsistencyFile
from opportunity_engine.evaluation.ground_truth import GroundTruth
from opportunity_engine.evaluation.matching import MatchFile
from opportunity_engine.evaluation.report import (
    evaluate,
    page_texts,
    propose,
    render_evaluation,
)
from opportunity_engine.evaluation.review import ReviewFile
from opportunity_engine.pipeline import run_discovery
from opportunity_engine.providers.cached import CachedSearchProvider
from opportunity_engine.runstore import (
    CONSISTENCY_FILE,
    EVALUATION_FILE,
    EVALUATION_SUMMARY_FILE,
    MATCHES_FILE,
    REVIEW_FILE,
    RunStore,
)
from pipeline_fakes import BLACK, FakeSearch, make_config, make_providers

TRUTH = {
    "sector": "widgets",
    "verified_on": "2026-11-20",
    "items": [
        {
            "id": "gt01",
            "title": "Black widgets",
            "statement": "Sorters cannot detect black widgets.",
            "actor": "sorting plants",
            "process": "optical sorting",
            "reference_urls": ["https://widgetnews.example/ref"],
            "leak_terms": ["black widget"],
        }
    ],
}


def run(tmp_path: Path, run_id: str, cached_search: bool = True) -> RunStore:
    """Run the fake pipeline. With `cached_search` the pages go to the search cache."""
    config = make_config(tmp_path)
    search = (
        CachedSearchProvider(FakeSearch(), DiskCache(config.cache_dir), config.search.provider)
        if cached_search
        else FakeSearch()
    )
    run_discovery(config, providers=make_providers(search=search), run_id=run_id)
    return RunStore.open(config.runs_dir, run_id)


def confirm_everything(store: RunStore) -> None:
    matches = store.read_yaml(MATCHES_FILE, MatchFile)
    for item in matches.items:
        for statement in item.statements:
            statement.confirmed = statement.statement == BLACK
        for card in item.cards:
            card.confirmed = True
    store.write_yaml(MATCHES_FILE, matches)
    review = store.read_yaml(REVIEW_FILE, ReviewFile)
    for entry in review.cards:
        entry.problem_is_real = entry.granularity_is_right = True
        entry.evidence_supports = entry.not_already_solved = entry.worth_interview = True
    store.write_yaml(REVIEW_FILE, review)


def test_report_without_the_hand_files_has_only_the_free_parts(tmp_path: Path) -> None:
    store = run(tmp_path, "run-a")

    report = evaluate(store)

    assert (report.run_id, report.cards) == ("run-a", 1)
    assert (report.recall, report.precision, report.consistency) == (None, None, None)
    assert [ablation.name for ablation in report.ablations] == [
        "no_solutions_check",
        "no_near_duplicate_grouping",
        "no_demotions",
    ]
    assert all(
        [entry.cluster_id for entry in ablation.baseline] == ["cl001"]
        for ablation in report.ablations
    )
    assert report.quotes is not None
    assert (report.quotes.found, report.quotes.missing) == (report.quotes.quotes, [])
    assert report.cost_usd == pytest.approx(store.read_usage().total.usage.cost_usd)
    assert "extraction" in report.stages


def test_propose_then_report_gives_every_part(tmp_path: Path) -> None:
    store, other = run(tmp_path, "run-a"), run(tmp_path, "run-b")
    truth = GroundTruth.model_validate(TRUTH)

    propose(store, truth, WordEmbedder(), compare=[other])
    confirm_everything(store)
    pairs = store.read_yaml(CONSISTENCY_FILE, ConsistencyFile)
    pairs.pairs[0].confirmed = True
    store.write_yaml(CONSISTENCY_FILE, pairs)
    propose(store, truth, WordEmbedder(), compare=[other])
    report = evaluate(store, [other])

    assert report.recall is not None and report.precision is not None
    assert (report.recall.found, report.recall.in_cards, report.recall.unreviewed) == (1, 1, 0)
    assert report.recall.per_item[0].clusters[0].card_rank == 1
    assert (report.precision.reviewed, report.precision.passed) == (1, 1)
    assert report.consistency is not None
    assert (report.consistency.average_overlap, report.consistency.unreviewed) == (1.0, 0)
    text = render_evaluation(report)
    assert "- Found among the clusters: 1 of 1 (100%)" in text
    assert "- Passed all four questions: 1 of 1 (100%)" in text
    assert "- run-a and run-b: 1 of 1 (100%)" in text
    assert "### no_demotions" in text
    assert evaluate(store).consistency is None


def test_labels_are_carried_from_another_run(tmp_path: Path) -> None:
    first, second = run(tmp_path, "run-a"), run(tmp_path, "run-b")
    truth = GroundTruth.model_validate(TRUTH)
    propose(first, truth, WordEmbedder())
    confirm_everything(first)

    propose(second, truth, WordEmbedder(), labels_from=first)

    matches = second.read_yaml(MATCHES_FILE, MatchFile)
    assert matches.run_id == "run-b"
    assert any(match.confirmed for match in matches.items[0].statements)
    assert all(match.confirmed is not None for match in matches.items[0].statements)


def test_quote_check_is_skipped_when_the_search_cache_has_no_pages(tmp_path: Path) -> None:
    store = run(tmp_path, "run-a", cached_search=False)
    config, _ = store.read_config()

    assert page_texts(store, DiskCache(config.cache_dir)) is None
    report = evaluate(store)
    assert report.quotes is None
    assert "Not run: a query of the run is not in the search cache." in render_evaluation(report)


def test_cli_propose_and_report_write_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, _ = run(tmp_path, "run-a"), run(tmp_path, "run-b")
    truth_file = tmp_path / "truth.yaml"
    truth_file.write_text(yaml.safe_dump(TRUTH), encoding="utf-8")
    monkeypatch.setattr(cli, "build_embedding_provider", lambda config: WordEmbedder())
    shared = ["--runs-dir", str(store.path.parent), "--run-id", "run-a", "--compare", "run-b"]

    proposed = CliRunner().invoke(
        cli.app, ["evaluate", "propose", *shared, "--ground-truth", str(truth_file)]
    )
    reported = CliRunner().invoke(cli.app, ["evaluate", "report", *shared])

    assert (proposed.exit_code, reported.exit_code) == (0, 0)
    assert f"matches: {store.path / MATCHES_FILE}" in proposed.output
    assert f"card pairs: {store.path / CONSISTENCY_FILE}" in proposed.output
    assert "# Evaluation of run run-a" in reported.output
    assert "- Proposals not reviewed yet: " in reported.output
    assert store.has(EVALUATION_FILE) and store.has(EVALUATION_SUMMARY_FILE)


def test_cli_errors_give_one_line(tmp_path: Path) -> None:
    store = run(tmp_path, "run-a")
    runs_dir = str(store.path.parent)

    missing_run = CliRunner().invoke(
        cli.app, ["evaluate", "report", "--runs-dir", runs_dir, "--run-id", "nope"]
    )
    missing_truth = CliRunner().invoke(
        cli.app, ["evaluate", "propose", "--runs-dir", runs_dir, "--run-id", "run-a"]
    )

    assert (missing_run.exit_code, missing_truth.exit_code) == (1, 1)
    assert "error: run folder not found" in missing_run.output
    assert "error: " in missing_truth.output
