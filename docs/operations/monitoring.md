# Service-level monitoring (INT-610, #124)

## Pipeline

1. Producers emit one JSONL event per task/request:
   `{"ts": ..., "status": "ok"|"error", "latency_s": ..., "task_success": bool}`.
   `status` is the availability signal; `task_success` is scored only
   when present.
2. Events are appended to a dated log (no sampling). Sampling hides
   outages; if volume ever forces sampling, the SLO is re-scoped, not
   silently re-based.
3. Evaluate with an approved config:

   ```bash
   uv run python scripts/ops/slo_monitor.py events.jsonl --config slo.json
   ```

   Exit 0 = all objectives met; 1 = any objective missed or too few
   events. `--format text` for human review.

## Alerting contract

- Availability below target over a rolling window, or error-budget
  burn > 50% in 24 h: page the on-call owner (named in
  `incident-classification.md`, H21).
- Latency p95 breach: ticket, not a page, unless paired with an
  availability breach.
- Every alert links the exact `slo_monitor.py` run that produced it.

## Acceptance evidence

A run over production-like traffic with an H22-approved config
(`slo.md`) showing availability, latency p95 and task-success rate
measured — not just configured. If no approved config exists yet,
monitoring is measuring against a draft and the run is labelled as
such; it is not gate evidence.
