# User feedback collection (INT-602, #116) — DRAFT

Status: draft. Collection may not start until **H17** (Product/privacy
owner) approves the privacy and retention handling below. No personal
data is collected under this draft alone.

## What is collected, and why

Structured feedback on three axes, one record per task outcome (see
`beta-outcomes.md` for the outcome record schema):

| Axis | Fields | Purpose |
|---|---|---|
| Quality | `first_pass_accepted`, `refined_quality`, free-text reason code | First-pass vs refined measurement (#118, #119) |
| Usability | `interventions[]` (type, count), `abandoned`, abandonment reason | Intervention frequency (#120) |
| Failure | `failure_category` (`model:…` / `runtime:…` / `provider:…` / `data:…` / `usability:…`), evidence link | Recurring-failure analysis (#121) |

Free text is optional, capped, and never required to close a task.
Identity is a cohort pseudonym, never a name or email, in the metrics
store. Retention period and deletion procedure are **TBD pending H17**;
until then feedback is stored only in the local, non-production beta
workspace.

## Collection points

1. Task completion (accept / refine / abandon) — structured fields above.
2. End-of-session prompt, at most once per session: quality, usability
   and failure ratings, each with a reason code.
3. Failure report: category + what the user expected, filed from the
   task view, linked to the task id.

## Privacy controls (to be confirmed by H17)

- Purpose limitation: beta evaluation only; no training reuse without
  separate permission (see INT-621).
- Retention: `_PROPOSED_` 90 days after cohort end, then deletion;
  confirm or replace before launch.
- Minimisation: no raw prompts, files or credentials in feedback.
- Access: cohort administrators only; exports de-identified.

## Acceptance evidence

Structured quality, usability and failure feedback available for every
cohort task — demonstrated by a sample export validated against
`scripts/ops/beta_metrics.py`, after H17 approval. Until then this
document is a draft and the issue is Blocked.
