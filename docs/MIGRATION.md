# Workflow Migration to Harness Stages

Status: implemented migration adapters for existing Il Divino workflows; the harness wraps
the original workflow modules as stage specifications without modifying them.

Existing Il Divino workflows remain implemented by their original
`ildivino.<workflow>` modules. `src/il_conduttore/migration.py` wraps them as
harness stage specifications and adapters without changing their behaviour.

## Supported workflows and documented mapping

Each supported workflow maps to a harness stage with a stable CLI contract and
the research records it must preserve:

| Workflow | Harness stage | Module | Research records |
| --- | --- | --- | --- |
| `collect` | `collect` | `ildivino.collect` | `raw_inputs` |
| `render` | `render` | `ildivino.render` | `renders` |
| `signals` | `signals` | `ildivino.signals` | `signals` |
| `annotate` | `annotate` | `ildivino.annotate` | `annotations` |
| `build` | `build` | `ildivino.build` | `dataset_manifests` |
| `bench` | `bench` | `ildivino.bench` | `benchmark_results` |
| `train` | `train` | `ildivino.train` | `training_runs` |
| `pipeline` | `pipeline` | `ildivino.pipeline` | `pipeline_runs` |
| `ledger` | `ledger` | `ildivino.ledger` | `ledger_events` |

A stage specification records the stage id, module, command prefix
(`uv run ildivino <stage>`), adapter name and version (`ildivino-cli`, `1.0.0`),
declared inputs/outputs, research records, and failure classes. `stage_spec` and
`validate_stage_spec` reject unknown stages or specifications that are missing
required fields or do not match the stage's module and records.

## Running a stage

The stage adapter invokes the existing CLI through a caller-supplied runner. This
keeps tests deterministic and allows stubbing heavy work:

```python
run = migration.run_stage(
    store,
    "il_divino",
    "collect",
    runner=lambda argv: 0,  # or {"exit_code": 2, "output_digest": "..."}
    args=("--limit", "2"),
    runner_name="stub",
)
```

`run_stage` validates the stage is supported, records a `workflow_runs` record
(including the command, exit code, status, runner, and preserved research
records), and appends a `workflow_stage_run` ledger event. A non-zero exit code
is recorded as a failed run with extra output metadata. Retired stages cannot be
run again.

Annotation concurrency is controlled by the annotate workflow's CLI options:
`--workers N` sets initial workers, `--worker-control-file PATH` (or
`IL_DIVINO_JUDGE_WORKERS_FILE`) selects the live control file, and
`--set-workers N` writes a new target for an active run. The default control file
is `data/interim/annotate_workers.txt`; pass these options through `args=...`
when invoking `run_stage` and see the annotate documentation for the live
increase semantics.

## Baseline regression verification

To verify the wrapper introduced no functional regression, record the H03
baseline contract for a stage:

1. `register_baseline(store, principal_id, stage, source="H03")` stores the
   baseline digest in `workflow_baselines`.
2. `verify_stage(store, principal_id, stage, observed_contract=...)` compares the
   observed contract with the baseline digest. A matching contract returns
   `ok=True`.
3. A functional change is never silently accepted. It raises `ValidationError`
   unless an approved `decisions` record covering the exact observed digest exists,
   created with `approve_regression(..., approved_by=..., reason=...)`.
4. When approved, verification returns `ok=True`, `approved=True`, the changed
   fields, and the decision id.

The existing workflow modules are never modified by migration; the adapter only
records contracts and runs. Research records are preserved because the wrapper
wraps the same CLI and lists the records each stage owns.

## Retirement of superseded paths

A workflow path may be retired only after its consumers are migrated:

1. `register_stage` creates an active stage entry for the principal.
2. `record_consumer_migration` records each consumer's target and status
   (`pending` or `migrated`) with evidence.
3. `retire_stage` requires the replacement and that every listed consumer has
   `status="migrated"`; otherwise it raises `ValidationError`.
4. A retired stage keeps its historical record (with replacement, approver,
   reason, and evidence) and appears in `migration_mapping` alongside active
   stages.

`migration_mapping` is the documented mapping of every supported workflow to its
current status, replacement, and preserved research records. The original
workflow modules remain in place and importable; retirement applies to the
harness stage wiring, allowing consumers to move to the harness adapter first.
