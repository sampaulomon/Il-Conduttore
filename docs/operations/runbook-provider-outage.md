# Runbook: provider outage response (INT-612, #126)

Policy: a task whose provider call fails is **retried once with
backoff**, then **failed explicitly** with the provider error recorded
— never silently retried, never left in an indeterminate state.
Completed results from other tasks are unaffected.

## Steps

1. Detect: provider errors above the agreed threshold (or the
   provider status page) — note time, provider, and affected tasks.
2. Pause new dispatches to the affected provider; in-flight tasks
   finish their single retry.
3. Confirm: queued tasks are marked `provider_unavailable`, not
   lost; each record carries the failure time and error.
4. Recover: on provider health, re-dispatch queued tasks once, in
   original order; verify each reaches a terminal state
   (accepted / failed / abandoned).
5. Review: retry rate and added cost (see `cost-per-task.md`) and any
   task that needed manual intervention.

## Pass criteria

Every affected task either recovered after one retry or failed
explicitly within the policy above, and no task was double-executed
or left pending. Record the exercise/timeline on #126.
