"""Contract tests for H24, H25, H26 and H41 evaluation harness modules."""

from __future__ import annotations

import pytest

from il_conduttore.core import AccessDenied, Store, ValidationError
from il_conduttore.evaluation import (
    assert_evaluator_authority,
    assess_calibration,
    assess_drift,
    assess_repeatability,
    build_longitudinal_report,
    compare_candidates,
    evaluate_promotion,
    get_failure_examples,
    register_benchmark,
    register_capability,
    register_evaluator,
    register_metric,
    register_population,
    register_probe_suite,
    register_promotion_policy,
    register_qualification,
    register_reference_population,
    register_rubric,
    register_success_definition,
    requalification_required,
    resolve_authority,
    retain_failure_examples,
    rollback_promotion,
    run_evaluation,
    run_probe_suite,
    score_evaluation,
    suspend_qualification,
    verify_population_separation,
)

PID = "il_divino"
OTHER = "other_principal"


# ---------------------------------------------------------------------------
# shared fixtures as plain helpers
# ---------------------------------------------------------------------------
def _register_benchmark_fixture(store: Store, pid: str = PID) -> dict:
    register_population(
        store,
        pid,
        "dev_set",
        split="development",
        items=["d1", "d2", "d3"],
        description="development items",
    )
    register_population(
        store,
        pid,
        "release_set",
        split="protected_release",
        items=["p1", "p2"],
        description="protected items",
    )
    return register_benchmark(
        store,
        pid,
        "bench_text",
        title="Text reasoning benchmark",
        inputs=["d1", "d2", "d3"],
        outcomes=[
            {"id": "o_accuracy", "metric": "accuracy", "direction": "higher_is_better"},
            {"id": "o_risk", "metric": "risk", "direction": "lower_is_better"},
        ],
        scoring={"metrics": ["accuracy", "risk"], "aggregation": "mean"},
        population={"development": "dev_set", "protected_release": "release_set"},
        version="v1",
    )


def _register_deterministic_evaluator(store: Store, pid: str = PID) -> dict:
    return register_evaluator(
        store,
        pid,
        "det_eval",
        mode="deterministic",
        identity={"implementation": "exact_match.py", "version": "1.0"},
        validation={"method": "gold_set_tests", "deterministic": True},
        revision="v1",
        representation="text",
    )


def _register_judge_fixture(store: Store, pid: str = PID) -> dict:
    _register_benchmark_fixture(store, pid)
    register_rubric(
        store,
        pid,
        "judge_rubric",
        kind="subjective",
        criteria=[{"id": "clarity", "description": "clear and correct answer"}],
        scale=[1, 2, 3, 4, 5],
        anchors=["poor", "excellent"],
    )
    register_reference_population(
        store,
        pid,
        "ref_pop",
        items=[
            {"id": "i1", "expert_label": "pass"},
            {"id": "i2", "expert_label": "pass"},
            {"id": "i3", "expert_label": "pass"},
            {"id": "i4", "expert_label": "fail"},
            {"id": "i5", "expert_label": "fail"},
            {"id": "i6", "expert_label": "fail"},
        ],
        experts=["expert_a", "expert_b"],
    )
    return register_evaluator(
        store,
        pid,
        "judge",
        mode="model_assisted",
        identity={"model": "judge-x", "provider": "local"},
        validation={"method": "expert_calibration", "reference_population": "ref_pop"},
        revision="v1",
        representation="text",
        rubric_id="judge_rubric",
        prompt_hash="prompt_v1",
    )


def _calibration_payload(*, position_flip: bool = False) -> dict:
    observations = [
        {"item_id": f"i{index}", "judge_label": "pass" if index <= 3 else "fail"}
        for index in range(1, 7)
    ]
    probes = {
        "position": [
            {"original": "A", "reversed": "B" if position_flip else "A"},
            {"original": "B", "reversed": "B"},
        ],
        "verbosity": [{"concise": 4, "verbose": 4}, {"concise": 3, "verbose": 3}],
        "self_preference": [{"own": 4, "other": 4}, {"own": 3, "other": 3}],
        "repeatability": [{"first": "pass", "second": "pass"}],
        "drift": [{"baseline": "pass", "current": "pass"}],
    }
    thresholds = {
        "min_coverage": 1.0,
        "min_exact_agreement": 0.8,
        "max_abstention_rate": 0.0,
        "positive_label": "pass",
        "max_false_accept": 0.0,
        "max_false_reject": 0.0,
        "max_position_flip": 0.0,
        "max_verbosity_bias": 0.05,
        "max_self_preference": 0.05,
        "max_repeatability_reversal": 0.0,
        "max_drift_rate": 0.05,
    }
    return {"observations": observations, "probes": probes, "thresholds": thresholds}


def _register_calibrated_judge_qualification(
    store: Store,
    pid: str = PID,
    *,
    calibration_id: str = "cal_judge",
    qualification_id: str = "qual_judge",
    evaluator_revision: str = "v1",
) -> dict:
    payload = _calibration_payload()
    calibration = assess_calibration(
        store,
        pid,
        calibration_id,
        evaluator_id="judge",
        evaluator_revision=evaluator_revision,
        reference_population_id="ref_pop",
        observations=payload["observations"],
        probes=payload["probes"],
        thresholds=payload["thresholds"],
    )
    assert calibration["passed"] is True
    return register_qualification(
        store,
        pid,
        qualification_id,
        evaluator_id="judge",
        evaluator_revision=evaluator_revision,
        authority="comparison",
        allowed_decisions=["compare"],
        population_ids=["dev_set"],
        representations=["text"],
        rubric_ids=["judge_rubric"],
        calibration_id=calibration_id,
        valid_until="2030-01-01T00:00:00Z",
        as_of="2026-01-01T00:00:00Z",
    )


def _evaluation_outcomes() -> list[dict]:
    return [
        {"item_id": "d1", "metrics": {"accuracy": 1.0, "risk": 0.1}},
        {"item_id": "d2", "metrics": {"accuracy": 1.0, "risk": 0.2}},
        {"item_id": "d3", "metrics": {"accuracy": 0.5, "risk": 0.5}},
    ]


# ---------------------------------------------------------------------------
# H24: benchmarks, rubrics, evaluators, populations and success definitions
# ---------------------------------------------------------------------------
def test_h24_versioned_benchmark_rubrics_and_population_separation(store: Store) -> None:
    benchmark = _register_benchmark_fixture(store)
    assert benchmark["version"] == "v1"
    assert benchmark["population"] == {
        "development": "dev_set",
        "protected_release": "release_set",
    }
    separation = verify_population_separation(store, PID, "bench_text")
    assert separation == {
        "benchmark_id": "bench_text",
        "development_items": 3,
        "protected_release_items": 2,
        "disjoint": True,
    }
    second_version = register_benchmark(
        store,
        PID,
        "bench_text",
        title="Text reasoning benchmark v2",
        inputs=["d1", "d2"],
        outcomes=[{"id": "o_accuracy", "metric": "accuracy", "direction": "higher_is_better"}],
        scoring={"metrics": ["accuracy"], "aggregation": "mean"},
        population={"development": "dev_set", "protected_release": "release_set"},
        version="v2",
    )
    assert second_version["id"] == "bench_text.v2"

    register_rubric(
        store,
        PID,
        "rubric_subjective",
        kind="subjective",
        criteria=[{"id": "style", "description": "clear tone"}],
        scale=[1, 2, 3, 4, 5],
        anchors=["weak", "strong"],
    )
    register_rubric(
        store,
        PID,
        "rubric_multimodal",
        kind="multimodal",
        criteria=[{"id": "visual", "description": "matches chart"}],
        scale=[0, 1],
        modalities=["text", "image"],
    )
    register_rubric(
        store,
        PID,
        "rubric_comparative",
        kind="comparative",
        criteria=[{"id": "preference", "description": "prefer answer"}],
        scale=["A", "B", "tie"],
        comparison_labels=["A", "B", "tie"],
        tie_rule="tie when indistinguishable",
    )
    register_rubric(
        store,
        PID,
        "rubric_expert",
        kind="expert",
        criteria=[{"id": "correctness", "description": "domain correctness"}],
        scale=[0, 1],
        expert_qualification="domain_phd",
        adjudication="two_experts_and_adjudicator",
    )
    with pytest.raises(ValidationError):
        register_rubric(
            store,
            PID,
            "rubric_bad",
            kind="multimodal",
            criteria=[{"id": "x", "description": "x"}],
            scale=[0, 1],
        )
    with pytest.raises(ValidationError):
        register_rubric(
            store,
            PID,
            "rubric_bad_kind",
            kind="unsupported",
            criteria=[{"id": "x", "description": "x"}],
            scale=[0, 1],
        )

    # Overlapping populations are rejected by the separation check.
    register_population(
        store,
        PID,
        "overlap_dev",
        split="development",
        items=["d1", "d2"],
    )
    register_population(
        store,
        PID,
        "overlap_release",
        split="protected_release",
        items=["d2", "p1"],
    )
    register_benchmark(
        store,
        PID,
        "bench_overlap",
        title="Overlap fixture",
        inputs=["d1"],
        outcomes=[{"id": "o", "metric": "accuracy", "direction": "higher_is_better"}],
        scoring={"metrics": ["accuracy"], "aggregation": "mean"},
        population={"development": "overlap_dev", "protected_release": "overlap_release"},
    )
    with pytest.raises(ValidationError):
        verify_population_separation(store, PID, "bench_overlap")


def test_h24_two_success_definitions_same_code_and_protected_release(store: Store) -> None:
    _register_benchmark_fixture(store)
    evaluator = _register_deterministic_evaluator(store)
    assert evaluator["identity"]["implementation"] == "exact_match.py"

    register_success_definition(
        store,
        PID,
        "strict_accuracy",
        name="Strict accuracy",
        description="mean accuracy must clear 0.8",
        primary_metric="accuracy",
        direction="higher_is_better",
        threshold=0.8,
        aggregation="mean",
    )
    register_success_definition(
        store,
        PID,
        "risk_adjusted",
        name="Risk adjusted",
        description="mean risk must be at most 0.25",
        primary_metric="risk",
        direction="lower_is_better",
        threshold=0.25,
        aggregation="mean",
    )

    evaluation = run_evaluation(
        store,
        PID,
        "eval_dev",
        benchmark_id="bench_text",
        evaluator_id="det_eval",
        population_id="dev_set",
        outcomes=_evaluation_outcomes(),
        purpose="development",
    )
    assert evaluation["calibration_basis"]["kind"] == "deterministic_identity"
    assert evaluation["population_split"] == "development"

    strict = score_evaluation(store, PID, "eval_dev", "strict_accuracy")
    risk = score_evaluation(store, PID, "eval_dev", "risk_adjusted")
    assert strict["result"]["evaluation_digest"] == risk["result"]["evaluation_digest"]
    assert strict["result"]["evaluation_digest"] == evaluation["outcomes_digest"]
    assert strict["result"]["passed"] is True
    assert risk["result"]["passed"] is False
    assert strict["result"]["definition_id"] == "strict_accuracy"
    assert risk["result"]["definition_id"] == "risk_adjusted"

    # Protected release items cannot be run as a development evaluation.
    protected_outcomes = [
        {"item_id": "p1", "metrics": {"accuracy": 1.0, "risk": 0.1}},
        {"item_id": "p2", "metrics": {"accuracy": 0.0, "risk": 0.9}},
    ]
    with pytest.raises(AccessDenied):
        run_evaluation(
            store,
            PID,
            "eval_release_bad",
            benchmark_id="bench_text",
            evaluator_id="det_eval",
            population_id="release_set",
            outcomes=protected_outcomes,
            purpose="development",
        )
    release = run_evaluation(
        store,
        PID,
        "eval_release",
        benchmark_id="bench_text",
        evaluator_id="det_eval",
        population_id="release_set",
        outcomes=protected_outcomes,
        purpose="confirmatory",
    )
    assert release["population_split"] == "protected_release"
    # Confirmatory purpose is not allowed on the development split.
    with pytest.raises(ValidationError):
        run_evaluation(
            store,
            PID,
            "eval_dev_confirmatory",
            benchmark_id="bench_text",
            evaluator_id="det_eval",
            population_id="dev_set",
            outcomes=_evaluation_outcomes(),
            purpose="confirmatory",
        )
    # Deterministic evaluators still require their declared identity/validation shape.
    with pytest.raises(ValidationError):
        register_evaluator(
            store,
            PID,
            "det_bad",
            mode="deterministic",
            identity={"implementation": "x"},
            validation={"method": "no_determinism_flag"},
        )


# ---------------------------------------------------------------------------
# H25: metric registry, comparisons, longitudinal reports and failures
# ---------------------------------------------------------------------------
def test_h25_metric_registry_paired_stratified_comparison(store: Store) -> None:
    metric = register_metric(
        store,
        PID,
        "accuracy",
        unit="item",
        direction="higher_is_better",
        aggregation="mean",
        eligibility={"min_coverage": 0.9},
    )
    assert metric["version"] == "v1"
    with pytest.raises(ValidationError):
        register_metric(
            store,
            PID,
            "bad_metric",
            unit="token",
            direction="higher_is_better",
            aggregation="mean",
            eligibility={"min_coverage": 0.9},
        )
    observations = [
        {"unit": "u1", "baseline": 0.4, "candidate": 0.8, "stratum": "core"},
        {"unit": "u1", "baseline": 0.6, "candidate": 1.0, "stratum": "core"},
        {"unit": "u2", "baseline": 0.5, "candidate": 0.9, "stratum": "core"},
        {"unit": "u3", "baseline": 0.5, "candidate": 0.9, "stratum": "edge"},
        {"unit": "u4", "baseline": 0.5, "candidate": 0.9, "stratum": "edge"},
    ]
    comparison = compare_candidates(
        store,
        PID,
        "cmp_improved",
        metric_id="accuracy",
        baseline_id="model_a",
        candidate_id="model_b",
        observations=observations,
        conditions={
            "model_revision": "m1",
            "dataset_revision": "d1",
            "backend": "cpu",
            "hardware": "mac1",
        },
        practical_threshold=0.1,
        regression_threshold=0.05,
        resamples=200,
        cost={"baseline": 10.0, "candidate": 12.0, "unit": "usd"},
    )
    assert comparison["sampling_unit"] == "item"
    assert comparison["effect_size"]["mean_improvement"] == pytest.approx(0.4)
    assert comparison["uncertainty"]["confidence"] == 0.95
    assert comparison["uncertainty"]["ci_low"] == pytest.approx(0.4)
    assert comparison["uncertainty"]["ci_high"] == pytest.approx(0.4)
    assert comparison["practical_significance"]["significant"] is True
    assert comparison["denominators"] == {
        "n_observations": 5,
        "n_units": 4,
        "n_paired_units": 4,
        "n_unpaired_units": 0,
        "n_strata": 2,
    }
    assert set(comparison["strata"]) == {"core", "edge"}
    assert comparison["strata"]["core"]["n_units"] == 2
    assert comparison["strata"]["edge"]["n_units"] == 2
    assert comparison["cost"] == {
        "baseline": 10.0,
        "candidate": 12.0,
        "delta": 2.0,
        "unit": "usd",
        "source": "reported",
    }
    assert comparison["cost"]["delta"] == pytest.approx(2.0)
    assert comparison["decision"] == "practical_improvement"
    assert comparison["material_regressions"] == []

    # Unpaired rows are excluded from paired estimates and counted separately.
    regression_observations = [
        {"unit": "u1", "baseline": 0.8, "candidate": 0.5, "stratum": "core"},
        {"unit": "u2", "baseline": 0.8, "candidate": 0.5, "stratum": "core"},
        {"unit": "u3", "baseline": 0.7, "stratum": "core"},
    ]
    regression = compare_candidates(
        store,
        PID,
        "cmp_regressed",
        metric_id="accuracy",
        baseline_id="model_a",
        candidate_id="model_b",
        observations=regression_observations,
        conditions={
            "model_revision": "m2",
            "dataset_revision": "d1",
            "backend": "gpu",
            "hardware": "mac2",
        },
        regression_threshold=0.05,
        resamples=100,
        cost={"baseline": 8.0, "candidate": 7.0, "unit": "usd"},
    )
    assert regression["denominators"]["n_paired_units"] == 2
    assert regression["denominators"]["n_unpaired_units"] == 1
    assert regression["decision"] == "rejected_material_regression"
    assert regression["material_regressions"][0]["scope"] == "overall"
    assert regression["material_regressions"][0]["magnitude"] == pytest.approx(0.3)

    report = build_longitudinal_report(
        store,
        PID,
        "report_acc",
        metric_id="accuracy",
        comparison_ids=["cmp_improved", "cmp_regressed"],
    )
    assert report["n_points"] == 2
    assert report["dimensions"] == [
        "model_revision",
        "dataset_revision",
        "backend",
        "hardware",
    ]
    assert report["dimension_values"]["model_revision"] == ["m1", "m2"]
    assert report["dimension_values"]["backend"] == ["cpu", "gpu"]
    assert len(report["transitions"]) == 1
    assert report["transitions"][0]["regressed"] is True
    assert len(report["material_regressions"]) == 1
    with pytest.raises(ValidationError):
        build_longitudinal_report(
            store,
            PID,
            "report_bad",
            metric_id="other_metric",
            comparison_ids=["cmp_improved"],
        )


def test_h25_failure_examples_respect_principal_permissions(store: Store) -> None:
    _register_benchmark_fixture(store)
    _register_deterministic_evaluator(store)
    run_evaluation(
        store,
        PID,
        "eval_dev",
        benchmark_id="bench_text",
        evaluator_id="det_eval",
        population_id="dev_set",
        outcomes=_evaluation_outcomes(),
    )
    private = retain_failure_examples(
        store,
        PID,
        "fail_private",
        evaluation_id="eval_dev",
        examples=[{"item_id": "d3", "detail": "answered incorrectly"}],
        visibility="principal",
    )
    assert private["visibility"] == "principal"
    assert get_failure_examples(store, PID, PID, "fail_private")["examples"][0]["item_id"] == "d3"
    with pytest.raises(AccessDenied):
        get_failure_examples(store, OTHER, PID, "fail_private")

    retain_failure_examples(
        store,
        PID,
        "fail_shared",
        evaluation_id="eval_dev",
        examples=[{"item_id": "d3", "detail": "shared example"}],
        visibility="shared",
    )
    shared = get_failure_examples(store, OTHER, PID, "fail_shared")
    assert shared["examples"][0]["detail"] == "shared example"

    # Protected release failures cannot be shared across principals.
    run_evaluation(
        store,
        PID,
        "eval_release",
        benchmark_id="bench_text",
        evaluator_id="det_eval",
        population_id="release_set",
        outcomes=[
            {"item_id": "p1", "metrics": {"accuracy": 1.0, "risk": 0.1}},
            {"item_id": "p2", "metrics": {"accuracy": 0.0, "risk": 0.9}},
        ],
        purpose="confirmatory",
    )
    with pytest.raises(ValidationError):
        retain_failure_examples(
            store,
            PID,
            "fail_release",
            evaluation_id="eval_release",
            examples=[{"item_id": "p2", "detail": "protected failure"}],
            visibility="shared",
        )


# ---------------------------------------------------------------------------
# H26: probe suites, repeatability, drift, promotion and rollback
# ---------------------------------------------------------------------------
def _register_probe_fixture(store: Store) -> None:
    register_capability(
        store,
        PID,
        "cap_main",
        mandatory=True,
        direction="higher_is_better",
        non_inferiority_margin=0.02,
        absolute_floor=0.7,
    )
    register_capability(
        store,
        PID,
        "cap_optional",
        mandatory=False,
        direction="higher_is_better",
        non_inferiority_margin=0.0,
    )
    register_probe_suite(
        store,
        PID,
        "suite_main",
        probes=[
            {
                "id": "reasoning",
                "category": "capability",
                "mandatory": True,
                "direction": "higher_is_better",
                "non_inferiority_margin": 0.02,
                "absolute_floor": 0.7,
                "repeatability_threshold": 0.05,
                "drift_threshold": 0.05,
            },
            {
                "id": "consistency",
                "category": "consistency",
                "mandatory": True,
                "direction": "lower_is_better",
                "absolute_floor": 0.1,
                "repeatability_threshold": 0.05,
            },
            {
                "id": "uncertainty",
                "category": "uncertainty",
                "mandatory": False,
                "direction": "higher_is_better",
            },
            {
                "id": "known_bad",
                "category": "known_failure",
                "mandatory": False,
                "direction": "higher_is_better",
            },
            {
                "id": "retained",
                "category": "retained_general_capability",
                "mandatory": True,
                "direction": "higher_is_better",
                "non_inferiority_margin": 0.02,
            },
        ],
    )


def _probe_results(**overrides: dict) -> dict:
    results = {
        "reasoning": {
            "candidate": 0.9,
            "reference": 0.85,
            "repeat": [0.9, 0.91],
            "drift": 0.01,
        },
        "consistency": {"candidate": 0.05, "reference": 0.05, "repeat": [0.05, 0.06]},
        "uncertainty": {"candidate": 0.8, "reference": 0.75},
        "known_bad": {"candidate": 0.7, "reference": 0.7},
        "retained": {"candidate": 0.8, "reference": 0.82},
    }
    results.update(overrides)
    return results


def test_h26_probe_suites_repeatability_drift_promotion_and_rollback(store: Store) -> None:
    _register_probe_fixture(store)
    conditions = {"backend": "cpu", "hardware": "mac1"}

    passed = run_probe_suite(
        store,
        PID,
        "run_good",
        suite_id="suite_main",
        candidate_id="cand_v2",
        reference_id="base_v1",
        results=_probe_results(),
        conditions=conditions,
    )
    assert passed["status"] == "complete"
    assert passed["passed"] is True
    assert passed["mandatory_regressions"] == []
    assert passed["probes"]["reasoning"]["repeatability"]["passed"] is True
    assert passed["probes"]["reasoning"]["drift"]["passed"] is True

    missing = run_probe_suite(
        store,
        PID,
        "run_missing",
        suite_id="suite_main",
        candidate_id="cand_v2",
        reference_id="base_v1",
        results={k: v for k, v in _probe_results().items() if k != "reasoning"},
        conditions=conditions,
    )
    assert missing["status"] == "insufficient_evidence"
    assert missing["passed"] is False
    assert missing["missing_mandatory"] == ["reasoning"]

    regressed = run_probe_suite(
        store,
        PID,
        "run_regressed",
        suite_id="suite_main",
        candidate_id="cand_v2",
        reference_id="base_v1",
        results=_probe_results(reasoning={"candidate": 0.5, "reference": 0.85}),
        conditions=conditions,
    )
    assert regressed["status"] == "failed"
    assert regressed["passed"] is False
    assert "reasoning" in regressed["mandatory_regressions"]
    assert regressed["probes"]["reasoning"]["regressed"] is True
    assert regressed["probes"]["reasoning"]["floor_ok"] is False

    unstable = run_probe_suite(
        store,
        PID,
        "run_unstable",
        suite_id="suite_main",
        candidate_id="cand_v2",
        reference_id="base_v1",
        results=_probe_results(
            reasoning={
                "candidate": 0.9,
                "reference": 0.85,
                "repeat": [0.6, 0.9],
                "drift": 0.2,
            }
        ),
        conditions=conditions,
    )
    assert unstable["status"] == "failed"
    assert unstable["passed"] is False
    assert unstable["probes"]["reasoning"]["repeatability"]["passed"] is False
    assert unstable["probes"]["reasoning"]["drift"]["passed"] is False
    assert "reasoning" in unstable["failures"]

    with pytest.raises(ValidationError):
        register_probe_suite(
            store,
            PID,
            "suite_bad",
            probes=[
                {
                    "id": "bad",
                    "category": "not_a_category",
                    "mandatory": True,
                }
            ],
        )

    repeat_pass = assess_repeatability(
        store,
        PID,
        "rep_pass",
        candidate_id="cand_v2",
        measurements=[0.9, 0.91, 0.92],
        max_variation=0.05,
    )
    assert repeat_pass["passed"] is True
    assert repeat_pass["spread"] == pytest.approx(0.02)
    repeat_fail = assess_repeatability(
        store,
        PID,
        "rep_fail",
        candidate_id="cand_v2",
        measurements=[0.8, 0.95, 0.9],
        max_variation=0.05,
    )
    assert repeat_fail["passed"] is False

    drift_pass = assess_drift(
        store,
        PID,
        "drift_pass",
        candidate_id="cand_v2",
        baseline=[0.8, 0.8, 0.8],
        current=[0.81, 0.79, 0.8],
        threshold=0.02,
    )
    assert drift_pass["passed"] is True
    assert drift_pass["value"] == pytest.approx(0.01)
    drift_fail = assess_drift(
        store,
        PID,
        "drift_fail",
        candidate_id="cand_v2",
        baseline=[0.8, 0.8],
        current=[0.9, 0.8],
        threshold=0.02,
    )
    assert drift_fail["passed"] is False

    register_promotion_policy(
        store,
        PID,
        "policy_main",
        capability_ids=["cap_main"],
        rollback_target="rev_previous",
    )
    promotion = evaluate_promotion(
        store,
        PID,
        "promo_good",
        policy_id="policy_main",
        candidate_id="cand_v2",
        baseline_id="base_v1",
        capability_results={"cap_main": {"candidate": 0.9, "reference": 0.85}},
        aggregate={"baseline": 0.8, "candidate": 0.85, "metric": "aggregate"},
        repeatability_id="rep_pass",
        drift_id="drift_pass",
    )
    assert promotion["decision"] == "promote"
    assert promotion["promoted"] is True
    assert promotion["capabilities"]["cap_main"]["passed"] is True

    rollback = rollback_promotion(
        store,
        PID,
        "rollback_good",
        promotion_id="promo_good",
        reason="regression detected in production",
    )
    assert rollback["status"] == "rolled_back"
    assert rollback["target"] == "rev_previous"
    assert rollback["candidate_id"] == "cand_v2"

    rejected = evaluate_promotion(
        store,
        PID,
        "promo_rejected",
        policy_id="policy_main",
        candidate_id="cand_v2",
        baseline_id="base_v1",
        capability_results={"cap_main": {"candidate": 0.5, "reference": 0.85}},
        aggregate={"baseline": 0.8, "candidate": 0.95, "metric": "aggregate"},
        repeatability_id="rep_pass",
        drift_id="drift_pass",
    )
    assert rejected["decision"] == "reject"
    with pytest.raises(ValidationError):
        rollback_promotion(
            store,
            PID,
            "rollback_bad",
            promotion_id="promo_rejected",
            reason="cannot rollback rejected promotion",
        )


def test_h26_mandatory_regression_blocks_aggregate_gain(store: Store) -> None:
    _register_probe_fixture(store)
    register_promotion_policy(
        store,
        PID,
        "policy_main",
        capability_ids=["cap_main", "cap_optional"],
        rollback_target="rev_previous",
    )
    blocked = evaluate_promotion(
        store,
        PID,
        "promo_blocked",
        policy_id="policy_main",
        candidate_id="cand_v2",
        baseline_id="base_v1",
        capability_results={
            "cap_main": {"candidate": 0.5, "reference": 0.85},
            "cap_optional": {"candidate": 1.0, "reference": 0.5},
        },
        aggregate={"baseline": 0.8, "candidate": 0.95, "metric": "aggregate"},
        repeatability_id=None,
        drift_id=None,
    )
    assert blocked["decision"] == "reject"
    assert blocked["promoted"] is False
    assert blocked["aggregate"]["gain"] == pytest.approx(0.15)
    assert any("mandatory capability regressed: cap_main" in r for r in blocked["reasons"])
    assert any("missing repeatability assessment" in r for r in blocked["reasons"])
    assert any("missing drift assessment" in r for r in blocked["reasons"])

    # Missing mandatory capability evidence also blocks despite aggregate gain.
    missing = evaluate_promotion(
        store,
        PID,
        "promo_missing_cap",
        policy_id="policy_main",
        candidate_id="cand_v2",
        baseline_id="base_v1",
        capability_results={"cap_optional": {"candidate": 0.9, "reference": 0.5}},
        aggregate={"baseline": 0.8, "candidate": 0.95, "metric": "aggregate"},
        repeatability_id=None,
        drift_id=None,
    )
    assert missing["decision"] == "reject"
    assert any(
        "missing evidence for mandatory capability: cap_main" in r for r in missing["reasons"]
    )


# ---------------------------------------------------------------------------
# H41: calibration, qualification, scopes and requalification
# ---------------------------------------------------------------------------
def test_h41_judge_calibration_qualification_and_scope(store: Store) -> None:
    _register_judge_fixture(store)
    register_metric(
        store,
        PID,
        "accuracy",
        unit="item",
        direction="higher_is_better",
        aggregation="mean",
        eligibility={"min_coverage": 0.9},
    )
    payload = _calibration_payload()
    calibration = assess_calibration(
        store,
        PID,
        "cal_judge",
        evaluator_id="judge",
        evaluator_revision="v1",
        reference_population_id="ref_pop",
        observations=payload["observations"],
        probes=payload["probes"],
        thresholds=payload["thresholds"],
    )
    assert calibration["passed"] is True
    assert calibration["agreement"]["exact_agreement"] == 1.0
    assert calibration["denominators"]["n_compared"] == 6
    assert calibration["probes"]["position"]["passed"] is True
    assert calibration["probes"]["verbosity"]["passed"] is True
    assert calibration["probes"]["self_preference"]["passed"] is True
    assert calibration["probes"]["repeatability"]["passed"] is True
    assert calibration["probes"]["drift"]["passed"] is True

    qualification = register_qualification(
        store,
        PID,
        "qual_judge",
        evaluator_id="judge",
        evaluator_revision="v1",
        authority="comparison",
        allowed_decisions=["compare"],
        population_ids=["dev_set"],
        representations=["text"],
        rubric_ids=["judge_rubric"],
        calibration_id="cal_judge",
        valid_until="2030-01-01T00:00:00Z",
        as_of="2026-01-01T00:00:00Z",
    )
    assert qualification["authority"] == "comparison"
    assert qualification["calibration_basis"]["kind"] == "calibration_qualification"
    assert qualification["permitted_scope"]["population_ids"] == ["dev_set"]
    assert "compare" in qualification["permitted_scope"]["allowed_decisions"]

    # Model-assisted evaluation without qualification fails closed.
    with pytest.raises(AccessDenied):
        run_evaluation(
            store,
            PID,
            "eval_unqualified",
            benchmark_id="bench_text",
            evaluator_id="judge",
            population_id="dev_set",
            outcomes=_evaluation_outcomes(),
            decision="compare",
            as_of="2026-01-01T00:00:00Z",
        )
    # Qualification scope must cover decision, population and rubric.
    with pytest.raises(AccessDenied):
        run_evaluation(
            store,
            PID,
            "eval_wrong_decision",
            benchmark_id="bench_text",
            evaluator_id="judge",
            population_id="dev_set",
            outcomes=_evaluation_outcomes(),
            qualification_id="qual_judge",
            decision="release_evidence",
            as_of="2026-01-01T00:00:00Z",
        )
    with pytest.raises(AccessDenied):
        assert_evaluator_authority(
            store,
            PID,
            "judge",
            "v1",
            decision="screen",
            population_id="dev_set",
            representation="text",
            rubric_id="judge_rubric",
            as_of="2026-01-01T00:00:00Z",
        )
    assert (
        resolve_authority(
            store,
            PID,
            "judge",
            "v1",
            decision="diagnose",
            population_id="dev_set",
            representation="text",
            as_of="2026-01-01T00:00:00Z",
        )
        is None
    )

    evaluation = run_evaluation(
        store,
        PID,
        "eval_qualified",
        benchmark_id="bench_text",
        evaluator_id="judge",
        population_id="dev_set",
        outcomes=_evaluation_outcomes(),
        qualification_id="qual_judge",
        decision="compare",
        as_of="2026-01-01T00:00:00Z",
    )
    assert evaluation["calibration_basis"]["kind"] == "evaluator_qualification"
    assert evaluation["calibration_basis"]["calibration_id"] == "cal_judge"
    assert evaluation["calibration_basis"]["authority"] == "comparison"
    assert evaluation["permitted_scope"]["population_ids"] == ["dev_set"]
    assert evaluation["permitted_scope"]["allowed_decisions"] == ["compare"]


def test_h41_requalification_on_change_and_suspension(store: Store) -> None:
    _register_judge_fixture(store)
    _register_calibrated_judge_qualification(store)

    register_evaluator(
        store,
        PID,
        "judge",
        mode="model_assisted",
        identity={"model": "judge-x", "provider": "local"},
        validation={"method": "expert_calibration", "reference_population": "ref_pop"},
        revision="v2",
        representation="text",
        rubric_id="judge_rubric",
        prompt_hash="prompt_v2",
        supersedes="v1",
    )
    report = requalification_required(store, PID, "judge", "v1", "v2")
    assert report["required"] is True
    assert report["changed_fields"] == ["prompt_hash"]
    assert report["prior_qualifications"] == ["qual_judge"]

    # Old qualification cannot be used for the new evaluator revision.
    assert (
        resolve_authority(
            store,
            PID,
            "judge",
            "v2",
            decision="compare",
            population_id="dev_set",
            representation="text",
            rubric_id="judge_rubric",
            as_of="2026-01-01T00:00:00Z",
        )
        is None
    )
    with pytest.raises(AccessDenied):
        run_evaluation(
            store,
            PID,
            "eval_v2_unqualified",
            benchmark_id="bench_text",
            evaluator_id="judge",
            evaluator_revision="v2",
            population_id="dev_set",
            outcomes=_evaluation_outcomes(),
            qualification_id="qual_judge",
            decision="compare",
            as_of="2026-01-01T00:00:00Z",
        )

    _register_calibrated_judge_qualification(
        store,
        calibration_id="cal_judge_v2",
        qualification_id="qual_judge_v2",
        evaluator_revision="v2",
    )
    authority = assert_evaluator_authority(
        store,
        PID,
        "judge",
        "v2",
        decision="compare",
        population_id="dev_set",
        representation="text",
        rubric_id="judge_rubric",
        as_of="2026-01-01T00:00:00Z",
    )
    assert authority["qualification_id"] == "qual_judge_v2"

    suspend_qualification(
        store,
        PID,
        "suspend_v2",
        qualification_id="qual_judge_v2",
        reason="bias sentinel failed",
    )
    assert (
        resolve_authority(
            store,
            PID,
            "judge",
            "v2",
            decision="compare",
            population_id="dev_set",
            representation="text",
            rubric_id="judge_rubric",
            as_of="2026-01-01T00:00:00Z",
        )
        is None
    )
    with pytest.raises(AccessDenied):
        run_evaluation(
            store,
            PID,
            "eval_v2_suspended",
            benchmark_id="bench_text",
            evaluator_id="judge",
            evaluator_revision="v2",
            population_id="dev_set",
            outcomes=_evaluation_outcomes(),
            qualification_id="qual_judge_v2",
            decision="compare",
            as_of="2026-01-01T00:00:00Z",
        )

    # Non-material validation-only revision does not require requalification.
    register_evaluator(
        store,
        PID,
        "judge",
        mode="model_assisted",
        identity={"model": "judge-x", "provider": "local"},
        validation={"method": "expert_calibration_v2", "reference_population": "ref_pop"},
        revision="v3",
        representation="text",
        rubric_id="judge_rubric",
        prompt_hash="prompt_v2",
        supersedes="v2",
    )
    unchanged = requalification_required(store, PID, "judge", "v2", "v3")
    assert unchanged["required"] is False
    assert unchanged["changed_fields"] == []
    assert unchanged["prior_qualifications"] == ["qual_judge_v2"]


def test_h41_failed_calibration_and_missing_tolerances_fail_closed(store: Store) -> None:
    _register_judge_fixture(store)
    failed_payload = _calibration_payload(position_flip=True)
    failed = assess_calibration(
        store,
        PID,
        "cal_failed",
        evaluator_id="judge",
        evaluator_revision="v1",
        reference_population_id="ref_pop",
        observations=failed_payload["observations"],
        probes=failed_payload["probes"],
        thresholds=failed_payload["thresholds"],
    )
    assert failed["passed"] is False
    assert failed["probes"]["position"]["passed"] is False
    assert any("position" in failure for failure in failed["failures"])

    biased_probes = _calibration_payload()["probes"]
    biased_probes["verbosity"] = [{"concise": 1, "verbose": 5}]
    biased_probes["self_preference"] = [{"own": 1, "other": 5}]
    biased_probes["repeatability"] = [{"first": "pass", "second": "fail"}]
    biased_probes["drift"] = [{"baseline": "pass", "current": "fail"}]
    biased = assess_calibration(
        store,
        PID,
        "cal_biased",
        evaluator_id="judge",
        evaluator_revision="v1",
        reference_population_id="ref_pop",
        observations=failed_payload["observations"],
        probes=biased_probes,
        thresholds=failed_payload["thresholds"],
    )
    assert biased["passed"] is False
    for probe in ("verbosity", "self_preference", "repeatability", "drift"):
        assert biased["probes"][probe]["passed"] is False

    # A failed calibration cannot support a qualified authority.
    with pytest.raises(AccessDenied):
        register_qualification(
            store,
            PID,
            "qual_failed",
            evaluator_id="judge",
            evaluator_revision="v1",
            authority="comparison",
            allowed_decisions=["compare"],
            population_ids=["dev_set"],
            representations=["text"],
            rubric_ids=["judge_rubric"],
            calibration_id="cal_failed",
            valid_until="2030-01-01T00:00:00Z",
            as_of="2026-01-01T00:00:00Z",
        )
    # Missing calibration evidence also fails closed for qualified authority.
    with pytest.raises(AccessDenied):
        register_qualification(
            store,
            PID,
            "qual_missing",
            evaluator_id="judge",
            evaluator_revision="v1",
            authority="comparison",
            allowed_decisions=["compare"],
            population_ids=["dev_set"],
            representations=["text"],
            rubric_ids=["judge_rubric"],
            calibration_id="does_not_exist",
            valid_until="2030-01-01T00:00:00Z",
            as_of="2026-01-01T00:00:00Z",
        )

    # Diagnostic authority is allowed for unqualified evaluators, with diagnose scope only.
    with pytest.raises(ValidationError):
        register_qualification(
            store,
            PID,
            "qual_bad_scope",
            evaluator_id="judge",
            evaluator_revision="v1",
            authority="diagnostic",
            allowed_decisions=["compare"],
            population_ids=["dev_set"],
            representations=["text"],
        )
    diagnostic = register_qualification(
        store,
        PID,
        "qual_diagnostic",
        evaluator_id="judge",
        evaluator_revision="v1",
        authority="diagnostic",
        allowed_decisions=["diagnose"],
        population_ids=["dev_set"],
        representations=["text"],
        as_of="2026-01-01T00:00:00Z",
    )
    assert diagnostic["calibration_basis"]["kind"] == "unqualified_diagnostic"
    resolved = assert_evaluator_authority(
        store,
        PID,
        "judge",
        "v1",
        decision="diagnose",
        population_id="dev_set",
        representation="text",
        as_of="2026-01-01T00:00:00Z",
    )
    assert resolved["qualification_id"] == "qual_diagnostic"
    with pytest.raises(AccessDenied):
        assert_evaluator_authority(
            store,
            PID,
            "judge",
            "v1",
            decision="compare",
            population_id="dev_set",
            representation="text",
            rubric_id="judge_rubric",
            as_of="2026-01-01T00:00:00Z",
        )

    missing_tolerances = assess_calibration(
        store,
        PID,
        "cal_missing_tolerances",
        evaluator_id="judge",
        evaluator_revision="v1",
        reference_population_id="ref_pop",
        observations=failed_payload["observations"],
        probes=failed_payload["probes"],
        thresholds={},
    )
    assert missing_tolerances["passed"] is False
    assert any(
        "missing tolerance: min_coverage" in failure for failure in missing_tolerances["failures"]
    )
    assert any(
        "missing tolerance: max_position_flip" in failure
        for failure in missing_tolerances["failures"]
    )

    # An expired qualification cannot authorize a run.
    expired = register_qualification(
        store,
        PID,
        "qual_expired",
        evaluator_id="judge",
        evaluator_revision="v1",
        authority="diagnostic",
        allowed_decisions=["diagnose"],
        population_ids=["dev_set"],
        representations=["text"],
        valid_until="2026-01-01T00:00:00Z",
        as_of="2025-01-01T00:00:00Z",
    )
    assert expired["valid_until"] == "2026-01-01T00:00:00Z"
    suspend_qualification(
        store,
        PID,
        "suspend_diagnostic",
        qualification_id="qual_diagnostic",
        reason="expired diagnostic fixture",
    )
    assert (
        resolve_authority(
            store,
            PID,
            "judge",
            "v1",
            decision="diagnose",
            population_id="dev_set",
            representation="text",
            as_of="2026-06-01T00:00:00Z",
        )
        is None
    )
