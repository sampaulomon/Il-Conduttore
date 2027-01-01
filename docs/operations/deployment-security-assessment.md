# Deployment security assessment — TEMPLATE, pending H19 and deployment operator sign-off

Programme ID `INT-622` (issue #138). Status: template. A completed assessment requires real-environment
evidence, independent security review (H19) and deployment operator / security lead
sign-off. This template and the repository helper do not grant approval, certify security
or replace human/operator evidence.

Related: [threat model](../THREAT_MODEL.md), [retention and deletion policy](../governance/retention-and-deletion-policy.md), [production access review](production-access-review.md).

## Purpose and non-claims

`build_deployment_security_assessment` records the deployment facts supplied by an
operator, validates required input presence, computes deterministic findings and leaves the
assessment pending human sign-off. It never self-attests approval: `required_signoffs` is
`["deployment_operator", "security_lead"]` and `signed_off_by` starts empty.

## Required inputs

`build_deployment_security_assessment(store, principal, *, assessment_id, release_id,
deployment_profile="single_node_library", deployment_inputs=None, now=None)` accepts only
these deployment profiles: `single_node_library`, `local_sandbox_worker`, `remote_worker`.
Inputs are stored as a redacted mapping. Each required item must be present and not `None`
or `""`; otherwise it is listed in `missing_inputs` and `checklist` status is `missing`
(else `evidence_provided`).

| Required input | Expected evidence | Example acceptable value |
|---|---|---|
| `network_egress` | Declared egress route/allowlist for the deployment. | `proxy-only allowlist` |
| `secrets_backend` | Secret manager/backend in use. | `vault` |
| `storage_encryption` | Encryption at rest arrangement. | `aes-256 at rest` |
| `trace_redaction_enabled` | Boolean confirmation that trace/log redaction is active. | `true` |
| `workspace_base` | Dedicated per-deployment workspace root. | `/srv/il-conduttore/workspaces` |
| `operator` | Named deployment operator. | _TBD_ |
| `environment` | Environment identifier. | `production` |

## Validation and finding codes

Findings are deterministic, sorted by `(code, item)`, shaped as `{"item": str, "code": str,
"severity": "high" | "medium", "message": str}` with a matching `finding_count`. Only
provided values are evaluated; missing inputs are reported through `missing_inputs` and the
checklist.

| Code | Severity | Rule |
|---|---|---|
| `network_egress_unrestricted` | high | `network_egress` lower contains `allow all`, `allow-all`, `unrestricted`, `any`, or the value is `True` / `*`. |
| `secrets_backend_insecure` | high | `secrets_backend` lower is/contains `none` or `plaintext`. |
| `secrets_backend_weak` | medium | `secrets_backend` lower is/contains `env` or `environment`. |
| `storage_encryption_missing` | high | `storage_encryption` lower is/contains `none`, `off`, `disabled`, `plaintext` or `unencrypted`. |
| `trace_redaction_disabled` | high | `trace_redaction_enabled is not True`. |
| `workspace_base_shared` | high | `workspace_base` stripped is one of `/`, `/tmp`, `/var/tmp`, `.`. |

## Status transitions

| Condition | Status |
|---|---|
| One or more required inputs missing | `incomplete_inputs` |
| No missing inputs and at least one finding | `findings_require_remediation` |
| All required inputs present and no findings | `pending_operator_signoff` |

Findings never produce an approved status. Remediation is verified separately and human
sign-off remains required after findings are resolved.

## Independent review checklist

`create_independent_security_review_request(store, principal, *, review_id, commit_sha,
scope="harness tool-execution security programme", evidence_refs=(), now=None)` produces
the in-repo evidence pack with `review_checklist` covering:

1. Assets and trust boundaries.
2. Authorization, default deny, grants and withdrawal.
3. Path, network and sandbox boundaries.
4. Credential, redaction and trace safety.
5. Retention, legal hold and deletion.
6. Tenant and user isolation, and training reuse controls.
7. Deployment auth and production access boundaries.
8. Findings remediation and the release gate.

The request status is `pending_independent_review` with required sign-off
`independent_security_reviewer`. `build_security_assurance_pack` assembles related
evidence; neither helper supplies an independent decision.

## Assessment record and sign-off (to be completed by humans)

- Assessment / release ID: _TBD_ · Deployment profile: _TBD_ · Environment: _TBD_
- Principal / operator: _TBD_ · Date: _TBD_
- Evidence references (deployment config, redaction evidence, storage/network checks): _TBD_
- Findings and remediation evidence: _TBD_
- H19 independent security review decision reference: _TBD_ (recorded on the issue, not
  in this template)
- Deployment operator sign-off: _TBD_ (required; pending)
- Security lead sign-off: _TBD_ (required; pending)

Status while any item above is `_TBD_`: **pending — not approved**.
