# Harness architecture and ownership (H04)

Status: accepted architecture for the principal-independent harness. This document is the
authoritative boundary specification; work packages extend it only through the contracts it
names.

## Three planes

| Plane | Owns | May depend on | Must not depend on |
|---|---|---|---|
| Control | Canonical contracts, schemas, registries, decision and audit records, release policy | Core primitives only | Principal data, model weights, training code, execution backends |
| Execution | Port-able job manifests, runners, metering, inference and training adapters | Control contracts | Principal-private storage or principal-specific code in core |
| Principal data | Sources, evidence, datasets, models, private caches, principal plugins and workflows | Control contracts | Another principal's data unless explicitly published |

Dependency direction is one-way: principal plugins and execution adapters depend on control
contracts; control never imports them. Principal data is stored in principal-scoped subtrees;
release and improvement registries live under `shared/` and contain only published records.

## Canonical entities and identity

All canonical records are JSON objects with a safe slug identifier (`[a-z0-9][a-z0-9._-]{0,79}`)
and a `schema_version`. Records are immutable: corrections create a new identifier with
`supersedes` pointing at the old record, never an overwrite. Content identity is
`sha256:<hex>` over canonical JSON (`sort_keys`, compact separators, strict numbers); binary
payloads are content-addressed blobs.

Entities: `principal`, `programme`, `study`, `hypothesis`, `protocol`, `source`, `evidence`,
`concept`, `claim`, `finding`, `decision`, `correction`, `artifact`, `pipeline`, `run`,
`experiment`, `dataset`, `domain`, `model`, `benchmark`, `evaluation`, `metric`, `promotion`,
`release`, `capability`, `proposal`, `publication`, `job_manifest`, `metering`.

Schema evolution adds optional fields within a major version; breaking changes create a new
version and a migration record. Historical records retain the schema version they were written
under.

## Extension contracts

Extensions are registered declaratively (manifest plus explicit adapter name and version).
Executable extensions are loaded only by the execution plane; privileged authority components
(permissions, decisions, releases) never import principal-supplied code. Extension kinds:
extraction, research methods, model providers, training recipes and evaluators. Each extension
records its version and declared prerequisites; unsupported parameters are rejected.

## Repository and distribution boundaries

- `src/il_conduttore/` — core contracts and registries; no domain-specific Il-Divino logic.
- `../Il-Divino/src/ildivino/` — first-principal implementation; its workflows are
  wrapped by `src/il_conduttore/migration.py` and remain callable unchanged while
  consumers migrate.
- `principals/il_divino/` — first principal manifest, ontology and policy; extension code is
  referenced from the manifest, not patched into the core.
- `docs/` — architecture, threat model, compatibility, baseline and research notes.
- `shared/` (runtime store) — published releases and improvements only.

## Decisions and rejected alternatives

1. **Adopt immutable, filesystem-backed JSON contracts over a framework-owned database.**
   Rejected: making MLflow/DVC/Hugging Face the authoritative domain model; this would couple
   research history to a vendor lifecycle and block independent export.
2. **Extract a minimal library-first contract set.** Rejected: a wholesale rewrite or a
   universal training pipeline; R14 shows infrastructure completeness is not research quality.
3. **Separate principal data and publish explicitly.** Rejected: a shared unrestricted asset
   pool; cross-principal leakage cannot be audited and withdrawal cannot be enforced.
4. **Keep logical contracts separate from physical deployment.** Rejected: mandatory service
   boundaries before a measured bottleneck; deployment choice is an execution-plane decision.
5. **Record independent dimensions of completion.** Technical execution, record integrity,
   authorization, scientific validity, applicability and decision authority are recorded
   separately; completion of one never implies another.

## Verification

`uv run pytest tests/test_core.py tests/test_architecture.py -q` verifies the
storage/identity contracts and the one-way import boundaries documented here.
