"""Command line wrapper around the pipeline library."""

from typing import Annotated

import typer

from opportunity_engine import __version__

app = typer.Typer(add_completion=False, help="Discover industrial pain points in a sector.")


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
