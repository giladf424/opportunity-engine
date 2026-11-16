"""Run config, sector config, settings read from `.env`, YAML loaders and the config hash."""

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from opportunity_engine.models import NonEmptyStr, SourceType, StrictModel

_PATH_FIELDS = {"sector_file", "runs_dir", "cache_dir"}


class SearchConfig(StrictModel):
    """Search provider selection."""

    provider: NonEmptyStr


class EmbeddingConfig(StrictModel):
    """Embedding provider and model selection."""

    provider: NonEmptyStr
    model: NonEmptyStr


class StageLLM(StrictModel):
    """LLM selection for one stage. An `effort` of None means the provider default."""

    provider: NonEmptyStr
    model: NonEmptyStr
    effort: NonEmptyStr | None = None


class LLMStages(StrictModel):
    """LLM selection for each stage that calls an LLM."""

    extraction: StageLLM
    cluster_statement: StageLLM
    pass2_queries: StageLLM
    solutions_check: StageLLM
    synthesis: StageLLM


class Limits(StrictModel):
    """Size, cost and concurrency limits of a run."""

    results_per_query: int = Field(gt=0)
    top_k_clusters: int = Field(gt=0)
    max_cards: int = Field(gt=0)
    max_cost_usd: float = Field(gt=0.0)
    workers: int = Field(gt=0)
    discovery_lookback_years: int = Field(gt=0)


class Thresholds(StrictModel):
    """Thresholds for clustering, near-duplicate grouping and the card gates."""

    cluster_distance: float = Field(gt=0.0, le=2.0)
    near_duplicate_overlap: float = Field(gt=0.0, le=1.0)
    min_independent_sources: int = Field(ge=1)


class ScoreWeights(StrictModel):
    """Weights of the three score components. They sum to 1."""

    sources: float = Field(ge=0.0)
    cost: float = Field(ge=0.0)
    gap: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _sum_is_one(self) -> Self:
        if not math.isclose(self.sources + self.cost + self.gap, 1.0, abs_tol=1e-9):
            raise ValueError("score weights must sum to 1")
        return self


class RunConfig(StrictModel):
    """Everything that defines a run, except the sector content and the API keys."""

    sector_file: Path
    runs_dir: Path
    cache_dir: Path
    search: SearchConfig
    embedding: EmbeddingConfig
    llm: LLMStages
    limits: Limits
    thresholds: Thresholds
    weights: ScoreWeights
    llm_cache: bool


class SectorConfig(StrictModel):
    """Sector-specific content: taxonomy, query templates, sources and tags."""

    name: NonEmptyStr
    description: NonEmptyStr
    value_chain_stages: list[NonEmptyStr] = Field(min_length=1)
    query_templates: list[NonEmptyStr] = Field(min_length=1)
    seed_domains: list[NonEmptyStr] = Field(min_length=1)
    source_types: dict[str, SourceType]
    sector_tags: list[NonEmptyStr] = Field(min_length=1)

    @model_validator(mode="after")
    def _seed_domains_have_a_source_type(self) -> Self:
        missing = sorted(set(self.seed_domains) - set(self.source_types))
        if missing:
            raise ValueError(f"seed domains without a source type: {', '.join(missing)}")
        return self


class Settings(BaseSettings):
    """API keys, read only from the `.env` file. Shell environment variables are ignored."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    anthropic_api_key: SecretStr | None = None
    exa_api_key: SecretStr | None = None

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, dotenv_settings)


def _read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML file whose top level is a mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: the top level must be a mapping")
    return data


def load_run_config(path: Path) -> RunConfig:
    """Load and validate a run config file."""
    return RunConfig.model_validate(_read_yaml(path))


def load_sector_config(path: Path) -> SectorConfig:
    """Load and validate a sector config file."""
    return SectorConfig.model_validate(_read_yaml(path))


def load_settings(env_file: Path = Path(".env")) -> Settings:
    """Load the API keys from an env file. A missing file gives empty settings."""
    return Settings(_env_file=env_file)


def config_hash(run: RunConfig, sector: SectorConfig) -> str:
    """Return a stable hash of the run config and the sector config.

    The path fields of the run config are left out, so the hash does not depend on where
    the files live.
    """
    payload = {
        "run": run.model_dump(mode="json", exclude=_PATH_FIELDS),
        "sector": sector.model_dump(mode="json"),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]
