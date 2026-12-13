"""Lamp commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import click

if TYPE_CHECKING:
    from tucli.cli_context import CLIContext


@click.group()
def lamp() -> None:
    """Lamp commands."""


@lamp.command("status")
@click.argument("query", required=False)
@click.pass_obj
def lamp_status(ctx: CLIContext, query: str | None) -> None:
    """Show lamp status."""
    ctx.device_action(query, "lamp", lambda p, s, t: p.status(s, t), "")


@lamp.command("on")
@click.argument("query", required=False)
@click.pass_obj
def lamp_on(ctx: CLIContext, query: str | None) -> None:
    """Turn the lamp on."""
    ctx.device_action(query, "lamp", lambda p, s, t: p.set_power(s, t, True), "On.")


@lamp.command("off")
@click.argument("query", required=False)
@click.pass_obj
def lamp_off(ctx: CLIContext, query: str | None) -> None:
    """Turn the lamp off."""
    ctx.device_action(query, "lamp", lambda p, s, t: p.set_power(s, t, False), "Off.")


@lamp.command("brightness")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def lamp_brightness(ctx: CLIContext, percent: int, query: str | None) -> None:
    """Set brightness (0 to 100)."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_brightness(s, t, percent),
        f"Brightness: {percent}.",
    )


@lamp.command("temperature")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def lamp_temperature(ctx: CLIContext, percent: int, query: str | None) -> None:
    """Set white temperature (0 warm to 100 cold, white mode)."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_temperature(s, t, percent),
        f"Temperature: {percent}.",
    )


@lamp.command("color")
@click.argument("color")
@click.argument("query", required=False)
@click.pass_obj
def lamp_color(ctx: CLIContext, color: str, query: str | None) -> None:
    """Set color by name (red, blue, ...) or RGB hex (#ff8800)."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_color(s, t, color),
        f"Color: {color}.",
    )


@lamp.command("white")
@click.argument("query", required=False)
@click.pass_obj
def lamp_white(ctx: CLIContext, query: str | None) -> None:
    """Switch back to white mode."""
    ctx.device_action(query, "lamp", lambda p, s, t: p.set_white(s, t), "White.")
