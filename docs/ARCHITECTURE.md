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

- `src/il_conduttore/` — core contracts and registries; no principal-specific domain logic.
- `principals/` — principal manifests, ontologies and policies; extension code is referenced
  from the manifest, not patched into the core.
- Principal implementations live in their own repositories; migration adapters in
  `src/il_conduttore/migration.py` address those repositories' workflows.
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

## Component and dependency inventory

The harness is a set of small control-plane modules with one-way imports from
domain-neutral contracts toward execution adapters:

### Core and control-plane contracts

- `src/il_conduttore/__init__.py` — package facade re-exporting the `core.py`
  primitives (`Harness`, `Store`, errors, canonical JSON and digest helpers). Imports
  `core.py` only.
- `src/il_conduttore/core.py` — filesystem-backed records, canonical JSON, digests,
  identity validation, ledger and authorization primitives. Imports only the standard
  library.
- `src/il_conduttore/principals.py` — versioned principal manifests, deny-by-default
  authorization, broker mediation, onboarding, credential verification and isolation
  audits. Imports `core.py`; declares no domain logic.
- `src/il_conduttore/artifacts.py` — immutable artifact identity, typed fingerprinting,
  provenance and reuse decisions. Imports `core.py`.
- `src/il_conduttore/baseline.py` — repeatable Il Divino workflow baselines, tolerance
  categories and interruption, timeout and cancellation failure probes. Imports
  `core.py`.
- `src/il_conduttore/capability.py` — versioned capability definitions, links, changes
  and deprecation chains. Imports `core.py`.
- `src/il_conduttore/data.py` — data engineering contracts: extraction, governed data
  domains and eligibility, modulation, quality and contamination, synthetic-data
  governance and dataset contribution. Imports `core.py`.
- `src/il_conduttore/deployment.py` — deployment contracts: serving templates,
  capacity, failure handling, immutable release and rollback validation, observability
  configuration. Imports `core.py`.
- `src/il_conduttore/evaluation.py` — evaluation, comparison, regression and
  evaluator-calibration contracts. Imports `core.py`.
- `src/il_conduttore/models.py` — model discovery, qualification, inference adapters,
  model artifact contracts, domain evaluation adapter contracts and domain verification
  records. Imports `core.py`.
- `src/il_conduttore/migration.py` — versioned workflow stage adapters, baseline
  regression verification, historical manifest preservation, migration authority bounds
  and consumer retirement. Imports `core.py`; its adapter contracts for `il_divino` are
  declared as data, and the harness does not import an external domain runtime.
- `src/il_conduttore/release.py` — release verification, controlled adoption,
  suspension, rollback and continuous improvement compatibility. Imports `core.py`.
- `src/il_conduttore/research.py` — research programmes, evidence, ontologies,
  decisions, transfer and replication. Imports `core.py`.
- `src/il_conduttore/security.py` — tool-execution security control plane: tool
  capability authorization, argument validation, filesystem, network and credential
  boundaries, approval tokens and redaction. Imports `core.py` and `principals.py`, and
  lazily `artifacts.py`.
- `src/il_conduttore/training.py` — training, controlled-experiment, adaptation-decision
  and vertical-slice contracts. Imports `core.py`.

### Execution-plane contracts and adapters

- `src/il_conduttore/execution.py` — execution manifests, metering, compute-economics
  contracts, simulated execution, lifecycle state machine and placement adapters.
  Imports `core.py` and `artifacts.py`.
- `src/il_conduttore/pipeline.py` — declarative, resumable pipelines and immutable
  experiment and run specifications. Imports `core.py`, `artifacts.py` and
  `execution.py`.
- `src/il_conduttore/observability.py` — runtime observability: trace correlation,
  resource usage, lifecycle, persistence and observability audits, and authoritative
  context. Imports `core.py` and `execution.py`.
- `src/il_conduttore/integration.py` — integration programme composing release and
  artifact contracts into the web-interface application workflow and cross-repository
  adapters. Imports `core.py`, `artifacts.py` and `release.py`.

Principal manifests are the boundary contract between the control plane and a
principal. `validate_manifest` maps every manifest into required fields,
capabilities, resources, operations, completion conditions, extensions and
policy versions before onboarding; `manifest_requirements` exposes that mapping
and `supported_contract_matrix` publishes the accepted schema, harness contract
and vocabulary versions. Unsupported manifest versions are rejected before a
principal is registered or any execution begins.

Non-design principals are first-class manifests: `independent_archive` is a
qualified non-design principal that onboards and executes through the generic
broker without core runtime changes, while `web_interface` is a draft principal
for browser-mediated submission/retrieval flows. Model capabilities are declared
in the model artifact contract, validated per declared task before an artifact
is registered or adapted, and domain evaluation results cross the domain
boundary only through `DomainVerificationAdapter` structured payloads.
