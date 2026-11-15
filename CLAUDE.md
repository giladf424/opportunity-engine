# opportunity-engine: Project Instructions

@CONTEXT.md

CONTEXT.md holds the project background, every decision made so far, the open decisions,
and the full project brief. Read it before planning any work.

## Scope guard

- Phase 1 (course submission) is Market Need Discovery for the polymers sector only.
- Do not build phase 2 features (cross-sector search, Technology Scouting, Opportunity
  Scoring, web UI) unless I ask. Do keep the extension points described in CONTEXT.md.
- When we make a design decision, propose the matching update to CONTEXT.md (section 3),
  so it stays the single source of truth. Move the item out of section 5 when it is
  decided.

## Decision log

- DECISIONS.md records every important design or architecture choice and its trade-off,
  for presenting the project. CONTEXT.md holds what was decided, DECISIONS.md holds why.
- When we make such a choice, add an entry at the end of DECISIONS.md in the same task as
  the CONTEXT.md update. Use the entry format at the top of that file, the next `Dnn`
  number, the date, and a pointer to the CONTEXT.md section.
- When a decision changes, do not rewrite its entry. Mark it "Superseded by Dnn" and add
  a new entry.
- Entries are written in first person ("I chose"), in plain words I can say out loud.

## Environment

- WSL2 Ubuntu 24.04. The repo lives in ~/projects/opportunity-engine (Linux filesystem).
- Python 3.12 managed by uv. Use `uv add`, `uv run` and `uv sync`. Never use pip or the
  system Python.
- All code, docs, prompts and sources are in English.

## Secrets

- API keys live only in `.env` at the repo root. It is git-ignored and loaded by the
  Python code (python-dotenv or pydantic-settings).
- Never export API keys in the shell or in ~/.bashrc. ANTHROPIC_API_KEY in particular must
  not be set in the shell, otherwise Claude Code may bill its own usage to the API budget.
- Never print, log or commit a key, and never read `.env` into the conversation.
- Keep a committed `.env.example` with the variable names and empty values.

## Paid API calls

- The API budget is limited (see CONTEXT.md section 4.3). Before running any command that
  calls a paid API (LLM or search), state what it calls and the estimated cost, and wait
  for my approval.
- Tests never call paid APIs. Use recorded fixtures or fake providers.
- During development, run with small limits (few queries, few pages) and cache raw search
  and fetch results on disk, so reruns do not pay twice.

## Architecture guardrails

- The pipeline core is a library. The CLI and the notebook are thin wrappers around it.
- Sector-specific content (queries, seed sources, taxonomy) lives in sector config files,
  not in code.
- LLM, search and embedding providers sit behind interfaces selected by config, so paid
  APIs and local models are interchangeable.
- Data passed between stages and written to disk are Pydantic models.
