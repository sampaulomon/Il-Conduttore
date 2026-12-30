# Il-Conduttore

Principal-independent research harness. It defines immutable control-plane contracts,
execution-plane adapters, principal-scoped data boundaries, migration adapters, release
policy, capability tracking, and research/evaluation contracts for multiple principals.

## Layout

```
src/il_conduttore/   core contracts and registries (stdlib only)
tests/               pytest suite mirroring the package
principals/          principal manifests (one directory per principal)
docs/                architecture, threat model, compatibility, baseline, migration
docs/research/       harness platform research notes
```

## Commands

- `uv run pytest -q` — unit and architecture checks.
- `uv run ruff check src tests` — static checks.

## Boundaries

- `src/il_conduttore/` contains no principal-specific domain logic.
- Principal implementations live in their own repositories; migration and baseline adapters
  in `src/il_conduttore/migration.py` and `src/il_conduttore/baseline.py` are scoped to
  their principal manifests.
- Control contracts are immutable JSON records with content addresses; principal data is
  stored in principal-scoped subtrees and published only through explicit releases.

Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before changing contracts or adding a
principal.
