"""Transports: how data point reads and writes reach a device.

Device profiles declare data points and codecs once; a transport
executes them, either through the mobile cloud API or directly over
the LAN with the optional TinyTuya dependency.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Protocol

from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.client import TuyaClient
    from tucli.devices.schema import DeviceSchema


class Transport(Protocol):
    """Reads and writes data points on one device."""

    def get_dps(self) -> dict[str, Any]:
        """Return current values by data point id."""
        ...

    def set_dps(self, dps: dict[str, Any], *, nowait: bool = False) -> Any:
        """Write values by data point id."""
        ...

    def set_sequence(
        self,
        steps: list[dict[str, Any]],
        *,
        delay: float = 0.4,
    ) -> Any:
        """Write several data point sets in order, with pauses."""
        ...


class CloudTransport:
    """Transport over the mobile cloud API.

    Args:
        client: Logged-in client.
        device_id: Target device.
        gw_id: Gateway id for sub-devices.
    """

    def __init__(
        self,
        client: TuyaClient,
        device_id: str,
        *,
        gw_id: str = "",
    ) -> None:
        """Store the client and target."""
        self.client = client
        self.device_id = device_id
        self.gw_id = gw_id

    def get_dps(self) -> dict[str, Any]:
        """Return current values by data point id.

        Returns:
            Mapping of id to value.
        """
        raw = self.client.dp_get(self.device_id, self.gw_id)
        return _normalize_dps(raw)

    def set_dps(self, dps: dict[str, Any], *, nowait: bool = False) -> Any:
        """Write values by data point id.

        Args:
            dps: Mapping of id to value.
            nowait: Accepted for symmetry with the local transport;
                the cloud publish always waits for its result.

        Returns:
            Raw publish result.
        """
        return self.client.dp_publish(self.device_id, dps, gw_id=self.gw_id)

    def set_sequence(
        self,
        steps: list[dict[str, Any]],
        *,
        delay: float = 0.4,
    ) -> Any:
        """Write several data point sets in order, with pauses.

        Args:
            steps: Data point sets to publish in order.
            delay: Pause between steps, in seconds.

        Returns:
            Result of the last step.
        """
        result: Any = None
        for index, step in enumerate(steps):
            if index:
                time.sleep(delay)
            result = self.set_dps(step)
        return result


class LocalTransport:
    """Transport over the LAN, using TinyTuya when installed.

    Args:
        device_id: Target device.
        local_key: Local key from the account session.
        host: Device IP or hostname on the LAN.
        version: Local protocol version, for example ``3.5``.
        port: Local TCP port.
        device: Pre-built TinyTuya device, for tests.

    Raises:
        TucliError: When TinyTuya is not installed or the key is missing.
    """

    def __init__(
        self,
        device_id: str,
        local_key: str,
        host: str,
        *,
        version: float | str = 3.3,
        port: int = 6668,
        device: Any = None,
    ) -> None:
        """Create the TinyTuya device handle."""
        if not local_key:
            raise TucliError("no local key for this device in the account session")
        if not host:
            raise TucliError(
                "no LAN address for this device: pass --host or check the session"
            )
        self.device_id = device_id
        if device is not None:
            self._device = device
        else:
            try:
                import tinytuya  # ty: ignore[import-not-found]
            except ImportError:
                raise TucliError(
                    'local transport needs the extra: uv tool install "tucli[local]"'
                ) from None
            self._device = tinytuya.Device(
                device_id, host, local_key, version=float(version)
            )
            self._device.set_socketPersistent(True)
            self._device.set_socketTimeout(5)
            self._device.set_socketRetryLimit(2)
        if port != 6668:
            self._device.port = port

    @classmethod
    def from_schema(
        cls,
        schema: DeviceSchema,
        *,
        host: str | None = None,
        port: int = 6668,
        version: float | None = None,
    ) -> LocalTransport:
        """Build from the local key, IP and protocol version in a session.

        The device detail from the logged-in account already carries
        ``localKey``, ``ip`` and ``pv``, so ``--local`` needs no extra
        setup. ``host`` and ``port`` override for isolated networks.

        Args:
            schema: Parsed device detail.
            host: LAN address override.
            port: Local TCP port override.
            version: Protocol version override, when the session
                reports none or a wrong one.

        Returns:
            The local transport.
        """
        detail = schema.detail
        return cls(
            schema.device_id,
            str(detail.get("localKey") or ""),
            host or str(detail.get("ip") or ""),
            version=version or detail.get("pv") or 3.3,
            port=port,
        )

    def get_dps(self) -> dict[str, Any]:
        """Return current values by data point id.

        Returns:
            Mapping of id to value.

        Raises:
            TucliError: When the device does not answer.
        """
        result = self._check(self._device.status())
        dps = result.get("dps") if isinstance(result, dict) else None
        if not isinstance(dps, dict):
            raise TucliError("device did not report data points over the LAN")
        return {str(k): v for k, v in dps.items()}

    def set_dps(self, dps: dict[str, Any], *, nowait: bool = False) -> Any:
        """Write values by data point id, in one packet.

        Args:
            dps: Mapping of id to value.
            nowait: Send without waiting for the device to answer.
                Music frames use this: the next frame supersedes
                any answer, and waiting caps the frame rate.

        Returns:
            Raw device response.
        """
        data = {int(dp_id): value for dp_id, value in dps.items()}
        return self._check(self._device.set_multiple_values(data, nowait=nowait))

    def set_sequence(
        self,
        steps: list[dict[str, Any]],
        *,
        delay: float = 0.4,
    ) -> Any:
        """Write several data point sets in order, with pauses.

        Args:
            steps: Data point sets to write in order.
            delay: Pause between steps, in seconds.

        Returns:
            Result of the last step.
        """
        result: Any = None
        for index, step in enumerate(steps):
            if index:
                time.sleep(delay)
            result = self.set_dps(step)
        return result

    def close(self) -> None:
        """Close the LAN connection."""
        close = getattr(self._device, "close", None)
        if close is not None:
            close()

    def _check(self, result: Any) -> Any:
        if isinstance(result, dict) and result.get("Error"):
            raise TucliError(f"local transport error: {result['Error']}")
        return result


def _normalize_dps(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        dps = raw.get("dps")
        if isinstance(dps, dict):
            return {str(k): v for k, v in dps.items()}
        return {str(k): v for k, v in raw.items() if str(k).isdigit()}
    return {}
