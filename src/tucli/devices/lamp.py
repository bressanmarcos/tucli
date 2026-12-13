"""Lamp profile (category ``dj`` and friends)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from tucli.devices.base import DeviceProfile
from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.devices.schema import DeviceSchema
    from tucli.transport import Transport


class LampProfile(DeviceProfile):
    """Smart lamps and lights."""

    name = "lamp"
    # dj light, dd strip, dc string, fwd ambiance, xdd ceiling,
    # gyd motion sensor light.
    categories = ("dj", "dd", "dc", "fwd", "xdd", "gyd")
    signature = (
        ("switch_led",),
        ("bright_value", "bright_value_v2"),
    )
    aliases: ClassVar[dict[str, tuple[str, ...]]] = {
        "switch": ("switch_led", "switch", "switch_1"),
        "mode": ("work_mode",),
        "brightness": ("bright_value_v2", "bright_value"),
        "temperature": ("temp_value_v2", "temp_value"),
        "colour": ("colour_data_v2", "colour_data"),
    }

    def status(
        self,
        schema: DeviceSchema,
        transport: Transport,
    ) -> dict[str, Any]:
        """Return a friendly status summary.

        Args:
            schema: Device schema.
            transport: Transport to read from.

        Returns:
            Summary mapping.
        """
        dps = transport.get_dps()
        values: dict[str, Any] = {}
        for friendly in ("switch", "mode", "brightness", "temperature"):
            try:
                code = self.code_for(schema, friendly)
            except TucliError:
                continue
            values[friendly] = dps.get(schema.id_for(code))
        return {
            "device_id": schema.device_id,
            "name": schema.name,
            "online": schema.online,
            "values": values,
        }

    def set_power(
        self,
        schema: DeviceSchema,
        transport: Transport,
        on: bool,
    ) -> Any:
        """Turn the lamp on or off.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            on: Desired state.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"switch": on})

    def set_brightness(
        self,
        schema: DeviceSchema,
        transport: Transport,
        percent: int,
    ) -> Any:
        """Set brightness as a percentage of the schema range.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            percent: Brightness from 0 to 100.

        Returns:
            Transport result.

        Raises:
            TucliError: When out of range.
        """
        if not 0 <= percent <= 100:
            raise TucliError("brightness must be between 0 and 100")
        code = self.code_for(schema, "brightness")
        prop = schema.by_code[code].prop
        low = int(prop.get("min", 10))
        high = int(prop.get("max", 1000))
        value = low + round((high - low) * percent / 100)
        return transport.set_dps({schema.id_for(code): value})

    def set_temperature(
        self,
        schema: DeviceSchema,
        transport: Transport,
        percent: int,
    ) -> Any:
        """Set white temperature as a percentage of the schema range.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            percent: Temperature from 0 (warm) to 100 (cold).

        Returns:
            Transport result.

        Raises:
            TucliError: When out of range.
        """
        if not 0 <= percent <= 100:
            raise TucliError("temperature must be between 0 and 100")
        code = self.code_for(schema, "temperature")
        prop = schema.by_code[code].prop
        low = int(prop.get("min", 0))
        high = int(prop.get("max", 1000))
        value = low + round((high - low) * percent / 100)
        return transport.set_dps({schema.id_for(code): value})
