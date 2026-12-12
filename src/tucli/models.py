"""Device and home models, plus query resolution."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from tucli.errors import AmbiguousDeviceError, DeviceNotFoundError


@dataclass
class Device:
    """One device in the account.

    Attributes:
        device_id: Device id.
        name: Device name as set in the app.
        home_id: Home the device belongs to.
        home_name: Name of that home.
        product_id: Product id, used to pick a device profile.
        category: Device category code, used to pick a profile.
        online: Cloud online state, when reported.
        raw: Raw payload entry.
    """

    device_id: str
    name: str
    home_id: str | None = None
    home_name: str | None = None
    product_id: str | None = None
    category: str | None = None
    online: bool | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        """Return a JSON-friendly summary.

        Returns:
            Mapping with the public device fields.
        """
        return {
            "device_id": self.device_id,
            "name": self.name,
            "home_id": self.home_id,
            "home_name": self.home_name,
            "product_id": self.product_id,
            "category": self.category,
            "online": self.online,
        }


@dataclass
class Home:
    """One home (group) in the account.

    Attributes:
        gid: Home id.
        name: Home name.
        raw: Raw payload entry.
    """

    gid: str
    name: str
    raw: dict[str, Any] = field(default_factory=dict)


def parse_devices(
    payload: Any,
    *,
    home_id: str | None = None,
    home_name: str | None = None,
) -> list[Device]:
    """Parse a devices payload.

    Args:
        payload: Raw device list result.
        home_id: Home the devices came from.
        home_name: Name of that home.

    Returns:
        Devices found in the payload.
    """
    devices: list[Device] = []
    for entry in _entries(
        payload, ("result", "devices", "deviceList", "list", "datas")
    ):
        dev_id = entry.get("devId") or entry.get("id") or entry.get("deviceId")
        if not dev_id:
            continue
        online = entry.get("cloudOnline")
        if online is None:
            online = entry.get("isOnline")
        devices.append(
            Device(
                device_id=str(dev_id),
                name=str(entry.get("name") or dev_id),
                home_id=home_id,
                home_name=home_name,
                product_id=entry.get("productId") or entry.get("product_id"),
                category=entry.get("category") or entry.get("categoryCode"),
                online=bool(online) if online is not None else None,
                raw=entry,
            )
        )
    return devices


def parse_homes(payload: Any) -> list[Home]:
    """Parse a homes payload.

    Args:
        payload: Raw ``m.life.home.space.list`` result.

    Returns:
        Homes with id and name.
    """
    homes: list[Home] = []
    for entry in _entries(payload, ("result", "homes", "list", "datas")):
        gid = entry.get("gid") or entry.get("groupId") or entry.get("ownerId")
        if gid is None:
            continue
        homes.append(Home(gid=str(gid), name=str(entry.get("name") or gid), raw=entry))
    return homes


def resolve_device(query: str, devices: list[Device]) -> Device:
    """Resolve a device by id, exact name, or unique partial name.

    Args:
        query: Device id or name (full or partial).
        devices: Candidate devices.

    Returns:
        The single matching device.

    Raises:
        DeviceNotFoundError: When nothing matches.
        AmbiguousDeviceError: When several devices match; candidates
            are listed instead of guessing.
    """
    text = (query or "").strip()
    if not text:
        raise DeviceNotFoundError("empty device query")
    by_id = [d for d in devices if d.device_id == text]
    if len(by_id) == 1:
        return by_id[0]
    if len(by_id) > 1:
        raise AmbiguousDeviceError(f"ambiguous device id: {text}", by_id)
    folded = fold(text)
    exact = [d for d in devices if fold(d.name) == folded]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        raise AmbiguousDeviceError(f"ambiguous device name: {text}", exact)
    partial = [
        d for d in devices if folded in fold(d.name) or folded in fold(d.device_id)
    ]
    if len(partial) == 1:
        return partial[0]
    if not partial:
        raise DeviceNotFoundError(f"device not found: {text}")
    raise AmbiguousDeviceError(
        f"several devices match {text!r}: use a fuller name or the id",
        partial,
    )


def fold(text: str) -> str:
    """Fold text for matching: lowercase, no accents, alphanumerics only.

    Args:
        text: Text to fold.

    Returns:
        Folded text.
    """
    normalized = unicodedata.normalize("NFKD", text or "")
    ascii_only = "".join(c for c in normalized if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", ascii_only.lower())


def _entries(payload: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in keys:
            inner = payload.get(key)
            if isinstance(inner, list):
                return [item for item in inner if isinstance(item, dict)]
            if isinstance(inner, dict):
                found = _entries(inner, keys)
                if found:
                    return found
    return []
