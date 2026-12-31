# Programme risk register

Programme ID `GOV-109` (issue #13). Depends on GOV-103. No human dependency.
Owners are roles (individuals are not named in `docs/`); closure evidence is
what retires a risk, not a date.

| ID | Risk | Evidence / source | Owner | Mitigation | Closure evidence |
|---|---|---|---|---|---|
| R-01 | Production readiness is unproven; architecture expansion could outrun demonstrated value | Independent assessment §1: "production readiness is unproven" | Technical owner | Baseline first; vertical slice before expanding training/model size | G4 qualification report with retained contract/safety/reliability/operational evidence (#70) |
| R-02 | Prior assessments are documentation-only — no independent code inspection or execution was performed | Assessment header evidence boundary | Technical owner | Re-verify against code and `uv run pytest -q` (138 passed at 2027-01-01) | G1 checklist evidence recorded on #1 |
| R-03 | Compute policy drift: unapproved training/quantization/local-download work could invalidate evidence | Programme GOV-105; assessment §1 | Technical owner | Single allowlist in `compute-provider-policy.md`; prohibitions in force pending H03 | H03 approval on #11; compliant-evidence audit (DIV-105) |
| R-04 | Evidence produced under prohibited compute used as if compliant | GOV-107 | Technical owner | Quarantine rules in `experiment-evidence-policy.md` | Evidence re-produced compliantly or gate-owner acceptance recorded |
| R-05 | Product scope creep before H02 approval | GOV-104 | Product owner | Draft scope in `product-scope.md`; exclusions enforced pending H02 | H02 approval on #8 |
| R-06 | Public/private boundary leak before H23 approval | GOV-108; repository recorded private | Repository owner | Default-private rule in `disclosure-policy.md` | H23 approval on #12; per-artefact publication approval |
| R-07 | Gate passes on date alone without evidence | Programme §11: "no gate passes because its milestone reached a target date" | Gate owner | `release-gate-ownership.md` decision rules | Gate decision recorded with evidence on epic issue |
| R-08 | Duplicate / orphaned work across the two repositories | GOV-103 | Technical owner | Single programme ID → issue map in `docs/roadmap/programme_issue_map.md` (158 rows) | Map re-checked against board at each gate |

Review: re-open this register at each gate (G1, G4, G5, G6). A risk is closed
only when its closure evidence above is recorded on the linked issue.
