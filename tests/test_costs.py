"""Tests for the call costs, the usage tracker and the budget check."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from opportunity_engine.config import Prices, load_run_config
from opportunity_engine.costs import BudgetExceededError, UsageTracker, llm_cost, search_cost
from opportunity_engine.models import Usage

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def prices() -> Prices:
    return load_run_config(FIXTURES / "run.yaml").prices


def test_llm_cost(prices: Prices) -> None:
    assert llm_cost(prices, "fake-large", 1_000_000, 100_000) == pytest.approx(4.5)
    assert llm_cost(prices, "fake-large", 0, 0) == 0.0


def test_llm_cost_uses_long_tier_above_the_threshold(prices: Prices) -> None:
    at_threshold = llm_cost(prices, "fake-small", 1000, 100)
    above_threshold = llm_cost(prices, "fake-small", 1001, 100)

    assert at_threshold == pytest.approx((1000 * 1.0 + 100 * 5.0) / 1_000_000)
    assert above_threshold == pytest.approx((1001 * 2.0 + 100 * 10.0) / 1_000_000)


def test_default_prices_match_the_price_list() -> None:
    prices = load_run_config(FIXTURES.parent.parent / "configs" / "run.default.yaml").prices

    assert llm_cost(prices, "claude-haiku-5-5", 4000, 500) == pytest.approx(0.00065)
    assert llm_cost(prices, "claude-haiku-5-5", 200_000, 1000) == pytest.approx(0.1025)
    assert llm_cost(prices, "claude-sonnet-5-5", 10_000, 2000) == pytest.approx(0.04)
    assert search_cost(prices, "exa", 115) == pytest.approx(0.805)


def test_search_cost(prices: Prices) -> None:
    assert search_cost(prices, "replay") == pytest.approx(0.01)
    assert search_cost(prices, "replay", 40) == pytest.approx(0.4)


def test_unknown_names_raise(prices: Prices) -> None:
    with pytest.raises(KeyError):
        llm_cost(prices, "unknown-model", 1, 1)
    with pytest.raises(KeyError):
        search_cost(prices, "unknown-provider")


def test_usage_addition() -> None:
    first = Usage(calls=1, input_tokens=100, output_tokens=10, cost_usd=0.5, seconds=1.5)
    second = Usage(cached_calls=1)

    assert first + second == Usage(
        calls=1, cached_calls=1, input_tokens=100, output_tokens=10, cost_usd=0.5, seconds=1.5
    )


def test_tracker_sums_per_stage() -> None:
    tracker = UsageTracker()

    tracker.add("extraction", Usage(calls=1, input_tokens=100, output_tokens=10, cost_usd=0.25))
    tracker.add("extraction", Usage(cached_calls=1))
    tracker.add("synthesis", Usage(calls=1, input_tokens=50, output_tokens=5, cost_usd=0.5))
    snapshot = tracker.snapshot()

    assert list(snapshot.stages) == ["extraction", "synthesis"]
    assert snapshot.stages["extraction"].usage == Usage(
        calls=1, cached_calls=1, input_tokens=100, output_tokens=10, cost_usd=0.25
    )
    assert snapshot.total.usage.calls == 2
    assert snapshot.total.usage.input_tokens == 150
    assert tracker.total_cost() == pytest.approx(0.75)


def test_tracker_measures_stage_wall_time(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([10.0, 12.5, 20.0, 21.0])
    monkeypatch.setattr("opportunity_engine.costs.time.perf_counter", lambda: next(clock))
    tracker = UsageTracker()

    with tracker.stage("search"):
        tracker.add("search", Usage(calls=1, seconds=0.5))
    with pytest.raises(RuntimeError), tracker.stage("extraction"):
        raise RuntimeError("stage failed")
    snapshot = tracker.snapshot()

    assert snapshot.stages["search"].wall_seconds == pytest.approx(2.5)
    assert snapshot.stages["search"].usage.seconds == pytest.approx(0.5)
    assert snapshot.stages["extraction"].wall_seconds == pytest.approx(1.0)
    assert snapshot.stages["extraction"].usage == Usage()
    assert snapshot.total.wall_seconds == pytest.approx(3.5)


def test_empty_tracker() -> None:
    snapshot = UsageTracker().snapshot()

    assert snapshot.stages == {}
    assert snapshot.total.usage == Usage()


def test_check_budget() -> None:
    tracker = UsageTracker()
    tracker.add("extraction", Usage(calls=1, cost_usd=1.0))

    tracker.check_budget(1.0)
    with pytest.raises(BudgetExceededError, match=r"\$1\.00 passed the limit of \$0\.99"):
        tracker.check_budget(0.99)


def test_tracker_is_thread_safe() -> None:
    tracker = UsageTracker()

    def work(_: int) -> None:
        tracker.add("extraction", Usage(calls=1, input_tokens=3, cost_usd=0.5))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(work, range(400)))

    usage = tracker.snapshot().stages["extraction"].usage
    assert usage.calls == 400
    assert usage.input_tokens == 1200
    assert usage.cost_usd == pytest.approx(200.0)
