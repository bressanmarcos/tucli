# AGENTS.md

Guidance for AI agents (and humans) working on `tucli`.

## Project

Unofficial CLI + library for the Tuya mobile API (ThingClips), Smart Life
first, other white-label apps via swapped credentials. Python 3.11+,
Click for the CLI, uv for project management.

## Hard rules

- **No credentials in the repo.** No app keys/secrets, bitmap keys,
  certificates, local keys, session tokens, real device IDs, or real IPs,
  in code, tests, fixtures, docs, or commit messages. Use placeholders:
  `YOUR_DEV_ID`, `192.168.XX.YY`, `YOUR_LOCAL_KEY`.
- `.env` holds user credentials and is gitignored; `.env.example` stays
  empty-valued.
- Destructive device operations (e.g. vacuum map reset) require explicit
  user intent in the CLI UX (confirmation or a clearly named flag).

## Conventions

- **Commits:** Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`,
  `test:`, `refactor:`, `ci:`), small: one coherent step
  per commit, never a giant mixed commit.
- **Order:** stepdown rule in every file: public API and main flow
  at the top, helpers and low-level details below, in call order.
  In classes, public methods come before private ones.
- **Docstrings:** Google style (`Args:`, `Returns:`, `Raises:`).
- **Typing:** annotate public APIs; `from __future__ import annotations`
  at the top of modules; imports used only for typing go under
  `if TYPE_CHECKING:`. Type tooling (`ty`) is dev-only: never add it (or
  any type-only package) to runtime dependencies.
- **Devices:** profiles live flat in `src/tucli/devices/`, no contrib/core
  hierarchy. A profile declares the `category`/`product_ids` it handles;
  the client picks it automatically. Unknown devices fall back to generic
  schema-driven DPS access.
- **Transports:** device profiles declare DPS/codecs once; execution goes
  through a transport (mobile API, or local LAN via the `[local]` extra /
  TinyTuya). Keep mapping separate from transport.
- **Language:** code, docs, CLI text, and commit messages in English.
- **Consistency first:** match existing style before introducing new
  patterns; prefer the boring, standard-library-shaped solution.

## Toolchain

```bash
uv sync              # venv + dev group (pytest, ruff, ty)
uv run ruff check .  # lint
uv run ruff format . # format
uv run ty check      # type check
uv run pytest        # tests (fixtures only; no live account in CI)
```

All four must pass before committing.

## Releases

- Versioning is automated by python-semantic-release from Conventional
  Commits on `main`: never bump `version`/`__version__` or edit
  `CHANGELOG.md` by hand.
- `.github/workflows/release.yml` gates on the reusable CI workflow,
  then tags, creates the GitHub Release, and publishes to PyPI via
  Trusted Publishing (OIDC, environment `pypi`). Never add a PyPI token
  or any other publishing secret to the repo or workflows.

## Layout

```
src/tucli/
  cli.py        # Click entry point, global options
  devices/      # device profiles, flat, auto-registered
tests/          # pytest, sanitized fixtures
```
