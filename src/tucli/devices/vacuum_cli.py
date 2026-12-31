"""Robot vacuum commands."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import click

from tucli.devices.vacuum import (
    CISTERN_LEVELS,
    CONSUMABLES,
    DEFAULT_TIMEZONE_OFFSET,
    DIRECTIONS,
    SUCTION_LEVELS,
    VacuumProfile,
)
from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.cli_context import CLIContext
    from tucli.client import TuyaClient
    from tucli.models import Device


@click.group()
def vacuum() -> None:
    """Robot vacuum commands."""


@vacuum.command("status")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_status(ctx: CLIContext, query: str | None) -> None:
    """Show vacuum status."""
    ctx.device_action(query, "vacuum", lambda p, s, t: p.status(s, t), "")


@vacuum.command("start")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_start(ctx: CLIContext, query: str | None) -> None:
    """Start cleaning."""
    ctx.device_action(
        query, "vacuum", lambda p, s, t: p.start(s, t), "Cleaning started."
    )


@vacuum.command("pause")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_pause(ctx: CLIContext, query: str | None) -> None:
    """Pause cleaning."""
    ctx.device_action(query, "vacuum", lambda p, s, t: p.pause(s, t), "Paused.")


@vacuum.command("resume")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_resume(ctx: CLIContext, query: str | None) -> None:
    """Resume cleaning."""
    ctx.device_action(
        query, "vacuum", lambda p, s, t: p.pause(s, t, paused=False), "Resumed."
    )


@vacuum.command("dock")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_dock(ctx: CLIContext, query: str | None) -> None:
    """Send the vacuum back to its dock."""
    ctx.device_action(
        query, "vacuum", lambda p, s, t: p.dock(s, t), "Returning to dock."
    )


@vacuum.command("find")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_find(ctx: CLIContext, query: str | None) -> None:
    """Make the vacuum beep."""
    ctx.device_action(query, "vacuum", lambda p, s, t: p.find(s, t), "Beeping.")


@vacuum.command("suction")
@click.argument("level", type=click.Choice(SUCTION_LEVELS))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_suction(ctx: CLIContext, level: str, query: str | None) -> None:
    """Set suction level."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_suction(s, t, level),
        f"Suction: {level}.",
    )


@vacuum.command("cistern")
@click.argument("level", type=click.Choice(CISTERN_LEVELS))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_cistern(ctx: CLIContext, level: str, query: str | None) -> None:
    """Set mop water level."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_cistern(s, t, level),
        f"Cistern: {level}.",
    )


@vacuum.command("volume")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def vacuum_volume(ctx: CLIContext, percent: int, query: str | None) -> None:
    """Set voice volume (0 to 100)."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_volume(s, t, percent),
        f"Volume: {percent}.",
    )


def _setting_command(command: str, setting: str, help_text: str) -> None:
    """Register an on/off setting command."""

    @vacuum.command(command, help=help_text)
    @click.argument("state", type=click.Choice(["on", "off"]))
    @click.argument("query", required=False)
    @click.pass_obj
    def _command(ctx: CLIContext, state: str, query: str | None) -> None:
        ctx.device_action(
            query,
            "vacuum",
            lambda p, s, t: p.set_setting(s, t, setting, state == "on"),
            f"{command}: {state}.",
        )


_setting_command("auto-boost", "auto_boost", "Boost suction on carpet.")
_setting_command("y-mop", "y_mop", "Mop in a Y pattern.")
_setting_command("break-clean", "break_clean", "Resume after charging.")
_setting_command("customize", "customize", "Use per-room preferences.")
_setting_command("do-not-disturb", "do_not_disturb", "Do not disturb mode.")


@vacuum.command("light")
@click.argument("state", type=click.Choice(["on", "off"]))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_light(ctx: CLIContext, state: str, query: str | None) -> None:
    """Set the robot light."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_light(s, t, state == "on"),
        f"Light: {state}.",
    )


@vacuum.command("collect-dust")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_collect_dust(ctx: CLIContext, query: str | None) -> None:
    """Make the dock collect dust now."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.collect_dust(s, t),
        "Collecting dust.",
    )


@vacuum.command("dust-interval")
@click.argument("count", type=int)
@click.argument("query", required=False)
@click.pass_obj
def vacuum_dust_interval(ctx: CLIContext, count: int, query: str | None) -> None:
    """Collect dust every COUNT cleanings (0 to 4)."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_dust_collection_num(s, t, count),
        f"Dust interval: {count}.",
    )


@vacuum.command("reset-consumable")
@click.argument("name", type=click.Choice(CONSUMABLES))
@click.argument("query", required=False)
@click.confirmation_option(
    prompt="Reset this life counter? The recorded wear will be lost."
)
@click.pass_obj
def vacuum_reset_consumable(ctx: CLIContext, name: str, query: str | None) -> None:
    """Reset a consumable life counter after replacing the part."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.reset_consumable(s, t, name),
        f"Consumable reset: {name}.",
    )


@vacuum.command("drive")
@click.argument("direction", type=click.Choice(DIRECTIONS))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_drive(ctx: CLIContext, direction: str, query: str | None) -> None:
    """Drive manually: vacuum drive forward, then vacuum drive stop."""
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.drive(s, t, direction),
        f"Drive: {direction}.",
    )


@vacuum.command("schedules")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_schedules(ctx: CLIContext, query: str | None) -> None:
    """Show cleaning schedules: days, time and rooms."""
    ctx.device_action(query, "vacuum", lambda p, s, t: p.schedules(s, t), "")


@vacuum.command("set-schedules")
@click.argument("schedules_json")
@click.option(
    "--timezone-offset", type=int, default=DEFAULT_TIMEZONE_OFFSET, show_default=True
)
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def vacuum_set_schedules(
    ctx: CLIContext,
    schedules_json: str,
    timezone_offset: int,
    query: str | None,
) -> None:
    """Replace schedules from JSON, as shown by vacuum schedules."""
    try:
        schedules = json.loads(schedules_json)
    except ValueError as error:
        raise TucliError(f"invalid schedules JSON: {error}") from error
    if not isinstance(schedules, list):
        raise TucliError("schedules JSON must be a list")
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_schedules(
            s, t, schedules, timezone_offset=timezone_offset
        ),
        f"Schedules set: {len(schedules)}.",
    )


@vacuum.command("room-properties")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_room_properties(ctx: CLIContext, query: str | None) -> None:
    """Show per-room suction, water and passes last reported."""
    ctx.device_action(query, "vacuum", lambda p, s, t: p.room_properties(s, t), "")


@vacuum.command("set-room-properties")
@click.argument("rooms")
@click.option("--passes", type=int, default=1, show_default=True)
@click.option(
    "--y-mop", type=click.Choice(["on", "off"]), default="on", show_default=True
)
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def vacuum_set_room_properties(
    ctx: CLIContext,
    rooms: str,
    passes: int,
    y_mop: str,
    query: str | None,
) -> None:
    """Set per-room preferences: 1:strong/middle,2:normal/low."""
    properties = []
    for entry in rooms.split(","):
        room_id, _, levels = entry.partition(":")
        suction, _, cistern = levels.partition("/")
        if not room_id.isdigit() or not suction or not cistern:
            raise TucliError(f"invalid room entry {entry!r}, use id:suction/cistern")
        properties.append(
            {
                "room_id": int(room_id),
                "suction": suction,
                "cistern": cistern,
                "y_mop": y_mop == "on",
                "clean_times": passes,
            }
        )
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_room_properties(s, t, properties),
        f"Room properties set for {len(properties)} rooms.",
    )


@vacuum.command("set-room-order")
@click.argument("rooms")
@click.option("--query", default=None, help="Device name or id.")
@click.pass_obj
def vacuum_set_room_order(ctx: CLIContext, rooms: str, query: str | None) -> None:
    """Set global room order, experimental: 5,7,2,1."""
    try:
        room_ids = [int(room) for room in rooms.split(",")]
    except ValueError as error:
        raise TucliError("rooms must be comma-separated ids") from error
    ctx.device_action(
        query,
        "vacuum",
        lambda p, s, t: p.set_room_order(s, t, room_ids),
        f"Room order set: {rooms}.",
    )


@vacuum.command("rooms")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_rooms(ctx: CLIContext, query: str | None) -> None:
    """List map rooms and labels."""
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
            rooms = VacuumProfile().map_rooms(client, device.device_id)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    human = "\n".join(f"{room['room_id']:>3}  {room['name']}" for room in rooms)
    ctx.emit(rooms, human)


@vacuum.command("clean")
@click.option(
    "--rooms",
    default=None,
    help="Comma-separated room names or ids, from `tucli vacuum rooms`.",
)
@click.option("--times", default=1, show_default=True, type=int, help="Passes.")
@click.option("--spot", default=None, help="Spot to clean as X,Y in map meters.")
@click.option(
    "--zone", default=None, help="Zone rectangle as X1,Y1,X2,Y2 in map meters."
)
@click.argument("query", required=False)
@click.pass_obj
def vacuum_clean(
    ctx: CLIContext,
    rooms: str | None,
    times: int,
    spot: str | None,
    zone: str | None,
    query: str | None,
) -> None:
    """Clean rooms, a spot, a zone, or everywhere."""
    if sum([bool(rooms), bool(spot), bool(zone)]) > 1:
        raise click.ClickException("use only one of --rooms, --spot, --zone")
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
            schema, transport = ctx.schema_and_transport(client, device)
            profile = VacuumProfile()
            if rooms:
                room_ids = resolve_room_ids(client, device, rooms)
                profile.clean_rooms(schema, transport, room_ids, clean_times=times)
                human = f"Cleaning rooms {room_ids}."
            elif spot:
                x_text, y_text = spot.split(",", 1)
                profile.clean_spot(schema, transport, float(x_text), float(y_text))
                human = f"Cleaning spot {spot}."
            elif zone:
                parts = [float(part) for part in zone.split(",")]
                if len(parts) != 4:
                    raise TucliError("--zone expects X1,Y1,X2,Y2")
                profile.clean_zone(
                    schema,
                    transport,
                    (parts[0], parts[1], parts[2], parts[3]),
                    clean_times=times,
                )
                human = f"Cleaning zone {zone}."
            else:
                profile.start(schema, transport)
                human = "Cleaning started."
    except (TucliError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    ctx.emit({"ok": True}, human)


@vacuum.command("reset-map")
@click.argument("query", required=False)
@click.confirmation_option(prompt="Reset the map? Rooms and labels will be lost.")
@click.pass_obj
def vacuum_reset_map(ctx: CLIContext, query: str | None) -> None:
    """Reset the vacuum map (destructive)."""
    ctx.device_action(
        query, "vacuum", lambda p, s, t: p.reset_map(s, t), "Map reset sent."
    )


def resolve_room_ids(client: TuyaClient, device: Device, rooms: str) -> list[int]:
    """Resolve room names or ids against the vacuum map."""
    wanted = [part.strip() for part in rooms.split(",") if part.strip()]
    if all(part.isdigit() for part in wanted):
        return [int(part) for part in wanted]
    known = VacuumProfile().map_rooms(client, device.device_id)
    by_name = {room["name"].lower(): room["room_id"] for room in known}
    room_ids: list[int] = []
    for part in wanted:
        if part.isdigit():
            room_ids.append(int(part))
        elif part.lower() in by_name:
            room_ids.append(int(by_name[part.lower()]))
        else:
            names = ", ".join(room["name"] for room in known)
            raise TucliError(f"unknown room {part!r}; map rooms: {names}")
    return room_ids
