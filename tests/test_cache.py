"""Tests for the on-disk cache and its key builders."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from opportunity_engine.cache import LLM_NAMESPACE, SEARCH_NAMESPACE, DiskCache, llm_key, search_key
from opportunity_engine.models import QueryPurpose, SearchPass, SearchQuery


class Answer(BaseModel):
    text: str


class LongerAnswer(BaseModel):
    text: str
    reason: str


def make_query(**changes: object) -> SearchQuery:
    data: dict[str, object] = {
        "text": "widget sorting problems",
        "include_domains": ["b.example", "a.example"],
        "start_published_date": date(2023, 11, 16),
        "num_results": 10,
        "search_pass": SearchPass.DISCOVERY,
    }
    data.update(changes)
    return SearchQuery.model_validate(data)


def test_get_returns_none_on_miss(tmp_path: Path) -> None:
    assert DiskCache(tmp_path).get(SEARCH_NAMESPACE, {"text": "q"}) is None


def test_put_then_get(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    value = [{"url": "https://a.example", "text": "page text"}]

    cache.put(SEARCH_NAMESPACE, {"text": "q"}, value)

    assert cache.get(SEARCH_NAMESPACE, {"text": "q"}) == value
    assert DiskCache(tmp_path).get(SEARCH_NAMESPACE, {"text": "q"}) == value


def test_namespaces_are_separate(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)

    cache.put(SEARCH_NAMESPACE, {"text": "q"}, "search value")

    assert cache.get(LLM_NAMESPACE, {"text": "q"}) is None
    assert [path.name for path in tmp_path.iterdir()] == [SEARCH_NAMESPACE]


def test_key_order_does_not_matter(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)

    cache.put(LLM_NAMESPACE, {"a": 1, "b": 2}, "value")

    assert cache.get(LLM_NAMESPACE, {"b": 2, "a": 1}) == "value"


def test_put_replaces_and_leaves_no_temp_file(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)

    cache.put(LLM_NAMESPACE, {"a": 1}, "old")
    cache.put(LLM_NAMESPACE, {"a": 1}, "new")

    files = list((tmp_path / LLM_NAMESPACE).iterdir())
    assert cache.get(LLM_NAMESPACE, {"a": 1}) == "new"
    assert len(files) == 1
    assert files[0].suffix == ".json"


def test_unreadable_entry_is_a_miss(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    cache.put(LLM_NAMESPACE, {"a": 1}, "value")
    entry = next((tmp_path / LLM_NAMESPACE).iterdir())

    entry.write_text("{not json")
    assert cache.get(LLM_NAMESPACE, {"a": 1}) is None

    entry.write_text("[1, 2]")
    assert cache.get(LLM_NAMESPACE, {"a": 1}) is None


def test_entry_file_holds_the_key(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)

    cache.put(LLM_NAMESPACE, {"model": "fake-small"}, "value")

    entry = next((tmp_path / LLM_NAMESPACE).iterdir())
    assert '"model": "fake-small"' in entry.read_text()


def test_concurrent_puts_and_gets(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)

    def work(index: int) -> object:
        key = {"n": index % 5}
        cache.put(LLM_NAMESPACE, key, {"n": index % 5})
        return cache.get(LLM_NAMESPACE, key)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(work, range(200)))

    assert results == [{"n": index % 5} for index in range(200)]
    assert len(list((tmp_path / LLM_NAMESPACE).iterdir())) == 5


def test_search_key_ignores_pass_cluster_purpose_and_domain_order() -> None:
    discovery = make_query()
    followup = make_query(
        include_domains=["a.example", "b.example"],
        search_pass=SearchPass.FOLLOWUP,
        cluster_id="k1",
        purpose=QueryPurpose.COST,
    )

    assert search_key("exa", discovery) == search_key("exa", followup)


def test_search_key_changes_with_what_changes_the_results() -> None:
    base = search_key("exa", make_query())

    assert search_key("other", make_query()) != base
    assert search_key("exa", make_query(text="another query")) != base
    assert search_key("exa", make_query(include_domains=[])) != base
    assert search_key("exa", make_query(start_published_date=date(2024, 1, 1))) != base
    assert search_key("exa", make_query(start_published_date=None)) != base
    assert search_key("exa", make_query(num_results=5)) != base


def test_llm_key_changes_with_model_effort_prompts_and_schema() -> None:
    base = llm_key("fake-small", "low", "system", "user", Answer)

    assert llm_key("fake-small", "low", "system", "user", Answer) == base
    assert llm_key("fake-large", "low", "system", "user", Answer) != base
    assert llm_key("fake-small", None, "system", "user", Answer) != base
    assert llm_key("fake-small", "low", "other system", "user", Answer) != base
    assert llm_key("fake-small", "low", "system", "other user", Answer) != base
    assert llm_key("fake-small", "low", "user", "system", Answer) != base
    assert llm_key("fake-small", "low", "system", "user", LongerAnswer) != base


def test_keys_work_with_the_cache(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    answer = Answer(text="hello")
    key = llm_key("fake-small", "low", "system", "user", Answer)

    cache.put(LLM_NAMESPACE, key, answer.model_dump())
    cache.put(SEARCH_NAMESPACE, search_key("exa", make_query()), [])

    cached = cache.get(LLM_NAMESPACE, key)
    assert Answer.model_validate(cached) == answer
    assert cache.get(SEARCH_NAMESPACE, search_key("exa", make_query())) == []
