# Runbook: capacity under authorized workloads (INT-611, #125)

Status: runbook ready; execution blocked on authorisation — **H09**
(budget/limits) and **H22** (cost ceiling/SLOs) must approve the
workload and spend cap before any load is generated.

## Before

- Record approved workload: concurrency levels, task mix, duration,
  spend cap, abort threshold. No unapproved load.
- Baseline: idle resource and latency snapshot.

## Procedure

1. Ramp concurrency in steps (e.g. 1, 2, 4, 8, 16 concurrent tasks),
   holding each step long enough for a latency/throughput sample.
2. At each step record: completed, failed, latency p50/p95, queue
   depth, and spend. Stop and record the first level where p95
   latency breaches the approved SLO or error rate exceeds the
   agreed abort threshold.
3. Saturation test: hold the level above the knee until queue depth
   is stable; record whether the system queues, sheds, or degrades,
   and that no completed result is lost.
4. Drain: reduce concurrency to zero; confirm no orphaned workers and
   no stuck tasks.

## Record

| Concurrency | Completed | Failed | p95 latency | Queue depth | Spend |
|---|---|---|---|---|---|
| _TBD_ | | | | | |

## Pass criteria

Supported concurrency and saturation behaviour documented above, with
the knee identified and the abort thresholds honoured. The test does
not pass by reaching a target concurrency — it passes by knowing
where the system stops being acceptable.
