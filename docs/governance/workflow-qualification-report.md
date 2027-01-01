# Workflow qualification report — pending

Programme items `INT-534`–`INT-537` (public issues #110–#113). Human dependency:
H09 (Authorize training expenditure) — pending. Status: **pending — real outcomes
not recorded**.

## Configurations

| Configuration | Programme ID / issue | Acceptance evidence required | Status |
|---|---|---|---|
| `direct_original` | INT-534 / #110 | Baseline source and verification outcomes recorded | Pending — no real outcome recorded |
| `direct_trained` | INT-535 / #111 | Candidate outcomes recorded independently of harness | Pending — no real outcome recorded |
| `harness_original` | INT-536 / #112 | Harness contribution independently measurable | Pending — no real outcome recorded |
| `harness_trained` | INT-537 / #113 | Integrated outcomes and resource consumption retained | Pending — no real outcome recorded |

## Repository support

- Outcome recording: `record_workflow_outcome` in
  `src/il_conduttore/integration.py` records an immutable outcome for one
  configuration, with task identity, verification status, harness/delivery
  references and resource usage.
- Comparison harness: `compare_four_execution_configurations` requires all four
  configurations over the same task set and independently quantifies model and
  orchestration contributions and resource usage.
- Readiness: the evaluator `evaluate_workflow_qualification_readiness` assembles
  qualification readiness from recorded outcomes and human approvals and never
  self-certifies a pass.
- Deterministic tests in `tests/test_integration_programme.py` exercise outcome
  recording, rejection of inconsistent configurations and the four-cell
  comparison using injected/synthetic records only; they are not real workflow
  runs.

## Evidence not yet retained

- No real baseline, candidate or harness workflow outcomes are recorded for any
  of the four configurations, and no resource consumption from real runs is
  retained.
- H09 training-budget approval is pending.
- Consequently `evaluate_workflow_qualification_readiness` cannot produce a pass
  and no qualification decision is recorded.

Related: [harness-qualification-report.md](harness-qualification-report.md) and
[gate-g4-checklist.md](gate-g4-checklist.md).
