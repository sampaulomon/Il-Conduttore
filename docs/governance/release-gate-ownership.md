# Release gate ownership — DRAFT, pending H02 approval

Programme ID `GOV-106` (issue #10). Depends on GOV-104. Status: draft.

## Gates and owners

Per programme §11 (and `docs/MASTER_PLAN.md`), gates are evidence gates, not
date milestones: a gate passes only when its evidence is complete and required
human approvals are recorded.

| Gate | Owner (role) | Human dependencies | Evidence required before pass |
|---|---|---|---|
| G1 — Engineering baseline acceptance | Technical owner | H01, H02, H03, H23 | Checklist in `gate-g1-checklist.md`; all child work packages GOV-101–GOV-110 and CON-101–CON-110 evidenced |
| G4 — Harness qualification | Technical owner | See #70 dependencies (CON-408, CON-418, CON-430, CON-434, CON-436–CON-445) | Contract, safety, reliability and operational evidence retained (`harness-qualification-report.md`) |
| G5, G6 | Technical owner | As recorded on their epic issues | As recorded on their epic issues |

## Decision rules

- Only the named gate owner records pass/fail. The owner may not be the sole
  author of the evidence being accepted.
- Blocking findings remain open or are explicitly rejected by the gate owner;
  they are never closed by silence.
- A gate decision is recorded on its epic issue with evidence references and
  human-approval references, before the issue is closed.

## Decision required

H02 (Product owner) to confirm the role assignments above and name the
individuals holding the Technical owner / Product owner / Repository owner
roles (the repository names roles only; no individuals are named in
`docs/`). Individual names must be recorded on #10 before this document is
authoritative.
