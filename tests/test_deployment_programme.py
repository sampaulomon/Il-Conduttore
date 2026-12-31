"""Deployment programme tests: serving templates (#81), capacity (#83),
failure handling (#84), release/rollback (#104/#105), observability (#102),
and the shipped deploy/ artefacts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from il_conduttore import deployment
from il_conduttore.core import ValidationError

ROOT = Path(__file__).resolve().parents[1]
HEX = "a" * 64
DIGEST = f"sha256:{HEX}"


def _template(**over):
    t = {
        "schema_version": "1.0",
        "model_id": "m",
        "model_revision": "1.0.0",
        "tokenizer": {"kind": "tok", "revision": "1.0.0", "digest": DIGEST},
        "prompt_template": {"name": "p", "version": "1.0.0", "digest": DIGEST},
        "sampling": {"temperature": 0.7, "top_p": 0.9, "max_tokens": 1024},
    }
    t.update(over)
    return t


def _manifest(release_id="r1", **over):
    m = {
        "schema_version": "1.0",
        "release_id": release_id,
        "approved_by": "lead",
        "approval_ref": "APR-1",
        "harness_version": "0.1.0",
        "model_id": "m",
        "model_revision": "1.0.0",
        "tokenizer_digest": DIGEST,
        "prompt_template_digest": DIGEST,
        "image_digest": DIGEST,
        "config_digest": DIGEST,
        "immutable": True,
    }
    m.update(over)
    return m


# #81
def test_serving_template_valid_and_digest_mismatch_rejected():
    assert deployment.validate_serving_template(_template())["model_id"] == "m"
    with pytest.raises(ValidationError):
        deployment.validate_serving_template(
            _template(), expected_tokenizer_digest="sha256:" + "b" * 64
        )
    with pytest.raises(ValidationError):
        deployment.validate_serving_template(
            _template(), expected_prompt_digest="sha256:" + "b" * 64
        )
    with pytest.raises(ValidationError):
        deployment.validate_serving_template(
            _template(model_revision="2.0.0"), expected_model_revision="1.0.0"
        )
    bad = _template()
    bad["sampling"]["temperature"] = 3.0
    with pytest.raises(ValidationError):
        deployment.validate_serving_template(bad)


# #83
def test_capacity_admits_and_rejects():
    limits = deployment.CapacityLimits.from_dict(
        json.loads((ROOT / "deploy/capacity.json").read_text())
    )
    assert deployment.check_capacity(limits, current_concurrent=1, tokens_requested=10).allowed
    assert not deployment.check_capacity(limits, current_concurrent=999, queued=999).allowed
    assert (
        deployment.check_capacity(limits, current_concurrent=999, queued=999).reason
        == "at_concurrency_limit"
    )
    assert not deployment.check_capacity(
        limits, current_concurrent=0, tokens_requested=10**9
    ).allowed
    with pytest.raises(ValidationError):
        deployment.CapacityLimits.from_dict({"max_concurrent_requests": 0})
    with pytest.raises(ValidationError):
        deployment.CapacityLimits.from_dict({"unknown": 1})


# #84
def test_failure_handling_retries_then_fails_closed_without_leaking():
    r = deployment.handle_inference_failure(503, attempt=1, error="provider secret detail")
    assert r["action"] == "retry" and r["retry_after_seconds"] == 1.0 and "secret" not in str(r)
    assert deployment.handle_inference_failure(503, attempt=3)["action"] == "fail_closed"
    assert deployment.handle_inference_failure(400)["action"] == "reject"
    assert deployment.backoff_delay(3) == 4.0 and deployment.backoff_delay(10) <= 30.0


def test_circuit_breaker_opens_and_recovers():
    b = deployment.CircuitBreaker(failure_threshold=2, cooldown_seconds=60.0)
    b.record_failure(now=100.0)
    assert not b.is_open(now=101.0)
    b.record_failure(now=101.0)
    assert b.is_open(now=102.0) and not b.is_open(now=200.0)
    assert deployment.handle_inference_failure(503, breaker=b, attempt=1, now=102.0)["action"] == "fail_closed"


# #104 / #105
def test_release_manifest_requires_exact_digests_and_immutable():
    assert deployment.validate_release_manifest(_manifest())["release_id"] == "r1"
    with pytest.raises(ValidationError):
        deployment.validate_release_manifest(_manifest(image_digest="latest"))
    with pytest.raises(ValidationError):
        deployment.validate_release_manifest(_manifest(immutable=False))
    with pytest.raises(ValidationError):
        deployment.validate_release_manifest(
            {k: v for k, v in _manifest().items() if k != "approved_by"}
        )


def test_deployment_and_rollback_plans_never_train_or_rebuild():
    steps = deployment.plan_deployment(_manifest("r2"), previous_manifest=_manifest("r1"))
    assert steps[0]["step"] == "verify_manifest_digest"
    assert not any("train" in s["step"] or "build" in s["step"] for s in steps)
    rb = deployment.plan_rollback(_manifest("r2"), _manifest("r1"))
    assert rb[-1]["step"] == "record_rollback" and rb[-1]["from"] == "r2" and rb[-1]["to"] == "r1"
    assert not any("train" in s["step"] or "build" in s["step"] for s in rb)
    with pytest.raises(ValidationError):
        deployment.plan_rollback(_manifest("r1"), _manifest("r1"))
    record = deployment.build_deployment_record(_manifest())
    assert record["manifest_digest"].startswith("sha256:")


# #102
def test_observability_config_requires_all_signal_classes():
    cfg = json.loads((ROOT / "deploy/observability.json").read_text())
    assert deployment.validate_observability_config(cfg)["metrics"]["cost"]
    bad = json.loads(json.dumps(cfg))
    del bad["metrics"]["security_events"]
    with pytest.raises(ValidationError):
        deployment.validate_observability_config(bad)
    bad = json.loads(json.dumps(cfg))
    bad["logs"]["include_secrets"] = True
    with pytest.raises(ValidationError):
        deployment.validate_observability_config(bad)


# Shipped artefacts
def test_shipped_examples_validate_and_validator_script_passes():
    for path, fn in [
        ("deploy/serving-template.example.json", deployment.validate_serving_template),
        ("deploy/observability.json", deployment.validate_observability_config),
        ("deploy/releases/release-manifest.example.json", deployment.validate_release_manifest),
    ]:
        fn(json.loads((ROOT / path).read_text()))
    r = subprocess.run(
        [sys.executable, "scripts/deploy/validate_templates.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK deploy/capacity.json" in r.stdout


def test_deploy_scripts_are_dry_run_by_default():
    r = subprocess.run(
        ["bash", "scripts/deploy/deploy.sh", "deploy/releases/release-manifest.example.json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0 and "DRY RUN" in r.stdout
    r = subprocess.run(
        [
            "bash",
            "scripts/deploy/rollback.sh",
            "deploy/releases/release-manifest.example.json",
            "deploy/releases/release-manifest.example.json",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode != 0  # same release rejected by validator path
