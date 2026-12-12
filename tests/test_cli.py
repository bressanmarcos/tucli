"""Smoke tests for the tucli command-line interface."""

from click.testing import CliRunner

from tucli import __version__
from tucli.cli import cli


def test_help() -> None:
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Unofficial CLI for Tuya" in result.output
    assert "--profile" in result.output
    assert "--local" in result.output
    assert "--json" in result.output


def test_version() -> None:
    result = CliRunner().invoke(cli, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_global_options_accepted() -> None:
    result = CliRunner().invoke(
        cli, ["--profile", "smartlife", "--local", "--json", "--help"]
    )
    assert result.exit_code == 0
