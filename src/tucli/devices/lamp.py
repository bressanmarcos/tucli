"""Lamp profile (category ``dj`` and friends)."""

from __future__ import annotations

import colorsys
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
        "music": ("music_data",),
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
        for friendly in ("switch", "mode", "brightness", "temperature", "colour"):
            try:
                code = self.code_for(schema, friendly)
            except TucliError:
                continue
            values[friendly] = dps.get(schema.id_for(code))
        if isinstance(values.get("colour"), str):
            values["colour"] = _decode_colour(values["colour"])
        colour: Any = values.get("colour")
        if values.get("mode") == "colour" and isinstance(colour, dict):
            # Like the app panel: in colour mode the brightness slider
            # is the colour value, not the white bright_value.
            values["brightness"] = colour["value"]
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
        """Set brightness, in whichever mode the lamp is in.

        In colour mode this adjusts the colour value, keeping hue and
        saturation, the same slider the app shows on its colour tab.
        In white mode it writes the white brightness data point.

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
        dps = transport.get_dps()
        try:
            mode = dps.get(schema.id_for(self.code_for(schema, "mode")))
            colour = dps.get(schema.id_for(self.code_for(schema, "colour")))
        except TucliError:
            mode, colour = None, None
        if mode == "colour" and isinstance(colour, str):
            decoded = _decode_colour(colour)
            if isinstance(decoded, dict):
                return self.publish(
                    schema,
                    transport,
                    {
                        "mode": "colour",
                        "colour": _encode_colour(
                            (decoded["hue"], decoded["saturation"], percent * 10)
                        ),
                    },
                )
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

    def set_color(
        self,
        schema: DeviceSchema,
        transport: Transport,
        color: str,
    ) -> Any:
        """Set the lamp color and switch to colour mode.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            color: Color name (``red``, ``orange``, ``yellow``,
                ``green``, ``cyan``, ``blue``, ``purple``, ``pink``,
                ``magenta``, ``white``) or RGB hex (``#ff8800``).

        Returns:
            Transport result.

        Raises:
            TucliError: When the color is not recognized.
        """
        return self.publish(
            schema,
            transport,
            {"mode": "colour", "colour": _encode_colour(_parse_color(color))},
        )

    def set_music_frame(
        self,
        schema: DeviceSchema,
        transport: Transport,
        hue: int,
        saturation: int,
        value: int,
        *,
        gradient: bool = True,
    ) -> Any:
        """Publish one music-mode frame.

        The panel sends these continuously while it listens; the
        lamp only applies each frame. Publishing switches the lamp
        to music mode along with the frame.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            hue: Hue from 0 to 360.
            saturation: Saturation from 0 to 1000.
            value: Value from 0 to 1000.
            gradient: Fade to the frame instead of jumping.

        Returns:
            Transport result.
        """
        frame = f"{1 if gradient else 0}{hue:04x}{saturation:04x}{value:04x}00000000"
        return self.publish(
            schema, transport, {"mode": "music", "music": frame}, nowait=True
        )

    def set_mode(
        self,
        schema: DeviceSchema,
        transport: Transport,
        mode: str,
    ) -> Any:
        """Switch the work mode, keeping the stored data of that mode.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            mode: ``white``, ``colour``, ``scene`` or ``music``.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"mode": mode})

    def set_white(
        self,
        schema: DeviceSchema,
        transport: Transport,
    ) -> Any:
        """Switch back to white mode.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"mode": "white"})


_NAMED_COLORS = {
    "red": (255, 0, 0),
    "orange": (255, 128, 0),
    "yellow": (255, 255, 0),
    "green": (0, 255, 0),
    "cyan": (0, 255, 255),
    "blue": (0, 0, 255),
    "purple": (128, 0, 255),
    "pink": (255, 128, 192),
    "magenta": (255, 0, 255),
    "white": (255, 255, 255),
}


def _parse_color(color: str) -> tuple[int, int, int]:
    """Parse a color name or RGB hex into Tuya HSV (hue, saturation, value)."""
    text = color.strip().lower()
    rgb = _NAMED_COLORS.get(text)
    if rgb is None:
        digits = text.removeprefix("#")
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        try:
            value = int(digits, 16)
        except ValueError:
            value = -1
        if len(digits) != 6 or value < 0:
            names = ", ".join(_NAMED_COLORS)
            raise TucliError(
                f"unknown color {color!r}: use a name ({names}) or RGB hex like #ff8800"
            )
        rgb = (value >> 16 & 0xFF, value >> 8 & 0xFF, value & 0xFF)
    hue, saturation, brightness = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return round(hue * 360) % 360, round(saturation * 1000), round(brightness * 1000)


def _encode_colour(hsv: tuple[int, int, int]) -> str:
    """Encode HSV as the 12-digit hex the colour data point expects."""
    hue, saturation, value = hsv
    return f"{hue:04x}{saturation:04x}{value:04x}"


def _decode_colour(data: str) -> dict[str, int] | str:
    """Decode colour data point hex into hue, saturation and value."""
    try:
        hue = int(data[0:4], 16)
        saturation = int(data[4:8], 16)
        value = int(data[8:12], 16)
    except (ValueError, IndexError):
        return data
    if len(data) != 12:
        return data
    return {"hue": hue, "saturation": saturation, "value": value}
