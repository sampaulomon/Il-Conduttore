# Compute-provider policy — DRAFT, pending H03 approval

Programme ID `GOV-105` (issue #11). Status: draft for Technical owner approval
(H03). This is the single authoritative allowlist covering training, evaluation
and serving; no other document may grant compute permission.

## Allowlist (draft)

| Activity | Permitted environment | Condition |
|---|---|---|
| Unit / architecture tests, static checks | Local CPU (`uv run pytest -q`, `uv run ruff check src tests`) | No model, no network model access |
| Generation via ProxyCLIAPI | ProxyCLIAPI only, via environment variables | Secrets only via env vars; never echoed, committed or logged |
| Static documentation / assessment work | Local, no compute | No training or generation |

## Prohibited

- Training, fine-tuning and quantization, in any environment.
- Local MLX or other local model downloads.
- Local generation benchmarks.
- Any compute path not listed above, including unlisted providers for
  training, evaluation or serving.

## Rationale / sources

The independent assessment (`docs/assessments/2027-01-01_independent_assessment.md`,
§1) states production readiness is unproven and recommends establishing a
trustworthy baseline before expanding training or model size. Prohibition
entries above mirror the `Verification` prohibition recorded on programme
issues (e.g. #8: "Prohibited: training, benchmarks, quantization and model
downloads").

## Decision required

H03 (Technical owner) to approve or amend this allowlist on issue #11.
Until approval, the prohibitions above are treated as in force for all
programme work in this checkout.
