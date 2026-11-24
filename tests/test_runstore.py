"""Tests for the run folder."""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from factories import make_card, make_statement
from opportunity_engine.config import config_hash, load_run_config, load_sector_config
from opportunity_engine.models import PainStatement, RunUsage, StageUsage, Usage
from opportunity_engine.runstore import (
    CARDS_FILE,
    CONFIG_FILE,
    DIAGNOSTICS_FILE,
    STATEMENTS_FILE,
    SUMMARY_FILE,
    USAGE_FILE,
    RunStore,
    new_run_id,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def store(tmp_path: Path) -> RunStore:
    return RunStore.create(tmp_path / "runs", "20261116-153000")


def test_new_run_id_uses_utc() -> None:
    local = datetime(2026, 11, 16, 17, 30, 0, tzinfo=timezone(timedelta(hours=2)))

    assert new_run_id(local) == "20261116-153000"
    assert new_run_id(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)) == "20260102-030405"
    assert len(new_run_id()) == 15


def test_create_makes_the_folder(store: RunStore, tmp_path: Path) -> None:
    assert store.path == tmp_path / "runs" / "20261116-153000"
    assert store.path.is_dir()


def test_create_rejects_an_existing_run(store: RunStore, tmp_path: Path) -> None:
    with pytest.raises(FileExistsError):
        RunStore.create(tmp_path / "runs", store.run_id)


def test_open(store: RunStore, tmp_path: Path) -> None:
    assert RunStore.open(tmp_path / "runs", store.run_id).path == store.path

    with pytest.raises(FileNotFoundError, match="run folder not found"):
        RunStore.open(tmp_path / "runs", "missing")


def test_config_snapshot_round_trip(store: RunStore) -> None:
    run = load_run_config(FIXTURES / "run.yaml")
    sector = load_sector_config(FIXTURES / "sector.yaml")

    store.write_config(run, sector)

    snapshot = yaml.safe_load((store.path / CONFIG_FILE).read_text())
    assert list(snapshot) == ["config_hash", "run", "sector"]
    assert snapshot["config_hash"] == config_hash(run, sector)
    assert store.read_config() == (run, sector)


def test_jsonl_round_trip(store: RunStore) -> None:
    first = make_statement()
    second = first.model_copy(update={"statement": "A second statement."})

    store.write_jsonl(STATEMENTS_FILE, [first, second])

    assert len((store.path / STATEMENTS_FILE).read_text().splitlines()) == 2
    assert store.read_jsonl(STATEMENTS_FILE, PainStatement) == [first, second]


def test_jsonl_with_no_items(store: RunStore) -> None:
    store.write_jsonl(STATEMENTS_FILE, [])

    assert store.read_jsonl(STATEMENTS_FILE, PainStatement) == []


def test_cards_round_trip(store: RunStore) -> None:
    cards = [make_card(), make_card().model_copy(update={"id": "c02"})]

    store.write_cards(cards)

    assert store.read_cards() == cards
    assert (store.path / CARDS_FILE).read_text().startswith("[\n")


def test_writing_the_same_cards_gives_the_same_file(store: RunStore, tmp_path: Path) -> None:
    other = RunStore.create(tmp_path / "runs", "20261116-160000")

    store.write_cards([make_card()])
    other.write_cards([make_card()])

    assert (store.path / CARDS_FILE).read_bytes() == (other.path / CARDS_FILE).read_bytes()


def test_summary(store: RunStore) -> None:
    store.write_summary("# Cards\n")

    assert (store.path / SUMMARY_FILE).read_text() == "# Cards\n"


def test_usage_round_trip(store: RunStore) -> None:
    stage = StageUsage(usage=Usage(calls=2, cost_usd=0.5), wall_seconds=3.0)
    usage = RunUsage(stages={"extraction": stage}, total=stage)

    store.write_usage(usage)

    assert store.read_usage() == usage
    assert (store.path / USAGE_FILE).read_text().endswith("}\n")


def test_json_round_trip(store: RunStore) -> None:
    usage = RunUsage(stages={}, total=StageUsage(usage=Usage(calls=2), wall_seconds=1.5))

    store.write_json(DIAGNOSTICS_FILE, usage)

    assert store.read_json(DIAGNOSTICS_FILE, RunUsage) == usage
    assert (store.path / DIAGNOSTICS_FILE).read_text(encoding="utf-8").endswith("}\n")


def test_yaml_round_trip_in_a_subfolder(tmp_path: Path) -> None:
    store = RunStore.create(tmp_path, "run-a")
    usage = RunUsage(stages={}, total=StageUsage())

    assert store.has("eval/usage.yaml") is False
    store.write_yaml("eval/usage.yaml", usage)

    assert store.has("eval/usage.yaml") is True
    assert store.read_yaml("eval/usage.yaml", RunUsage) == usage
