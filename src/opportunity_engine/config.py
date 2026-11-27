"""Run config, sector config, settings read from `.env`, YAML loaders and the config hash."""

import hashlib
import json
import math
import string
from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from opportunity_engine.models import NonEmptyStr, RunMetadata, SourceType, StrictModel

_PATH_FIELDS = {"sector_file", "runs_dir", "cache_dir"}


class SearchConfig(StrictModel):
    """Search provider selection.

    With `replay` on, searches are answered only from the cache entries of `provider`,
    and no search request is sent. With `corroboration` on, search pass 2 adds one
    corroboration query for each top-K cluster that has fewer evidence sites than
    `min_independent_sources`.
    """

    provider: NonEmptyStr
    replay: bool
    corroboration: bool


class EmbeddingConfig(StrictModel):
    """Embedding provider and model selection."""

    provider: NonEmptyStr
    model: NonEmptyStr


class StageLLM(StrictModel):
    """LLM selection for one stage. An `effort` of None means the default of the model."""

    provider: NonEmptyStr
    model: NonEmptyStr
    effort: NonEmptyStr | None = None


class LLMStages(StrictModel):
    """LLM selection for each stage that calls an LLM."""

    extraction: StageLLM
    cluster_statement: StageLLM
    venture_fit: StageLLM
    pass2_queries: StageLLM
    pass2_reading: StageLLM
    solutions_check: StageLLM
    card_grouping: StageLLM
    synthesis: StageLLM


class Limits(StrictModel):
    """Size, cost and concurrency limits of a run.

    A page longer than `max_chunk_chars` is sent to extraction in several parts. An
    excerpt longer than `max_quote_chars` is cut to its leading whole sentences, and one
    shorter than `min_quote_chars` is rejected. The canonical statement call of a cluster
    sees at most `max_cluster_members` of its members. The summary lists at most
    `max_leads` single-source leads. The first `fit_candidates` clusters get a
    venture-fit label, and a cluster labeled not addressable or not specific is left out
    of search pass 2 and fails a card gate. 0 turns the label and its gates off.
    """

    results_per_query: int = Field(gt=0)
    top_k_clusters: int = Field(gt=0)
    fit_candidates: int = Field(ge=0)
    max_cards: int = Field(gt=0)
    max_cost_usd: float = Field(gt=0.0)
    min_page_chars: int = Field(ge=0)
    workers: int = Field(gt=0)
    discovery_start_date: date
    max_chunk_chars: int = Field(gt=0)
    min_quote_chars: int = Field(gt=0)
    max_quote_chars: int = Field(gt=0)
    max_cluster_members: int = Field(gt=1)
    max_leads: int = Field(ge=0)

    @model_validator(mode="after")
    def _quote_limits_are_ordered(self) -> Self:
        if self.min_quote_chars > self.max_quote_chars:
            raise ValueError("min_quote_chars must not be above max_quote_chars")
        return self


class ClusterLinkage(StrEnum):
    """How agglomerative clustering measures the distance between two groups."""

    AVERAGE = "average"
    COMPLETE = "complete"
    SINGLE = "single"


class Thresholds(StrictModel):
    """Thresholds for clustering, near-duplicate grouping and the card gates.

    Two groups of statements are merged while their `cluster_linkage` distance (cosine)
    is at most `cluster_distance`. Two evidence pages are near-duplicates when the share
    of the word 5-grams of the shorter page that also occur in the other page is at
    least `near_duplicate_overlap`. At most `max_paper_sources` academic papers count
    toward the source gate and the score of a candidate, and `min_independent_sources`
    is compared with that counted number.
    """

    cluster_distance: float = Field(gt=0.0, le=2.0)
    cluster_linkage: ClusterLinkage
    near_duplicate_overlap: float = Field(gt=0.0, le=1.0)
    min_independent_sources: int = Field(ge=1)
    max_paper_sources: int = Field(ge=0)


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


class LLMPrice(StrictModel):
    """Price of one LLM in USD per 1M tokens.

    The optional long-prompt tier applies to a call whose input is longer than
    `long_prompt_tokens`.
    """

    input_per_mtok: float = Field(ge=0.0)
    output_per_mtok: float = Field(ge=0.0)
    long_prompt_tokens: int | None = Field(default=None, gt=0)
    long_input_per_mtok: float | None = Field(default=None, ge=0.0)
    long_output_per_mtok: float | None = Field(default=None, ge=0.0)

    @model_validator(mode="after")
    def _long_tier_is_complete(self) -> Self:
        tier = (self.long_prompt_tokens, self.long_input_per_mtok, self.long_output_per_mtok)
        if any(value is None for value in tier) and any(value is not None for value in tier):
            raise ValueError("the long-prompt tier needs all three long fields")
        return self


class Prices(StrictModel):
    """Prices used for the spend estimate.

    `llm` maps a model name to its price, and `search` maps a search provider name to
    its price in USD per request.
    """

    llm: dict[str, LLMPrice]
    search: dict[str, float]


class RunConfig(StrictModel):
    """Everything that defines a run, except the sector content and the API keys.

    With `group_duplicate_cards` on, one LLM call groups the passed candidates that
    describe the same problem, and only the best of each group becomes a card.
    """

    sector_file: Path
    runs_dir: Path
    cache_dir: Path
    search: SearchConfig
    embedding: EmbeddingConfig
    llm: LLMStages
    limits: Limits
    thresholds: Thresholds
    weights: ScoreWeights
    prices: Prices
    llm_cache: bool
    group_duplicate_cards: bool

    @model_validator(mode="after")
    def _every_paid_name_has_a_price(self) -> Self:
        stages = (
            self.llm.extraction,
            self.llm.cluster_statement,
            self.llm.venture_fit,
            self.llm.pass2_queries,
            self.llm.pass2_reading,
            self.llm.solutions_check,
            self.llm.card_grouping,
            self.llm.synthesis,
        )
        missing = sorted({stage.model for stage in stages} - set(self.prices.llm))
        if missing:
            raise ValueError(f"models without a price: {', '.join(missing)}")
        if self.search.provider not in self.prices.search:
            raise ValueError(f"search provider without a price: {self.search.provider}")
        return self


STAGE_PLACEHOLDER = "stage"


def template_has_stage(template: str) -> bool:
    """Return True when a query template contains the `{stage}` placeholder."""
    return any(field == STAGE_PLACEHOLDER for _, field, _, _ in string.Formatter().parse(template))


class SectorConfig(StrictModel):
    """Sector-specific content: taxonomy, query templates, sources and tags.

    A query template may contain the `{stage}` placeholder, which is filled with each
    value-chain stage. A template without it is one query as written. `seed_groups` maps
    a group name to its seed domains. Each query text is searched once per group, with
    the domains of the group as the filter, so one strong group cannot take the results
    of the others.
    """

    name: NonEmptyStr
    description: NonEmptyStr
    value_chain_stages: list[NonEmptyStr] = Field(min_length=1)
    query_templates: list[NonEmptyStr] = Field(min_length=1)
    seed_groups: dict[NonEmptyStr, list[NonEmptyStr]] = Field(min_length=1)
    source_types: dict[str, SourceType]
    sector_tags: list[NonEmptyStr] = Field(min_length=1)

    @model_validator(mode="after")
    def _seed_groups_are_valid(self) -> Self:
        empty = sorted(name for name, domains in self.seed_groups.items() if not domains)
        if empty:
            raise ValueError(f"seed groups without a domain: {', '.join(empty)}")
        domains = [domain for group in self.seed_groups.values() for domain in group]
        repeated = sorted({domain for domain in domains if domains.count(domain) > 1})
        if repeated:
            raise ValueError(f"seed domains listed more than once: {', '.join(repeated)}")
        missing = sorted(set(domains) - set(self.source_types))
        if missing:
            raise ValueError(f"seed domains without a source type: {', '.join(missing)}")
        return self

    @model_validator(mode="after")
    def _templates_use_only_the_stage_placeholder(self) -> Self:
        for template in self.query_templates:
            try:
                fields = [field for _, field, _, _ in string.Formatter().parse(template)]
            except ValueError as error:
                raise ValueError(f"query template with unbalanced braces: {template}") from error
            unknown = sorted({field for field in fields if field not in (None, STAGE_PLACEHOLDER)})
            if unknown:
                raise ValueError(f"query template with an unknown placeholder: {template}")
        return self

    def source_type_for(self, domain: str) -> SourceType | None:
        """Return the source type of a domain, or None when the domain is not listed.

        A listed domain also covers its subdomains. When several listed domains match,
        the longest one wins.
        """
        host = domain.lower()
        matches = [
            listed
            for listed in self.source_types
            if host == listed.lower() or host.endswith("." + listed.lower())
        ]
        if not matches:
            return None
        return self.source_types[max(matches, key=len)]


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


def run_metadata(
    run: RunConfig, sector: SectorConfig, run_id: str, timestamp: datetime
) -> RunMetadata:
    """Return the run metadata stored on every card of a run.

    `models` maps each LLM stage and `embedding` to its model name.
    """
    models = {name: stage.model for name, stage in run.llm}
    models["embedding"] = run.embedding.model
    return RunMetadata(
        run_id=run_id,
        timestamp=timestamp,
        config_hash=config_hash(run, sector),
        models=models,
    )
