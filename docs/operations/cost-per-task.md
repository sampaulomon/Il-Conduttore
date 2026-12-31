# Cost per successful task (INT-625, #141)

Implemented in `scripts/ops/cost_per_task.py`.

## Formula

```
cost_per_successful_task = Σ (inference + rendering + storage + retry)
                           over ALL attempted tasks
                           ───────────────────────────────────────────
                           number of successful tasks
```

- All four components are mandatory per task. `retry` is the extra
  spend caused by retries and must not be folded into `inference`.
- Failed, abandoned and retried work counts in the numerator: the
  metric is the true cost of a success, not the cost of successful
  tasks alone.
- The report also gives per-component totals, success rate, mean
  cost per successful task, and retry-cost share.
- With no successful tasks the headline metric is `null` and the
  script exits 1 — never report a zero cost for a failed cohort.

## Usage

```bash
uv run python scripts/ops/cost_per_task.py costs.jsonl
```

Input: one JSONL record per attempted task with `accepted` and a
`cost` object containing all four components (see script docstring).
