# Requirements: phase 1

This document lists what the phase 1 system must do and how it is accepted. The design is
in [ARCHITECTURE.md](ARCHITECTURE.md). The decisions behind the numbers are in
[CONTEXT.md](../CONTEXT.md), section 3, and their reasons are in
[DECISIONS.md](DECISIONS.md).

## Scope

Phase 1 is Market Need Discovery for the polymers and plastics sector. The system searches
public sources, extracts industrial pain points, and returns ranked Opportunity Cards that
are backed by evidence.

## Functional requirements

| ID | Requirement |
| --- | --- |
| F1 | `run_discovery(config)` returns a ranked list of Opportunity Cards. The CLI wraps this function, and progress is reported through a callback. |
| F2 | A sector config file holds the taxonomy, the query templates, the seed domain groups, the source-type map and the sector tags. |
| F3 | Search pass 1 runs the queries through a `SearchProvider` and caches the results on disk. |
| F4 | Extraction returns pain statements per page. Each statement carries 1 to 3 verbatim excerpts, and the code verifies that each excerpt appears in the page text. |
| F5 | Pain statements are clustered, and each cluster gets one canonical statement with an actor, a process, a cost and a cost level. |
| F6 | The top clusters get a venture-fit label: whether a company could solve the problem, whether it belongs to the sector, and whether it is one specific problem. Search pass 2 and the existing-solutions and cost check run for the first K clusters that the label did not reject. Pass 2 can also search for corroborating sources for a cluster below the source gate. |
| F7 | A cluster becomes a card only if it passes the card gates below. |
| F8 | Cards are ranked by the evidence formula, show their score breakdown, and are cut at `max_cards`. The list is never padded. Candidates that pass the gates with the same problem are merged into one card. |
| F9 | Every run writes a run folder with a config snapshot, one JSONL file per stage, `cards.json`, a readable summary and a usage file. |
| F10 | The LLM cache can be turned off for a run while the search cache stays on. |
| F11 | Evaluation functions compute recall, blind recall, consistency, the three ablations and a quote check from run folders, and write the files for the hand-confirmed matches and the review of the top 10 cards. |
| F12 | A run stops when its estimated spend passes `max_cost_usd` from the config. |

### Card gates

A cluster becomes a card only if all seven hold. The thresholds are set in the config.

- It is not labeled as a problem that no company can solve.
- It is not labeled as a list of difficulties or a broad theme.
- It has at least 2 independent sources. At most 2 academic papers count.
- Its cost signal is quantified or qualitative.
- Its actor, process and cost fields are all filled.
- Its solution gap is open or partial.
- It does not repeat the problem of a better-ranked candidate.

## Non-functional requirements

| Area | Requirement |
| --- | --- |
| Cost | A fresh run costs at most $9. The first target of $3.5 was not met; the measured cost is in CONTEXT.md 4.3. |
| Run time | A fresh run takes at most 30 minutes. A fully cached rerun takes under 2 minutes and makes no API call. The rerun limit is not met: the measured time is in CONTEXT.md 3.19. |
| Reproducibility | A fully cached rerun gives an identical `cards.json`, apart from the run id and the timestamp on each card. |
| Configurability | Providers, models, thresholds, score weights, K, `max_cards` and the date range are set in the config, not in code. |
| Tests | The test suite runs with no network access and no paid API. |
| Secrets | API keys are read only from `.env`. They are never logged, printed or committed. |

## Inputs and outputs

Inputs:

- A run config file (providers, models, limits, thresholds).
- A sector config file.
- API keys in `.env`.

Outputs, all inside the run folder:

- `cards.json`: the ranked Opportunity Cards. This is the machine-readable deliverable.
- `summary.md`: the same cards in readable form.
- One JSONL file per stage, including every candidate that a gate rejected.
- `usage.json`: calls, tokens, cost and wall time per stage.

## Acceptance criteria

| ID | Criterion |
| --- | --- |
| A1 | A fresh run completes end to end, and the final run gives at least 10 cards that pass the gates. |
| A2 | Recall: at least 70% of the ground-truth pain points appear in the clusters, and at least 50% appear in the top 15 cards. |
| A3 | Precision: at least 6 of the top 10 cards pass all four review questions. |
| A4 | Consistency: the average overlap of the top 10 across 3 runs is at least 60%. |
| A5 | Every quote in every card is found in its source page. |
| A6 | The cost and run time limits hold for the final run. |
| A7 | The test suite passes offline. |

The four review questions for A3 are: the problem is real, the granularity is right, the
evidence supports it, and it is not already solved. A fifth question, whether the card is
worth an industry interview, measures usefulness and does not count for A3.

A2, A3 and A4 are targets, not conditions for release. Their thresholds were set before
any measurement. When a target is missed, the report states the measured value and the
likely reason.

## Out of scope for phase 1

- Sectors other than polymers, and the cross-sector check.
- Technology Scouting and Opportunity Scoring (Project / Venture / Monitor).
- A web UI and cloud deployment.
- A separate relevance filter.
- An agentic search loop.

Two stretch goals were not built and were cut for the deadline: an `LLMProvider` for
OpenAI-compatible endpoints, and an LLM judge compared against the human review.
