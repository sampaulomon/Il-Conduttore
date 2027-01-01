# Operations

Status: operations artefacts tracked per artefact in the table below; drafts and templates
record proposed values and require the named human dependency, not this directory, for
approval.

Phase 6 production-viability artefacts (release gate G6, programme §10).
Executable definitions live in `scripts/ops/`; this directory holds the
human-readable definitions, templates and runbooks they implement.
Deployment procedures live in `docs/operations/deployment*.md`
(owned separately from this slice).

| Artefact | Issue | Status |
|---|---|---|
| [feedback.md](feedback.md) | #116 feedback collection | Draft — pending H17 privacy approval |
| [beta-outcomes.md](beta-outcomes.md) | #117–#122 beta outcomes | Implemented (`scripts/ops/beta_metrics.py`) |
| [private-beta-outcome-report-template.md](private-beta-outcome-report-template.md) | #122 | Template |
| [slo.md](slo.md) | #123 SLOs | Draft — pending H22 approval |
| [monitoring.md](monitoring.md) | #124 SLO monitoring | Implemented (`scripts/ops/slo_monitor.py`) |
| [runbook-capacity.md](runbook-capacity.md) | #125 capacity | Runbook — test needs authorisation (H09/H22) |
| [runbook-provider-outage.md](runbook-provider-outage.md) | #126 outage | Runbook |
| [runbook-worker-failure.md](runbook-worker-failure.md) | #127 worker failure | Runbook |
| [runbook-restore.md](runbook-restore.md) | #128 restore | Runbook — exercise needs H21 |
| [incident-classification.md](incident-classification.md) | #129 | Draft — pending H21 approval |
| [cost-circuit-breakers.md](cost-circuit-breakers.md) | #130 | Design — pending H22 approval |
| [cost-per-task.md](cost-per-task.md) | #141 | Implemented (`scripts/ops/cost_per_task.py`) |
| [sustainable-limits.md](sustainable-limits.md) | #143 | Draft — pending H22 approval |
| [production-readiness-report-template.md](production-readiness-report-template.md) | #144 | Template |
| [post-release-review-template.md](post-release-review-template.md) | #148 | Template |
| [cohort.md](cohort.md) | #115 cohort | Draft — pending H18 approval |
| [alternatives-comparison-template.md](alternatives-comparison-template.md) | #142 | Template — needs approved alternatives & H09 |
| [deployment-security-assessment.md](deployment-security-assessment.md) | #138 deployment security assessment (INT-622) | Template — pending H19 and deployment operator sign-off |
| [production-access-review.md](production-access-review.md) | #140 production access review (INT-624) | Template — pending H13 sign-off |

Rules for every artefact: no target is "approved" by this directory
alone — approval is the named human dependency on the issue.
Drafts record proposed values and the decision still required.
Programme IDs, issue numbers and board references are historical identifiers from the
private-phase 1 January 2027 programme and may not resolve publicly.
