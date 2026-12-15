<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/logo-light.svg">
  <img alt="tucli: Tuya / Smart Life CLI" src="docs/assets/logo-dark.svg" width="420">
</picture>

**Control your Tuya / Smart Life devices from the terminal: cloud or fully local.**

[![CI](https://img.shields.io/github/actions/workflow/status/bressanmarcos/tucli/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/bressanmarcos/tucli/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tucli?style=flat-square)](https://pypi.org/project/tucli/)
[![Python](https://img.shields.io/pypi/pyversions/tucli?style=flat-square)](https://pypi.org/project/tucli/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json&style=flat-square)](https://github.com/astral-sh/ruff)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json&style=flat-square)](https://github.com/astral-sh/uv)

[PyPI](https://pypi.org/project/tucli/) · [Contributing](CONTRIBUTING.md) · [Issues](https://github.com/bressanmarcos/tucli/issues)

</div>

Unofficial CLI and Python library for the Tuya mobile API (ThingClips).
Not affiliated with Tuya or any white-label brand; uses your own
account, at your own risk.

## Installation

```bash
uv tool install tucli            # or: pip install tucli
uv tool install "tucli[local]"   # with local LAN transport
uv tool install "tucli[music]"   # with lamp music sync
```

## Usage

```bash
tucli setup smartlife.apk    # extract app credentials into .env
tucli login
tucli homes
tucli devices
tucli use "Living room lamp"
tucli lamp on
tucli lamp brightness 60
tucli lamp color "#ff8800"
tucli lamp white
tucli --local lamp music         # sync to the microphone until Ctrl+C
tucli --local lamp music --source monitor  # sync to what the computer is playing
tucli lamp scene red blue purple
tucli lamp timer 30
tucli lamp do-not-disturb on
tucli lamp power-memory restore
tucli vacuum auto-boost on
tucli vacuum collect-dust
tucli vacuum rooms
tucli vacuum set-room-properties "1:strong/middle,2:normal/low"
tucli vacuum room-properties
tucli vacuum schedules
tucli vacuum clean --rooms "Living room,Kitchen"
tucli feeder feed --portions 2
tucli dps list
tucli dps set switch_led on
tucli --local lamp off
```

Devices are picked by name (exact or partial) or id, and `tucli use`
saves a default. Global options: `--profile` selects the app profile,
`--local` talks to devices over the LAN instead of the cloud (with
`--host`/`--port` overrides for isolated networks), `--home` restricts
lookup to one home, and `--json` prints machine-readable output.

## Setup and credentials

Each white-label app has its own key/secret pair in its APK.
`tucli setup <app.apk>` extracts them into
`~/.config/tucli/<profile>.env`; or copy `.env.example` to `.env` and
fill it in yourself. Sessions and the selected device live in
`~/.config/tucli/<profile>/`.

## Contributing

Device profiles are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
- [eisbaw/babymonitor-client](https://github.com/eisbaw/babymonitor-client): bitmap key decoder, adapted from its MIT-licensed implementation.
