"""Tests for the CI/QA programme scripts under scripts/ci/."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from il_conduttore import release
from il_conduttore.core import Store

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / "scripts" / "ci"
sys.path.insert(0, str(CI))
from _common import load_module


def _run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CI / script), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )


def test_baseline_parses_summary_and_records(tmp_path: Path) -> None:
    baseline = load_module("baseline")
    counts = baseline.parse_summary("... 12 passed, 2 skipped in 3.1s\n")
    assert counts == {"passed": 12, "failed": 0, "skipped": 2, "errors": 0}
    out = tmp_path / "baseline.json"
    # Exclude this file: it contains the baseline test itself.
    assert baseline.run_baseline(ROOT, out, extra_args=["--ignore", str(Path(__file__))]) == 0
    record = json.loads(out.read_text())
    assert record["counts"]["passed"] > 0


def test_manifest_compat_rejects_unsupported_and_downgrade() -> None:
    manifest = load_module("manifest_compat")
    good = json.loads((ROOT / "principals" / "il_divino" / "manifest.json").read_text())
    assert manifest.validate_manifest(good) == []
    assert manifest.validate_manifest({**good, "schema_version": 99})
    assert manifest.check_manifest_pair(good, {**good, "schema_version": 2})
    downgraded = json.loads(json.dumps(good))
    downgraded["identity"]["version"] = "0.0.1"
    assert any("downgrade" in e for e in manifest.check_manifest_pair(good, downgraded))


def test_secret_scan_detects_keys_and_credentials() -> None:
    scan = load_module("secret_scan")
    findings = scan.scan_text('key = "AKIA' + "A" * 16 + '"', "fixture.py")
    assert findings == ["fixture.py:1:aws-access-key"]
    assert scan.scan_text("api" + '_key = "abcd1234efgh5678"', "f.py")
    assert scan.scan_text('secret = "CANARY_SECRET_VALUE_123"', "f.py") == []
    assert scan.scan_text("pid, cid, secret = _register(store)", "f.py") == []


def test_release_manifest_validate_rejects_inconsistent_digest() -> None:
    validator = load_module("release_manifest_validate")
    store = Store(Path(__file__).parent / "_tmp_validator_store")
    try:
        release.register_principal(store, "p1", components={"harness": "1.0.0"})
        built = release.build_release(store, "r1", harness="1.0.0")
        assert validator.validate_set([built]) == []
        tampered = json.loads(json.dumps(built))
        tampered["components"]["harness"] = "9.9.9"
        assert any("components_digest" in e for e in validator.validate_release_manifest(tampered))
        assert validator.validate_set([built, built])  # duplicate id
    finally:
        import shutil

        shutil.rmtree(store.root, ignore_errors=True)


def test_qualification_gate_requires_all_checks_and_approver() -> None:
    gate = load_module("release_qualification")
    bundle = {
        "release_id": "r1",
        "checks": {name: "pass" for name in gate.REQUIRED_CHECKS},
        "authorized_by": "owner",
        "evidence_refs": ["evid-1"],
    }
    assert gate.check_qualification(bundle) == []
    bundle["checks"]["secret_scan"] = "fail"
    assert any("secret_scan" in e for e in gate.check_qualification(bundle))
    bundle["authorized_by"] = ""
    assert any("authorized_by" in e for e in gate.check_qualification(bundle))


def test_promotion_requires_explicit_go_and_qualification() -> None:
    promotion = load_module("promotion")
    bundle = {
        "release_id": "r1",
        "checks": {name: "pass" for name in load_module("release_qualification").REQUIRED_CHECKS},
        "authorized_by": "owner",
        "evidence_refs": ["evid-1"],
    }
    approval = {
        "decision": "go",
        "approved_by": "owner",
        "release_id": "r1",
        "target_environment": "production",
        "evidence_refs": ["evid-1"],
    }
    assert promotion.check_promotion(approval, bundle) == []
    assert promotion.check_promotion({**approval, "decision": "no-go"}, bundle)
    assert promotion.check_promotion({**approval, "approved_by": ""}, bundle)


def test_staging_config_validation() -> None:
    staging = load_module("staging_qualification")
    assert (
        staging.validate_staging_config(
            {
                "environment": "staging",
                "workflow_id": "w1",
                "checks": ["verify"],
                "approved_by": "ops",
            }
        )
        == []
    )
    assert staging.validate_staging_config({"environment": "production"})


def test_check_scripts_run_green() -> None:
    for script in (
        "authorization_regression.py",
        "lifecycle_regression.py",
        "persistence_compat.py",
        "context_integrity.py",
        "contract_matrix.py",
        "rollback_qualification.py",
    ):
        result = _run(script)
        assert result.returncode == 0, (script, result.stdout, result.stderr)
    assert _run("manifest_compat.py").returncode == 0
    assert _run("secret_scan.py").returncode == 0
    assert _run("staging_qualification.py", "--dry-run").returncode == 0
    # Fail-closed gates: no approval / no private environment.
    assert _run("promotion.py").returncode == 2
    assert _run("release_qualification.py", "--require-private").returncode == 2
    assert _run("staging_qualification.py").returncode == 2


def test_workflow_invokes_all_scripts() -> None:
    workflow = (ROOT / ".github" / "workflows" / "tooling.yml").read_text()
    for script in (
        "pr_verify",
        "baseline",
        "contract_matrix",
        "staging_qualification",
        "rollback_qualification",
        "promotion",
    ):
        assert script in workflow
    assert "pull_request" in workflow


@pytest.mark.parametrize("script", ["baseline.py"])
def test_baseline_script_cli_help(script: str) -> None:
    assert _run(script, "--help").returncode == 0
