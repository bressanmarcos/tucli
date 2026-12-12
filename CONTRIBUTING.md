# Contributing to tucli

Thanks for helping! Device support grows from people contributing the
devices they own, so contributions of new device profiles are especially
welcome.

## Ground rules

- **Never commit credentials or real identifiers.** No app keys/secrets,
  bitmap keys, local keys, session tokens, real device IDs, or real IPs,
  in code, tests, fixtures, docs, issues, or commit messages. Use obvious
  placeholders: `YOUR_DEV_ID`, `192.168.XX.YY`, `YOUR_LOCAL_KEY`.
- Destructive device operations (e.g. vacuum map reset) must require
  explicit user intent in the CLI (confirmation or a clearly named flag).

## Adding a device

Device profiles live flat in `src/tucli/devices/`: there is no
contrib/core hierarchy; every device sits at the same level. A profile:

1. Declares the `category` and/or `product_ids` it handles; the client
   picks it automatically. Unknown devices fall back to generic
   schema-driven DPS access.
2. Declares its DPS mapping and any proprietary codecs once. Execution
   goes through a transport (mobile API, or local LAN via the `[local]`
   extra): keep mapping separate from transport.
3. Ships with tests using sanitized fixtures only. No live account in CI.

## Development

```bash
uv sync              # venv + dev group (pytest, ruff, ty)
uv run ruff check .
uv run ruff format .
uv run ty check
uv run pytest
```

All four must pass before committing.

## Conventions

- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `chore:`, `docs:`, `test:`, `refactor:`, `ci:`),
  small: one coherent step per commit. Releases are
  automated from these messages, so the type matters.
- **Docstrings:** Google style (`Args:`, `Returns:`, `Raises:`).
- **Typing:** annotate public APIs; `from __future__ import annotations`
  at the top of modules; typing-only imports under `if TYPE_CHECKING:`.
  Type tooling (`ty`) is dev-only: never a runtime dependency.
- **Language:** code, docs, CLI text, and commit messages in English.
- **Consistency first:** match existing style before introducing new
  patterns.

See [AGENTS.md](AGENTS.md) for the full project conventions (they apply
to humans too).

## Releases

Versioning is automated by python-semantic-release from Conventional
Commits on `main`. Never bump `version`/`__version__` or edit
`CHANGELOG.md` by hand.
