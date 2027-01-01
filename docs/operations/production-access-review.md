# Production access review — TEMPLATE, pending H13 sign-off

Programme ID `INT-624` (issue #140). Status: template. The review pack records redacted account data and
deterministic least-privilege findings for human review; H13 (Security owner) approval and
human sign-off by the production owner and security lead remain pending. This template
does not grant production access or approve permissions.

Related: [threat model](../THREAT_MODEL.md), [deployment security assessment](deployment-security-assessment.md), [retention and deletion policy](../governance/retention-and-deletion-policy.md).

## API contract

`create_production_access_review(store, principal, *, review_id, environment, accounts,
now=None)` stores a redacted review record with status `pending_human_review`,
`required_signoffs: ["production_owner", "security_lead"]`, `reviewed_by: None`,
`reviewed_at: None`, `account_count`, `findings`, `finding_count` and
`least_privilege_confirmed: False`. Findings never change the status; approval requires
real human sign-off.

Each `accounts` entry must be a mapping with non-empty string `account` and `role` (else
`ValidationError`). Sensitive raw keys (`credential`, `password`, `secret`, `token`,
`api_key`, `private_key`) and redacted values are handled by the redaction path before
storage.

## Account schema

| Field | Required | Shape / validation |
|---|---|---|
| `account` | yes | Non-empty string identifying the account; normalized case-insensitively and stripped for duplicate detection. |
| `role` | yes | Non-empty string role name. |
| `permissions` | no | If present, must be an iterable (not a string/bytes) of strings. Empty or absent triggers `permissions_not_declared`. |
| `mfa_enabled` | no | Boolean. `False` triggers `mfa_disabled`; for `account_type == "human"`, not `True` triggers `mfa_not_confirmed`. |
| `account_type` | no | String such as `human` or `service`; controls the human MFA confirmation rule. |

## Least-privilege finding codes

Findings are deterministic, sorted by `(account, code)`, shaped as `{"account": str,
"code": str, "severity": "high" | "medium", "message": str}`.

| Code | Severity | Rule |
|---|---|---|
| `embedded_secret_material` | high | Account mapping contains a sensitive raw key name (`credential`, `password`, `secret`, `token`, `api_key`, `private_key`) or its redacted value appears in the supplied data. |
| `privileged_role` | high | `role` lower contains `admin`, `owner`, `root` or `superuser`. |
| `permissions_not_declared` | medium | `permissions` is missing or empty. |
| `wildcard_permission` | high | Any permission contains `*` or its lower form is `all`, `full` or `admin`. |
| `mfa_disabled` | medium | `mfa_enabled` is `False`. |
| `mfa_not_confirmed` | medium | `account_type == "human"` and `mfa_enabled` is not `True`. |
| `duplicate_account` | high | Two or more accounts share the same normalized (case-insensitive, stripped) `account`. |

## Review record and sign-off (to be completed by humans)

- Review / environment ID: _TBD_ · Principal: _TBD_ · Date: _TBD_
- Accounts reviewed (source system export): _TBD_
- Findings and remediation decisions: _TBD_
- Least-privilege confirmation: _TBD_ (pending; helper records
  `least_privilege_confirmed: False`)
- H13 Security owner sign-off reference: _TBD_ (recorded on the issue, not in this
  template)
- Production owner sign-off: _TBD_ (required; pending)
- Security lead sign-off: _TBD_ (required; pending)

Status while any item above is `_TBD_`: **pending_human_review — not approved**.
