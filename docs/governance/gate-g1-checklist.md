# G1 — Engineering baseline acceptance: checklist evidence

Programme gate G1 (issue #1). Owner: Technical owner. Human dependencies:
H01, H02, H03, H23. A gate passes only when evidence is complete and required
human approvals are recorded (programme §11).

| Checklist item | Evidence | Status |
|---|---|---|
| Both repositories inspected independently | Independent assessment published in this repo (`docs/assessments/2027-01-01_independent_assessment.md`); its header states it was documentation-only — no independent code inspection or execution | Partial — re-inspection required |
| Existing verification results recorded | `uv run pytest -q` → 138 passed; `uv run ruff check src tests` → clean (this checkout, 2027-01-01) | Recorded for this repo |
| Outstanding defects mapped to issues | Programme map covers 158 items; defect mapping is the work of child issues CON-101–CON-110 | In progress |
| Compute policy reconciled | Draft allowlist in `compute-provider-policy.md` | Pending H03 |
| Experimental evidence classified | Policy in `experiment-evidence-policy.md`; prior evidence re-classification is DIV-105 (Il-Divino) | Pending |
| Public/private boundary approved | Draft in `disclosure-policy.md` | Pending H23 |
| Initial release objective agreed | Draft scope in `product-scope.md` | Pending H02 |
| Existing work reconciled against new backlog | `docs/roadmap/programme_issue_map.md` (158 rows) | Recorded |

**Decision:** not made. The gate owner must record pass/fail on #1 with human
decision references; blocking findings remain open or are explicitly rejected.
