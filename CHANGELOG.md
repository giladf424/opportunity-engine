# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-11-28

### Added

- Project scaffold: package layout, CLI entry point with `--version`, and tooling (ruff,
  mypy, pytest, pre-commit, CI).
- Data models for search, pain statements, clusters, solution checks and Opportunity
  Cards. Unknown fields are rejected.
- Run config, sector config and settings, with YAML loaders and a stable config hash. API
  keys are read only from `.env`.
- `configs/run.default.yaml` with the default run config.
- On-disk cache for search results and LLM responses.
- Run folder reader and writer.
- Usage tracking per stage, call costs from the prices in the run config, and a budget
  check.
- Query generation from the sector config, and the search stage that runs queries in
  parallel and drops pages that are too short.
- Providers for the Claude API, Exa search and local fastembed embeddings, with cache
  wrappers and a replay mode that answers searches only from the cache.
- Extraction stage: pain statements per page from Claude, each with 1 to 3 excerpts that
  are checked against the page text, a cost level, and a source type that the model can
  demote to vendor marketing or forum. Long pages are split into parts. Rejected and
  cut excerpts, failed calls and demoted pages are reported. Three new run config
  limits: `max_chunk_chars`, `min_quote_chars` and `max_quote_chars`.
- Clustering stage: statements are embedded with their actor and process and grouped by
  agglomerative clustering. Each cluster with several members gets a canonical
  statement from Claude and a `mixed` flag. Each cluster gets the strongest member cost
  level and a preliminary score from its evidence sites. New config values:
  `thresholds.cluster_linkage` and `limits.max_cluster_members`. The default embedding
  model is now `bge-base-en-v1.5`, and the default `cluster_distance` is 0.17.
- Labeled statement pairs in `configs/ground_truth/polymers_pairs.yaml`, and code that
  measures how well a distance separates them.
- Follow-up query writing for search pass 2: Claude writes 2 existing-solutions queries
  for each top-K cluster, a cost query when the cluster has no quantified cost, and a
  corroboration query when `search.corroboration` is on and the cluster has fewer
  evidence sites than the source gate.
  Search queries now carry a `purpose` (solutions, cost or corroboration) in pass 2.
- Pass-2 page read: Claude reads each pass-2 page for its cluster and notes whether it
  states the problem, its cost and the solutions it presents. Every excerpt is checked
  against the page text, and a cost or solution without a verified excerpt is dropped.
- Existing-solutions and cost check: Claude judges the solution gap and picks the cost
  signal from the page notes and the member excerpts. Solutions whose URL is not a page
  with a noted solution, and cost signals that cite no known excerpt, are discarded and
  reported. The solution check now holds `unverified_solutions`: names the model knows
  that no page showed, which do not affect the gap.
- New required run config keys: `llm.pass2_reading` and `search.corroboration`.
- Card stage: candidates with every card gate they fail, independent sources counted by
  site (an academic paper per page) with near-duplicate pages merged, and card header
  fields from Claude. Cards hold `unverified_solutions` and `source_groups`. New config
  key `limits.max_leads`; the default `near_duplicate_overlap` is now 0.6. Pages of type
  `other` no longer count as evidence.
- Ranking: passed candidates become cards with a score breakdown, ordered by score,
  then by independent sources, then by cluster id, and cut at `max_cards`. The card id
  is the cluster id, and cards hold the `mixed` flag of their cluster.
- Summary renderer for `summary.md`: counts, rejections per gate, a ranking table, one
  section per card and the single-source leads.
- `run_discovery`: runs the whole pipeline, writes the run folder stage by stage and
  reports progress through a callback. The run folder also holds the pass-2 queries,
  the pass-2 page notes and `diagnostics.json`.
- Budget stop: a run whose estimated spend passes `max_cost_usd` stops before the next
  search or LLM call and keeps its partial run folder.
- CLI command `opportunity-engine run`, with `--config`, `--run-id`, `--replay` and
  `--no-llm-cache`.
- Polymers sector config in `configs/sectors/polymers.yaml`: six value-chain stages, 10
  query templates (80 discovery queries) and 13 seed domains in three groups.
- Ground-truth set in `configs/ground_truth/polymers.yaml` with 11 known pain points,
  its loader, and a check that no discovery query names one of them.
- Evaluation of a run from its run folder: recall and blind recall on hand-confirmed
  ground-truth matches, the path of each known item through clusters, gates and cards,
  three ablations, consistency across runs, the review of the top 10 cards and a quote
  check. CLI commands `opportunity-engine evaluate propose` and `evaluate report`,
  which write their files to `eval/` in the run folder.
- Venture-fit label: Claude labels the top clusters as addressable by a company or not,
  and as one specific problem or not, before the clusters of search pass 2 are
  selected. A cluster with a "no" gets no check, fails the new gate `not_addressable`
  or `not_specific`, and is listed in `summary.md` (the first 20 of each kind). New run
  file `05_fit.jsonl`, and new config keys `llm.venture_fit` and
  `limits.fit_candidates`.
- Card grouping: one Claude call groups the passed candidates that describe the same
  problem. The best-ranked one becomes the card and holds the others in
  `related_clusters`; the others fail the new gate `duplicate`. New config keys
  `llm.card_grouping` and `group_duplicate_cards`.
- Counted sources: at most `thresholds.max_paper_sources` academic papers count toward
  the source gate, the score and the order. Cards hold `counted_sources` next to
  `independent_sources`.
- Demo notebook `notebooks/demo.ipynb`: reruns the pipeline from the cache, shows the
  cards of the final run, its evaluation per metric, and where specific needs are lost.
- Sample runs in `data/sample_runs/`: the final run with its evaluation files, and the
  cards of its two repeat runs.
- `build_replay_providers`: providers that answer every search and LLM call only from
  the cache. `render_card`: one card as Markdown.
- The project report: `docs/report.md` and `docs/report.pdf`, with the script that builds
  the page the PDF is printed from.

### Changed

- `--replay` now also answers LLM calls only from the cache. A call that is not in the
  cache stops the run, and no API key is needed. `--replay` cannot be combined with
  `--no-llm-cache`. Search replay with fresh LLM calls needs `search.replay: true` in
  the config file.

- Extraction returns one statement per problem and cause, and the statement starts with
  the actor. The `company_report` page type is narrower.
- The run files after the clusters are renumbered: `06_pass2_queries.jsonl`,
  `06_pass2_pages.jsonl`, `07_notes.jsonl`, `07_checks.jsonl` and
  `08_candidates.jsonl`.
- The card schema version is 1.1.
- Default run config: `max_cost_usd` 9, `workers` 8, `top_k_clusters` 35,
  `fit_candidates` 300, and Claude Opus for the solutions check and the synthesis.
- The progress callback reports nine stages.

### Fixed

- Follow-up query writing returned no solutions queries when only the corroboration
  query was wanted, so such a cluster got no check. The request now always asks for the
  two solutions queries.
