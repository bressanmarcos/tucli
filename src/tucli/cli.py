"""Command-line interface for tucli.

Global options select the app profile, the transport (cloud or local
LAN) and the output format. This module holds the account-level
commands and generic data point access; device command groups live
beside their profiles in ``tucli.devices``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import click

from tucli import __version__
from tucli.apk import extract_apk
from tucli.cli_context import CLIContext
from tucli.client import TuyaClient
from tucli.config import State, env_path, write_env_file
from tucli.devices import inferred_category
from tucli.devices.feeder_cli import feeder
from tucli.devices.lamp_cli import lamp
from tucli.devices.schema import coerce_value, parse_schema
from tucli.devices.vacuum_cli import vacuum
from tucli.errors import TucliError
from tucli.models import Device, parse_homes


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
    "--local-version",
    default=None,
    type=float,
    help="Local protocol version override for --local (for example 3.4).",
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
    local_version: float | None,
    home_id: str | None,
    as_json: bool,
) -> None:
    """Unofficial CLI for Tuya / Smart Life and other white-label apps."""
    ctx.obj = CLIContext(
        profile_name=profile_name,
        local=local,
        as_json=as_json,
        host=host,
        port=port,
        local_version=local_version,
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
def setup(ctx: CLIContext, apk: str, output: str | None) -> None:
    """Extract app credentials from an APK into a .env file."""
    try:
        values = extract_apk(Path(apk))
        target = Path(output) if output else env_path(ctx.profile_name)
        write_env_file(target, values)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    result = {"written": str(target), "package": values.get("TUCLI_APP_PACKAGE")}
    ctx.emit(result, f"Wrote {target} for {result['package']}.")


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
def login(ctx: CLIContext, email: str, password: str, country_code: str) -> None:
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
    ctx.emit(
        {"logged_in": email, "profile": ctx.profile_name},
        f"Logged in as {email} (profile {ctx.profile_name}).",
    )


@cli.command()
@click.pass_obj
def homes(ctx: CLIContext) -> None:
    """List homes in the account."""
    try:
        with ctx.make_client() as client:
            result = [
                {"gid": h.gid, "name": h.name} for h in parse_homes(client.homes())
            ]
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    human = "\n".join(f"{h['gid']}  {h['name']}" for h in result) or "No homes."
    ctx.emit(result, human)


@cli.command()
@click.pass_obj
def devices(ctx: CLIContext) -> None:
    """List devices in the account."""
    try:
        with ctx.make_client() as client:
            result = [
                _summary_with_category(client, device)
                for device in ctx.all_devices(client)
            ]
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    lines = [
        f"{i['name']}  [{i['category'] or '?'}]  "
        f"{'online' if i['online'] else 'offline'}  {i['device_id']}"
        + (f"  ({i['home_name']})" if i["home_name"] else "")
        for i in result
    ]
    ctx.emit(result, "\n".join(lines) or "No devices.")


@cli.command()
@click.argument("query")
@click.pass_obj
def use(ctx: CLIContext, query: str) -> None:
    """Select the default device by name or id."""
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
        State(
            device_id=device.device_id, device_name=device.name, home_id=device.home_id
        ).save(ctx.profile.state_path)
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    ctx.emit(device.summary(), f"Selected {device.name} ({device.device_id}).")


@cli.group()
def dps() -> None:
    """Generic data point access by code or id."""


@dps.command("list")
@click.argument("query", required=False)
@click.pass_obj
def dps_list(ctx: CLIContext, query: str | None) -> None:
    """List data points and current values."""
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
            schema, transport = ctx.schema_and_transport(client, device)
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
    ctx.emit(result, human)


@dps.command("get")
@click.argument("code")
@click.argument("query", required=False)
@click.pass_obj
def dps_get(ctx: CLIContext, code: str, query: str | None) -> None:
    """Read one data point by code or id."""
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
            schema, transport = ctx.schema_and_transport(client, device)
            definition = schema.definition(code)
            result = {
                "device_id": device.device_id,
                "id": definition.id,
                "code": definition.code,
                "value": transport.get_dps().get(definition.id),
            }
    except TucliError as exc:
        raise click.ClickException(str(exc)) from exc
    ctx.emit(result, f"{result['code']} = {result['value']!r}")


@dps.command("set")
@click.argument("code")
@click.argument("value")
@click.argument("query", required=False)
@click.pass_obj
def dps_set(ctx: CLIContext, code: str, value: str, query: str | None) -> None:
    """Write one data point by code or id."""
    try:
        with ctx.make_client() as client:
            device = ctx.resolve(client, query)
            schema, transport = ctx.schema_and_transport(client, device)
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
    ctx.emit(result, f"{result['code']} = {result['value']!r}")


cli.add_command(vacuum)
cli.add_command(lamp)
cli.add_command(feeder)


def _summary_with_category(client: TuyaClient, device: Device) -> dict[str, Any]:
    """Summarize a device, inferring its category from the schema."""
    summary = device.summary()
    if summary["category"] is None:
        try:
            schema = parse_schema(client.device_get(device.device_id))
        except TucliError:
            return summary
        summary["category"] = schema.category or inferred_category(schema.by_code)
    return summary


if __name__ == "__main__":
    main()
