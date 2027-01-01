# Documentation index

This directory holds Il-Conduttore's architecture, assurance, research, operations and
programme records. The project overview is [`README.md`](../README.md).

## How to read these documents

- **Status.** Documents record their own status in a header or in an index table. A document
  that says draft, proposed, pending or blocked has not been approved; do not infer approval
  beyond what the document states. Named human dependencies in the tables must approve
  affected artefacts before they become authoritative.
- **Programme identifiers.** Codes such as `H01`, `R01`, `CON-702`, `INT-701` and `GOV-101`,
  issue numbers (`#110`), programme-board references and the snapshot commit (`dfd4595`)
  come from the 1 January 2027 private-phase programme. They are retained for traceability;
  links to the private tracker are omitted.
- **Historical records.** The assessment and implementation programme in `assessments/` are
  point-in-time records preserved verbatim with provenance headers. They are historical and
  non-normative; where they differ from the current repository, the repository code and
  tests are authoritative, as their provenance headers state.
- **Supporting material.** Research notes, governance artefacts, operations plans and
  roadmap records support decisions but do not by themselves redefine the contracts in the
  normative documents. Governance artefacts carry their own statuses and approval
  dependencies in the governance index.

## Start here and normative documents

| Document | Covers |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Accepted architecture: authoritative boundary specification, the three planes, canonical entities, extension contracts and rejected alternatives |
| [`THREAT_MODEL.md`](THREAT_MODEL.md) | Implemented logical-isolation threat model: trust boundaries, protected assets, implemented controls, supported deployment profiles and explicitly unsupported security claims |
| [`COMPATIBILITY.md`](COMPATIBILITY.md) | Versioning, release policy, controlled adoption, rollback, capability tracking and continuous improvement |
| [`EXTENSION_AUTHORING.md`](EXTENSION_AUTHORING.md) | Authoring guide for adding a principal without editing shared-core source; ownership, onboarding, broker, publication and isolation |
| [`MIGRATION.md`](MIGRATION.md) | Wrapping an existing project's workflows as harness stage specifications and adapters without changing their behaviour |
| [`BASELINE.md`](BASELINE.md) | Deterministic local baselines and failure semantics; the local baseline is implemented while remote measurements remain outstanding |
| [`VERTICAL_SLICE.md`](VERTICAL_SLICE.md) | End-to-end slice from research through a controlled experiment to a recorded negative result; uses a deterministic simulated executor, with no real training or benchmark executed |
| [`TOOLING.md`](TOOLING.md) | CI/QA checks under `scripts/ci/`, their workflow wiring and gates; checks that need a private environment or human decision fail closed as blocked |

## Research and background

| Document | Covers |
|---|---|
| [`research/README.md`](research/README.md) | Index of harness research notes and reviews, one research question per note with verdict, evidence and limitations; research notes do not change contracts |
| [`MARKET_ASSESSMENT.md`](MARKET_ASSESSMENT.md) | Strategic assessment (2026-12-30) of the harness rationale; market claims are marked `[INFERENCE]` unless they are direct statements about this repository |

## Operations and deployment

| Document | Covers |
|---|---|
| [`operations/README.md`](operations/README.md) | Index of production-viability artefacts: SLOs, runbooks, cost controls, beta outcomes and report templates; statuses and approval dependencies are recorded per artefact; executable definitions live in `scripts/ops/` |
| [`../deploy/README.md`](../deploy/README.md) | Machine-checked deployment configs and templates, validated by `python3 scripts/deploy/validate_templates.py`; templates do not provision infrastructure |
| [`operations/deployment.md`](operations/deployment.md) | Deployment readiness audit: what is genuinely implemented in-repo versus items blocked on human or infrastructure prerequisites |
| [`operations/deployment-staging.md`](operations/deployment-staging.md) | Staging infrastructure definition and isolation validation steps; a definition only, not a live staging environment |
| [`operations/deployment-rollout.md`](operations/deployment-rollout.md) | Controlled production rollout checklist and go/no-go prerequisites |
| [`operations/deployment-backup.md`](operations/deployment-backup.md) | Backup and restore procedure; a restore drill has not yet run |
| [`operations/deployment-observability.md`](operations/deployment-observability.md) | Observability configuration for task failures, latency, cost and security events |
| [`operations/deployment-secrets.md`](operations/deployment-secrets.md) | Secret management design and template; no secrets are stored in this repository |

## Governance and programme history

Governance artefacts carry their own statuses and approval dependencies in their tables.
The assessment, programme and roadmap records are historical and non-normative.

| Document | Covers |
|---|---|
| [`governance/README.md`](governance/README.md) | Index of governance artefacts: programme board, scope, compute policy, gate ownership, evidence and disclosure policy, risk register, approval process, gate checklist, qualification report and release-candidate record |
| [`MASTER_PLAN.md`](MASTER_PLAN.md) | Programme index for the Il-Conduttore half of the 1 January 2027 independent assessment and implementation programme: work groups, counts, release-gate conditions and source documents |
| [`assessments/2027-01-01_independent_assessment.md`](assessments/2027-01-01_independent_assessment.md) | Independent technical assessment, preserved verbatim with a provenance header |
| [`assessments/2027-01-01_implementation_programme.md`](assessments/2027-01-01_implementation_programme.md) | Implementation programme, preserved verbatim with a provenance header |
| [`roadmap/programme_issue_map.md`](roadmap/programme_issue_map.md) | Programme identifier to issue-number map with board URL and counts, generated 2027-01-01 from the programme tables |
