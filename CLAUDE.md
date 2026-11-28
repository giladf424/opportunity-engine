# opportunity-engine: Project Instructions

@CONTEXT.md

CONTEXT.md (imported above, already in context) holds the project background, every
decision made so far, the open decisions, and the full project brief.

## Scope guard

- Phase 1 (course submission) is Market Need Discovery for the polymers sector only.
- Do not build phase 2 features (cross-sector search, Technology Scouting, Opportunity
  Scoring, web UI) unless I ask. Do keep the extension points described in CONTEXT.md.
- When we make a design decision, propose the matching update to CONTEXT.md (section 3),
  so it stays the single source of truth. When an item in section 5 is decided, replace
  its text with a pointer to the section 3 entry ("Decided, see 3.x.").

## Decision log

- docs/DECISIONS.md records every important design or architecture choice and its
  trade-off, for presenting the project. CONTEXT.md holds what was decided,
  docs/DECISIONS.md holds why.
- When we make such a choice, add an entry at the end of docs/DECISIONS.md in the same
  task as the CONTEXT.md update. Use the entry format at the top of that file, the next
  `Dnn` number, the date, and a pointer to the CONTEXT.md section.
- When a decision changes, do not rewrite its entry. Mark it "Superseded by Dnn" and add
  a new entry.
- A factual correction that does not change the decision (for example an outdated
  number) is edited in place.
- Entries are written in first person ("I chose"), in plain words I can say out loud
  (exception to the global impersonal-voice rule).
- When a prompt in `src/opportunity_engine/prompts/` changes, add an entry to
  docs/PROMPT_HISTORY.md in the same change.

## Proposals

- Recommend the option that is best for the project on its merits. Never prefer an
  option because it avoids changing a settled decision or a doc, keeps a count (models,
  stages, files) unchanged, or is less work to write.
- A settled decision is a default, not a constraint on what to recommend. If a better
  option contradicts CONTEXT.md or another doc, recommend it anyway, say which decision
  it changes, and list the doc updates it needs.
- State the real reason for every recommendation. If the reason is effort, time or the
  deadline, say so openly and name the better option that was passed over.
- Before presenting a recommendation, check it: would it still be the choice if nothing
  were decided or written yet? If not, present the better option.

## Repository conventions

- Layout: follow docs/ARCHITECTURE.md, section "Repository layout". Package code lives in
  `src/opportunity_engine/`, tests in `tests/`, configs in `configs/`, docs in `docs/`.
- Each fact lives in one file, and the other files link to it:
  - CONTEXT.md: background and what was decided.
  - docs/DECISIONS.md: why, and the trade-off.
  - docs/REQUIREMENTS.md: what the system must do, and the acceptance criteria.
  - docs/ARCHITECTURE.md: how the code is built.
  - README.md: how to install and run.
  - CHANGELOG.md: what changed per version.
  - docs/PROMPT_HISTORY.md: every prompt version, why it changed, and what it measured.
  - docs/RUN_LOG.md: what each development run measured, where no other file holds it.
- When a change touches a stage, a module, an interface, a data model or the run folder,
  update docs/ARCHITECTURE.md in the same change.
- CHANGELOG.md follows Keep a Changelog and SemVer. Add a line under "Unreleased" for
  every change a user of the package would notice. Version 0.1.0 is the course submission.
- Tooling: ruff for linting and formatting, mypy for types, pytest for tests. All tool
  config lives in pyproject.toml.
- Before drafting a commit message for code, run `uv run ruff check`,
  `uv run ruff format --check`, `uv run mypy` and `uv run pytest`, and report the output.
- Every new module comes with tests. Tests run offline.
- `uv.lock` and `.python-version` are committed.
- Commits go directly to `main`.
- The repo has no license file, and no CONTRIBUTING, code of conduct or security policy.
- Create a standard file (README, CHANGELOG, CI workflow and so on) only when its content
  is decided and approved.

## Environment

- WSL2 Ubuntu 24.04. The repo lives in ~/projects/opportunity-engine (Linux filesystem).
- Python 3.12 managed by uv. Use `uv add`, `uv run` and `uv sync`. Never use pip or the
  system Python.
- All code, docs, prompts and sources are in English.

## Secrets

- API keys live only in `.env` at the repo root. It is git-ignored and loaded by the
  Python code through pydantic-settings.
- Never export API keys in the shell or in ~/.bashrc. ANTHROPIC_API_KEY in particular must
  not be set in the shell, otherwise Claude Code may bill its own usage to the API budget.
- Never print, log or commit a key, and never read `.env` into the conversation.
- Keep a committed `.env.example` with the variable names and empty values.

## Paid API calls

- Before running any command that calls a paid API (LLM or search), state what it calls,
  the estimated cost and the estimated run time, and wait for my approval. The budget is
  in CONTEXT.md section 4.3.
- Tests never call paid APIs. Use recorded fixtures or fake providers.
- Size a development run for the question it answers. A full run is fine when the
  question needs one, and a small run (few queries, few pages) is better when it answers
  the question faster.
- Cache raw search results and LLM responses on disk, so reruns do not pay twice.

## Architecture guardrails

- The pipeline core is a library. The CLI and the notebook are thin wrappers around it.
- Sector-specific content (queries, seed sources, taxonomy) lives in sector config files,
  not in code.
- LLM, search and embedding providers sit behind interfaces selected by config, so paid
  APIs and local models are interchangeable.
- Data passed between stages and written to disk are Pydantic models.
