# Tooling: CI/QA programme (CON-702..708, INT-701..705)

Status: CI/QA checks implemented under `scripts/ci/`. Gates that need a private
environment or a human decision fail closed with exit code 2 (BLOCKED) until that input
exists.

Every check is a runnable script under `scripts/ci/`, invoked from
`.github/workflows/tooling.yml` (and orchestrated for pull requests by
`scripts/ci/pr_verify.py`).  Checks run against throwaway stores and
synthetic fixtures — they never touch a private environment, train, or
download models.  Gates that need a real private environment or a human
decision fail closed with exit code 2 (BLOCKED) until that input exists.

| Issue | Check | Script | Gate |
|---|---|---|---|
| #15 | Harness test baseline recorded (outcomes + skips) | `scripts/ci/baseline.py` | pytest |
| #149 | Pull-request verification | `scripts/ci/pr_verify.py` | lint, format, tests, all checks below |
| #150 | Manifest compatibility (schema, versions, downgrades, removals) | `scripts/ci/manifest_compat.py` | `principals/*/manifest.json` |
| #151 | Authorization regression (verification, withdrawal, approver) | `scripts/ci/authorization_regression.py` | `release.adopt_release` |
| #152 | Lifecycle regression (suspend, rollback, history) | `scripts/ci/lifecycle_regression.py` | `release` lifecycle |
| #153 | Persistence compatibility (reopen, breaking-change migration) | `scripts/ci/persistence_compat.py` | `Store` + migrations |
| #154 | Context integrity (restrictions survive canonical round-trip) | `scripts/ci/context_integrity.py` | canonical JSON |
| #155 | Secret exposure (keys, tokens, private keys, credential assignments) | `scripts/ci/secret_scan.py` | tracked files |
| #156 | Private release qualification (evidence bundle + authorized approver) | `scripts/ci/release_qualification.py` | BLOCKED without H12 private env |
| #157 | Contract compatibility matrix (stable vs candidate) | `scripts/ci/contract_matrix.py` | `verify_release` |
| #158 | Immutable release manifest validation (digest, schema, supersedes) | `scripts/ci/release_manifest_validate.py` | release manifests |
| #159 | Staging deployment qualification | `scripts/ci/staging_qualification.py` | BLOCKED without H12; `--dry-run` local |
| #160 | Rollback qualification (prior approved release restored) | `scripts/ci/rollback_qualification.py` | `rollback_adoption` |
| #161 | Promotion approval controls (explicit go, production only) | `scripts/ci/promotion.py` | BLOCKED without H20 approval |

## Exit codes

- `0` — checks passed.
- `1` — a check failed.
- `2` — BLOCKED on a human decision or private environment (see the table).

## Running locally

```sh
uv run python scripts/ci/pr_verify.py
uv run python scripts/ci/baseline.py --output artifacts/ci-baseline.json
uv run python scripts/ci/manifest_compat.py --base-ref origin/master
uv run python scripts/ci/staging_qualification.py --dry-run
```
