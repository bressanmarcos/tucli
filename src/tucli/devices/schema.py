"""Device schema: data point code and id mapping from device detail."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from tucli.errors import TucliError


@dataclass
class DeviceSchema:
    """Schema and current values of one device.

    Attributes:
        device_id: Device id.
        name: Device name.
        product_id: Product id.
        category: Category code.
        online: Online state.
        dps: Current values by data point id.
        by_code: Definitions by code.
        by_id: Definitions by id.
        detail: Raw device detail payload.
    """

    device_id: str
    name: str
    product_id: str | None
    category: str | None
    online: bool
    dps: dict[str, Any]
    by_code: dict[str, DpDef]
    by_id: dict[str, DpDef]
    detail: dict[str, Any] = field(default_factory=dict)

    def values_by_code(self) -> dict[str, Any]:
        """Return current values keyed by code, plus unknown ids.

        Returns:
            Mapping of code (or ``dp_<id>``) to value.
        """
        out: dict[str, Any] = {}
        for dp_id, value in self.dps.items():
            definition = self.by_id.get(str(dp_id))
            out[definition.code if definition else f"dp_{dp_id}"] = value
        return out

    def value(self, code: str, default: Any = None) -> Any:
        """Return the current value for a code.

        Args:
            code: Data point code.
            default: Value when the code is absent.

        Returns:
            Current value or the default.
        """
        if code not in self.by_code:
            return default
        return self.dps.get(self.by_code[code].id, default)

    def definition(self, code_or_id: str) -> DpDef:
        """Look up a definition by code or id.

        Args:
            code_or_id: Data point code or numeric id.

        Returns:
            The definition.

        Raises:
            TucliError: When the data point is unknown.
        """
        if code_or_id in self.by_code:
            return self.by_code[code_or_id]
        if str(code_or_id) in self.by_id:
            return self.by_id[str(code_or_id)]
        known = ", ".join(sorted(self.by_code))
        raise TucliError(f"unknown data point {code_or_id!r}; known: {known}")

    def id_for(self, code: str, default: str | None = None) -> str:
        """Return the id for a code.

        Args:
            code: Data point code.
            default: Fallback id when the code is absent.

        Returns:
            The data point id.

        Raises:
            TucliError: When absent and no default was given.
        """
        if code in self.by_code:
            return self.by_code[code].id
        if default is not None:
            return default
        raise TucliError(f"device has no data point {code!r}")


@dataclass
class DpDef:
    """One data point definition.

    Attributes:
        id: Data point id as text.
        code: Data point code, for example ``switch_led``.
        mode: Access mode letters, ``r`` and ``w``.
        type: Value type: ``bool``, ``enum``, ``value``, ``string``, ``raw``.
        prop: Type-specific property mapping.
    """

    id: str
    code: str
    mode: str = ""
    type: str = ""
    prop: dict[str, Any] = field(default_factory=dict)

    @property
    def writable(self) -> bool:
        """Whether the data point accepts writes."""
        return "w" in (self.mode or "")


def parse_schema(detail: Any) -> DeviceSchema:
    """Parse a ``thing.m.device.get`` detail payload.

    Args:
        detail: Raw detail payload.

    Returns:
        The parsed schema.

    Raises:
        TucliError: When the payload is not a mapping.
    """
    if isinstance(detail, dict) and "schema" not in detail:
        inner = detail.get("result")
        if isinstance(inner, dict):
            detail = inner
    if not isinstance(detail, dict):
        raise TucliError("unexpected device detail payload")
    raw_schema = detail.get("schema") or []
    if isinstance(raw_schema, str):
        raw_schema = json.loads(raw_schema)
    by_code: dict[str, DpDef] = {}
    by_id: dict[str, DpDef] = {}
    for item in raw_schema:
        if not isinstance(item, dict):
            continue
        prop = item.get("property") or {}
        if isinstance(prop, str):
            try:
                prop = json.loads(prop)
            except ValueError:
                prop = {}
        definition = DpDef(
            id=str(item.get("id")),
            code=str(item.get("code") or ""),
            mode=str(item.get("mode") or ""),
            type=str(item.get("type") or ""),
            prop=dict(prop) if isinstance(prop, dict) else {},
        )
        if not definition.code:
            continue
        by_code[definition.code] = definition
        by_id[definition.id] = definition
    dps = {str(k): v for k, v in (detail.get("dps") or {}).items()}
    return DeviceSchema(
        device_id=str(detail.get("devId") or detail.get("id") or ""),
        name=str(detail.get("name") or ""),
        product_id=detail.get("productId"),
        category=detail.get("category") or detail.get("categoryCode"),
        online=bool(detail.get("isOnline") or detail.get("cloudOnline")),
        dps=dps,
        by_code=by_code,
        by_id=by_id,
        detail=detail,
    )


def coerce_value(definition: DpDef, text: str) -> Any:
    """Coerce a command-line text value to the data point type.

    Args:
        definition: Data point definition.
        text: Value as typed by the user.

    Returns:
        Typed value: bool, int, or the text itself.

    Raises:
        TucliError: When the text does not fit the type or enum range.
    """
    kind = (definition.type or "").lower()
    if kind == "bool":
        lowered = text.strip().lower()
        if lowered in ("true", "1", "on", "yes"):
            return True
        if lowered in ("false", "0", "off", "no"):
            return False
        raise TucliError(f"{definition.code} expects a boolean, got {text!r}")
    if kind in ("value", "int", "integer"):
        try:
            value = int(text)
        except ValueError:
            raise TucliError(
                f"{definition.code} expects an integer, got {text!r}"
            ) from None
        low = definition.prop.get("min")
        high = definition.prop.get("max")
        if low is not None and value < int(low):
            raise TucliError(f"{definition.code} minimum is {low}")
        if high is not None and value > int(high):
            raise TucliError(f"{definition.code} maximum is {high}")
        return value
    if kind == "enum":
        options = definition.prop.get("range") or []
        if options and text not in options:
            raise TucliError(
                f"{definition.code} must be one of: {', '.join(map(str, options))}"
            )
        return text
    if kind == "json" or text[:1] in "[{":
        try:
            return json.loads(text)
        except ValueError:
            return text
    return text
