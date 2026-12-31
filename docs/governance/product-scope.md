# Initial product scope — DRAFT, pending H02 approval

Programme ID `GOV-104` (issue #8). Status: draft for Product owner approval (H02).
Nothing here is authoritative until H02 records approval on #8.

## First-release capabilities (grounded in existing artefacts)

Il-Conduttore is a principal-independent research harness (`AGENTS.md`):
control-plane contracts and registries in `src/il_conduttore/`, principal
manifests under `principals/` (currently `principals/il_divino`), migration
adapters in `src/il_conduttore/migration.py` and baseline adapters in
`src/il_conduttore/baseline.py`. First-release scope is therefore:

1. Harness contracts, registries and principal manifests as in `docs/ARCHITECTURE.md`
   and `docs/COMPATIBILITY.md`.
2. Migration / baseline adapters scoped to principal manifests, as in
   `docs/MIGRATION.md` and `docs/BASELINE.md`.
3. Extension authoring contract (`docs/EXTENSION_AUTHORING.md`) and the
   threat-model controls in `docs/THREAT_MODEL.md`.
4. A reproducible vertical slice as described in `docs/VERTICAL_SLICE.md`.
5. Harness test baseline: `uv run pytest -q` (138 passed at drafting) and
   `uv run ruff check src tests` (clean at drafting).

## Exclusions

- Principal-specific domain logic, training, fine-tuning, quantization and
  model downloads — these belong to principal repositories (per `AGENTS.md`,
  `docs/assessments/2027-01-01_independent_assessment.md` §1), not this harness.
- Production serving and deployment decisions, which are gated on later
  programme phases (G4–G6) and on the compute-provider policy (GOV-105).
- Any capability not listed above: additions require a change record under
  `change-and-release-approval.md`.

## Decision required

H02 (Product owner) to approve, amend or reject the capabilities and exclusions
above on issue #8. Until then, treat this file as a proposal only.
