# Architecture

This document describes how the code is built: the pipeline stages, the modules, the
interfaces, the data models and the run folder. What the system must do is in
[REQUIREMENTS.md](REQUIREMENTS.md). The reasons for the design choices are in
[DECISIONS.md](DECISIONS.md).

Status: this is the approved design. Only the package scaffold exists so far (the package
version and a CLI with `--version`). This document is updated in the same change as the
code it describes.

## Overview

The core is a Python library with one entry function:

```python
run_discovery(config: RunConfig, progress: ProgressCallback | None = None) -> list[OpportunityCard]
```

The CLI and the demo notebook are thin wrappers around this function. The pipeline is a
fixed sequence of stages in plain Python. Every external service (search, LLM, embeddings)
sits behind an interface, and the config selects the implementation for each stage.

## Pipeline stages

| # | Stage | Input | Output | Provider |
| --- | --- | --- | --- | --- |
| 1 | Query generation | sector config | search queries | none |
| 2 | Search pass 1 | queries | pages with text | `SearchProvider` |
| 3 | Extraction | one page | pain statements with verified quotes | `LLMProvider` |
| 4 | Clustering | all statements | clusters with a canonical statement | `EmbeddingProvider`, `LLMProvider` |
| 5 | Search pass 2 | top K clusters | targeted pages per cluster | `LLMProvider`, `SearchProvider` |
| 6 | Solutions and cost check | cluster and its pages | existing solutions, solution gap, cost signal | `LLMProvider` |
| 7 | Card synthesis and gates | cluster and its check | candidate cards, each passed or rejected | `LLMProvider` |
| 8 | Ranking | passed candidates | ranked cards, cut at `max_cards` | `Ranker` |
| 9 | Output | ranked cards | `cards.json` and `summary.md` | none |

Notes:

- Stage 1 builds queries from the taxonomy and the query templates in the sector config.
  About half of the queries are restricted to the seed domains.
- Stage 3 drops every statement whose quote is not found in the page text.
- Stage 4 uses agglomerative clustering with a distance threshold from the config.
- Stage 5 asks an LLM for 2 existing-solutions queries per cluster, plus 1 cost query when
  the cluster has no quantified cost signal.
- Stage 7 counts independent sources by grouping evidence items that share a domain or
  have near-duplicate page text, then applies the card gates.
- Stages 3 and 6 run their LLM calls in a thread pool. The worker limit is set in the
  config.

## Repository layout

```
opportunity-engine/
  README.md  CHANGELOG.md  CLAUDE.md  CONTEXT.md
  pyproject.toml  uv.lock  .python-version
  .env.example  .gitignore  .pre-commit-config.yaml
  .github/workflows/ci.yml
  docs/
    ARCHITECTURE.md  REQUIREMENTS.md  DECISIONS.md  report.md
  configs/
    run.default.yaml
    sectors/polymers.yaml
    ground_truth/polymers.yaml
  src/opportunity_engine/
    models.py
    config.py
    pipeline.py
    stages/
    ranking.py
    providers/
    prompts/
    cache.py
    runstore.py
    costs.py
    evaluation/
    cli.py
  tests/
  notebooks/demo.ipynb
  data/sample_run/
  runs/      (git-ignored)
  .cache/    (git-ignored)
```

## Modules

| Module | Responsibility |
| --- | --- |
| `models.py` | The Pydantic data models passed between stages and written to disk. |
| `config.py` | The run config, the sector config, and the settings read from `.env`. |
| `pipeline.py` | `run_discovery`: the stage order, the progress callback and the budget stop. |
| `stages/` | One module per stage: `queries`, `search`, `extract`, `cluster`, `solutions`, `cards`. A stage is a function from input models to output models. |
| `ranking.py` | The `Ranker` interface and the evidence ranker. |
| `providers/` | The provider interfaces and their implementations, plus the registry that maps a config name to a class. |
| `prompts/` | One prompt file per LLM stage. |
| `cache.py` | The on-disk cache for search results and LLM responses. |
| `runstore.py` | Reading and writing the run folder. |
| `costs.py` | Usage tracking per stage and the spend estimate. |
| `evaluation/` | Recall, consistency and ablations, computed from run folders. |
| `cli.py` | The command line wrapper. |

Dependencies point one way: `cli` and the notebook call `pipeline`, `pipeline` calls
`stages`, and `stages` call `providers` through the interfaces. `models` and `config` are
imported by all of them and import none of them.

## Interfaces

| Interface | Method | Phase 1 implementations |
| --- | --- | --- |
| `SearchProvider` | `search(query: SearchQuery) -> list[SearchResult]` | Exa, replay (reads the cache only) |
| `LLMProvider` | `complete(prompt, schema, model, effort) -> tuple[T, Usage]` | Anthropic. OpenAI-compatible endpoint as a stretch goal. |
| `EmbeddingProvider` | `embed(texts: list[str]) -> list[list[float]]` | fastembed with `bge-small-en-v1.5` |
| `Ranker` | `rank(cards: list[OpportunityCard]) -> list[OpportunityCard]` | evidence formula |

- `LLMProvider.complete` takes a Pydantic class as `schema` and returns a validated
  instance of it, so every LLM stage has typed output.
- The run config names the provider and the model for each stage.
- The sector config is a Pydantic model with the taxonomy, the query templates, the seed
  domains, the source-type map and the sector tags. A new sector is a new config file.

## Data models

| Model | Holds |
| --- | --- |
| `SearchQuery` | query text, domain filter, date filter, the pass it belongs to |
| `SearchResult` | URL, domain, title, published date, retrieved time, page text |
| `PainStatement` | statement, actor, process, cost, quote, source URL, source type |
| `Cluster` | canonical statement, actor, process, cost, member statements, preliminary score |
| `SolutionCheck` | existing solutions, solution gap, cost signal, for one cluster |
| `EvidenceItem` | URL, domain, quote, published date, source type, retrieved time |
| `CostSignal` | level (quantified, qualitative, none), text, evidence reference |
| `ExistingSolution` | name, URL, type, gap |
| `ScoreBreakdown` | the three components, the weights and the total |
| `OpportunityCard` | the card fields listed in CONTEXT.md 3.12 |
| `RunMetadata` | run id, timestamp, config hash, models, schema version |
| `Usage` | input tokens, output tokens, cost and time for one call or one stage |

The JSON schemas of the deliverable are exported from these models.

## Run folder

```
runs/<run_id>/
  config.yaml            snapshot of the run config and the sector config
  01_queries.jsonl
  02_pages.jsonl         URL and metadata; the page text stays in the cache
  03_statements.jsonl
  04_clusters.jsonl
  05_pass2_pages.jsonl
  06_checks.jsonl
  07_candidates.jsonl    every candidate, with the gate that rejected it
  cards.json
  summary.md
  usage.json             tokens, cost and time per stage
```

Each JSONL line is one Pydantic model. The final run is copied to `data/sample_run/` and
committed, without page text.

## Cache

- Search results are cached by provider and query. LLM responses are cached by model and
  prompt hash.
- The cache lives in `.cache/`, is shared by all runs, and is git-ignored.
- A run with a full cache makes no API call and gives an identical `cards.json`.
- The LLM cache can be turned off for a run while the search cache stays on. The
  consistency metric uses this.

## Extension points for phase 2

| Phase 2 feature | Where it plugs in |
| --- | --- |
| Another sector | a new file in `configs/sectors/` |
| Cross-sector check | a new stage that uses the `sector_tags` of a card |
| Technology Scouting | new stages on the same models, providers and cache |
| Opportunity Scoring | a new `Ranker` implementation |
| Web UI | calls `run_discovery` with a progress callback and reads run folders |
| Agentic search | another query planner in stage 5 |
| Relevance filter | a new stage between stages 2 and 3 |
| Local or open-weight models | another `LLMProvider` implementation |
