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
```

## Usage

```bash
tucli setup                  # extract app credentials into .env
tucli login
tucli devices
tucli vacuum clean --rooms "Living room"
tucli --local lamp on
```

Global options: `--profile` selects the app profile, `--local` talks to
devices over the LAN instead of the cloud, and `--json` prints
machine-readable output.

## Setup and credentials

`tucli` ships with no app credentials: each white-label app has its
own key/secret pair in its APK. `tucli setup` extracts them into a
`.env` file; or copy `.env.example` to `.env` and fill it in yourself.
Never commit `.env`.

## Development

```bash
uv sync
uv run ruff check . && uv run ruff format .
uv run ty check && uv run pytest
```

## Contributing

Device profiles are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
Never paste real credentials, device IDs, or IPs in issues.

## License

[MIT](LICENSE)

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
- [eisbaw/babymonitor-client](https://github.com/eisbaw/babymonitor-client): bitmap key decoder, adapted from its MIT-licensed implementation.
