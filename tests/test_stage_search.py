"""Tests for the search stage, with a fake search provider."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from opportunity_engine.config import SectorConfig, load_sector_config
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    QueryPurpose,
    SearchPass,
    SearchQuery,
    SearchResult,
    SourceType,
    Usage,
)
from opportunity_engine.providers.base import CacheMissError, SearchError
from opportunity_engine.stages.search import SearchOutcome, run_searches

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
PAID = Usage(calls=1, cost_usd=0.01, seconds=0.5)
LONG = "x" * 200


def make_result(url: str, text: str = LONG) -> SearchResult:
    domain = url.split("/")[2]
    return SearchResult(
        url=url, domain=domain, title=f"Title of {url}", retrieved_at=NOW, text=text
    )


def make_query(text: str, cluster_id: str | None = None) -> SearchQuery:
    search_pass = SearchPass.FOLLOWUP if cluster_id else SearchPass.DISCOVERY
    purpose = QueryPurpose.SOLUTIONS if cluster_id else None
    return SearchQuery(
        text=text,
        num_results=10,
        search_pass=search_pass,
        cluster_id=cluster_id,
        purpose=purpose,
    )


class FakeSearch:
    """Returns the prepared results per query text, or raises the prepared error."""

    def __init__(
        self,
        results: dict[str, list[SearchResult]],
        errors: dict[str, Exception] | None = None,
    ) -> None:
        self.results = results
        self.errors = errors or {}

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        if query.text in self.errors:
            raise self.errors[query.text]
        return self.results.get(query.text, []), PAID


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


A = "https://widgetnews.example/a"
B = "https://prod.widgetnews.example/b"
C = "https://unknown.example/c"


def run(
    provider: FakeSearch, queries: list[SearchQuery], tracker: UsageTracker | None = None
) -> SearchOutcome:
    return run_searches(
        queries, provider, tracker or UsageTracker(), "search_pass1", workers=3, min_page_chars=100
    )


def test_hits_keep_the_order_of_the_queries() -> None:
    provider = FakeSearch(
        {f"q{i}": [make_result(f"https://widgetnews.example/{i}")] for i in range(8)}
    )
    queries = [make_query(f"q{i}") for i in range(8)]

    outcome = run(provider, queries)

    assert [hit.query.text for hit in outcome.hits] == [f"q{i}" for i in range(8)]
    assert outcome.failed == []
    assert outcome.dropped_short == 0


def test_usage_is_recorded_under_the_stage() -> None:
    tracker = UsageTracker()
    provider = FakeSearch({"q1": [make_result(A)], "q2": [make_result(B)]})

    run(provider, [make_query("q1"), make_query("q2")], tracker)

    stage = tracker.snapshot().stages["search_pass1"]
    assert stage.usage.calls == 2
    assert stage.usage.cost_usd == pytest.approx(0.02)
    assert stage.wall_seconds > 0.0


def test_pages_are_unique_by_url() -> None:
    provider = FakeSearch(
        {"q1": [make_result(A), make_result(B)], "q2": [make_result(B), make_result(C)]}
    )

    outcome = run(provider, [make_query("q1"), make_query("q2")])

    assert [page.url for page in outcome.pages()] == [A, B, C]


def test_short_pages_are_dropped_and_counted() -> None:
    provider = FakeSearch({"q1": [make_result(A, "x" * 99), make_result(B, "x" * 100)]})

    outcome = run(provider, [make_query("q1")])

    assert [page.url for page in outcome.pages()] == [B]
    assert outcome.dropped_short == 1


def test_failed_query_is_recorded_and_skipped() -> None:
    provider = FakeSearch({"q1": [make_result(A)]}, {"q2": SearchError("status code 500")})
    tracker = UsageTracker()

    outcome = run(provider, [make_query("q1"), make_query("q2")], tracker)

    assert [hit.query.text for hit in outcome.hits] == ["q1"]
    assert [(failure.query.text, failure.error) for failure in outcome.failed] == [
        ("q2", "status code 500")
    ]
    assert tracker.snapshot().stages["search_pass1"].usage.calls == 1


def test_all_queries_failing_raises() -> None:
    provider = FakeSearch({}, {"q1": SearchError("invalid key"), "q2": SearchError("invalid key")})

    with pytest.raises(SearchError, match="all 2 queries failed, first error: invalid key"):
        run(provider, [make_query("q1"), make_query("q2")])


def test_cache_miss_in_replay_is_not_caught() -> None:
    provider = FakeSearch({"q1": [make_result(A)]}, {"q2": CacheMissError("no cached results")})

    with pytest.raises(CacheMissError):
        run(provider, [make_query("q1"), make_query("q2")])


def test_no_queries_gives_an_empty_outcome() -> None:
    outcome = run(FakeSearch({}), [])

    assert outcome.hits == []
    assert outcome.pages() == []


def test_pages_by_cluster() -> None:
    provider = FakeSearch(
        {"s1": [make_result(A), make_result(B)], "s2": [make_result(B)], "s3": [make_result(C)]}
    )
    queries = [make_query("s1", "k1"), make_query("s2", "k1"), make_query("s3", "k2")]

    by_cluster = run(provider, queries).pages_by_cluster()

    assert {key: [page.url for page in pages] for key, pages in by_cluster.items()} == {
        "k1": [A, B],
        "k2": [C],
    }


def test_pages_by_cluster_ignores_discovery_queries() -> None:
    outcome = run(FakeSearch({"q1": [make_result(A)]}), [make_query("q1")])

    assert outcome.pages_by_cluster() == {}


def test_records_hold_no_text_and_merge_queries(sector: SectorConfig) -> None:
    provider = FakeSearch(
        {"q1": [make_result(A), make_result(B)], "q2": [make_result(B), make_result(C)]}
    )

    records = run(provider, [make_query("q1"), make_query("q2")]).records(sector)

    assert [record.url for record in records] == [A, B, C]
    assert [record.query_texts for record in records] == [["q1"], ["q1", "q2"], ["q2"]]
    assert [record.source_type for record in records] == [
        SourceType.INDUSTRY_PRESS,
        SourceType.INDUSTRY_PRESS,
        None,
    ]
    assert all(record.text_chars == 200 for record in records)
    assert all(record.cluster_ids == [] for record in records)


def test_records_collect_cluster_ids(sector: SectorConfig) -> None:
    provider = FakeSearch({"s1": [make_result(A)], "s2": [make_result(A)], "s3": [make_result(A)]})
    queries = [make_query("s1", "k1"), make_query("s2", "k2"), make_query("s3", "k1")]

    records = run(provider, queries).records(sector)

    assert len(records) == 1
    assert records[0].cluster_ids == ["k1", "k2"]
    assert records[0].query_texts == ["s1", "s2", "s3"]
