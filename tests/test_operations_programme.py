from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[1] / "scripts" / "ops"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, OPS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


beta = _load("beta_metrics")
cost = _load("cost_per_task")
slo = _load("slo_monitor")
breaker = _load("circuit_breaker")

OUTCOMES = [
    {
        "task_id": "t1",
        "first_pass_accepted": True,
        "final_accepted": True,
        "first_pass_quality": 0.8,
        "refined_quality": 0.8,
        "first_attempt_cost": 0.10,
        "total_cost": 0.10,
        "abandoned": False,
        "interventions": [],
        "failure_category": None,
    },
    {
        "task_id": "t2",
        "first_pass_accepted": False,
        "final_accepted": True,
        "first_pass_quality": 0.4,
        "refined_quality": 0.9,
        "first_attempt_cost": 0.10,
        "total_cost": 0.20,
        "abandoned": False,
        "interventions": [{"type": "manual_correction", "count": 1}],
        "failure_category": "model:hallucination",
    },
    {
        "task_id": "t3",
        "first_pass_accepted": False,
        "final_accepted": False,
        "first_pass_quality": 0.3,
        "abandoned": True,
        "interventions": [],
        "failure_category": "model:hallucination",
    },
]


def test_first_pass_is_uncorrected_only():
    report = beta.first_pass_success(OUTCOMES)
    assert report["first_pass_success_rate"] == pytest.approx(1 / 3)
    assert report["first_pass_success_rate_completed_only"] == pytest.approx(0.5)
    assert report["mean_first_pass_quality"] == pytest.approx(0.5)


def test_refinement_quantifies_gain_and_added_cost():
    report = beta.refinement_effectiveness(OUTCOMES)
    assert report["refined_tasks"] == 2
    assert report["mean_quality_delta"] == pytest.approx(0.25)
    assert report["mean_additional_cost"] == pytest.approx(0.05)
    assert report["total_additional_cost"] == pytest.approx(0.10)


def test_interventions_and_abandonment_classified():
    report = beta.intervention_frequency(OUTCOMES)
    assert report["manual_corrections"] == 1
    assert report["manual_correction_rate"] == pytest.approx(1 / 3)
    assert report["abandoned_rate"] == pytest.approx(1 / 3)
    assert report["interventions_per_task"] == pytest.approx(1 / 3)


def test_recurring_failures_linked_to_owner_backlog():
    assert beta.recurring_failures(OUTCOMES) == [
        {"category": "model:hallucination", "count": 2, "owner": "model backlog"}
    ]
    assert beta.recurring_failures(OUTCOMES, threshold=3) == []


def test_validation_rejects_abandoned_accepted_and_bad_quality(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text(
        json.dumps(
            {"task_id": "x", "first_pass_accepted": True, "final_accepted": True, "abandoned": True}
        )
        + "\n"
    )
    with pytest.raises(ValueError, match="abandoned"):
        beta.load_records(path)


def test_cost_per_successful_includes_all_components_and_failures():
    records = [
        {
            "task_id": "a",
            "accepted": True,
            "cost": {"inference": 0.10, "rendering": 0.02, "storage": 0.01, "retry": 0.0},
        },
        {
            "task_id": "b",
            "accepted": False,
            "cost": {"inference": 0.10, "rendering": 0.02, "storage": 0.01, "retry": 0.05},
        },
    ]
    report = cost.cost_per_successful_task(records)
    assert report["cost_per_successful_task"] == pytest.approx(0.31)
    assert report["by_component"]["retry"] == pytest.approx(0.05)
    assert report["retry_cost_share"] == pytest.approx(0.05 / 0.31)


def test_cost_requires_all_components_and_no_success_is_null(tmp_path):
    path = tmp_path / "c.jsonl"
    path.write_text(
        json.dumps({"task_id": "a", "accepted": False, "cost": {"inference": 1.0}}) + "\n"
    )
    with pytest.raises(ValueError, match="missing cost component"):
        cost.load_records(path)
    report = cost.cost_per_successful_task(
        [
            {
                "task_id": "a",
                "accepted": False,
                "cost": {"inference": 1.0, "rendering": 0.0, "storage": 0.0, "retry": 0.0},
            }
        ]
    )
    assert report["cost_per_successful_task"] is None


def test_slo_evaluation_pass_and_fail():
    ok = [{"status": "ok", "latency_s": 5.0, "task_success": True} for _ in range(10)]
    report = slo.evaluate(ok, {})
    assert report["passed"] is True and report["availability"] == 1.0
    bad = [{"status": "error", "latency_s": 99.0, "task_success": False} for _ in range(5)]
    report = slo.evaluate(bad, {})
    assert report["passed"] is False
    assert report["checks"] == {"availability": False, "latency_p95": False, "task_success": False}


def test_slo_percentile_and_min_events():
    assert slo.percentile([1.0, 2.0, 3.0, 4.0], 95) == 4.0
    assert (
        slo.evaluate([{"status": "ok", "latency_s": 1.0, "task_success": True}], {"min_events": 2})[
            "passed"
        ]
        is False
    )


def test_circuit_breaker_thresholds_are_inclusive_upward():
    assert breaker.decide(79.0, 100.0) == "ok"
    assert breaker.decide(80.0, 100.0) == "warn"
    assert breaker.decide(95.0, 100.0) == "throttle"
    assert breaker.decide(100.0, 100.0) == "halt"
    assert breaker.decide(120.0, 100.0) == "halt"
    with pytest.raises(ValueError):
        breaker.decide(1.0, 0.0)
