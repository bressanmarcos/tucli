"""Exceptions raised by tucli."""

from __future__ import annotations

from typing import Any


class TucliError(RuntimeError):
    """Base error for tucli.

    Args:
        message: Human-readable description.
        code: Optional machine-readable error code from the API.
        payload: Optional raw payload that caused the error.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        payload: Any = None,
    ) -> None:
        """Initialize the error with an optional code and payload."""
        super().__init__(message)
        self.code = code
        self.payload = payload


class ConfigError(TucliError):
    """Missing or invalid profile configuration."""


class AuthError(TucliError):
    """Login or session failure."""


class ApiError(TucliError):
    """The mobile API returned an error."""


class DeviceNotFoundError(TucliError):
    """No device matched the query."""


class AmbiguousDeviceError(TucliError):
    """More than one device matched the query.

    Args:
        message: Human-readable description.
        candidates: The matching devices, for display.
    """

    def __init__(self, message: str, candidates: list[Any]) -> None:
        """Initialize with the list of candidate devices."""
        super().__init__(message)
        self.candidates = candidates
