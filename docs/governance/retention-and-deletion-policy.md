# Retention and deletion policy — DRAFT, pending H17 approval

Programme ID `INT-618` (issue #134). Status: draft for Product/privacy owner approval (H17). This
document proposes data classes, retention periods and legal-hold handling; it is not
authoritative and does not grant approval until H17 approves it. The repository implements
the logical mechanisms described below in `src/il_conduttore/security.py`; it cannot enforce
legal obligations or deletion of uncontrolled external copies.

Related: [threat model](../THREAT_MODEL.md), [implementation programme](../assessments/2027-01-01_implementation_programme.md).

## Scope and non-claims

- In scope: artifacts and evidence held in the local `Store` through `ArtifactRegistry`,
  approved artifact retention policies, lifecycle tombstones, artifact reuse controls and
  per-artifact legal holds.
- The retention mechanisms provide deterministic logical enforcement and audit events; they
  are not a promise of secure erasure from backups, exports, logs, derived models or other
  systems outside the store.
- Proposed periods below are placeholders for H17 decision, not approved commitments.
- Protected system kinds (`PROTECTED_SYSTEM_KINDS`, including `artifact_legal_holds`) are
  used for lifecycle and accountability records; they are not removed by artifact retention
  enforcement.
- Historical issue numbers and programme IDs are identifiers from the private-phase
  1 January 2027 programme and may not resolve publicly.

## Proposed data classes and retention periods

Artifact types are operator-selected strings declared in an approved policy; the example
types below are proposed labels, not a closed list.

| Data class | Example artifact types | Proposed max age | Proposed disposition | Notes |
|---|---|---|---|---|
| Transient tool output / workspace scratch | `tool_output`, `workspace_artifact` | 7 days | `delete` | Shortest practical window; no training or publication reuse. |
| Generated code and intermediate runnable output | `generated_code`, `candidate_code` | 30 days | `quarantine` | Quarantined before disposition; excluded from training reuse unless separately authorised. |
| Evaluation evidence and review packs | `evaluation_report`, `security_review_pack` | 180 days | `archive` | Retain for traceability; redact embedded secrets before storage. |
| Published release artifacts and provenance | `release_artifact`, `provenance_bundle` | 365 days | `archive` | Retain for release accountability. |
| Audit ledger and review records (outside artifact retention) | protected system kinds and security review records | 365 days proposed, subject to H17 | Not tombstoned by artifact enforcement | H17 must decide whether a separate policy applies; current artifact enforcement does not remove them. |

Allowed dispositions are `delete`, `quarantine` and `archive` (`RETENTION_DISPOSITIONS`).
A proposed policy applies to one or more artifact types and a single `max_age_seconds`
between 1 and 315,360,000; where multiple approved policies match an artifact type, the
shortest `max_age_seconds` (then `policy_id`) is evaluated first.

## Lifecycle and legal-hold workflow

1. **Propose** — `propose_retention_policy(store, principal, policy_id, *,
   artifact_types, max_age_seconds, disposition="quarantine", now=None)` records a
   `proposed` policy with `schema_version`, `policy_id`, `principal`, `artifact_types`,
   `max_age_seconds`, `disposition`, `content_digest`, `proposed_at`, `approved_by`,
   `approved_at` and `approval_note`. Proposals do not enforce and append the event
   `retention_policy.proposed` on creation.
2. **Approve or deny** — `approve_retention_policy(store, broker, reviewer_auth, *,
   owner, policy_id, approve, note="", now=None)` requires broker authentication and a
   reviewer distinct from `owner`; self-approval is denied with reason
   `self_approval_denied`. Only a `proposed` policy can be decided; status becomes
   `approved` or `denied`, the note is redacted, and `retention_policy.approved` or
   `retention_policy.denied` is appended.
3. **Evaluate** — `evaluate_artifact_retention(store, principal, artifact_id, *,
   registry=None, now=None)` evaluates the matching approved policy and any active legal
   hold. The result includes `legal_hold: bool`, `retention_expired`, `tombstoned`, `state`,
   `expires_at`, `policy_id`, `disposition` and `enforced_at`.
4. **Enforce** — `enforce_artifact_retention(store, principal, *, registry=None,
   now=None)` evaluates all artifacts and records immutable retention tombstones (under
   `retention_enforcements`) with event `artifact.retention.enforced`. It never tombstones
   an artifact under an active legal hold. The report contains `checked`, `enforced`,
   `expired`, `held` and `active`; held expired artifacts appear in `expired` and `held`
   but not in `enforced`. Already tombstoned artifacts are unchanged.
5. **Reuse control** — `check_artifact_reuse_controls` blocks reuse when
   `retention["retention_expired"]` is true or the state is `tombstoned`, yielding reason
   `retention_expired`; an expired artifact under legal hold therefore still fails reuse.
6. **Place a legal hold** — `place_artifact_legal_hold(store, principal, artifact_id, *,
   reason, registry=None, now=None)` validates principal and artifact ids, requires the
   artifact to exist, and requires a non-empty `reason` of at most 1000 characters. The
   stored reason is redacted. One hold record exists per artifact at
   `_safe_rid("legalhold", artifact_id)` under `ARTIFACT_LEGAL_HOLDS_KIND =
   "artifact_legal_holds"` (in `PROTECTED_SYSTEM_KINDS`). An active duplicate raises
   `Conflict`. The record stores `schema_version`, `artifact_id`, `principal`,
   `status: "active"`, redacted `reason`, `placed_at`, `placed_by`, `released_at: None`,
   `released_by: None` and empty `release_reason`; the event `artifact.legal_hold.placed`
   is appended.
7. **Release a legal hold** — `release_artifact_legal_hold(store, principal, artifact_id, *,
   release_reason="", now=None)` requires an existing active hold (else `NotFound`), sets
   `status: "released"`, `released_at`, `released_by` and redacted `release_reason`, and
   appends `artifact.legal_hold.released`.
8. **Read a legal hold** — `get_artifact_legal_hold(store, principal, artifact_id)` returns
   the record or raises `NotFound` when absent or mismatched.

### Evaluation state table

| Condition | `state` | `legal_hold` | `retention_expired` | `tombstoned` | Enforcement outcome |
|---|---|---|---|---|---|
| No matching policy, no active hold | `active` | false | false | false | `active` |
| Matching policy, not expired, no active hold | `active` | false | false | false | `active` |
| Matching policy, expired, no active hold | `expired` | false | true | false | Tombstoned (`enforced`) |
| Active legal hold, no matching policy, not tombstoned | `legal_hold` | true | false | false | Not expired; remains `active` in report |
| Active legal hold, not expired, not tombstoned | `legal_hold` | true | false | false | Remains `active` |
| Active legal hold, expired, not tombstoned | `legal_hold` | true | true | false | Listed in `expired` and `held`; not `enforced` |
| Released hold, expired | `expired` | false | true | false | Eligible for tombstoning on next enforcement |
| Retention tombstone recorded | `tombstoned` | bool from active hold | true | true | Unchanged; appears in `expired`, not `enforced` |

## Roles

| Role | Responsibility |
|---|---|
| Artifact owner / policy owner (`principal`) | Proposes retention policies, creates and owns artifacts, runs evaluation/enforcement and places/releases holds through the API. |
| Distinct reviewer (`approve_retention_policy`) | Authenticated via `PrincipalBroker`; approves or denies a proposed policy and must differ from the owner. |
| H17 — Product/privacy owner | Approves this policy, the proposed data classes, periods, dispositions and open decisions before authority. |
| Security owner (H13) | Approves security boundaries and the threat model; confirms reuse and isolation controls. |
| Legal / records custodian (to be named by H17) | Authorises legal holds and releases; names who may request `place_artifact_legal_hold` / `release_artifact_legal_hold` and required reasons. |
| Audit / operations operator | Verifies ledger events and retention enforcement reports; does not approve policy on H17's behalf. |

## Open H17 decisions

- Which concrete artifact types map to each data class, and the final retention periods and
  dispositions for each class.
- Whether audit ledger, review records and other protected system kinds require a separate
  retention period and how that period interacts with this policy.
- Who is authorised to place and release legal holds, what reasons are acceptable, and
  whether releases require a second human approval.
- Retention behaviour for uncontrolled exports, backups, derived models and training
  reuse (#135), which are outside artifact tombstoning.
- Whether `delete` disposition requires secure erasure beyond the logical tombstone record.
- Whether any proposed period must be shortened or lengthened for privacy or legal duties.

## Approval

Pending H17 (Product/privacy owner) approval. Until approved, this draft is a proposal and
does not establish an approved retention schedule; the repository mechanisms alone do not
constitute H17 approval.
