# Architecture

This document describes how the code is built: the pipeline stages, the modules, the
interfaces, the data models and the run folder. What the system must do is in
[REQUIREMENTS.md](REQUIREMENTS.md). The reasons for the design choices are in
[DECISIONS.md](DECISIONS.md). The detailed rules of a stage are in the docstrings of its
module and are not repeated here.

## Overview

The core is a Python library with one entry function:

```python
run_discovery(
    config: RunConfig,
    progress: ProgressCallback | None = None,
    *,
    providers: ProviderSet | None = None,
    run_id: str | None = None,
) -> list[OpportunityCard]
```

- `providers` holds the search provider, the embedding provider and the LLM providers
  by name. None builds them from the run config and `.env` (`build_providers` in the
  registry). Tests pass fake providers here.
- `run_id` names the run folder. None gives an id made of the start time.
- `progress` receives `ProgressEvent` models: a started and a finished event per step,
  and a call event after every search or LLM call. An event holds the step, its number,
  the calls done in the step, the estimated spend so far and, when finished, a one-line
  result. Call events come from worker threads, one at a time.

The CLI and the demo notebook are thin wrappers around this function. The pipeline is a
fixed sequence of stages in plain Python. Every external service (search, LLM, embeddings)
sits behind an interface, and the config selects the implementation for each stage.

## Pipeline stages

```mermaid
flowchart TD
    config[Sector config] --> s1[1 Query generation]
    s1 --> s2[2 Search pass 1]
    s2 --> s3[3 Extraction]
    s3 --> s4[4 Clustering]
    s4 --> s5[5 Venture fit]
    s5 --> s6[6 Search pass 2]
    s6 --> s7[7 Page read and solutions check]
    s4 --> s8
    s5 --> s8
    s7 --> s8[8 Gates, grouping and card synthesis]
    s8 --> s9[9 Ranking]
    s9 --> s10[10 cards.json and summary.md]
```

| # | Stage | Input | Output | Provider |
| --- | --- | --- | --- | --- |
| 1 | Query generation | sector config | search queries | none |
| 2 | Search pass 1 | queries | pages with text | `SearchProvider` |
| 3 | Extraction | one page | pain statements with verified excerpts | `LLMProvider` |
| 4 | Clustering | all statements | clusters with a canonical statement | `EmbeddingProvider`, `LLMProvider` |
| 5 | Venture fit | top clusters | a label per cluster, and the clusters selected for pass 2 | `LLMProvider` |
| 6 | Search pass 2 | selected clusters | targeted pages per cluster | `LLMProvider`, `SearchProvider` |
| 7 | Page read and solutions check | cluster and its pass-2 pages | page notes, existing solutions, solution gap, cost signal | `LLMProvider` (one model for the page read, one for the verdict) |
| 8 | Gates, grouping and card synthesis | clusters, their labels and checks, and the pages | candidates, each passed or rejected, the passed ones with header fields | `LLMProvider` (one model for the grouping, one for the synthesis) |
| 9 | Ranking | passed candidates | ranked cards, cut at `max_cards` | `Ranker` |
| 10 | Output | ranked cards | `cards.json` and `summary.md` | none |

For stages 1 to 8, the number is the prefix of the run files that the stage writes.
Progress events and `usage.json` use nine step names instead (`pipeline.STEPS`). Stages
1, 9 and 10 make no search or LLM call and have no step. Stages 6 and 7 have two steps
each (`pass2_queries` and `search_pass2`, `pass2_reading` and `solutions_check`), and
stage 8 is the step `synthesis`.

Notes:

- Stage 1 (`stages/queries.py`) builds the queries from the taxonomy and the query
  templates of the sector config. A template with the `{stage}` placeholder gives one
  text per value-chain stage, and a template without it gives one text as written. Each
  text becomes one query on the open web and one query per seed group, restricted to
  the domains of the group.
- Stage 2 (`stages/search.py`) runs the queries in a thread pool and returns a
  `SearchOutcome`: the results per query, the failed queries, and the number of results
  dropped for having less text than `min_page_chars`. A failed query is skipped, and the
  stage raises only when every query fails. Stage 6 uses the same function.
- Stage 3 (`stages/extract.py`, `prompts/extraction.md`) makes one LLM call per page,
  or per part of a page longer than `max_chunk_chars`. The page goes in the user
  message inside tags. The answer holds a page type and the pain points, each with 1 to
  3 excerpts and a cost level. `check_excerpt` matches every excerpt against the full
  page on normalized text and stores the span cut from the original page. A statement
  is kept when at least one excerpt passes. The page type of the LLM replaces the type
  of a listed domain only to demote the page to a lead-only type. The stage returns an
  `ExtractionOutcome`: the statements, the rejected and cut excerpts, the failed calls
  and the demoted pages.
- Stage 4 (`stages/cluster.py`, `prompts/cluster_statement.md`) embeds each statement
  as "statement Actor: x. Process: y." and groups the statements by agglomerative
  clustering on cosine distance. Each cluster gets the strongest cost level of its
  members, and a preliminary score from its evidence sites (`domains.site_of`) and
  that level. A cluster with two or more members gets one LLM call that writes the
  canonical statement, actor, process and cost, and sets `mixed`. A one-member cluster
  copies its member's fields. The cluster ids follow the order of preliminary score,
  size and first member.
- Stage 5 (`stages/fit.py`, `prompts/venture_fit.md`) makes one LLM call for each of
  the first `fit_candidates` clusters. The answer is two labels, each with a reason:
  whether a company could solve the problem (and whether it belongs to the sector), and
  whether the statement is one specific problem. `select_for_pass2` then takes the first
  `top_k_clusters` clusters with no "no" on either label. A cluster without a label can
  be selected.
- Stage 6 (`write_followup_queries` in `stages/queries.py`, `prompts/pass2_queries.md`)
  makes one LLM call for each selected cluster. The code decides which queries are
  wanted: 2 solutions queries, a cost query when the cost level is not quantified, and
  a corroboration query when `search.corroboration` is on and the cluster has fewer
  evidence sites than `min_independent_sources`. All queries are open web. Solutions
  queries have no date filter, and the others start at `discovery_start_date`. A failed
  call, or an answer with no solutions query, leaves the cluster with no pass 2.
- Stage 7 first reads the pages (`read_pages` in `stages/solutions.py`,
  `prompts/pass2_page.md`): one call per cluster, pass-2 page and page part. The answer
  notes whether the page states the same problem, a cost, and the named solutions, each
  with an excerpt that goes through `check_excerpt`. A cost or a solution whose excerpt
  fails is dropped. The answers for the parts of a page are merged into one `PageNote`
  per cluster and page, and the source type follows the stage 3 rule.
- Stage 7 then checks each cluster with at least one successful solutions query
  (`check_clusters`, `prompts/solutions_check.md`). The call sees the noted solutions
  and the excerpts that a cost may cite, not the pages. It returns the existing
  solutions, the solution gap, the cost signal and the unverified solutions. The code
  keeps a solution only when its URL is a page of the cluster with a noted solution,
  and a cost signal only when it cites a listed excerpt. The `SolutionCheck` also
  carries the evidence of pass 2: the problem and cost excerpts of the notes that count
  as evidence. A failed call leaves the cluster with no check.
- Stage 8 (`stages/cards.py`) takes the clusters, their labels and checks, and the
  pages of both passes. `build_candidates` merges the member and pass-2 evidence,
  counts the independent sources (`sources.py`: by site, an academic paper per page,
  merged on near-duplicate text) and the counted sources (at most `max_paper_sources`
  papers), and applies the card gates, with no LLM call. `group_duplicates` makes one
  call (`prompts/card_grouping.md`) on the passed candidates: in each group of the same
  problem the best-ranked one is kept and the others get the `duplicate` gate. Then
  `synthesize` makes one call per passed candidate (`prompts/card_synthesis.md`) for
  the title, the value-chain stage, the affected actors and `why_now`.
  `single_source_leads` picks the leads for the summary.
- Stage 9 (`ranking.py`) turns the passed candidates into `OpportunityCard` models,
  because a card cannot exist without a score. `EvidenceRanker` orders them by the
  score total, then the counted sources, then the cluster id, and the card id is the
  cluster id. `stages/cluster.py` takes the component values of its preliminary score
  from `ranking.py`.
- Stage 10 writes `cards.json`, and `summary.md` from `render_summary` (`summary.py`):
  the counts with the rejections per gate, the ranking table, one section per card, the
  clusters that a venture-fit label rejected and the single-source leads.
- Stages 2 to 8 run their calls in a thread pool, with the worker limit from the
  config. A call that raises `LLMError` in stages 3 to 8 is recorded as failed, its
  usage is still tracked, and the stage goes on. Everything a stage skipped, dropped,
  cut or failed on is written to `diagnostics.json`.

## Repository layout

```
opportunity-engine/
  README.md  CHANGELOG.md  CLAUDE.md  CONTEXT.md
  pyproject.toml  uv.lock  .python-version
  .env.example  .gitignore  .pre-commit-config.yaml
  .github/workflows/ci.yml
  .claude/             the Claude Code agent, hook and settings of the project
  docs/
    ARCHITECTURE.md  REQUIREMENTS.md  DECISIONS.md  PROMPT_HISTORY.md  RUN_LOG.md
    report.md  report.pdf   the project report and the PDF printed from it
    figures/                the charts of the report, copied from the notebook outputs
  configs/
    run.default.yaml
    sectors/polymers.yaml
    ground_truth/polymers.yaml
    ground_truth/polymers_pairs.yaml   statement pairs labeled same or different
  src/opportunity_engine/
    models.py
    config.py
    pipeline.py
    stages/
    ranking.py
    summary.py
    diagnostics.py
    providers/
    prompts/
    cache.py
    runstore.py
    costs.py
    domains.py
    sources.py
    evaluation/
    cli.py
  tests/
  scripts/build_report.py   turns docs/report.md into the HTML page the PDF is printed from
  notebooks/demo.ipynb
  data/sample_runs/    the final run and the cards of its two repeat runs
  runs/      (git-ignored)
  .cache/    (git-ignored)
```

## Modules

| Module | Responsibility |
| --- | --- |
| `models.py` | The Pydantic data models passed between stages and written to disk. |
| `config.py` | The run config, the sector config, and the settings read from `.env`. |
| `pipeline.py` | `run_discovery`: the stage order, the progress callback and the budget stop. |
| `stages/` | One module per stage: `queries` (the discovery queries and the follow-up queries of pass 2), `search` (both passes), `extract`, `cluster`, `fit` (the venture-fit label and the selection for pass 2), `solutions` (the pass-2 page read and the solutions and cost check), `cards`. A stage is a function from input models to output models. |
| `ranking.py` | The `Ranker` interface, the score function with its component values, and the evidence ranker. |
| `summary.py` | `render_summary`: the Markdown text of `summary.md`. `render_card`: the section of one card. |
| `diagnostics.py` | `RunDiagnostics`: per stage, what was skipped, dropped, cut or failed. |
| `providers/` | The provider interfaces (`base`), their implementations (`anthropic`, `exa`, `fastembed`), the cache wrappers (`cached`), and the `registry` that builds the providers a run config names, or the replay providers that read only the cache. |
| `prompts/` | One Markdown prompt file per LLM stage, loaded with `load_prompt(name)`. |
| `cache.py` | The on-disk cache for search results and LLM responses. |
| `runstore.py` | Reading and writing the run folder. |
| `costs.py` | Usage tracking per stage and the spend estimate. |
| `domains.py` | `site_of`: the registrable domain of a host, so subdomains count as their site. Uses the suffix list bundled with `tldextract`, with no network access. |
| `sources.py` | `group_sources`: groups evidence pages into independent sources by site and by near-duplicate text (word 5-grams). |
| `evaluation/` | The evaluation of a run, computed from its run folder with no paid call. `report` has the two entry functions: `propose` writes the files to fill in by hand, and `evaluate` returns an `EvaluationReport`. The other modules are one per metric: `matching` and `recall` (ground-truth matches, all, blind and in the cards), `review` (the top cards), `consistency` (the overlap of several runs), `quotes` (every card quote against the cached page text) and `ablations`. `pairs` and `ground_truth` hold the labeled statement pairs and the known pain points of a sector. |
| `cli.py` | The command line wrapper. `run` loads a run config, applies `--replay` and `--no-llm-cache`, calls `run_discovery` and prints the progress. `evaluate propose` and `evaluate report` wrap the two functions of `evaluation/report.py` for one run folder. An expected error (budget stop, cache miss in replay, missing key, existing run folder) gives one line and exit code 1. |

Dependencies point one way: `cli` and the notebook call `pipeline`, `pipeline` calls
`stages`, and `stages` call `providers` through the interfaces. `models` and `config` are
imported by all of them and import none of them, except that `config` imports `models`.

## Interfaces

| Interface | Method | Implementations |
| --- | --- | --- |
| `SearchProvider` | `search(query: SearchQuery) -> tuple[list[SearchResult], Usage]` | Exa, and replay of the Exa cache entries |
| `LLMProvider` | `complete(system, user, schema, model, effort) -> tuple[T, Usage]` | Anthropic, and replay of the cache entries |
| `EmbeddingProvider` | `embed(texts: list[str]) -> list[list[float]]` | fastembed with `bge-base-en-v1.5` |
| `Ranker` | `rank(candidates: list[Candidate]) -> list[OpportunityCard]` | evidence formula |

- `LLMProvider.complete` takes a Pydantic class as `schema` and returns a validated
  instance of it, so every LLM stage has typed output. The instructions go in `system`
  and the untrusted text (a page or a cluster) in `user`.
- A refusal, a cut-off answer or an answer that does not fit the schema raises
  `LLMError`, which carries the usage of the failed call. API errors are not caught.
- The Exa provider asks for the full page text, drops results without text, and retries
  a rate limit or a server error with a growing delay. Other failures raise
  `SearchError`.
- The cache is not part of the real providers. `CachedSearchProvider` and
  `CachedLLMProvider` wrap them, answer from the cache first, and report a cache hit as
  one cached call with no cost. When the run turns the LLM cache off, the registry
  returns the LLM provider without its wrapper.
- With `search.replay: true` the registry builds a `CachedSearchProvider` with no real
  provider behind it. It needs no API key, and a query that is not in the cache raises
  `CacheMissError`.
- `build_replay_providers` returns providers that read only the cache for searches and
  for LLM calls (`CachedLLMProvider` with no real provider behind it). A miss raises
  `CacheMissError` and stops the run, so such a run sends no request and needs no API
  key. The CLI flag `--replay` and the notebook use it. The flag cannot be combined
  with `--no-llm-cache`.
- The fastembed model is loaded on the first call, and its files live in
  `.cache/fastembed/`.
- The run config names the provider, the model and the effort for each of the eight LLM
  stages: `extraction`, `cluster_statement`, `venture_fit`, `pass2_queries`,
  `pass2_reading`, `solutions_check`, `card_grouping` and `synthesis`. It also holds
  the search switches, the limits, the thresholds, the score weights, the prices and
  the cache switches. `configs/run.default.yaml` lists every key with a comment. A
  config that names a model or a search provider without a price is rejected.
- The sector config is a Pydantic model with a name, a description, the taxonomy (the
  value-chain stages), the query templates, the seed groups (a name and its domains),
  the source-type map and the sector tags. A domain in the source-type map also covers
  its subdomains (`SectorConfig.source_type_for`). A new sector is a new config file.
- The settings hold the API keys. They are read only from `.env`, and shell environment
  variables are ignored.
- The config hash covers the run config and the sector config, without the path fields
  of the run config.

## Data models

| Model | Holds |
| --- | --- |
| `SearchQuery` | query text, domain filter, date filter, number of results, the pass it belongs to, and for a pass-2 query the cluster id and the purpose (solutions, cost or corroboration) |
| `SearchResult` | URL, domain, title, published date, retrieved time, page text |
| `PageRecord` | a page without its text: URL, domain, title, published date, retrieved time, text length, source type when the domain is known, the query texts that returned it, and the cluster ids of pass 2 |
| `PainStatement` | statement, actor, process, cost, cost level, 1 to 3 verbatim excerpts, source URL, source type |
| `Cluster` | id, canonical statement, actor, process, cost, cost level, member statements, preliminary score, and `mixed` (None for a one-member cluster) |
| `SolutionCheck` | existing solutions, solution gap, cost signal, the evidence items found in pass 2, and the unverified solutions (names the LLM knows that no page showed; they do not affect the gap), for one cluster |
| `VentureFit` | cluster id, whether a company could solve the problem, whether the statement is one specific problem, and a reason for each |
| `EvidenceItem` | id (a hash of the URL and the quote), URL, domain, quote, published date, source type, retrieved time |
| `CostSignal` | level (quantified, qualitative, none), text, id of the evidence item |
| `ExistingSolution` | name, URL, type, gap |
| `ScoreBreakdown` | the three components, the weights and the total |
| `Candidate` | the card content with optional fields and no score, the source groups and their count with and without near-duplicate merging, the counted sources, the two venture-fit labels and their reasons, the candidate it repeats or the clusters merged into it, and every `Gate` that rejected it |
| `OpportunityCard` | the card fields listed in CONTEXT.md 3.12, plus `source_groups`, `counted_sources`, `related_clusters`, `unverified_solutions` and `mixed`. The actor, process, cost and score are required. |
| `RunMetadata` | run id, timestamp, config hash, models, schema version |
| `Usage` | paid calls, cached calls, input tokens, output tokens, cost and call time, for one call or summed over many |
| `StageUsage` | the summed usage of one stage and its wall time |
| `RunUsage` | the usage of every stage and the total. This is the content of `usage.json`. |

`models.LEAD_ONLY_SOURCE_TYPES` holds the source types that can surface a pain point but
do not count as evidence (forum and vendor marketing). `models.counts_as_evidence` also
excludes `other`, and every evidence test uses it. Every model rejects unknown fields.
Actor, process and cost are optional on `PainStatement`, `Cluster` and `Candidate`, and
required on `OpportunityCard`. The JSON schemas of the deliverable are exported from
these models.

## Run folder

```
runs/<run_id>/
  config.yaml            snapshot of the run config and the sector config, with the config hash
  01_queries.jsonl
  02_pages.jsonl         one PageRecord per unique URL; the page text stays in the cache
  03_statements.jsonl
  04_clusters.jsonl
  05_fit.jsonl           one VentureFit per labeled cluster
  06_pass2_queries.jsonl the follow-up queries, with their cluster and purpose
  06_pass2_pages.jsonl
  07_notes.jsonl         one PageNote per cluster and pass-2 page, also for demoted pages
  07_checks.jsonl
  08_candidates.jsonl    every candidate, with every gate that rejected it
  cards.json
  summary.md
  usage.json             calls, tokens, cost and wall time per stage
  diagnostics.json       one RunDiagnostics model
  eval/                  written by the evaluate commands
    matches.yaml         proposed ground-truth matches, confirmed by hand
    review.yaml          the review of the top 10 cards, answered by hand
    consistency.yaml     proposed card pairs with other runs, confirmed by hand
    evaluation.json      one EvaluationReport model
    evaluation.md        the same report in readable form
```

Each JSONL line is one Pydantic model. A stage file is written when its stage ends.
`usage.json` and `diagnostics.json` are written also when a run stops with an error, and
then cover the stages that ran. `cards.json` and `summary.md` exist only for a finished
run. The default run id is the UTC start time, for example `20261116-153000`, and
creating a run folder that already exists is an error.

## Sample runs and the demo notebook

- `data/sample_runs/` is a runs folder that is committed: the final run
  (`dev-stage15-d`) whole, with its `eval/` files, and `cards.json`, `config.yaml` and
  `usage.json` of its two repeat runs. No file holds full page text. The folder names
  are the run ids, because the evaluation files name the runs by id.
- `eval/funnel_labels.json` of the final run holds one hand label per cluster (A to D)
  for section 4 of the notebook. No code of the package reads it.
- `notebooks/demo.ipynb` reruns the pipeline through `run_discovery` with the replay
  providers when `.cache/` exists, and otherwise skips the rerun. Everything after
  that reads `data/sample_runs/` through `RunStore` and `evaluate`. The environment
  variable `DEMO_RERUN=0` skips the rerun, and `tests/test_notebook.py` executes the
  notebook this way.

## Cache

- The cache lives in `.cache/`, is shared by all runs, and is git-ignored. Each entry is
  one JSON file under `.cache/search/` or `.cache/llm/`, named by the hash of its key,
  and it holds the key next to the value.
- The search key holds the provider, the query text, the domain filter, the start date
  and the number of results. It leaves out the search pass, the cluster id and the
  purpose, so the same query from two clusters is paid once.
- The LLM key holds the model, the effort, the system prompt, the user message and the
  JSON schema of the response model.
- Entries are written under a temporary name and then renamed, so threads never read a
  half-written file. An unreadable entry counts as a miss.
- A run with a full cache makes no API call and gives an identical `cards.json`, apart
  from `run.run_id` and `run.timestamp` on each card. The embeddings are not cached and
  are computed again on every run.
- The LLM cache can be turned off for a run while the search cache stays on. The run
  then neither reads nor writes LLM entries. The consistency metric uses this.

## Usage and budget

- Every call adds a `Usage` to the `UsageTracker` under its step name. A cache hit adds
  a cached call with no cost.
- The cost of an LLM call comes from its tokens and the prices in the run config. The
  cost of a search is the cost that Exa reports in the response, or the configured price
  when the response has none.
- The tracker measures the wall time of each step separately from the call time,
  because calls run in parallel.
- `check_budget` raises `BudgetExceededError` when the estimated spend is above
  `max_cost_usd`. The pipeline wraps the search and LLM providers in a guard that calls
  it before every call, so a run overshoots by at most the calls already sent. The same
  guard sends the call events of the progress callback.

## Extension points for phase 2

| Phase 2 feature | Where it plugs in |
| --- | --- |
| Another sector | a new file in `configs/sectors/` |
| Cross-sector check | a new stage that uses the `sector_tags` of a card |
| Technology Scouting | new stages on the same models, providers and cache |
| Opportunity Scoring | a new `Ranker` implementation |
| Web UI | calls `run_discovery` with a progress callback and reads run folders |
| Agentic search | another query planner in stage 6 |
| Relevance filter | a new stage between stages 2 and 3 |
| Local or open-weight models | another `LLMProvider` implementation, not built in phase 1 |
