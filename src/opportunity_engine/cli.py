"""Command line wrapper around the pipeline library."""

import sys
import time
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from opportunity_engine import __version__
from opportunity_engine.cache import DiskCache
from opportunity_engine.config import load_run_config
from opportunity_engine.costs import BudgetExceededError
from opportunity_engine.evaluation import report as evaluation
from opportunity_engine.evaluation.ground_truth import load_ground_truth
from opportunity_engine.models import ProgressEvent, ProgressStatus
from opportunity_engine.pipeline import run_discovery
from opportunity_engine.providers.base import CacheMissError, MissingKeyError, SearchError
from opportunity_engine.providers.registry import (
    ProviderSet,
    build_embedding_provider,
    build_replay_providers,
)
from opportunity_engine.runstore import (
    CARDS_FILE,
    CONSISTENCY_FILE,
    EVALUATION_FILE,
    EVALUATION_SUMMARY_FILE,
    MATCHES_FILE,
    REVIEW_FILE,
    SUMMARY_FILE,
    RunStore,
    new_run_id,
)

app = typer.Typer(add_completion=False, help="Discover industrial pain points in a sector.")

evaluate_app = typer.Typer(help="Evaluate a finished run from its run folder.")
app.add_typer(evaluate_app, name="evaluate")

DEFAULT_CONFIG = Path("configs/run.default.yaml")
DEFAULT_RUNS_DIR = Path("runs")


def _print_version(value: bool) -> None:
    """Print the package version and exit when the flag is set."""
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_print_version,
            is_eager=True,
            help="Show the package version and exit.",
        ),
    ] = False,
) -> None:
    """Show the help text when no command is given."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


def _fail(message: str) -> typer.Exit:
    """Print an error line and return the exit with code 1."""
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(code=1)


def _print_progress(event: ProgressEvent) -> None:
    """Print one progress event on stderr.

    A finished stage gets one line. On a terminal, a started stage and its calls are
    shown on one line that is rewritten in place.
    """
    prefix = f"[{event.step}/{event.steps}] {event.stage}"
    live = sys.stderr.isatty()
    if event.status is ProgressStatus.FINISHED:
        line = f"{prefix}: {event.detail} (${event.cost_usd:.2f} so far)"
        typer.echo(f"\r\033[K{line}" if live else line, err=True)
    elif live:
        typer.echo(f"\r\033[K{prefix}: {event.calls_done} calls", err=True, nl=False)


@app.command()
def run(
    config: Annotated[Path, typer.Option("--config", help="The run config file.")] = DEFAULT_CONFIG,
    run_id: Annotated[
        str | None,
        typer.Option("--run-id", help="The name of the run folder. Default: the start time."),
    ] = None,
    replay: Annotated[
        bool,
        typer.Option(
            "--replay",
            help="Answer every search and LLM call only from the cache. A miss stops the run.",
        ),
    ] = False,
    no_llm_cache: Annotated[
        bool,
        typer.Option("--no-llm-cache", help="Neither read nor write the LLM cache."),
    ] = False,
) -> None:
    """Run the discovery pipeline and write a run folder.

    With `--replay` the run gets providers that read only the cache, so it sends no
    request, needs no API key and cannot cost anything.
    """
    try:
        run_config = load_run_config(config)
    except (OSError, ValueError) as error:
        raise _fail(f"cannot load {config}: {error}") from error
    if no_llm_cache:
        run_config = run_config.model_copy(update={"llm_cache": False})
    providers: ProviderSet | None = None
    if replay:
        if not run_config.llm_cache:
            raise _fail("--replay reads the LLM cache, so it cannot run with the LLM cache off")
        run_config = run_config.model_copy(
            update={"search": run_config.search.model_copy(update={"replay": True})}
        )
        try:
            providers = build_replay_providers(run_config, DiskCache(run_config.cache_dir))
        except ValueError as error:
            raise _fail(str(error)) from error
    run_id = run_id or new_run_id()
    folder = run_config.runs_dir / run_id

    start = time.perf_counter()
    try:
        cards = run_discovery(run_config, _print_progress, providers=providers, run_id=run_id)
    except (
        BudgetExceededError,
        CacheMissError,
        MissingKeyError,
        SearchError,
        FileExistsError,
        FileNotFoundError,
        ValidationError,
    ) as error:
        if sys.stderr.isatty():
            typer.echo("", err=True)
        if folder.is_dir():
            typer.echo(f"partial run folder: {folder}", err=True)
        raise _fail(str(error)) from error
    seconds = time.perf_counter() - start

    usage = RunStore.open(run_config.runs_dir, run_id).read_usage()
    typer.echo(f"{len(cards)} cards, ${usage.total.usage.cost_usd:.2f}, {seconds:.0f} s")
    typer.echo(f"cards: {folder / CARDS_FILE}")
    typer.echo(f"summary: {folder / SUMMARY_FILE}")


RunsDir = Annotated[Path, typer.Option("--runs-dir", help="The folder that holds the runs.")]
RunId = Annotated[str, typer.Option("--run-id", help="The run to evaluate.")]
Compare = Annotated[
    list[str] | None,
    typer.Option("--compare", help="Another run of the same config, for the consistency."),
]


def _open(runs_dir: Path, run_id: str) -> RunStore:
    """Open a run folder, or exit with an error line."""
    try:
        return RunStore.open(runs_dir, run_id)
    except FileNotFoundError as error:
        raise _fail(str(error)) from error


@evaluate_app.command()
def propose(
    run_id: RunId,
    runs_dir: RunsDir = DEFAULT_RUNS_DIR,
    ground_truth: Annotated[
        Path | None,
        typer.Option(
            "--ground-truth",
            help="The ground-truth file. Default: the file in configs/ground_truth/ "
            "with the name of the sector file of the run.",
        ),
    ] = None,
    labels_from: Annotated[
        str | None,
        typer.Option("--labels-from", help="A run whose match labels are carried over."),
    ] = None,
    compare: Compare = None,
) -> None:
    """Write the files to fill in by hand: matches, review and card pairs."""
    store = _open(runs_dir, run_id)
    try:
        config, _ = store.read_config()
        truth_file = ground_truth or (
            config.sector_file.parent.parent / "ground_truth" / config.sector_file.name
        )
        evaluation.propose(
            store,
            load_ground_truth(truth_file),
            build_embedding_provider(config),
            labels_from=_open(runs_dir, labels_from) if labels_from else None,
            compare=[_open(runs_dir, other) for other in compare or []],
        )
    except (OSError, ValueError) as error:
        raise _fail(str(error)) from error
    typer.echo(f"matches: {store.path / MATCHES_FILE}")
    typer.echo(f"review: {store.path / REVIEW_FILE}")
    if compare:
        typer.echo(f"card pairs: {store.path / CONSISTENCY_FILE}")


@evaluate_app.command()
def report(run_id: RunId, runs_dir: RunsDir = DEFAULT_RUNS_DIR, compare: Compare = None) -> None:
    """Compute the evaluation of a run and write it to its run folder."""
    store = _open(runs_dir, run_id)
    try:
        result = evaluation.evaluate(store, [_open(runs_dir, other) for other in compare or []])
    except (OSError, ValueError) as error:
        raise _fail(str(error)) from error
    store.write_json(EVALUATION_FILE, result)
    text = evaluation.render_evaluation(result)
    store.write_text(EVALUATION_SUMMARY_FILE, text)
    typer.echo(text)
    typer.echo(f"report: {store.path / EVALUATION_SUMMARY_FILE}")
