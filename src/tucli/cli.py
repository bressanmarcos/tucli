"""Command-line interface for tucli.

Global options select the app profile, the transport (cloud or local
LAN) and the output format. Commands cover setup, login, homes,
devices, generic data point access and the vacuum, lamp and feeder
profiles.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import click

from tucli import __version__
from tucli.apk import extract_apk
from tucli.client import TuyaClient
from tucli.config import Profile, Session, State, env_path, load_profile, write_env_file
from tucli.devices import VacuumProfile, inferred_category, profile_for
from tucli.devices.vacuum import CISTERN_LEVELS, SUCTION_LEVELS
from tucli.errors import AmbiguousDeviceError, TucliError
from tucli.models import Device, parse_devices, parse_homes, resolve_device
from tucli.schema import DeviceSchema, coerce_value, parse_schema
from tucli.transport import CloudTransport, LocalTransport, Transport

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass
class Context:
    """Global options shared across subcommands.

    Attributes:
        profile_name: Name of the app profile to use.
        local: Whether to run over the local LAN transport.
        as_json: Whether to emit machine-readable JSON output.
        host: LAN address override for the local transport.
        port: LAN port override for the local transport.
        home_id: Home filter, when given.
    """

    profile_name: str = "smartlife"
    local: bool = False
    as_json: bool = False
    host: str | None = None
    port: int = 6668
    home_id: str | None = None

    @property
    def profile(self) -> Profile:
        """Loaded app profile."""
        return load_profile(self.profile_name)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="tucli")
@click.option(
    "--profile",
    "profile_name",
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
    "--host", default=None, help="LAN address override for --local (isolated networks)."
)
@click.option(
    "--port",
    default=6668,
    show_default=True,
    type=int,
    help="LAN port override for --local.",
)
@click.option(
    "--home", "home_id", default=None, help="Restrict device lookup to one home id."
)
@click.option(
    "--json", "as_json", is_flag=True, help="Emit machine-readable JSON output."
)
@click.pass_context
def cli(
    ctx: click.Context,
    profile_name: str,
    local: bool,
    host: str | None,
    port: int,
    home_id: str | None,
    as_json: bool,
) -> None:
    """Unofficial CLI for Tuya / Smart Life and other white-label apps."""
    ctx.obj = Context(
        profile_name=profile_name,
        local=local,
        as_json=as_json,
        host=host,
        port=port,
        home_id=home_id,
    )


def main() -> None:
    """Run the tucli command-line interface."""
    cli()


@cli.command()
@click.argument("apk", type=click.Path(exists=True, dir_okay=False))
@click.option(
    "--output",
    type=click.Path(dir_okay=False),
    default=None,
    help="Where to write the .env file (default: profile file).",
)
@click.pass_obj
def setup(ctx: Context, apk: str, output: str | None) -> None:
    """Extract app credentials from an APK into a .env file."""
    try:
        values = extract_apk(Path(apk))
        target = Path(output) if output else env_path(ctx.profile_name)
        write_env_file(target, values)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    result = {"written": str(target), "package": values.get("TUCLI_APP_PACKAGE")}
    _emit(ctx, result, f"Wrote {target} for {result['package']}.")


@cli.command()
@click.option("--email", prompt=True, help="Account email.")
@click.option("--password", prompt=True, hide_input=True, help="Account password.")
@click.option(
    "--country-code",
    default="55",
    show_default=True,
    help="Phone country code of the account region.",
)
@click.pass_obj
def login(ctx: Context, email: str, password: str, country_code: str) -> None:
    """Log in and save the session."""
    try:
        profile = ctx.profile
        profile.require_complete()
        with TuyaClient(profile) as client:
            client.login(email, password, country_code=country_code)
            session = client.export_session()
        session.save(profile.session_path)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(
        ctx,
        {"logged_in": email, "profile": ctx.profile_name},
        f"Logged in as {email} (profile {ctx.profile_name}).",
    )


@cli.command()
@click.pass_obj
def homes(ctx: Context) -> None:
    """List homes in the account."""
    try:
        with _client(ctx) as client:
            result = [
                {"gid": h.gid, "name": h.name} for h in parse_homes(client.homes())
            ]
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    human = "\n".join(f"{h['gid']}  {h['name']}" for h in result) or "No homes."
    _emit(ctx, result, human)


@cli.command()
@click.pass_obj
def devices(ctx: Context) -> None:
    """List devices in the account."""
    try:
        with _client(ctx) as client:
            result = [
                _summary_with_category(client, device)
                for device in _all_devices(ctx, client)
            ]
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    lines = [
        f"{i['name']}  [{i['category'] or '?'}]  "
        f"{'online' if i['online'] else 'offline'}  {i['device_id']}"
        + (f"  ({i['home_name']})" if i["home_name"] else "")
        for i in result
    ]
    _emit(ctx, result, "\n".join(lines) or "No devices.")


@cli.command()
@click.argument("query")
@click.pass_obj
def use(ctx: Context, query: str) -> None:
    """Select the default device by name or id."""
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
        State(
            device_id=device.device_id, device_name=device.name, home_id=device.home_id
        ).save(ctx.profile.state_path)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(ctx, device.summary(), f"Selected {device.name} ({device.device_id}).")


@cli.group()
def dps() -> None:
    """Generic data point access by code or id."""


@dps.command("list")
@click.argument("query", required=False)
@click.pass_obj
def dps_list(ctx: Context, query: str | None) -> None:
    """List data points and current values."""
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            schema, transport = _schema_and_transport(ctx, client, device)
            values = transport.get_dps()
            rows = [
                {
                    "id": d.id,
                    "code": d.code,
                    "mode": d.mode,
                    "type": d.type,
                    "value": values.get(d.id),
                }
                for d in sorted(schema.by_code.values(), key=lambda d: int(d.id))
            ]
            result = {"device": device.summary(), "dps": rows}
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    human = "\n".join(
        f"{r['id']:>4}  {r['code']:<28} {r['mode']:<3} {r['value']!r}"
        for r in result["dps"]
    )
    _emit(ctx, result, human)


@dps.command("get")
@click.argument("code")
@click.argument("query", required=False)
@click.pass_obj
def dps_get(ctx: Context, code: str, query: str | None) -> None:
    """Read one data point by code or id."""
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            schema, transport = _schema_and_transport(ctx, client, device)
            definition = schema.definition(code)
            result = {
                "device_id": device.device_id,
                "id": definition.id,
                "code": definition.code,
                "value": transport.get_dps().get(definition.id),
            }
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(ctx, result, f"{result['code']} = {result['value']!r}")


@dps.command("set")
@click.argument("code")
@click.argument("value")
@click.argument("query", required=False)
@click.pass_obj
def dps_set(ctx: Context, code: str, value: str, query: str | None) -> None:
    """Write one data point by code or id."""
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            schema, transport = _schema_and_transport(ctx, client, device)
            definition = schema.definition(code)
            if not definition.writable:
                raise TucliError(f"{definition.code} is read-only")
            typed = coerce_value(definition, value)
            transport.set_dps({definition.id: typed})
            result = {
                "device_id": device.device_id,
                "id": definition.id,
                "code": definition.code,
                "value": typed,
            }
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(ctx, result, f"{result['code']} = {result['value']!r}")


@cli.group()
def vacuum() -> None:
    """Robot vacuum commands."""


@vacuum.command("status")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_status(ctx: Context, query: str | None) -> None:
    """Show vacuum status."""
    _device_action(ctx, query, "vacuum", lambda p, s, t: p.status(s, t), "")


@vacuum.command("start")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_start(ctx: Context, query: str | None) -> None:
    """Start cleaning."""
    _device_action(
        ctx, query, "vacuum", lambda p, s, t: p.start(s, t), "Cleaning started."
    )


@vacuum.command("pause")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_pause(ctx: Context, query: str | None) -> None:
    """Pause cleaning."""
    _device_action(ctx, query, "vacuum", lambda p, s, t: p.pause(s, t), "Paused.")


@vacuum.command("resume")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_resume(ctx: Context, query: str | None) -> None:
    """Resume cleaning."""
    _device_action(
        ctx, query, "vacuum", lambda p, s, t: p.pause(s, t, paused=False), "Resumed."
    )


@vacuum.command("dock")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_dock(ctx: Context, query: str | None) -> None:
    """Send the vacuum back to its dock."""
    _device_action(
        ctx, query, "vacuum", lambda p, s, t: p.dock(s, t), "Returning to dock."
    )


@vacuum.command("find")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_find(ctx: Context, query: str | None) -> None:
    """Make the vacuum beep."""
    _device_action(ctx, query, "vacuum", lambda p, s, t: p.find(s, t), "Beeping.")


@vacuum.command("suction")
@click.argument("level", type=click.Choice(SUCTION_LEVELS))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_suction(ctx: Context, level: str, query: str | None) -> None:
    """Set suction level."""
    _device_action(
        ctx,
        query,
        "vacuum",
        lambda p, s, t: p.set_suction(s, t, level),
        f"Suction: {level}.",
    )


@vacuum.command("cistern")
@click.argument("level", type=click.Choice(CISTERN_LEVELS))
@click.argument("query", required=False)
@click.pass_obj
def vacuum_cistern(ctx: Context, level: str, query: str | None) -> None:
    """Set mop water level."""
    _device_action(
        ctx,
        query,
        "vacuum",
        lambda p, s, t: p.set_cistern(s, t, level),
        f"Cistern: {level}.",
    )


@vacuum.command("volume")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def vacuum_volume(ctx: Context, percent: int, query: str | None) -> None:
    """Set voice volume (0 to 100)."""
    _device_action(
        ctx,
        query,
        "vacuum",
        lambda p, s, t: p.set_volume(s, t, percent),
        f"Volume: {percent}.",
    )


@vacuum.command("rooms")
@click.argument("query", required=False)
@click.pass_obj
def vacuum_rooms(ctx: Context, query: str | None) -> None:
    """List map rooms and labels."""
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            rooms = VacuumProfile().map_rooms(client, device.device_id)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    human = "\n".join(f"{room['room_id']:>3}  {room['name']}" for room in rooms)
    _emit(ctx, rooms, human)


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
    ctx: Context,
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
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            schema, transport = _schema_and_transport(ctx, client, device)
            profile = VacuumProfile()
            if rooms:
                room_ids = _room_ids(client, device, rooms)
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
    _emit(ctx, {"ok": True}, human)


@vacuum.command("reset-map")
@click.argument("query", required=False)
@click.confirmation_option(prompt="Reset the map? Rooms and labels will be lost.")
@click.pass_obj
def vacuum_reset_map(ctx: Context, query: str | None) -> None:
    """Reset the vacuum map (destructive)."""
    _device_action(
        ctx, query, "vacuum", lambda p, s, t: p.reset_map(s, t), "Map reset sent."
    )


@cli.group()
def lamp() -> None:
    """Lamp commands."""


@lamp.command("status")
@click.argument("query", required=False)
@click.pass_obj
def lamp_status(ctx: Context, query: str | None) -> None:
    """Show lamp status."""
    _device_action(ctx, query, "lamp", lambda p, s, t: p.status(s, t), "")


@lamp.command("on")
@click.argument("query", required=False)
@click.pass_obj
def lamp_on(ctx: Context, query: str | None) -> None:
    """Turn the lamp on."""
    _device_action(ctx, query, "lamp", lambda p, s, t: p.set_power(s, t, True), "On.")


@lamp.command("off")
@click.argument("query", required=False)
@click.pass_obj
def lamp_off(ctx: Context, query: str | None) -> None:
    """Turn the lamp off."""
    _device_action(ctx, query, "lamp", lambda p, s, t: p.set_power(s, t, False), "Off.")


@lamp.command("brightness")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def lamp_brightness(ctx: Context, percent: int, query: str | None) -> None:
    """Set brightness (0 to 100)."""
    _device_action(
        ctx,
        query,
        "lamp",
        lambda p, s, t: p.set_brightness(s, t, percent),
        f"Brightness: {percent}.",
    )


@lamp.command("temperature")
@click.argument("percent", type=int)
@click.argument("query", required=False)
@click.pass_obj
def lamp_temperature(ctx: Context, percent: int, query: str | None) -> None:
    """Set white temperature (0 warm to 100 cold)."""
    _device_action(
        ctx,
        query,
        "lamp",
        lambda p, s, t: p.set_temperature(s, t, percent),
        f"Temperature: {percent}.",
    )


@cli.group()
def feeder() -> None:
    """Pet feeder commands."""


@feeder.command("status")
@click.argument("query", required=False)
@click.pass_obj
def feeder_status(ctx: Context, query: str | None) -> None:
    """Show feeder status."""
    _device_action(ctx, query, "feeder", lambda p, s, t: p.status(s, t), "")


@feeder.command("feed")
@click.option(
    "--portions", default=1, show_default=True, type=int, help="Portions to serve."
)
@click.argument("query", required=False)
@click.pass_obj
def feeder_feed(ctx: Context, portions: int, query: str | None) -> None:
    """Serve portions now."""
    _device_action(
        ctx,
        query,
        "feeder",
        lambda p, s, t: p.feed(s, t, portions),
        f"Serving {portions} portion(s).",
    )


def _emit(ctx: Context, data: Any, human: str | None = None) -> None:
    if ctx.as_json or human is None:
        click.echo(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    elif human:
        click.echo(human)
    else:
        click.echo(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def _client(ctx: Context, *, require_session: bool = True) -> TuyaClient:
    profile = ctx.profile
    profile.require_complete()
    client = TuyaClient(profile)
    session = Session.load(profile.session_path)
    if session is not None:
        client.load_session(session)
    elif require_session:
        raise TucliError("not logged in: run `tucli login` first")
    return client


def _summary_with_category(client: TuyaClient, device: Device) -> dict[str, Any]:
    summary = device.summary()
    if summary["category"] is None:
        try:
            schema = parse_schema(client.device_get(device.device_id))
        except TucliError:
            return summary
        summary["category"] = schema.category or inferred_category(schema.by_code)
    return summary


def _all_devices(ctx: Context, client: TuyaClient) -> list[Device]:
    homes = parse_homes(client.homes())
    if ctx.home_id:
        homes = [h for h in homes if h.gid == ctx.home_id]
    devices: list[Device] = []
    for home in homes:
        devices.extend(
            parse_devices(
                client.devices(home.gid), home_id=home.gid, home_name=home.name
            )
        )
    return devices


def _resolve(ctx: Context, client: TuyaClient, query: str | None) -> Device:
    devices = _all_devices(ctx, client)
    if query:
        try:
            return resolve_device(query, devices)
        except AmbiguousDeviceError as exc:
            lines = "\n".join(
                f"  {d.name} ({d.device_id})"
                + (f" in {d.home_name}" if d.home_name else "")
                for d in exc.candidates
            )
            raise TucliError(f"{exc}\n{lines}") from exc
    state = State.load(ctx.profile.state_path)
    if state.device_id:
        for device in devices:
            if device.device_id == state.device_id:
                return device
        raise TucliError(
            "selected device is not in this account anymore: "
            "run `tucli use <device>` again"
        )
    raise TucliError("no device given and none selected: run `tucli use <device>`")


def _schema_and_transport(
    ctx: Context, client: TuyaClient, device: Device
) -> tuple[DeviceSchema, Transport]:
    schema = parse_schema(client.device_get(device.device_id))
    if not schema.device_id:
        schema.device_id = device.device_id
    if not schema.name:
        schema.name = device.name
    if ctx.local:
        transport: Transport = LocalTransport.from_schema(
            schema, host=ctx.host, port=ctx.port
        )
    else:
        transport = CloudTransport(client, device.device_id)
    return schema, transport


def _device_action(
    ctx: Context,
    query: str | None,
    profile_name: str,
    action: Callable[[Any, DeviceSchema, Transport], Any],
    human: str,
) -> None:
    try:
        with _client(ctx) as client:
            device = _resolve(ctx, client, query)
            schema, transport = _schema_and_transport(ctx, client, device)
            profile = profile_for(schema.category, schema.product_id, schema.by_code)
            if profile.name != profile_name:
                raise TucliError(
                    f"{device.name} is a {profile.name} device, not {profile_name}"
                )
            result = action(profile, schema, transport)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(ctx, result if isinstance(result, dict) else {"ok": True}, human)


def _room_ids(client: TuyaClient, device: Device, rooms: str) -> list[int]:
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


if __name__ == "__main__":
    main()
