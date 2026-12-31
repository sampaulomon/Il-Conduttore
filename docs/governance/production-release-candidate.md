# Production release candidate — not ready for go/no-go

Programme ID `INT-629` (issue #145). Human dependency H20 (Product owner:
explicit go/no-go decision).

## Current position

No release candidate has been identified, and no production release evidence
(tests, audit, artefacts) has been recorded for a candidate in this
repository. Gate G4 (#70) is not qualified (see
`harness-qualification-report.md`), and the governing policies are drafts
pending H02/H03/H23 approval. A go/no-go decision now would have no evidence
to decide on.

## What H20 needs before deciding

1. A named release candidate with its test/audit evidence recorded on #145.
2. Gate G4 passed with retained qualification evidence.
3. Unresolved risks from `risk-register.md` listed, with explicit acceptance
   or a no-go decision.

Until then #145 is blocked on the H20 go/no-go decision, which can only be
taken once 1–3 exist.
