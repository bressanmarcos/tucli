"""Device profiles, flat and auto-registered.

Each profile declares the categories and product ids it handles and
the data points it maps. Adding a device means adding one module here
and registering it in :data:`PROFILES`.
"""

from __future__ import annotations

from tucli.devices.base import DeviceProfile, GenericProfile
from tucli.devices.feeder import FeederProfile
from tucli.devices.lamp import LampProfile
from tucli.devices.vacuum import VacuumProfile


def profile_for(
    category: str | None,
    product_id: str | None,
) -> DeviceProfile:
    """Pick the profile for a device, falling back to generic.

    Args:
        category: Device category code.
        product_id: Device product id.

    Returns:
        The matching profile, or the generic schema-driven one.
    """
    for profile in PROFILES:
        if product_id and product_id in profile.product_ids:
            return profile
        if category and category in profile.categories:
            return profile
    return GenericProfile()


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
    "profile_for",
]
