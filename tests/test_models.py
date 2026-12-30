from __future__ import annotations

import hashlib

import pytest

from il_conduttore.core import (
    AccessDenied,
    Conflict,
    NotFound,
    Store,
    ValidationError,
    digest_object,
)
from il_conduttore.models import (
    LIFECYCLE_STATES,
    CancelToken,
    InferenceBackendError,
    InferenceCancelled,
    InferenceIdentityError,
    InferenceProtocolError,
    InferenceRequest,
    InferenceTimeout,
    LocalAdapterContract,
    LocalExecutionUnavailable,
    RemoteAdapter,
    RequalificationRequired,
    TransportError,
    UnsupportedParameterError,
    UnsupportedTaskError,
    approve_catalogue,
    approved_models,
    cache_weights,
    capabilities_for,
    compare_candidates,
    create_selection,
    current_lifecycle,
    current_rights,
    discover_candidates,
    get_model_revision,
    latest_passed_full_qualification,
    lifecycle_history,
    measured_capability,
    qualifications_for,
    record_measured_capability,
    record_qualification,
    record_rejection,
    record_reported_capability,
    register_candidate,
    register_catalogue,
    register_compatibility,
    register_model_revision,
    register_rights,
    register_role,
    reject_candidate,
    rejections_for,
    requalification_reasons,
    resolve_candidate,
    reuse_cached_weights,
    run_workload,
    transition_lifecycle,
    weight_cache_entry,
)

PID = "il_divino"
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64


def _spec(
    model_id: str = "ildivino-mini",
    revision: str = "2026.01",
    digest: str = DIGEST_A,
    **overrides: object,
) -> dict:
    spec: dict = {
        "model_id": model_id,
        "revision": revision,
        "architecture": "transformer-decoder",
        "publisher": "Independent Lab",
        "weights": {"digest": digest, "format": "safetensors", "size_bytes": 4},
        "tokenizer": {"kind": "sentencepiece", "revision": "tok-1"},
        "preprocessing": {"normalize": True},
        "adaptations": [],
        "runtime": {"engine": "vllm", "precisions": ["bf16"]},
    }
    spec.update(overrides)
    return spec


def _register(
    store: Store,
    revision_id: str = "rev-a",
    *,
    model_id: str = "ildivino-mini",
    revision: str = "2026.01",
    digest: str = DIGEST_A,
    **overrides: object,
) -> dict:
    spec = _spec(model_id, revision, digest, **overrides)
    return register_model_revision(store, PID, revision_id, spec)


def _rights(
    store: Store,
    revision_id: str = "rev-a",
    rights_id: str = "rights-1",
    *,
    hosted_use: bool = True,
    deployment_conditions: tuple[str, ...] = (),
    supersedes: str | None = None,
) -> dict:
    licence = {
        "name": "Community-1.0",
        "hosted_use": hosted_use,
        "commercial_use": True,
        "redistribution": False,
        "derivative_training": False,
        "synthetic_data_transfer": False,
    }
    return register_rights(
        store,
        PID,
        rights_id,
        revision_id,
        licence=licence,
        deployment_conditions=list(deployment_conditions),
        supersedes=supersedes,
    )


def _role(store: Store, role: str = "generation") -> dict:
    return register_role(
        store,
        PID,
        role,
        downstream_decision="select production generation backend",
        protected_behaviors=["no_secret_leakage"],
    )


def _env(provider_revision: str = "prov-1", precision: str = "bf16") -> dict:
    return {
        "engine": "vllm",
        "engine_version": "0.6.0",
        "precision": precision,
        "provider": "provider-a",
        "provider_revision": provider_revision,
    }


def _probe(
    store: Store,
    revision_id: str = "rev-a",
    qualification_id: str = "q-probe-1",
    *,
    role: str = "generation",
    provider_revision: str = "prov-1",
    precision: str = "bf16",
    status: str = "passed",
) -> dict:
    return record_qualification(
        store,
        PID,
        qualification_id,
        revision_id=revision_id,
        role=role,
        stage="probe",
        status=status,
        capability_measured="instruction_following",
        tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
        presentation={"template": "chat-v1"},
        environment=_env(provider_revision, precision),
        evidence=[{"kind": "qualification_probe", "ref": "probe-run-1"}],
        measurements={
            "quality": {
                "metric": "probe_score",
                "value": 0.8,
                "direction": "higher_is_better",
            }
        },
        limitations=["probe is a cheap smoke check only"],
        reasons=["capability check failed"] if status == "failed" else (),
    )


def _full(
    store: Store,
    revision_id: str = "rev-a",
    qualification_id: str = "q-full-1",
    *,
    probe_id: str = "q-probe-1",
    role: str = "generation",
    provider_revision: str = "prov-1",
    precision: str = "bf16",
    quality: float = 0.9,
    cost: float = 1.2,
    latency: float = 300.0,
    resources: float = 12.0,
    adaptability: bool = True,
    behaviors: dict[str, bool] | None = None,
    status: str = "passed",
) -> dict:
    if behaviors is None:
        behaviors = {"no_secret_leakage": True}
    measurements = {
        "quality": {
            "metric": "pairwise_win_rate",
            "value": quality,
            "direction": "higher_is_better",
        },
        "resources": {
            "metric": "peak_memory_gb",
            "value": resources,
            "direction": "lower_is_better",
        },
        "latency": {"metric": "p95_ms", "value": latency, "direction": "lower_is_better"},
        "cost": {"metric": "usd_per_million_tokens", "value": cost, "direction": "lower_is_better"},
        "adaptability": {
            "metric": "adapter_supported",
            "value": adaptability,
            "direction": "higher_is_better",
        },
    }
    return record_qualification(
        store,
        PID,
        qualification_id,
        revision_id=revision_id,
        role=role,
        stage="full",
        status=status,
        capability_measured="instruction_following",
        tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
        presentation={"template": "chat-v1"},
        environment=_env(provider_revision, precision),
        evidence=[
            {"kind": "qualification_probe", "ref": probe_id},
            {"kind": "paired_evaluation", "ref": "eval-7"},
        ],
        measurements=measurements,
        protected_behaviors=behaviors,
        limitations=["evaluated on two public tasks only"],
        reasons=["failed protected behavior"] if status == "failed" else (),
    )


def _approve(
    store: Store,
    revision_id: str = "rev-a",
    qualification_id: str = "q-full-1",
    *,
    role: str = "generation",
    provider_revision: str = "prov-1",
) -> dict:
    candidate_id = f"lc-cand-{revision_id}"
    register_candidate(
        store,
        PID,
        candidate_id,
        revision_id=revision_id,
        role=role,
        provider_revision=provider_revision,
    )
    qualified = transition_lifecycle(
        store,
        PID,
        f"lc-qual-{revision_id}",
        revision_id=revision_id,
        role=role,
        provider_revision=provider_revision,
        state="qualified",
        supersedes=candidate_id,
        evidence_refs=[qualification_id],
    )
    return transition_lifecycle(
        store,
        PID,
        f"lc-appr-{revision_id}",
        revision_id=revision_id,
        role=role,
        provider_revision=provider_revision,
        state="approved",
        supersedes=qualified["id"],
    )


def _identity(
    revision_id: str = "rev-a",
    *,
    model_id: str = "ildivino-mini",
    revision: str = "2026.01",
) -> dict:
    return {
        "model_id": model_id,
        "revision_id": revision_id,
        "revision": revision,
        "publisher": "Independent Lab",
    }


def _transport(
    identity: dict,
    output: object = "answer",
    *,
    provider_revision: str = "prov-1",
    calls: list | None = None,
):
    def transport(call: dict, *, cancel: CancelToken | None = None) -> dict:
        assert cancel is not None
        if calls is not None:
            calls.append(call)
        return {
            "model_id": identity["model_id"],
            "revision_id": identity["revision_id"],
            "provider_revision": provider_revision,
            "output": output,
            "usage": {"output_tokens": 4},
        }

    return transport


def _adapter(
    transport,
    *,
    backend_id: str = "backend-a",
    revision_id: str = "rev-a",
    model_id: str = "ildivino-mini",
    provider_revision: str = "prov-1",
    precision: str = "bf16",
    qualification_id: str | None = None,
    clock=None,
    **overrides: object,
) -> RemoteAdapter:
    kwargs: dict = {
        "backend_id": backend_id,
        "model_identity": _identity(revision_id, model_id=model_id),
        "provider": "provider-a",
        "provider_revision": provider_revision,
        "precision": precision,
        "transport": transport,
        "supported_parameters": {
            "text": ["max_output_tokens", "dimensions"],
            "embedding": ["dimensions"],
            "structured": ["json_mode"],
        },
        "supported_precisions": ["bf16", "int8"],
        "supported_templates": ["chat-v1"],
        "qualification_id": qualification_id,
        "clock": clock,
    }
    kwargs.update(overrides)
    return RemoteAdapter(**kwargs)


def _request(
    request_id: str = "req-1",
    *,
    task: str = "text",
    inputs: dict | None = None,
    workload_id: str = "workload-1",
    **kwargs: object,
) -> InferenceRequest:
    if inputs is None:
        inputs = {"prompt": "hello"}
    return InferenceRequest(
        request_id=request_id,
        workload_id=workload_id,
        task=task,
        inputs=inputs,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# H17: model revisions, licence separation, discovery, capabilities and cache
# ---------------------------------------------------------------------------


def test_revision_records_are_immutable_and_keep_rights_separate(store: Store):
    revision = _register(store, "rev-a")
    assert revision["id"] == "rev-a"
    assert revision["model_id"] == "ildivino-mini"
    assert revision["weights"]["digest"] == DIGEST_A
    assert revision["tokenizer"]["revision"] == "tok-1"
    assert "licence" not in revision
    assert "performance" not in revision
    with pytest.raises(Conflict):
        _register(store, "rev-a", architecture="different-architecture")
    with pytest.raises(ValidationError):
        register_model_revision(store, PID, "rev-bad", _spec(licence={"name": "x"}))
    with pytest.raises(ValidationError):
        register_model_revision(store, PID, "rev-bad", _spec(performance={"score": 0.9}))

    rights = _rights(store, "rev-a")
    assert rights["revision_id"] == "rev-a"
    assert rights["licence"]["hosted_use"] is True
    assert current_rights(store, PID, "rev-a")["id"] == "rights-1"
    assert "licence" not in get_model_revision(store, PID, "rev-a")

    with pytest.raises(ValidationError):
        register_compatibility(
            store,
            PID,
            "compat-bad",
            "rev-a",
            environment=_env(),
            status="unsupported",
        )
    compat = register_compatibility(
        store,
        PID,
        "compat-1",
        "rev-a",
        environment=_env(),
        status="supported",
        evidence_ref="runtime-check-1",
    )
    assert compat["status"] == "supported"
    assert "licence" not in compat


def test_catalogue_discovery_requires_approved_catalogue(store: Store):
    register_catalogue(
        store,
        PID,
        "cat-proposed",
        publisher="Community Catalogue",
        entries=[{"revision_id": "cat-rev", "spec": _spec()}],
        approved=False,
    )
    with pytest.raises(AccessDenied):
        discover_candidates(store, PID, catalogue_id="cat-proposed")
    with pytest.raises(AccessDenied):
        resolve_candidate(store, PID, catalogue_id="cat-proposed", revision_id="cat-rev")
    assert discover_candidates(store, PID) == []
    with pytest.raises(ValidationError):
        approve_catalogue(
            store,
            PID,
            "cat-proposed",
            "cat-approved",
            approved_by="",
        )
    approved = approve_catalogue(
        store,
        PID,
        "cat-proposed",
        "cat-approved",
        approved_by="model-governance-board",
    )
    assert approved["approved"] is True
    assert approved["supersedes"] == "cat-proposed"
    candidates = discover_candidates(store, PID)
    assert len(candidates) == 1
    assert candidates[0]["revision_id"] == "cat-rev"
    assert candidates[0]["spec_digest"] == digest_object(_spec())
    resolved = resolve_candidate(store, PID, catalogue_id="cat-approved", revision_id="cat-rev")
    assert resolved["id"] == "cat-rev"
    with pytest.raises(NotFound):
        resolve_candidate(store, PID, catalogue_id="cat-approved", revision_id="cat-missing")


def test_reported_and_measured_capabilities_are_distinguished(store: Store):
    _role(store)
    _register(store, "rev-a")
    reported = record_reported_capability(
        store,
        PID,
        "cap-reported",
        "rev-a",
        capability="instruction_following",
        value={"score": 0.95},
        source="publisher-model-card",
    )
    assert reported["source"] == "publisher-model-card"
    assert measured_capability(store, PID, "rev-a", "instruction_following") is None
    with pytest.raises(NotFound):
        record_measured_capability(
            store,
            PID,
            "cap-measured-early",
            "rev-a",
            capability="instruction_following",
            value={"score": 0.9},
            qualification_id="q-missing",
        )
    _register(store, "rev-b", digest=DIGEST_B)
    _probe(store, "rev-b", "q-probe-b")
    with pytest.raises(ValidationError):
        record_measured_capability(
            store,
            PID,
            "cap-wrong-rev",
            "rev-a",
            capability="instruction_following",
            value={"score": 0.9},
            qualification_id="q-probe-b",
        )
    _probe(store, "rev-a")
    measured = record_measured_capability(
        store,
        PID,
        "cap-measured",
        "rev-a",
        capability="instruction_following",
        value={"score": 0.88},
        qualification_id="q-probe-1",
        environment=_env(),
    )
    assert measured["evidence"]["qualification_id"] == "q-probe-1"
    capabilities = capabilities_for(store, PID, "rev-a")
    assert [record["id"] for record in capabilities["reported"]] == ["cap-reported"]
    assert [record["id"] for record in capabilities["measured"]] == ["cap-measured"]
    assert measured_capability(store, PID, "rev-a", "instruction_following")["id"] == "cap-measured"
    assert capabilities["reported"][0]["id"] != capabilities["measured"][0]["id"]


def test_weight_cache_reuse_is_safe_and_rights_checked(store: Store):
    payload = b"safe-weights-payload"
    digest = "sha256:" + hashlib.sha256(payload).hexdigest()
    _role(store)
    _register(store, "rev-a", digest=digest)
    assert weight_cache_entry(store, PID, "rev-a") is None
    with pytest.raises(NotFound):
        reuse_cached_weights(store, PID, "rev-a")
    with pytest.raises(ValidationError):
        cache_weights(store, PID, "rev-a", b"tampered-payload")
    entry = cache_weights(store, PID, "rev-a", payload)
    assert entry["digest"] == digest
    assert entry["size_bytes"] == len(payload)
    assert weight_cache_entry(store, PID, "rev-a")["digest"] == digest

    with pytest.raises(AccessDenied):
        reuse_cached_weights(store, PID, "rev-a")
    _rights(store, "rev-a")
    assert reuse_cached_weights(store, PID, "rev-a") == payload

    _rights(
        store,
        "rev-a",
        "rights-no-cache",
        deployment_conditions=("no_weight_caching",),
        supersedes="rights-1",
    )
    with pytest.raises(AccessDenied):
        reuse_cached_weights(store, PID, "rev-a")

    _rights(store, "rev-a", "rights-allowed", supersedes="rights-no-cache")
    assert reuse_cached_weights(store, PID, "rev-a", require_approved=False) == payload
    with pytest.raises(ValidationError):
        reuse_cached_weights(store, PID, "rev-a", require_approved=True, provider_revision="prov-1")
    _probe(store, "rev-a")
    _full(store, "rev-a")
    register_candidate(
        store,
        PID,
        "lc-cand-wait",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
    )
    with pytest.raises(AccessDenied):
        reuse_cached_weights(store, PID, "rev-a", require_approved=True, provider_revision="prov-1")
    transition_lifecycle(
        store,
        PID,
        "lc-qual-wait",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="qualified",
        supersedes="lc-cand-wait",
        evidence_refs=["q-full-1"],
    )
    transition_lifecycle(
        store,
        PID,
        "lc-appr-wait",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="approved",
        supersedes="lc-qual-wait",
    )
    assert (
        reuse_cached_weights(store, PID, "rev-a", require_approved=True, provider_revision="prov-1")
        == payload
    )
    register_candidate(
        store,
        PID,
        "lc-cand-prov2",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-2",
    )
    with pytest.raises(AccessDenied):
        reuse_cached_weights(store, PID, "rev-a", require_approved=True, provider_revision="prov-2")

    _register(store, "rev-b", digest=DIGEST_B)
    _rights(store, "rev-b", "rights-b")
    with pytest.raises(NotFound):
        reuse_cached_weights(store, PID, "rev-b")


# ---------------------------------------------------------------------------
# H18: roles, probe-first qualification, multi-objective comparison
# ---------------------------------------------------------------------------


def test_role_registration_and_probe_before_full_experiment(store: Store):
    with pytest.raises(ValidationError):
        register_role(
            store,
            PID,
            "orchestrator",
            downstream_decision="not a research role",
            protected_behaviors=["x"],
        )
    role = _role(store)
    assert role["protected_behaviors"] == ["no_secret_leakage"]
    _register(store, "rev-a")

    with pytest.raises(ValidationError):
        _full(store, "rev-a")  # no probe yet
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-probe-bad-evidence",
            revision_id="rev-a",
            role="generation",
            stage="probe",
            status="passed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "smoke_run", "ref": "run-1"}],
        )
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-probe-fail-unreasoned",
            revision_id="rev-a",
            role="generation",
            stage="probe",
            status="failed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "qualification_probe", "ref": "probe-run-1"}],
        )
    failed_probe = _probe(store, "rev-a", "q-probe-fail", status="failed")
    assert failed_probe["status"] == "failed"
    with pytest.raises(ValidationError):
        _full(store, "rev-a", "q-full-after-failed", probe_id="q-probe-fail")

    probe = _probe(store, "rev-a", "q-probe-1")
    assert probe["status"] == "passed"
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-full-no-behaviors",
            revision_id="rev-a",
            role="generation",
            stage="full",
            status="passed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "qualification_probe", "ref": "q-probe-1"}],
            measurements={
                "quality": {"metric": "win_rate", "value": 0.9, "direction": "higher_is_better"}
            },
        )
    with pytest.raises(ValidationError):
        _full(store, "rev-a", "q-full-wrong-behavior", behaviors={"other": True})
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-full-no-probe-ref",
            revision_id="rev-a",
            role="generation",
            stage="full",
            status="passed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "qualification_probe", "ref": "probe-run-1"}],
            measurements={
                "quality": {"metric": "win_rate", "value": 0.9, "direction": "higher_is_better"}
            },
            protected_behaviors={"no_secret_leakage": True},
        )
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-full-no-quality",
            revision_id="rev-a",
            role="generation",
            stage="full",
            status="passed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "qualification_probe", "ref": "q-probe-1"}],
            measurements={"cost": {"metric": "usd", "value": 1.0, "direction": "lower_is_better"}},
            protected_behaviors={"no_secret_leakage": True},
        )
    with pytest.raises(ValidationError):
        record_qualification(
            store,
            PID,
            "q-full-fail-unreasoned",
            revision_id="rev-a",
            role="generation",
            stage="full",
            status="failed",
            capability_measured="instruction_following",
            tokenizer={"kind": "sentencepiece", "revision": "tok-1"},
            presentation={"template": "chat-v1"},
            environment=_env(),
            evidence=[{"kind": "qualification_probe", "ref": "q-probe-1"}],
            protected_behaviors={"no_secret_leakage": True},
        )
    failed_full = _full(store, "rev-a", "q-full-fail", status="failed")
    assert failed_full["status"] == "failed"
    assert failed_full["reasons"] == ["failed protected behavior"]
    behavioral_fail = _full(
        store,
        "rev-a",
        "q-full-behavior-fail",
        behaviors={"no_secret_leakage": False},
        status="failed",
    )
    assert behavioral_fail["protected_behaviors"] == {"no_secret_leakage": False}

    full = _full(store, "rev-a", "q-full-1")
    assert full["stage"] == "full"
    assert full["capability_measured"] == "instruction_following"
    assert full["environment"]["provider_revision"] == "prov-1"
    assert full["presentation"]["template"] == "chat-v1"
    assert full["tokenizer"]["revision"] == "tok-1"
    assert full["limitations"] == ["evaluated on two public tasks only"]
    assert [q["id"] for q in qualifications_for(store, PID, "rev-a", stage="probe")] == [
        "q-probe-1",
        "q-probe-fail",
    ]
    assert sorted(q["id"] for q in qualifications_for(store, PID, "rev-a", status="failed")) == [
        "q-full-behavior-fail",
        "q-full-fail",
        "q-probe-fail",
    ]
    assert [
        q["id"]
        for q in qualifications_for(store, PID, "rev-a")
        if q["id"] == "q-full-fail-unreasoned"
    ] == []
    latest = latest_passed_full_qualification(
        store, PID, "rev-a", "generation", provider_revision="prov-1"
    )
    assert latest["id"] == "q-full-1"


def test_multi_objective_qualification_records_limitations_and_evidence(store: Store):
    _role(store)
    specs = {
        "rev-a": {"model_id": "ildivino-mini", "quality": 0.9, "cost": 1.2, "latency": 300.0},
        "rev-b": {"model_id": "ildivino-b", "quality": 0.85, "cost": 0.8, "latency": 200.0},
        "rev-c": {"model_id": "ildivino-c", "quality": 0.7, "cost": 1.5, "latency": 400.0},
        "rev-d": {"model_id": "ildivino-d", "quality": 0.97, "cost": 0.5, "latency": 100.0},
        "rev-e": {"model_id": "ildivino-e", "quality": 0.6, "cost": 1.0, "latency": 350.0},
        "rev-f": {"model_id": "ildivino-f", "quality": 0.6, "cost": 1.0, "latency": 350.0},
    }
    for index, (revision_id, info) in enumerate(specs.items()):
        _register(
            store,
            revision_id,
            model_id=info["model_id"],
            revision=f"2026.0{index + 1}",
            digest=f"sha256:{index:064x}",
        )
    for revision_id in ("rev-a", "rev-b", "rev-c", "rev-d", "rev-e"):
        _rights(
            store,
            revision_id,
            f"rights-{revision_id}",
            hosted_use=revision_id != "rev-d",
        )
    for index, revision_id in enumerate(("rev-a", "rev-b", "rev-c", "rev-d")):
        _probe(store, revision_id, f"q-probe-{revision_id}")
        _full(
            store,
            revision_id,
            f"q-full-{revision_id}",
            probe_id=f"q-probe-{revision_id}",
            quality=specs[revision_id]["quality"],
            cost=specs[revision_id]["cost"],
            latency=specs[revision_id]["latency"],
            resources=8.0 + index * 2,
            adaptability=revision_id != "rev-c",
        )
    _probe(store, "rev-e", "q-probe-rev-e")

    comparisons = compare_candidates(
        store,
        PID,
        "generation",
        ["rev-a", "rev-b", "rev-c", "rev-d", "rev-e", "rev-f"],
    )
    by_revision = {item["revision_id"]: item for item in comparisons}
    for item in comparisons:
        assert set(item["dimensions"]) == {
            "quality",
            "resources",
            "latency",
            "cost",
            "adaptability",
            "licence",
        }
        assert "aggregate_score" not in item
        assert "score" not in item

    assert by_revision["rev-a"]["eligible"] is True
    assert by_revision["rev-a"]["dimensions"]["quality"]["status"] == "measured"
    assert by_revision["rev-a"]["dimensions"]["quality"]["value"] == 0.9
    assert by_revision["rev-a"]["dimensions"]["adaptability"]["value"] is True
    assert by_revision["rev-a"]["dimensions"]["licence"]["status"] == "permitted"
    assert by_revision["rev-a"]["qualification_id"] == "q-full-rev-a"
    assert "q-full-rev-a" in by_revision["rev-a"]["evidence_refs"]
    assert "rights-rev-a" in by_revision["rev-a"]["evidence_refs"]
    assert by_revision["rev-a"]["limitations"] == ["evaluated on two public tasks only"]

    assert by_revision["rev-c"]["eligible"] is True  # eligible, but dominated by rev-a
    assert by_revision["rev-d"]["eligible"] is False
    assert by_revision["rev-d"]["gate_failures"] == ["licence_denied:hosted_use"]
    assert by_revision["rev-d"]["dimensions"]["licence"]["status"] == "denied"
    assert by_revision["rev-e"]["eligible"] is False
    assert "full_qualification_required" in by_revision["rev-e"]["gate_failures"]
    assert by_revision["rev-f"]["eligible"] is False
    assert "qualification_missing" in by_revision["rev-f"]["gate_failures"]
    assert by_revision["rev-f"]["dimensions"]["quality"]["status"] == "unavailable"

    with pytest.raises(ValidationError):
        create_selection(
            store,
            PID,
            "sel-dominated",
            role="generation",
            revision_ids=["rev-a", "rev-b", "rev-c"],
            decision_rule="prefer quality",
            selected="rev-c",
        )
    with pytest.raises(ValidationError):
        create_selection(
            store,
            PID,
            "sel-ineligible",
            role="generation",
            revision_ids=["rev-a", "rev-d"],
            decision_rule="prefer quality",
            selected="rev-d",
        )
    selection = create_selection(
        store,
        PID,
        "sel-1",
        role="generation",
        revision_ids=["rev-a", "rev-b", "rev-c", "rev-d", "rev-e", "rev-f"],
        decision_rule="prefer measured quality unless cost or latency exceeds review thresholds",
        selected="rev-a",
        limitations=["only two evaluation tasks and one provider revision"],
        reconsideration_conditions=["reconsider after provider revision change"],
    )
    assert selection["selected"] == "rev-a"
    assert set(selection["non_dominated"]) == {"rev-a", "rev-b"}
    assert selection["decision_rule"].startswith("prefer measured quality")
    assert selection["limitations"] == ["only two evaluation tasks and one provider revision"]
    assert selection["reconsideration_conditions"] == ["reconsider after provider revision change"]
    assert selection["rejections"]["rev-d"]["gate_failures"] == ["licence_denied:hosted_use"]
    assert selection["rejections"]["rev-e"]["gate_failures"] == ["full_qualification_required"]
    assert "rev-a" not in selection["rejections"]
    compared = {item["revision_id"]: item for item in selection["comparisons"]}
    assert "q-full-rev-a" in compared["rev-a"]["evidence_refs"]
    assert "rights-rev-a" in compared["rev-a"]["evidence_refs"]
    for item in selection["comparisons"]:
        if item["eligible"]:
            assert item["evidence_refs"]

    rejection = record_rejection(
        store,
        PID,
        "rej-e",
        revision_id="rev-e",
        role="generation",
        provider_revision="prov-1",
        reasons=["probe score below threshold"],
        reconsideration_conditions=["reconsider after supervised fine-tune"],
        evidence_refs=["q-probe-rev-e"],
    )
    assert rejection["reasons"] == ["probe score below threshold"]
    assert rejection["reconsideration_conditions"] == ["reconsider after supervised fine-tune"]
    assert [item["id"] for item in rejections_for(store, PID, revision_id="rev-e")] == ["rej-e"]
    with pytest.raises(ValidationError):
        record_rejection(
            store,
            PID,
            "rej-bad-ref",
            revision_id="rev-e",
            role="generation",
            provider_revision="prov-1",
            reasons=["x"],
            reconsideration_conditions=["y"],
            evidence_refs=["missing-ref"],
        )
    with pytest.raises(ValidationError):
        record_rejection(
            store,
            PID,
            "rej-bad-conditions",
            revision_id="rev-e",
            role="generation",
            provider_revision="prov-1",
            reasons=["x"],
            reconsideration_conditions=[],
            evidence_refs=["q-probe-rev-e"],
        )


# ---------------------------------------------------------------------------
# H19: inference contracts, adapters and attributable multi-backend workloads
# ---------------------------------------------------------------------------


def test_requests_cover_all_tasks_and_adapter_rejects_unsupported_parameters():
    text = _request("req-text")
    image = _request("req-image", task="image", inputs={"image": "img://x"})
    embedding = _request("req-embed", task="embedding", inputs={"texts": ["a", "b"]})
    structured = _request(
        "req-structured",
        task="structured",
        inputs={
            "prompt": "extract",
            "schema": {
                "type": "object",
                "required": ["answer"],
                "properties": {"answer": {"type": "string"}},
            },
        },
    )
    multimodal = _request(
        "req-multimodal",
        task="multimodal",
        inputs={"prompt": "describe", "images": ["img://a", "img://b"]},
    )
    assert [request.task for request in (text, image, embedding, structured, multimodal)] == [
        "text",
        "image",
        "embedding",
        "structured",
        "multimodal",
    ]
    assert text.request_record()["inputs"] == {"prompt": "hello"}

    with pytest.raises(ValidationError):
        _request("bad", inputs={"prompt": "hi", "extra": 1})
    with pytest.raises(ValidationError):
        _request(
            "bad",
            inputs={"prompt": "hi", "messages": [{"role": "user", "content": "x"}]},
        )
    with pytest.raises(ValidationError):
        _request("bad", task="structured", inputs={"prompt": "hi"})
    with pytest.raises(ValidationError):
        _request("bad", task="image", inputs={"image": "img://x", "prompt": ""})
    with pytest.raises(ValidationError):
        _request(
            "bad",
            task="multimodal",
            inputs={"prompt": "hi", "image": "img://a", "images": ["img://b"]},
        )
    with pytest.raises(ValidationError):
        _request("bad", timeout_s=0)
    with pytest.raises(UnsupportedParameterError):
        _request("bad", task="image", inputs={"image": "img://x"}, stream=True)

    adapter = _adapter(_transport(_identity()))
    with pytest.raises(UnsupportedParameterError):
        adapter.invoke(_request(parameters={"top_k": 5}))
    with pytest.raises(UnsupportedParameterError):
        adapter.invoke(_request(sampling={"beam_width": 2}))
    with pytest.raises(UnsupportedParameterError):
        adapter.invoke(_request(template="chat-v2"))
    with pytest.raises(UnsupportedParameterError):
        adapter.invoke(_request(precision="fp32"))
    with pytest.raises(UnsupportedTaskError):
        adapter.invoke(_request("req-image", task="image", inputs={"image": "img://x"}))
    with pytest.raises(UnsupportedParameterError):
        adapter.invoke(
            _request(
                "req-embed",
                task="embedding",
                inputs={"texts": ["a"]},
                parameters={"dimensions": 0},
            )
        )


def test_remote_adapter_identity_timeout_cancellation_and_error_semantics():
    calls: list = []
    adapter = _adapter(
        _transport(_identity(), output="world", calls=calls), qualification_id="q-full-1"
    )
    result = adapter.invoke(
        _request(
            parameters={"max_output_tokens": 16},
            sampling={"temperature": 0.0},
            template="chat-v1",
            precision="int8",
            timeout_s=2.5,
        )
    )
    assert result.output == "world"
    assert result.backend_id == "backend-a"
    assert result.model_id == "ildivino-mini"
    assert result.revision_id == "rev-a"
    assert result.provider_revision == "prov-1"
    assert result.precision == "int8"
    assert result.measurements["batch_size"] == 1
    assert result.measurements["streamed"] is False
    assert result.qualification_id == "q-full-1"
    assert result.template_digest == digest_object("chat-v1")
    assert calls[0]["model"]["model_id"] == "ildivino-mini"
    assert calls[0]["model"]["provider_revision"] == "prov-1"
    assert calls[0]["timeout_s"] == 2.5
    assert calls[0]["precision"] == "int8"

    wrong_revision = _adapter(_transport(_identity("rev-other")))
    with pytest.raises(InferenceIdentityError):
        wrong_revision.invoke(_request())
    wrong_provider = _adapter(_transport(_identity(), provider_revision="prov-other"))
    with pytest.raises(InferenceIdentityError):
        wrong_provider.invoke(_request())

    def error_transport(call: dict, *, cancel: CancelToken | None = None) -> dict:
        return {"error": {"code": "rate_limited", "message": "slow down", "retryable": True}}

    with pytest.raises(InferenceBackendError) as error_info:
        _adapter(error_transport).invoke(_request())
    assert error_info.value.code == "rate_limited"
    assert error_info.value.retryable is True

    def transport_error(call: dict, *, cancel: CancelToken | None = None) -> dict:
        raise TransportError("unavailable", "backend down", retryable=True)

    with pytest.raises(InferenceBackendError) as transport_info:
        _adapter(transport_error).invoke(_request())
    assert transport_info.value.code == "unavailable"
    assert transport_info.value.retryable is True

    def malformed_error(call: dict, *, cancel: CancelToken | None = None) -> dict:
        return {"error": {"retryable": True}}

    with pytest.raises(InferenceProtocolError):
        _adapter(malformed_error).invoke(_request())

    def slow_transport(call: dict, *, cancel: CancelToken | None = None) -> dict:
        raise TimeoutError("took too long")

    with pytest.raises(InferenceTimeout):
        _adapter(slow_transport).invoke(_request())

    ticks = iter([0.0, 5.0])
    timed_adapter = _adapter(_transport(_identity()), clock=lambda: next(ticks))
    with pytest.raises(InferenceTimeout):
        timed_adapter.invoke(_request(timeout_s=1.0))

    cancelled = CancelToken()
    cancelled.cancel()
    unused_calls: list = []
    with pytest.raises(InferenceCancelled):
        _adapter(_transport(_identity(), calls=unused_calls)).invoke(_request(), cancel=cancelled)
    assert unused_calls == []

    token = CancelToken()

    def cancelling_transport(call: dict, *, cancel: CancelToken | None = None) -> dict:
        assert cancel is not None
        cancel.cancel()
        return {
            "model_id": "ildivino-mini",
            "revision_id": "rev-a",
            "provider_revision": "prov-1",
            "output": "x",
        }

    with pytest.raises(InferenceCancelled):
        _adapter(cancelling_transport).invoke(_request(), cancel=token)


def test_remote_adapter_streaming_batching_and_local_contract():
    def stream_transport(call: dict, *, cancel: CancelToken | None = None):
        assert call["stream"] is True
        return iter(
            [
                {
                    "model_id": "ildivino-mini",
                    "revision_id": "rev-a",
                    "provider_revision": "prov-1",
                    "delta": "Hel",
                },
                {"delta": "lo"},
                {"delta": "!", "done": True, "usage": {"output_tokens": 3}},
            ]
        )

    streamed = _adapter(stream_transport).invoke(_request(stream=True, timeout_s=1.0))
    assert streamed.output == "Hello!"
    assert streamed.streamed is True
    assert streamed.chunk_count == 3
    assert streamed.measurements["chunks"] == 3
    assert streamed.usage == {"output_tokens": 3}

    def no_done_transport(call: dict, *, cancel: CancelToken | None = None):
        return iter(
            [
                {
                    "model_id": "ildivino-mini",
                    "revision_id": "rev-a",
                    "provider_revision": "prov-1",
                    "delta": "x",
                }
            ]
        )

    with pytest.raises(InferenceProtocolError):
        _adapter(no_done_transport).invoke(_request(stream=True))

    def no_identity_stream(call: dict, *, cancel: CancelToken | None = None):
        return iter([{"delta": "x"}, {"delta": "y", "done": True}])

    with pytest.raises(InferenceIdentityError):
        _adapter(no_identity_stream).invoke(_request(stream=True))

    batch_calls: list = []

    def batch_transport(call: dict, *, cancel: CancelToken | None = None) -> list:
        batch_calls.append(call)
        assert call["batch_size"] == len(call["requests"]) == 2
        return [
            {
                "request_id": item["request_id"],
                "model_id": "ildivino-mini",
                "revision_id": "rev-a",
                "provider_revision": "prov-1",
                "output": f"out-{item['request_id']}",
                "usage": {"output_tokens": 1},
            }
            for item in call["requests"]
        ]

    batch_adapter = _adapter(batch_transport, max_batch_size=2)
    batch_results = batch_adapter.batch([_request("req-a"), _request("req-b")])
    assert [item.output for item in batch_results] == ["out-req-a", "out-req-b"]
    assert [item.batch_size for item in batch_results] == [2, 2]
    assert len(batch_calls) == 1
    with pytest.raises(UnsupportedParameterError):
        batch_adapter.batch([_request("req-a", stream=True)])
    with pytest.raises(UnsupportedParameterError):
        batch_adapter.batch([_request("req-a")], batch_size=3)

    def mismatched_batch_transport(call: dict, *, cancel: CancelToken | None = None) -> list:
        return [
            {
                "request_id": "req-other",
                "model_id": "ildivino-mini",
                "revision_id": "rev-a",
                "provider_revision": "prov-1",
                "output": "x",
            }
        ]

    with pytest.raises(InferenceProtocolError):
        _adapter(mismatched_batch_transport, max_batch_size=2).batch([_request("req-a")])

    contract = LocalAdapterContract(
        backend_id="local-a",
        model_identity=_identity(),
        runtime={"engine": "llama.cpp", "precisions": ["int4", "int8"]},
        supported_parameters={"text": ["max_output_tokens"]},
    )
    record = contract.as_record()
    assert record["backend_id"] == "local-a"
    assert record["runtime"]["precisions"] == ["int4", "int8"]
    assert record["supported_parameters"] == {"text": ["max_output_tokens"]}
    with pytest.raises(LocalExecutionUnavailable):
        contract.invoke(_request())
    with pytest.raises(LocalExecutionUnavailable):
        contract.batch([_request()])
    with pytest.raises(ValidationError):
        LocalAdapterContract(
            backend_id="local-b",
            model_identity=_identity(),
            runtime={"engine": "llama.cpp", "precisions": []},
        )


def test_workload_runs_on_two_qualified_backends_with_attribution(store: Store):
    _role(store)
    _register(store, "rev-a", digest=DIGEST_A)
    _register(store, "rev-b", model_id="ildivino-base", revision="2026.02", digest=DIGEST_B)
    _rights(store, "rev-a", "rights-a")
    _rights(store, "rev-b", "rights-b")
    _probe(store, "rev-a", "q-probe-a")
    _probe(store, "rev-b", "q-probe-b")
    _full(store, "rev-a", "q-full-a", probe_id="q-probe-a", quality=0.9)
    _full(store, "rev-b", "q-full-b", probe_id="q-probe-b", quality=0.84)
    _approve(store, "rev-a", "q-full-a")
    _approve(store, "rev-b", "q-full-b")

    adapters = [
        _adapter(
            _transport(_identity("rev-a"), output="alpha"),
            backend_id="backend-a",
            revision_id="rev-a",
            qualification_id="q-full-a",
        ),
        _adapter(
            _transport(
                _identity("rev-b", model_id="ildivino-base", revision="2026.02"), output="beta"
            ),
            backend_id="backend-b",
            revision_id="rev-b",
            model_id="ildivino-base",
            qualification_id="q-full-b",
        ),
    ]
    request = _request("req-1", workload_id="workload-1")
    record = run_workload(
        store,
        PID,
        "run-1",
        workload_id="workload-1",
        role="generation",
        requests=[request],
        adapters=adapters,
    )
    assert [backend["backend_id"] for backend in record["backends"]] == [
        "backend-a",
        "backend-b",
    ]
    assert [item["output"] for item in record["results"]] == ["alpha", "beta"]
    assert [item["model_id"] for item in record["results"]] == ["ildivino-mini", "ildivino-base"]
    assert [item["qualification_id"] for item in record["results"]] == ["q-full-a", "q-full-b"]
    assert [item["provider_revision"] for item in record["results"]] == ["prov-1", "prov-1"]
    assert all("latency_ms" in item["measurements"] for item in record["results"])
    assert store.get_record(PID, "inference_runs", "run-1") == record

    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-unqualified",
            workload_id="workload-1",
            role="generation",
            requests=[request],
            adapters=[_adapter(_transport(_identity()), qualification_id=None)],
        )
    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-probe-only",
            workload_id="workload-1",
            role="generation",
            requests=[request],
            adapters=[
                _adapter(
                    _transport(_identity()),
                    qualification_id="q-probe-a",
                )
            ],
        )
    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-wrong-provider",
            workload_id="workload-1",
            role="generation",
            requests=[request],
            adapters=[
                _adapter(
                    _transport(_identity()),
                    provider_revision="prov-2",
                    qualification_id="q-full-a",
                )
            ],
        )
    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-wrong-precision",
            workload_id="workload-1",
            role="generation",
            requests=[request],
            adapters=[
                _adapter(
                    _transport(_identity()),
                    precision="int8",
                    qualification_id="q-full-a",
                )
            ],
        )
    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-wrong-workload",
            workload_id="workload-1",
            role="generation",
            requests=[_request("req-2", workload_id="workload-other")],
            adapters=adapters,
        )
    with pytest.raises(ValidationError):
        run_workload(
            store,
            PID,
            "run-duplicate",
            workload_id="workload-1",
            role="generation",
            requests=[request],
            adapters=adapters + [adapters[0]],
        )


# ---------------------------------------------------------------------------
# H38: lifecycle states, staged promotion, requalification and rejections
# ---------------------------------------------------------------------------


def test_lifecycle_staged_promotion_and_approval_gate(store: Store):
    assert LIFECYCLE_STATES == ("candidate", "qualified", "approved", "deprecated", "withdrawn")
    _role(store)
    _register(store, "rev-a")
    assert (
        current_lifecycle(
            store, PID, revision_id="rev-a", role="generation", provider_revision="prov-1"
        )
        is None
    )
    with pytest.raises(Conflict):
        transition_lifecycle(
            store,
            PID,
            "lc-jump",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
        )
    candidate = register_candidate(
        store,
        PID,
        "lc-cand",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
    )
    assert candidate["state"] == "candidate"
    assert candidate["sequence"] == 1
    assert candidate["supersedes"] is None

    with pytest.raises(Conflict):
        transition_lifecycle(
            store,
            PID,
            "lc-bad-supersedes",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes="wrong-id",
        )
    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-early",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes=candidate["id"],
        )
    _probe(store, "rev-a")
    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-probe-only",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes=candidate["id"],
        )
    _full(store, "rev-a", "q-full-1")
    with pytest.raises(AccessDenied):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-norights",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes=candidate["id"],
        )
    _rights(store, "rev-a")
    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-badref",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes=candidate["id"],
            evidence_refs=["missing-ref"],
        )
    qualified = transition_lifecycle(
        store,
        PID,
        "lc-qual",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="qualified",
        supersedes=candidate["id"],
        evidence_refs=["q-probe-1"],
    )
    assert qualified["state"] == "qualified"
    assert qualified["sequence"] == 2
    assert qualified["supersedes"] == candidate["id"]
    assert qualified["qualification_id"] == "q-full-1"
    assert qualified["rights_id"] == "rights-1"
    assert {"q-probe-1", "q-full-1", "rights-1"} <= set(qualified["evidence_refs"])
    assert (
        current_lifecycle(
            store, PID, revision_id="rev-a", role="generation", provider_revision="prov-1"
        )["id"]
        == "lc-qual"
    )

    with pytest.raises(Conflict):
        transition_lifecycle(
            store,
            PID,
            "lc-appr-bad",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="approved",
            supersedes="lc-cand",
        )
    approved = transition_lifecycle(
        store,
        PID,
        "lc-appr",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="approved",
        supersedes="lc-qual",
    )
    assert approved["state"] == "approved"
    assert [
        record["id"]
        for record in approved_models(store, PID, role="generation", provider_revision="prov-1")
    ] == ["rev-a"]
    assert approved_models(store, PID, role="generation", provider_revision="prov-2") == []

    _register(store, "rev-fail")
    _rights(store, "rev-fail", "rights-fail")
    _probe(store, "rev-fail", "q-probe-fail")
    _full(
        store,
        "rev-fail",
        "q-full-fail",
        probe_id="q-probe-fail",
        behaviors={"no_secret_leakage": False},
    )
    register_candidate(
        store,
        PID,
        "lc-cand-fail",
        revision_id="rev-fail",
        role="generation",
        provider_revision="prov-1",
    )
    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-fail",
            revision_id="rev-fail",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes="lc-cand-fail",
        )

    _register(store, "rev-denied")
    _rights(store, "rev-denied", "rights-denied", hosted_use=False)
    _probe(store, "rev-denied", "q-probe-denied")
    _full(store, "rev-denied", "q-full-denied", probe_id="q-probe-denied")
    register_candidate(
        store,
        PID,
        "lc-cand-denied",
        revision_id="rev-denied",
        role="generation",
        provider_revision="prov-1",
    )
    with pytest.raises(AccessDenied):
        transition_lifecycle(
            store,
            PID,
            "lc-qual-denied",
            revision_id="rev-denied",
            role="generation",
            provider_revision="prov-1",
            state="qualified",
            supersedes="lc-cand-denied",
        )

    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-depr-unreasoned",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="deprecated",
            supersedes="lc-appr",
        )
    deprecated = transition_lifecycle(
        store,
        PID,
        "lc-depr",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="deprecated",
        supersedes="lc-appr",
        reasons=["superseded by newer revision"],
    )
    assert deprecated["state"] == "deprecated"
    assert deprecated["reasons"] == ["superseded by newer revision"]
    assert approved_models(store, PID, role="generation", provider_revision="prov-1") == []

    with pytest.raises(ValidationError):
        transition_lifecycle(
            store,
            PID,
            "lc-with-unreasoned",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="withdrawn",
            supersedes="lc-depr",
        )
    withdrawn = transition_lifecycle(
        store,
        PID,
        "lc-with",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-1",
        state="withdrawn",
        supersedes="lc-depr",
        reasons=["licence revoked"],
    )
    assert withdrawn["state"] == "withdrawn"
    with pytest.raises(Conflict):
        transition_lifecycle(
            store,
            PID,
            "lc-after-withdraw",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            state="approved",
            supersedes="lc-with",
        )
    history = lifecycle_history(
        store, PID, revision_id="rev-a", role="generation", provider_revision="prov-1"
    )
    assert [item["state"] for item in history] == [
        "candidate",
        "qualified",
        "approved",
        "deprecated",
        "withdrawn",
    ]
    assert [item["sequence"] for item in history] == [1, 2, 3, 4, 5]


def test_requalification_on_material_revision_or_provider_change(store: Store):
    _role(store)
    _register(store, "rev-a", revision="2026.01", digest=DIGEST_A)
    _rights(store, "rev-a")
    _probe(store, "rev-a")
    _full(store, "rev-a", "q-full-1")
    _approve(store, "rev-a", "q-full-1")

    register_model_revision(
        store,
        PID,
        "rev-b",
        _spec("ildivino-mini", "2026.02", DIGEST_B),
        supersedes="rev-a",
    )
    reasons = requalification_reasons(
        store,
        PID,
        revision_id="rev-b",
        role="generation",
        provider_revision="prov-1",
        previous_revision_id="rev-a",
    )
    assert "material_change:weights.digest" in reasons
    assert "qualification_missing:prov-1" in reasons

    _rights(store, "rev-b", "rights-b")
    _probe(store, "rev-b", "q-probe-b")
    _full(store, "rev-b", "q-full-b", probe_id="q-probe-b")
    reasons_after = requalification_reasons(
        store,
        PID,
        revision_id="rev-b",
        role="generation",
        provider_revision="prov-1",
        previous_revision_id="rev-a",
    )
    assert "material_change:weights.digest" in reasons_after
    assert "qualification_missing:prov-1" not in reasons_after

    register_candidate(
        store,
        PID,
        "lc-prov2-cand",
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-2",
    )
    with pytest.raises(RequalificationRequired):
        transition_lifecycle(
            store,
            PID,
            "lc-prov2-qual",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-2",
            state="qualified",
            supersedes="lc-prov2-cand",
        )
    provider_reasons = requalification_reasons(
        store,
        PID,
        revision_id="rev-a",
        role="generation",
        provider_revision="prov-2",
    )
    assert "provider_revision_changed:prov-1->prov-2" in provider_reasons
    assert "qualification_missing:prov-2" in provider_reasons

    _approve(store, "rev-b", "q-full-b")
    assert sorted(
        record["id"]
        for record in approved_models(store, PID, role="generation", provider_revision="prov-1")
    ) == ["rev-a", "rev-b"]

    _register(store, "rev-c", model_id="ildivino-large", revision="2026.03", digest=DIGEST_C)
    register_candidate(
        store,
        PID,
        "lc-cand-c",
        revision_id="rev-c",
        role="generation",
        provider_revision="prov-1",
    )
    with pytest.raises(ValidationError):
        reject_candidate(
            store,
            PID,
            "rej-bad-ref",
            revision_id="rev-c",
            role="generation",
            provider_revision="prov-1",
            reasons=["latency exceeds budget"],
            reconsideration_conditions=["reconsider after int8 provider"],
            evidence_refs=["missing-ref"],
        )
    with pytest.raises(ValidationError):
        reject_candidate(
            store,
            PID,
            "rej-bad-conditions",
            revision_id="rev-c",
            role="generation",
            provider_revision="prov-1",
            reasons=["latency exceeds budget"],
            reconsideration_conditions=[],
            evidence_refs=["q-full-1"],
        )
    rejection = reject_candidate(
        store,
        PID,
        "rej-c",
        revision_id="rev-c",
        role="generation",
        provider_revision="prov-1",
        reasons=["latency exceeds budget"],
        reconsideration_conditions=["reconsider after int8 provider"],
        evidence_refs=["q-full-1"],
    )
    assert rejection["reasons"] == ["latency exceeds budget"]
    assert rejection["reconsideration_conditions"] == ["reconsider after int8 provider"]
    head = current_lifecycle(
        store, PID, revision_id="rev-c", role="generation", provider_revision="prov-1"
    )
    assert head["state"] == "withdrawn"
    assert "latency exceeds budget" in head["reasons"]
    assert [item["id"] for item in rejections_for(store, PID, revision_id="rev-c")] == ["rej-c"]
    with pytest.raises(Conflict):
        reject_candidate(
            store,
            PID,
            "rej-approved",
            revision_id="rev-a",
            role="generation",
            provider_revision="prov-1",
            reasons=["no longer wanted"],
            reconsideration_conditions=["never"],
            evidence_refs=["q-full-1"],
        )
