"""Lamp profile (category ``dj`` and friends)."""

from __future__ import annotations

import base64
import colorsys
import struct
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
        "scene": ("scene_data_v2", "scene_data"),
        "countdown": ("countdown", "countdown_1"),
        "do_not_disturb": ("do_not_disturb",),
        "power_memory": ("power_memory",),
        "rhythm": ("rhythm_mode",),
        "sleep": ("sleep_mode",),
        "wakeup": ("wakeup_mode",),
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
        for friendly in (
            "switch",
            "mode",
            "brightness",
            "temperature",
            "colour",
            "scene",
            "countdown",
            "do_not_disturb",
            "power_memory",
            "rhythm",
            "sleep",
            "wakeup",
        ):
            try:
                code = self.code_for(schema, friendly)
            except TucliError:
                continue
            values[friendly] = dps.get(schema.id_for(code))
        if isinstance(values.get("colour"), str):
            values["colour"] = _decode_colour(values["colour"])
        if isinstance(values.get("scene"), str):
            values["scene"] = _decode_scene(values["scene"])
        if isinstance(values.get("power_memory"), str):
            values["power_memory"] = _decode_power_memory(values["power_memory"])
        if isinstance(values.get("rhythm"), str):
            values["rhythm"] = _decode_rhythm(values["rhythm"])
        for plan in ("sleep", "wakeup"):
            if isinstance(values.get(plan), str):
                values[plan] = _decode_sleep_wake(values[plan], wake=plan == "wakeup")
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

    def set_scene(
        self,
        schema: DeviceSchema,
        transport: Transport,
        colors: list[str],
        transition: str = "gradient",
        interval: int = 30,
        duration: int = 30,
    ) -> Any:
        """Run a scene cycling through colors, like the app effects.

        The lamp firmware executes the scene on its own once written;
        each color becomes one unit of the scene data point.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            colors: Color names or RGB hex values, in order.
            transition: How units change: ``static``, ``jump`` or
                ``gradient``.
            interval: Switching interval between units, 0 to 100.
            duration: Unit change duration, 0 to 100.

        Returns:
            Transport result.

        Raises:
            TucliError: When a color, transition or timing is invalid.
        """
        if not colors:
            raise TucliError("a scene needs at least one color")
        if transition not in _TRANSITIONS:
            names = ", ".join(_TRANSITIONS)
            raise TucliError(f"unknown transition {transition!r}: use {names}")
        for label, value in (("interval", interval), ("duration", duration)):
            if not 0 <= value <= 100:
                raise TucliError(f"{label} must be between 0 and 100")
        units = "".join(
            f"{interval:02x}{duration:02x}{_TRANSITIONS[transition]:02x}"
            f"{_encode_colour(_parse_color(color))}00000000"
            for color in colors
        )
        return self.publish(schema, transport, {"mode": "scene", "scene": f"00{units}"})

    def set_timer(
        self,
        schema: DeviceSchema,
        transport: Transport,
        minutes: int,
    ) -> Any:
        """Set the countdown timer that turns the lamp off.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            minutes: Minutes until the lamp turns off; 0 cancels.

        Returns:
            Transport result.

        Raises:
            TucliError: When out of range.
        """
        if not 0 <= minutes <= 1440:
            raise TucliError("timer must be between 0 and 1440 minutes")
        return self.publish(schema, transport, {"countdown": minutes * 60})

    def set_do_not_disturb(
        self,
        schema: DeviceSchema,
        transport: Transport,
        on: bool,
    ) -> Any:
        """Set do-not-disturb, which keeps the lamp off after a power cut.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            on: Desired state.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"do_not_disturb": on})

    def set_power_memory(
        self,
        schema: DeviceSchema,
        transport: Transport,
        mode: str,
        color: str | None = None,
        brightness: int | None = None,
        temperature: int | None = None,
    ) -> Any:
        """Set what the lamp does when power comes back.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            mode: ``default`` for the factory state, ``restore`` for
                the state before the cut, ``custom`` for a fixed state.
            color: Color name or RGB hex for the custom state.
            brightness: White brightness percent for the custom state.
            temperature: White temperature percent for the custom state.

        Returns:
            Transport result.

        Raises:
            TucliError: When the mode or a percent is invalid.
        """
        if mode not in _POWER_MEMORY_MODES:
            names = ", ".join(_POWER_MEMORY_MODES)
            raise TucliError(f"unknown power memory mode {mode!r}: use {names}")
        for label, percent in (
            ("brightness", brightness),
            ("temperature", temperature),
        ):
            if percent is not None and not 0 <= percent <= 100:
                raise TucliError(f"{label} must be between 0 and 100")
        hue, saturation, value = _parse_color(color) if color else (0, 1000, 1000)
        frame = struct.pack(
            ">BBHHHHH",
            0,
            _POWER_MEMORY_MODES[mode],
            hue,
            saturation,
            value,
            (brightness if brightness is not None else 100) * 10,
            (temperature if temperature is not None else 50) * 10,
        )
        return self.publish(
            schema,
            transport,
            {"power_memory": base64.b64encode(frame).decode()},
        )

    def set_rhythm(
        self,
        schema: DeviceSchema,
        transport: Transport,
        on: bool,
    ) -> Any:
        """Turn the circadian rhythm task on or off, keeping its nodes.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            on: Desired state.

        Returns:
            Transport result.

        Raises:
            TucliError: When the stored rhythm frame cannot be read.
        """
        code = self.code_for(schema, "rhythm")
        current = transport.get_dps().get(schema.id_for(code))
        try:
            frame = bytearray(base64.b64decode(str(current), validate=True))
        except ValueError:
            frame = bytearray()
        if len(frame) < 5:
            raise TucliError("no rhythm plan stored on the lamp")
        frame[1] = 1 if on else 0
        return self.publish(
            schema, transport, {"rhythm": base64.b64encode(bytes(frame)).decode()}
        )

    def set_sleep_wake(
        self,
        schema: DeviceSchema,
        transport: Transport,
        plan: str,
        start: str | None,
        minutes: int = 30,
        brightness: int = 50,
        temperature: int = 0,
        hold_minutes: int = 0,
    ) -> Any:
        """Set or clear a sleep or wake-up light plan.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            plan: ``sleep`` or ``wakeup``.
            start: Start time ``HH:MM``, or None to clear the plan.
            minutes: Gradation duration, in 5-minute steps up to 120.
            brightness: White brightness percent.
            temperature: White temperature percent.
            hold_minutes: Wake-up only: minutes to hold before off.

        Returns:
            Transport result.

        Raises:
            TucliError: When an argument is invalid.
        """
        if plan not in ("sleep", "wakeup"):
            raise TucliError("plan must be sleep or wakeup")
        if start is None:
            frame = bytes([0, 0])
        else:
            hour_text, _, minute_text = start.partition(":")
            hour, minute = int(hour_text), int(minute_text)
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise TucliError(f"invalid start time {start!r}")
            if not 5 <= minutes <= 120 or minutes % 5:
                raise TucliError("minutes must be a multiple of 5, up to 120")
            if not (0 <= brightness <= 100 and 0 <= temperature <= 100):
                raise TucliError("brightness and temperature must be 0 to 100")
            node = bytes(
                [
                    1,
                    0x7F,
                    minutes // 5,
                    hour,
                    minute,
                    0,
                    0,
                    0,
                    0,
                    brightness,
                    temperature,
                ]
            )
            if plan == "wakeup":
                if not 0 <= hold_minutes <= 120 or hold_minutes % 5:
                    raise TucliError("hold minutes must be a multiple of 5, up to 120")
                node += bytes([hold_minutes // 5])
            frame = bytes([0, 1]) + node
        return self.publish(schema, transport, {plan: base64.b64encode(frame).decode()})


_POWER_MEMORY_MODES = {"default": 0, "restore": 1, "custom": 2}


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


_TRANSITIONS = {"static": 0, "jump": 1, "gradient": 2}


def _decode_scene(data: str) -> dict[str, Any] | str:
    """Decode scene data point hex into its color units."""
    # Scene id byte, then 13-byte units: interval, duration, transition
    # mode, hue, saturation, value, white brightness, temperature.
    if len(data) < 28 or (len(data) - 2) % 26:
        return data
    try:
        scene_id = int(data[0:2], 16)
        units = []
        for start in range(2, len(data), 26):
            unit = data[start : start + 26]
            units.append(
                {
                    "interval": int(unit[0:2], 16),
                    "duration": int(unit[2:4], 16),
                    "transition": int(unit[4:6], 16),
                    "hue": int(unit[6:10], 16),
                    "saturation": int(unit[10:14], 16),
                    "value": int(unit[14:18], 16),
                    "brightness": int(unit[18:22], 16),
                    "temperature": int(unit[22:26], 16),
                }
            )
    except ValueError:
        return data
    return {"id": scene_id, "units": units}


def _decode_power_memory(data: str) -> dict[str, Any] | str:
    """Decode the power-off memory raw frame."""
    # Version byte, mode byte, then hue, saturation, value, white
    # brightness and temperature as big-endian 16-bit values.
    try:
        frame = base64.b64decode(data, validate=True)
        _, mode, hue, saturation, value, brightness, temperature = struct.unpack(
            ">BBHHHHH", frame
        )
    except (ValueError, struct.error):
        return data
    names = {number: name for name, number in _POWER_MEMORY_MODES.items()}
    return {
        "mode": names.get(mode, mode),
        "hue": hue,
        "saturation": saturation,
        "value": value,
        "brightness": brightness,
        "temperature": temperature,
    }


def _decode_rhythm(data: str) -> dict[str, Any] | str:
    """Decode the circadian rhythm raw frame."""
    # Version, task switch, mode, day mask, node count, then 9-byte
    # nodes: switch, hour, minute, hue, saturation, colour value,
    # white brightness, temperature.
    try:
        frame = base64.b64decode(data, validate=True)
    except ValueError:
        return data
    if len(frame) < 5 or (len(frame) - 5) % 9:
        return data
    nodes = []
    for start in range(5, len(frame), 9):
        node = frame[start : start + 9]
        nodes.append(
            {
                "enabled": bool(node[0]),
                "time": f"{node[1]:02d}:{node[2]:02d}",
                "hue": int.from_bytes(node[3:5], "big"),
                "saturation": node[5],
                "value": node[6],
                "brightness": node[7],
                "temperature": node[8],
            }
        )
    return {
        "enabled": bool(frame[1]),
        "days": frame[3],
        "nodes": nodes,
    }


def _decode_sleep_wake(data: str, *, wake: bool) -> dict[str, Any] | str:
    """Decode a sleep or wake-up plan raw frame."""
    # Version, node count, then nodes: switch, day mask, gradation
    # steps of 5 minutes, hour, minute, hue, saturation, colour value,
    # white brightness, temperature, and hold steps for wake-up.
    try:
        frame = base64.b64decode(data, validate=True)
    except ValueError:
        return data
    node_size = 12 if wake else 11
    if len(frame) < 2 or (len(frame) - 2) % node_size:
        return data
    nodes = []
    for start in range(2, len(frame), node_size):
        node = frame[start : start + node_size]
        entry: dict[str, Any] = {
            "enabled": bool(node[0]),
            "days": node[1],
            "minutes": node[2] * 5,
            "time": f"{node[3]:02d}:{node[4]:02d}",
            "brightness": node[9],
            "temperature": node[10],
        }
        if wake:
            entry["hold_minutes"] = node[11] * 5
        nodes.append(entry)
    return {"nodes": nodes}
