"""Device profiles, flat and auto-registered.

Each profile declares the categories and product ids it handles, a
signature of data point codes, and the data points it maps. Adding a
device means adding one module here and registering it in
:data:`PROFILES`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tucli.devices.base import DeviceProfile, GenericProfile
from tucli.devices.feeder import FeederProfile
from tucli.devices.lamp import LampProfile
from tucli.devices.vacuum import VacuumProfile

if TYPE_CHECKING:
    from collections.abc import Iterable


def profile_for(
    category: str | None,
    product_id: str | None,
    codes: Iterable[str] | None = None,
) -> DeviceProfile:
    """Pick the profile for a device, falling back to generic.

    The mobile API device list and detail payloads carry no category,
    so when category and product id do not match, the schema data
    point codes are matched against each profile signature.

    Args:
        category: Device category code, when reported.
        product_id: Device product id.
        codes: Data point codes from the device schema.

    Returns:
        The matching profile, or the generic schema-driven one.
    """
    for profile in PROFILES:
        if product_id and product_id in profile.product_ids:
            return profile
        if category and category in profile.categories:
            return profile
    for profile in PROFILES:
        if profile.matches_codes(codes):
            return profile
    return GenericProfile()


def inferred_category(codes: Iterable[str] | None) -> str | None:
    """Infer a category code from schema data point codes.

    Args:
        codes: Data point codes from the device schema.

    Returns:
        The first category of the matching profile, or ``None``.
    """
    profile = profile_for(None, None, codes)
    return profile.categories[0] if profile.categories else None


PROFILES: list[DeviceProfile] = [
    VacuumProfile(),
    LampProfile(),
    FeederProfile(),
]

__all__ = [
    "PROFILES",
    "DeviceProfile",
    "FeederProfile",
    "GenericProfile",
    "LampProfile",
    "VacuumProfile",
    "inferred_category",
    "profile_for",
]
