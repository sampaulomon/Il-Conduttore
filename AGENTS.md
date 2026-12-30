# AGENTS.md — working in Il-Conduttore

Il-Conduttore is the principal-independent research harness extracted from Il-Divino.
It owns the harness contracts, architecture, principals, migration adapters, research
notes, and harness tests. Il-Divino is its first principal and lives in the sibling
repository `../Il-Divino`.

## Commands

- `uv run pytest -q` — unit and architecture checks.
- `uv run ruff check src tests` — static checks.

## Layout and boundaries

- `src/il_conduttore/` — control-plane contracts and registries; no principal-specific
  domain logic.
- `principals/il_divino/` — first principal manifest.
- `docs/` — architecture, threat model, compatibility, baseline, migration, vertical slice.
- `docs/research/` — harness platform research notes, indexed in
  `docs/research/README.md`.
- `src/il_conduttore/migration.py` and `src/il_conduttore/baseline.py` reference
  Il-Divino's `src/ildivino/` workflows as the first principal implementation.

Harness platform research does not belong in Il-Divino's `research/` directory and does
not fire Il-Divino's research-to-training-data pipeline.
