"""Pet feeder profile (category ``cwwsq``)."""

from __future__ import annotations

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
        for friendly in ("feed_state", "feed_report", "manual_feed"):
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
