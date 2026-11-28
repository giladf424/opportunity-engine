"""Providers that answer from the on-disk cache before calling a real provider."""

from pydantic import BaseModel, TypeAdapter, ValidationError

from opportunity_engine.cache import LLM_NAMESPACE, SEARCH_NAMESPACE, DiskCache, llm_key, search_key
from opportunity_engine.models import SearchQuery, SearchResult, Usage
from opportunity_engine.providers.base import CacheMissError, LLMProvider, SearchProvider

_RESULTS = TypeAdapter(list[SearchResult])


class CachedSearchProvider:
    """Answers a search from the cache, and calls `inner` on a miss.

    `provider_name` is the name the entries are stored under. With `inner` set to None
    the provider only replays the cache, and a miss raises CacheMissError.
    """

    def __init__(self, inner: SearchProvider | None, cache: DiskCache, provider_name: str) -> None:
        self._inner = inner
        self._cache = cache
        self._provider_name = provider_name

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        """Return the results and the usage. A cache hit costs nothing."""
        key = search_key(self._provider_name, query)
        cached = self._cache.get(SEARCH_NAMESPACE, key)
        if cached is not None:
            try:
                return _RESULTS.validate_python(cached), Usage(cached_calls=1)
            except ValidationError:
                pass
        if self._inner is None:
            raise CacheMissError(f"no cached {self._provider_name} results for: {query.text}")
        results, usage = self._inner.search(query)
        self._cache.put(SEARCH_NAMESPACE, key, _RESULTS.dump_python(results, mode="json"))
        return results, usage


class CachedLLMProvider:
    """Answers an LLM call from the cache, and calls `inner` on a miss.

    With `inner` set to None the provider only replays the cache, and a miss raises
    CacheMissError.
    """

    def __init__(self, inner: LLMProvider | None, cache: DiskCache) -> None:
        self._inner = inner
        self._cache = cache

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        """Return the answer and the usage. A cache hit costs nothing."""
        key = llm_key(model, effort, system, user, schema)
        cached = self._cache.get(LLM_NAMESPACE, key)
        if cached is not None:
            try:
                return schema.model_validate(cached), Usage(cached_calls=1)
            except ValidationError:
                pass
        if self._inner is None:
            raise CacheMissError(f"no cached answer for a {schema.__name__} call on {model}")
        answer, usage = self._inner.complete(system, user, schema, model, effort)
        self._cache.put(LLM_NAMESPACE, key, answer.model_dump(mode="json"))
        return answer, usage
