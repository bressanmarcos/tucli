# AGENTS.md

Guidance for agents working on `tucli`.

## Project

Unofficial CLI + library for the Tuya mobile API (ThingClips), Smart Life
first, other white-label apps via swapped credentials. Python 3.11+,
Click for the CLI, uv for project management.

## Hard rules

- Credentials and real device identifiers stay out of the repo. Fixtures
  use placeholders.
- `.env` holds user credentials and is gitignored; `.env.example` stays
  empty-valued.
- Destructive device operations (e.g. vacuum map reset) require explicit
  user intent in the CLI UX (confirmation or a clearly named flag).

## Conventions

- **Commits:** Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`,
  `test:`, `refactor:`, `ci:`), small and coherent.
- **Order:** stepdown rule in every file: public API and main flow
  at the top, helpers and low-level details below, in call order.
  In classes, public methods come before private ones.
- **Docstrings and typing:** Google style docstrings, typed public APIs,
  following the patterns already in the code.
- **Devices:** profiles live in `src/tucli/devices/`, with the device
  schema beside them and each command group in a `<name>_cli.py` next to
  its profile. A profile declares the `category`/`product_ids` it
  handles; the client picks it automatically. Unknown devices fall back
  to generic schema-driven DPS access.
- **Transports:** device profiles declare DPS/codecs once; execution goes
  through a transport (mobile API, or local LAN via the `[local]` extra /
  TinyTuya). Keep mapping separate from transport.
- **Language:** code, docs, CLI text, and commit messages in English.

## Toolchain

```bash
uv sync              # venv + dev group (pytest, ruff, ty)
uv run ruff check .  # lint
uv run ruff format . # format
uv run ty check      # type check
uv run pytest        # tests
```

All four must pass before committing.

## Releases

- Versioning is automated by python-semantic-release from Conventional
  Commits on `main`; it maintains the version and `CHANGELOG.md`.
- `.github/workflows/release.yml` gates on the reusable CI workflow,
  then tags, creates the GitHub Release, and publishes to PyPI via
  Trusted Publishing (OIDC, environment `pypi`).

## Layout

```
src/tucli/
  cli.py        # Click entry point, global options, generic commands
  cli_context.py  # CLIContext: global options and device plumbing
  devices/      # schema, device profiles and their command groups
tests/          # pytest
```
