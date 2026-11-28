# opportunity-engine

A pipeline that discovers industrial pain points in a sector and returns ranked,
evidence-backed Opportunity Cards. Phase 1 covers Market Need Discovery for the polymers
and plastics sector.

Status: design approved, implementation in progress. The package currently contains the
scaffold, the data models, the config, the cache, the run store, the usage tracking, the
providers, and the first two pipeline stages (query generation and search). The rest of
the pipeline is not built yet.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

## Install

```bash
uv sync
cp .env.example .env   # then fill in the API keys
```

## Usage

```bash
uv run opportunity-engine --version
uv run opportunity-engine run --config configs/run.default.yaml
```

`run` calls paid APIs (Claude and Exa) unless every call is in the cache. It prints the
progress per stage and writes `cards.json`, `summary.md` and the stage files to
`runs/<run_id>/`. Options: `--run-id NAME`, `--replay` (answer every search and LLM call
only from the cache, so the run cannot cost anything) and `--no-llm-cache`.

## Development

```bash
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
uv run pre-commit install   # once, to run the checks before each commit
```

The tests run offline and never call a paid API.

## Documentation

- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): what the system must do, and the
  acceptance criteria.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): pipeline stages, modules, interfaces and
  the run folder.
- [docs/DECISIONS.md](docs/DECISIONS.md): the design decisions and their trade-offs.
- [CHANGELOG.md](CHANGELOG.md): changes per version.
