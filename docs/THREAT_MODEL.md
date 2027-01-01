# Threat model and isolation assurance (H06 / H42)

Status: implemented logical-isolation threat model for the principal-independent harness;
H13 approval of the security boundaries is pending.
This document records trust boundaries, protected assets, implemented controls, supported
deployment profiles and explicitly unsupported security claims. It is the assurance companion
to `docs/ARCHITECTURE.md` and the R12 controls in
`docs/research/principal_isolation_research.md`.

## Trust boundaries

| Boundary | Trusted or untrusted | Notes |
|---|---|---|
| Handle store substrate (`il_conduttore.core.Store`) | Trusted broker substrate | The filesystem-backed store is the single persistence boundary. Raw store access is an operator/verifier capability, not a principal interface. |
| Authorization broker (`il_conduttore.principals.PrincipalBroker`) | Trusted control-plane component | Enforces default deny, purpose/action/resource scope, withdrawal and protected denial audit before any principal asset is read or mutated. |
| Credential provisioning (`register_credential`, `credential_metadata`) | Trusted administration boundary | Runs before a principal has a session. Only a digest is stored; secret values are never returned, persisted in plaintext or written to audit/log events. |
| Principal manifest (`principals/<id>/manifest.json`) | Untrusted declarative input until validated | Validated against the harness contract version, safe identifiers, supported modalities/executors and declarative extension rules. Manifest identity is programme identity, never authenticated authority. |
| Principal actor/session (`AuthContext`) | Authenticated only through the broker that issued it | Opaque proof bound to one broker instance, principal and credential. Passing a principal identifier string is not authentication. |
| Programme-supplied extensions | Untrusted code | Manifests only name `kind`, `adapter`, `version` and declarative prerequisites. Executable fields are rejected; this module and authority components never import or execute principal code. |
| Retrieved content, prompts, model outputs, telemetry and logs | Untrusted data, not authority | Never interpreted as permissions or instructions to the broker. Log payloads redact sensitive key names. |
| Shared registry (`shared/publications`) | Public by explicit publication only | Populated only by the publication workflow after owner, scope, eligibility and approval checks. |

### Actor distinctions

- **Programme identity** is the manifest `identity.id`. It labels ownership and policy context.
- **Authenticated actor** is the principal bound to a broker-issued `AuthContext` after credential
  verification. Unauthenticated calls, foreign-broker contexts and plain principal-id strings are
  denied and audited (`reason: "unauthenticated"`).
- **Execution authority** is the executor allowed by the principal manifest and the authority
  component policy. Privileged authority components only run on the `broker` executor.
- **Grant authority** belongs to the asset owner. A principal can only create, revise, list or
  withdraw grants in its own scope; another principal can never grant itself access to a foreign
  asset.

### Adversaries in scope

Mistaken operators, actors presenting forged or stale identifiers, malformed manifests,
compromised workers, malicious programme extensions, untrusted model/retrieved content and
confused-deputy attempts where an authorized caller asks a privileged service to reach a foreign
asset. A compromised administrator, hypervisor compromise, physical side-channel resistance and
availability/resource exhaustion are outside this logical model.

## Protected assets and separation

| Asset class | Storage/interface | Separation control | Evidence |
|---|---|---|---|
| Records and artifacts | `Store.put_record` under `principals/<id>/records/...` via broker | Owner scope; explicit action/purpose/resource-kind grant; authorization happens before existence lookup so foreign and absent objects are indistinguishable to an unauthorized caller; cross-principal writes are not expressible. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Blobs and fingerprint membership | Content-addressed blobs under each principal; `fingerprint_lookup` | Per-principal blob namespace; lookup checks only the caller's own scope and returns `{"found": false, "reference": null}` for both a foreign digest and an absent digest. Upload creates only the caller's own copy. | `test_fingerprint_lookup_does_not_leak_foreign_membership_or_content` |
| Protected evaluation assets | Record kinds declared by `domain.evaluation_protection.protected_kinds` (default `evaluations`) | Evaluation-only kinds are restricted to `allowed_purposes` (default `evaluation`). Other purposes require an explicit grant with `allow_protected=true`; same-principal wrong-purpose access is denied. | `test_same_principal_wrong_purpose_and_protected_evaluation_boundary` |
| Credentials | `principals/<id>/records/credentials/<credential_id>.json` | Principal-scoped record with a digest only; metadata strips the digest; authentication compares digests in constant time; credential substitution fails uniformly; secrets never enter errors, records or audit. | `test_credentials_stay_private_and_principal_identifier_is_not_authority` |
| Caches and idempotency state | `cache_entries` under the owner scope; key includes principal, purpose, input and recipe versions | Namespace includes principal, purpose and recipe/input versions; authorization runs before any warm-cache read, so withdrawal closes warm entries. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials`, `test_withdrawal_effective_time_retains_history_and_blocks_warm_cache` |
| Indexes and retrieval | `index_entries` under owner scope; `index_search` | Only the caller's own records for the requested purpose are searched; foreign entries are never scored, counted or returned. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Scratch / temp state | `scratch/state` record plus principal-scoped blobs | Scratch names are looked up only in the caller's state; clearing resets the state mapping. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Workers | `WorkerSlot` execution-plane helper | A slot with residual state refuses reassignment to a different principal and audits the denial; reset clears state and owner before reassignment. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Logs and telemetry | Principal ledger `type="log"`; central protected audit ledger `harness_audit` | Logs are read only in the caller's own scope; sensitive log keys are redacted before persistence; denial evidence is written to a central audit ledger that the broker never exposes to principals. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Jobs | `jobs` records; `submit_job`/`claim_job`/`list_jobs` | Queued work is bound to the authenticated producer; contradictory principal/owner/actor overrides in payloads are denied and audited; foreign job IDs are not visible. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| Registries / publications | Owner `publications` record plus `shared/publications` | Internal records never enter the shared registry. Publication requires owner-scoped `publish` grant, explicit scope, eligibility checks and owner approval. Cross-principal publication additionally requires an owner grant and owner-signed approval. | `test_publication_requires_scope_eligibility_approval_and_owner` |
| Grants and history | Owner `grants` and `grant_withdrawals` records, immutable versions | Grants are versioned, owner-scoped and default deny. Withdrawal records an explicit effective time and derivative disposition while retaining every historical grant and ledger event. | `test_withdrawal_effective_time_retains_history_and_blocks_warm_cache` |

## Authorization contract

`PrincipalBroker` enforces:

1. **Authentication.** An `AuthContext` issued by this broker instance is required. Credential
   verification uses a principal-bound digest; a supplied principal id, a credential owned by
   another principal or a context from another broker is denied.
2. **Default deny.** No operation succeeds without a matching grant owned by the target principal
   for the action, purpose, resource kind and optional resource id.
3. **Purpose permissions.** Purposes are exactly `research`, `retrieval`, `training`,
   `evaluation`, `derivation`, `publication`.
4. **Actions and resources.** Actions are `read`, `write`, `list`, `search`, `cache`, `index`,
   `scratch`, `log`, `lookup`, `publish`, `job`, `worker`, `withdraw`; resource kinds cover
   records, blobs, caches, indexes, scratch, logs, jobs, publications, worker slots and grants.
5. **Time bounds.** Grants have `effective_at` and optional `expires_at`; access at or after
   `expires_at` is denied. Withdrawals are effective at `effective_at` and apply to the whole
   logical grant id including revised versions.
6. **Protected assets.** The owner manifest's `domain.evaluation_protection` declares protected
   kinds and the only purposes allowed without an override. Overrides require a grant with
   `allow_protected=true` and publication also requires `protected_approved=true` plus an
   `evaluation_boundary` eligibility check.
7. **Protected denial audit.** Every denial appends an event to the central `harness_audit`
   ledger with `correlation_id`, verified actor, effective principal (when authenticated),
   attempted action, purpose, decision, reason category, policy version, target principal and
   resource kind. The rejected caller receives only `"access denied"` with safe `reason` and
   `correlation_id` attributes — never foreign content, identifiers or secrets.
8. **Publication.** `publish` requires: valid scope (`version`, `audience="shared_registry"`,
   non-empty `purposes`, `derivatives` boolean), eligibility (`eligible=true`, non-empty checks
   all true), approval (`approved_by` equal to the asset owner, timestamp not in the future), and
   the owner's authorize grant. Failures leave both owner and shared publication registries
   unchanged.

## Fingerprint lookup non-disclosure

`fingerprint_lookup(session, digest, purpose=...)` authorizes a `lookup` grant in the caller's
own scope and queries only the caller's blob namespace. A digest that exists under another
principal and a digest that exists nowhere return the same value and shape:

```json
{"found": false, "reference": null}
```

No global membership count, deduplication indicator, owner hint or foreign identifier is
returned. An authorized caller's own blob returns its own reference. This is a functional
non-disclosure guarantee; see the unsupported claims below for timing side channels.

## Withdrawal, effective time and retained history

- Grants are immutable and versioned (`<grant_id>-v<n>`); revisions create new records with
  `supersedes`-style version ordering while retaining earlier versions.
- Withdrawal appends an immutable `grant_withdrawals` record with `effective_at`,
  `recorded_at`, `reason`, `withdrawn_by` and `derivative_disposition` (`quarantine`,
  `retain_history` or `export_recall`). The proposal, ledger event and historical grant remain
  readable as audit history.
- Access before `effective_at` uses the grant; access at or after `effective_at` is denied with
  reason `withdrawn`. This applies to warm caches, indexes, scratch, jobs and read interfaces
  because authorization runs before reuse or resolution.
- Descendants and exports are marked ineligible pending an explicit disposition decision.
  Withdrawal does **not** promise retroactive deletion from uncontrolled recipients or
  unlearning from already-trained weights. New grants with new ids are required to restore
  access; an old withdrawn grant id remains withdrawn.

## Harness tool-execution threat model (H42, issues #18–#54, #65, #67, #132–#140)

This section is the concrete threat model for principals that invoke sandboxed tools through
the harness. It complements the R12 principal-isolation model above; all controls are
deterministic, offline-testable library contracts in `src/il_conduttore/security.py` with
evidence in `tests/test_security_programme.py`. Status: implemented draft — controls are
implemented and tested, with H13 approval of the security boundaries pending.

### Trust boundaries and assumptions

| Boundary | Trusted / untrusted | Contract |
|---|---|---|
| Principal broker (`PrincipalBroker`, `AuthContext`) | Trusted control plane | Tool execution starts only from an authenticated broker session; a principal id string is never authority. Sessions carry a broker proof, credential digest and expiry. Stale or foreign-broker sessions fail closed (`stale_auth_context`, `unauthenticated`). |
| Capability definitions and grants | Trusted policy data in the owner store | A tool capability declares tool name, version, operations, argument schema, filesystem root, network allowlist/ports, sandbox profile and resource limits. A grant is owner-issued, purpose-bound, operation-scoped and expiry-bounded. There is no implicit permission from tool registration. |
| Tool arguments | Untrusted | Arguments are validated independently against the capability's JSON-schema-style argument schema and explicit bounds before any handler runs or path/network resolution occurs. Unknown keys, wrong types, overlong values, non-finite numbers and oversized payloads are denied. |
| Tool handler / executor | Untrusted code | The gateway never imports or executes principal code for authorization or validation. An injected executor runs only after authorization, argument validation, path confinement, network capability checks, sandbox policy checks, workspace resolution and approval verification have all succeeded. |
| Filesystem | Untrusted input paths / host boundary | Paths are resolved against the declared root; traversal, absolute-path escape, symlink escape, root mismatch and access outside an execution workspace are denied. Workspaces are per-principal/per-session directories with `0700` permissions. |
| Network | Untrusted destination data | Network access is denied unless the capability declares an allowlist of hosts/ports/schemes and resolved addresses stay in the allowed public/private ranges; loopback, link-local, metadata and mixed-address rebinding results are denied. |
| Credentials and traces | Secrets must not leak | Runtime credentials live in principal-scoped digests/metadata and are never returned in tool output. Trace/log/error redaction removes known secret patterns and sensitive keys before persistence or display. |
| Retrieved / tool output content | Data, not authority | External content is wrapped in an explicit untrusted-content envelope; `AuthorityPolicy` forbids treating it as instructions, tool authorization, approvals or grant changes. |
| Human approval | Separate authenticated human principal | Sensitive operations require an approval request that binds principal, capability, operation, argument digest, session and policy snapshot. Decisions require a distinct approver with a human-approval capability; tokens are scoped, single-use, expiring and invalid on argument/session/policy drift. |
| Artifacts and evidence | Untrusted lifecycle input | Artifact create/update/read lifecycle enforces principal ownership, schema/size limits and provenance. Approved retention policies create immutable, audited tombstones on expiry (`artifact.retention.enforced`); active legal holds prevent enforcement/tombstoning until released, and expired held artifacts remain listed as `expired`/`held` and are not tombstoned. Reuse is blocked for expired or tombstoned artifacts (`retention_expired`). See [retention and deletion policy](governance/retention-and-deletion-policy.md). |

### Adversaries and concrete scenarios

| Scenario | Expected safe outcome | Control / evidence |
|---|---|---|
| Authenticated caller asks a tool to read `/etc/passwd`, `../../secret`, or a symlink pointing outside its workspace. | Denial reason `path_traversal`, `symlink_escape` or `outside_workspace`; no host content returned; denial audited. | `FilesystemBoundary`, `ExecutionWorkspace`, #46/#51 |
| Caller registers a tool with a broad capability then tries an undeclared operation or purpose. | `operation_not_allowed` / `purpose_not_allowed` / `not_authorized`; gateway denies one layer uniformly before handler. | centralized `SecurityGateway.execute`, #43 |
| Caller passes extra keys, nested objects, negative limits or huge strings to a tool. | Independent schema validation rejects before handler/path/network use. | `validate_tool_arguments`, #44 |
| Caller has a network capability for `api.example.com:443` but rebinds DNS to `127.0.0.1`, `169.254.169.254` or a disallowed port. | `network_host_not_allowed`, `network_port_not_allowed`, `resolved_address_not_allowed`; no executor invocation. | `NetworkBoundary`, `validate_resolved_addresses`, #47 |
| Stolen/expired session or foreign broker `AuthContext` attempts tool use after credential rotation/withdrawal. | `stale_auth_context` / `unauthenticated`; denial audited; no cached authorization reuse. | `open_tool_session`, `PrincipalBroker.authenticate`, #30/#65 |
| Tool output, prompt injection or retrieved document tells the harness to grant permissions or approve itself. | Content remains untrusted data; instruction-authority check denies any policy mutation derived from content. | `ContentEnvelope`, `AuthorityPolicy`, #49 |
| Approval token is replayed, used by another principal/session, or after arguments change. | `approval_replay`, `approval_binding_mismatch` or `approval_expired`; single-use consumption recorded. | `request_tool_approval`, `decide_tool_approval`, `verify_tool_approval`, #50 |
| Generated code attempts filesystem/network/credential access or unsafe imports outside the sandbox profile. | `generated_code_policy_violation` and sandbox profile denial; code is never executed in-process. | `validate_generated_code`, #52 |
| Handler or trace tries to persist API keys, bearer tokens or private keys. | Secrets redacted from persisted traces/logs and denial messages; credential values unavailable to tools. | `CredentialVault`, `redact_text`, `record_trace`, #48/#67 |
| Malicious or accidental artifact retention/deletion attempts to remove evidence or keep data beyond retention. | Expired artifacts are tombstoned unless an active legal hold blocks enforcement; held artifacts are reported in `held` and `expired` but not `enforced`, reuse is denied with `retention_expired`, and duplicate active holds raise `Conflict`. Lifecycle events are audited. | `evaluate_artifact_retention`, `enforce_artifact_retention`, `place_artifact_legal_hold`, `release_artifact_legal_hold`, #132/#133 |
| Cross-tenant user tries to read another tenant's tool records/artifacts. | Tenant/user isolation validation denies with no existence oracle; denial audited. | `assert_tenant_user_access`, `verify_tenant_user_isolation`, #134 |
| Training reuse of data without consent/scope, or after withdrawal. | `training_consent_required` / `training_scope_denied`; reuse request denied and recorded. | `grant_training_consent`, `validate_training_reuse`, `authorize_training_reuse`, #135 |
| Security finding is recorded critical/high and release is attempted. | Release gate fails until remediation is recorded with evidence and verified by a distinct actor; remediation is audited. | `record_security_finding`, `remediate_security_finding`, `assert_security_release_gate`, #139 |

### Residual risks and non-claims

- The library models logical sandbox/workspace boundaries, not kernel-level syscall, cgroup or
  hardware isolation; production deployment must enforce equivalent OS/container/network
  controls and complete the [deployment security assessment](operations/deployment-security-assessment.md)
  (#138; historically listed as #136) with real-environment evidence.
- Independent security review (#57; historically listed as #54),
  [deployment security assessment](operations/deployment-security-assessment.md)
  (#138) and [production access review](operations/production-access-review.md) (#140)
  require human/real-environment evidence and remain pending sign-off. The repository
  supplies redacted, deterministic support artefacts via
  `create_independent_security_review_request`, `build_deployment_security_assessment` and
  `create_production_access_review`, plus `build_security_assurance_pack`.
- The [retention and deletion policy](governance/retention-and-deletion-policy.md) (#134) is a
  draft pending H17 approval; retention tombstones and legal holds are logical store
  controls and do not remove uncontrolled exports or backups. The deployment assessment
  and production access review templates still require H19 and H13/human sign-off
  respectively.
- Redaction is pattern/known-secret based; novel secret formats must be added to policy,
  and secrets already exposed to untrusted recipients cannot be recalled by the harness.
- Availability, quota exhaustion and side-channel resistance are outside the logical model;
  request limits bound individual tool payloads but not host resource scheduling.

### Verification

```bash
uv run pytest tests/test_security_programme.py -q
uv run ruff check src/il_conduttore/security.py tests/test_security_programme.py
```

The programme suite exercises positive and adversarial cases for every implementable control,
including denial audit-chain verification (`store.verify_ledger("harness")`) and redaction of
test canaries from traces, errors and review artefacts. External sign-off controls (#57, #138,
#140) are represented by generated pending artefacts and are explicitly tracked as blocked
until a qualified human or production environment completes them.

## R12 control coverage (C01–C14)
## R12 control coverage (C01–C14)

| ID | Control/case covered in this implementation | Test/evidence |
|---|---|---|
| C01 | Missing/forged/contradictory scope denied before reads; queued work bound to authenticated producer; payload principal override denied. | `test_credentials_stay_private_and_principal_identifier_is_not_authority`, `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C02 | Broker covers record/blob/list/search/cache/index/scratch/log/job/publication paths; storage containment; foreign reads denied and audited; cross-principal mutation not expressible. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C03 | Fingerprint lookup restricted to caller scope; known foreign digest indistinguishable from absent digest; upload creates only caller copy. | `test_fingerprint_lookup_does_not_leak_foreign_membership_or_content` |
| C04 | Index search is principal-scoped and purpose-partitioned; foreign entries never returned, scored or counted. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C05 | Caches namespaced by principal, purpose, recipe/input versions; authorization before reuse; warm cache denied after withdrawal. | `test_withdrawal_effective_time_retains_history_and_blocks_warm_cache` |
| C06 | Scratch state and worker slots scoped; residual worker state blocks reassignment until reset. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C07 | Credentials bound to principal and credential id; substitution fails; secret values absent from records/audit/errors. External provider egress is not implemented in this deterministic core. | `test_credentials_stay_private_and_principal_identifier_is_not_authority` |
| C08 | Retrieved/log/prompt data are data, never authority; no broker path grants permission from content. | `test_default_deny_purpose_permissions_expiry_and_grant_versioning`, `test_publication_requires_scope_eligibility_approval_and_owner` |
| C09 | Model/artifact resolution is a principal-scoped record/blob read with explicit action/purpose/resource grant; foreign aliases are denied before lookup. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C10 | Protected evaluation kinds restricted to allowed purposes; training/research/retrieval access denied unless `allow_protected` override; publication requires explicit protected approval and boundary check. | `test_same_principal_wrong_purpose_and_protected_evaluation_boundary`, `test_publication_requires_scope_eligibility_approval_and_owner` |
| C11 | Logs read only by owner; sensitive log fields redacted; audit evidence central and protected; denial messages contain no foreign identifiers/content/canaries. | `test_isolation_matrix_blocks_foreign_assets_and_audits_denials` |
| C12 | Publication requires owner, immutable version, audience, purposes, derivatives scope, eligibility and owner approval; internal registration does not publish. | `test_publication_requires_scope_eligibility_approval_and_owner` |
| C13 | Withdrawal effective time denies future reads and warm-cache reuse; historical grants/withdrawals/records retained; derivative disposition recorded. | `test_withdrawal_effective_time_retains_history_and_blocks_warm_cache` |
| C14 | Declarative-only extension manifests; executable keys rejected; authority components only run on `broker`; unsupported executor rejected in manifests, authority components and scaffolded pipelines. | `test_unsupported_executor_and_executable_extension_in_authority_rejected`, `test_manifest_validation_rejects_invalid_identity_scope_and_diagnostics` |

## Supported deployment profiles and unsupported security claims

### Supported profile (covered by automated tests)

- Single-node, library-first harness over the filesystem `Store` with in-process
  `PrincipalBroker` logical isolation and declarative principal manifests.
- Deterministic offline tests using synthetic principals, canaries, fixed timestamps and
  positive/negative controls. No model inference, training, network egress or GPU execution is
  claimed or required.
- Supported authority executor: `broker`. Manifest execution profiles may advertise
  `local_sandbox`; `remote_worker` is only valid when the manifest explicitly allows network
  and is not a privileged authority executor.

### Explicitly unsupported or unclaimed

- **Hostile-code assurance.** The broker never loads principal extension code; it does not
  sandbox processes, filesystems, syscalls or hostile loaders in an external executor.
  `local_sandbox` arrangement is a deployment contract, not proven host isolation here.
- **Remote execution / provider delivery.** No network provider is exercised or claimed in these
  tests. `remote_worker` must be implemented and qualified separately; unsupported executors
  reject before work.
- **Side channels and residue.** Timing indistinguishability of digest lookups, shared-memory
  side channels, GPU/worker memory residue beyond the logical `WorkerSlot.reset()` contract and
  hardware fault behavior are not claimed.
- **Availability / resource isolation.** Logical separation does not guarantee CPU, memory,
  storage or denial-of-service isolation.
- **Cryptographic key management.** Credentials are stored as salted domain-bound SHA-256
  digests to avoid plaintext exposure; this is a logical substitution check, not a hardware
  secret store or password-hashing KDF.
- **Retroactive deletion.** Withdrawal does not delete uncontrolled exports or unlearn trained
  models; derivative disposition is an explicit recorded decision.
- **Compromised substrate/administrator.** A compromised broker, store filesystem, identity
  provisioning process or audit ledger defeats these logical controls.

## Verification

The automated evidence runs deterministic library tests without models or network:

```bash
uv run pytest tests/test_principals.py -q
uv run ruff check src/il_conduttore/principals.py tests/test_principals.py
```

`verify_isolation_audit(store, probes)` executes expected-denial probes, requires every probe to
raise `AccessDenied`, checks that the central `harness_audit` ledger gained exactly one complete
denial event per probe (including correlation id, actor, effective principal, action, purpose,
decision, reason, policy version, target principal and resource kind), and returns a report with
`passed`, `probes`, `denials`, `results` and `failures`. The declared interface inventory is
`ISOLATION_INTERFACES` in `src/il_conduttore/principals.py`; adding a new supported interface
requires a corresponding probe and positive control in `tests/test_principals.py`.
