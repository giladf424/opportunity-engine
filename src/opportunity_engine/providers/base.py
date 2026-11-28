"""Provider interfaces and the errors that providers raise."""

from typing import Protocol

from pydantic import BaseModel

from opportunity_engine.models import SearchQuery, SearchResult, Usage


class LLMError(Exception):
    """An LLM call returned no usable answer: a refusal, a cut-off or an invalid answer.

    `usage` holds what the failed call cost.
    """

    def __init__(self, message: str, usage: Usage | None = None) -> None:
        super().__init__(message)
        self.usage = usage if usage is not None else Usage()


class SearchError(Exception):
    """A search request failed."""


class CacheMissError(Exception):
    """A replayed search or LLM call has no entry in the cache."""


class MissingKeyError(Exception):
    """A provider needs an API key that is not in the settings."""


class SearchProvider(Protocol):
    """Runs a search and returns the pages with their text, and the usage of the call."""

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]: ...


class LLMProvider(Protocol):
    """Runs one LLM call and returns a validated instance of `schema`, and the usage."""

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]: ...


class EmbeddingProvider(Protocol):
    """Returns one vector per text, in the order of the texts."""

    def embed(self, texts: list[str]) -> list[list[float]]: ...
