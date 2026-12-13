"""Base class for device profiles."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.devices.schema import DeviceSchema
    from tucli.transport import Transport


class DeviceProfile:
    """Maps friendly operations to data points for one device family.

    Attributes:
        name: Profile name used on the command line.
        categories: Category codes this profile handles.
        product_ids: Product ids this profile handles.
        aliases: Friendly name to data point code, with fallbacks.
        signature: Groups of data point codes identifying the family;
            a device matches when every group has a code in its schema.
            The mobile API reports no category, so this is how real
            devices are recognized.
    """

    name: ClassVar[str] = "generic"
    categories: ClassVar[tuple[str, ...]] = ()
    product_ids: ClassVar[tuple[str, ...]] = ()
    aliases: ClassVar[dict[str, tuple[str, ...]]] = {}
    signature: ClassVar[tuple[tuple[str, ...], ...]] = ()

    def publish(
        self,
        schema: DeviceSchema,
        transport: Transport,
        values: dict[str, Any],
        *,
        nowait: bool = False,
    ) -> Any:
        """Publish friendly-name values through a transport.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            values: Mapping of friendly name to value.
            nowait: Send without waiting for the device to answer.

        Returns:
            Transport result.
        """
        dps = {
            schema.id_for(self.code_for(schema, name)): value
            for name, value in values.items()
        }
        return transport.set_dps(dps, nowait=nowait)

    def read(
        self,
        schema: DeviceSchema,
        transport: Transport,
        friendly: str,
        default: Any = None,
    ) -> Any:
        """Read one friendly-name value from current data points.

        Args:
            schema: Device schema.
            transport: Transport to read from.
            friendly: Friendly operation name.
            default: Value when absent.

        Returns:
            Current value or the default.
        """
        try:
            code = self.code_for(schema, friendly)
        except TucliError:
            return default
        return transport.get_dps().get(schema.id_for(code), default)

    def code_for(self, schema: DeviceSchema, friendly: str) -> str:
        """Resolve a friendly name to a data point code present on the device.

        Args:
            schema: Device schema.
            friendly: Friendly operation name.

        Returns:
            The data point code.

        Raises:
            TucliError: When no candidate code exists on the device.
        """
        candidates = self.aliases.get(friendly, (friendly,))
        for code in candidates:
            if code in schema.by_code:
                return code
        raise TucliError(
            f"{schema.name or schema.device_id} has no data point for "
            f"{friendly!r} (tried: {', '.join(candidates)})"
        )

    def matches_codes(self, codes: Any) -> bool:
        """Whether a schema code set matches this profile signature.

        Args:
            codes: Data point codes present on the device.

        Returns:
            True when every signature group is represented.
        """
        present = set(codes or ())
        return bool(self.signature) and all(
            any(code in present for code in group) for group in self.signature
        )


class GenericProfile(DeviceProfile):
    """Schema-driven fallback for devices without a profile."""

    name = "generic"
