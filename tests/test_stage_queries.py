"""Tests for the query generation stage."""

from datetime import date
from pathlib import Path

import pytest

from opportunity_engine.config import RunConfig, SectorConfig, load_run_config, load_sector_config
from opportunity_engine.models import SearchPass
from opportunity_engine.stages.queries import build_discovery_queries, discovery_query_texts

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def test_texts_combine_templates_and_stages(sector: SectorConfig) -> None:
    assert discovery_query_texts(sector) == [
        "production problems in widget making",
        "recycling problems in widget making",
        "widget production cost increase",
        "widget recycling cost increase",
        "widget makers skilled labor shortage",
    ]


def test_texts_have_no_duplicates(sector: SectorConfig) -> None:
    repeated = sector.model_copy(
        update={"query_templates": [*sector.query_templates, "widget production cost increase"]}
    )

    assert discovery_query_texts(repeated) == discovery_query_texts(sector)


def test_each_text_gives_an_open_and_a_seed_query(run: RunConfig, sector: SectorConfig) -> None:
    queries = build_discovery_queries(sector, run)

    assert len(queries) == 10
    assert [query.text for query in queries[:2]] == ["production problems in widget making"] * 2
    assert queries[0].include_domains == []
    assert queries[1].include_domains == ["widgetnews.example", "widgets.example.org"]
    assert sum(query.include_domains == [] for query in queries) == 5


def test_queries_take_limits_from_the_run_config(run: RunConfig, sector: SectorConfig) -> None:
    queries = build_discovery_queries(sector, run)

    assert all(query.search_pass is SearchPass.DISCOVERY for query in queries)
    assert all(query.cluster_id is None for query in queries)
    assert all(query.num_results == 3 for query in queries)
    assert all(query.start_published_date == date(2023, 11, 16) for query in queries)


def test_queries_are_the_same_on_every_call(run: RunConfig, sector: SectorConfig) -> None:
    assert build_discovery_queries(sector, run) == build_discovery_queries(sector, run)


def test_each_seed_group_gives_its_own_query(run: RunConfig, sector: SectorConfig) -> None:
    data = sector.model_dump(mode="json")
    data["seed_groups"] = {"press": ["widgetnews.example"], "bodies": ["widgets.example.org"]}
    grouped = SectorConfig.model_validate(data)

    queries = build_discovery_queries(grouped, run)

    assert len(queries) == 15
    assert [query.include_domains for query in queries[:3]] == [
        [],
        ["widgetnews.example"],
        ["widgets.example.org"],
    ]
    assert len({query.text for query in queries[:3]}) == 1
