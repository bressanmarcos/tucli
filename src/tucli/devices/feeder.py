"""Pet feeder profile (category ``cwwsq``)."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Any, ClassVar

from tucli.devices.base import DeviceProfile
from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.devices.schema import DeviceSchema
    from tucli.transport import Transport


class FeederProfile(DeviceProfile):
    """Automatic pet feeders."""

    name = "feeder"
    # cwwsq pet feeder, cwysj pet fountain.
    categories = ("cwwsq", "cwysj")
    signature = (
        ("manual_feed",),
        ("feed_state",),
    )
    aliases: ClassVar[dict[str, tuple[str, ...]]] = {
        "manual_feed": ("manual_feed",),
        "feed_state": ("feed_state",),
        "feed_report": ("feed_report",),
        "meal_plan": ("meal_plan",),
        "factory_reset": ("factory_reset",),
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
        for friendly in ("feed_state", "feed_report", "manual_feed", "meal_plan"):
            try:
                code = self.code_for(schema, friendly)
            except TucliError:
                continue
            values[friendly] = dps.get(schema.id_for(code))
        if isinstance(values.get("meal_plan"), str):
            values["meal_plan"] = _decode_meal_plan(values["meal_plan"])
        return {
            "device_id": schema.device_id,
            "name": schema.name,
            "online": schema.online,
            "values": values,
        }

    def feed(
        self,
        schema: DeviceSchema,
        transport: Transport,
        portions: int = 1,
    ) -> Any:
        """Serve portions now.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            portions: Number of portions.

        Returns:
            Transport result.

        Raises:
            TucliError: When portions is out of the schema range.
        """
        code = self.code_for(schema, "manual_feed")
        prop = schema.by_code[code].prop
        low = int(prop.get("min", 1))
        high = int(prop.get("max", 40))
        if not low <= portions <= high:
            raise TucliError(f"portions must be between {low} and {high}")
        return transport.set_dps({schema.id_for(code): portions})

    def set_meal_plan(
        self,
        schema: DeviceSchema,
        transport: Transport,
        entries: list[tuple[int, int, int]],
    ) -> Any:
        """Replace the feeding schedule.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            entries: Meals as ``(hour, minute, portions)``.

        Returns:
            Transport result.

        Raises:
            TucliError: When an entry is out of range.
        """
        return self.publish(
            schema, transport, {"meal_plan": _encode_meal_plan(entries)}
        )

    def factory_reset(self, schema: DeviceSchema, transport: Transport) -> Any:
        """Reset the feeder to factory settings. Destructive.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"factory_reset": True})


def _decode_meal_plan(data: str) -> list[dict[str, Any]] | str:
    """Decode meal plan records: marker, hour, minute, portions, enabled."""
    try:
        frame = base64.b64decode(data, validate=True)
    except ValueError:
        return data
    if len(frame) % 5:
        return data
    meals = []
    for start in range(0, len(frame), 5):
        marker, hour, minute, portions, enabled = frame[start : start + 5]
        if marker != 0x7F:
            return data
        meals.append(
            {
                "time": f"{hour:02d}:{minute:02d}",
                "portions": portions,
                "enabled": bool(enabled),
            }
        )
    return meals


def _encode_meal_plan(entries: list[tuple[int, int, int]]) -> str:
    """Encode meals as meal plan records."""
    frame = bytearray()
    for hour, minute, portions in entries:
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 1 <= portions <= 40):
            raise TucliError(f"invalid meal {hour:02d}:{minute:02d}={portions}")
        frame += bytes([0x7F, hour, minute, portions, 1])
    return base64.b64encode(bytes(frame)).decode()
