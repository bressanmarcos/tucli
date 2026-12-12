# tucli: Tuya/Smart Life CLI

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

Device profiles are welcome in `src/tucli/devices/`.

## License

MIT

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
