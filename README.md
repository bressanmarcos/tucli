# tucli: Tuya/Smart Life CLI

Unofficial CLI and Python library for the Tuya mobile API (ThingClips),
built for **Smart Life** first and compatible with other Tuya white-label
apps (Tuya Smart, KaBuM Smart, Positivo Casa Inteligente, and others) by
swapping app credentials.

> **Disclaimer:** this project is not affiliated with, endorsed by, or
> supported by Tuya, Smart Life, or any white-label brand. It talks to the
> same mobile API the official apps use, with your own account, at your own
> risk.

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

`tucli` ships with **no app credentials**. Each white-label app has its
own app key/secret pair compiled into its APK; you provide the ones for
the app your account belongs to (Smart Life by default) through a `.env`
file. Copy the example and fill it in:

```bash
cp .env.example .env
```

`tucli setup` extracts them into `.env`. Never commit your `.env`: it is
gitignored by default.

## Development

```bash
uv sync            # create venv with dev tools (pytest, ruff, ty)
uv run ruff check .
uv run ruff format .
uv run ty check
uv run pytest
```

## Contributing

Device profiles live side by side in `src/tucli/devices/`: there is no
contrib/core hierarchy. A new device is one new module plus tests with
sanitized fixtures. Never include real keys, device IDs, or IPs in code,
tests, or examples; use obvious placeholders (`YOUR_DEV_ID`,
`192.168.XX.YY`, `YOUR_LOCAL_KEY`).

## License

MIT

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
