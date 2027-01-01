# Governance

Status: governance artefacts tracked per document in the table below; each status and
human dependency applies per artefact, and a draft is not authoritative until its named
human dependency approves it.

Governance artefacts for Il-Conduttore, drafted against the 1 January 2027
implementation programme (`docs/assessments/2027-01-01_implementation_programme.md`,
§5.1 GOV-101–GOV-110) and the independent technical assessment
(`docs/assessments/2027-01-01_independent_assessment.md`). Where a document says
"DRAFT — pending approval", the named human dependency must approve it before it
is authoritative; until then the programme wording is the only binding source.
Statuses in the table are per-artefact, not directory-wide; programme IDs, issue numbers
and board references are historical identifiers from the private-phase 1 January 2027
programme and may not resolve publicly.

| Document | Programme ID / issue | Human dependency | Status |
|---|---|---|---|
| [programme-board.md](programme-board.md) | GOV-101 / #5 | H01 | Draft — board verified, access approval pending |
| [assessments-publication.md](assessments-publication.md) | GOV-102 / #6 | H23 | Draft — Conduttore side verified |
| [inventory.md](inventory.md) | GOV-103 / #7 | — | Verified — see `docs/roadmap/programme_issue_map.md` |
| [product-scope.md](product-scope.md) | GOV-104 / #8 | H02 | Draft — pending approval |
| [compute-provider-policy.md](compute-provider-policy.md) | GOV-105 / #11 | H03 | Draft — pending approval |
| [release-gate-ownership.md](release-gate-ownership.md) | GOV-106 / #10 | H02 | Draft — pending approval |
| [experiment-evidence-policy.md](experiment-evidence-policy.md) | GOV-107 / #9 | — | Published (no human dependency) |
| [disclosure-policy.md](disclosure-policy.md) | GOV-108 / #12 | H23 | Draft — pending approval |
| [risk-register.md](risk-register.md) | GOV-109 / #13 | — | Published (no human dependency) |
| [change-and-release-approval.md](change-and-release-approval.md) | GOV-110 / #14 | H02 | Draft — pending approval |
| [gate-g1-checklist.md](gate-g1-checklist.md) | G1 / #1 | H01, H02, H03, H23 | Checklist recorded — decision pending |
| [gate-g4-checklist.md](gate-g4-checklist.md) | G4 / #6 | H05, H13, H17, H19, H22 | Checklist recorded — decision pending |
| [harness-qualification-report.md](harness-qualification-report.md) | CON-446 / #73 | — | Interim — G4 evidence not yet retained |
| [workflow-qualification-report.md](workflow-qualification-report.md) | INT-534–INT-537 / #110–#113 | H09 | Pending — real outcomes not recorded |
| [production-release-candidate.md](production-release-candidate.md) | INT-629 / #145 | H20 | Not ready — go/no-go pending |
| [retention-and-deletion-policy.md](retention-and-deletion-policy.md) | INT-618 / #134 | H17 | Draft — pending approval |

Baseline verification for this set: `uv run pytest -q` → 138 passed;
`uv run ruff check src tests` → all checks passed (recorded 2027-01-01 in this checkout).
No training, quantization, model downloads or local generation benchmarks were run.
