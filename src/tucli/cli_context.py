"""Shared CLI context: global options and device plumbing.

Device command groups live beside their profiles in
``tucli.devices`` and receive a :class:`CLIContext` through Click:
resolving a device, fetching its schema, picking a transport and
printing results all hang off it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import click

from tucli.client import TuyaClient
from tucli.config import Profile, Session, State, load_profile
from tucli.devices import profile_for
from tucli.devices.schema import DeviceSchema, parse_schema
from tucli.errors import AmbiguousDeviceError, TucliError
from tucli.models import Device, parse_devices, parse_homes, resolve_device
from tucli.transport import CloudTransport, LocalTransport, Transport

if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass
class CLIContext:
    """Global options shared across subcommands.

    Attributes:
        profile_name: Name of the app profile to use.
        local: Whether to run over the local LAN transport.
        as_json: Whether to emit machine-readable JSON output.
        host: LAN address override for the local transport.
        port: LAN port override for the local transport.
        local_version: Protocol version override for the local transport.
        home_id: Home filter, when given.
    """

    profile_name: str = "smartlife"
    local: bool = False
    as_json: bool = False
    host: str | None = None
    port: int = 6668
    local_version: float | None = None
    home_id: str | None = None

    @property
    def profile(self) -> Profile:
        """Loaded app profile."""
        return load_profile(self.profile_name)

    def device_action(
        self,
        query: str | None,
        profile_name: str,
        action: Callable[[Any, DeviceSchema, Transport], Any],
        human: str,
    ) -> None:
        """Run an action on the resolved device through its profile."""
        try:
            with self.make_client() as client:
                device = self.resolve(client, query)
                schema, transport = self.schema_and_transport(client, device)
                profile = profile_for(
                    schema.category, schema.product_id, schema.by_code
                )
                if profile.name != profile_name:
                    raise TucliError(
                        f"{device.name} is a {profile.name} device, not {profile_name}"
                    )
                result = action(profile, schema, transport)
        except TucliError as exc:
            raise click.ClickException(str(exc)) from exc
        self.emit(result if isinstance(result, dict) else {"ok": True}, human)

    def emit(self, data: Any, human: str | None = None) -> None:
        """Print a result as JSON or as a human-readable line."""
        if self.as_json or human is None:
            click.echo(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        elif human:
            click.echo(human)
        else:
            click.echo(json.dumps(data, indent=2, ensure_ascii=False, default=str))

    def make_client(self, *, require_session: bool = True) -> TuyaClient:
        """Build a client for the selected profile, with its session."""
        profile = self.profile
        profile.require_complete()
        client = TuyaClient(profile)
        session = Session.load(profile.session_path)
        if session is not None:
            client.load_session(session)
        elif require_session:
            raise TucliError("not logged in: run `tucli login` first")
        return client

    def all_devices(self, client: TuyaClient) -> list[Device]:
        """List devices across the account homes."""
        homes = parse_homes(client.homes())
        if self.home_id:
            homes = [h for h in homes if h.gid == self.home_id]
        devices: list[Device] = []
        for home in homes:
            devices.extend(
                parse_devices(
                    client.devices(home.gid), home_id=home.gid, home_name=home.name
                )
            )
        return devices

    def resolve(self, client: TuyaClient, query: str | None) -> Device:
        """Resolve a device query, or the selected device."""
        devices = self.all_devices(client)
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
        state = State.load(self.profile.state_path)
        if state.device_id:
            for device in devices:
                if device.device_id == state.device_id:
                    return device
            raise TucliError(
                "selected device is not in this account anymore: "
                "run `tucli use <device>` again"
            )
        raise TucliError("no device given and none selected: run `tucli use <device>`")

    def schema_and_transport(
        self, client: TuyaClient, device: Device
    ) -> tuple[DeviceSchema, Transport]:
        """Fetch the device schema and build its transport."""
        schema = parse_schema(client.device_get(device.device_id))
        if not schema.device_id:
            schema.device_id = device.device_id
        if not schema.name:
            schema.name = device.name
        if self.local:
            transport: Transport = LocalTransport.from_schema(
                schema, host=self.host, port=self.port, version=self.local_version
            )
        else:
            transport = CloudTransport(client, device.device_id)
        return schema, transport
