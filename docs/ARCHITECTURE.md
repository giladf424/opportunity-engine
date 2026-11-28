# Architecture

This document describes how the code is built: the pipeline stages, the modules, the
interfaces, the data models and the run folder. What the system must do is in
[REQUIREMENTS.md](REQUIREMENTS.md). The reasons for the design choices are in
[DECISIONS.md](DECISIONS.md).

Status: this is the approved design. The code holds the nine pipeline stages,
`run_discovery`, the CLI `run` and `evaluate` commands, the polymers sector config,
the evaluation code and the demo notebook. This document is updated in the same
change as the code it describes. The prefix of a run file is the number of the stage that writes
it.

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
- `progress` receives `ProgressEvent` models: a started and a finished event per stage,
  and a call event after every search or LLM call. An event holds the stage, its step
  number, the calls done in the stage, the estimated spend so far and, when finished, a
  one-line result. Call events come from worker threads, one at a time. The nine
  stages reported are the stage names of `usage.json` (`pipeline.STEPS`).

The CLI and the demo notebook are thin wrappers around this function. The pipeline is a
fixed sequence of stages in plain Python. Every external service (search, LLM, embeddings)
sits behind an interface, and the config selects the implementation for each stage.

## Pipeline stages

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

Notes:

- Stage 1 builds queries from the taxonomy and the query templates in the sector config.
  A template with the `{stage}` placeholder gives one text per value-chain stage, and a
  template without it gives one text as written. Each text becomes one query on the open
  web and one query per seed group, restricted to the domains of the group.
- Stage 2 runs the queries in a thread pool and returns a `SearchOutcome`: the results
  per query, the failed queries, and the number of results dropped for having less text
  than `min_page_chars`. A failed query is skipped, and the stage raises only when every
  query fails. The outcome gives the unique pages by URL, the pages per cluster for
  pass 2, and the `PageRecord` list for the run folder. Stage 6 uses the same function.
- Stage 3 sends each page to the LLM with the system prompt from
  `prompts/extraction.md`, filled with the sector name, description and value-chain
  stages and the quote limits. The page goes in the user message inside tags. A page
  longer than `max_chunk_chars` is split at blank lines, one call per part. The answer
  is `ExtractionAnswer`, a model local to the stage: a page type and a list of pain
  points, each with 1 to 3 excerpts and a cost level (quantified, qualitative or none).
- Each excerpt is matched against the full page on normalized text (NFKC, ASCII quotes
  and dashes, collapsed whitespace, case kept), first as given and then without quote
  marks at its ends and punctuation at its end. The stored excerpt is the span cut from
  the original page. An excerpt longer than `max_quote_chars` is cut to its leading
  whole sentences. A statement is kept when at least one excerpt passes.
- The page type from the LLM replaces the domain type only when it is lead-only and the
  domain type is not. A page on an unknown domain gets the LLM type. When a page is
  split, a lead-only type from any part counts.
- Stage 3 returns an `ExtractionOutcome`: the statements, the rejected excerpts with
  their reason and whether the statement was kept, the cut excerpts, the failed calls,
  and the demoted pages. A call that raises `LLMError` is recorded as failed, its usage
  is still tracked, and the other parts of the page are kept. The extra lists of every stage
  outcome are written to `diagnostics.json`.
- Stage 4 (`stages/cluster.py`) embeds each statement as "statement Actor: x. Process:
  y." and groups the statements by agglomerative clustering on cosine distance, with
  the threshold and the linkage from the config. Each cluster carries the strongest
  member cost level, which feeds the preliminary score and decides whether stage 6 adds
  a cost query. The preliminary score counts the evidence sites of the members
  (`domains.site_of`), without non-evidence sources. A cluster with two or more members gets
  one LLM call (`prompts/cluster_statement.md`) that writes the canonical statement,
  actor, process and cost, and sets `mixed`. The call sees at most `max_cluster_members`
  members, those with the most concrete cost first. A one-member cluster copies its
  member's fields. Stage 4 returns a `ClusteringOutcome`: the clusters, numbered `cl001`
  and up in the order of preliminary score, size and first member, and the failed
  calls. A failed call leaves the cluster with its top member's fields.
- Stage 5 (`stages/fit.py`) makes one LLM call (`prompts/venture_fit.md`) for each of
  the first `fit_candidates` clusters. The answer is two labels, each with a reason:
  whether a company could solve the problem (and whether it belongs to the sector),
  and whether the statement is one specific problem. `select_for_pass2` then takes the
  first `top_k_clusters` clusters with no "no" on either label; a cluster without a
  label can be selected. The stage returns a
  `FitOutcome` with the labels and the failed calls.
- Stage 6 (`write_followup_queries` in `stages/queries.py`) makes one LLM call
  (`prompts/pass2_queries.md`) for each selected cluster. The user message holds the
  pain point and the queries wanted. A cluster gets at most 2 solutions queries, a cost
  query when its cost level is not quantified, and a corroboration query when
  `search.corroboration` is on and it has fewer evidence sites than
  `min_independent_sources`. Blank and duplicate texts are
  dropped, and a text that was not asked for is ignored. All queries are open web.
  Solutions queries have no date filter; cost and corroboration queries start at
  `discovery_start_date`. A call that raises `LLMError` or gives no solutions query is
  recorded as failed, and the cluster gets no query. Stage 6 returns a
  `FollowupOutcome`: the queries, ordered by cluster and then by purpose, and the failed
  calls. Search pass 2 runs the queries through the stage 2 function.
- Stage 7 first reads the pages (`read_pages` in `stages/solutions.py`,
  `prompts/pass2_page.md`): one call per cluster, pass-2 page of that cluster and page
  part. The user message holds the pain point and the `<page>` block of stage 3. The
  answer is `PageAnswer`: a page type, whether the page states the same problem, with 1
  or 2 problem excerpts, a cost level with a text and an excerpt, and the named
  solutions, each with a type, what it does, its limitation and an excerpt. Every
  excerpt goes through the stage 3 check (`check_excerpt`), and a cost or a solution
  whose excerpt fails is dropped. The source type follows the stage 3 rule. The answers
  for the parts of a page are merged into one `PageNote` per cluster and page: the
  problem excerpts without duplicates (at most 2), the strongest cost level with a
  verified excerpt and a text (the first part wins a tie), the first solution of each
  name, and the purposes of the queries that returned the page. Stage 7 returns a
  `ReadingOutcome`: the notes, the rejected excerpts with their kind and reason, the
  failed calls and the demoted pages. A page with no answered part gives no note.
- Stage 7 then checks each cluster that had a pass-2 query issued (`check_clusters`,
  `prompts/solutions_check.md`). A cluster with no successful solutions query is
  recorded as skipped and gets no call. The user message holds the pain point, a
  `<solutions>` block with the noted solutions of the cluster's pages, and a
  `<cost_excerpts>` block with the cost candidates and their evidence ids: the member
  excerpts, then the problem and cost excerpts of the notes, without non-evidence members
  and notes. In the answer, a solution is kept only when its name and gap are not blank
  and its URL is a page of the cluster with a noted solution; the others are recorded as
  dropped. A cost signal that does not cite a candidate id or has a blank text is
  replaced by level none and recorded as invalid. The unverified solutions are stored
  without blanks, duplicates and names of kept solutions. The evidence of the
  `SolutionCheck` is one item per problem and cost excerpt of the cluster's notes that
  count as evidence. Stage 7 returns a `CheckOutcome`: the checks, the skipped clusters,
  the failed calls, the dropped solutions and the invalid cost signals. A failed call
  leaves the cluster with no `SolutionCheck`.
- Stage 8 (`stages/cards.py`) takes the clusters, their labels and checks, and the
  pages of both passes. `build_candidates` merges the member and pass-2 evidence,
  counts the independent sources (`sources.py`: by site, an academic paper per page,
  merged on near-duplicate text) and the counted sources (at most `max_paper_sources`
  papers), and applies the card gates, with no LLM call. `group_duplicates` makes one
  call (`prompts/card_grouping.md`) on the passed candidates: in each group of the same
  problem the best-ranked one is kept and the others get the `duplicate` gate. Then
  `synthesize` makes one call per passed candidate (`prompts/card_synthesis.md`) for
  the title, the value-chain stage, the affected actors and `why_now`.
  `single_source_leads` picks the leads for the summary. The rules are in the
  docstrings.
- Stage 9 (`ranking.py`) turns the passed candidates into `OpportunityCard` models,
  because a card cannot exist without a score. `EvidenceRanker` gets the weights,
  `max_cards` and the `RunMetadata` (built by `config.run_metadata`). It orders by the
  score total, then the counted sources, then the cluster id, and the card id is
  the cluster id. `stages/cluster.py` takes the component values of its preliminary
  score from `ranking.py`.
- Stage 10 writes `cards.json`, and `summary.md` from `render_summary` (`summary.py`):
  the counts with the rejections per gate, the ranking table, one section per card, the
  clusters labeled not addressable and the single-source leads.
- Stages 2 to 8 run their calls in a thread pool: the searches of both passes, the
  extraction, the cluster statement, the fit label, the query writing, the page read,
  the check and the synthesis. The worker limit is set in the config. A call that
  raises `LLMError` in stages 3 to 8 is recorded as failed, and its usage is still
  tracked.

## Repository layout

```
opportunity-engine/
  README.md  CHANGELOG.md  CLAUDE.md  CONTEXT.md
  pyproject.toml  uv.lock  .python-version
  .env.example  .gitignore  .pre-commit-config.yaml
  .github/workflows/ci.yml
  docs/
    ARCHITECTURE.md  REQUIREMENTS.md  DECISIONS.md  PROMPT_HISTORY.md  report.md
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
| `evaluation/` | The evaluation of a run, computed from its run folder with no paid call. `report` has the two entry functions: `propose` writes the files to fill in by hand, and `evaluate` returns an `EvaluationReport`. `matching` proposes ground-truth matches per statement and card, `recall` counts the confirmed ones (all, blind, cards) and follows each item through clusters, gates and cards, `ablations` ranks the candidates again without the solutions check, the near-duplicate grouping or the demotions, `consistency` pairs the top cards of several runs and measures their overlap, `review` holds the review of the top cards, and `quotes` tests every card quote against the cached page text. `pairs` holds the labeled statement pairs and measures how well a distance separates them. `ground_truth` holds the known pain points of a sector and finds discovery queries that name one of them. The rules are in the docstrings. |
| `cli.py` | The command line wrapper: `run` loads a run config, applies `--replay` (replay providers, see Interfaces) and `--no-llm-cache`, calls `run_discovery` and prints the progress. `evaluate propose` and `evaluate report` wrap the two functions of `evaluation/report.py` for one run folder, with `--compare` for the other runs of the consistency metric and `--labels-from` to carry match labels from another run. An expected error (budget stop, cache miss in replay, missing key, existing run folder) gives one line and exit code 1. |

Dependencies point one way: `cli` and the notebook call `pipeline`, `pipeline` calls
`stages`, and `stages` call `providers` through the interfaces. `models` and `config` are
imported by all of them and import none of them, except that `config` imports `models`.

## Interfaces

| Interface | Method | Phase 1 implementations |
| --- | --- | --- |
| `SearchProvider` | `search(query: SearchQuery) -> tuple[list[SearchResult], Usage]` | Exa, and replay of the Exa cache entries |
| `LLMProvider` | `complete(system, user, schema, model, effort) -> tuple[T, Usage]` | Anthropic. OpenAI-compatible endpoint as a stretch goal. |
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
  `pass2_reading`, `solutions_check`, `card_grouping` and `synthesis`. The search section holds the provider, the replay
  switch and the `corroboration` switch for the corroboration queries of pass 2. The
  run config also holds the limits, the discovery start date, the thresholds, the
  score weights, the prices, the LLM cache switch and the `group_duplicate_cards` switch.
  The limits include `fit_candidates` (0 turns the venture-fit label off), and the
  thresholds include `max_paper_sources`. The limits include
  `max_chunk_chars`, `min_quote_chars` and `max_quote_chars` for extraction, and
  `max_cluster_members` for the cluster statement call, and `max_leads` for the summary. The thresholds include
  `cluster_distance` and `cluster_linkage` (average, complete or single). `SectorConfig.source_type_for`
  returns the source type of a domain, and a listed domain also covers its subdomains. A config that names a model or a
  search provider without a price is rejected. `configs/run.default.yaml` holds the default values.
- The sector config is a Pydantic model with a name, a description, the taxonomy (the
  value-chain stages), the query templates, the seed groups (a name and its domains), the source-type map
  and the sector tags. A new sector is a new config file.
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
excludes `other`, and every evidence test uses it. Every model rejects unknown fields. Actor, process and cost are optional on
`PainStatement`, `Cluster` and `Candidate`, and required on `OpportunityCard`. The JSON
schemas of the deliverable are exported from these models.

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
run. The run id is the UTC start time, for example
`20261116-153000`, and creating a run folder that already exists is an error.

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
  from `run.run_id` and `run.timestamp` on each card.
- The LLM cache can be turned off for a run while the search cache stays on. The run
  then neither reads nor writes LLM entries. The consistency metric uses this.

## Usage and budget

- Every call adds a `Usage` to the `UsageTracker` under its stage name. A cache hit adds
  a cached call with no cost.
- The cost of an LLM call comes from its tokens and the prices in the run config. The
  cost of a search is the cost that Exa reports in the response, or the configured price
  when the response has none.
- The tracker measures the wall time of each stage separately from the call time,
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
| Local or open-weight models | another `LLMProvider` implementation |
