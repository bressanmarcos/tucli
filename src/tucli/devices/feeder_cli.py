"""Pet feeder commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from tucli.cli_context import CLIContext


@click.group()
def feeder() -> None:
    """Pet feeder commands."""


@feeder.command("status")
@click.argument("query", required=False)
@click.pass_obj
def feeder_status(ctx: CLIContext, query: str | None) -> None:
    """Show feeder status."""
    ctx.device_action(query, "feeder", lambda p, s, t: p.status(s, t), "")


@feeder.command("feed")
@click.option(
    "--portions", default=1, show_default=True, type=int, help="Portions to serve."
)
@click.argument("query", required=False)
@click.pass_obj
def feeder_feed(ctx: CLIContext, portions: int, query: str | None) -> None:
    """Serve portions now."""
    ctx.device_action(
        query,
        "feeder",
        lambda p, s, t: p.feed(s, t, portions),
        f"Serving {portions} portion(s).",
    )
