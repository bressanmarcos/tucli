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


@feeder.command("set-plan")
@click.argument("plan")
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def feeder_set_plan(ctx: CLIContext, plan: str, query: str | None) -> None:
    """Replace the schedule: feeder set-plan "06:00=3,12:00=4,22:00=3"."""
    entries = []
    for part in plan.split(","):
        time_text, _, portions_text = part.partition("=")
        hour_text, _, minute_text = time_text.partition(":")
        entries.append((int(hour_text), int(minute_text), int(portions_text)))
    ctx.device_action(
        query,
        "feeder",
        lambda p, s, t: p.set_meal_plan(s, t, entries),
        f"Meal plan: {plan}.",
    )


@feeder.command("factory-reset")
@click.argument("query", required=False)
@click.confirmation_option(
    prompt="Factory reset the feeder? Schedule and pairing will be lost."
)
@click.pass_obj
def feeder_factory_reset(ctx: CLIContext, query: str | None) -> None:
    """Reset the feeder to factory settings (destructive)."""
    ctx.device_action(
        query,
        "feeder",
        lambda p, s, t: p.factory_reset(s, t),
        "Factory reset sent.",
    )
