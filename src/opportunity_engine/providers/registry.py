"""Builds the providers that the run config names."""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import SecretStr

from opportunity_engine.cache import DiskCache
from opportunity_engine.config import RunConfig, Settings
from opportunity_engine.providers import exa
from opportunity_engine.providers.anthropic import AnthropicLLMProvider
from opportunity_engine.providers.base import (
    EmbeddingProvider,
    LLMProvider,
    MissingKeyError,
    SearchProvider,
)
from opportunity_engine.providers.cached import CachedLLMProvider, CachedSearchProvider
from opportunity_engine.providers.exa import ExaSearchProvider
from opportunity_engine.providers.fastembed import FastembedProvider

ANTHROPIC = "anthropic"
FASTEMBED = "fastembed"


def _key(secret: SecretStr | None, name: str) -> str:
    """Return the value of an API key. A missing or empty key raises MissingKeyError."""
    value = secret.get_secret_value() if secret is not None else ""
    if not value:
        raise MissingKeyError(f"{name} is not set in the env file")
    return value


def _replay_search_provider(run: RunConfig, cache: DiskCache) -> SearchProvider:
    """Return a search provider that reads only the cache entries of the run's provider."""
    name = run.search.provider
    if name != exa.PROVIDER_NAME:
        raise ValueError(f"unknown search provider: {name}")
    return CachedSearchProvider(None, cache, name)


def build_search_provider(run: RunConfig, settings: Settings, cache: DiskCache) -> SearchProvider:
    """Return the search provider of a run, behind the search cache.

    In replay mode the provider reads only the cache and needs no API key.
    """
    if run.search.replay:
        return _replay_search_provider(run, cache)
    name = run.search.provider
    if name != exa.PROVIDER_NAME:
        raise ValueError(f"unknown search provider: {name}")
    inner = ExaSearchProvider(_key(settings.exa_api_key, "EXA_API_KEY"), run.prices)
    return CachedSearchProvider(inner, cache, name)


def build_llm_provider(
    name: str, run: RunConfig, settings: Settings, cache: DiskCache
) -> LLMProvider:
    """Return the LLM provider with the given name.

    The provider sits behind the LLM cache, unless the run turns the LLM cache off.
    """
    if name != ANTHROPIC:
        raise ValueError(f"unknown LLM provider: {name}")
    inner = AnthropicLLMProvider(_key(settings.anthropic_api_key, "ANTHROPIC_API_KEY"), run.prices)
    return CachedLLMProvider(inner, cache) if run.llm_cache else inner


def build_embedding_provider(run: RunConfig) -> EmbeddingProvider:
    """Return the embedding provider of a run. Its model files live in the cache folder."""
    name = run.embedding.provider
    if name != FASTEMBED:
        raise ValueError(f"unknown embedding provider: {name}")
    return FastembedProvider(run.embedding.model, run.cache_dir / FASTEMBED)


@dataclass(frozen=True)
class ProviderSet:
    """The providers of one run. `llm` maps a provider name to its LLM provider."""

    search: SearchProvider
    embedder: EmbeddingProvider
    llm: Mapping[str, LLMProvider]


def _llm_names(run: RunConfig) -> list[str]:
    """Return the provider names that the LLM stages of a run config name."""
    return sorted({stage.provider for _, stage in run.llm})


def build_providers(run: RunConfig, settings: Settings, cache: DiskCache) -> ProviderSet:
    """Return the search provider, the embedding provider and one LLM provider for each
    provider name that an LLM stage of the run config names."""
    names = _llm_names(run)
    return ProviderSet(
        search=build_search_provider(run, settings, cache),
        embedder=build_embedding_provider(run),
        llm={name: build_llm_provider(name, run, settings, cache) for name in names},
    )


def build_replay_providers(run: RunConfig, cache: DiskCache) -> ProviderSet:
    """Return providers that answer every search and every LLM call only from the cache.

    No request is sent and no API key is needed. A search or an LLM call that is not in
    the cache raises CacheMissError, so a run with these providers cannot cost anything.
    The embedding provider is the local one of the run config.
    """
    return ProviderSet(
        search=_replay_search_provider(run, cache),
        embedder=build_embedding_provider(run),
        llm={name: CachedLLMProvider(None, cache) for name in _llm_names(run)},
    )
