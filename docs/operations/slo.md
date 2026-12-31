# Service-level objectives (INT-609, #123) — DRAFT

Status: draft. Targets below are proposals only; they are not
objectives until **H22** (Budget owner) approves them with the cost
ceiling. Until approval, `scripts/ops/slo_monitor.py` evaluates
whatever config the operator supplies and reports — it does not
approve anything.

## Proposed objectives

| Objective | Proposed target | Window | Measured by |
|---|---|---|---|
| Availability | 99.0% of events `ok` | 30 days | `slo_monitor.py` `availability` |
| Latency | p95 task latency ≤ 30 s | 30 days | `slo_monitor.py` `latency_p95_s` |
| Task success | ≥ 95% of scored tasks successful | 30 days | `slo_monitor.py` `task_success_rate` |

## Rules

- An objective is met only on production-like traffic, not synthetic
  smoke tests (#124).
- Error budget: availability budget is `100% − target`. Spending it
  pauses new rollout work until recovered; see `monitoring.md`.
- Targets may be tightened after approval only by a new H22 decision.
- Cost ceiling (H22) is recorded with this approval; circuit
  breakers (`cost-circuit-breakers.md`) enforce it.

## Acceptance evidence

H22 approval recorded on #123 with the final targets and cost ceiling,
and a `slo_monitor.py` run against an approved config showing the
targets measurable. Until then this document is a draft and the
issue is Blocked.
