"""Tests for the `run` command of the CLI, with fake providers."""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from opportunity_engine import cli
from opportunity_engine.config import EmbeddingConfig, RunConfig
from opportunity_engine.models import OpportunityCard
from opportunity_engine.pipeline import ProgressCallback, run_discovery
from opportunity_engine.providers.cached import CachedLLMProvider, CachedSearchProvider
from opportunity_engine.providers.registry import ProviderSet
from opportunity_engine.runstore import CARDS_FILE, USAGE_FILE
from pipeline_fakes import make_config, make_providers


@pytest.fixture
def given() -> list[ProviderSet | None]:
    """The providers that the CLI passed to the pipeline, one entry per run."""
    return []


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch, given: list[ProviderSet | None]) -> list[RunConfig]:
    """Make the CLI run the pipeline with fake providers, and collect the configs it gets."""
    configs: list[RunConfig] = []

    def fake_run(
        config: RunConfig,
        progress: ProgressCallback | None = None,
        *,
        providers: ProviderSet | None = None,
        run_id: str | None = None,
    ) -> list[OpportunityCard]:
        configs.append(config)
        given.append(providers)
        return run_discovery(config, progress, providers=make_providers(), run_id=run_id)

    monkeypatch.setattr(cli, "run_discovery", fake_run)
    return configs


FASTEMBED = EmbeddingConfig(provider="fastembed", model="BAAI/bge-base-en-v1.5")


def write_config(tmp_path: Path, **limits: object) -> Path:
    path = tmp_path / "run.yaml"
    config = make_config(tmp_path, **limits)
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")), encoding="utf-8")
    return path


def invoke(*args: str) -> tuple[int, str]:
    result = CliRunner().invoke(cli.app, ["run", *args])
    return result.exit_code, result.output


def test_run_prints_the_result_and_the_progress(tmp_path: Path, seen: list[RunConfig]) -> None:
    code, output = invoke("--config", str(write_config(tmp_path)), "--run-id", "run-a")

    folder = tmp_path / "runs" / "run-a"
    assert code == 0
    assert "1 cards, $0.18, " in output
    assert f"cards: {folder / CARDS_FILE}" in output
    assert "[1/9] search_pass1: 10 queries, 2 pages, 0 failed queries ($0.10 so far)" in output
    assert "[9/9] synthesis: 2 candidates, 1 passed, 1 cards ($0.18 so far)" in output
    assert (folder / CARDS_FILE).is_file()
    assert seen[0].search.replay is True
    assert seen[0].llm_cache is False


def write_live_config(tmp_path: Path, **changes: object) -> Path:
    """Write the fixture config with live search and the LLM cache on."""
    path = tmp_path / "run.yaml"
    config = make_config(tmp_path)
    config = config.model_copy(
        update={
            "search": config.search.model_copy(update={"replay": False}),
            "llm_cache": True,
            **changes,
        }
    )
    path.write_text(yaml.safe_dump(config.model_dump(mode="json")), encoding="utf-8")
    return path


def test_run_flags_change_the_config(
    tmp_path: Path, seen: list[RunConfig], given: list[ProviderSet | None]
) -> None:
    path = str(write_live_config(tmp_path, embedding=FASTEMBED))

    assert invoke("--config", path, "--run-id", "plain")[0] == 0
    assert invoke("--config", path, "--run-id", "replay", "--replay")[0] == 0
    assert invoke("--config", path, "--run-id", "fresh", "--no-llm-cache")[0] == 0

    assert [(config.search.replay, config.llm_cache) for config in seen] == [
        (False, True),
        (True, True),
        (False, False),
    ]
    assert given[0] is None
    assert given[2] is None
    replay = given[1]
    assert replay is not None
    assert isinstance(replay.search, CachedSearchProvider)
    assert isinstance(replay.llm["fake"], CachedLLMProvider)


def test_replay_with_an_empty_cache_stops_at_the_first_miss(tmp_path: Path) -> None:
    path = str(write_live_config(tmp_path, embedding=FASTEMBED))

    code, output = invoke("--config", path, "--run-id", "run-a", "--replay")

    assert code == 1
    assert "error: no cached exa results for: " in output
    assert not (tmp_path / "runs" / "run-a" / CARDS_FILE).exists()


def test_replay_needs_the_llm_cache(tmp_path: Path, seen: list[RunConfig]) -> None:
    path = str(write_live_config(tmp_path))

    code, output = invoke("--config", path, "--replay", "--no-llm-cache")

    assert code == 1
    assert "error: --replay reads the LLM cache" in output
    assert seen == []


def test_budget_stop_exits_with_an_error(tmp_path: Path, seen: list[RunConfig]) -> None:
    config = write_config(tmp_path, max_cost_usd=0.05)

    code, output = invoke("--config", str(config), "--run-id", "run-a")

    folder = tmp_path / "runs" / "run-a"
    assert code == 1
    assert "error: estimated spend" in output
    assert f"partial run folder: {folder}" in output
    assert (folder / USAGE_FILE).is_file()
    assert not (folder / CARDS_FILE).exists()


def test_existing_run_folder_exits_with_an_error(tmp_path: Path, seen: list[RunConfig]) -> None:
    config = write_config(tmp_path)
    assert invoke("--config", str(config), "--run-id", "run-a")[0] == 0

    code, output = invoke("--config", str(config), "--run-id", "run-a")

    assert code == 1
    assert "error: " in output


def test_missing_config_file_exits_with_an_error(tmp_path: Path) -> None:
    code, output = invoke("--config", str(tmp_path / "none.yaml"))

    assert code == 1
    assert "error: cannot load" in output


def test_invalid_config_file_exits_with_an_error(tmp_path: Path) -> None:
    path = tmp_path / "run.yaml"
    path.write_text("runs_dir: runs\n", encoding="utf-8")

    code, output = invoke("--config", str(path))

    assert code == 1
    assert "error: cannot load" in output
