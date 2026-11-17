# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
