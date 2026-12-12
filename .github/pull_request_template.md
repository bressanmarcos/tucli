## What this changes

## Checklist

- [ ] Conventional Commit messages (`feat:`, `fix:`, `docs:`, ...)
- [ ] `uv run ruff check .` and `uv run ruff format --check .` pass
- [ ] `uv run ty check` passes
- [ ] `uv run pytest` passes
- [ ] No credentials, real device IDs, or real IPs anywhere (fixtures
      use placeholders: `YOUR_DEV_ID`, `192.168.XX.YY`, `YOUR_LOCAL_KEY`)
- [ ] New device profiles live flat in `src/tucli/devices/` with tests
