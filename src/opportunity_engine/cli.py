"""Command line wrapper around the pipeline library."""

import sys
import time
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from opportunity_engine import __version__
from opportunity_engine.config import load_run_config
from opportunity_engine.costs import BudgetExceededError
from opportunity_engine.models import ProgressEvent, ProgressStatus
from opportunity_engine.pipeline import run_discovery
from opportunity_engine.providers.base import CacheMissError, MissingKeyError, SearchError
from opportunity_engine.runstore import CARDS_FILE, SUMMARY_FILE, RunStore, new_run_id

app = typer.Typer(add_completion=False, help="Discover industrial pain points in a sector.")

DEFAULT_CONFIG = Path("configs/run.default.yaml")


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
        typer.Option("--replay", help="Answer searches only from the cache."),
    ] = False,
    no_llm_cache: Annotated[
        bool,
        typer.Option("--no-llm-cache", help="Neither read nor write the LLM cache."),
    ] = False,
) -> None:
    """Run the discovery pipeline and write a run folder."""
    try:
        run_config = load_run_config(config)
    except (OSError, ValueError) as error:
        raise _fail(f"cannot load {config}: {error}") from error
    if replay:
        run_config = run_config.model_copy(
            update={"search": run_config.search.model_copy(update={"replay": True})}
        )
    if no_llm_cache:
        run_config = run_config.model_copy(update={"llm_cache": False})
    run_id = run_id or new_run_id()
    folder = run_config.runs_dir / run_id

    start = time.perf_counter()
    try:
        cards = run_discovery(run_config, _print_progress, run_id=run_id)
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
