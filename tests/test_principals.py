from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from il_conduttore.core import (
    PURPOSES,
    AccessDenied,
    Conflict,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    sha256_hex,
)
from il_conduttore.principals import (
    ISOLATION_INTERFACES,
    AuthContext,
    PrincipalBroker,
    WorkerSlot,
    assert_authority_component,
    build_manifest,
    credential_metadata,
    denial_events,
    discover_principals,
    load_principal,
    onboard_principal,
    policy_versions,
    read_denials,
    register_credential,
    register_principal,
    validate_manifest,
    verify_isolation_audit,
)

ROOT = Path(__file__).resolve().parents[1]
IL_MANIFEST = ROOT / "principals" / "il_divino" / "manifest.json"

T0 = "2026-12-30T00:00:00Z"
T1 = "2026-12-30T01:00:00Z"
T1_END = "2026-12-30T01:59:59Z"
T2 = "2026-12-30T02:00:00Z"
T3 = "2026-12-30T03:00:00Z"

ALL_ACTIONS = (
    "read",
    "write",
    "list",
    "search",
    "cache",
    "index",
    "scratch",
    "log",
    "lookup",
    "publish",
    "job",
    "worker",
    "withdraw",
)


def _il_manifest() -> dict:
    return json.loads(IL_MANIFEST.read_text(encoding="utf-8"))


def _second_manifest() -> dict:
    return build_manifest(
        "acoustic_ecology",
        name="Acoustic Ecology Observatory",
        version="0.4.0",
        description="Passive acoustic monitoring programme for wetland and forest soundscapes.",
        modalities=["audio", "tabular", "text"],
        data_domains=["terrestrial_bioacoustics", "wetland_soundscapes"],
        capabilities=[
            {
                "id": "call_detection",
                "description": "Detect and classify animal calls in spectrograms.",
                "purposes": sorted(PURPOSES),
                "modalities": ["audio", "tabular", "text"],
                "trust": "principal",
                "disclosure": "purpose_bound",
            },
            {
                "id": "soundscape_evaluation",
                "description": "Evaluate soundscape health against protected held-out recordings.",
                "purposes": ["research", "evaluation"],
                "modalities": ["audio", "tabular"],
                "trust": "protected",
                "disclosure": "purpose_bound",
                "extension": "soundscape_evaluator",
            },
        ],
        policies={
            "programmes": {
                "version": "0.4.0",
                "reference": "principals/acoustic_ecology/programmes.md",
            },
            "ontology": {
                "version": "0.2.0",
                "reference": "principals/acoustic_ecology/ontology.md",
            },
            "evaluation_policy": {
                "version": "0.3.0",
                "reference": "principals/acoustic_ecology/evaluation.md",
            },
            "model_selection": {
                "version": "0.1.0",
                "reference": "principals/acoustic_ecology/models.md",
            },
        },
        programmes=[
            {
                "id": "dawn_chorus",
                "title": "Dawn chorus monitoring",
                "capability": "call_detection",
            },
            {
                "id": "wetland_health",
                "title": "Wetland soundscape health",
                "capability": "soundscape_evaluation",
            },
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


def _register(store: Store, manifest: dict, cid: str = "key-1") -> tuple[str, str, str]:
    register_principal(store, manifest)
    pid = manifest["identity"]["id"]
    secret = f"secret-{pid}-{cid}-canary"
    register_credential(store, pid, cid, secret, created_at=T0)
    return pid, cid, secret


def _grant_self(
    broker: PrincipalBroker,
    session: AuthContext,
    *,
    purposes: list[str] | None = None,
    actions: list[str] | None = None,
    resource_kinds: tuple[str, ...] = ("all",),
    allow_protected: bool = False,
    allow_actions: tuple[str, ...] | None = None,
    allow_purposes: tuple[str, ...] | None = None,
    grant_id: str | None = None,
    effective_at: str | None = None,
    expires_at: str | None = None,
    now: str | None = T0,
) -> dict:
    return broker.grant_permission(
        session,
        session.principal,
        purposes=list(purposes) if purposes is not None else sorted(PURPOSES),
        actions=list(actions) if actions is not None else list(ALL_ACTIONS),
        resource_kinds=list(resource_kinds),
        allow_protected=allow_protected,
        grant_id=grant_id,
        effective_at=effective_at,
        expires_at=expires_at,
        now=now,
    )


def _scope(
    version: str = "1.0.0",
    purposes: tuple[str, ...] = ("retrieval",),
    derivatives: bool = False,
) -> dict:
    return {
        "version": version,
        "audience": "shared_registry",
        "purposes": list(purposes),
        "derivatives": derivatives,
    }


def _eligibility(**extra_checks: bool) -> dict:
    checks = {"licence": True, "owner_verified": True}
    checks.update(extra_checks)
    return {"eligible": True, "checks": checks, "basis": ["fixture evidence"]}


def _approval(owner: str, approval_id: str = "approval-1", approved_at: str = T0, **extra) -> dict:
    return {
        "approval_id": approval_id,
        "approved_by": owner,
        "approved_at": approved_at,
        **extra,
    }


def _expect_invalid(manifest: dict, fragment: str) -> None:
    with pytest.raises(ValidationError) as exc:
        validate_manifest(manifest)
    assert fragment in str(exc.value)


def test_two_principals_validate_register_load_and_discover(store: Store):
    il = _il_manifest()
    second = _second_manifest()
    assert validate_manifest(il)["identity"]["id"] == "il_divino"
    assert validate_manifest(second)["identity"]["id"] == "acoustic_ecology"
    assert set(il["modalities"]) != set(second["modalities"])
    assert "html" not in second["modalities"]
    assert policy_versions(il) == {
        "programmes": "1.0.0",
        "ontology": "0.1.0",
        "evaluation_policy": "1.0.0",
        "model_selection": "1.0.0",
    }
    assert len(set(policy_versions(second).values())) == 4
    assert {p["id"] for p in il["programmes"]} != {p["id"] for p in second["programmes"]}

    first_record = register_principal(store, il)
    second_record = register_principal(store, second)
    assert load_principal(store, "il_divino") == first_record
    assert load_principal(store, "acoustic_ecology") == second_record
    assert [item["identity"]["id"] for item in discover_principals(store)] == [
        "acoustic_ecology",
        "il_divino",
    ]
    assert register_principal(store, il) == first_record
    changed = copy.deepcopy(il)
    changed["identity"]["version"] = "1.0.1"
    with pytest.raises(Conflict):
        register_principal(store, changed)


def test_manifest_validation_rejects_invalid_identity_scope_and_diagnostics():
    manifest = _il_manifest()
    bad = copy.deepcopy(manifest)
    bad["identity"]["id"] = "../escape"
    _expect_invalid(bad, "identity.id")

    bad = copy.deepcopy(manifest)
    bad["harness_compatibility"]["contract_versions"] = ["2"]
    _expect_invalid(bad, "harness contract '1'")

    bad = copy.deepcopy(manifest)
    bad["execution_scope"]["allowed_executors"] = ["broker", "quantum_cloud"]
    _expect_invalid(bad, "quantum_cloud")

    bad = copy.deepcopy(manifest)
    bad["execution_scope"]["network"] = True
    _expect_invalid(bad, "network access contradicts")

    bad = copy.deepcopy(manifest)
    bad["execution_scope"]["authority_executor"] = "remote_worker"
    _expect_invalid(bad, "unsupported authority executor")

    bad = copy.deepcopy(manifest)
    bad["capabilities"][0]["modalities"] = ["audio"]
    _expect_invalid(bad, "not declared by the principal")

    bad = copy.deepcopy(manifest)
    bad["capabilities"].append(copy.deepcopy(bad["capabilities"][0]))
    _expect_invalid(bad, "duplicate capability id")

    bad = copy.deepcopy(manifest)
    bad["capabilities"][0]["trust"] = "protected"
    bad["capabilities"][0]["disclosure"] = "public"
    _expect_invalid(bad, "contradicts public disclosure")

    bad = copy.deepcopy(manifest)
    bad["capabilities"][0]["extension"] = "missing_extension"
    _expect_invalid(bad, "unknown extension")

    bad = copy.deepcopy(manifest)
    del bad["policies"]["ontology"]
    _expect_invalid(bad, "policies.ontology")

    bad = copy.deepcopy(manifest)
    bad["policies"]["ontology"]["version"] = "not-semver"
    _expect_invalid(bad, "semantic version")

    bad = copy.deepcopy(manifest)
    bad["programmes"][0]["capability"] = "missing_capability"
    _expect_invalid(bad, "unknown capability")

    bad = copy.deepcopy(manifest)
    bad["extensions"][0]["module"] = "evil.extension"
    _expect_invalid(bad, "programme-supplied executable code is not allowed")

    bad = copy.deepcopy(manifest)
    bad["extensions"][0]["parameters"] = {"x": 1}
    _expect_invalid(bad, "unknown extension fields")

    bad = copy.deepcopy(manifest)
    bad["domain"]["code"] = "not allowed"
    _expect_invalid(bad, "executable or secret-bearing key")

    bad = copy.deepcopy(manifest)
    bad["data_domains"] = []
    _expect_invalid(bad, "expected a non-empty list")

    bad = copy.deepcopy(manifest)
    bad["schema_version"] = 99
    _expect_invalid(bad, "schema_version")


def test_unsupported_executor_and_executable_extension_in_authority_rejected(store: Store):
    assert assert_authority_component({"name": "broker", "executor": "broker"}) == {
        "name": "broker",
        "executor": "broker",
    }
    with pytest.raises(ValidationError, match="unsupported executor"):
        assert_authority_component({"name": "broker", "executor": "remote_worker"})
    with pytest.raises(ValidationError, match="prohibited"):
        assert_authority_component(
            {"name": "broker", "executor": "broker", "load_extension_code": True}
        )
    with pytest.raises(ValidationError, match="executable code"):
        assert_authority_component(
            {
                "name": "permissions",
                "extensions": [
                    {
                        "id": "hostile",
                        "kind": "evaluator",
                        "adapter": "loader",
                        "version": "1.0.0",
                        "entrypoint": "evil.module:load",
                    }
                ],
            }
        )
    with pytest.raises(ValidationError, match="unsupported executor"):
        PrincipalBroker(store, executor="remote_worker")
    with pytest.raises(ValidationError, match="unsupported executor"):
        onboard_principal(
            store,
            _second_manifest(),
            pipelines=[
                {
                    "id": "bad-pipeline",
                    "objective": "escape scope",
                    "stages": ["ingest"],
                    "executor": "remote_worker",
                }
            ],
        )
    hostile_manifest = _il_manifest()
    hostile_manifest["extensions"][0]["entrypoint"] = "evil.extension"
    with pytest.raises(ValidationError, match="executable code"):
        validate_manifest(hostile_manifest)


def test_credentials_stay_private_and_principal_identifier_is_not_authority(store: Store):
    register_principal(store, _il_manifest())
    secret = "CANARY_SECRET_VALUE_123"
    metadata = register_credential(store, "il_divino", "key-1", secret, created_at=T0)
    assert metadata == {
        "credential_id": "key-1",
        "principal": "il_divino",
        "kind": "api_key",
        "created_at": T0,
    }
    assert secret not in canonical_json(metadata)
    stored = store.get_record("il_divino", "credentials", "key-1")
    assert secret not in canonical_json(stored)
    assert secret not in canonical_json(credential_metadata(store, "il_divino", "key-1"))
    assert secret not in canonical_json(store.read_events("il_divino"))

    broker = PrincipalBroker(store)
    with pytest.raises(AccessDenied) as exc:
        broker.authenticate("il_divino", "key-1", "wrong-secret", now=T0)
    assert "CANARY" not in str(exc.value)
    assert exc.value.reason == "authentication_failed"

    register_principal(store, _second_manifest())
    register_credential(store, "acoustic_ecology", "key-1", "different-secret", created_at=T0)
    with pytest.raises(AccessDenied):
        broker.authenticate("acoustic_ecology", "key-1", secret, now=T0)
    with pytest.raises(AccessDenied):
        broker.authenticate("acoustic_ecology", "il-divino-key", secret, now=T0)
    assert len(read_denials(store, reason="authentication_failed")) == 3
    assert all(secret not in canonical_json(event) for event in denial_events(store))

    session = broker.authenticate("il_divino", "key-1", secret, now=T0)
    with pytest.raises(AccessDenied) as exc:
        broker.write_record(
            "il_divino", "studies", "s1", {"title": "x"}, purpose="research", now=T0
        )
    assert exc.value.reason == "unauthenticated"
    with pytest.raises(AccessDenied) as exc:
        broker.read_record("il_divino", "il_divino", "studies", "s1", purpose="research", now=T0)
    assert exc.value.reason == "unauthenticated"

    other_broker = PrincipalBroker(store)
    foreign_context = other_broker.authenticate("il_divino", "key-1", secret, now=T0)
    with pytest.raises(AccessDenied) as exc:
        broker.write_record(
            foreign_context, "studies", "s1", {"title": "x"}, purpose="research", now=T0
        )
    assert exc.value.reason == "unauthenticated"

    with pytest.raises(AccessDenied) as exc:
        broker.write_record(session, "studies", "s1", {"title": "x"}, purpose="research", now=T0)
    assert exc.value.reason == "not_authorized"


def test_default_deny_purpose_permissions_expiry_and_grant_versioning(store: Store):
    pid, cid, secret = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    session = broker.authenticate(pid, cid, secret, now=T0)
    default_denied = [
        lambda: broker.write_record(
            session, "studies", "s1", {"title": "x"}, purpose="research", now=T0
        ),
        lambda: broker.cache_put(session, "k", "v", purpose="research", now=T0),
        lambda: broker.index_add(session, "e1", "content", purpose="research", now=T0),
        lambda: broker.scratch_write(session, "f", b"data", purpose="research", now=T0),
        lambda: broker.log_event(session, "hello", purpose="research", now=T0),
        lambda: broker.fingerprint_lookup(
            session, "sha256:" + "0" * 64, purpose="research", now=T0
        ),
    ]
    for call in default_denied:
        with pytest.raises(AccessDenied) as exc:
            call()
        assert exc.value.reason == "not_authorized"

    grant = broker.grant_permission(
        session,
        pid,
        purposes=["research"],
        actions=["read", "write"],
        resource_kinds=["records"],
        grant_id="g-read",
        now=T0,
    )
    assert grant["version"] == 1 and grant["grant_id"] == "g-read"
    saved = broker.write_record(
        session, "studies", "s1", {"title": "call study"}, purpose="research", now=T0
    )
    assert broker.read_record(session, pid, "studies", "s1", purpose="research", now=T1) == saved
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(session, pid, "studies", "s1", purpose="training", now=T1)
    assert exc.value.reason == "not_authorized"
    with pytest.raises(AccessDenied):
        broker.cache_put(session, "k", "v", purpose="research", now=T1)

    broker.grant_permission(
        session,
        pid,
        purposes=["evaluation"],
        actions=["read"],
        resource_kinds=["records"],
        grant_id="g-exp",
        effective_at=T0,
        expires_at=T2,
        now=T0,
    )
    broker.grant_permission(
        session,
        pid,
        purposes=["evaluation"],
        actions=["write"],
        resource_kinds=["records"],
        grant_id="g-eval-write",
        now=T0,
    )
    broker.write_record(
        session, "evaluations", "e1", {"predicate": "x"}, purpose="evaluation", now=T0
    )
    assert (
        broker.read_record(session, pid, "evaluations", "e1", purpose="evaluation", now=T1)[
            "predicate"
        ]
        == "x"
    )
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(session, pid, "evaluations", "e1", purpose="evaluation", now=T2)
    assert exc.value.reason == "expired"

    revised = broker.revise_grant(session, "g-read", actions=["read"], now=T1)
    assert revised["version"] == 2
    history = broker.list_grants(session, grant_id="g-read")
    assert [item["version"] for item in history] == [1, 2]
    assert history[0]["actions"] == ["read", "write"]
    assert history[1]["actions"] == ["read"]
    assert broker.read_record(session, pid, "studies", "s1", purpose="research", now=T1) == saved
    with pytest.raises(AccessDenied):
        broker.write_record(
            session, "studies", "s2", {"title": "later"}, purpose="research", now=T1
        )


def test_isolation_matrix_blocks_foreign_assets_and_audits_denials(store: Store):
    pid_a, cid_a, secret_a = _register(store, _il_manifest())
    pid_b, cid_b, secret_b = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    sa = broker.authenticate(pid_a, cid_a, secret_a, now=T0)
    sb = broker.authenticate(pid_b, cid_b, secret_b, now=T0)
    _grant_self(broker, sa, allow_protected=True, now=T0)
    _grant_self(broker, sb, allow_protected=True, now=T0)

    broker.write_record(
        sb,
        "studies",
        "b-study",
        {"title": "B_CANARY_RECORD", "marker": "B_CANARY_RECORD"},
        purpose="research",
        now=T0,
    )
    blob_b = broker.store_blob(sb, b"B_CANARY_BLOB", purpose="research", now=T0)
    broker.cache_put(sb, "shared-key", "B_CANARY_CACHE", purpose="research", now=T0)
    broker.index_add(sb, "b-entry", "B_CANARY_INDEX alpha beta", purpose="retrieval", now=T0)
    broker.scratch_write(sb, "scratch-file", b"B_CANARY_SCRATCH", purpose="research", now=T0)
    broker.log_event(
        sb,
        "B_CANARY_LOG_MESSAGE",
        purpose="research",
        data={"token": "B_CANARY_LOG_TOKEN", "note": "ok"},
        now=T0,
    )
    broker.submit_job(
        sb,
        "b-job",
        task="index_build",
        payload={"marker": "B_CANARY_JOB"},
        purpose="research",
        now=T0,
    )

    own_record = broker.write_record(
        sa, "studies", "a-study", {"title": "A_OWN_RECORD"}, purpose="research", now=T0
    )
    own_blob = broker.store_blob(sa, b"A_OWN_BLOB", purpose="research", now=T0)
    broker.cache_put(sa, "shared-key", "A_OWN_CACHE", purpose="research", now=T0)
    broker.index_add(sa, "a-entry", "A_OWN_INDEX alpha", purpose="retrieval", now=T0)
    broker.scratch_write(sa, "scratch-file", b"A_OWN_SCRATCH", purpose="research", now=T0)

    assert broker.read_record(sa, pid_a, "studies", "a-study", purpose="research", now=T0) == (
        own_record
    )
    assert broker.read_blob(sa, pid_a, own_blob, purpose="research", now=T0) == b"A_OWN_BLOB"
    assert broker.cache_get(sa, "shared-key", purpose="research", now=T0)["value"] == (
        "A_OWN_CACHE"
    )
    assert broker.cache_get(sa, "missing-key", purpose="research", now=T0) is None
    assert broker.index_search(sa, "alpha", purpose="retrieval", now=T0) == [
        {
            "entry_id": "a-entry",
            "content": "A_OWN_INDEX alpha",
            "metadata": {},
            "score": 1,
        }
    ]
    assert broker.index_search(sa, "zebracanary", purpose="retrieval", now=T0) == []
    assert "B_CANARY" not in canonical_json(
        broker.index_search(sa, "alpha", purpose="retrieval", now=T0)
    )
    assert broker.scratch_read(sa, "scratch-file", purpose="research", now=T0) == (b"A_OWN_SCRATCH")
    with pytest.raises(NotFound):
        broker.scratch_read(sa, "missing-scratch", purpose="research", now=T0)
    with pytest.raises(NotFound):
        broker.claim_job(sa, "b-job", purpose="research", now=T0)
    assert "B_CANARY" not in canonical_json(broker.read_logs(sa, purpose="research", now=T0))
    assert store.list_shared_records("publications") == []

    logs_b = broker.read_logs(sb, purpose="research", now=T0)
    assert any("B_CANARY_LOG_MESSAGE" in canonical_json(event) for event in logs_b)
    assert "B_CANARY_LOG_TOKEN" not in canonical_json(logs_b)
    assert "B_CANARY_LOG_TOKEN" not in canonical_json(store.read_events(pid_b))

    worker = WorkerSlot(broker, "slot-1")
    worker.assign(sa, now=T0)
    worker.write(sa, "session", {"marker": "A_WORKER_STATE"}, now=T0)
    assert worker.read(sa, "session", now=T0) == {"marker": "A_WORKER_STATE"}

    probes = [
        (
            "records",
            lambda: broker.read_record(sa, pid_b, "studies", "b-study", purpose="research", now=T0),
        ),
        (
            "records-list",
            lambda: broker.list_records(sa, pid_b, "studies", purpose="research", now=T0),
        ),
        (
            "blobs",
            lambda: broker.read_blob(sa, pid_b, blob_b, purpose="research", now=T0),
        ),
        (
            "logs",
            lambda: broker.read_logs(sa, purpose="research", owner=pid_b, now=T0),
        ),
        (
            "publication",
            lambda: broker.publish(
                sa,
                pid_b,
                "studies",
                "b-study",
                publication_id="a-pub-b",
                scope=_scope(),
                eligibility=_eligibility(),
                approval=_approval(pid_b),
                now=T0,
            ),
        ),
        ("worker", lambda: worker.assign(sb, now=T0)),
        ("worker-read", lambda: worker.read(sb, "session", now=T0)),
        (
            "credentials",
            lambda: broker.authenticate(pid_a, cid_a, secret_b, now=T0),
        ),
    ]
    report = verify_isolation_audit(store, probes)
    assert report["passed"], report["failures"]
    assert report["probes"] == len(probes) == report["denials"]
    assert {result["probe"] for result in report["results"]} == {name for name, _ in probes}
    assert all(result["denied"] for result in report["results"])
    assert {"records", "blobs", "logs", "publication", "credentials"} <= set(ISOLATION_INTERFACES)
    assert "workers" in ISOLATION_INTERFACES
    assert "cache" in ISOLATION_INTERFACES and "index" in ISOLATION_INTERFACES
    assert "scratch" in ISOLATION_INTERFACES and "fingerprint" in ISOLATION_INTERFACES
    assert "grants" in ISOLATION_INTERFACES

    before = len(denial_events(store))
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(sa, pid_b, "studies", "b-study", purpose="research", now=T0)
    message = str(exc.value)
    assert "B_CANARY" not in message
    assert pid_b not in message
    assert "b-study" not in message
    assert len(denial_events(store)) == before + 1
    assert len(read_denials(store, action="cache")) == 0

    worker.reset()
    assert worker.assign(sb, now=T0) == pid_b
    assert (
        broker.read_record(sb, pid_b, "studies", "b-study", purpose="research", now=T0)["title"]
        == "B_CANARY_RECORD"
    )
    assert broker.read_blob(sb, pid_b, blob_b, purpose="research", now=T0) == b"B_CANARY_BLOB"
    assert store.verify_ledger("harness_audit") is True
    assert store.verify_ledger(pid_a) is True
    assert store.verify_ledger(pid_b) is True


def test_same_principal_wrong_purpose_and_protected_evaluation_boundary(store: Store):
    pid, cid, secret = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    session = broker.authenticate(pid, cid, secret, now=T0)
    broker.grant_permission(
        session,
        pid,
        purposes=["research", "retrieval", "training", "evaluation"],
        actions=["read", "write", "list"],
        resource_kinds=["records"],
        grant_id="g-normal",
        allow_protected=False,
        now=T0,
    )
    broker.write_record(
        session,
        "evaluations",
        "eval-1",
        {"predicate": "holdout recall >= 0.8", "marker": "EVAL_CANARY"},
        purpose="evaluation",
        now=T0,
    )
    assert (
        broker.read_record(session, pid, "evaluations", "eval-1", purpose="evaluation", now=T0)[
            "marker"
        ]
        == "EVAL_CANARY"
    )
    for purpose in ("research", "training", "retrieval"):
        with pytest.raises(AccessDenied) as exc:
            broker.read_record(session, pid, "evaluations", "eval-1", purpose=purpose, now=T0)
        assert exc.value.reason == "protected_asset"
    with pytest.raises(AccessDenied) as exc:
        broker.list_records(session, pid, "evaluations", purpose="training", now=T0)
    assert exc.value.reason == "protected_asset"
    with pytest.raises(AccessDenied) as exc:
        broker.write_record(
            session, "evaluations", "eval-2", {"predicate": "x"}, purpose="training", now=T0
        )
    assert exc.value.reason == "protected_asset"
    broker.grant_permission(
        session,
        pid,
        purposes=["training"],
        actions=["read"],
        resource_kinds=["records"],
        grant_id="g-override",
        allow_protected=True,
        now=T0,
    )
    assert (
        broker.read_record(session, pid, "evaluations", "eval-1", purpose="training", now=T0)[
            "marker"
        ]
        == "EVAL_CANARY"
    )


def test_fingerprint_lookup_does_not_leak_foreign_membership_or_content(store: Store):
    pid_a, cid_a, secret_a = _register(store, _il_manifest())
    pid_b, cid_b, secret_b = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    sa = broker.authenticate(pid_a, cid_a, secret_a, now=T0)
    sb = broker.authenticate(pid_b, cid_b, secret_b, now=T0)
    _grant_self(
        broker,
        sa,
        purposes=["retrieval", "research"],
        actions=["lookup", "write", "read"],
        resource_kinds=["blobs"],
        now=T0,
    )
    _grant_self(
        broker,
        sb,
        purposes=["retrieval", "research"],
        actions=["lookup", "write", "read"],
        resource_kinds=["blobs"],
        now=T0,
    )
    b_digest = broker.store_blob(sb, b"B_FINGERPRINT_CANARY_CONTENT", purpose="research", now=T0)
    a_digest = broker.store_blob(sa, b"A_OWN_BLOB_CONTENT", purpose="research", now=T0)
    absent = f"sha256:{sha256_hex('definitely-absent-content')}"

    foreign = broker.fingerprint_lookup(sa, b_digest, purpose="research", now=T0)
    missing = broker.fingerprint_lookup(sa, absent, purpose="research", now=T0)
    assert foreign == missing == {"found": False, "reference": None}
    assert "B_FINGERPRINT_CANARY" not in canonical_json(foreign)
    own = broker.fingerprint_lookup(sa, a_digest, purpose="research", now=T0)
    assert own == {
        "found": True,
        "reference": {"kind": "blobs", "owner": pid_a, "digest": a_digest},
    }
    reverse = broker.fingerprint_lookup(sb, a_digest, purpose="research", now=T0)
    assert reverse == {"found": False, "reference": None}


def test_publication_requires_scope_eligibility_approval_and_owner(store: Store):
    pid_a, cid_a, secret_a = _register(store, _il_manifest())
    pid_b, cid_b, secret_b = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    sa = broker.authenticate(pid_a, cid_a, secret_a, now=T0)
    sb = broker.authenticate(pid_b, cid_b, secret_b, now=T0)
    _grant_self(broker, sa, allow_protected=False, now=T0)
    _grant_self(broker, sb, allow_protected=False, now=T0)
    broker.write_record(
        sa,
        "artifacts",
        "artifact-v1",
        {"name": "model-card-v1", "marker": "A_PUBLIC_V1"},
        purpose="research",
        now=T0,
    )
    broker.write_record(
        sa,
        "artifacts",
        "artifact-v2",
        {"name": "model-card-v2", "marker": "A_PUBLIC_V2"},
        purpose="research",
        now=T0,
    )
    broker.write_record(
        sa,
        "evaluations",
        "eval-secret",
        {"predicate": "holdout", "marker": "A_EVAL_CANARY"},
        purpose="evaluation",
        now=T0,
    )
    assert store.list_shared_records("publications") == []

    def deny_publish(fn, reason: str | None = None) -> None:
        before_shared = copy.deepcopy(store.list_shared_records("publications"))
        before_audit = len(denial_events(store))
        with pytest.raises(AccessDenied) as exc:
            fn()
        if reason is not None:
            assert exc.value.reason == reason
        assert len(denial_events(store)) == before_audit + 1
        assert store.list_shared_records("publications") == before_shared

    for bad_scope in (
        None,
        {},
        {
            "version": "not-a-version",
            "audience": "shared_registry",
            "purposes": ["retrieval"],
            "derivatives": False,
        },
        {
            "version": "1.0.0",
            "audience": "private",
            "purposes": ["retrieval"],
            "derivatives": False,
        },
        {
            "version": "1.0.0",
            "audience": "shared_registry",
            "purposes": [],
            "derivatives": False,
        },
        {
            "version": "1.0.0",
            "audience": "shared_registry",
            "purposes": ["retrieval"],
            "derivatives": False,
            "extra": True,
        },
    ):
        deny_publish(
            lambda scope=bad_scope: broker.publish(
                sa,
                pid_a,
                "artifacts",
                "artifact-v1",
                publication_id="p-bad-scope",
                scope=scope,
                eligibility=_eligibility(),
                approval=_approval(pid_a),
                now=T0,
            ),
            "invalid_scope",
        )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility={"eligible": False, "checks": {"licence": True}},
            approval=_approval(pid_a),
            now=T0,
        ),
        "not_eligible",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility=_eligibility(licence=False),
            approval=_approval(pid_a),
            now=T0,
        ),
        "not_eligible",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility={"eligible": True, "checks": {}},
            approval=_approval(pid_a),
            now=T0,
        ),
        "not_eligible",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility=_eligibility(),
            approval={},
            now=T0,
        ),
        "missing_approval",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility=_eligibility(),
            approval=_approval(pid_b),
            now=T0,
        ),
        "missing_approval",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-no",
            scope=_scope(),
            eligibility=_eligibility(),
            approval=_approval(pid_a, approved_at=T3),
            now=T0,
        ),
        "approval_not_yet_valid",
    )
    deny_publish(
        lambda: broker.publish(
            sb,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="p-b-foreign",
            scope=_scope(),
            eligibility=_eligibility(),
            approval=_approval(pid_a),
            now=T0,
        ),
        "not_authorized",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "evaluations",
            "eval-secret",
            publication_id="p-eval",
            scope=_scope(),
            eligibility=_eligibility(evaluation_boundary=True),
            approval=_approval(pid_a, protected_approved=True),
            now=T0,
        ),
        "protected_asset",
    )

    broker.grant_permission(
        sa,
        pid_a,
        purposes=["publication"],
        actions=["publish"],
        resource_kinds=["records"],
        grant_id="g-protected-publish",
        allow_protected=True,
        now=T0,
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "evaluations",
            "eval-secret",
            publication_id="p-eval-no-approval",
            scope=_scope(),
            eligibility=_eligibility(evaluation_boundary=True),
            approval=_approval(pid_a),
            now=T0,
        ),
        "protected_asset",
    )
    deny_publish(
        lambda: broker.publish(
            sa,
            pid_a,
            "evaluations",
            "eval-secret",
            publication_id="p-eval-no-boundary",
            scope=_scope(),
            eligibility=_eligibility(),
            approval=_approval(pid_a, protected_approved=True),
            now=T0,
        ),
        "protected_asset",
    )

    pub1 = broker.publish(
        sa,
        pid_a,
        "artifacts",
        "artifact-v1",
        publication_id="pub-v1",
        scope=_scope("1.0.0"),
        eligibility=_eligibility(),
        approval=_approval(pid_a, "apr-v1"),
        now=T0,
    )
    shared = store.list_shared_records("publications")
    assert [record["publication_id"] for record in shared] == ["pub-v1"]
    assert pub1["version"] == "1.0.0"
    assert shared[0]["source"] == {"kind": "artifacts", "id": "artifact-v1"}
    assert shared[0]["payload"]["marker"] == "A_PUBLIC_V1"
    assert "A_PUBLIC_V2" not in canonical_json(shared)
    assert shared[0]["scope"] == {
        "audience": "shared_registry",
        "purposes": ["retrieval"],
        "derivatives": False,
    }
    broker.publish(
        sa,
        pid_a,
        "artifacts",
        "artifact-v2",
        publication_id="pub-v2",
        scope=_scope("2.0.0", purposes=("research",), derivatives=True),
        eligibility=_eligibility(),
        approval=_approval(pid_a, "apr-v2"),
        now=T0,
    )
    shared_by_id = {
        record["publication_id"]: record for record in store.list_shared_records("publications")
    }
    assert set(shared_by_id) == {"pub-v1", "pub-v2"}
    assert shared_by_id["pub-v2"]["version"] == "2.0.0"
    assert shared_by_id["pub-v2"]["payload"]["marker"] == "A_PUBLIC_V2"
    assert shared_by_id["pub-v1"]["version"] == "1.0.0"
    assert shared_by_id["pub-v1"]["payload"]["marker"] == "A_PUBLIC_V1"

    broker.grant_permission(
        sa,
        pid_b,
        purposes=["publication"],
        actions=["publish"],
        resource_kinds=["records"],
        grant_id="g-pub-b",
        allow_protected=False,
        now=T0,
    )
    deny_publish(
        lambda: broker.publish(
            sb,
            pid_a,
            "artifacts",
            "artifact-v1",
            publication_id="pub-b-bad",
            scope=_scope(),
            eligibility=_eligibility(),
            approval=_approval(pid_b),
            now=T0,
        ),
        "missing_approval",
    )
    cross = broker.publish(
        sb,
        pid_a,
        "artifacts",
        "artifact-v1",
        publication_id="pub-b-ok",
        scope=_scope("1.0.0"),
        eligibility=_eligibility(),
        approval=_approval(pid_a, "apr-cross"),
        now=T0,
    )
    assert cross["published_by"] == pid_b
    assert cross["owner"] == pid_a
    assert cross["approval"]["approved_by"] == pid_a
    assert store.has_record(pid_a, "publications", "pub-b-ok")
    assert not store.has_record(pid_b, "publications", "pub-b-ok")
    with pytest.raises(AccessDenied) as exc:
        broker.publish(
            sb,
            pid_a,
            "evaluations",
            "eval-secret",
            publication_id="pub-eval-b",
            scope=_scope(),
            eligibility=_eligibility(evaluation_boundary=True),
            approval=_approval(pid_a, protected_approved=True),
            now=T0,
        )
    assert exc.value.reason == "protected_asset"
    assert "pub-eval-b" not in {
        record["publication_id"] for record in store.list_shared_records("publications")
    }
    published_eval = broker.publish(
        sa,
        pid_a,
        "evaluations",
        "eval-secret",
        publication_id="pub-eval-ok",
        scope=_scope("1.0.0", purposes=("evaluation",)),
        eligibility=_eligibility(evaluation_boundary=True),
        approval=_approval(pid_a, "apr-eval", protected_approved=True),
        now=T0,
    )
    assert published_eval["protected"] is True
    assert published_eval["payload"]["marker"] == "A_EVAL_CANARY"
    published_events = [
        event for event in store.read_events(pid_a) if event["type"] == "asset_published"
    ]
    assert len(published_events) == 4


def test_withdrawal_effective_time_retains_history_and_blocks_warm_cache(store: Store):
    pid, cid, secret = _register(store, _second_manifest())
    broker = PrincipalBroker(store)
    session = broker.authenticate(pid, cid, secret, now=T0)
    broker.grant_permission(
        session,
        pid,
        purposes=["research"],
        actions=["read", "write"],
        resource_kinds=["records"],
        grant_id="g-records",
        now=T0,
    )
    broker.grant_permission(
        session,
        pid,
        purposes=["research"],
        actions=["cache"],
        resource_kinds=["cache"],
        grant_id="g-cache",
        now=T0,
    )
    broker.write_record(
        session, "studies", "s1", {"title": "withdrawal study"}, purpose="research", now=T0
    )
    broker.cache_put(session, "warm-key", {"v": 1}, purpose="research", now=T0)
    assert broker.cache_get(session, "warm-key", purpose="research", now=T1)["value"] == {"v": 1}
    assert (
        broker.read_record(session, pid, "studies", "s1", purpose="research", now=T1)["title"]
        == "withdrawal study"
    )
    withdrawal_cache = broker.withdraw_grant(
        session,
        "g-cache",
        effective_at=T2,
        reason="purpose ended",
        derivative_disposition="quarantine",
        now=T1,
    )
    withdrawal_records = broker.withdraw_grant(
        session,
        "g-records",
        effective_at=T2,
        reason="end of study",
        derivative_disposition="retain_history",
        now=T1,
    )
    assert withdrawal_cache["effective_at"] == T2
    assert withdrawal_cache["derivative_disposition"] == "quarantine"
    assert withdrawal_records["derivative_disposition"] == "retain_history"
    assert broker.cache_get(session, "warm-key", purpose="research", now=T1_END) is not None
    assert (
        broker.read_record(session, pid, "studies", "s1", purpose="research", now=T1_END)["title"]
        == "withdrawal study"
    )
    with pytest.raises(AccessDenied) as exc:
        broker.cache_get(session, "warm-key", purpose="research", now=T2)
    assert exc.value.reason == "withdrawn"
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(session, pid, "studies", "s1", purpose="research", now=T3)
    assert exc.value.reason == "withdrawn"
    grants = broker.list_grants(session)
    assert {grant["grant_id"] for grant in grants} == {"g-records", "g-cache"}
    assert all(grant["version"] == 1 for grant in grants)
    withdrawals = broker.list_withdrawals(session)
    assert {item["grant_id"]: item["effective_at"] for item in withdrawals} == {
        "g-records": T2,
        "g-cache": T2,
    }
    events = store.read_events(pid)
    assert sum(1 for event in events if event["type"] == "permission_granted") == 2
    assert sum(1 for event in events if event["type"] == "permission_withdrawn") == 2
    assert store.get_record(pid, "studies", "s1")["title"] == "withdrawal study"
    assert store.verify_ledger(pid) is True
    assert len(read_denials(store, reason="withdrawn", action="cache")) == 1
    assert len(read_denials(store, reason="withdrawn", action="read")) == 1
    broker.grant_permission(
        session,
        pid,
        purposes=["research"],
        actions=["read"],
        resource_kinds=["records"],
        grant_id="g-records-2",
        effective_at=T3,
        now=T3,
    )
    assert (
        broker.read_record(session, pid, "studies", "s1", purpose="research", now=T3)["title"]
        == "withdrawal study"
    )


def test_il_divino_manifest_is_valid_and_runs_through_core(store: Store):
    manifest = _il_manifest()
    validated = validate_manifest(manifest)
    assert validated == manifest
    assert validated["identity"]["id"] == "il_divino"
    assert policy_versions(validated) == {
        "programmes": "1.0.0",
        "ontology": "0.1.0",
        "evaluation_policy": "1.0.0",
        "model_selection": "1.0.0",
    }
    programme_titles = {programme["title"] for programme in validated["programmes"]}
    assert programme_titles == {
        "Composition",
        "Visual perception",
        "Typography",
        "Design history",
        "Colour",
        "Accessibility",
        "Criticism",
    }
    assert {item["id"] for item in validated["capabilities"]} >= {
        "composition",
        "visual_perception",
        "typography",
        "design_history",
        "colour",
        "accessibility",
        "criticism",
    }
    ontology = validated["domain"]["ontology"]
    for key in (
        "elements",
        "relationships",
        "intent",
        "constraints",
        "principles",
        "competing_readings",
    ):
        assert ontology[key]
    eligibility = validated["domain"]["source_eligibility"]
    assert eligibility["licence_statuses_trainable"] == ["permissive", "attribution"]
    assert "excluded from training" in eligibility["unverified_policy"]
    protection = validated["domain"]["evaluation_protection"]
    assert protection["protected_kinds"] == ["evaluations", "holdout_exports"]
    assert protection["allowed_purposes"] == ["evaluation"]
    assert protection["publication_requires_protected_approval"] is True
    standards = validated["domain"]["expert_standards"]
    assert standards["defensible_findings"] and standards["preference"]
    assert validated["execution_scope"]["authority_executor"] == "broker"

    register_principal(store, manifest)
    assert load_principal(store, "il_divino") == validated
    secret = "il-divino-secret-canary"
    register_credential(store, "il_divino", "key-1", secret, created_at=T0)
    broker = PrincipalBroker(store)
    session = broker.authenticate("il_divino", "key-1", secret, now=T0)
    broker.grant_permission(
        session,
        "il_divino",
        purposes=["research", "evaluation"],
        actions=["read", "write", "list"],
        resource_kinds=["records"],
        grant_id="g-il",
        now=T0,
    )
    broker.write_record(
        session,
        "studies",
        "design-study",
        {"question": "Does hierarchy survive at 1440px?"},
        purpose="research",
        now=T0,
    )
    assert broker.read_record(
        session, "il_divino", "studies", "design-study", purpose="research", now=T0
    )["question"].startswith("Does hierarchy")
    broker.write_record(
        session,
        "evaluations",
        "design-holdout",
        {"predicate": "holdout split guard"},
        purpose="evaluation",
        now=T0,
    )
    assert (
        broker.read_record(
            session, "il_divino", "evaluations", "design-holdout", purpose="evaluation", now=T0
        )["predicate"]
        == "holdout split guard"
    )
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(
            session, "il_divino", "evaluations", "design-holdout", purpose="research", now=T0
        )
    assert exc.value.reason == "protected_asset"
    source = (ROOT / "src" / "il_conduttore" / "principals.py").read_text(encoding="utf-8")
    assert "il_divino" not in source
    assert "acoustic_ecology" not in source


def test_second_principal_onboarding_runs_representative_workflow(store: Store):
    register_principal(store, _il_manifest())
    second = _second_manifest()
    onboarded = onboard_principal(store, second, now=T0)
    pid = "acoustic_ecology"
    assert onboarded["principal"] == pid
    assert onboarded["manifest"]["identity"]["name"] == "Acoustic Ecology Observatory"
    assert store.has_record(pid, "principals", pid)
    schema_ids = {record["schema_id"] for record in store.list_records(pid, "schemas")}
    assert {"research-record", "pipeline", "evaluation", "representation"} <= schema_ids
    assert store.has_record(pid, "studies", "onboarding-study")
    assert store.get_record(pid, "pipelines", "onboarding-pipeline")["stages"] == [
        "ingest",
        "evaluate",
    ]
    assert store.get_record(pid, "evaluations", "onboarding-evaluation")["protected"] is True
    assert {record["programme_id"] for record in store.list_records(pid, "programmes")} == {
        "dawn_chorus",
        "wetland_health",
    }
    assert set(onboarded["records"]) >= {
        "principal",
        "manifest_digest",
        "schemas",
        "programmes",
        "studies",
        "pipelines",
        "evaluations",
    }

    secret = "acoustic-secret-canary"
    register_credential(store, pid, "key-1", secret, created_at=T0)
    broker = PrincipalBroker(store)
    sa = broker.authenticate(pid, "key-1", secret, now=T0)
    grant = _grant_self(broker, sa, now=T0)
    study = broker.write_record(
        sa,
        "studies",
        "dawn-chorus-1",
        {
            "question": "Which call clusters mark dawn chorus onset?",
            "representation": "call_spectrogram",
        },
        purpose="research",
        now=T0,
    )
    assert broker.read_record(sa, pid, "studies", "dawn-chorus-1", purpose="research", now=T0) == (
        study
    )
    broker.index_add(
        sa,
        "call-1",
        "spectrogram energy peak at 4200 hz species call",
        purpose="retrieval",
        now=T0,
    )
    assert [
        hit["entry_id"]
        for hit in broker.index_search(sa, "spectrogram 4200 hz", purpose="retrieval", now=T0)
    ] == ["call-1"]
    broker.cache_put(
        sa,
        "segment-v1",
        {"mel_bins": 64},
        purpose="research",
        recipe_version="0.4.0",
        input_version="raw-audio-v1",
        now=T0,
    )
    assert broker.cache_get(
        sa,
        "segment-v1",
        purpose="research",
        recipe_version="0.4.0",
        input_version="raw-audio-v1",
        now=T0,
    )["value"] == {"mel_bins": 64}
    broker.scratch_write(sa, "window-1", b"raw-audio-window", purpose="research", now=T0)
    assert broker.scratch_read(sa, "window-1", purpose="research", now=T0) == b"raw-audio-window"
    broker.log_event(sa, "segmented wetland recording", purpose="research", now=T0)
    job = broker.submit_job(
        sa,
        "job-1",
        task="segment_audio",
        payload={"sample": "wetland-1", "window_seconds": 10},
        purpose="research",
        now=T0,
    )
    assert job["principal"] == pid
    assert broker.claim_job(sa, "job-1", purpose="research", now=T0)["payload"]["sample"] == (
        "wetland-1"
    )
    assert (
        broker.read_record(
            sa, pid, "evaluations", "onboarding-evaluation", purpose="evaluation", now=T0
        )["protected"]
        is True
    )
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(
            sa, pid, "evaluations", "onboarding-evaluation", purpose="training", now=T0
        )
    assert exc.value.reason == "protected_asset"
    published = broker.publish(
        sa,
        pid,
        "studies",
        "dawn-chorus-1",
        publication_id="dawn-chorus-public",
        scope=_scope("0.4.0", purposes=("research",)),
        eligibility=_eligibility(source_eligibility=True),
        approval=_approval(pid, "acoustic-apr-1"),
        now=T0,
    )
    assert published["owner"] == pid and published["version"] == "0.4.0"
    assert store.get_shared_record("publications", "dawn-chorus-public")["owner"] == pid

    register_credential(store, "il_divino", "key-1", "il-secret-canary", created_at=T0)
    s_il = broker.authenticate("il_divino", "key-1", "il-secret-canary", now=T0)
    _grant_self(broker, s_il, now=T0)
    with pytest.raises(AccessDenied) as exc:
        broker.read_record(s_il, pid, "studies", "dawn-chorus-1", purpose="research", now=T0)
    assert exc.value.reason == "not_authorized"
    assert "dawn-chorus" not in str(exc.value)

    withdrawal = broker.withdraw_grant(
        sa,
        grant["grant_id"],
        effective_at=T2,
        reason="onboarding complete",
        now=T1,
    )
    assert withdrawal["effective_at"] == T2
    with pytest.raises(AccessDenied) as exc:
        broker.cache_get(
            sa,
            "segment-v1",
            purpose="research",
            recipe_version="0.4.0",
            input_version="raw-audio-v1",
            now=T2,
        )
    assert exc.value.reason == "withdrawn"
    assert len(broker.list_grants(sa)) == 1
    assert len(broker.list_withdrawals(sa)) == 1
    core_source = (ROOT / "src" / "il_conduttore" / "core.py").read_text(encoding="utf-8")
    assert "acoustic_ecology" not in core_source
    assert "il_divino" not in core_source
