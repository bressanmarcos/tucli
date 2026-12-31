"""Tests for models, schema, transports and device profiles."""

import pytest

from tucli.devices import (
    FeederProfile,
    LampProfile,
    inferred_category,
    profile_for,
)
from tucli.devices.schema import coerce_value, parse_schema
from tucli.devices.vacuum import (
    VacuumProfile,
    decode_map_rooms,
    encode_room_clean,
    encode_spot_clean,
    encode_zone_clean,
    rect_points,
    to_dp_base64,
)
from tucli.errors import AmbiguousDeviceError, DeviceNotFoundError, TucliError
from tucli.models import Device, parse_devices, parse_homes, resolve_device
from tucli.transport import CloudTransport, LocalTransport


def test_parse_homes_and_devices():
    homes = parse_homes([{"gid": 1, "name": "Home"}])
    assert homes[0].gid == "1"
    devices = parse_devices(
        {"devices": [{"devId": "YOUR_DEV_ID", "name": "Lamp", "category": "dj"}]},
        home_id="1",
        home_name="Home",
    )
    assert devices[0].category == "dj"
    assert devices[0].home_name == "Home"


def test_resolve_device():
    devices = [
        Device(device_id="aaa", name="Living Lamp"),
        Device(device_id="bbb", name="Bedroom Lamp"),
        Device(device_id="ccc", name="Vacuum"),
    ]
    assert resolve_device("bbb", devices).name == "Bedroom Lamp"
    assert resolve_device("vacuum", devices).device_id == "ccc"
    assert resolve_device("living", devices).device_id == "aaa"
    with pytest.raises(AmbiguousDeviceError) as exc:
        resolve_device("lamp", devices)
    assert len(exc.value.candidates) == 2
    with pytest.raises(DeviceNotFoundError):
        resolve_device("nope", devices)


def test_schema_and_coerce():
    schema = parse_schema(detail())
    assert schema.id_for("switch_go") == "1"
    assert schema.value("status") == "charge_done"
    assert schema.values_by_code()["battery_percentage"] == 100
    assert coerce_value(schema.by_code["switch_go"], "on") is True
    assert coerce_value(schema.by_code["battery_percentage"], "50") == 50
    with pytest.raises(TucliError):
        coerce_value(schema.by_code["battery_percentage"], "500")
    with pytest.raises(TucliError):
        coerce_value(schema.by_code["suction"], "turbo")


def test_profile_selection():
    assert profile_for("sd", None).name == "vacuum"
    assert profile_for("dj", None).name == "lamp"
    assert profile_for("cwwsq", None).name == "feeder"
    assert profile_for("unknown", None).name == "generic"


def test_profile_selection_by_signature():
    # The mobile API reports no category in list or detail payloads,
    # so real devices are recognized by their schema codes.
    vacuum = {"switch_go", "command_trans", "switch_charge", "status"}
    lamp = {"switch_led", "bright_value", "work_mode"}
    feeder = {"manual_feed", "feed_state", "meal_plan"}
    assert profile_for(None, "YOUR_PRODUCT_ID", vacuum).name == "vacuum"
    assert profile_for(None, "YOUR_PRODUCT_ID", lamp).name == "lamp"
    assert profile_for(None, "YOUR_PRODUCT_ID", feeder).name == "feeder"
    assert profile_for(None, None, {"switch_1"}).name == "generic"
    assert inferred_category(vacuum) == "sd"
    assert inferred_category(lamp) == "dj"
    assert inferred_category(feeder) == "cwwsq"
    assert inferred_category({"switch_1"}) is None


def test_parse_real_payload_without_category():
    devices = parse_devices(
        [
            {
                "devId": "YOUR_DEV_ID",
                "name": "Vacuum",
                "productId": "YOUR_PRODUCT_ID",
                "cloudOnline": True,
            }
        ]
    )
    assert devices[0].category is None
    assert devices[0].product_id == "YOUR_PRODUCT_ID"
    detail_payload = detail()
    del detail_payload["category"]
    schema = parse_schema(detail_payload)
    assert schema.category is None
    profile = profile_for(schema.category, schema.product_id, schema.by_code)
    assert profile.name == "vacuum"


def test_vacuum_codecs():
    assert to_dp_base64(encode_room_clean([11])) == "qgAEFAEBCyE="
    assert encode_spot_clean(1.0, 2.0).startswith("aa000516")
    zone = encode_zone_clean([rect_points(0, 0, 1, 1)])
    assert zone.startswith("aa")
    assert "28" in zone[6:8]


def test_vacuum_clean_rooms_sequence():
    schema = parse_schema(detail())
    transport = FakeTransport()
    VacuumProfile().clean_rooms(schema, transport, [11])
    steps = transport.sequences[0]
    assert steps[0] == {"15": "qgAEFAEBCyE="}
    assert steps[1] == {"4": "select_room"}
    assert steps[2] == {"1": True}
    profile = VacuumProfile()
    profile.set_setting(schema, transport, "auto_boost", False)
    assert transport.writes[-1] == {"45": False}
    profile.set_light(schema, transport, False)
    assert transport.writes[-1] == {"145": True}
    profile.set_dust_collection_num(schema, transport, 2)
    assert transport.writes[-1] == {"37": 2}
    status = profile.status(schema, FakeTransport({"45": True, "145": False}))
    assert status["values"]["auto_boost"] is True
    assert status["values"]["light"] is True
    status = profile.status(schema, FakeTransport({"17": 5042, "28": 0}))
    assert status["values"]["edge_brush"] == 5042
    assert status["values"]["fault"] == 0
    profile.reset_consumable(schema, transport, "edge_brush")
    assert transport.writes[-1] == {"18": True}
    profile.drive(schema, transport, "stop")
    assert transport.writes[-1] == {"12": "stop"}
    profile.set_room_properties(
        schema,
        transport,
        [
            {
                "room_id": 1,
                "suction": "strong",
                "cistern": "middle",
                "y_mop": True,
                "clean_times": 1,
            },
            {
                "room_id": 2,
                "suction": "normal",
                "cistern": "low",
                "y_mop": True,
                "clean_times": 1,
            },
        ],
    )
    assert transport.writes[-1] == {"15": "qgAMIgIBAwIBAQICAQEBMw=="}
    report = FakeTransport({"15": "qgAMIwIBAwIBAQICAQEBNA=="})
    properties = profile.room_properties(schema, report)["rooms"]
    timer = "qgAlMf0DASAPAAAAAgEBAV8HKAUCBwsIBQACAQEAQQ8rAgIIAAICAqo="
    schedules = profile.schedules(schema, FakeTransport({"32": timer}))["schedules"]
    assert schedules[0]["days"] == ["sat"]
    assert schedules[0]["time"] == "15:00"
    assert schedules[1]["days"] == ["mon", "tue", "wed", "thu", "fri", "sun"]
    assert schedules[1]["room_ids"] == [2, 7, 11, 8, 5]
    assert schedules[1]["suction"] == "normal"
    assert schedules[1]["cistern"] == "low"
    assert schedules[2]["enabled"] is False
    profile.set_room_order(schema, transport, [5, 7, 2])
    # Frame: header, command 0x26, room count 3, ids 5, 7, 2,
    # checksum, base64 as sent on the command_trans point.
    assert transport.writes[-1] == {"15": "qgAFJgMFBwI3"}
    with pytest.raises(TucliError):
        profile.set_room_order(schema, transport, [5, 5])
    profile.set_schedules(schema, transport, schedules)
    # Same captured frame as the report above, with the write
    # command byte 0x30 in place of the report byte 0x31.
    written = transport.writes[-1]["32"]
    assert written == "qgAlMP0DASAPAAAAAgEBAV8HKAUCBwsIBQACAQEAQQ8rAgIIAAICAqo="
    assert properties[0]["suction"] == "strong"
    assert properties[1]["cistern"] == "low"


def test_lamp_and_feeder():
    schema = parse_schema(detail(category="dj"))
    transport = FakeTransport()
    lamp = LampProfile()
    lamp.set_power(schema, transport, True)
    assert transport.writes[-1] == {"20": True}
    lamp.set_brightness(schema, transport, 50)
    assert transport.writes[-1] == {"22": 505}
    lamp.set_color(schema, transport, "red")
    assert transport.writes[-1] == {"21": "colour", "24": "000003e803e8"}
    lamp.set_color(schema, transport, "#00ff00")
    assert transport.writes[-1] == {"21": "colour", "24": "007803e803e8"}
    lamp.set_color(schema, transport, "blue")
    assert transport.writes[-1] == {"21": "colour", "24": "00f003e803e8"}
    lamp.set_white(schema, transport)
    assert transport.writes[-1] == {"21": "white"}
    lamp.set_music_frame(schema, transport, 120, 1000, 500)
    assert transport.writes[-1] == {"21": "music", "27": "1007803e801f400000000"}
    with pytest.raises(TucliError):
        lamp.set_color(schema, transport, "chartreuse-ish")
    colour_transport = FakeTransport({"20": True, "21": "colour", "24": "007803e803e8"})
    status = lamp.status(schema, colour_transport)
    assert status["values"]["colour"] == {
        "hue": 120,
        "saturation": 1000,
        "value": 1000,
    }
    assert status["values"]["brightness"] == 1000
    lamp.set_brightness(schema, colour_transport, 30)
    assert colour_transport.writes[-1] == {"21": "colour", "24": "007803e8012c"}
    lamp.set_scene(schema, transport, ["red", "blue"])
    assert transport.writes[-1] == {
        "21": "scene",
        "25": "001e1e02000003e803e8000000001e1e0200f003e803e800000000",
    }
    with pytest.raises(TucliError):
        lamp.set_scene(schema, transport, ["red"], transition="spin")
    lamp.set_timer(schema, transport, 30)
    assert transport.writes[-1] == {"26": 1800}
    scene_transport = FakeTransport(
        {"21": "scene", "25": "001e1e02000003e803e800000000", "26": 600}
    )
    status = lamp.status(schema, scene_transport)
    assert status["values"]["scene"]["units"][0]["hue"] == 0
    assert status["values"]["countdown"] == 600
    lamp.set_do_not_disturb(schema, transport, True)
    assert transport.writes[-1] == {"34": True}
    lamp.set_power_memory(schema, transport, "restore")
    assert transport.writes[-1] == {"33": "AAEAAAPoA+gD6AH0"}
    power_transport = FakeTransport({"33": "AAEAAAPoA+gDNAII", "34": True})
    status = lamp.status(schema, power_transport)
    assert status["values"]["power_memory"]["mode"] == "restore"
    assert status["values"]["power_memory"]["brightness"] == 820
    assert status["values"]["do_not_disturb"] is True
    lamp.set_sleep_wake(schema, transport, "sleep", "23:00", minutes=30)
    sleep_frame = transport.writes[-1]["31"]
    status = lamp.status(schema, FakeTransport({"31": sleep_frame, "32": "AAA="}))
    assert status["values"]["sleep"]["nodes"][0]["time"] == "23:00"
    assert status["values"]["wakeup"] == {"nodes": []}
    lamp.set_sleep_wake(schema, transport, "sleep", None)
    assert transport.writes[-1] == {"31": "AAA="}
    rhythm = "AAEAfwQBBh4AAAAAFBkBCh4AAAAAZGQBFAkAAAAAJR4BFisAAAAABQA="
    rhythm_transport = FakeTransport({"30": rhythm})
    status = lamp.status(schema, rhythm_transport)
    assert status["values"]["rhythm"]["enabled"] is True
    assert status["values"]["rhythm"]["nodes"][0]["time"] == "06:30"
    lamp.set_rhythm(schema, rhythm_transport, False)
    assert rhythm_transport.writes[-1] == {
        "30": "AAAAfwQBBh4AAAAAFBkBCh4AAAAAZGQBFAkAAAAAJR4BFisAAAAABQA="
    }
    feeder_schema = parse_schema(detail(category="cwwsq"))
    feeder = FeederProfile()
    feeder.feed(feeder_schema, transport, 2)
    assert transport.writes[-1] == {"3": 2}
    with pytest.raises(TucliError):
        feeder.feed(feeder_schema, transport, 99)
    feeder.set_meal_plan(feeder_schema, transport, [(6, 0, 3), (22, 0, 3)])
    assert transport.writes[-1] == {"1": "fwYAAwF/FgADAQ=="}
    plan_transport = FakeTransport({"1": "fwYAAwF/FgADAQ=="})
    status = feeder.status(feeder_schema, plan_transport)
    assert status["values"]["meal_plan"][0] == {
        "time": "06:00",
        "portions": 3,
        "enabled": True,
    }


def test_cloud_transport_normalizes():
    class FakeClient:
        def dp_get(self, dev_id, gw_id=""):
            return {"dps": {"1": True}}

        def dp_publish(self, dev_id, dps, gw_id=""):
            return {"sent": dps}

    transport = CloudTransport(
        FakeClient(),  # ty: ignore[invalid-argument-type]
        "YOUR_DEV_ID",
    )
    assert transport.get_dps() == {"1": True}
    assert transport.set_dps({"1": False}) == {"sent": {"1": False}}


def test_local_transport_with_fake_device():
    class FakeDevice:
        port = 6668

        def status(self):
            return {"dps": {"1": True, "8": 90}}

        def set_multiple_values(self, data, nowait=False):
            return {"dps": {str(k): v for k, v in data.items()}}

    schema = parse_schema(detail())
    transport = LocalTransport(
        schema.device_id,
        "YOUR_LOCAL_KEY",
        "192.168.XX.YY",
        device=FakeDevice(),
    )
    assert transport.get_dps() == {"1": True, "8": 90}
    assert transport.set_dps({"1": False}) == {"dps": {"1": False}}
    with pytest.raises(TucliError):
        LocalTransport("YOUR_DEV_ID", "", "192.168.XX.YY", device=FakeDevice())


def test_decode_map_rooms_empty():
    assert decode_map_rooms(b"") == []
    assert decode_map_rooms(b"<html>") == []


def test_decode_map_rooms_header_offsets():
    # Version 2 header (24 bytes): version, map id, stable flag,
    # width, height, origin, resolution, charge position, then the
    # uncompressed and compressed body sizes. Width and height sit
    # right after the stable flag, not two bytes later.
    import lz4.block

    pixels = bytes(4)  # 2x2 grid
    room = bytearray(47)
    room[1] = 7  # room id, big-endian
    name = b"Sala"
    room[26] = len(name)
    room[27 : 27 + len(name)] = name
    plain = pixels + bytes([0, 1]) + bytes(room)
    compressed = lz4.block.compress(plain, store_size=False)
    header = bytes([2]) + bytes(3) + bytes([0, 2, 0, 2]) + bytes(10)
    header += len(plain).to_bytes(4, "big") + len(compressed).to_bytes(2, "big")
    assert decode_map_rooms(header + compressed) == [{"room_id": 7, "name": "Sala"}]


def detail(category="sd", dps=None):
    return {
        "devId": "YOUR_DEV_ID",
        "name": "Vacuum",
        "productId": "YOUR_PRODUCT_ID",
        "category": category,
        "isOnline": True,
        "localKey": "YOUR_LOCAL_KEY",
        "ip": "192.168.XX.YY",
        "pv": "3.5",
        "dps": dps or {"1": False, "5": "charge_done", "8": 100},
        "schema": [
            {"id": 1, "code": "switch_go", "mode": "rw", "type": "bool"},
            {"id": 2, "code": "pause", "mode": "rw", "type": "bool"},
            {"id": 3, "code": "switch_charge", "mode": "rw", "type": "bool"},
            {
                "id": 4,
                "code": "mode",
                "mode": "rw",
                "type": "enum",
                "property": {"range": ["smart", "select_room", "zone", "pose"]},
            },
            {
                "id": 5,
                "code": "status",
                "mode": "ro",
                "type": "enum",
                "property": {"range": ["charge_done", "cleaning"]},
            },
            {
                "id": 8,
                "code": "battery_percentage",
                "mode": "ro",
                "type": "value",
                "property": {"min": 0, "max": 100},
            },
            {
                "id": 9,
                "code": "suction",
                "mode": "rw",
                "type": "enum",
                "property": {"range": ["closed", "gentle", "normal", "strong"]},
            },
            {"id": 11, "code": "seek", "mode": "rw", "type": "bool"},
            {"id": 15, "code": "command_trans", "mode": "rw", "type": "raw"},
            {"id": 32, "code": "device_timer", "mode": "rw", "type": "raw"},
            {"id": 12, "code": "direction_control", "mode": "rw", "type": "enum"},
            {"id": 17, "code": "edge_brush_life", "mode": "rw", "type": "value"},
            {"id": 18, "code": "edge_brush_life_reset", "mode": "rw", "type": "bool"},
            {"id": 28, "code": "fault", "mode": "rw", "type": "value"},
            {"id": 25, "code": "do_not_disturb", "mode": "rw", "type": "bool"},
            {"id": 27, "code": "break_clean", "mode": "rw", "type": "bool"},
            {"id": 37, "code": "dust_collection_num", "mode": "rw", "type": "value"},
            {"id": 38, "code": "dust_collection_switch", "mode": "rw", "type": "bool"},
            {"id": 39, "code": "customize_mode_switch", "mode": "rw", "type": "bool"},
            {"id": 45, "code": "auto_boost", "mode": "rw", "type": "bool"},
            {"id": 48, "code": "y_mop", "mode": "rw", "type": "bool"},
            {"id": 145, "code": "turn_off_robot_light", "mode": "rw", "type": "bool"},
            {"id": 20, "code": "switch_led", "mode": "rw", "type": "bool"},
            {
                "id": 21,
                "code": "work_mode",
                "mode": "rw",
                "type": "enum",
                "property": {"range": ["white", "colour", "scene", "music"]},
            },
            {"id": 24, "code": "colour_data", "mode": "rw", "type": "string"},
            {"id": 27, "code": "music_data", "mode": "wr", "type": "string"},
            {"id": 30, "code": "rhythm_mode", "mode": "rw", "type": "raw"},
            {"id": 31, "code": "sleep_mode", "mode": "rw", "type": "raw"},
            {"id": 32, "code": "wakeup_mode", "mode": "rw", "type": "raw"},
            {"id": 25, "code": "scene_data", "mode": "rw", "type": "string"},
            {"id": 26, "code": "countdown", "mode": "rw", "type": "value"},
            {"id": 33, "code": "power_memory", "mode": "rw", "type": "raw"},
            {"id": 34, "code": "do_not_disturb", "mode": "rw", "type": "bool"},
            {
                "id": 22,
                "code": "bright_value_v2",
                "mode": "rw",
                "type": "value",
                "property": {"min": 10, "max": 1000},
            },
            {"id": 1, "code": "meal_plan", "mode": "rw", "type": "raw"},
            {"id": 9, "code": "factory_reset", "mode": "rw", "type": "bool"},
            {
                "id": 3,
                "code": "manual_feed",
                "mode": "rw",
                "type": "value",
                "property": {"min": 1, "max": 40},
            },
        ],
    }


class FakeTransport:
    def __init__(self, dps=None):
        self.dps = dps or {}
        self.writes = []
        self.sequences = []

    def get_dps(self):
        return dict(self.dps)

    def set_dps(self, dps, *, nowait=False):
        self.writes.append(dps)
        return {"ok": True}

    def set_sequence(self, steps, *, delay=0.4):
        self.sequences.append(steps)
        return {"ok": True}
