"""Lamp commands."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import click

if TYPE_CHECKING:
    from pathlib import Path

    from tucli.cli_context import CLIContext
    from tucli.devices.lamp import LampProfile
    from tucli.devices.schema import DeviceSchema
    from tucli.transport import Transport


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


@lamp.command("music")
@click.option(
    "--source",
    type=click.Choice(["mic", "file", "monitor", "stdin"]),
    default="mic",
    show_default=True,
    help="Audio source: microphone, file, system monitor, or PCM on stdin.",
)
@click.option("--file", "file_path", type=click.Path(exists=True), help="Audio file.")
@click.option("--device", help="Microphone device name.")
@click.option(
    "--sensitivity",
    type=float,
    default=1.0,
    show_default=True,
    help="Bass sensitivity multiplier.",
)
@click.option(
    "--fps",
    type=click.FloatRange(0.5, 30),
    default=4.0,
    show_default=True,
    help="Frames per second sent to the lamp.",
)
@click.argument("query", required=False)
@click.pass_obj
def lamp_music(
    ctx: CLIContext,
    source: str,
    file_path: str | None,
    device: str | None,
    sensitivity: float,
    fps: float,
    query: str | None,
) -> None:
    """Sync the lamp to audio until Ctrl+C (needs the music extra).

    The app panel sends a frame every 300 ms. Over the cloud each
    publish takes longer than that, so use --local for real sync.
    """
    from pathlib import Path

    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: _run_music(
            p,
            s,
            t,
            source=source,
            path=Path(file_path) if file_path else None,
            device=device,
            sensitivity=sensitivity,
            fps=fps,
        ),
        "Music stopped.",
    )


def _run_music(
    profile: LampProfile,
    schema: DeviceSchema,
    transport: Transport,
    *,
    source: str,
    path: Path | None,
    device: str | None,
    sensitivity: float,
    fps: float,
) -> dict[str, Any]:
    """Stream music frames to the lamp, restoring its mode at the end."""
    import math
    import time

    from tucli.music import MusicFrames, audio_blocks

    previous = profile.status(schema, transport)["values"].get("mode")
    frames = MusicFrames(sensitivity=sensitivity)
    blocksize = max(512, min(8192, 2 ** round(math.log2(44100 / fps))))
    sent = 0
    deadline = time.monotonic()
    click.echo("Syncing to audio. Ctrl+C stops.", err=True)
    try:
        for block in audio_blocks(
            source,
            path=path,
            device=device,
            blocksize=blocksize,
        ):
            hue, saturation, value = frames.frame(block)
            profile.set_music_frame(schema, transport, hue, saturation, value)
            sent += 1
            deadline += 1 / fps
            time.sleep(max(0.0, deadline - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        if previous in ("white", "colour", "scene"):
            profile.set_mode(schema, transport, previous)
    return {"frames": sent}


@lamp.command("scene")
@click.argument("colors", nargs=-1, required=True)
@click.option(
    "--transition",
    type=click.Choice(["static", "jump", "gradient"]),
    default="gradient",
    show_default=True,
    help="How the scene moves between colors.",
)
@click.option("--interval", type=int, default=30, show_default=True)
@click.option("--duration", type=int, default=30, show_default=True)
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def lamp_scene(
    ctx: CLIContext,
    colors: tuple[str, ...],
    transition: str,
    interval: int,
    duration: int,
    query: str | None,
) -> None:
    """Cycle through colors, like the app effects: lamp scene red blue."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_scene(s, t, list(colors), transition, interval, duration),
        f"Scene: {' '.join(colors)}.",
    )


@lamp.command("timer")
@click.argument("minutes", type=int)
@click.argument("query", required=False)
@click.pass_obj
def lamp_timer(ctx: CLIContext, minutes: int, query: str | None) -> None:
    """Turn off after MINUTES (0 cancels)."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_timer(s, t, minutes),
        f"Timer: {minutes} minutes." if minutes else "Timer cancelled.",
    )


@lamp.command("do-not-disturb")
@click.argument("state", type=click.Choice(["on", "off"]))
@click.argument("query", required=False)
@click.pass_obj
def lamp_do_not_disturb(ctx: CLIContext, state: str, query: str | None) -> None:
    """Keep the lamp off after a power cut: lamp do-not-disturb on."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_do_not_disturb(s, t, state == "on"),
        f"Do not disturb: {state}.",
    )


@lamp.command("power-memory")
@click.argument("mode", type=click.Choice(["default", "restore", "custom"]))
@click.option("--color", default=None, help="Custom state color name or RGB hex.")
@click.option("--brightness", type=int, default=None, help="Custom white brightness.")
@click.option("--temperature", type=int, default=None, help="Custom white temperature.")
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def lamp_power_memory(
    ctx: CLIContext,
    mode: str,
    color: str | None,
    brightness: int | None,
    temperature: int | None,
    query: str | None,
) -> None:
    """Set the state after power returns: lamp power-memory restore."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_power_memory(s, t, mode, color, brightness, temperature),
        f"Power memory: {mode}.",
    )


@lamp.command("rhythm")
@click.argument("state", type=click.Choice(["on", "off"]))
@click.argument("query", required=False)
@click.pass_obj
def lamp_rhythm(ctx: CLIContext, state: str, query: str | None) -> None:
    """Turn the circadian rhythm plan on or off."""
    ctx.device_action(
        query,
        "lamp",
        lambda p, s, t: p.set_rhythm(s, t, state == "on"),
        f"Rhythm: {state}.",
    )


def _sleep_wake_command(command: str, plan: str, help_text: str) -> None:
    """Register a sleep or wake-up plan command."""

    @lamp.command(command, help=help_text)
    @click.argument("start", required=False)
    @click.option("--minutes", type=int, default=30, show_default=True)
    @click.option("--brightness", type=int, default=50, show_default=True)
    @click.option("--temperature", type=int, default=0, show_default=True)
    @click.option("--hold", type=int, default=0, show_default=True)
    @click.option("--query", default=None, help="Device name or id.")
    @click.pass_obj
    def _command(
        ctx: CLIContext,
        start: str | None,
        minutes: int,
        brightness: int,
        temperature: int,
        hold: int,
        query: str | None,
    ) -> None:
        ctx.device_action(
            query,
            "lamp",
            lambda p, s, t: p.set_sleep_wake(
                s, t, plan, start, minutes, brightness, temperature, hold
            ),
            f"{command}: {start or 'off'}.",
        )


_sleep_wake_command("sleep-plan", "sleep", "Fade out from HH:MM; no time clears it.")
_sleep_wake_command("wake-plan", "wakeup", "Fade in from HH:MM; no time clears it.")
