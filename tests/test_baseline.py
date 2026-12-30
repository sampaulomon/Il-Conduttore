from __future__ import annotations

import json
import sys
import threading

import pytest

from il_conduttore.baseline import (
    BASELINE_ID,
    BASELINE_KIND,
    DEFAULT_PRINCIPAL,
    MIGRATION_PATHS,
    MIGRATION_SCOPE_PATHS,
    ProbeHooks,
    baseline_check,
    build_baseline_manifest,
    capture_baseline,
    evaluate_tolerance,
    run_failure_probes,
    run_probe,
    run_subprocess_probe,
    tolerance_categories,
    validate_tolerance_spec,
)
from il_conduttore.core import (
    Conflict,
    Store,
    ValidationError,
    canonical_json,
    digest_object,
)


def test_manifest_captures_deterministic_workflows_and_identities():
    first = build_baseline_manifest()
    second = build_baseline_manifest()
    assert canonical_json(first) == canonical_json(second)
    assert first["baseline_id"] == BASELINE_ID
    assert first["principal"] == DEFAULT_PRINCIPAL
    assert first["reference"]["revision"] == "dfd4595"
    assert first["reference"]["dataset"] == "ds_webui_20261229_14"
    assert first["migration_scope"] == list(MIGRATION_SCOPE_PATHS)
    assert len(first["workflows"]) == len(MIGRATION_SCOPE_PATHS)
    for workflow in first["workflows"]:
        assert workflow["commands"]
        assert workflow["stages"]
        assert workflow["limitations"]
        assert workflow["inputs"] and workflow["outputs"]
        for identity in workflow["inputs"] + workflow["outputs"]:
            assert identity["digest"].startswith("sha256:")
            assert len(identity["digest"]) == len("sha256:") + 64
    digests = {workflow["observation_digest"] for workflow in first["workflows"]}
    assert len(digests) == len(first["workflows"])


def test_baseline_capture_is_immutable_and_preserves_reference_blobs(store: Store):
    manifest = capture_baseline(store)
    assert store.get_record(DEFAULT_PRINCIPAL, BASELINE_KIND, BASELINE_ID) == manifest
    assert capture_baseline(store) == manifest
    for workflow in manifest["workflows"]:
        for identity in workflow["inputs"] + workflow["outputs"]:
            assert store.has_blob(DEFAULT_PRINCIPAL, identity["digest"])
    with pytest.raises(Conflict):
        store.put_record(
            DEFAULT_PRINCIPAL,
            BASELINE_KIND,
            BASELINE_ID,
            {**manifest, "schema_version": "2.0"},
        )


def test_tolerance_categories_are_data_with_units_and_mechanisms():
    categories = tolerance_categories()
    assert set(categories) == {
        "deterministic",
        "stochastic",
        "model_quality",
        "performance",
    }
    for meta in categories.values():
        assert meta["units"]
        assert meta["required_fields"]
        assert meta["mechanism"]
    manifest = build_baseline_manifest()
    assert set(manifest["tolerances"]) == set(categories)
    assert manifest["tolerance_categories"] == categories
    for spec in manifest["tolerances"].values():
        assert validate_tolerance_spec(spec) == spec


def test_deterministic_tolerance_requires_exact_digest_equality():
    spec = {
        "category": "deterministic",
        "unit": "digest",
        "comparison": "exact",
        "limit": 0,
    }
    digest = "sha256:" + "a" * 64
    assert evaluate_tolerance(spec, digest, digest)["passed"] is True
    mismatch = evaluate_tolerance(spec, digest, "sha256:" + "b" * 64)
    assert mismatch["passed"] is False
    assert mismatch["reason"] == "digest mismatch"
    with pytest.raises(ValidationError):
        evaluate_tolerance(spec, "not-a-digest", digest)
    with pytest.raises(ValidationError):
        evaluate_tolerance({**spec, "limit": 1}, digest, digest)
    with pytest.raises(ValidationError):
        evaluate_tolerance({**spec, "unit": "points"}, digest, digest)


def test_stochastic_tolerance_uses_recorded_limit_seed_and_samples():
    spec = {
        "category": "stochastic",
        "unit": "proportion",
        "comparison": "abs_diff_lte",
        "limit": 0.05,
        "seed": 7,
        "min_samples": 100,
    }
    assert evaluate_tolerance(spec, 0.60, 0.63)["passed"] is True
    assert evaluate_tolerance(spec, 0.60, 0.70)["passed"] is False
    # The limit is data, not a hidden constant: tightening it changes the verdict.
    stricter = {**spec, "limit": 0.01}
    assert evaluate_tolerance(stricter, 0.60, 0.63)["passed"] is False
    with pytest.raises(ValidationError):
        evaluate_tolerance({**spec, "seed": None}, 0.60, 0.60)
    with pytest.raises(ValidationError):
        evaluate_tolerance({**spec, "min_samples": 0}, 0.60, 0.60)
    with pytest.raises(ValidationError):
        evaluate_tolerance({**spec, "unit": "digest"}, 0.60, 0.60)
    with pytest.raises(ValidationError):
        evaluate_tolerance(spec, 0.60, 1.5)


def test_model_quality_tolerance_supports_delta_and_absolute_thresholds():
    delta_spec = {
        "category": "model_quality",
        "unit": "points",
        "comparison": "abs_diff_lte",
        "limit": 2.0,
        "metric": "design_points",
    }
    assert evaluate_tolerance(delta_spec, 80.0, 81.5)["passed"] is True
    assert evaluate_tolerance(delta_spec, 80.0, 83.0)["passed"] is False
    threshold_spec = {
        "category": "model_quality",
        "unit": "points",
        "comparison": "gte",
        "limit": 75.0,
        "metric": "design_points",
    }
    assert evaluate_tolerance(threshold_spec, None, 76.0)["passed"] is True
    assert evaluate_tolerance(threshold_spec, None, 70.0)["passed"] is False
    with pytest.raises(ValidationError):
        validate_tolerance_spec({**delta_spec, "metric": ""})
    with pytest.raises(ValidationError):
        evaluate_tolerance(delta_spec, 80.0, "high")


def test_performance_tolerance_uses_units_and_samples():
    rel_spec = {
        "category": "performance",
        "unit": "ms",
        "comparison": "rel_diff_lte",
        "limit": 0.25,
        "samples": 5,
    }
    assert evaluate_tolerance(rel_spec, 100.0, 120.0)["passed"] is True
    assert evaluate_tolerance(rel_spec, 100.0, 130.0)["passed"] is False
    abs_spec = {**rel_spec, "comparison": "abs_diff_lte", "limit": 10.0}
    assert evaluate_tolerance(abs_spec, 100.0, 105.0)["passed"] is True
    assert evaluate_tolerance(abs_spec, 100.0, 115.0)["passed"] is False
    zero_ref = evaluate_tolerance(rel_spec, 0.0, 1.0)
    assert zero_ref["passed"] is False
    with pytest.raises(ValidationError):
        evaluate_tolerance({**rel_spec, "samples": 0}, 100.0, 100.0)
    with pytest.raises(ValidationError):
        evaluate_tolerance(rel_spec, 100.0, -1.0)


def test_baseline_check_is_repeatable_and_separates_resource_measurements(store: Store):
    capture_baseline(store)
    first = baseline_check(store, record=False)
    second = baseline_check(store, record=False)
    assert first["passed"] is True
    assert second["passed"] is True
    assert first["coverage"]["complete"] is True
    assert first["structural_digest"] == second["structural_digest"]
    assert set(first["paths"]) == set(MIGRATION_SCOPE_PATHS)
    for report in first["paths"].values():
        assert report["repeatable"] is True
        assert report["reference_match"] is True
        assert report["blobs_present"] is True
        assert report["tolerance"]["passed"] is True
        assert report["passed"] is True
    assert first["resources"]["total_elapsed_ms"] >= 0
    assert "distinction" in first["resources"]
    structural_only = digest_object(first["structural"])
    assert first["structural_digest"] == structural_only


def test_baseline_check_records_run_and_ledger_event(store: Store):
    capture_baseline(store)
    report = baseline_check(store)
    assert report["passed"] is True
    run = store.get_record(DEFAULT_PRINCIPAL, "runs", report["run_record_id"])
    assert run["run_type"] == "baseline_check"
    assert run["passed"] is True
    assert store.has_blob(DEFAULT_PRINCIPAL, report["resources"]["blob_digest"])
    events = store.read_events(DEFAULT_PRINCIPAL, "baseline_checked")
    assert len(events) == 1
    assert events[0]["data"]["passed"] is True
    assert store.verify_ledger(DEFAULT_PRINCIPAL)


def test_baseline_check_detects_reference_drift_and_coverage_gaps(store: Store):
    manifest = capture_baseline(store)
    record_path = store.record_path(DEFAULT_PRINCIPAL, BASELINE_KIND, BASELINE_ID)
    tampered = json.loads(record_path.read_text(encoding="utf-8"))
    first_path = manifest["workflows"][0]["path"]
    dropped_path = manifest["workflows"][-1]["path"]
    tampered["workflows"][0]["observation_digest"] = "sha256:" + "f" * 64
    tampered["workflows"].pop()
    record_path.write_text(canonical_json(tampered) + "\n", encoding="utf-8")
    report = baseline_check(store, record=False)
    assert report["passed"] is False
    assert report["coverage"]["complete"] is False
    assert report["coverage"]["missing"] == [dropped_path]
    assert report["paths"][first_path]["reference_match"] is False
    assert report["paths"][first_path]["passed"] is False


def test_failure_probes_preserve_state_and_never_accept_partial_work(store: Store):
    results = run_failure_probes(store)
    assert set(results) == {"timeout", "cancelled", "interrupted", "incomplete_metering"}
    expected_status = {
        "timeout": "timeout",
        "cancelled": "cancelled",
        "interrupted": "interrupted",
        "incomplete_metering": "incomplete_metering",
    }
    for name, status in expected_status.items():
        item = results[name]
        assert item["status"] == status
        assert item["completed"] is False
        assert item["accepted"] is False
        assert item["preserved_ok"] is True
        assert item["preserved_records"] and item["preserved_blobs"]
        stored = store.get_record(DEFAULT_PRINCIPAL, "runs", item["outcome_record_id"])
        assert stored["accepted"] is False
        assert stored["outcome_digest"] == item["outcome_digest"]
        assert store.read_events(DEFAULT_PRINCIPAL, f"probe_{status}")
    for name in ("timeout", "cancelled", "interrupted"):
        item = results[name]
        assert item["steps_completed"] == 2
        assert item["metering"]["complete"] is False
        assert not store.has_record(
            DEFAULT_PRINCIPAL, "runs", f"{item['probe_id']}.action_completed"
        )
        preserved = item["preserved_records"][0]
        assert store.get_record(DEFAULT_PRINCIPAL, preserved["kind"], preserved["id"])
        assert store.has_blob(DEFAULT_PRINCIPAL, item["preserved_blobs"][0])
    incomplete = results["incomplete_metering"]
    assert incomplete["steps_completed"] == 3
    assert "peak_memory_bytes" in incomplete["metering"]["missing"]
    assert store.has_record(DEFAULT_PRINCIPAL, "runs", "probe_incomplete_metering.action_completed")
    assert store.verify_ledger(DEFAULT_PRINCIPAL)


def test_probe_records_unexpected_failure_and_preserves_prior_artifact(store: Store):
    def action(ctx):
        ctx.record("artifacts", "unexpected.artifact", {"stage": "before_failure"})
        ctx.blob(b"partial")
        raise RuntimeError("boom")

    result = run_probe(
        "probe_failed",
        action,
        store=store,
        hooks=ProbeHooks(required_measurements=("steps",)),
    )
    assert result["status"] == "failed"
    assert result["completed"] is False
    assert result["accepted"] is False
    assert result["error"] == "RuntimeError: boom"
    assert result["preserved_ok"] is True
    assert store.has_record(DEFAULT_PRINCIPAL, "artifacts", "unexpected.artifact")
    assert store.read_events(DEFAULT_PRINCIPAL, "probe_failed")


def test_subprocess_probe_exercises_timeout_cancellation_and_success(store: Store):
    slow = [sys.executable, "-c", "import time; time.sleep(30)"]
    timed_out = run_subprocess_probe("sub_timeout", slow, timeout_s=0.15, store=store)
    assert timed_out["status"] == "timeout"
    assert timed_out["completed"] is False
    assert timed_out["accepted"] is False
    assert timed_out["returncode"] is not None
    assert store.read_events(DEFAULT_PRINCIPAL, "probe_timeout")

    cancel_event = threading.Event()
    timer = threading.Timer(0.15, cancel_event.set)
    timer.start()
    try:
        cancelled = run_subprocess_probe(
            "sub_cancel",
            slow,
            timeout_s=5.0,
            store=store,
            cancel_event=cancel_event,
        )
    finally:
        timer.cancel()
    assert cancelled["status"] == "cancelled"
    assert cancelled["completed"] is False
    assert cancelled["accepted"] is False
    assert store.read_events(DEFAULT_PRINCIPAL, "probe_cancelled")

    ok = run_subprocess_probe(
        "sub_ok",
        [sys.executable, "-c", "print('ok')"],
        timeout_s=5.0,
    )
    assert ok["status"] == "completed"
    assert ok["completed"] is True
    assert ok["accepted"] is True
    assert "ok" in ok["stdout"]


def test_migration_scope_covers_every_stage_module_and_command_surface():
    modules = {path.module for path in MIGRATION_PATHS}
    assert modules == {
        "collect",
        "render",
        "signals",
        "annotate",
        "build",
        "curated",
        "bench",
        "slop_bench",
        "pilot",
        "train",
        "readiness",
        "release",
        "pipeline",
        "ledger",
        "supervision_exports",
    }
    assert len(MIGRATION_SCOPE_PATHS) == len(set(MIGRATION_SCOPE_PATHS))
    stages = {path.stage for path in MIGRATION_PATHS}
    assert {"acquisition", "curation", "build", "evaluation"} <= stages
    for path in MIGRATION_PATHS:
        assert path.commands
        assert path.stages
        assert path.limitations
        assert all(command.startswith("uv run ildivino ") for command in path.commands)


def test_baseline_check_reports_exact_coverage_of_migration_scope(store: Store):
    capture_baseline(store)
    report = baseline_check(store, record=False)
    assert report["coverage"]["expected"] == list(MIGRATION_SCOPE_PATHS)
    assert report["coverage"]["covered"] == sorted(MIGRATION_SCOPE_PATHS)
    assert report["coverage"]["missing"] == []
    assert report["coverage"]["unexpected"] == []
    assert report["coverage"]["duplicates"] == []
    assert set(report["paths"]) == set(MIGRATION_SCOPE_PATHS)
