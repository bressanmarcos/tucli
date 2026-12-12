# tucli: Tuya/Smart Life CLI

[![CI](https://github.com/bressanmarcos/tucli/actions/workflows/ci.yml/badge.svg)](https://github.com/bressanmarcos/tucli/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tucli)](https://pypi.org/project/tucli/)
[![Python](https://img.shields.io/pypi/pyversions/tucli)](https://pypi.org/project/tucli/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Unofficial CLI and Python library for the Tuya mobile API (ThingClips),
built for **Smart Life** first and compatible with other Tuya white-label
apps (Tuya Smart, KaBuM Smart, Positivo Casa Inteligente, and others) by
swapping app credentials.

> Not affiliated with Tuya, Smart Life, or any white-label brand. It
> talks to the same mobile API the official apps use, with your own
> account, at your own risk.

## Installation

```bash
uv tool install tucli
uv tool install "tucli[local]" # with local LAN transport
# or: pip install tucli
```

From a checkout:

```bash
uv sync
uv run tucli --help
```

## Setup and credentials

Each white-label app has its own app key/secret pair compiled into
its APK. Provide the ones for the app your account belongs to (Smart
Life by default) through a `.env` file. Copy the example and fill it
in:

```bash
cp .env.example .env
```

`tucli setup` extracts them into `.env`.

## Contributing

Device profiles are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
