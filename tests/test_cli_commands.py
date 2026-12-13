"""CLI tests with a fake client, no network."""

import json

import pytest
from click.testing import CliRunner

from tucli import cli_context as context_module
from tucli.cli import cli


def test_devices_and_homes(runner):
    result = runner.invoke(cli, ["devices"])
    assert result.exit_code == 0, result.output
    assert "Vacuum" in result.output
    assert "[sd]" in result.output
    assert "[dj]" in result.output
    result = runner.invoke(cli, ["--json", "homes"])
    assert json.loads(result.output)[0]["name"] == "Home"


def test_use_and_status(runner):
    result = runner.invoke(cli, ["use", "vacuum"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["--json", "vacuum", "status"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["values"]["battery"] == 100


def test_dps_get_set(runner):
    result = runner.invoke(cli, ["dps", "get", "battery_percentage", "Vacuum"])
    assert "100" in result.output
    result = runner.invoke(cli, ["dps", "set", "switch_led", "off", "Lamp"])
    assert result.exit_code == 0, result.output
    assert FakeClient.published[-1] == ("YOUR_LAMP_ID", {"20": False})
    result = runner.invoke(cli, ["dps", "set", "status", "x", "Vacuum"])
    assert result.exit_code != 0


def test_lamp_on_and_vacuum_clean_rooms(runner):
    result = runner.invoke(cli, ["lamp", "on", "Lamp"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["vacuum", "clean", "--rooms", "11", "Vacuum"])
    assert result.exit_code == 0, result.output
    published = [dps for _, dps in FakeClient.published]
    assert {"15": "qgAEFAEBCyE="} in published
    assert {"4": "select_room"} in published
    assert {"1": True} in published


def test_lamp_color_and_white(runner):
    result = runner.invoke(cli, ["lamp", "color", "#ff8800", "Lamp"])
    assert result.exit_code == 0, result.output
    assert FakeClient.published[-1] == (
        "YOUR_LAMP_ID",
        {"21": "colour", "24": "002003e803e8"},
    )
    result = runner.invoke(cli, ["lamp", "white", "Lamp"])
    assert result.exit_code == 0, result.output
    assert FakeClient.published[-1] == ("YOUR_LAMP_ID", {"21": "white"})
    result = runner.invoke(cli, ["lamp", "color", "nope", "Lamp"])
    assert result.exit_code != 0
    assert "unknown color" in result.output
    result = runner.invoke(cli, ["lamp", "scene", "red", "blue", "--query", "Lamp"])
    assert result.exit_code == 0, result.output
    assert FakeClient.published[-1] == (
        "YOUR_LAMP_ID",
        {
            "21": "scene",
            "25": "001e1e02000003e803e8000000001e1e0200f003e803e800000000",
        },
    )
    result = runner.invoke(cli, ["lamp", "timer", "15", "Lamp"])
    assert result.exit_code == 0, result.output
    assert FakeClient.published[-1] == ("YOUR_LAMP_ID", {"26": 900})


def test_wrong_profile_device(runner):
    result = runner.invoke(cli, ["lamp", "on", "Vacuum"])
    assert result.exit_code != 0
    assert "vacuum device" in result.output


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "tucli"
    config.mkdir()
    (config / "smartlife.env").write_text(
        "TUCLI_APP_PACKAGE=com.example.app\n"
        "TUCLI_APP_KEY=YOUR_APP_KEY\n"
        "TUCLI_APP_SECRET=YOUR_APP_SECRET\n"
        "TUCLI_CERT_SHA256=" + "aa" * 32 + "\n"
        "TUCLI_BMP_KEY=" + "11" * 32 + "\n"
    )
    state = config / "smartlife"
    state.mkdir()
    (state / "session.json").write_text(json.dumps({"sid": "sid", "ecode": "ecode"}))
    FakeClient.published = []
    monkeypatch.setattr(context_module, "TuyaClient", FakeClient)
    return CliRunner()


class FakeClient:
    published = []

    def __init__(self, profile):
        self.profile = profile

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def load_session(self, session):
        pass

    def homes(self):
        return [{"gid": 1, "name": "Home"}]

    def devices(self, gid):
        return [
            {
                "devId": "YOUR_DEV_ID",
                "name": "Vacuum",
                "productId": "YOUR_PRODUCT_ID",
                "cloudOnline": True,
            },
            {
                "devId": "YOUR_LAMP_ID",
                "name": "Lamp",
                "productId": "YOUR_PRODUCT_ID",
                "cloudOnline": True,
            },
        ]

    def device_get(self, dev_id):
        vacuum = dev_id == "YOUR_DEV_ID"
        schema = (
            [
                {"id": 1, "code": "switch_go", "mode": "rw", "type": "bool"},
                {"id": 3, "code": "switch_charge", "mode": "rw", "type": "bool"},
                {
                    "id": 4,
                    "code": "mode",
                    "mode": "rw",
                    "type": "enum",
                    "property": {"range": ["smart", "select_room"]},
                },
                {
                    "id": 5,
                    "code": "status",
                    "mode": "ro",
                    "type": "enum",
                    "property": {"range": ["charge_done"]},
                },
                {
                    "id": 8,
                    "code": "battery_percentage",
                    "mode": "ro",
                    "type": "value",
                    "property": {"min": 0, "max": 100},
                },
                {"id": 15, "code": "command_trans", "mode": "rw", "type": "raw"},
            ]
            if vacuum
            else [
                {"id": 20, "code": "switch_led", "mode": "rw", "type": "bool"},
                {
                    "id": 21,
                    "code": "work_mode",
                    "mode": "rw",
                    "type": "enum",
                    "property": {"range": ["white", "colour"]},
                },
                {"id": 24, "code": "colour_data", "mode": "rw", "type": "string"},
                {"id": 25, "code": "scene_data", "mode": "rw", "type": "string"},
                {"id": 26, "code": "countdown", "mode": "rw", "type": "value"},
                {
                    "id": 22,
                    "code": "bright_value",
                    "mode": "rw",
                    "type": "value",
                    "property": {"min": 10, "max": 1000},
                },
            ]
        )
        return {
            "devId": dev_id,
            "name": "Vacuum" if vacuum else "Lamp",
            "productId": "YOUR_PRODUCT_ID",
            "isOnline": True,
            "localKey": "YOUR_LOCAL_KEY",
            "ip": "192.168.XX.YY",
            "pv": "3.5",
            "dps": {"1": False, "5": "charge_done", "8": 100, "20": True},
            "schema": schema,
        }

    def dp_get(self, dev_id, gw_id=""):
        return {"dps": {"1": False, "5": "charge_done", "8": 100, "20": True}}

    def dp_publish(self, dev_id, dps, gw_id=""):
        FakeClient.published.append((dev_id, dps))
        return {"ok": True}
