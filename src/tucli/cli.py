"""Command-line interface for tucli.

Defines the root Click group and the global options shared by every
subcommand. Device commands register themselves under this group as they
are implemented.
"""

from __future__ import annotations

from dataclasses import dataclass

import click

from tucli import __version__


@dataclass
class Context:
    """Global options shared across subcommands.

    Attributes:
        profile: Name of the app profile (credentials set) to use.
        local: Whether to run commands over the local LAN transport
            instead of the mobile cloud API.
        as_json: Whether to emit machine-readable JSON output.
    """

    profile: str = "smartlife"
    local: bool = False
    as_json: bool = False


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="tucli")
@click.option(
    "--profile",
    default="smartlife",
    show_default=True,
    help="App profile (credentials set) to use.",
)
@click.option(
    "--local",
    is_flag=True,
    help="Run over the local LAN transport instead of the cloud API.",
)
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit machine-readable JSON output.",
)
@click.pass_context
def cli(ctx: click.Context, profile: str, local: bool, as_json: bool) -> None:
    """Unofficial CLI for Tuya / Smart Life and other white-label apps."""
    ctx.obj = Context(profile=profile, local=local, as_json=as_json)


def main() -> None:
    """Run the tucli command-line interface."""
    cli()


if __name__ == "__main__":
    main()
