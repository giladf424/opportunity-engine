"""Smoke tests for the package import and the CLI entry point."""

from typer.testing import CliRunner

import opportunity_engine
from opportunity_engine.cli import app


def test_package_has_version() -> None:
    assert opportunity_engine.__version__


def test_cli_prints_version() -> None:
    result = CliRunner().invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == opportunity_engine.__version__
