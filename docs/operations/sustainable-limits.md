# Sustainable operating limits (INT-627, #143) — DRAFT

Status: draft. Limits below are proposals only; they are not limits
until **H22** (Budget owner) approves usage and expenditure ceilings,
after alternatives are compared (#142).

## Proposed limits (for H22 to approve or replace)

| Limit | Proposed value | Enforcement |
|---|---|---|
| Monthly spend ceiling | _TBD by H22_ | Circuit breakers (`cost-circuit-breakers.md`) |
| Cost per successful task ceiling | _TBD by H22_ | `cost_per_task.py` reviewed weekly |
| Concurrent tasks | _TBD after capacity test (#125)_ | Dispatch gate |
| Tasks per user per day | _TBD by H22_ | Cohort/dispatch controls |
| Retention period for artifacts | _TBD with H17_ | Retention policy (INT-618) |

A limit breach is a SEV-2 incident until H22 sets a different
classification. Limits are changed only by a new H22 decision, never
by editing this draft.

## Acceptance evidence

H22 approval on #143 recording approved usage and expenditure limits.
Until then this document is a draft and the issue is Blocked.
