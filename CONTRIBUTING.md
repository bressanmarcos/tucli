# Contributing to tucli

Thanks for helping! Device support grows from people contributing the
devices they own, so new device profiles are especially welcome.

## Adding a device

Device profiles live in `src/tucli/devices/`. A profile declares the
`category` and/or `product_ids` it handles, and the client picks it
automatically. Unknown devices fall back to generic schema-driven DPS
access.

The mobile API reports no category, so a profile also declares a
`signature`: groups of DPS codes, where a device matches when every
group has a code in its schema. `aliases` map friendly names to the
codes a device may use, in order of preference. The lamp profile,
trimmed down:

```python
# src/tucli/devices/lamp.py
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
    aliases = {
        "switch": ("switch_led", "switch", "switch_1"),
        "brightness": ("bright_value_v2", "bright_value"),
    }

    def set_power(self, schema, transport, on):
        """Turn the lamp on or off."""
        return self.publish(schema, transport, {"switch": on})
```

Register the profile in `PROFILES` in `src/tucli/devices/__init__.py`,
put its commands in `src/tucli/devices/<name>_cli.py` following the
existing device groups, and register the group in `src/tucli/cli.py`.
Keep the DPS mapping and any proprietary codecs in the profile, and
execution in the transport (mobile API, or local LAN via
the `[local]` extra). Destructive operations, such as resetting a
vacuum map, ask for confirmation in the CLI.

Tests drive a profile through a fake transport and assert on the DPS
ids it writes, with placeholders in fixtures:

```python
def test_lamp_set_power():
    schema = parse_schema(
        {
            "devId": "YOUR_DEV_ID",
            "schema": [{"id": 20, "code": "switch_led", "mode": "rw"}],
        }
    )
    transport = FakeTransport()
    LampProfile().set_power(schema, transport, True)
    assert transport.writes[-1] == {"20": True}
    assert profile_for(None, None, {"switch_led", "bright_value"}).name == "lamp"
```

## Development

```bash
uv sync
uv run ruff check .
uv run ruff format .
uv run ty check
uv run pytest
```

## Commits and releases

Commits follow [Conventional Commits](https://www.conventionalcommits.org/)
(`feat:`, `fix:`, `docs:`, ...). Releases are automated from these
messages with python-semantic-release, which also maintains the version
and `CHANGELOG.md`.
