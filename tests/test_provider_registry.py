"""Tests for the provider registry. No provider is called."""

from pathlib import Path

import pytest

from opportunity_engine.cache import DiskCache
from opportunity_engine.config import RunConfig, Settings, load_run_config, load_settings
from opportunity_engine.models import Usage
from opportunity_engine.providers.anthropic import AnthropicLLMProvider
from opportunity_engine.providers.base import CacheMissError, MissingKeyError
from opportunity_engine.providers.cached import CachedLLMProvider, CachedSearchProvider
from opportunity_engine.providers.fastembed import FastembedProvider
from opportunity_engine.providers.registry import (
    build_embedding_provider,
    build_llm_provider,
    build_providers,
    build_replay_providers,
    build_search_provider,
)

ROOT = Path(__file__).parent.parent


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(ROOT / "configs" / "run.default.yaml")


@pytest.fixture
def cache(tmp_path: Path) -> DiskCache:
    return DiskCache(tmp_path / "cache")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=test-anthropic-key\nEXA_API_KEY=test-exa-key\n")
    return load_settings(env_file)


@pytest.fixture
def no_keys(tmp_path: Path) -> Settings:
    env_file = tmp_path / "empty.env"
    env_file.write_text("ANTHROPIC_API_KEY=\n")
    return load_settings(env_file)


def with_search(run: RunConfig, **changes: object) -> RunConfig:
    return run.model_copy(update={"search": run.search.model_copy(update=changes)})


def test_live_search_provider_sits_behind_the_cache(
    run: RunConfig, settings: Settings, cache: DiskCache
) -> None:
    provider = build_search_provider(run, settings, cache)

    assert isinstance(provider, CachedSearchProvider)


def test_live_search_provider_needs_a_key(
    run: RunConfig, no_keys: Settings, cache: DiskCache
) -> None:
    with pytest.raises(MissingKeyError, match="EXA_API_KEY is not set"):
        build_search_provider(run, no_keys, cache)


def test_replay_search_provider_needs_no_key(
    run: RunConfig, no_keys: Settings, cache: DiskCache
) -> None:
    provider = build_search_provider(with_search(run, replay=True), no_keys, cache)

    assert isinstance(provider, CachedSearchProvider)


def test_unknown_search_provider(run: RunConfig, settings: Settings, cache: DiskCache) -> None:
    with pytest.raises(ValueError, match="unknown search provider: other"):
        build_search_provider(with_search(run, provider="other"), settings, cache)


def test_llm_provider_sits_behind_the_cache(
    run: RunConfig, settings: Settings, cache: DiskCache
) -> None:
    provider = build_llm_provider("anthropic", run, settings, cache)

    assert isinstance(provider, CachedLLMProvider)


def test_llm_provider_without_the_llm_cache(
    run: RunConfig, settings: Settings, cache: DiskCache
) -> None:
    uncached = run.model_copy(update={"llm_cache": False})

    provider = build_llm_provider("anthropic", uncached, settings, cache)

    assert isinstance(provider, AnthropicLLMProvider)


def test_llm_provider_needs_a_key(run: RunConfig, no_keys: Settings, cache: DiskCache) -> None:
    with pytest.raises(MissingKeyError, match="ANTHROPIC_API_KEY is not set"):
        build_llm_provider("anthropic", run, no_keys, cache)


def test_unknown_llm_provider(run: RunConfig, settings: Settings, cache: DiskCache) -> None:
    with pytest.raises(ValueError, match="unknown LLM provider: fake"):
        build_llm_provider("fake", run, settings, cache)


def test_embedding_provider(run: RunConfig) -> None:
    assert isinstance(build_embedding_provider(run), FastembedProvider)


def test_unknown_embedding_provider(run: RunConfig) -> None:
    other = run.model_copy(
        update={"embedding": run.embedding.model_copy(update={"provider": "other"})}
    )

    with pytest.raises(ValueError, match="unknown embedding provider: other"):
        build_embedding_provider(other)


def test_build_providers_makes_one_llm_provider_per_name(
    run: RunConfig, settings: Settings, cache: DiskCache
) -> None:
    providers = build_providers(run, settings, cache)

    assert isinstance(providers.search, CachedSearchProvider)
    assert isinstance(providers.embedder, FastembedProvider)
    assert list(providers.llm) == ["anthropic"]
    assert isinstance(providers.llm["anthropic"], CachedLLMProvider)


def test_replay_providers_read_only_the_cache(run: RunConfig, cache: DiskCache) -> None:
    providers = build_replay_providers(run, cache)

    assert isinstance(providers.search, CachedSearchProvider)
    assert isinstance(providers.embedder, FastembedProvider)
    assert list(providers.llm) == ["anthropic"]
    with pytest.raises(CacheMissError):
        providers.llm["anthropic"].complete("system", "user", Usage, "claude-haiku-5-5", "low")


def test_replay_providers_reject_an_unknown_search_provider(
    run: RunConfig, cache: DiskCache
) -> None:
    with pytest.raises(ValueError, match="unknown search provider: other"):
        build_replay_providers(with_search(run, provider="other"), cache)
