# Extension authoring and second-principal onboarding (H05 / H32)

Status: authoring guide for adding a principal to the principal-independent harness without
editing shared-core source. The same validation, registration, onboarding, broker, publication
and isolation code serves every principal. `principals/il_divino/manifest.json` and the
`acoustic_ecology` fixture in `tests/test_principals.py` exercise the two-principal
boundary.

## 1. What a principal is

A principal is a versioned declarative manifest plus principal-scoped state in the harness
`Store`:

- **Identity**: safe slug (`[a-z0-9][a-z0-9._-]{0,79}`), display name, independent version
  (semantic version), description.
- **Capabilities**: approved capability objectives with purposes (subset of `research`,
  `retrieval`, `training`, `evaluation`, `derivation`, `publication`), modalities, trust level
  (`public`, `principal`, `protected`) and disclosure constraint (`public`, `principal_only`,
  `purpose_bound`).
- **Modalities**: subset of `text`, `image`, `html`, `audio`, `video`, `tabular`. Capability
  modalities must be declared by the principal.
- **Policies**: independently versioned `programmes`, `ontology`, `evaluation_policy` and
  `model_selection` entries, each with `version` and a safe relative `reference`.
- **Data domains**: non-empty safe-slug list.
- **Optional programmes**: research programme descriptors referencing capability ids.
- **Execution scope**: non-empty `allowed_executors` (subset of `broker`, `local_sandbox`,
  `remote_worker`, must include `broker`), boolean `network`, disclosure constraint and
  optional `authority_executor` (only `broker`). A manifest that declares `network=true` must
  allow `remote_worker`; contradictory scope is rejected.
- **Optional declarative extensions**: `id`, `kind` (`extraction`, `research_method`,
  `model_provider`, `training_recipe`, `evaluator`), `adapter` (safe adapter name, never a
  module path), `version`, declarative `prerequisites`. Executable fields (`code`, `module`,
  `entrypoint`, `import`, `script`, `command`, `exec`, `eval`, `source`, `path`, `binary`,
  `callable`, `class`, `function`) and unknown parameters are rejected.
- **Optional domain**: principal-specific declarative content (representation, ontology,
  source eligibility, evaluation protection, expert standards, etc.). No executable or
  secret-bearing keys are allowed. If `evaluation_protection` is present it must declare
  `protected_kinds`, `allowed_purposes`, optional `publication_requires_protected_approval`,
  `holdout_registry` and `export_guard`; the broker uses it to protect held-out assets.

Programme identity is not authenticated actor identity and never establishes permission by
itself. A manifest can be validated and registered by any operator; all asset access still
requires a broker-issued session and an explicit grant.

## 2. Build and validate a manifest

Use `il_conduttore.principals.build_manifest` for scaffolding and `validate_manifest` for
diagnostics. Validation errors name the exact JSON path (for example
`capabilities[0].modalities: modalities ['audio'] are not declared by the principal` or
`extensions[0].module: programme-supplied executable code is not allowed...`).

```python
from il_conduttore.principals import build_manifest, validate_manifest

manifest = build_manifest(
    "acoustic_ecology",
    name="Acoustic Ecology Observatory",
    version="0.4.0",
    modalities=["audio", "tabular", "text"],
    data_domains=["terrestrial_bioacoustics", "wetland_soundscapes"],
    capabilities=[
        {
            "id": "call_detection",
            "description": "Detect and classify animal calls in spectrograms.",
            "purposes": ["research", "retrieval", "training", "evaluation", "derivation", "publication"],
            "modalities": ["audio", "tabular", "text"],
            "trust": "principal",
            "disclosure": "purpose_bound",
        },
        {
            "id": "soundscape_evaluation",
            "description": "Evaluate soundscape health against held-out recordings.",
            "purposes": ["research", "evaluation"],
            "modalities": ["audio", "tabular"],
            "trust": "protected",
            "disclosure": "purpose_bound",
            "extension": "soundscape_evaluator",
        },
    ],
    policies={
        "programmes": {"version": "0.4.0", "reference": "principals/acoustic_ecology/programmes.md"},
        "ontology": {"version": "0.2.0", "reference": "principals/acoustic_ecology/ontology.md"},
        "evaluation_policy": {"version": "0.3.0", "reference": "principals/acoustic_ecology/evaluation.md"},
        "model_selection": {"version": "0.1.0", "reference": "principals/acoustic_ecology/models.md"},
    },
    programmes=[
        {"id": "dawn_chorus", "title": "Dawn chorus monitoring", "capability": "call_detection"},
        {"id": "wetland_health", "title": "Wetland soundscape health", "capability": "soundscape_evaluation"},
    ],
    extensions=[
        {
            "id": "soundscape_evaluator",
            "kind": "evaluator",
            "adapter": "spectral_judge",
            "version": "0.3.0",
            "prerequisites": ["dataset:wetland_audio_v1"],
        }
    ],
    execution_scope={
        "allowed_executors": ["broker", "local_sandbox"],
        "network": False,
        "disclosure": "purpose_bound",
        "authority_executor": "broker",
    },
    domain={
        "representation": {"unit": "call_spectrogram", "window_seconds": 10},
        "evaluation_protection": {
            "protected_kinds": ["evaluations"],
            "allowed_purposes": ["evaluation"],
            "publication_requires_protected_approval": True,
        },
        "expert_standards": {
            "defensible_findings": ["spectrogram peaks above noise floor"],
            "preference": ["unfalsifiable aesthetic claims"],
        },
    },
)
assert validate_manifest(manifest) == manifest
```

## 3. Register or onboard

`register_principal(store, manifest)`, `load_principal(store, principal_id)` and
`discover_principals(store)` are principal-agnostic. Registration is immutable and idempotent;
re-registering a different manifest under the same id raises `Conflict`.

For a new principal use the onboarding scaffold:

```python
from il_conduttore.core import Store
from il_conduttore.principals import onboard_principal

store = Store("harness-store")
onboarded = onboard_principal(
    store,
    manifest,
    # Optional principal-specific seeds; defaults are created when omitted:
    # schemas=[{"id": "call_spectrogram", "definition": {"type": "object", ...}}],
    # research=[{"id": "dawn-chorus-2026", "title": "...", "question": "..."}],
    # pipelines=[{"id": "wetland-pipeline", "objective": "...", "stages": [...], "executor": "local_sandbox"}],
    # evaluations=[{"id": "wetland-holdout", "predicate": "...", "protected": True}],
)
```

`onboard_principal` writes through `Store` only:

1. the versioned manifest (`principals` record under the principal id);
2. representation/research/pipeline/evaluation schema records (`schemas`);
3. programme records (`programmes`) derived from manifest programmes;
4. research records (`studies`);
5. pipeline records (`pipelines`), with executor validated against the manifest execution
   scope and executable configuration rejected;
6. protected evaluation records (`evaluations`);
7. a `principal_onboarded` ledger event with record ids and manifest digest.

It returns `{"principal", "manifest", "records": {"principal", "manifest_digest", "schemas",
"programmes", "studies", "pipelines", "evaluations"}}`.

## 4. Credentials, sessions and purpose grants

Credential provisioning is a trusted operator step. Secrets are hashed with a
principal/credential-bound SHA-256 digest; `register_credential` and `credential_metadata`
return metadata only and never expose secret values or digests.

```python
from il_conduttore.principals import (
    PrincipalBroker, register_credential,
)

register_credential(store, "acoustic_ecology", "key-1", "operator-secret", created_at=T0)
broker = PrincipalBroker(store)          # authority executor is always "broker"
session = broker.authenticate("acoustic_ecology", "key-1", "operator-secret", now=T0)
```

Never pass a principal id string where a session is expected: it is denied and audited as
`unauthenticated`. A session from another broker instance or a credential owned by another
principal is also rejected.

Grants are owner-issued, versioned and default deny:

```python
grant = broker.grant_permission(
    session,                             # owner is session.principal
    "acoustic_ecology",                  # grantee may be self or another registered principal
    purposes=["research", "retrieval", "evaluation"],
    actions=["read", "write", "list", "cache", "index", "scratch", "log", "job"],
    resource_kinds=["all"],              # or records/blobs/cache/index/scratch/logs/jobs/publications/worker
    allow_protected=False,               # True only for explicit protected-asset override
    effective_at=T0,
    expires_at=None,
    now=T0,
)
broker.revise_grant(session, grant["grant_id"], actions=["read", "list"], now=T1)
broker.withdraw_grant(
    session,
    grant["grant_id"],
    effective_at=T2,
    reason="study ended",
    derivative_disposition="quarantine",  # quarantine | retain_history | export_recall
    now=T1,
)
```

- **Default deny**: every operation (read/write/list, blobs, lookup, cache, index, scratch,
  logs, jobs, publication) checks a matching owner grant for action, purpose, resource kind
  and optional resource id.
- **Withdrawal is effective at `effective_at`**: access before it works, access at or after it
  is denied with reason `withdrawn`, including warm caches/indexes/scratch/jobs. Historical
  grant versions, withdrawal records and ledger events remain immutable for audit.
- **Protected evaluation assets**: kinds declared in `domain.evaluation_protection.protected_kinds`
  are limited to `allowed_purposes`. Other purposes need a grant with `allow_protected=True`;
  publication also requires `protected_approved=True` approval and an
  `evaluation_boundary=True` eligibility check.

## 5. Representative workflow using only shared code

This is the same sequence exercised by the `acoustic_ecology` onboarding test:

```python
# Principal-scoped research records, caches, indexes, scratch, logs and jobs
broker.write_record(session, "studies", "dawn-chorus-1",
                    {"question": "Which call clusters mark dawn chorus onset?"},
                    purpose="research", now=T0)
broker.cache_put(session, "segment-v1", {"mel_bins": 64}, purpose="research",
                 recipe_version="0.4.0", input_version="raw-audio-v1", now=T0)
broker.index_add(session, "call-1", "spectrogram energy peak at 4200 hz",
                 purpose="retrieval", now=T0)
broker.scratch_write(session, "window-1", b"raw-audio-window", purpose="research", now=T0)
broker.log_event(session, "segmented wetland recording", purpose="research", now=T0)
broker.submit_job(session, "job-1", task="segment_audio",
                  payload={"sample": "wetland-1"}, purpose="research", now=T0)

# Protected evaluation boundary
eval_record = broker.read_record(session, "acoustic_ecology", "evaluations",
                                 "onboarding-evaluation", purpose="evaluation", now=T0)
# same principal, wrong purpose -> AccessDenied(reason="protected_asset")
# broker.read_record(session, "acoustic_ecology", "evaluations",
#                    "onboarding-evaluation", purpose="training", now=T0)

# Publication: explicit scope, ownership, eligibility and owner approval
broker.publish(
    session,
    "acoustic_ecology",
    "studies",
    "dawn-chorus-1",
    publication_id="dawn-chorus-public",
    scope={"version": "0.4.0", "audience": "shared_registry",
           "purposes": ["research"], "derivatives": False},
    eligibility={"eligible": True,
                 "checks": {"licence": True, "owner_verified": True, "source_eligibility": True},
                 "basis": ["recorded eligibility review"]},
    approval={"approval_id": "acoustic-apr-1",
              "approved_by": "acoustic_ecology",
              "approved_at": T0},
    now=T0,
)
```

Internal write/registration never creates a shared record. `publish` writes an owner-scoped
`publications` record and only then a `shared/publications` record containing the approved
version/scope. Cross-principal publication requires an owner grant for action `publish` and
purpose `publication`, and the approval `approved_by` must be the asset owner.

For expected-denial verification use `verify_isolation_audit(store, probes)` (see
`docs/THREAT_MODEL.md`); it fails if any probe is not denied or if the central
`harness_audit` ledger does not gain one complete denial event per probe.

## 6. Protocols on the same contracts (H32)

- **Governance**: owner-scoped versioned grants, withdrawal with effective time and disposition,
  protected central denial audit, manifest policy versions. No new core endpoint.
- **Experiments**: `studies`, `pipelines`, `jobs` records in the principal scope; jobs bind to
  the authenticated producer and reject contradictory principal/owner/actor payload overrides.
- **Model selection**: `policies.model_selection` is independently versioned; model/artifact
  records stay principal-scoped; protected evaluation kinds stay outside training/retrieval
  unless explicitly granted.
- **Remote execution**: manifests declare `execution_scope.allowed_executors`; scaffolded
  pipeline executors must be supported and within that scope; authority components accept only
  `broker` and reject executable extension descriptors or `load_extension_code`. Extension
  adapter code is referenced declaratively and loaded only by an execution plane, never by the
  broker or other authority components.
- **Promotion**: `publish` is the only path from principal scope to the shared registry, with
  explicit scope, immutable version, owner, eligibility checks and owner approval; one approved
  publication exposes only its declared version and scope.

## 7. Defining a materially different second principal

Before onboarding, state what makes the programme materially different rather than a
configuration copy:

- **Domain and modalities**: e.g. `acoustic_ecology` uses `audio`, `tabular`, `text` and
  wetland/forest soundscapes, not `html`/`image` web-UI aesthetics.
- **Objective and research programme**: dawn-chorus monitoring and wetland soundscape health
  rather than composition/typography/criticism.
- **Representation**: call spectrogram windows rather than rendered web-interface samples.
- **Evaluation predicate**: held-out wetland call recall boundary rather than an aesthetic
  rubric.
- **Intervention decision**: segmentation/model selection decisions owned by that programme.
- **Protected evidence boundary**: its own `evaluation_protection` protected kinds and allowed
  purposes.

A synthetic fixture exercises structural and denial behaviour; it does not by itself establish
empirical transfer or real adoption demand. Record any shared-core change and assess whether it
reveals a missing general contract or domain leakage. The onboarding test asserts that neither
`src/il_conduttore/principals.py` nor `src/il_conduttore/core.py` contains
`il_divino`/`acoustic_ecology` domain literals, demonstrating reuse without principal-specific
branches.

## 8. Author checklist

1. Build/validate the manifest (`build_manifest`, `validate_manifest`); confirm the declared
   harness contract version and no executable extension keys.
2. Confirm independent policy versions and any `evaluation_protection` declaration.
3. Onboard through `onboard_principal`; verify schemas, research, pipeline and evaluation
   records exist and pipeline executors are within scope.
4. Provision a credential; authenticate; never rely on a principal-id string as permission.
5. Grant minimum purposes/actions/resources; verify default-deny negatives and positive
   controls for the workflow.
6. Exercise protected-evaluation wrong-purpose denial and explicit override if required.
7. Publish only eligible, approved, scoped assets; verify denied attempts leave the shared
   registry unchanged.
8. Withdraw with an effective time and disposition; verify warm caches/reads are denied at the
   effective time while grant, withdrawal and ledger history remain.
9. Run `uv run pytest tests/test_principals.py -q` and
   `uv run ruff check src/il_conduttore/principals.py tests/test_principals.py`.
