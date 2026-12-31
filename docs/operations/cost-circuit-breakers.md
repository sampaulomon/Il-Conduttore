# Cost circuit breakers (INT-616, #130) — DESIGN

Decision logic is implemented and tested in
`scripts/ops/circuit_breaker.py`; thresholds and enforcement are
**not approved** until **H22** (Budget owner) approves the cost
ceiling. No spend is stopped by this design alone.

## Design

Spend is measured against an approved budget over a rolling window.
`decide(spend, budget)` returns:

| Fraction of budget | Level | Action (on approval) |
|---|---|---|
| < warn (proposed 0.80) | ok | Continue |
| ≥ warn, < throttle (0.95) | warn | Alert budget owner; no new non-essential spend |
| ≥ throttle, < halt (1.00) | throttle | Pause new dispatches; finish in-flight tasks only |
| ≥ halt | halt | Stop all new spend; escalate to budget owner |

Boundaries are inclusive upward: spend exactly at a threshold takes
the higher level. The enforcement point (billing cap / dispatch gate)
is wired by the operator once H22 approves thresholds; the script
has no side effects, so the logic can be tested without production.

## Acceptance evidence

H22-approved thresholds recorded on #130, enforcement wired, and a
bounded-containment demonstration (spend capped at the halt level,
in-flight work completed). Until then this design is draft and the
issue is Blocked.
