"""Laser robot vacuum profile (category ``sd``).

Room, spot and zone cleaning go through the ``command_trans`` data
point as framed binary commands, followed by the mode and the go
switch. Map room labels come from the map file the robot stores in
the cloud.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, ClassVar
from urllib.parse import quote

import httpx
import lz4.block

from tucli.devices.base import DeviceProfile
from tucli.errors import TucliError

if TYPE_CHECKING:
    from tucli.client import TuyaClient
    from tucli.devices.schema import DeviceSchema
    from tucli.transport import Transport

SUCTION_LEVELS = ("closed", "gentle", "normal", "strong")

CISTERN_LEVELS = ("closed", "low", "middle", "high")

DIRECTIONS = ("forward", "turn_left", "turn_right", "stop")

CONSUMABLES = ("edge_brush", "roll_brush", "filter", "rag")

SETTINGS = (
    "auto_boost",
    "y_mop",
    "break_clean",
    "customize",
    "do_not_disturb",
)

# Tuya data point code carrying framed binary robot commands:
# room, spot and zone cleaning, room properties and room order
# all travel on it as base64 frames built by encode_standard.
DP_COMMAND_TRANS = "command_trans"

# Command byte, as hex, that sets the global room cleaning order
# inside a command_trans frame. Experimental: the robot sends no
# report back, so the layout has no echo confirmation yet.
CMD_SET_ROOM_ORDER = "26"

# Tuya data point code carrying the cleaning schedule frame. The
# robot reports schedules on it (command 0x31) and accepts the
# replacement frame on the same point (command 0x30).
DP_DEVICE_TIMER = "device_timer"

# Command byte, as hex, that writes cleaning schedules inside the
# device_timer frame. Its report counterpart is 0x31, decoded by
# decode_schedules.
CMD_WRITE_SCHEDULES = "30"

# UTC offset in hours stored in the schedule frame when the caller
# does not say otherwise: America/Sao_Paulo, no daylight saving.
DEFAULT_TIMEZONE_OFFSET = -3


class VacuumProfile(DeviceProfile):
    """Laser robot vacuums."""

    name = "vacuum"
    categories = ("sd",)
    signature = (
        ("switch_go", "power_go"),
        (DP_COMMAND_TRANS,),
        ("switch_charge",),
    )
    aliases: ClassVar[dict[str, tuple[str, ...]]] = {
        "go": ("switch_go", "power_go"),
        "pause": ("pause",),
        "charge": ("switch_charge",),
        "mode": ("mode",),
        "status": ("status",),
        "battery": ("battery_percentage", "electricity_left"),
        "suction": ("suction",),
        "cistern": ("cistern",),
        "seek": ("seek",),
        "volume": ("volume_set",),
        DP_COMMAND_TRANS: (DP_COMMAND_TRANS,),
        DP_DEVICE_TIMER: (DP_DEVICE_TIMER,),
        "direction": ("direction_control",),
        "do_not_disturb": ("do_not_disturb", "switch_disturb"),
        "break_clean": ("break_clean",),
        "dust_collection_num": ("dust_collection_num",),
        "dust_collection_switch": ("dust_collection_switch",),
        "auto_boost": ("auto_boost",),
        "y_mop": ("y_mop",),
        "customize": ("customize_mode_switch",),
        "dust_collection": ("dust_collection_switch",),
        "light_off": ("turn_off_robot_light",),
        "edge_brush": ("edge_brush_life",),
        "edge_brush_reset": ("edge_brush_life_reset",),
        "roll_brush": ("roll_brush_life",),
        "roll_brush_reset": ("roll_brush_life_reset",),
        "filter": ("filter_life",),
        "filter_reset": ("filter_reset",),
        "rag": ("rag_life",),
        "rag_reset": ("rag_life_reset",),
        "clean_area_total": ("clean_area_total",),
        "clean_count_total": ("clean_count_total",),
        "clean_time_total": ("clean_time_total",),
        "fault": ("fault",),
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
            "status",
            "mode",
            "battery",
            "suction",
            "cistern",
            "volume",
            "auto_boost",
            "y_mop",
            "break_clean",
            "customize",
            "do_not_disturb",
            "dust_collection",
            "dust_collection_num",
            "edge_brush",
            "roll_brush",
            "filter",
            "rag",
            "clean_area_total",
            "clean_count_total",
            "clean_time_total",
            "fault",
        ):
            try:
                code = self.code_for(schema, friendly)
            except TucliError:
                continue
            values[friendly] = dps.get(schema.id_for(code))
        try:
            code = self.code_for(schema, "light_off")
            values["light"] = not dps.get(schema.id_for(code))
        except TucliError:
            pass
        return {
            "device_id": schema.device_id,
            "name": schema.name,
            "online": schema.online,
            "values": values,
        }

    def set_setting(
        self,
        schema: DeviceSchema,
        transport: Transport,
        name: str,
        on: bool,
    ) -> Any:
        """Set a boolean vacuum setting.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            name: One of :data:`SETTINGS`.
            on: Desired state.

        Returns:
            Transport result.

        Raises:
            TucliError: For an unknown setting.
        """
        if name not in SETTINGS:
            raise TucliError(f"setting must be one of: {', '.join(SETTINGS)}")
        return self.publish(schema, transport, {name: on})

    def set_light(
        self,
        schema: DeviceSchema,
        transport: Transport,
        on: bool,
    ) -> Any:
        """Set the robot light.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            on: Desired state.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"light_off": not on})

    def collect_dust(
        self,
        schema: DeviceSchema,
        transport: Transport,
    ) -> Any:
        """Make the dock collect dust now.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"dust_collection": True})

    def set_dust_collection_num(
        self,
        schema: DeviceSchema,
        transport: Transport,
        count: int,
    ) -> Any:
        """Set how often the dock collects dust, in cleanings.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            count: Cleanings between collections, 0 to 4.

        Returns:
            Transport result.

        Raises:
            TucliError: When out of range.
        """
        if not 0 <= count <= 4:
            raise TucliError("dust collection count must be between 0 and 4")
        return self.publish(schema, transport, {"dust_collection_num": count})

    def reset_consumable(
        self,
        schema: DeviceSchema,
        transport: Transport,
        name: str,
    ) -> Any:
        """Reset a consumable life counter after replacing the part.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            name: One of :data:`CONSUMABLES`.

        Returns:
            Transport result.

        Raises:
            TucliError: For an unknown consumable.
        """
        if name not in CONSUMABLES:
            raise TucliError(f"consumable must be one of: {', '.join(CONSUMABLES)}")
        return self.publish(schema, transport, {f"{name}_reset": True})

    def drive(
        self,
        schema: DeviceSchema,
        transport: Transport,
        direction: str,
    ) -> Any:
        """Drive the robot manually, like the app remote control.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            direction: One of :data:`DIRECTIONS`.

        Returns:
            Transport result.

        Raises:
            TucliError: For an unknown direction.
        """
        if direction not in DIRECTIONS:
            raise TucliError(f"direction must be one of: {', '.join(DIRECTIONS)}")
        return self.publish(schema, transport, {"direction": direction})

    def start(
        self,
        schema: DeviceSchema,
        transport: Transport,
        mode: str = "smart",
    ) -> Any:
        """Start cleaning.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            mode: Cleaning mode.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"mode": mode, "go": True})

    def pause(
        self,
        schema: DeviceSchema,
        transport: Transport,
        paused: bool = True,
    ) -> Any:
        """Pause or resume cleaning.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            paused: True to pause, False to resume.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"pause": paused})

    def dock(self, schema: DeviceSchema, transport: Transport) -> Any:
        """Send the robot back to its dock.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"charge": True})

    def find(self, schema: DeviceSchema, transport: Transport) -> Any:
        """Make the robot beep.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(schema, transport, {"seek": True})

    def set_suction(
        self,
        schema: DeviceSchema,
        transport: Transport,
        level: str,
    ) -> Any:
        """Set suction level.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            level: One of :data:`SUCTION_LEVELS`.

        Returns:
            Transport result.

        Raises:
            TucliError: For an unknown level.
        """
        if level not in SUCTION_LEVELS:
            raise TucliError(f"suction must be one of: {', '.join(SUCTION_LEVELS)}")
        return self.publish(schema, transport, {"suction": level})

    def set_cistern(
        self,
        schema: DeviceSchema,
        transport: Transport,
        level: str,
    ) -> Any:
        """Set mop water level.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            level: One of :data:`CISTERN_LEVELS`.

        Returns:
            Transport result.

        Raises:
            TucliError: For an unknown level.
        """
        if level not in CISTERN_LEVELS:
            raise TucliError(f"cistern must be one of: {', '.join(CISTERN_LEVELS)}")
        return self.publish(schema, transport, {"cistern": level})

    def set_volume(
        self,
        schema: DeviceSchema,
        transport: Transport,
        percent: int,
    ) -> Any:
        """Set voice volume.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            percent: Volume from 0 to 100.

        Returns:
            Transport result.

        Raises:
            TucliError: When out of range.
        """
        if not 0 <= percent <= 100:
            raise TucliError("volume must be between 0 and 100")
        return self.publish(schema, transport, {"volume": percent})

    def schedules(
        self,
        schema: DeviceSchema,
        transport: Transport,
    ) -> dict[str, Any]:
        """Return the cleaning schedules the robot reported.

        Args:
            schema: Device schema.
            transport: Transport to read from.

        Returns:
            Schedules with days, time, rooms and cleaning levels.

        Raises:
            TucliError: When no schedule frame was reported.
        """
        code = self.code_for(schema, DP_DEVICE_TIMER)
        value = transport.get_dps().get(schema.id_for(code))
        schedules = decode_schedules(str(value or ""))
        if schedules is None:
            raise TucliError("robot has not reported schedules yet")
        return {"schedules": schedules}

    def set_schedules(
        self,
        schema: DeviceSchema,
        transport: Transport,
        schedules: list[dict[str, Any]],
        *,
        timezone_offset: int = DEFAULT_TIMEZONE_OFFSET,
    ) -> Any:
        """Replace the cleaning schedules.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            schedules: Mappings as returned by :meth:`schedules`.
            timezone_offset: UTC offset in hours stored in the frame.

        Returns:
            Transport result.
        """
        frame = encode_schedules(schedules, timezone_offset=timezone_offset)
        return self.publish(schema, transport, {DP_DEVICE_TIMER: to_dp_base64(frame)})

    def room_properties(
        self,
        schema: DeviceSchema,
        transport: Transport,
    ) -> dict[str, Any]:
        """Return the last room properties the robot reported.

        Args:
            schema: Device schema.
            transport: Transport to read from.

        Returns:
            One mapping per room with suction, cistern, y_mop and
            clean_times.

        Raises:
            TucliError: When the robot has not reported properties.
        """
        code = self.code_for(schema, DP_COMMAND_TRANS)
        value = transport.get_dps().get(schema.id_for(code))
        properties = decode_room_properties(str(value or ""))
        if properties is None:
            raise TucliError("robot has not reported room properties yet")
        return {"rooms": properties}

    def set_room_properties(
        self,
        schema: DeviceSchema,
        transport: Transport,
        properties: list[dict[str, Any]],
    ) -> Any:
        """Set per-room suction, water, Y-mop and passes.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            properties: Mappings with ``room_id``, ``suction``,
                ``cistern``, ``y_mop`` and ``clean_times``.

        Returns:
            Transport result.
        """
        return self.publish(
            schema,
            transport,
            {DP_COMMAND_TRANS: to_dp_base64(encode_room_properties(properties))},
        )

    def set_room_order(
        self,
        schema: DeviceSchema,
        transport: Transport,
        room_ids: list[int],
    ) -> Any:
        """Set the global room cleaning order (experimental).

        The robot does not echo this command back, so there is no
        read-back confirmation yet.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            room_ids: Room ids in cleaning order.

        Returns:
            Transport result.
        """
        return self.publish(
            schema,
            transport,
            {DP_COMMAND_TRANS: to_dp_base64(encode_room_order(room_ids))},
        )

    def clean_rooms(
        self,
        schema: DeviceSchema,
        transport: Transport,
        room_ids: list[int],
        *,
        clean_times: int = 1,
    ) -> Any:
        """Clean selected rooms by id.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            room_ids: Room ids from the map.
            clean_times: Passes per room.

        Returns:
            Transport result.
        """
        return self._command_then_go(
            schema,
            transport,
            encode_room_clean(room_ids, clean_times=clean_times),
            "select_room",
        )

    def clean_spot(
        self,
        schema: DeviceSchema,
        transport: Transport,
        x: float,
        y: float,
        *,
        origin: tuple[float, float] = (0.0, 0.0),
    ) -> Any:
        """Clean around one map point.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            x: X in map meters.
            y: Y in map meters.
            origin: Map origin in meters.

        Returns:
            Transport result.
        """
        return self._command_then_go(
            schema, transport, encode_spot_clean(x, y, origin=origin), "pose"
        )

    def clean_zone(
        self,
        schema: DeviceSchema,
        transport: Transport,
        rect: tuple[float, float, float, float],
        *,
        clean_times: int = 1,
        origin: tuple[float, float] = (0.0, 0.0),
    ) -> Any:
        """Clean a rectangular zone.

        Args:
            schema: Device schema.
            transport: Transport to execute on.
            rect: ``x1, y1, x2, y2`` in map meters.
            clean_times: Passes over the zone.
            origin: Map origin in meters.

        Returns:
            Transport result.
        """
        zones = [rect_points(*rect)]
        return self._command_then_go(
            schema,
            transport,
            encode_zone_clean(zones, clean_times=clean_times, origin=origin),
            "zone",
        )

    def reset_map(self, schema: DeviceSchema, transport: Transport) -> Any:
        """Reset the map. Destructive: rooms and labels are lost.

        Args:
            schema: Device schema.
            transport: Transport to execute on.

        Returns:
            Transport result.
        """
        return self.publish(
            schema,
            transport,
            {DP_COMMAND_TRANS: to_dp_base64(encode_reset_map())},
        )

    def map_rooms(
        self,
        client: TuyaClient,
        device_id: str,
    ) -> list[dict[str, Any]]:
        """Download the map from cloud storage and list its rooms.

        Args:
            client: Logged-in client.
            device_id: Vacuum device id.

        Returns:
            Rooms as ``{"room_id": int, "name": str}`` mappings.

        Raises:
            TucliError: When no map can be downloaded.
        """
        cfg = client.storage_config(device_id)
        keys: list[str] = []
        common = (cfg.get("pathConfig") or {}).get("common") or ""
        if common:
            base = common.rstrip("/")
            keys.extend([f"{base}/layout/lay.bin", f"{base}/lay.bin"])
        history = client.storage_files(device_id, limit=8)
        rows = history.get("datas") if isinstance(history, dict) else None
        for row in rows or []:
            if isinstance(row, dict) and row.get("file"):
                keys.append(str(row["file"]))
        last_error: Exception | None = None
        for key in dict.fromkeys(keys):
            try:
                response = httpx.get(_signed_get_url(cfg, key), timeout=60.0)
                if response.status_code == 200 and response.content[:1] != b"<":
                    rooms = decode_map_rooms(response.content)
                    if rooms:
                        return rooms
            except Exception as exc:
                last_error = exc
        raise TucliError(f"could not download the vacuum map: {last_error}")

    def _command_then_go(
        self,
        schema: DeviceSchema,
        transport: Transport,
        command_hex: str,
        mode: str,
    ) -> Any:
        steps = [
            {
                schema.id_for(self.code_for(schema, DP_COMMAND_TRANS)): to_dp_base64(
                    command_hex
                )
            },
            {schema.id_for(self.code_for(schema, "mode")): mode},
            {schema.id_for(self.code_for(schema, "go")): True},
        ]
        return transport.set_sequence(steps)


def decode_map_rooms(data: bytes) -> list[dict[str, Any]]:
    """Extract room ids and labels from a map binary (lay.bin).

    Args:
        data: Map file content.

    Returns:
        Rooms as ``{"room_id": int, "name": str}`` mappings.
    """
    if not data or data[:1] == b"<":
        return []
    hexd = data.hex()
    version = int(hexd[0:2], 16)
    # Header layout in hex chars: version (2), map id (4), stable
    # flag (2), then width and height as 4-char big-endian values.
    header_len = 52 if version == 3 else 48
    header = hexd[:header_len]
    width = int(header[8:12], 16)
    height = int(header[12:16], 16)
    before = int(header[header_len - 12 : header_len - 4], 16)
    after = int(header[header_len - 4 : header_len], 16)
    if width <= 0 or height <= 0:
        return []
    pixels = width * height
    body = hexd[header_len:]
    if after > 0:
        compressed = bytes.fromhex(body[: after * 2])
        try:
            plain = lz4.block.decompress(
                compressed, uncompressed_size=max(before, pixels + 1024)
            )
        except Exception:
            plain = lz4.block.decompress(compressed, uncompressed_size=before * 4)
    else:
        plain = bytes.fromhex(body)
    blob = bytes(plain[pixels : pixels + 100 * 1024])
    if len(blob) < 2:
        return []
    count = blob[1]
    rooms: list[dict[str, Any]] = []
    offset = 2
    for _ in range(count):
        if offset + 47 > len(blob):
            break
        room_id = (blob[offset] << 8) | blob[offset + 1]
        name_len = blob[offset + 26]
        name_hex = blob[offset + 27 : offset + 27 + name_len].hex() if name_len else ""
        rooms.append(
            {
                "room_id": room_id,
                "name": _room_name(name_hex) or f"room_{room_id}",
            }
        )
        vert_count = blob[offset + 46]
        offset += 47 + vert_count * 4
    return rooms


def encode_room_clean(room_ids: list[int], *, clean_times: int = 1) -> str:
    """Encode a room clean command (0x14).

    Args:
        room_ids: Room ids from the map.
        clean_times: Passes per room.

    Returns:
        Framed command as hex text.
    """
    data = f"{clean_times & 0xFF:02x}{len(room_ids) & 0xFF:02x}"
    data += "".join(f"{room & 0xFF:02x}" for room in room_ids)
    return encode_standard("14", data)


WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def decode_schedules(value: str) -> list[dict[str, Any]] | None:
    """Decode a device_timer report (0x31).

    After the framing and timezone byte, each schedule is enabled,
    weekday mask (bit 0 is Monday), hour, minute, room count, room
    ids, then clean mode, suction, cistern and sweep count.

    Args:
        value: Base64 frame as reported in the data point.

    Returns:
        One mapping per schedule, or None for other frames.
    """
    try:
        frame = base64.b64decode(value, validate=True)
    except ValueError:
        return None
    if len(frame) < 7 or frame[0] != 0xAA or frame[3] != 0x31:
        return None
    schedules = []
    pos = 6
    for _ in range(frame[5]):
        if pos + 5 > len(frame) - 1:
            return None
        enabled, mask, hour, minute, room_count = frame[pos : pos + 5]
        pos += 5
        room_ids = list(frame[pos : pos + room_count])
        pos += room_count
        if pos + 4 > len(frame) - 1:
            return None
        clean_mode, suction, cistern, sweep_count = frame[pos : pos + 4]
        pos += 4
        schedules.append(
            {
                "enabled": bool(enabled),
                "days": [day for bit, day in enumerate(WEEKDAYS) if mask & (1 << bit)],
                "time": f"{hour:02d}:{minute:02d}",
                "room_ids": room_ids,
                "suction": _level_name(suction, SUCTION_LEVELS),
                "cistern": _level_name(cistern, CISTERN_LEVELS),
                "clean_mode": clean_mode,
                "sweep_count": sweep_count,
            }
        )
    return schedules


def encode_schedules(
    schedules: list[dict[str, Any]], *, timezone_offset: int = DEFAULT_TIMEZONE_OFFSET
) -> str:
    """Encode cleaning schedules for device_timer (0x30).

    Inverse of :func:`decode_schedules`, with the write command byte.
    The frame carries the UTC offset byte, the schedule count, then
    one record per schedule.

    Args:
        schedules: Mappings with ``enabled``, ``days``, ``time``,
            ``room_ids``, ``suction``, ``cistern``, ``clean_mode``
            and ``sweep_count``.
        timezone_offset: UTC offset in hours, -12 to 14.

    Returns:
        Framed command as hex text.

    Raises:
        TucliError: For an unknown day, level or bad time.
    """
    if not -12 <= timezone_offset <= 14:
        raise TucliError("timezone offset must be between -12 and 14")
    data = f"{timezone_offset & 0xFF:02x}{len(schedules):02x}"
    for schedule in schedules:
        mask = 0
        for day in schedule.get("days", []):
            if day not in WEEKDAYS:
                raise TucliError(f"day must be one of: {', '.join(WEEKDAYS)}")
            mask |= 1 << WEEKDAYS.index(day)
        hour, _, minute = str(schedule.get("time", "")).partition(":")
        if not (
            hour.isdigit()
            and minute.isdigit()
            and 0 <= int(hour) <= 23
            and 0 <= int(minute) <= 59
        ):
            raise TucliError("time must be HH:MM")
        rooms = [int(room) for room in schedule.get("room_ids", [])]
        data += (
            f"{1 if schedule.get('enabled', True) else 0:02x}{mask:02x}"
            f"{int(hour):02x}{int(minute):02x}{len(rooms):02x}"
            + "".join(f"{room & 0xFF:02x}" for room in rooms)
            + f"{int(schedule.get('clean_mode', 0)) & 0xFF:02x}"
            f"{_level_byte(schedule.get('suction'), SUCTION_LEVELS)}"
            f"{_level_byte(schedule.get('cistern'), CISTERN_LEVELS)}"
            f"{int(schedule.get('sweep_count', 1)) & 0xFF:02x}"
        )
    return encode_standard(CMD_WRITE_SCHEDULES, data)


def encode_room_properties(properties: list[dict[str, Any]]) -> str:
    """Encode per-room preferences (0x22).

    Each room record is room id, suction, cistern, Y-mop and clean
    times, one byte each. Suction and cistern use the index of their
    level tuples; ``None`` encodes as ``ff``, meaning unset.

    Args:
        properties: Mappings with ``room_id``, ``suction``,
            ``cistern``, ``y_mop`` and ``clean_times``.

    Returns:
        Framed command as hex text.

    Raises:
        TucliError: For an unknown level or empty input.
    """
    if not properties:
        raise TucliError("at least one room is required")
    data = f"{len(properties):02x}"
    for room in properties:
        data += (
            f"{int(room['room_id']) & 0xFF:02x}"
            f"{_level_byte(room.get('suction'), SUCTION_LEVELS)}"
            f"{_level_byte(room.get('cistern'), CISTERN_LEVELS)}"
            f"{1 if room.get('y_mop') else 0:02x}"
            f"{int(room.get('clean_times', 1)) & 0xFF:02x}"
        )
    return encode_standard("22", data)


def decode_room_properties(value: str) -> list[dict[str, Any]] | None:
    """Decode a room properties report (0x23) from command_trans.

    Args:
        value: Base64 frame as reported in the data point.

    Returns:
        One mapping per room, or None when the frame is not a room
        properties report.
    """
    try:
        frame = base64.b64decode(value, validate=True)
    except ValueError:
        return None
    if len(frame) < 5 or frame[0] != 0xAA or frame[3] != 0x23:
        return None
    count = frame[4]
    records = frame[5:-1]
    if len(records) != count * 5:
        return None
    properties = []
    for start in range(0, len(records), 5):
        room_id, suction, cistern, y_mop, clean_times = records[start : start + 5]
        properties.append(
            {
                "room_id": room_id,
                "suction": _level_name(suction, SUCTION_LEVELS),
                "cistern": _level_name(cistern, CISTERN_LEVELS),
                "y_mop": bool(y_mop),
                "clean_times": clean_times,
            }
        )
    return properties


def encode_room_order(room_ids: list[int]) -> str:
    """Encode the global room order command (0x26, experimental).

    Payload is the room count followed by room ids in order. The
    robot sends no report for this command, so the layout is not
    confirmed by an echo yet.

    Args:
        room_ids: Room ids in cleaning order.

    Returns:
        Framed command as hex text.

    Raises:
        TucliError: For empty or duplicated room ids.
    """
    if not room_ids:
        raise TucliError("at least one room is required")
    if len(set(room_ids)) != len(room_ids):
        raise TucliError("room ids must not repeat")
    data = f"{len(room_ids):02x}" + "".join(f"{room & 0xFF:02x}" for room in room_ids)
    return encode_standard(CMD_SET_ROOM_ORDER, data)


def encode_spot_clean(
    x: float,
    y: float,
    *,
    origin: tuple[float, float] = (0.0, 0.0),
) -> str:
    """Encode a spot clean command (0x16).

    Args:
        x: X in map meters.
        y: Y in map meters.
        origin: Map origin in meters.

    Returns:
        Framed command as hex text.
    """
    hx, hy = xy_to_hex(x, y, origin=origin)
    return encode_standard("16", hx + hy)


def encode_zone_clean(
    zones: list[list[tuple[float, float]]],
    *,
    clean_times: int = 1,
    origin: tuple[float, float] = (0.0, 0.0),
) -> str:
    """Encode a zone clean command (0x28).

    Args:
        zones: Polygons of map-meter points.
        clean_times: Passes per zone.
        origin: Map origin in meters.

    Returns:
        Framed command as hex text.
    """
    data = f"{clean_times & 0xFF:02x}{len(zones) & 0xFF:02x}"
    for points in zones:
        data += f"{len(points) & 0xFF:02x}"
        for px, py in points:
            hx, hy = xy_to_hex(px, py, origin=origin)
            data += hx + hy
    return encode_standard("28", data)


def encode_reset_map() -> str:
    """Encode a map reset command (0x42).

    Returns:
        Framed command as hex text.
    """
    return encode_standard("42", "01")


def rect_points(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> list[tuple[float, float]]:
    """Return rectangle corners as a polygon.

    Args:
        x1: First corner X.
        y1: First corner Y.
        x2: Opposite corner X.
        y2: Opposite corner Y.

    Returns:
        Four corners in order.
    """
    xmin, xmax = sorted((x1, x2))
    ymin, ymax = sorted((y1, y2))
    return [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]


def encode_standard(cmd: str, data_hex: str = "", *, version: str = "0") -> str:
    """Frame a command_trans command as hex.

    Args:
        cmd: Command byte as two hex chars.
        data_hex: Payload as hex.
        version: Framing version, ``0`` or ``1``.

    Returns:
        Framed command as hex text.
    """
    body = cmd + data_hex
    if version == "1":
        length = f"{len(body) // 2:08x}"
        ver = "01"
    else:
        length = f"{len(body) // 2:02x}"
        ver = "00"
    return "aa" + ver + length + body + _checksum(body)


def to_dp_base64(command_hex: str) -> str:
    """Encode a framed command for the command_trans data point.

    Args:
        command_hex: Framed command as hex.

    Returns:
        Base64 text.
    """
    return base64.b64encode(bytes.fromhex(command_hex)).decode("ascii")


def xy_to_hex(
    x: float,
    y: float,
    *,
    origin: tuple[float, float] = (0.0, 0.0),
    map_scale: int = 1,
) -> tuple[str, str]:
    """Convert map meters to protocol hex coordinates.

    Args:
        x: X in map meters.
        y: Y in map meters.
        origin: Map origin in meters.
        map_scale: Decimal scale of map coordinates.

    Returns:
        Hex X and hex Y, four chars each.
    """
    ox = float(origin[0]) * (10**map_scale)
    oy = float(origin[1]) * (10**map_scale)
    hx = (65535 + _deal_scale(x, map_scale) - ox) % 65535
    hy = (65535 + oy - _deal_scale(y, map_scale)) % 65535
    return f"{int(hx):04x}", f"{int(hy):04x}"


def _room_name(hex_text: str) -> str:
    try:
        raw = bytes.fromhex(hex_text)
    except ValueError:
        return ""
    printable = bytes(b for b in raw if b > 31 and b != 127)
    try:
        return printable.decode("utf-8").strip("\x00").strip()
    except UnicodeDecodeError:
        return printable.decode("latin-1", errors="ignore").strip("\x00").strip()


def _signed_get_url(cfg: dict[str, Any], key: str, *, expires: int = 86400) -> str:
    """Presign a storage GET URL (S3 SigV4)."""
    bucket = cfg["bucket"]
    endpoint = cfg["endpoint"]
    region = cfg["region"]
    host = f"{bucket}.{endpoint}"
    now = datetime.now(UTC)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    datestamp = now.strftime("%Y%m%d")
    scope = f"{datestamp}/{region}/s3/aws4_request"
    key = key.lstrip("/")
    canonical_uri = "/" + key
    params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{cfg['ak']}/{scope}",
        "X-Amz-Date": amz_date,
        "X-Amz-Expires": str(expires),
        "X-Amz-Security-Token": cfg["token"],
        "X-Amz-SignedHeaders": "host",
    }
    canonical_query = "&".join(
        f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}"
        for k, v in sorted(params.items())
    )
    canonical_request = "\n".join(
        [
            "GET",
            canonical_uri,
            canonical_query,
            f"host:{host}\n",
            "host",
            "UNSIGNED-PAYLOAD",
        ]
    )
    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            scope,
            hashlib.sha256(canonical_request.encode()).hexdigest(),
        ]
    )

    def _h(key_bytes: bytes, msg: str) -> bytes:
        return hmac.new(key_bytes, msg.encode(), hashlib.sha256).digest()

    signing_key = _h(
        _h(_h(_h(("AWS4" + cfg["sk"]).encode(), datestamp), region), "s3"),
        "aws4_request",
    )
    signature = hmac.new(
        signing_key, string_to_sign.encode(), hashlib.sha256
    ).hexdigest()
    return (
        f"https://{host}{canonical_uri}?{canonical_query}&X-Amz-Signature={signature}"
    )


def _deal_scale(value: float, map_scale: int = 1) -> int:
    fixed = float(f"{float(value):.{map_scale}f}")
    return round(fixed * (10**map_scale))


def _checksum(payload_hex: str) -> str:
    total = sum(int(payload_hex[i : i + 2], 16) for i in range(0, len(payload_hex), 2))
    return f"{total % 256:02x}"


def _level_byte(level: Any, levels: tuple[str, ...]) -> str:
    """Encode a named level as its index byte, ``ff`` when unset."""
    if level is None:
        return "ff"
    if level not in levels:
        raise TucliError(f"level must be one of: {', '.join(levels)}")
    return f"{levels.index(level):02x}"


def _level_name(byte: int, levels: tuple[str, ...]) -> str | None:
    """Decode a level index byte back to its name."""
    if byte >= len(levels):
        return None
    return levels[byte]
