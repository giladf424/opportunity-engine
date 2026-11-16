"""Tests for the Exa provider, with a fake SDK client."""

from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from opportunity_engine.config import Prices, load_run_config
from opportunity_engine.models import SearchPass, SearchQuery
from opportunity_engine.providers.base import SearchError
from opportunity_engine.providers.exa import MAX_ATTEMPTS, ExaSearchProvider

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)


class FakeExa:
    """Records the requests and returns the prepared outcomes in order."""

    def __init__(self, outcomes: list[Any]) -> None:
        self.outcomes = list(outcomes)
        self.requests: list[tuple[str, dict[str, Any]]] = []

    def search(self, text: str, **request: Any) -> Any:
        self.requests.append((text, request))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_item(**changes: Any) -> Any:
    data: dict[str, Any] = {
        "url": "https://www.WidgetNews.example/black-widgets?page=2",
        "title": "Black widgets",
        "published_date": "2025-03-01T00:00:00.000Z",
        "text": "Full page text.",
    }
    data.update(changes)
    return SimpleNamespace(**data)


def make_response(items: list[Any], total: float | None = None) -> Any:
    cost = SimpleNamespace(total=total) if total is not None else None
    return SimpleNamespace(results=items, cost_dollars=cost)


def make_query(**changes: Any) -> SearchQuery:
    data: dict[str, Any] = {
        "text": "widget sorting problems",
        "num_results": 10,
        "search_pass": SearchPass.DISCOVERY,
    }
    data.update(changes)
    return SearchQuery.model_validate(data)


@pytest.fixture
def prices() -> Prices:
    return load_run_config(FIXTURES / "run.yaml").prices


def make_provider(prices: Prices, client: FakeExa, delays: list[float] | None = None) -> Any:
    sink = delays if delays is not None else []
    return ExaSearchProvider(
        "unused-key", prices, client=client, sleep=sink.append, now=lambda: NOW
    )


def test_search_maps_results(prices: Prices) -> None:
    client = FakeExa([make_response([make_item()])])

    results, _ = make_provider(prices, client).search(make_query())

    assert len(results) == 1
    result = results[0]
    assert result.url == "https://www.WidgetNews.example/black-widgets?page=2"
    assert result.domain == "widgetnews.example"
    assert result.title == "Black widgets"
    assert result.published_date == date(2025, 3, 1)
    assert result.retrieved_at == NOW
    assert result.text == "Full page text."


def test_search_asks_for_full_text(prices: Prices) -> None:
    client = FakeExa([make_response([])])

    make_provider(prices, client).search(make_query())

    assert client.requests == [
        ("widget sorting problems", {"num_results": 10, "contents": {"text": True}})
    ]


def test_search_sends_domain_and_date_filters(prices: Prices) -> None:
    client = FakeExa([make_response([])])
    query = make_query(
        include_domains=["widgetnews.example"], start_published_date=date(2023, 11, 16)
    )

    make_provider(prices, client).search(query)

    request = client.requests[0][1]
    assert request["include_domains"] == ["widgetnews.example"]
    assert request["start_published_date"] == "2023-11-16"


def test_search_handles_missing_fields(prices: Prices) -> None:
    items = [
        make_item(title=None, published_date=None),
        make_item(published_date="not a date"),
        make_item(text=""),
        make_item(text=None),
        make_item(url="not a url"),
    ]
    client = FakeExa([make_response(items)])

    results, _ = make_provider(prices, client).search(make_query())

    assert len(results) == 2
    assert results[0].title == ""
    assert results[0].published_date is None
    assert results[1].published_date is None


def test_usage_uses_the_cost_that_exa_reports(prices: Prices) -> None:
    client = FakeExa([make_response([], total=0.015)])

    _, usage = make_provider(prices, client).search(make_query())

    assert usage.calls == 1
    assert usage.cost_usd == pytest.approx(0.015)
    assert usage.input_tokens == 0


def test_usage_falls_back_to_the_configured_price(prices: Prices) -> None:
    client = FakeExa([make_response([])])

    _, usage = make_provider(prices, client).search(make_query())

    assert usage.cost_usd == pytest.approx(0.01)


@pytest.mark.parametrize("status", [429, 500, 503])
def test_retryable_status_is_retried(prices: Prices, status: int) -> None:
    error = ValueError(f"Request failed with status code {status}: try later")
    client = FakeExa([error, error, make_response([make_item()])])
    delays: list[float] = []

    results, usage = make_provider(prices, client, delays).search(make_query())

    assert len(results) == 1
    assert len(client.requests) == 3
    assert delays == [1.0, 2.0]
    assert usage.calls == 1


def test_retries_stop_after_the_last_attempt(prices: Prices) -> None:
    error = ValueError("Request failed with status code 429: rate limit")
    client = FakeExa([error] * MAX_ATTEMPTS)
    delays: list[float] = []

    with pytest.raises(SearchError, match="status code 429"):
        make_provider(prices, client, delays).search(make_query())

    assert len(client.requests) == MAX_ATTEMPTS
    assert delays == [1.0, 2.0, 4.0]


@pytest.mark.parametrize(
    "message",
    ["Request failed with status code 401: invalid key", "Invalid option: 'colour'"],
)
def test_other_errors_are_not_retried(prices: Prices, message: str) -> None:
    client = FakeExa([ValueError(message)])
    delays: list[float] = []

    with pytest.raises(SearchError, match="Exa search failed"):
        make_provider(prices, client, delays).search(make_query())

    assert len(client.requests) == 1
    assert delays == []
