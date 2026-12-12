# tucli: Tuya/Smart Life CLI

[![CI](https://github.com/bressanmarcos/tucli/actions/workflows/ci.yml/badge.svg)](https://github.com/bressanmarcos/tucli/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/tucli)](https://pypi.org/project/tucli/)
[![Python](https://img.shields.io/pypi/pyversions/tucli)](https://pypi.org/project/tucli/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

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
# or: pip install tucli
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

## Releases

Releases are automated with
[python-semantic-release](https://python-semantic-release.readthedocs.io/)
from Conventional Commits on `main`: `feat:` bumps minor, `fix:` bumps
patch, and a `BREAKING CHANGE:` footer bumps major. The release workflow
runs the full CI matrix first, then stamps the version
(`pyproject.toml` + `src/tucli/__init__.py`), updates `CHANGELOG.md`,
tags, creates a GitHub Release with the built distributions, and
publishes to PyPI via
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (OIDC,
no PyPI token is stored in this repository).

One-time setup before the first release (maintainer only):

1. Create the GitHub repository and push `main`.
2. On PyPI, add a Trusted Publisher for project `tucli` (or a pending
   publisher if the project does not exist yet) with owner
   `bressanmarcos`, repository `tucli`, workflow `release.yml`, and
   environment `pypi`.
3. Optionally protect the `pypi` environment in the GitHub repository
   settings.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Device profiles live side by
side in `src/tucli/devices/`: there is no contrib/core hierarchy.

## License

MIT

## Credits

- [TinyTuya](https://github.com/jasonacox/tinytuya): local LAN transport.
