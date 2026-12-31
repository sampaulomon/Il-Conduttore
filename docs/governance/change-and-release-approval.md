# Change and release approval process — DRAFT, pending H02 approval

Programme ID `GOV-110` (issue #14). Depends on GOV-106. Status: draft.

## Approval boundaries

- **Docs / governance changes** (including `docs/governance/**`): author may
  commit on their checkout; approval of the *policy itself* follows the human
  dependency of that policy (H02/H03/H23 as recorded per document).
- **Code changes:** must pass `uv run pytest -q` and `uv run ruff check src
  tests` (`AGENTS.md`) before review; no code change is released by a gate
  decision alone.
- **Scope changes:** any capability outside `product-scope.md` requires a
  change record and H02 approval.
- **Compute changes:** any new compute path requires amendment of
  `compute-provider-policy.md` and H03 approval.
- **Publication changes:** any public disclosure requires H23 approval per
  `disclosure-policy.md`.

## Release process

1. A release candidate is identified only after its preceding gate has passed
   with recorded evidence (see `release-gate-ownership.md`).
2. The candidate's evidence (tests, audits, artefacts) is recorded on the
   release issue before any go/no-go decision.
3. Go/no-go is decided by the Product owner (H20 for the production release
   candidate, #145); unresolved risks from `risk-register.md` are explicitly
   accepted or the decision is no-go. A no-go is a valid outcome and is
   recorded, not retried silently.

## Decision required

H02 (Product owner) to approve this process on #14, including who may
approve each boundary above.
