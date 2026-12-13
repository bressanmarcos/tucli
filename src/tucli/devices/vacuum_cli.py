"""Robot vacuum commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import click

from tucli.devices.vacuum import CISTERN_LEVELS, SUCTION_LEVELS, VacuumProfile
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
