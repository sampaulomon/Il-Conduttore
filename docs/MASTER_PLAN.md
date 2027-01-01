# Il-Conduttore — Master Plan

Status: historical programme index for the 1 January 2027 independent technical assessment
and implementation programme. Kept for provenance; it is non-normative and records the
programme as it stood at that date, not the repository's current state.

Programme index for the Il-Conduttore half of the 1 January 2027 independent technical
assessment and implementation programme. Repository documentation records architecture,
decisions, acceptance criteria and release procedures; operational tracking stayed on the
GitHub project board during the programme.

- **Board:** Il Conduttore — harness board; it was private during the programme.
- **Repository:** `Il-Conduttore` (default branch `master`); the programme ran
  while the repository was private, and the repository is now public.
- **Source documents:** [assessment](assessments/2027-01-01_independent_assessment.md) ·
  [implementation programme](assessments/2027-01-01_implementation_programme.md)
- **Issue map:** [programme issue map](roadmap/programme_issue_map.md)

## Source documents

| Document | Path | Status |
|---|---|---|
| Il-Divino & Il-Conduttore — Independent Technical Assessment | [`docs/assessments/2027-01-01_independent_assessment.md`](assessments/2027-01-01_independent_assessment.md) | Preserved verbatim with a provenance header |
| Il-Divino & Il-Conduttore — Implementation Programme | [`docs/assessments/2027-01-01_implementation_programme.md`](assessments/2027-01-01_implementation_programme.md) | Preserved verbatim with a provenance header |
| Programme issue map | [`docs/roadmap/programme_issue_map.md`](roadmap/programme_issue_map.md) | Programme ID → issue number, project URL and counts |

Both source documents are point-in-time documents produced before a source audit. Where
they differ from the repository, repository code, tests, issues and the GitHub project
board are authoritative.

## Programme scope in this repository

The programme defines 255 engineering items across both repositories; 154 are scoped to
Il-Conduttore. Four release gates (G1, G4, G5, G6) are tracked as epic parent issues.
Cross-repository items whose primary implementation lives in Il-Divino are tracked in
that repository and appear here only as dependencies.

| Group | Programme IDs | Items | Purpose |
|---|---|---:|---|
| Governance | `GOV-101`–`GOV-110` | 10 | Programme board, scope, compute policy, gate ownership, evidence policy, disclosure, risk register, approval process |
| Phase 1 — Il-Conduttore baseline | `CON-101`–`CON-110` | 10 | Source-backed audit of architecture, tests, contracts, migration, authorization, lifecycle, persistence, providers, observability, deployment |
| Phase 4 — Harness qualification | `CON-401`–`CON-446` | 46 | Principal contracts, execution lifecycle, tool execution and security, recovery and persistence, context and observability |
| Phase 5 — Cross-repository contracts | `CON-501`–`CON-503`, `INT-501`–`INT-502` | 5 | Model artifact adapter, web-interface principal, domain verification adapter, compatibility checks, integrated release manifest |
| Phase 5 — Integration and deployment | `INT-503`–`INT-540` | 38 | Inference infrastructure, application workflow, deployment infrastructure, end-to-end acceptance |
| Phase 6 — Production qualification | `INT-601`–`INT-632` | 32 | Private beta, reliability and operational readiness, privacy and security, economics and final release |
| Il-Conduttore CI/CD | `CON-701`–`CON-708` | 8 | Pull-request verification, manifest, authorization, lifecycle, persistence, context, secret-exposure checks, private release qualification |
| Cross-repository release engineering | `INT-701`–`INT-705` | 5 | Compatibility matrix, release manifest validation, staging qualification, rollback qualification, promotion approval |
| Release-gate parent issues | `G1`, `G4`, `G5`, `G6` | 4 | Gate decision, acceptance checklist, gate owner, human dependencies |
| **Total tracked issues** | | **158** | 154 programme items + 4 gate epics |

## Phases, milestones and release gates

| Phase | Programme milestone | Release gate | Gate decision | Gate owner | Gate human dependencies |
|---|---|---|---|---|---|
| Phase 1 — Establish engineering truth | M1 — Verified Engineering Baseline | `G1` | Engineering baseline accepted | Technical owner | H01, H02, H03, H23 |
| Phase 4 — Qualify Il-Conduttore | M4 — Qualified Agent Runtime | `G4` | Harness accepted | Harness technical owner | H05, H13, H17, H19, H22 |
| Phase 5 — Integrate and deploy privately | M5 — Integrated Private Beta | `G5` | Private beta approved | Product and infrastructure owners | H02, H03, H09–H13, H16, H18, H21, H22 |
| Phase 6 — Establish production viability | M6 — Production Readiness Decision | `G6` | Production approved | Product owner | H09, H12, H13, H14, H17–H22 |

Release-gate blocking conditions (programme §11):

| Gate | Blocking condition |
|---|---|
| G1 | Unknown implementation state or unresolved compute policy |
| G4 | Unsafe or unreliable execution |
| G5 | Incomplete integration, isolation or deployment evidence |
| G6 | Unacceptable quality, risk, economics or operational readiness |

No gate passes because its milestone reached a target date. The full gate checklists,
progression rules and the G2/G3 gates owned by Il-Divino are in the programme §11 and on
the gate parent issues.

## Human dependency register

The complete register H01–H24 is in the programme §3. Il-Conduttore items reference
H01, H02, H03, H05, H09, H11, H12, H13, H14, H16, H17, H18, H19, H20, H21, H22 and H23.
Every issue names its exact Hxx IDs under `## Human dependency` and carries the
`human:required` label when any are listed. Unresolved human decisions must be raised as
soon as they are known, not when the work reaches its final blocked step.

## Board, fields and labels

The board is the Il Conduttore — harness board
(private during the programme).

| Field | Values |
|---|---|
| Status | Todo, In Progress, Blocked, Done |
| Priority | P0 – Critical, P1 – High, P2 – Medium, P3 – Low |
| Area | Contracts, Security, Execution, Integration, Deployment, Operations, Governance, Tooling |
| Kind | Epic, Task, Research, Bug, Chore |
| Phase | Phase 1 – Baseline, Phase 4 – Harness qualification, Phase 5 – Integration & deployment, Phase 6 – Production, Cross-cutting, Deferred |
| Human dependency | None, Required, Approved |

Views: **All work** (table), **Roadmap board** (board), **Backlog** (open non-epic
items) and **Release gates** (epic gate issues).

Canonical labels only: `area:contracts`, `area:security`, `area:execution`,
`area:integration`, `area:deployment`, `area:operations`, `area:governance`,
`area:tooling`; `type:epic`, `type:task`, `type:research`, `type:bug`, `type:chore`;
`priority:p0`–`priority:p3`; `status:blocked`; `human:required`. GitHub's boilerplate
labels were removed.

Issue titles start with an uppercase area tag matching the project `Area` value:
`[CONTRACTS]`, `[SECURITY]`, `[EXECUTION]`, `[INTEGRATION]`, `[DEPLOYMENT]`,
`[OPERATIONS]`, `[GOVERNANCE]`, `[TOOLING]`. Each issue body carries `## Objective`,
`## Scope`, `## Acceptance criteria`, `## Dependencies`, `## Human dependency`,
`## Programme ID`, `## Verification` and `## References`.

## Repository conventions and boundaries

- `src/il_conduttore/` holds principal-independent control-plane contracts and
  registries; no principal-specific domain logic (`AGENTS.md`).
- `principals/` holds principal manifests, ontologies and policies.
- `docs/research/` holds harness platform research notes indexed in
  [`docs/research/README.md`](research/README.md).
- Authoritative repository specifications:
  [`docs/ARCHITECTURE.md`](ARCHITECTURE.md),
  [`docs/THREAT_MODEL.md`](THREAT_MODEL.md),
  [`docs/COMPATIBILITY.md`](COMPATIBILITY.md),
  [`docs/BASELINE.md`](BASELINE.md),
  [`docs/MIGRATION.md`](MIGRATION.md),
  [`docs/VERTICAL_SLICE.md`](VERTICAL_SLICE.md),
  [`docs/EXTENSION_AUTHORING.md`](EXTENSION_AUTHORING.md),
  [`docs/MARKET_ASSESSMENT.md`](MARKET_ASSESSMENT.md).
- Static checks: `uv run pytest -q` and `uv run ruff check src tests` (`AGENTS.md`).
- Hard prohibitions: no training, benchmark, quantization or model-download execution.
  Work in this programme is documentation, contract implementation and GitHub
  administration; human-authorized operations are named by their Hxx IDs.
- Existing architecture and verified behaviour must not be rebuilt merely because they
  appear in the programme. Reconcile each issue with the repository before implementing.

## Working the plan

1. Check the issue's `## Dependencies` and `## Human dependency` before starting.
2. Verify the current state against the repository; update the issue body when the
   programme wording and observed state differ, and note the discrepancy.
3. Record verification evidence on the issue, then set project `Status=Done` only when
   acceptance criteria are verified.
4. Blocked work sets `Status=Blocked` and the `status:blocked` label and names the
   missing decision, credential or artifact.
5. Gate parent issues close only when every gate checklist item and its work packages
   are complete and the gate owner records the decision.
