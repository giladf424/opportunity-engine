# opportunity-engine

A pipeline that discovers industrial pain points in a sector and returns ranked,
evidence-backed Opportunity Cards. Phase 1 covers Market Need Discovery for the polymers
and plastics sector.

The project was built with Flex Partners AI, a venture builder that starts from a
validated industrial need and then looks for a technology that solves it. It is the
final project of an NLP course. A card is a candidate for an industry interview: the
pipeline collects evidence for a need, and it does not prove that the need is real.

Status: the pipeline, the CLI, the evaluation and the demo notebook are built. This is
the course submission (version 0.1.0). Cross-sector search, Technology Scouting,
Opportunity Scoring and a web UI are left for a later phase.

## How it works

1. Search pass 1: 80 queries, built from the templates of the sector config, run on the
   open web and on trusted seed domains.
2. Extraction: an LLM reads each page and returns pain statements, each with an actor, a
   process, a cost and verbatim excerpts. The code checks that every excerpt is on the
   page.
3. Clustering: local embeddings group the statements that describe the same problem.
4. Venture fit: an LLM labels the top clusters. Can a company solve the problem, and is
   it one specific problem?
5. Search pass 2 and solutions check: for the first 35 clusters that pass the label,
   targeted searches look for existing solutions, a cost figure and more sources. A cheap
   LLM notes what each page says, and a stronger LLM judges how much of the problem is
   still unsolved.
6. Gates and ranking: a cluster becomes a card only with at least 2 independent sources,
   a cost signal, a filled actor, process and cost, and a solution gap that is open or
   partial.
   The cards are ranked by a formula over the sources, the cost signal and the gap, and
   every card shows its score breakdown.

The stages, the modules and the run folder are described in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## See the results without API keys

The final run is committed in `data/sample_runs/dev-stage15-d/`:

- [summary.md](data/sample_runs/dev-stage15-d/summary.md): the 15 cards in readable form.
- [cards.json](data/sample_runs/dev-stage15-d/cards.json): the same cards as JSON.
- [eval/evaluation.md](data/sample_runs/dev-stage15-d/eval/evaluation.md): the
  evaluation report.
- [notebooks/demo.ipynb](notebooks/demo.ipynb): the cards, every metric, and the steps
  where good candidates are lost. It is committed with its outputs.

To execute the notebook on the committed runs, with no API call:

```bash
DEMO_RERUN=0 uv run jupyter nbconvert --to html --execute notebooks/demo.ipynb --output-dir /tmp
```

## Results of the final run

| Measure | Result | Target |
| --- | --- | --- |
| Known pain points found among the clusters | 10 of 11 | 70% |
| Known pain points among the 15 cards | 3 of 11 | 50% |
| Top 10 cards that pass the review | 5 of 10 | 6 of 10 |
| Average overlap of the top 10 across 3 runs with fresh LLM calls | 23% | 60% |
| Card quotes found on their source page | 267 of 267 | all |
| Cost and time of a fresh run | about $8.25, about 20 minutes | $9, 30 minutes |

- The known pain points are 11 documented problems of the sector, in
  `configs/ground_truth/polymers.yaml`. No discovery query names one of them.
- The review was done by the author, not by an industry partner.
- Three targets are missed. Section 4 of the notebook traces the cause: the selection
  and the ranking count sources, broad problems have more sources, and most cards get
  the same score.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- An Anthropic API key and an Exa API key, only for a run that calls the APIs.

## Install

```bash
uv sync
cp .env.example .env   # then fill in the API keys
```

The keys are read only from `.env`. Shell environment variables are ignored.

## Run

```bash
uv run opportunity-engine run --config configs/run.default.yaml --run-id my-run
```

- A fresh run with the default config calls paid APIs (Claude and Exa). It costs about
  $8.25 and takes about 20 minutes. The run stops when its estimated spend passes
  `max_cost_usd` (default 9).
- The run prints the progress per stage and writes `cards.json`, `summary.md`, one JSONL
  file per stage, `usage.json` and `diagnostics.json` to `runs/<run_id>/`.
- Every search result and every LLM answer is cached in `.cache/`. A rerun of the same
  config pays nothing for the calls that are already there.
- The first run downloads the embedding model (about 0.2 GB) to `.cache/fastembed/`.

| Option | Effect |
| --- | --- |
| `--run-id NAME` | The name of the run folder. The default is the start time. |
| `--replay` | Answer every search and LLM call only from the cache. The run sends no request and needs no API key, and a call that is not in the cache stops it. |
| `--no-llm-cache` | Neither read nor write the LLM cache. The search cache stays on. |

`--replay` needs the `.cache/` folder of an earlier paid run. The cache holds full page
text, so it is not part of the repository.

## Evaluate

```bash
uv run opportunity-engine evaluate propose --run-id my-run
uv run opportunity-engine evaluate report --run-id my-run
```

- `propose` writes the files to fill in by hand to `runs/my-run/eval/`: the proposed
  matches with the known pain points (`matches.yaml`) and the review of the top 10 cards
  (`review.yaml`).
- `report` computes the recall, the review result, the quote check and three ablations,
  and writes `evaluation.md` and `evaluation.json`. It makes no paid call. The quote
  check reads the page text from the search cache.
- `--compare OTHER_RUN` on both commands adds the consistency with another run of the
  same config. It can be given several times.
- `--labels-from OTHER_RUN` on `propose` carries the confirmed match labels over from an
  earlier run.

## Configuration

- `configs/run.default.yaml`: the providers, the model and the effort of each LLM stage,
  the limits (clusters checked, cards, budget), the thresholds, the score weights and
  the prices. Every key has a comment.
- `configs/sectors/polymers.yaml`: the sector. It holds the description, the value-chain
  stages, the query templates, the seed domain groups, the source type per domain and
  the tags.
- A new sector is a new file in `configs/sectors/`, named in `sector_file` of the run
  config, with no code change. The recall metric also needs a ground-truth file with the
  same name in `configs/ground_truth/`. Only the polymers sector was run so far.

## Limits of this version

- Providers: Claude for the LLM stages, Exa for the search, and a local `fastembed`
  model for the embeddings. Each sits behind an interface, but a provider for local or
  OpenAI-compatible LLMs is not built.
- Two runs with fresh LLM calls give mostly different cards, and most cards tie on the
  score.
- On 6 of the top 10 cards, the cost figure is not a cost of the card's own problem.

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

- [docs/report.pdf](docs/report.pdf): the project report. Its source is
  [docs/report.md](docs/report.md).
- [CONTEXT.md](CONTEXT.md): the project background and what was decided.
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): what the system must do, and the
  acceptance criteria.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): pipeline stages, modules, interfaces and
  the run folder.
- [docs/DECISIONS.md](docs/DECISIONS.md): the design decisions and their trade-offs.
- [docs/PROMPT_HISTORY.md](docs/PROMPT_HISTORY.md): every prompt version and what it
  measured.
- [docs/RUN_LOG.md](docs/RUN_LOG.md): what the development runs measured.
- [CHANGELOG.md](CHANGELOG.md): changes per version.

## License

The repository has no license file. All rights are reserved.
