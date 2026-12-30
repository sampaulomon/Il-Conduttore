# AGENTS.md — working in Il-Conduttore

Il-Conduttore is a principal-independent research harness. It owns the harness contracts,
architecture, principals, migration adapters, research notes, and harness tests. Principal
implementations live in their own repositories and are registered through manifests under
`principals/`.

## Commands

- `uv run pytest -q` — unit and architecture checks.
- `uv run ruff check src tests` — static checks.

## Layout and boundaries

- `src/il_conduttore/` — control-plane contracts and registries; no principal-specific
  domain logic.
- `principals/` — principal manifests, ontologies and policies.
- `docs/` — architecture, threat model, compatibility, baseline, migration, vertical slice.
- `docs/research/` — harness platform research notes, indexed in
  `docs/research/README.md`.
- `src/il_conduttore/migration.py` and `src/il_conduttore/baseline.py` contain adapters
  scoped to principal manifests.

Harness platform research lives in `docs/research/`; principal projects keep their own
research and training pipelines.
