# Private-beta outcome measurement (INT-603–INT-607, #117–#121)

Executable definitions. All metrics are computed by
`scripts/ops/beta_metrics.py` from one JSONL task-outcome record per
task (schema in the script docstring). No metric is computed from
sampled or hand-edited extracts: run the script on the full export.

## Definitions

- **First-pass success** (#118): share of attempted tasks accepted
  without correction (`first_pass_accepted`), plus the mean
  `first_pass_quality` of uncorrected output, reported separately from
  refined quality. Abandoned tasks count against the rate; a
  completed-only variant is reported alongside, never instead.
- **Refinement effectiveness** (#119): mean `refined_quality −
  first_pass_quality` and mean/total `total_cost − first_attempt_cost`
  over tasks with both quality scores. Refinement that does not
  improve quality, or improves it at unbounded cost, is visible, not
  averaged away.
- **Intervention frequency** (#120): interventions per task, share of
  tasks with any intervention, manual-correction rate, and abandoned
  rate; counts split by intervention type.
- **Recurring failures** (#121): `failure_category` values occurring
  at least `--recurring-threshold` times (default 2), ranked by count.
  Prefix determines the owning backlog: `model:`/`usability:` → model
  backlog; `runtime:`/`provider:`/`data:` → runtime backlog; anything
  else → `unclassified` and requires manual triage. A category is not
  "linked" until an owner accepts it in the backlog.

## Collection (#117)

Every cohort task produces exactly one record, classified with the
vocabulary above before export. Missing/invalid records abort the run
rather than being dropped silently.

## Usage

```bash
uv run python scripts/ops/beta_metrics.py cohort-outcomes.jsonl
uv run python scripts/ops/beta_metrics.py cohort-outcomes.jsonl --format text
```

## Acceptance evidence

A run over the approved cohort export whose report feeds the
private-beta outcome report (`private-beta-outcome-report-template.md`).
