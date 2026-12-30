# Compatibility and performance baselines (H03)

Status: deterministic local baseline implemented; remote/authorised-host measurements and
CI-green evidence remain outstanding. Reference revision: `dfd4595`. Reference dataset:
`ds_webui_20261229_14` (cited as provenance only; not read or downloaded by this baseline).
Work package: H03 (#112), parent #109.

`src/il_conduttore/baseline.py` captures representative Il Divino workflows from
acquisition to evaluation as immutable `baselines` records, defines tolerance categories as
data, and probes timeout, interruption, cancellation and incomplete-metering semantics.
`tests/test_baseline.py` verifies the contract.

## Reference manifest

The baseline manifest (`il_divino/baselines/baseline_il_divino_v1`) has deterministic
canonical digest:

`sha256:6aad6bebf0a9f505141e82e8f7c4e3d8e4e9c0e1d71c396d898a17799cf9333e`

Each workflow records its stage, module, static reference commands, internal stages,
immutable input/output digest identities, observation digest and limitations. Reference
blobs for every input and output digest are stored in the content-addressed store.
Records are immutable: re-capturing the same manifest is idempotent, while a differing
manifest under the same identifier raises `Conflict`.

| Path | Stage | Module | Reference command | Observation digest | Output digest (first output) |
|---|---|---|---|---|---|
| `collect.acquire` | acquisition | collect | `uv run ildivino collect sources --json` | `sha256:11de0924120882a6d9b26240cdf6e378db3591c858bb9bf6cea32255c45161dc` | `collected` `sha256:b69300ae0bf29d4dbbe9db8a0b6e847e1be3c5c7f00730e9d07a6a6c58afb42a` |
| `render.plan` | acquisition | render | `uv run ildivino render --help` | `sha256:95dbeb776d4fea92e59f8dbc08481725b0bcf39c0d1b52e6927fc9d1f3c106b0` | `render_plan` `sha256:32fc74ec79b129aeb6f716ed67733fe8a20a9982b79afaba5b8aaeddb5b7a542` |
| `signals.extract` | curation | signals | `uv run ildivino signals --help` | `sha256:f9e15a68da93837d05da8a1d77bf63137f3d3f274a170a6b143f4d6e76d83a4c` | `signals` `sha256:0038dc949cd17ef77b7cd1112438ade28a6f8bb7df86599f59776d61c829aeb3` |
| `annotate.score` | curation | annotate | `uv run ildivino annotate --help` | `sha256:cfaa4a82a5f044cf80b8eafc87ead18d10049e07611b2fab492457e593cc9104` | `annotation` `sha256:9db40309c88daa02995444111aa6ab6b864b7693ded439b61b6442c92121e051` |
| `build.assemble` | build | build | `uv run ildivino build --help` | `sha256:2b02f30c2fb0ddb6f0a220a4ec207e5139d71e4261b955c9ce079f923de2e39d` | `dataset` `sha256:adad42f55eac0b5fbc080b88328d1abd57c90c114434918b9670954419c6a874` |
| `curated.export` | build | curated | `uv run ildivino curated select --help` | `sha256:bee23adf198d38705c58d8b2e787ffd2ae834b4e691777c25037cff4e04b9bb6` | `curated_export` `sha256:ada29c9f25adb1af9fd71d337466692cb0891cb4bf8de811f1e097567f3cd0cd` |
| `bench.evaluate` | evaluation | bench | `uv run ildivino bench --help` | `sha256:034b666f34aad876ad13ff017df0dda858dfbb0b0286e4a29b7148ec9c4ed90c` | `evaluation` `sha256:031dcdb3f617a03c8f0d05933ce49918b79ddc7faab664d970e388c074436d35` |
| `slop_bench.evaluate` | evaluation | slop_bench | `uv run ildivino slop-bench --help` | `sha256:38c361de5630e91495b362cfa935684f98e6d9c62decae2399d34330c56dcd09` | `slop_evaluation` `sha256:dc37a31f3638e67c341b6b4f9f1c6c7b21d77534413f364f54bde027e4d18e20` |
| `pilot.freeze` | evaluation | pilot | `uv run ildivino pilot check --help` | `sha256:42a0abb5f630d5c0cfe64e5eef75a3df4d1180e1359fadcb8dce8c23888b0525` | `pilot_manifest` `sha256:895de827817452616ba33a7c970f61a42bb7fa8e5860fb1f00ec7937f0cd3f04` |
| `train.export` | training | train | `uv run ildivino train --help` | `sha256:7f4bb678d29b9d527396970d7181ebaaa81d734ba6f6a942d443ae51b6c76c45` | `training_export_plan` `sha256:972e958bdc8392c39bea41ab6122abb7d44d9d277516414d5683662e609ddcbd` |
| `readiness.gate` | readiness | readiness | `uv run ildivino readiness --help` | `sha256:8adf149352e19249b9919e1d20d9ea8df744ccfac880129c69b6708dd46a19ee` | `readiness_decision` `sha256:a20a2816bdd2277209080db8a17ac602435b3843d1952b050f29fcd09a660e9e` |
| `release.verify` | release | release | `uv run ildivino release verify --help` | `sha256:7be0159178e4c0d3c0379709e0d4df649b9f85a83e95ea37969f2b878a8515f3` | `release` `sha256:2bbcd58718f4c371b3005c1e010880adf7e4821c71885cfd7dc7d8f739f70a78` |
| `pipeline.orchestrate` | orchestration | pipeline | `uv run ildivino pipeline complete --help` | `sha256:8ad9d314c999ec47717814503ea4d5a14d5f712a18c74fc366d61d0783e1b886` | `pipeline_state` `sha256:6e1774f1b2fdf399171356797fbde47209785f8990ab407e3fb5e8d702fb576d` |
| `ledger.verify` | provenance | ledger | `uv run ildivino ledger verify` | `sha256:f594ca3901e0a68124b79785d6f3238530c4f70a6f03a50456d3c45cd4512ae7` | `ledger_summary` `sha256:50be63d12fc488b17ed32915a10a7931b1ae91fd313fe3d86c72cad026bc03a5` |
| `supervision_exports.verify` | export | supervision_exports | `uv run ildivino supervision-exports verify --help` | `sha256:16fe0805c3c7e38903c2f2262d1210d99cec2054698d1af28ab0ab9f2e66c3b5` | `supervision_export` `sha256:c1d6369f7de5aeae976a6b41215b3a8d93424a80f2bf00459b42fea52ce7f5eb` |

`baseline_check(store)` runs every migration-scope path twice on fresh stores and checks:
coverage against `MIGRATION_SCOPE_PATHS`, deterministic repeatability, stored reference
identity match, reference blob presence, tolerance validity, and the failure probes below.
The report separates `structural` results from measured `resources` and records a
deterministic `structural_digest` plus a non-deterministic resource blob.

## Tolerance categories

Tolerances are stored as data in the manifest; units, comparison and limits are explicit,
not hidden constants.

| Category | Units | Comparisons | Required fields | Recording mechanism |
|---|---|---|---|---|
| `deterministic` | `digest` | `exact` | `category`, `unit`, `comparison`, `limit` (must be `0`) | Compare `digest_object(canonical_json(output))` exactly. |
| `stochastic` | `proportion`, `rate` | `abs_diff_lte`, `rel_diff_lte` | + `seed`, `min_samples` | Record seed, minimum sample count and observed rate; compare difference to limit. |
| `model_quality` | `score`, `points`, `accuracy` | `abs_diff_lte`, `rel_diff_lte`, `gte`, `lte` | + `metric` | Record metric name, evaluator contract, reference and observed scores; compare delta or threshold. |
| `performance` | `ms`, `seconds`, `bytes`, `MiB`, `records_per_second` | `abs_diff_lte`, `rel_diff_lte`, `gte`, `lte` | + `samples` | Record host, sample count, measured value with unit; compare relative/absolute limit. |

Default tolerances in the manifest: deterministic exact (`limit 0`); stochastic
`proportion` absolute difference `<= 0.05`, `seed 0`, `min_samples 100`; model quality
`points` absolute difference `<= 1.0` for `design_points`; performance `ms` relative
difference `<= 0.25` over `5` samples. A zero reference for relative performance tolerance
requires a zero observation; negative or out-of-range values are rejected.

## Failure and incomplete-metering semantics

Deterministic probe hooks and bounded subprocess probes implement these outcomes:

| Outcome | Status | Preserved state | Acceptance |
|---|---|---|---|
| Timeout | `timeout` | Records/blobs written before the timeout checkpoint remain immutable. | Not completed/accepted; failure event recorded. |
| Cancellation | `cancelled` | Records/blobs written before cancellation remain. | Not completed/accepted; failure event recorded. |
| Interruption | `interrupted` | Published artifact remains; completion marker is not written. | Not completed/accepted; failure event recorded. |
| Incomplete metering | `incomplete_metering` | Committed artifacts remain. | Not completed/accepted; missing measurements listed; no accepted outcome. |
| Unexpected action failure | `failed` | Prior records/blobs remain; error recorded. | Not completed/accepted; failure event recorded. |

Every outcome stores an immutable `runs` record with `outcome_digest`; timeout,
cancellation and interruption probes never write the action completion marker.
`run_subprocess_probe` exercises real OS-level timeout and cancellation on a bounded local
subprocess and records its outcome in the store.

## Limitations

- Deterministic local fixtures only. No browser rendering, network acquisition, model
  training, inference benchmarks or GPU/Colab execution on this host.
- The full reference dataset `ds_webui_20261229_14` is cited as provenance but not read or
  downloaded; the fixture is a bounded single-sample path check.
- Performance, stochastic and model-quality tolerances are recorded as data; measurements
  on authorised remote hosts remain outstanding and must follow `AGENTS.md` compute policy.
- Per R13, structural checks, resource measurements and principal-specific scientific
  outcomes are kept distinct.
- Per R14, the existing implementation remains the behavioural comparator until the H27
  replacement is accepted.

## CI-green requirement

H03 acceptance requires CI to be green on the baseline revision. CI was not green at
`dfd4595` (test collection failed with missing `tiktoken`); this baseline's repeatable
check must pass on the committed baseline revision, and the parent records the CI result.
Local verification:

```bash
uv run pytest tests/test_baseline.py -q
uv run ruff check src/il_conduttore/baseline.py tests/test_baseline.py
uv run python - <<'PY'
from pathlib import Path
import tempfile
from il_conduttore.baseline import baseline_check, capture_baseline
from il_conduttore.core import Store
with tempfile.TemporaryDirectory() as tmp:
    store = Store(Path(tmp) / "harness")
    capture_baseline(store)
    report = baseline_check(store)
    print(report["passed"], report["structural_digest"])
PY
```
