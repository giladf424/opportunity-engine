"""Tests for the run config, the sector config, the settings and the config hash."""

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from opportunity_engine.config import (
    RunConfig,
    SectorConfig,
    config_hash,
    load_run_config,
    load_sector_config,
    load_settings,
    run_metadata,
    template_has_stage,
)
from opportunity_engine.models import SourceType

ROOT = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
SECRET = "sk-test-secret-value"


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def run_data(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((FIXTURES / "run.yaml").read_text())
    data.update(changes)
    return data


def test_load_run_config(run: RunConfig) -> None:
    assert run.search.provider == "exa"
    assert run.search.replay is True
    assert run.search.corroboration is True
    assert run.llm.pass2_reading.model == "fake-small"
    assert run.llm.extraction.effort == "low"
    assert run.llm.synthesis.effort is None
    assert run.limits.max_cards == 4
    assert run.thresholds.min_independent_sources == 2
    assert run.llm_cache is False
    assert run.sector_file == Path("tests/fixtures/sector.yaml")


def test_default_run_config_matches_decisions() -> None:
    run = load_run_config(ROOT / "configs" / "run.default.yaml")

    assert run.search.provider == "exa"
    assert run.search.replay is False
    assert run.search.corroboration is True
    assert run.embedding.model == "BAAI/bge-base-en-v1.5"
    assert run.llm.extraction.model == "claude-haiku-5-5"
    assert run.llm.extraction.effort == "low"
    assert run.llm.cluster_statement.model == "claude-haiku-5-5"
    assert run.llm.cluster_statement.effort == "low"
    assert run.llm.pass2_queries.effort == "low"
    assert run.llm.solutions_check.effort == "medium"
    assert run.llm.synthesis.effort == "medium"
    assert run.llm.pass2_queries.model == "claude-haiku-5-5"
    assert run.llm.pass2_reading.model == "claude-haiku-5-5"
    assert run.llm.pass2_reading.effort == "low"
    assert run.llm.solutions_check.model == "claude-sonnet-5-5"
    assert run.llm.synthesis.model == "claude-sonnet-5-5"
    assert run.limits.results_per_query == 10
    assert run.limits.top_k_clusters == 35
    assert run.limits.max_cards == 15
    assert run.limits.max_cost_usd == 7.0
    assert run.limits.fit_candidates == 70
    assert run.thresholds.max_paper_sources == 2
    assert run.group_duplicate_cards is True
    assert run.llm.card_grouping.model == "claude-sonnet-5-5"
    assert run.llm.card_grouping.effort == "medium"
    assert run.limits.workers == 8
    assert run.llm.venture_fit.model == "claude-sonnet-5-5"
    assert run.llm.venture_fit.effort == "low"
    assert run.limits.min_page_chars == 700
    assert run.limits.discovery_start_date == date(2023, 11, 16)
    assert run.limits.max_chunk_chars == 40000
    assert run.limits.min_quote_chars == 30
    assert run.limits.max_quote_chars == 500
    assert run.limits.max_cluster_members == 12
    assert run.limits.max_leads == 20
    assert run.thresholds.near_duplicate_overlap == 0.6
    assert run.prices.llm["claude-haiku-5-5"].input_per_mtok == 0.10
    assert run.prices.llm["claude-haiku-5-5"].long_prompt_tokens == 100_000
    assert run.prices.llm["claude-sonnet-5-5"].output_per_mtok == 10.0
    assert run.prices.search["exa"] == 0.007
    assert run.thresholds.min_independent_sources == 2
    assert run.thresholds.cluster_distance == 0.17
    assert run.thresholds.cluster_linkage == "average"
    assert run.thresholds.cluster_distance == 0.17
    assert run.thresholds.cluster_linkage == "average"
    assert (run.weights.sources, run.weights.cost, run.weights.gap) == (0.4, 0.3, 0.3)
    assert run.llm_cache is True


def test_run_config_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError, match="temperature"):
        RunConfig.model_validate(run_data(temperature=0))


def test_run_config_rejects_unknown_nested_field() -> None:
    data = run_data()
    data["limits"]["max_pages"] = 100

    with pytest.raises(ValidationError, match="max_pages"):
        RunConfig.model_validate(data)


def test_run_config_requires_every_section() -> None:
    data = run_data()
    del data["weights"]

    with pytest.raises(ValidationError, match="weights"):
        RunConfig.model_validate(data)


def test_weights_must_sum_to_one() -> None:
    data = run_data(weights={"sources": 0.5, "cost": 0.3, "gap": 0.3})

    with pytest.raises(ValidationError, match="sum to 1"):
        RunConfig.model_validate(data)


def test_limits_must_be_positive() -> None:
    data = run_data()
    data["limits"]["max_cards"] = 0

    with pytest.raises(ValidationError, match="max_cards"):
        RunConfig.model_validate(data)


def test_quote_limits_must_be_ordered() -> None:
    data = run_data()
    data["limits"]["min_quote_chars"] = 200

    with pytest.raises(ValidationError, match="min_quote_chars"):
        RunConfig.model_validate(data)


def test_every_model_needs_a_price() -> None:
    data = run_data()
    del data["prices"]["llm"]["fake-large"]

    with pytest.raises(ValidationError, match="models without a price: fake-large"):
        RunConfig.model_validate(data)


def test_pass2_reading_model_needs_a_price() -> None:
    data = run_data()
    data["llm"]["pass2_reading"]["model"] = "fake-medium"

    with pytest.raises(ValidationError, match="models without a price: fake-medium"):
        RunConfig.model_validate(data)


def test_corroboration_switch_is_required() -> None:
    data = run_data()
    del data["search"]["corroboration"]

    with pytest.raises(ValidationError, match="corroboration"):
        RunConfig.model_validate(data)


def test_search_provider_needs_a_price() -> None:
    data = run_data()
    data["prices"]["search"] = {}

    with pytest.raises(ValidationError, match="search provider without a price: exa"):
        RunConfig.model_validate(data)


def test_long_prompt_tier_must_be_complete() -> None:
    data = run_data()
    del data["prices"]["llm"]["fake-small"]["long_output_per_mtok"]

    with pytest.raises(ValidationError, match="all three long fields"):
        RunConfig.model_validate(data)


def test_load_sector_config(sector: SectorConfig) -> None:
    assert sector.name == "widgets"
    assert sector.value_chain_stages == ["production", "recycling"]
    assert len(sector.query_templates) == 3
    assert sector.source_types["widgetforum.example"] is SourceType.FORUM


def test_sector_seed_domain_needs_source_type(sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["seed_groups"]["trusted"].append("unknown.example")

    with pytest.raises(ValidationError, match="unknown.example"):
        SectorConfig.model_validate(data)


def test_sector_rejects_empty_seed_group(sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["seed_groups"]["empty"] = []

    with pytest.raises(ValidationError, match="seed groups without a domain: empty"):
        SectorConfig.model_validate(data)


def test_sector_rejects_seed_domain_in_two_groups(sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["seed_groups"]["second"] = ["widgetnews.example"]

    with pytest.raises(ValidationError, match="listed more than once: widgetnews.example"):
        SectorConfig.model_validate(data)


def test_sector_rejects_unknown_source_type(sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["source_types"]["widgetnews.example"] = "blog"

    with pytest.raises(ValidationError, match="source_types"):
        SectorConfig.model_validate(data)


@pytest.mark.parametrize(
    ("template", "message"),
    [
        ("{topic} problems", "unknown placeholder"),
        ("{} problems", "unknown placeholder"),
        ("{stage} and {topic}", "unknown placeholder"),
        ("{stage problems", "unbalanced braces"),
    ],
)
def test_sector_rejects_bad_query_template(
    sector: SectorConfig, template: str, message: str
) -> None:
    data = sector.model_dump(mode="json")
    data["query_templates"].append(template)

    with pytest.raises(ValidationError, match=message):
        SectorConfig.model_validate(data)


def test_template_has_stage() -> None:
    assert template_has_stage("{stage} problems") is True
    assert template_has_stage("widget makers skilled labor shortage") is False


@pytest.mark.parametrize(
    ("domain", "expected"),
    [
        ("widgetnews.example", SourceType.INDUSTRY_PRESS),
        ("WidgetNews.example", SourceType.INDUSTRY_PRESS),
        ("prod.widgetnews.example", SourceType.INDUSTRY_PRESS),
        ("a.b.widgets.example.org", SourceType.TRADE_ASSOCIATION),
        ("notwidgetnews.example", None),
        ("example", None),
        ("unknown.example", None),
    ],
)
def test_source_type_for_matches_subdomains(
    sector: SectorConfig, domain: str, expected: SourceType | None
) -> None:
    assert sector.source_type_for(domain) is expected


def test_source_type_for_prefers_the_longest_match(sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["source_types"]["shop.widgetnews.example"] = "vendor_marketing"
    changed = SectorConfig.model_validate(data)

    assert changed.source_type_for("shop.widgetnews.example") is SourceType.VENDOR_MARKETING
    assert changed.source_type_for("eu.shop.widgetnews.example") is SourceType.VENDOR_MARKETING
    assert changed.source_type_for("news.widgetnews.example") is SourceType.INDUSTRY_PRESS


def test_loader_rejects_non_mapping(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- a\n- b\n")

    with pytest.raises(ValueError, match="top level must be a mapping"):
        load_run_config(path)


def test_config_hash_is_stable(run: RunConfig, sector: SectorConfig) -> None:
    again = load_run_config(FIXTURES / "run.yaml")

    assert config_hash(run, sector) == config_hash(again, sector)
    assert len(config_hash(run, sector)) == 16


def test_config_hash_ignores_paths(run: RunConfig, sector: SectorConfig) -> None:
    moved = run.model_copy(
        update={
            "sector_file": Path("/elsewhere/sector.yaml"),
            "runs_dir": Path("/elsewhere/runs"),
            "cache_dir": Path("/elsewhere/cache"),
        }
    )

    assert config_hash(moved, sector) == config_hash(run, sector)


def test_config_hash_changes_with_run_config(run: RunConfig, sector: SectorConfig) -> None:
    limits = run.limits.model_copy(update={"max_cards": 5})
    changed = run.model_copy(update={"limits": limits})

    assert config_hash(changed, sector) != config_hash(run, sector)


def test_config_hash_changes_with_sector_config(run: RunConfig, sector: SectorConfig) -> None:
    changed = sector.model_copy(update={"sector_tags": ["widgets", "gadgets"]})

    assert config_hash(run, changed) != config_hash(run, sector)


def test_settings_read_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"ANTHROPIC_API_KEY={SECRET}\nEXA_API_KEY=\nOTHER_VARIABLE=1\n")

    settings = load_settings(env_file)

    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == SECRET
    assert settings.exa_api_key is not None
    assert settings.exa_api_key.get_secret_value() == ""


def test_settings_hide_secrets(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"ANTHROPIC_API_KEY={SECRET}\n")

    settings = load_settings(env_file)

    assert SECRET not in repr(settings)
    assert SECRET not in str(settings)
    assert SECRET not in settings.model_dump_json()


def test_settings_ignore_shell_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    monkeypatch.setenv("EXA_API_KEY", SECRET)

    settings = load_settings(tmp_path / "missing.env")

    assert settings.anthropic_api_key is None
    assert settings.exa_api_key is None


def test_run_metadata(run: RunConfig, sector: SectorConfig) -> None:
    moment = datetime(2026, 11, 16, 15, 30, tzinfo=UTC)
    metadata = run_metadata(run, sector, "20261116-153000", moment)
    assert metadata.run_id == "20261116-153000"
    assert metadata.timestamp == moment
    assert metadata.config_hash == config_hash(run, sector)
    assert metadata.models == {
        "extraction": run.llm.extraction.model,
        "cluster_statement": run.llm.cluster_statement.model,
        "venture_fit": run.llm.venture_fit.model,
        "pass2_queries": run.llm.pass2_queries.model,
        "pass2_reading": run.llm.pass2_reading.model,
        "solutions_check": run.llm.solutions_check.model,
        "card_grouping": run.llm.card_grouping.model,
        "synthesis": run.llm.synthesis.model,
        "embedding": run.embedding.model,
    }
