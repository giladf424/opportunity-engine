"""Tests for the providers that sit behind the on-disk cache."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.cache import LLM_NAMESPACE, SEARCH_NAMESPACE, DiskCache, llm_key, search_key
from opportunity_engine.models import SearchPass, SearchQuery, SearchResult, Usage
from opportunity_engine.providers.base import CacheMissError, LLMError
from opportunity_engine.providers.cached import CachedLLMProvider, CachedSearchProvider

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
PAID = Usage(calls=1, input_tokens=100, output_tokens=10, cost_usd=0.5, seconds=1.0)
HIT = Usage(cached_calls=1)


class Answer(BaseModel):
    text: str


class FakeSearch:
    def __init__(self) -> None:
        self.queries: list[SearchQuery] = []

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        self.queries.append(query)
        result = SearchResult(
            url="https://widgetnews.example/a",
            domain="widgetnews.example",
            title=query.text,
            retrieved_at=NOW,
            text="Full page text.",
        )
        return [result], PAID


class FakeLLM:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls = 0

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return schema.model_validate({"text": f"{system}|{user}|{self.calls}"}), PAID


def make_query(text: str = "widget sorting problems") -> SearchQuery:
    return SearchQuery(text=text, num_results=10, search_pass=SearchPass.DISCOVERY)


@pytest.fixture
def cache(tmp_path: Path) -> DiskCache:
    return DiskCache(tmp_path)


def test_search_miss_calls_inner_then_hit_is_free(cache: DiskCache) -> None:
    inner = FakeSearch()
    provider = CachedSearchProvider(inner, cache, "exa")

    first, first_usage = provider.search(make_query())
    second, second_usage = provider.search(make_query())

    assert len(inner.queries) == 1
    assert first_usage == PAID
    assert second_usage == HIT
    assert second == first


def test_search_cache_is_per_query(cache: DiskCache) -> None:
    inner = FakeSearch()
    provider = CachedSearchProvider(inner, cache, "exa")

    provider.search(make_query("first query"))
    results, usage = provider.search(make_query("second query"))

    assert len(inner.queries) == 2
    assert usage == PAID
    assert results[0].title == "second query"


def test_replay_reads_what_a_live_run_stored(cache: DiskCache) -> None:
    live = CachedSearchProvider(FakeSearch(), cache, "exa")
    stored, _ = live.search(make_query())

    results, usage = CachedSearchProvider(None, cache, "exa").search(make_query())

    assert results == stored
    assert usage == HIT


def test_replay_miss_raises(cache: DiskCache) -> None:
    CachedSearchProvider(FakeSearch(), cache, "exa").search(make_query())
    replay = CachedSearchProvider(None, cache, "exa")

    with pytest.raises(CacheMissError, match="no cached exa results for: another query"):
        replay.search(make_query("another query"))
    with pytest.raises(CacheMissError):
        CachedSearchProvider(None, cache, "other").search(make_query())


def test_search_entry_that_is_not_valid_is_fetched_again(cache: DiskCache) -> None:
    inner = FakeSearch()
    cache.put(SEARCH_NAMESPACE, search_key("exa", make_query()), [{"url": "broken"}])

    results, usage = CachedSearchProvider(inner, cache, "exa").search(make_query())

    assert len(inner.queries) == 1
    assert usage == PAID
    assert results[0].domain == "widgetnews.example"


def test_llm_miss_calls_inner_then_hit_is_free(cache: DiskCache) -> None:
    inner = FakeLLM()
    provider = CachedLLMProvider(inner, cache)

    first, first_usage = provider.complete("system", "user", Answer, "fake-small", "low")
    second, second_usage = provider.complete("system", "user", Answer, "fake-small", "low")

    assert inner.calls == 1
    assert first == Answer(text="system|user|1")
    assert first_usage == PAID
    assert second == first
    assert second_usage == HIT


def test_llm_cache_is_per_request(cache: DiskCache) -> None:
    inner = FakeLLM()
    provider = CachedLLMProvider(inner, cache)

    provider.complete("system", "user", Answer, "fake-small", "low")
    provider.complete("system", "other user", Answer, "fake-small", "low")
    provider.complete("system", "user", Answer, "fake-large", "low")
    provider.complete("system", "user", Answer, "fake-small", None)

    assert inner.calls == 4


def test_llm_error_is_not_cached(cache: DiskCache) -> None:
    inner = FakeLLM(error=LLMError("refused", PAID))
    provider = CachedLLMProvider(inner, cache)

    for _ in range(2):
        with pytest.raises(LLMError, match="refused"):
            provider.complete("system", "user", Answer, "fake-small", "low")

    assert inner.calls == 2


def test_llm_entry_that_is_not_valid_is_requested_again(cache: DiskCache) -> None:
    inner = FakeLLM()
    key = llm_key("fake-small", "low", "system", "user", Answer)
    cache.put(LLM_NAMESPACE, key, {"wrong": "shape"})

    answer, usage = CachedLLMProvider(inner, cache).complete(
        "system", "user", Answer, "fake-small", "low"
    )

    assert inner.calls == 1
    assert usage == PAID
    assert answer == Answer(text="system|user|1")


def test_llm_replay_reads_what_a_live_run_stored(cache: DiskCache) -> None:
    stored, _ = CachedLLMProvider(FakeLLM(), cache).complete(
        "system", "user", Answer, "fake-small", "low"
    )

    answer, usage = CachedLLMProvider(None, cache).complete(
        "system", "user", Answer, "fake-small", "low"
    )

    assert answer == stored
    assert usage == HIT


def test_llm_replay_miss_raises(cache: DiskCache) -> None:
    CachedLLMProvider(FakeLLM(), cache).complete("system", "user", Answer, "fake-small", "low")
    replay = CachedLLMProvider(None, cache)

    with pytest.raises(CacheMissError, match="no cached answer for a Answer call on fake-large"):
        replay.complete("system", "user", Answer, "fake-large", "low")
