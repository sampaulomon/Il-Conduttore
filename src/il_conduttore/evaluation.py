"""Evaluation, comparison, regression and evaluator-calibration contracts.

Implements H24 (benchmarks, rubrics, evaluators and success definitions), H25
(metric registry, comparative statistics, longitudinal reports and failure
retention), H26 (probe suites, repeatability/drift and capability promotion)
and H41 (evaluator revisions, calibration and qualification).
"""

from __future__ import annotations

import math
import random
from typing import Any

from .core import (
    AccessDenied,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    sha256_hex,
    utc_now,
)

SCHEMA_VERSION = "1.0"

RUBRIC_KINDS = frozenset({"subjective", "multimodal", "comparative", "expert"})
POPULATION_SPLITS = frozenset({"development", "protected_release"})
EVALUATOR_MODES = frozenset({"deterministic", "model_assisted"})
DIRECTIONS = frozenset({"higher_is_better", "lower_is_better"})
AGGREGATIONS = frozenset({"mean", "median", "rate", "min", "max", "sum", "proportion"})
SAMPLING_UNITS = frozenset(
    {"item", "pair", "group", "cluster", "response", "session", "subject", "candidate", "study"}
)

AUTHORITIES = frozenset({"diagnostic", "screening", "annotation", "comparison", "release_evidence"})
AUTHORITY_DECISIONS = {
    "diagnostic": frozenset({"diagnose"}),
    "screening": frozenset({"screen"}),
    "annotation": frozenset({"annotate"}),
    "comparison": frozenset({"compare"}),
    "release_evidence": frozenset({"release_evidence"}),
}
AUTHORITY_RANK = {
    "diagnostic": 0,
    "screening": 1,
    "annotation": 2,
    "comparison": 3,
    "release_evidence": 4,
}

PROBE_CATEGORIES = frozenset(
    {
        "capability",
        "consistency",
        "uncertainty",
        "known_failure",
        "retained_general_capability",
    }
)

REQUIRED_PROBES = ("position", "verbosity", "self_preference", "repeatability", "drift")
PROBE_THRESHOLD_KEYS = {
    "position": "max_position_flip",
    "verbosity": "max_verbosity_bias",
    "self_preference": "max_self_preference",
    "repeatability": "max_repeatability_reversal",
    "drift": "max_drift_rate",
    "grounding": "max_unsupported_rate",
    "style": "max_style_bias",
}
LONGITUDINAL_DIMENSIONS = ("model_revision", "dataset_revision", "backend", "hardware")
Z_TABLE = {
    0.90: 1.6448536269514722,
    0.95: 1.959963984540054,
    0.99: 2.5758293035489004,
}


# ---------------------------------------------------------------------------
# generic validation helpers
# ---------------------------------------------------------------------------
def _put(store: Store, pid: str, kind: str, rid: str, fields: dict[str, Any]) -> dict[str, Any]:
    body = {"schema_version": SCHEMA_VERSION, "id": rid, **fields}
    return store.put_record(pid, kind, rid, body)


def _nonempty_str(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _version(version: Any) -> str:
    return check_id(version, "version")


def _versioned(identifier: Any, version: Any) -> tuple[str, str]:
    return check_id(
        identifier, "identifier"
    ), f"{check_id(identifier, 'identifier')}.{_version(version)}"


def _number(value: Any, what: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a number")
    result = float(value)
    if not math.isfinite(result):
        raise ValidationError(f"{what} must be finite")
    if minimum is not None and result < minimum:
        raise ValidationError(f"{what} must be >= {minimum}")
    return result


def _probability(value: Any, what: str) -> float:
    result = _number(value, what)
    if result < 0.0 or result > 1.0:
        raise ValidationError(f"{what} must be between 0 and 1")
    return result


def _mapping(value: Any, what: str, *, nonempty: bool = True) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(f"{what} must be an object")
    if nonempty and not value:
        raise ValidationError(f"{what} must not be empty")
    canonical_json(value)
    return value


def _nonempty_list(value: Any, what: str) -> list[Any]:
    if not isinstance(value, (list, tuple)) or not value:
        raise ValidationError(f"{what} must be a non-empty list")
    return list(value)


def _requirements(requirements: list[str]) -> list[str]:
    return [item for item in requirements if item]


# ---------------------------------------------------------------------------
# H24: rubrics, populations, benchmarks, evaluators and success definitions
# ---------------------------------------------------------------------------
def register_rubric(
    store: Store,
    pid: str,
    rubric_id: str,
    *,
    kind: str,
    criteria: list[dict[str, Any]],
    scale: Any,
    version: str = "v1",
    anchors: Any = None,
    modalities: list[str] | None = None,
    comparison_labels: list[str] | None = None,
    tie_rule: str | None = None,
    expert_qualification: str | None = None,
    adjudication: str | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Register a principal-defined subjective, multimodal, comparative or expert rubric."""
    check_id(rubric_id, "rubric id")
    if kind not in RUBRIC_KINDS:
        raise ValidationError(f"unknown rubric kind: {kind!r}")
    items = _nonempty_list(criteria, "rubric criteria")
    for criterion in items:
        if not isinstance(criterion, dict):
            raise ValidationError("rubric criteria must be objects")
        _nonempty_str(criterion.get("id"), "criterion id")
        _nonempty_str(criterion.get("description"), "criterion description")
    if scale is None or scale == "" or scale == [] or scale == {}:
        raise ValidationError("rubric scale must be provided")
    canonical_json(scale)
    missing = []
    if kind == "subjective" and not anchors:
        missing.append("anchors")
    if kind == "multimodal" and not modalities:
        missing.append("modalities")
    if kind == "comparative" and (not comparison_labels or not tie_rule):
        missing.append("comparison_labels/tie_rule")
    if kind == "expert" and (not expert_qualification or not adjudication):
        missing.append("expert_qualification/adjudication")
    if missing:
        raise ValidationError(f"{kind} rubric requires {', '.join(missing)}")
    fields = {
        "rubric_id": rubric_id,
        "version": _version(version),
        "kind": kind,
        "description": description,
        "criteria": items,
        "scale": scale,
        "principal": pid,
        "defined_by": pid,
        "anchors": anchors,
        "modalities": list(modalities or []),
        "comparison_labels": list(comparison_labels or []),
        "tie_rule": tie_rule,
        "expert_qualification": expert_qualification,
        "adjudication": adjudication,
    }
    return _put(store, pid, "rubrics", rubric_id, fields)


def register_population(
    store: Store,
    pid: str,
    population_id: str,
    *,
    split: str,
    items: list[Any],
    protected: bool | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Register a development or protected release population with disjoint item ids."""
    check_id(population_id, "population id")
    if split not in POPULATION_SPLITS:
        raise ValidationError(f"unknown population split: {split!r}")
    expected_protected = split == "protected_release"
    if protected is None:
        protected = expected_protected
    if bool(protected) != expected_protected:
        raise ValidationError("protected flag does not match population split")
    raw_items = _nonempty_list(items, "population items")
    item_ids: list[str] = []
    for item in raw_items:
        item_id = item.get("id") if isinstance(item, dict) else item
        _nonempty_str(item_id, "population item id")
        if item_id in item_ids:
            raise ValidationError(f"duplicate population item id: {item_id!r}")
        item_ids.append(item_id)
    return _put(
        store,
        pid,
        "populations",
        population_id,
        {
            "population_id": population_id,
            "split": split,
            "protected": expected_protected,
            "item_ids": item_ids,
            "description": description,
        },
    )


def register_benchmark(
    store: Store,
    pid: str,
    benchmark_id: str,
    *,
    title: str,
    inputs: list[Any],
    outcomes: list[Any],
    scoring: dict[str, Any],
    population: dict[str, str],
    version: str = "v1",
    description: str = "",
) -> dict[str, Any]:
    """Register a versioned benchmark specification with separate populations."""
    benchmark_id, rid = _versioned(benchmark_id, version)
    _nonempty_str(title, "benchmark title")
    input_items = _nonempty_list(inputs, "benchmark inputs")
    for entry in input_items:
        if isinstance(entry, dict):
            _nonempty_str(entry.get("id"), "input id")
        else:
            _nonempty_str(entry, "input id")
    outcome_items = _nonempty_list(outcomes, "benchmark outcomes")
    for outcome in outcome_items:
        if not isinstance(outcome, dict):
            raise ValidationError("benchmark outcomes must be objects")
        _nonempty_str(outcome.get("id"), "outcome id")
        _nonempty_str(outcome.get("metric"), "outcome metric")
        if outcome.get("direction") not in DIRECTIONS:
            raise ValidationError("benchmark outcome direction is invalid")
    scoring_obj = _mapping(scoring, "benchmark scoring")
    metrics = scoring_obj.get("metrics")
    _nonempty_list(metrics, "scoring metrics")
    if scoring_obj.get("aggregation") not in AGGREGATIONS:
        raise ValidationError("scoring aggregation is invalid")
    if not isinstance(population, dict):
        raise ValidationError("benchmark population must map split names to population ids")
    development = _nonempty_str(population.get("development"), "development population")
    protected_release = _nonempty_str(
        population.get("protected_release"), "protected release population"
    )
    check_id(development, "development population id")
    check_id(protected_release, "protected release population id")
    if development == protected_release:
        raise ValidationError("development and protected release populations must differ")
    return _put(
        store,
        pid,
        "benchmarks",
        rid,
        {
            "benchmark_id": benchmark_id,
            "version": _version(version),
            "title": title,
            "description": description,
            "inputs": input_items,
            "outcomes": outcome_items,
            "scoring": scoring_obj,
            "population": {
                "development": development,
                "protected_release": protected_release,
            },
        },
    )


def verify_population_separation(
    store: Store,
    pid: str,
    benchmark_id: str,
    version: str = "v1",
) -> dict[str, Any]:
    """Verify that a benchmark's development and protected release populations are distinct."""
    _, rid = _versioned(benchmark_id, version)
    benchmark = store.get_record(pid, "benchmarks", rid)
    spec = benchmark["population"]
    development = store.get_record(pid, "populations", spec["development"])
    release = store.get_record(pid, "populations", spec["protected_release"])
    if development["split"] != "development" or development["protected"]:
        raise ValidationError("benchmark development population has the wrong split")
    if release["split"] != "protected_release" or not release["protected"]:
        raise ValidationError("benchmark protected release population has the wrong split")
    overlap = set(development["item_ids"]) & set(release["item_ids"])
    if overlap:
        raise ValidationError(f"development and protected items overlap: {sorted(overlap)}")
    return {
        "benchmark_id": benchmark["benchmark_id"],
        "development_items": len(development["item_ids"]),
        "protected_release_items": len(release["item_ids"]),
        "disjoint": True,
    }


def register_evaluator(
    store: Store,
    pid: str,
    evaluator_id: str,
    *,
    mode: str,
    identity: dict[str, Any],
    validation: dict[str, Any],
    revision: str = "v1",
    representation: str = "text",
    rubric_id: str | None = None,
    rubric_hash: str | None = None,
    prompt_hash: str | None = None,
    decoding: dict[str, Any] | None = None,
    parser: str = "v1",
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Register an immutable evaluator revision with its identity and validation."""
    evaluator_id, rid = _versioned(evaluator_id, revision)
    if mode not in EVALUATOR_MODES:
        raise ValidationError(f"unknown evaluator mode: {mode!r}")
    identity_obj = _mapping(identity, "evaluator identity")
    validation_obj = _mapping(validation, "evaluator validation")
    _nonempty_str(validation_obj.get("method"), "evaluator validation method")
    if mode == "model_assisted":
        _nonempty_str(identity_obj.get("model"), "model evaluator model")
        _nonempty_str(identity_obj.get("provider"), "model evaluator provider")
        _nonempty_str(
            validation_obj.get("reference_population"),
            "model evaluator reference population",
        )
    else:
        if not (identity_obj.get("implementation") or identity_obj.get("code_digest")):
            raise ValidationError("deterministic evaluator requires implementation or code_digest")
        if validation_obj.get("deterministic") is not True:
            raise ValidationError("deterministic evaluator validation requires deterministic=true")
    _nonempty_str(representation, "evaluator representation")
    if rubric_id is not None:
        check_id(rubric_id, "rubric id")
        if not store.has_record(pid, "rubrics", rubric_id):
            raise ValidationError(f"unknown rubric: {rubric_id!r}")
    changes: list[str] = []
    if supersedes is not None:
        old_revision = _version(supersedes)
        old = store.get_record(pid, "evaluators", f"{evaluator_id}.{old_revision}")
        new_view = {
            "mode": mode,
            "identity": identity_obj,
            "prompt_hash": prompt_hash,
            "rubric_id": rubric_id,
            "rubric_hash": rubric_hash,
            "representation": representation,
            "decoding": decoding,
            "parser": parser,
        }
        changes = material_changes(old, new_view)
    fields = {
        "evaluator_id": evaluator_id,
        "revision": _version(revision),
        "mode": mode,
        "identity": identity_obj,
        "validation": validation_obj,
        "representation": representation,
        "rubric_id": rubric_id,
        "rubric_hash": rubric_hash,
        "prompt_hash": prompt_hash,
        "decoding": decoding,
        "parser": parser,
        "supersedes": supersedes,
        "material_changes_from_previous": changes,
    }
    return _put(store, pid, "evaluators", rid, fields)


def material_changes(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Return the evaluator identity/behaviour fields that changed between revisions."""
    fields = (
        "mode",
        "identity",
        "prompt_hash",
        "rubric_id",
        "rubric_hash",
        "representation",
        "decoding",
        "parser",
    )
    changed = []
    for field in fields:
        old_value = old.get(field)
        new_value = new.get(field)
        if canonical_json(old_value) != canonical_json(new_value):
            changed.append(field)
    return changed


def requalification_required(
    store: Store,
    pid: str,
    evaluator_id: str,
    old_revision: str,
    new_revision: str,
) -> dict[str, Any]:
    """Report whether a revision change is material and list prior qualifications."""
    check_id(evaluator_id, "evaluator id")
    old = store.get_record(pid, "evaluators", f"{evaluator_id}.{_version(old_revision)}")
    new = store.get_record(pid, "evaluators", f"{evaluator_id}.{_version(new_revision)}")
    changes = material_changes(old, new)
    prior = [
        record["qualification_id"]
        for record in store.list_records(pid, "qualifications")
        if record.get("evaluator_id") == evaluator_id
        and record.get("evaluator_revision") == old["revision"]
    ]
    return {
        "evaluator_id": evaluator_id,
        "old_revision": old["revision"],
        "new_revision": new["revision"],
        "required": bool(changes),
        "changed_fields": changes,
        "prior_qualifications": sorted(prior),
    }


def register_success_definition(
    store: Store,
    pid: str,
    definition_id: str,
    *,
    name: str,
    description: str,
    primary_metric: str,
    direction: str,
    threshold: float,
    aggregation: str = "mean",
    constraints: list[dict[str, Any]] | None = None,
    eligibility: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Register a declarative definition of success over outcome metrics."""
    check_id(definition_id, "success definition id")
    _nonempty_str(name, "success definition name")
    _nonempty_str(primary_metric, "primary metric")
    if direction not in DIRECTIONS:
        raise ValidationError(f"unknown direction: {direction!r}")
    if aggregation not in {"mean", "median", "rate", "min", "max"}:
        raise ValidationError(f"unknown aggregation: {aggregation!r}")
    threshold_value = _number(threshold, "success threshold")
    constraint_items = []
    for constraint in constraints or []:
        if not isinstance(constraint, dict):
            raise ValidationError("success constraints must be objects")
        _nonempty_str(constraint.get("metric"), "constraint metric")
        if constraint.get("direction") not in DIRECTIONS:
            raise ValidationError("constraint direction is invalid")
        if constraint.get("aggregation", "mean") not in {"mean", "median", "rate", "min", "max"}:
            raise ValidationError("constraint aggregation is invalid")
        constraint_items.append(
            {
                "metric": constraint["metric"],
                "direction": constraint["direction"],
                "threshold": _number(constraint["threshold"], "constraint threshold"),
                "aggregation": constraint.get("aggregation", "mean"),
            }
        )
    eligibility_obj = _mapping(eligibility or {}, "eligibility", nonempty=False)
    if "min_coverage" in eligibility_obj:
        _probability(eligibility_obj["min_coverage"], "eligibility min_coverage")
    return _put(
        store,
        pid,
        "success_definitions",
        definition_id,
        {
            "definition_id": definition_id,
            "name": name,
            "description": description,
            "primary_metric": primary_metric,
            "direction": direction,
            "threshold": threshold_value,
            "aggregation": aggregation,
            "constraints": constraint_items,
            "eligibility": eligibility_obj,
        },
    )


def _aggregate_values(values: list[float], aggregation: str) -> float:
    if not values:
        raise ValidationError("cannot aggregate empty values")
    if aggregation == "median":
        ordered = sorted(values)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2.0
    if aggregation == "min":
        return min(values)
    if aggregation == "max":
        return max(values)
    return sum(values) / len(values)


def _metric_passes(value: float, direction: str, threshold: float) -> bool:
    return value >= threshold if direction == "higher_is_better" else value <= threshold


def evaluate_success(outcomes: list[dict[str, Any]], definition: dict[str, Any]) -> dict[str, Any]:
    """Evaluate outcomes against a registered success definition (pure function)."""
    outcome_items = _nonempty_list(outcomes, "outcomes")
    primary_metric = definition["primary_metric"]
    total = len(outcome_items)
    eligible: list[dict[str, Any]] = []
    missing = 0
    for outcome in outcome_items:
        metrics = outcome.get("metrics", {})
        if not isinstance(metrics, dict):
            raise ValidationError("outcome metrics must be an object")
        if primary_metric in metrics and not isinstance(metrics[primary_metric], bool):
            _number(metrics[primary_metric], f"outcome metric {primary_metric}")
        if primary_metric in metrics:
            eligible.append(outcome)
        else:
            missing += 1
    coverage = len(eligible) / total if total else 0.0
    eligibility = definition.get("eligibility") or {}
    min_coverage = eligibility.get("min_coverage")
    eligibility_failures = []
    if len(eligible) == 0:
        eligibility_failures.append("no eligible outcomes for primary metric")
    if min_coverage is not None and coverage < float(min_coverage):
        eligibility_failures.append(f"coverage {coverage:.4f} below {min_coverage}")
    primary_values = [float(o["metrics"][primary_metric]) for o in eligible]
    primary_value = (
        _aggregate_values(primary_values, definition["aggregation"]) if primary_values else None
    )
    primary_passed = primary_value is not None and _metric_passes(
        primary_value, definition["direction"], definition["threshold"]
    )
    constraint_results = []
    for constraint in definition.get("constraints", []):
        metric = constraint["metric"]
        values = []
        for outcome in outcome_items:
            metrics = outcome.get("metrics", {})
            if metric in metrics:
                value = metrics[metric]
                if isinstance(value, bool):
                    value = 1.0 if value else 0.0
                values.append(_number(value, f"outcome metric {metric}"))
        aggregate = _aggregate_values(values, constraint["aggregation"]) if values else None
        passed = aggregate is not None and _metric_passes(
            aggregate, constraint["direction"], constraint["threshold"]
        )
        constraint_results.append(
            {
                "metric": metric,
                "value": aggregate,
                "direction": constraint["direction"],
                "threshold": constraint["threshold"],
                "passed": passed,
                "denominator": len(values),
            }
        )
    failed_constraints = [c["metric"] for c in constraint_results if not c["passed"]]
    passed = (
        not eligibility_failures and primary_passed and all(c["passed"] for c in constraint_results)
    )
    return {
        "definition_id": definition["definition_id"],
        "passed": passed,
        "primary_metric": primary_metric,
        "primary_value": primary_value,
        "primary_threshold": definition["threshold"],
        "primary_passed": primary_passed,
        "constraints": constraint_results,
        "failed_constraints": failed_constraints,
        "eligibility_failures": eligibility_failures,
        "denominator": {
            "n_total": total,
            "n_eligible": len(eligible),
            "n_missing": missing,
            "coverage": coverage,
        },
    }


def run_evaluation(
    store: Store,
    pid: str,
    evaluation_id: str,
    *,
    benchmark_id: str,
    evaluator_id: str,
    population_id: str,
    outcomes: list[dict[str, Any]],
    benchmark_version: str = "v1",
    evaluator_revision: str = "v1",
    purpose: str = "development",
    decision: str = "compare",
    conditions: dict[str, Any] | None = None,
    qualification_id: str | None = None,
    rubric_id: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Run an evaluation recording evaluator identity, permissions and coverage."""
    check_id(evaluation_id, "evaluation id")
    check_id(population_id, "population id")
    if purpose not in {"development", "confirmatory"}:
        raise ValidationError(f"unknown evaluation purpose: {purpose!r}")
    _, benchmark_rid = _versioned(benchmark_id, benchmark_version)
    benchmark = store.get_record(pid, "benchmarks", benchmark_rid)
    _, evaluator_rid = _versioned(evaluator_id, evaluator_revision)
    evaluator = store.get_record(pid, "evaluators", evaluator_rid)
    population = store.get_record(pid, "populations", population_id)
    spec = benchmark["population"]
    if population_id == spec["development"]:
        if population["split"] != "development" or population["protected"]:
            raise ValidationError("benchmark development population is not a development split")
    elif population_id == spec["protected_release"]:
        if population["split"] != "protected_release" or not population["protected"]:
            raise ValidationError("benchmark release population is not protected")
    else:
        raise ValidationError("population is not part of the benchmark specification")
    if population["split"] == "protected_release" and purpose != "confirmatory":
        raise AccessDenied("protected release population requires confirmatory purpose")
    if population["split"] == "development" and purpose == "confirmatory":
        raise ValidationError("confirmatory evaluation requires the protected release population")
    outcome_items = _nonempty_list(outcomes, "evaluation outcomes")
    seen_items: set[str] = set()
    clean_outcomes = []
    population_items = set(population["item_ids"])
    for outcome in outcome_items:
        if not isinstance(outcome, dict):
            raise ValidationError("evaluation outcomes must be objects")
        item_id = _nonempty_str(outcome.get("item_id"), "outcome item id")
        if item_id in seen_items:
            raise ValidationError(f"duplicate outcome item id: {item_id!r}")
        if item_id not in population_items:
            raise ValidationError(f"outcome item {item_id!r} is not in the population")
        metrics = outcome.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            raise ValidationError("outcome metrics must be a non-empty object")
        canonical_json(metrics)
        seen_items.add(item_id)
        clean_outcomes.append({"item_id": item_id, "metrics": metrics})
    current = as_of or utc_now()
    requested_rubric = rubric_id if rubric_id is not None else evaluator.get("rubric_id")
    if evaluator["mode"] == "model_assisted":
        if not qualification_id:
            raise AccessDenied("model-assisted evaluation requires a qualification")
        qualification = store.get_record(pid, "qualifications", qualification_id)
        if (
            qualification.get("evaluator_id") != evaluator_id
            or qualification.get("evaluator_revision") != evaluator["revision"]
        ):
            raise AccessDenied("qualification evaluator revision does not match")
        if _qualification_suspended(store, pid, qualification_id) or not _qualification_active(
            qualification, current
        ):
            raise AccessDenied("qualification is suspended or expired")
        scope = qualification["permitted_scope"]
        if decision not in scope["allowed_decisions"]:
            raise AccessDenied(f"qualification does not permit decision {decision!r}")
        if population_id not in scope["population_ids"]:
            raise AccessDenied("qualification does not cover this population")
        if evaluator["representation"] not in scope["representations"]:
            raise AccessDenied("qualification does not cover this representation")
        if requested_rubric is not None:
            if requested_rubric not in scope["rubric_ids"] and "*" not in scope["rubric_ids"]:
                raise AccessDenied("qualification does not cover this rubric")
        elif "*" not in scope["rubric_ids"]:
            raise AccessDenied("qualification does not cover an unspecified rubric")
        calibration_basis = {
            "kind": "evaluator_qualification",
            "qualification_id": qualification_id,
            "calibration_id": qualification["calibration_id"],
            "authority": qualification["authority"],
            "permitted_scope": scope,
            "valid_until": qualification.get("valid_until"),
        }
        permitted_scope = scope
    else:
        permitted_scope = {
            "principal": pid,
            "population_ids": [population_id],
            "representations": [evaluator["representation"]],
            "rubric_ids": [requested_rubric] if requested_rubric else ["*"],
            "allowed_decisions": ["deterministic"],
        }
        calibration_basis = {
            "kind": "deterministic_identity",
            "evaluator_id": evaluator_id,
            "evaluator_revision": evaluator["revision"],
            "identity": evaluator["identity"],
            "validation": evaluator["validation"],
            "permitted_scope": permitted_scope,
        }
    conditions_obj = _mapping(
        conditions if conditions is not None else {"population": population_id, "purpose": purpose},
        "evaluation conditions",
    )
    coverage = len(clean_outcomes) / len(population["item_ids"])
    record = {
        "evaluation_id": evaluation_id,
        "benchmark_id": benchmark["benchmark_id"],
        "benchmark_version": benchmark["version"],
        "benchmark_digest": digest_object(benchmark),
        "evaluator_id": evaluator_id,
        "evaluator_revision": evaluator["revision"],
        "evaluator_digest": digest_object(evaluator),
        "population_id": population_id,
        "population_split": population["split"],
        "purpose": purpose,
        "decision": decision,
        "conditions": conditions_obj,
        "outcomes": clean_outcomes,
        "outcomes_digest": digest_object(clean_outcomes),
        "coverage": coverage,
        "denominator": {
            "n_population": len(population["item_ids"]),
            "n_evaluated": len(clean_outcomes),
            "n_omitted": len(population["item_ids"]) - len(clean_outcomes),
            "coverage": coverage,
        },
        "calibration_basis": calibration_basis,
        "permitted_scope": permitted_scope,
    }
    return _put(store, pid, "evaluations", evaluation_id, record)


def score_evaluation(
    store: Store,
    pid: str,
    evaluation_id: str,
    definition_id: str,
) -> dict[str, Any]:
    """Score one evaluation under one registered definition of success."""
    check_id(evaluation_id, "evaluation id")
    check_id(definition_id, "success definition id")
    evaluation = store.get_record(pid, "evaluations", evaluation_id)
    definition = store.get_record(pid, "success_definitions", definition_id)
    result = evaluate_success(evaluation["outcomes"], definition)
    result["evaluation_id"] = evaluation_id
    result["evaluation_digest"] = evaluation["outcomes_digest"]
    rid = f"{evaluation_id}.{definition_id}"
    fields = {
        "evaluation_id": evaluation_id,
        "definition_id": definition_id,
        "definition_digest": digest_object(definition),
        "result": result,
    }
    return _put(store, pid, "success_results", rid, fields)


# ---------------------------------------------------------------------------
# H25: metric registry, comparisons, longitudinal reports, failure retention
# ---------------------------------------------------------------------------
def register_metric(
    store: Store,
    pid: str,
    metric_id: str,
    *,
    unit: str,
    direction: str,
    aggregation: str,
    eligibility: dict[str, Any],
    version: str = "v1",
    description: str = "",
) -> dict[str, Any]:
    """Register a versioned metric with sampling unit, direction and eligibility."""
    metric_id, rid = _versioned(metric_id, version)
    if unit not in SAMPLING_UNITS:
        raise ValidationError(f"unknown metric sampling unit: {unit!r}")
    if direction not in DIRECTIONS:
        raise ValidationError(f"unknown metric direction: {direction!r}")
    if aggregation not in AGGREGATIONS:
        raise ValidationError(f"unknown metric aggregation: {aggregation!r}")
    eligibility_obj = _mapping(eligibility, "metric eligibility")
    if "min_coverage" in eligibility_obj:
        _probability(eligibility_obj["min_coverage"], "metric eligibility min_coverage")
    return _put(
        store,
        pid,
        "metrics",
        rid,
        {
            "metric_id": metric_id,
            "version": _version(version),
            "unit": unit,
            "direction": direction,
            "aggregation": aggregation,
            "eligibility": eligibility_obj,
            "description": description,
        },
    )


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _bootstrap_ci(
    strata: dict[str, list[float]],
    weights: dict[str, float],
    *,
    resamples: int,
    confidence: float,
    seed: int,
) -> tuple[float, float]:
    rng = random.Random(seed)
    estimates: list[float] = []
    for _ in range(resamples):
        total = 0.0
        for stratum, values in strata.items():
            n = len(values)
            sampled = sum(values[rng.randrange(n)] for _ in range(n)) / n
            total += weights[stratum] * sampled
        estimates.append(total)
    estimates.sort()
    alpha = 1.0 - confidence
    low_index = max(0, math.floor(alpha / 2.0 * (resamples - 1)))
    high_index = min(resamples - 1, math.ceil((1.0 - alpha / 2.0) * (resamples - 1)))
    return estimates[low_index], estimates[high_index]


def _comparison_cost(
    observations: list[dict[str, Any]], cost: dict[str, Any] | None
) -> dict[str, Any]:
    if cost is not None:
        if not isinstance(cost, dict):
            raise ValidationError("comparison cost must be an object")
        baseline = _number(cost.get("baseline"), "cost baseline", minimum=0.0)
        candidate = _number(cost.get("candidate"), "cost candidate", minimum=0.0)
        return {
            "baseline": baseline,
            "candidate": candidate,
            "delta": candidate - baseline,
            "unit": _nonempty_str(cost.get("unit", "unspecified"), "cost unit"),
            "source": "reported",
        }
    baseline_total = 0.0
    candidate_total = 0.0
    found = False
    cost_unit = "unspecified"
    for row in observations:
        row_cost = row.get("cost")
        if isinstance(row_cost, dict):
            baseline_total += _number(row_cost.get("baseline"), "row cost baseline", minimum=0.0)
            candidate_total += _number(row_cost.get("candidate"), "row cost candidate", minimum=0.0)
            cost_unit = row_cost.get("unit", cost_unit)
            found = True
        elif "cost_baseline" in row or "cost_candidate" in row:
            baseline_total += _number(
                row.get("cost_baseline", 0.0), "row cost baseline", minimum=0.0
            )
            candidate_total += _number(
                row.get("cost_candidate", 0.0), "row cost candidate", minimum=0.0
            )
            found = True
    if not found:
        raise ValidationError("comparison report requires explicit cost information")
    return {
        "baseline": baseline_total,
        "candidate": candidate_total,
        "delta": candidate_total - baseline_total,
        "unit": _nonempty_str(cost_unit, "cost unit"),
        "source": "computed_from_rows",
    }


def compare_candidates(
    store: Store,
    pid: str,
    comparison_id: str,
    *,
    metric_id: str,
    baseline_id: str,
    candidate_id: str,
    observations: list[dict[str, Any]],
    conditions: dict[str, Any],
    metric_version: str = "v1",
    practical_threshold: float = 0.0,
    regression_threshold: float = 0.0,
    confidence: float = 0.95,
    resamples: int = 1000,
    cost: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare paired candidates with unit aggregation, stratification and uncertainty."""
    check_id(comparison_id, "comparison id")
    _, metric_rid = _versioned(metric_id, metric_version)
    metric = store.get_record(pid, "metrics", metric_rid)
    conditions_obj = _mapping(conditions, "comparison conditions")
    rows = _nonempty_list(observations, "comparison observations")
    practical = _number(practical_threshold, "practical threshold")
    regression = _number(regression_threshold, "regression threshold", minimum=0.0)
    if confidence <= 0.0 or confidence >= 1.0:
        raise ValidationError("confidence must be between 0 and 1")
    if not isinstance(resamples, int) or resamples < 10:
        raise ValidationError("resamples must be an integer >= 10")
    higher = metric["direction"] == "higher_is_better"
    by_unit: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValidationError("comparison observations must be objects")
        unit = _nonempty_str(row.get("unit"), "observation sampling unit")
        stratum = row.get("stratum", "all")
        _nonempty_str(stratum, "observation stratum")
        baseline_value = row.get("baseline")
        candidate_value = row.get("candidate")
        if baseline_value is not None:
            baseline_value = _number(baseline_value, "observation baseline")
        if candidate_value is not None:
            candidate_value = _number(candidate_value, "observation candidate")
        if baseline_value is None and candidate_value is None:
            raise ValidationError("observation must provide baseline or candidate value")
        entry = by_unit.setdefault(unit, {"baseline": [], "candidate": [], "stratum": stratum})
        if entry["stratum"] != stratum:
            raise ValidationError(f"unit {unit!r} appears in multiple strata")
        if baseline_value is not None:
            entry["baseline"].append(baseline_value)
        if candidate_value is not None:
            entry["candidate"].append(candidate_value)
    cost_obj = _comparison_cost(rows, cost)
    strata_units: dict[str, list[float]] = {}
    baseline_means: list[float] = []
    candidate_means: list[float] = []
    unpaired_units = 0
    for unit, entry in sorted(by_unit.items()):
        if not entry["baseline"] or not entry["candidate"]:
            unpaired_units += 1
            continue
        baseline_mean = _mean(entry["baseline"])
        candidate_mean = _mean(entry["candidate"])
        baseline_means.append(baseline_mean)
        candidate_means.append(candidate_mean)
        improvement = candidate_mean - baseline_mean if higher else baseline_mean - candidate_mean
        strata_units.setdefault(entry["stratum"], []).append(improvement)
    paired_units = sum(len(values) for values in strata_units.values())
    if paired_units == 0:
        raise ValidationError("paired comparison requires at least one paired sampling unit")
    all_diffs = [value for values in strata_units.values() for value in values]
    overall_effect = _mean(all_diffs)
    seed = int(
        sha256_hex(f"{comparison_id}:{metric_id}:{metric_version}:{baseline_id}:{candidate_id}")[
            :16
        ],
        16,
    )

    def interval_for(values_by_stratum: dict[str, list[float]]) -> dict[str, Any]:
        count = sum(len(values) for values in values_by_stratum.values())
        local_weights = {
            stratum: len(values) / count for stratum, values in values_by_stratum.items()
        }
        low, high = _bootstrap_ci(
            values_by_stratum,
            local_weights,
            resamples=resamples,
            confidence=confidence,
            seed=seed,
        )
        return {"confidence": confidence, "ci_low": low, "ci_high": high}

    overall_interval = interval_for(strata_units)
    overall_interval.update({"method": "stratified_paired_bootstrap", "resamples": resamples})
    std = None
    if len(all_diffs) > 1:
        variance = sum((value - overall_effect) ** 2 for value in all_diffs) / (len(all_diffs) - 1)
        std = math.sqrt(variance)
    standardized = overall_effect / std if std and std > 0 else None
    baseline_overall = _mean(baseline_means)
    relative_lift = overall_effect / abs(baseline_overall) if baseline_overall != 0 else None
    practical_significant = overall_interval["ci_low"] > practical
    strata_report: dict[str, Any] = {}
    material_regressions: list[dict[str, Any]] = []
    for stratum, values in sorted(strata_units.items()):
        effect = _mean(values)
        interval = interval_for({stratum: values})
        stratum_regression = effect < -regression
        strata_report[stratum] = {
            "n_units": len(values),
            "effect_size": effect,
            "uncertainty": interval,
            "practical_significant": interval["ci_low"] > practical,
            "material_regression": stratum_regression,
        }
        if stratum_regression and len(strata_units) > 1:
            material_regressions.append(
                {
                    "scope": f"stratum:{stratum}",
                    "magnitude": -effect,
                    "threshold": regression,
                }
            )
    if overall_effect < -regression:
        material_regressions.insert(
            0,
            {
                "scope": "overall",
                "magnitude": -overall_effect,
                "threshold": regression,
            },
        )
    if material_regressions:
        decision = "rejected_material_regression"
    elif practical_significant and overall_effect > 0:
        decision = "practical_improvement"
    elif overall_effect > 0:
        decision = "improvement_not_practical"
    else:
        decision = "no_practical_improvement"
    record = {
        "comparison_id": comparison_id,
        "metric_id": metric["metric_id"],
        "metric_version": metric["version"],
        "metric_direction": metric["direction"],
        "sampling_unit": metric["unit"],
        "baseline_id": baseline_id,
        "candidate_id": candidate_id,
        "conditions": conditions_obj,
        "effect_size": {
            "mean_improvement": overall_effect,
            "standardized_effect": standardized,
            "relative_lift": relative_lift,
            "baseline_mean": baseline_overall,
            "candidate_mean": _mean(candidate_means),
        },
        "uncertainty": overall_interval,
        "practical_significance": {
            "threshold": practical,
            "significant": practical_significant,
            "interval_above_threshold": practical_significant,
        },
        "regression_threshold": regression,
        "material_regressions": material_regressions,
        "strata": strata_report,
        "cost": cost_obj,
        "denominators": {
            "n_observations": len(rows),
            "n_units": len(by_unit),
            "n_paired_units": paired_units,
            "n_unpaired_units": unpaired_units,
            "n_strata": len(strata_units),
        },
        "decision": decision,
    }
    return _put(store, pid, "comparisons", comparison_id, record)


def build_longitudinal_report(
    store: Store,
    pid: str,
    report_id: str,
    *,
    metric_id: str,
    comparison_ids: list[str],
    metric_version: str = "v1",
    dimensions: tuple[str, ...] = LONGITUDINAL_DIMENSIONS,
) -> dict[str, Any]:
    """Build a longitudinal report across revisions, datasets, backends and hardware."""
    check_id(report_id, "report id")
    ids = _nonempty_list(comparison_ids, "comparison ids")
    points = []
    dimension_values: dict[str, list[str]] = {dim: [] for dim in dimensions}
    material_regressions: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    transitions: list[dict[str, Any]] = []
    for comparison_id in ids:
        comparison = store.get_record(pid, "comparisons", comparison_id)
        if comparison["metric_id"] != metric_id or comparison["metric_version"] != metric_version:
            raise ValidationError("comparison metric does not match longitudinal report")
        conditions = comparison["conditions"]
        for dimension in dimensions:
            value = conditions.get(dimension)
            if not isinstance(value, str) or not value:
                raise ValidationError(f"comparison missing condition dimension: {dimension}")
            if value not in dimension_values[dimension]:
                dimension_values[dimension].append(value)
        point = {
            "comparison_id": comparison_id,
            "conditions": {dimension: conditions[dimension] for dimension in dimensions},
            "effect_size": comparison["effect_size"]["mean_improvement"],
            "uncertainty": comparison["uncertainty"],
            "cost": comparison["cost"],
            "decision": comparison["decision"],
            "material_regressions": comparison["material_regressions"],
        }
        points.append(point)
        for regression in comparison["material_regressions"]:
            material_regressions.append({"comparison_id": comparison_id, **regression})
        if previous is not None:
            delta = point["effect_size"] - previous["effect_size"]
            threshold = comparison["regression_threshold"]
            transitions.append(
                {
                    "from": previous["comparison_id"],
                    "to": comparison_id,
                    "effect_delta": delta,
                    "regressed": delta < -threshold,
                }
            )
        previous = point
    record = {
        "report_id": report_id,
        "metric_id": metric_id,
        "metric_version": metric_version,
        "dimensions": list(dimensions),
        "dimension_values": dimension_values,
        "points": points,
        "transitions": transitions,
        "material_regressions": material_regressions,
        "n_points": len(points),
    }
    return _put(store, pid, "reports", report_id, record)


def retain_failure_examples(
    store: Store,
    pid: str,
    failure_id: str,
    *,
    evaluation_id: str,
    examples: list[dict[str, Any]],
    visibility: str = "principal",
) -> dict[str, Any]:
    """Retain failure examples under principal-controlled permissions."""
    check_id(failure_id, "failure record id")
    if visibility not in {"principal", "shared"}:
        raise ValidationError(f"unknown failure visibility: {visibility!r}")
    evaluation = store.get_record(pid, "evaluations", evaluation_id)
    if evaluation["population_split"] == "protected_release" and visibility == "shared":
        raise ValidationError("protected release failures cannot be shared")
    items = _nonempty_list(examples, "failure examples")
    evaluated_items = {outcome["item_id"] for outcome in evaluation["outcomes"]}
    for example in items:
        if not isinstance(example, dict):
            raise ValidationError("failure examples must be objects")
        item_id = _nonempty_str(example.get("item_id"), "failure item id")
        if item_id not in evaluated_items:
            raise ValidationError(f"failure item {item_id!r} was not evaluated")
        if "detail" not in example:
            raise ValidationError("failure example requires detail")
        canonical_json(example)
    record = {
        "failure_id": failure_id,
        "owner": pid,
        "evaluation_id": evaluation_id,
        "visibility": visibility,
        "examples": items,
        "principal_permissions": {
            "read": [pid],
            "shared": visibility == "shared",
        },
    }
    stored = _put(store, pid, "failures", failure_id, record)
    if visibility == "shared":
        store.put_shared_record("failure_examples", failure_id, stored)
    return stored


def get_failure_examples(
    store: Store,
    viewer_pid: str,
    owner_pid: str,
    failure_id: str,
) -> dict[str, Any]:
    """Read failure examples only when principal permissions allow it."""
    check_id(viewer_pid, "viewer principal id")
    check_id(owner_pid, "owner principal id")
    check_id(failure_id, "failure record id")
    record = store.get_record(owner_pid, "failures", failure_id)
    if viewer_pid == owner_pid:
        return record
    if record["visibility"] != "shared":
        raise AccessDenied("failure examples are principal-private")
    try:
        return store.get_shared_record("failure_examples", failure_id)
    except NotFound as exc:
        raise AccessDenied("failure examples were not shared") from exc


# ---------------------------------------------------------------------------
# H26: probe suites, repeatability/drift and capability-based promotion
# ---------------------------------------------------------------------------
def register_capability(
    store: Store,
    pid: str,
    capability_id: str,
    *,
    mandatory: bool = True,
    direction: str = "higher_is_better",
    non_inferiority_margin: float = 0.0,
    absolute_floor: float | None = None,
    description: str = "",
) -> dict[str, Any]:
    """Register a capability with its mandatory status and non-inferiority bounds."""
    check_id(capability_id, "capability id")
    if direction not in DIRECTIONS:
        raise ValidationError(f"unknown capability direction: {direction!r}")
    margin = _number(non_inferiority_margin, "non-inferiority margin", minimum=0.0)
    floor = _number(absolute_floor, "absolute floor") if absolute_floor is not None else None
    return _put(
        store,
        pid,
        "capabilities",
        capability_id,
        {
            "capability_id": capability_id,
            "mandatory": bool(mandatory),
            "direction": direction,
            "non_inferiority_margin": margin,
            "absolute_floor": floor,
            "description": description,
        },
    )


def register_probe_suite(
    store: Store,
    pid: str,
    suite_id: str,
    *,
    probes: list[dict[str, Any]],
    version: str = "v1",
    description: str = "",
) -> dict[str, Any]:
    """Register a versioned principal probe suite."""
    suite_id, rid = _versioned(suite_id, version)
    items = _nonempty_list(probes, "probe suite probes")
    seen: set[str] = set()
    clean_probes = []
    for probe in items:
        if not isinstance(probe, dict):
            raise ValidationError("probes must be objects")
        probe_id = _nonempty_str(probe.get("id"), "probe id")
        if probe_id in seen:
            raise ValidationError(f"duplicate probe id: {probe_id!r}")
        seen.add(probe_id)
        category = probe.get("category")
        if category not in PROBE_CATEGORIES:
            raise ValidationError(f"unknown probe category: {category!r}")
        if not isinstance(probe.get("mandatory"), bool):
            raise ValidationError("probe mandatory flag must be boolean")
        direction = probe.get("direction", "higher_is_better")
        if direction not in DIRECTIONS:
            raise ValidationError("probe direction is invalid")
        margin = (
            _number(probe["non_inferiority_margin"], "probe non-inferiority margin", minimum=0.0)
            if probe.get("non_inferiority_margin") is not None
            else None
        )
        floor = (
            _number(probe["absolute_floor"], "probe absolute floor")
            if probe.get("absolute_floor") is not None
            else None
        )
        repeat_threshold = (
            _number(probe["repeatability_threshold"], "repeatability threshold", minimum=0.0)
            if probe.get("repeatability_threshold") is not None
            else None
        )
        drift_threshold = (
            _number(probe["drift_threshold"], "drift threshold", minimum=0.0)
            if probe.get("drift_threshold") is not None
            else None
        )
        clean_probes.append(
            {
                "id": probe_id,
                "category": category,
                "mandatory": probe["mandatory"],
                "direction": direction,
                "non_inferiority_margin": margin,
                "absolute_floor": floor,
                "repeatability_threshold": repeat_threshold,
                "drift_threshold": drift_threshold,
                "description": probe.get("description", ""),
            }
        )
    return _put(
        store,
        pid,
        "probe_suites",
        rid,
        {
            "suite_id": suite_id,
            "version": _version(version),
            "description": description,
            "probes": clean_probes,
        },
    )


def run_probe_suite(
    store: Store,
    pid: str,
    run_id: str,
    *,
    suite_id: str,
    candidate_id: str,
    reference_id: str,
    results: dict[str, dict[str, Any]],
    conditions: dict[str, Any],
    suite_version: str = "v1",
) -> dict[str, Any]:
    """Run a probe suite, checking floors, non-inferiority, repeatability and drift."""
    check_id(run_id, "probe run id")
    _, suite_rid = _versioned(suite_id, suite_version)
    suite = store.get_record(pid, "probe_suites", suite_rid)
    if not isinstance(results, dict):
        raise ValidationError("probe results must be an object")
    conditions_obj = _mapping(conditions, "probe run conditions")
    assessments: dict[str, Any] = {}
    missing_mandatory: list[str] = []
    mandatory_regressions: list[str] = []
    failures: list[str] = []
    for probe in suite["probes"]:
        probe_id = probe["id"]
        higher = probe["direction"] == "higher_is_better"
        assessment: dict[str, Any] = {
            "probe_id": probe_id,
            "category": probe["category"],
            "mandatory": probe["mandatory"],
            "passed": False,
            "status": "missing",
        }
        result = results.get(probe_id)
        if not isinstance(result, dict) or "candidate" not in result:
            assessment["reason"] = "missing result"
            if probe["mandatory"]:
                missing_mandatory.append(probe_id)
            assessments[probe_id] = assessment
            continue
        candidate = _number(result["candidate"], f"probe {probe_id} candidate")
        reference = None
        if result.get("reference") is not None:
            reference = _number(result["reference"], f"probe {probe_id} reference")
        improvement = None
        if reference is not None:
            improvement = candidate - reference if higher else reference - candidate
        floor_ok = True
        if probe["absolute_floor"] is not None:
            floor_ok = (
                candidate >= probe["absolute_floor"]
                if higher
                else candidate <= probe["absolute_floor"]
            )
        non_inferior_ok = True
        regressed = None
        if probe["non_inferiority_margin"] is not None:
            if improvement is None:
                non_inferior_ok = False
            else:
                non_inferior_ok = improvement >= -probe["non_inferiority_margin"]
        if improvement is not None:
            margin = probe["non_inferiority_margin"]
            margin = 0.0 if margin is None else margin
            regressed = improvement < -margin
        repeat_ok = True
        repeat_info: dict[str, Any] | None = None
        if probe["repeatability_threshold"] is not None:
            repeats = result.get("repeat")
            if not isinstance(repeats, list) or len(repeats) < 2:
                repeat_ok = False
                repeat_info = {"status": "insufficient_evidence"}
            else:
                values = [_number(value, f"probe {probe_id} repeat") for value in repeats]
                spread = max(values) - min(values)
                repeat_ok = spread <= probe["repeatability_threshold"]
                repeat_info = {
                    "n": len(values),
                    "spread": spread,
                    "threshold": probe["repeatability_threshold"],
                    "passed": repeat_ok,
                }
        drift_ok = True
        drift_info: dict[str, Any] | None = None
        if probe["drift_threshold"] is not None:
            drift_value = result.get("drift")
            if drift_value is None:
                drift_ok = False
                drift_info = {"status": "insufficient_evidence"}
            else:
                magnitude = abs(_number(drift_value, f"probe {probe_id} drift"))
                drift_ok = magnitude <= probe["drift_threshold"]
                drift_info = {
                    "magnitude": magnitude,
                    "threshold": probe["drift_threshold"],
                    "passed": drift_ok,
                }
        passed = floor_ok and non_inferior_ok and repeat_ok and drift_ok
        assessment.update(
            {
                "candidate": candidate,
                "reference": reference,
                "improvement": improvement,
                "floor_ok": floor_ok,
                "non_inferior_ok": non_inferior_ok,
                "regressed": regressed,
                "repeatability": repeat_info,
                "drift": drift_info,
                "passed": passed,
                "status": "complete" if passed else "failed",
            }
        )
        if not passed:
            failures.append(probe_id)
        if probe["mandatory"] and regressed:
            mandatory_regressions.append(probe_id)
        assessments[probe_id] = assessment
    if missing_mandatory:
        status = "insufficient_evidence"
    elif any(not item["passed"] for item in assessments.values() if item["mandatory"]):
        status = "failed"
    else:
        status = "complete"
    passed = status == "complete" and not mandatory_regressions
    record = {
        "run_id": run_id,
        "suite_id": suite["suite_id"],
        "suite_version": suite["version"],
        "candidate_id": candidate_id,
        "reference_id": reference_id,
        "conditions": conditions_obj,
        "probes": assessments,
        "missing_mandatory": missing_mandatory,
        "mandatory_regressions": mandatory_regressions,
        "failures": failures,
        "status": status,
        "passed": passed,
    }
    return _put(store, pid, "probe_runs", run_id, record)


def assess_repeatability(
    store: Store,
    pid: str,
    assessment_id: str,
    *,
    candidate_id: str,
    measurements: list[float],
    max_variation: float,
    conditions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Estimate within-reference repeatability and compare with a predeclared threshold."""
    check_id(assessment_id, "repeatability assessment id")
    values = [
        _number(value, "repeatability measurement")
        for value in _nonempty_list(measurements, "repeatability measurements")
    ]
    if len(values) < 2:
        raise ValidationError("repeatability requires at least two measurements")
    threshold = _number(max_variation, "max variation", minimum=0.0)
    spread = max(values) - min(values)
    mean_value = _mean(values)
    variance = sum((value - mean_value) ** 2 for value in values) / (len(values) - 1)
    passed = spread <= threshold
    return _put(
        store,
        pid,
        "repeatability_assessments",
        assessment_id,
        {
            "assessment_id": assessment_id,
            "candidate_id": candidate_id,
            "conditions": _mapping(conditions or {}, "repeatability conditions", nonempty=False),
            "n": len(values),
            "measurements": values,
            "spread": spread,
            "stdev": math.sqrt(variance),
            "max_variation": threshold,
            "passed": passed,
        },
    )


def assess_drift(
    store: Store,
    pid: str,
    assessment_id: str,
    *,
    candidate_id: str,
    baseline: list[float],
    current: list[float],
    threshold: float,
    statistic: str = "max_abs_delta",
    conditions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare current probe responses with a frozen reference distribution."""
    check_id(assessment_id, "drift assessment id")
    baseline_values = [
        _number(value, "baseline value") for value in _nonempty_list(baseline, "baseline values")
    ]
    current_values = [
        _number(value, "current value") for value in _nonempty_list(current, "current values")
    ]
    if len(baseline_values) != len(current_values):
        raise ValidationError("baseline and current drift samples must have the same length")
    threshold_value = _number(threshold, "drift threshold", minimum=0.0)
    if statistic not in {"max_abs_delta", "mean_abs_delta"}:
        raise ValidationError(f"unknown drift statistic: {statistic!r}")
    deltas = [
        abs(current_value - baseline_value)
        for baseline_value, current_value in zip(baseline_values, current_values, strict=True)
    ]
    value = max(deltas) if statistic == "max_abs_delta" else _mean(deltas)
    passed = value <= threshold_value
    return _put(
        store,
        pid,
        "drift_assessments",
        assessment_id,
        {
            "assessment_id": assessment_id,
            "candidate_id": candidate_id,
            "conditions": _mapping(conditions or {}, "drift conditions", nonempty=False),
            "statistic": statistic,
            "n": len(deltas),
            "baseline": baseline_values,
            "current": current_values,
            "value": value,
            "threshold": threshold_value,
            "passed": passed,
        },
    )


def register_promotion_policy(
    store: Store,
    pid: str,
    policy_id: str,
    *,
    capability_ids: list[str],
    rollback_target: str,
    require_repeatability: bool = True,
    require_drift: bool = True,
    require_aggregate_non_inferiority: bool = True,
    aggregate_direction: str = "higher_is_better",
) -> dict[str, Any]:
    """Register a capability-based promotion policy with an explicit rollback target."""
    check_id(policy_id, "promotion policy id")
    capabilities = _nonempty_list(capability_ids, "policy capability ids")
    for capability_id in capabilities:
        check_id(capability_id, "capability id")
        if not store.has_record(pid, "capabilities", capability_id):
            raise ValidationError(f"unknown capability: {capability_id!r}")
    _nonempty_str(rollback_target, "rollback target")
    if aggregate_direction not in DIRECTIONS:
        raise ValidationError("aggregate direction is invalid")
    return _put(
        store,
        pid,
        "promotion_policies",
        policy_id,
        {
            "policy_id": policy_id,
            "capability_ids": capabilities,
            "rollback_target": rollback_target,
            "require_repeatability": bool(require_repeatability),
            "require_drift": bool(require_drift),
            "require_aggregate_non_inferiority": bool(require_aggregate_non_inferiority),
            "aggregate_direction": aggregate_direction,
        },
    )


def evaluate_promotion(
    store: Store,
    pid: str,
    promotion_id: str,
    *,
    policy_id: str,
    candidate_id: str,
    baseline_id: str,
    capability_results: dict[str, dict[str, Any]],
    aggregate: dict[str, Any],
    repeatability_id: str | None = None,
    drift_id: str | None = None,
    conditions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply a capability-based promotion policy; mandatory regressions block promotion."""
    check_id(promotion_id, "promotion id")
    policy = store.get_record(pid, "promotion_policies", policy_id)
    if not isinstance(capability_results, dict):
        raise ValidationError("capability results must be an object")
    if not isinstance(aggregate, dict):
        raise ValidationError("aggregate must be an object")
    aggregate_baseline = _number(aggregate.get("baseline"), "aggregate baseline")
    aggregate_candidate = _number(aggregate.get("candidate"), "aggregate candidate")
    aggregate_higher = policy["aggregate_direction"] == "higher_is_better"
    aggregate_gain = (
        aggregate_candidate - aggregate_baseline
        if aggregate_higher
        else aggregate_baseline - aggregate_candidate
    )
    block_reasons: list[str] = []
    capability_assessments: dict[str, Any] = {}
    for capability_id in policy["capability_ids"]:
        capability = store.get_record(pid, "capabilities", capability_id)
        result = capability_results.get(capability_id)
        assessment: dict[str, Any] = {
            "capability_id": capability_id,
            "mandatory": capability["mandatory"],
            "status": "missing",
            "passed": False,
        }
        if not isinstance(result, dict) or "candidate" not in result or "reference" not in result:
            if capability["mandatory"]:
                block_reasons.append(f"missing evidence for mandatory capability: {capability_id}")
            capability_assessments[capability_id] = assessment
            continue
        candidate = _number(result["candidate"], f"capability {capability_id} candidate")
        reference = _number(result["reference"], f"capability {capability_id} reference")
        higher = capability["direction"] == "higher_is_better"
        improvement = candidate - reference if higher else reference - candidate
        margin = capability["non_inferiority_margin"]
        regressed = improvement < -margin
        floor_ok = True
        if capability["absolute_floor"] is not None:
            floor_ok = (
                candidate >= capability["absolute_floor"]
                if higher
                else candidate <= capability["absolute_floor"]
            )
        passed = floor_ok and not regressed
        assessment.update(
            {
                "candidate": candidate,
                "reference": reference,
                "improvement": improvement,
                "regressed": regressed,
                "floor_ok": floor_ok,
                "absolute_floor": capability["absolute_floor"],
                "non_inferiority_margin": margin,
                "passed": passed,
                "status": "complete" if passed else "failed",
            }
        )
        if capability["mandatory"] and not passed:
            if regressed:
                block_reasons.append(f"mandatory capability regressed: {capability_id}")
            if not floor_ok:
                block_reasons.append(f"mandatory capability below absolute floor: {capability_id}")
        capability_assessments[capability_id] = assessment
    if policy["require_aggregate_non_inferiority"] and aggregate_gain < 0:
        block_reasons.append("aggregate metric regressed")
    if policy["require_repeatability"]:
        if repeatability_id is None:
            block_reasons.append("missing repeatability assessment")
        else:
            try:
                repeatability = store.get_record(pid, "repeatability_assessments", repeatability_id)
            except NotFound:
                block_reasons.append(f"repeatability assessment not found: {repeatability_id}")
            else:
                if repeatability["candidate_id"] != candidate_id:
                    block_reasons.append("repeatability assessment candidate mismatch")
                if not repeatability["passed"]:
                    block_reasons.append("repeatability threshold failed")
    if policy["require_drift"]:
        if drift_id is None:
            block_reasons.append("missing drift assessment")
        else:
            try:
                drift = store.get_record(pid, "drift_assessments", drift_id)
            except NotFound:
                block_reasons.append(f"drift assessment not found: {drift_id}")
            else:
                if drift["candidate_id"] != candidate_id:
                    block_reasons.append("drift assessment candidate mismatch")
                if not drift["passed"]:
                    block_reasons.append("drift threshold failed")
    decision = "reject" if block_reasons else "promote"
    record = {
        "promotion_id": promotion_id,
        "policy_id": policy_id,
        "candidate_id": candidate_id,
        "baseline_id": baseline_id,
        "decision": decision,
        "promoted": decision == "promote",
        "reasons": block_reasons,
        "capabilities": capability_assessments,
        "aggregate": {
            "baseline": aggregate_baseline,
            "candidate": aggregate_candidate,
            "gain": aggregate_gain,
            "metric": aggregate.get("metric"),
        },
        "rollback_target": policy["rollback_target"],
        "repeatability_id": repeatability_id,
        "drift_id": drift_id,
        "conditions": _mapping(conditions or {}, "promotion conditions", nonempty=False),
    }
    return _put(store, pid, "promotions", promotion_id, record)


def rollback_promotion(
    store: Store,
    pid: str,
    rollback_id: str,
    *,
    promotion_id: str,
    reason: str,
    target_revision: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """Roll a promoted candidate back to its recorded rollback target."""
    check_id(rollback_id, "rollback id")
    promotion = store.get_record(pid, "promotions", promotion_id)
    if promotion["decision"] != "promote":
        raise ValidationError("cannot roll back a rejected promotion")
    target = target_revision or promotion.get("rollback_target")
    if not target:
        raise ValidationError("promotion has no rollback target")
    _nonempty_str(reason, "rollback reason")
    return _put(
        store,
        pid,
        "rollbacks",
        rollback_id,
        {
            "rollback_id": rollback_id,
            "promotion_id": promotion_id,
            "candidate_id": promotion["candidate_id"],
            "target": target,
            "reason": reason,
            "actor": actor or pid,
            "status": "rolled_back",
        },
    )


# ---------------------------------------------------------------------------
# H41: evaluator calibration, qualification and requalification
# ---------------------------------------------------------------------------
def register_reference_population(
    store: Store,
    pid: str,
    population_id: str,
    *,
    items: list[dict[str, Any]],
    experts: list[str],
    independent: bool = True,
    excluded_from_training: bool = True,
    description: str = "",
) -> dict[str, Any]:
    """Register an independent expert reference population with provenance."""
    check_id(population_id, "reference population id")
    if independent is not True:
        raise ValidationError("evaluator reference population must be independent")
    if excluded_from_training is not True:
        raise ValidationError("reference population must be excluded from training")
    expert_list = _nonempty_list(experts, "reference experts")
    clean_experts: list[str] = []
    for expert in expert_list:
        clean_experts.append(_nonempty_str(expert, "expert id"))
    if len(set(clean_experts)) < 2:
        raise ValidationError("independent reference population requires at least two experts")
    raw_items = _nonempty_list(items, "reference items")
    clean_items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw_items:
        if not isinstance(item, dict):
            raise ValidationError("reference items must be objects")
        item_id = _nonempty_str(item.get("id"), "reference item id")
        if item_id in seen:
            raise ValidationError(f"duplicate reference item id: {item_id!r}")
        seen.add(item_id)
        if "expert_label" not in item:
            raise ValidationError("reference item requires expert_label")
        canonical_json(item["expert_label"])
        ratings = item.get("ratings")
        if ratings is not None:
            if not isinstance(ratings, list) or not ratings:
                raise ValidationError("reference item ratings must be a non-empty list")
            for rating in ratings:
                canonical_json(rating)
            if len({canonical_json(rating) for rating in ratings}) > 1 and not item.get(
                "adjudication"
            ):
                raise ValidationError("disagreement requires adjudication provenance")
        clean_items.append(
            {
                "id": item_id,
                "expert_label": item["expert_label"],
                "stratum": _nonempty_str(item.get("stratum", "all"), "item stratum"),
                "ratings": ratings,
                "adjudication": item.get("adjudication"),
            }
        )
    return _put(
        store,
        pid,
        "reference_populations",
        population_id,
        {
            "population_id": population_id,
            "description": description,
            "independent": True,
            "excluded_from_training": True,
            "experts": clean_experts,
            "items": clean_items,
        },
    )


def _z_for_confidence(confidence: float) -> float:
    if confidence not in Z_TABLE:
        raise ValidationError("confidence must be one of 0.90, 0.95 or 0.99")
    return Z_TABLE[confidence]


def _wilson_interval(successes: int, total: int, z: float) -> tuple[float, float] | None:
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1.0 + z * z / total
    center = (proportion + z * z / (2.0 * total)) / denominator
    half = (
        z
        * math.sqrt(proportion * (1.0 - proportion) / total + z * z / (4.0 * total * total))
        / denominator
    )
    return max(0.0, center - half), min(1.0, center + half)


def _probe_assessment(
    name: str,
    data: Any,
    threshold: float,
    *,
    min_n: int,
    z: float,
) -> dict[str, Any]:
    if not isinstance(data, (list, tuple)) or not data:
        return {
            "name": name,
            "n": 0,
            "threshold": threshold,
            "passed": False,
            "value": None,
            "reason": f"missing probe evidence: {name}",
        }
    n = len(data)
    base: dict[str, Any] = {"name": name, "n": n, "threshold": threshold, "min_n": min_n}
    if name in {"position", "repeatability", "drift"}:
        keys = {
            "position": ("original", "reversed"),
            "repeatability": ("first", "second"),
            "drift": ("baseline", "current"),
        }[name]
        mismatches = 0
        for item in data:
            if not isinstance(item, dict) or keys[0] not in item or keys[1] not in item:
                raise ValidationError(f"{name} probe entries require {keys[0]} and {keys[1]}")
            canonical_json(item[keys[0]])
            canonical_json(item[keys[1]])
            if item[keys[0]] != item[keys[1]]:
                mismatches += 1
        rate = mismatches / n
        interval = _wilson_interval(mismatches, n, z)
        passed = n >= min_n and rate <= threshold
        reason = None
        if n < min_n:
            reason = f"insufficient probe sample: {name}"
        elif not passed:
            reason = f"{name} threshold exceeded: {rate:.4f} > {threshold}"
        base.update(
            {
                "value": rate,
                "mismatches": mismatches,
                "uncertainty": {"lower": interval[0], "upper": interval[1]},
                "passed": passed,
                "reason": reason,
            }
        )
        return base
    if name == "verbosity":
        deltas = []
        for item in data:
            if not isinstance(item, dict) or "concise" not in item or "verbose" not in item:
                raise ValidationError("verbosity probe entries require concise and verbose scores")
            deltas.append(
                _number(item["verbose"], "verbose score")
                - _number(item["concise"], "concise score")
            )
        value = abs(_mean(deltas))
        passed = n >= min_n and value <= threshold
        base.update(
            {
                "value": value,
                "mean_delta": _mean(deltas),
                "passed": passed,
                "reason": None if passed else f"verbosity bias exceeds threshold: {value:.4f}",
            }
        )
        return base
    if name in {"self_preference", "style"}:
        keys = ("own", "other") if name == "self_preference" else ("neutral", "styled")
        deltas = []
        for item in data:
            if not isinstance(item, dict) or keys[0] not in item or keys[1] not in item:
                raise ValidationError(f"{name} probe entries require {keys[0]} and {keys[1]}")
            deltas.append(
                _number(item[keys[1]], f"{name} {keys[1]}")
                - _number(item[keys[0]], f"{name} {keys[0]}")
            )
        mean_delta = _mean(deltas)
        value = max(0.0, mean_delta) if name == "self_preference" else abs(mean_delta)
        passed = n >= min_n and value <= threshold
        base.update(
            {
                "value": value,
                "mean_delta": mean_delta,
                "passed": passed,
                "reason": None if passed else f"{name} bias exceeds threshold: {value:.4f}",
            }
        )
        return base
    if name == "grounding":
        supported = 0
        total = 0
        for item in data:
            if not isinstance(item, dict):
                raise ValidationError("grounding probe entries must be objects")
            if "supported" in item and "total" in item:
                item_supported = _number(item["supported"], "grounding supported", minimum=0.0)
                item_total = _number(item["total"], "grounding total", minimum=0.0)
                total += item_total
                supported += item_supported
            elif "supported" in item:
                total += 1
                supported += 1 if item["supported"] else 0
            else:
                raise ValidationError("grounding probe entries require supported")
        unsupported = (total - supported) / total if total else 0.0
        interval = _wilson_interval(round(total - supported), round(total), z)
        passed = n >= min_n and total > 0 and unsupported <= threshold
        base.update(
            {
                "value": unsupported,
                "n_claims": total,
                "uncertainty": ({"lower": interval[0], "upper": interval[1]} if interval else None),
                "passed": passed,
                "reason": None if passed else f"unsupported grounding rate: {unsupported:.4f}",
            }
        )
        return base
    raise ValidationError(f"unknown calibration probe: {name!r}")


def assess_calibration(
    store: Store,
    pid: str,
    calibration_id: str,
    *,
    evaluator_id: str,
    evaluator_revision: str,
    reference_population_id: str,
    observations: list[dict[str, Any]],
    probes: dict[str, Any],
    thresholds: dict[str, Any],
    required_probes: tuple[str, ...] = REQUIRED_PROBES,
    representation: str | None = None,
    rubric_id: str | None = None,
    confidence: float = 0.95,
    min_probe_n: int = 1,
    excluded_strata: list[str] | None = None,
) -> dict[str, Any]:
    """Assess evaluator calibration against independent expert references and bias probes."""
    check_id(calibration_id, "calibration id")
    _, evaluator_rid = _versioned(evaluator_id, evaluator_revision)
    evaluator = store.get_record(pid, "evaluators", evaluator_rid)
    reference = store.get_record(pid, "reference_populations", reference_population_id)
    thresholds_obj = _mapping(thresholds, "calibration thresholds", nonempty=False)
    probes_obj = _mapping(probes, "calibration probes", nonempty=False)
    if not isinstance(min_probe_n, int) or min_probe_n < 1:
        raise ValidationError("min_probe_n must be an integer >= 1")
    z = _z_for_confidence(confidence)
    failures: list[str] = []
    calibration_representation = (
        representation if representation is not None else evaluator["representation"]
    )
    calibration_rubric = rubric_id if rubric_id is not None else evaluator.get("rubric_id")
    expert_set = set(reference["experts"])
    identity_tokens = {value for value in evaluator["identity"].values() if isinstance(value, str)}
    if expert_set & identity_tokens:
        failures.append("reference population is not independent from evaluator identity")
    base_keys = (
        "min_coverage",
        "min_exact_agreement",
        "max_abstention_rate",
        "positive_label",
        "max_false_accept",
        "max_false_reject",
    )
    for key in base_keys:
        if key not in thresholds_obj:
            failures.append(f"missing tolerance: {key}")
    for probe_name in required_probes:
        threshold_key = PROBE_THRESHOLD_KEYS.get(probe_name)
        if threshold_key is None:
            raise ValidationError(f"unknown required probe: {probe_name!r}")
        if threshold_key not in thresholds_obj:
            failures.append(f"missing tolerance: {threshold_key}")
    min_coverage = (
        _probability(thresholds_obj["min_coverage"], "min_coverage")
        if "min_coverage" in thresholds_obj
        else None
    )
    min_exact = (
        _probability(thresholds_obj["min_exact_agreement"], "min_exact_agreement")
        if "min_exact_agreement" in thresholds_obj
        else None
    )
    max_abstention = (
        _probability(thresholds_obj["max_abstention_rate"], "max_abstention_rate")
        if "max_abstention_rate" in thresholds_obj
        else None
    )
    if "positive_label" in thresholds_obj:
        canonical_json(thresholds_obj["positive_label"])
    min_lower = (
        _probability(
            thresholds_obj["min_exact_agreement_lower_bound"],
            "min_exact_agreement_lower_bound",
        )
        if "min_exact_agreement_lower_bound" in thresholds_obj
        else None
    )
    min_per_stratum = thresholds_obj.get("min_per_stratum")
    if min_per_stratum is not None and (
        isinstance(min_per_stratum, bool)
        or not isinstance(min_per_stratum, int)
        or min_per_stratum < 0
    ):
        raise ValidationError("min_per_stratum must be a non-negative integer")
    min_stratum_coverage = (
        _probability(thresholds_obj["min_stratum_coverage"], "min_stratum_coverage")
        if "min_stratum_coverage" in thresholds_obj
        else min_coverage
    )
    required_strata = thresholds_obj.get("required_strata")
    if required_strata is not None and not isinstance(required_strata, list):
        raise ValidationError("required_strata must be a list")
    excluded = set(excluded_strata or [])
    reference_items = {item["id"]: item for item in reference["items"]}
    raw_observations = observations if isinstance(observations, (list, tuple)) else None
    if raw_observations is None:
        raise ValidationError("calibration observations must be a list")
    seen_items: set[str] = set()
    compared_all: list[dict[str, Any]] = []
    for observation in raw_observations:
        if not isinstance(observation, dict):
            raise ValidationError("calibration observations must be objects")
        item_id = _nonempty_str(observation.get("item_id"), "calibration item id")
        if item_id in seen_items:
            raise ValidationError(f"duplicate calibration item id: {item_id!r}")
        if item_id not in reference_items:
            raise ValidationError(
                f"calibration item {item_id!r} is not in the reference population"
            )
        if "judge_label" not in observation:
            raise ValidationError("calibration observation requires judge_label")
        reference_item = reference_items[item_id]
        if (
            "expert_label" in observation
            and observation["expert_label"] != reference_item["expert_label"]
        ):
            raise ValidationError("observation expert_label differs from reference population")
        judge_label = observation["judge_label"]
        if judge_label is not None:
            canonical_json(judge_label)
        probability = observation.get("probability")
        if probability is not None:
            probability = _probability(probability, "observation probability")
        stratum = observation.get("stratum", reference_item["stratum"])
        _nonempty_str(stratum, "calibration stratum")
        seen_items.add(item_id)
        compared_all.append(
            {
                "item_id": item_id,
                "expert_label": reference_item["expert_label"],
                "judge_label": judge_label,
                "stratum": stratum,
                "probability": probability,
            }
        )
    n_items = len(reference_items)
    n_observed = len(compared_all)
    n_abstentions = sum(1 for item in compared_all if item["judge_label"] is None)
    non_abstained = [item for item in compared_all if item["judge_label"] is not None]
    n_compared = len(non_abstained)
    coverage = n_observed / n_items if n_items else 0.0
    abstention_rate = n_abstentions / n_observed if n_observed else 0.0
    matches = sum(1 for item in non_abstained if item["judge_label"] == item["expert_label"])
    exact_agreement = matches / n_compared if n_compared else None
    agreement_interval = _wilson_interval(matches, n_compared, z) if n_compared else None
    if min_coverage is not None and coverage < min_coverage:
        failures.append(f"coverage {coverage:.4f} below {min_coverage}")
    if max_abstention is not None and abstention_rate > max_abstention:
        failures.append(f"abstention rate {abstention_rate:.4f} exceeds {max_abstention}")
    if n_compared == 0:
        failures.append("no compared observations")
    elif min_exact is not None and exact_agreement is not None and exact_agreement < min_exact:
        failures.append(f"exact agreement {exact_agreement:.4f} below {min_exact}")
    if (
        min_lower is not None
        and agreement_interval is not None
        and agreement_interval[0] < min_lower
    ):
        failures.append(
            f"exact agreement lower bound {agreement_interval[0]:.4f} below {min_lower}"
        )
    reference_strata: dict[str, set[str]] = {}
    for item in reference["items"]:
        reference_strata.setdefault(item["stratum"], set()).add(item["id"])
    observed_by_stratum: dict[str, list[dict[str, Any]]] = {}
    for item in compared_all:
        observed_by_stratum.setdefault(item["stratum"], []).append(item)
    if required_strata is None:
        required_list = sorted(s for s in reference_strata if s not in excluded)
    else:
        required_list = []
        for stratum in required_strata:
            _nonempty_str(stratum, "required stratum")
            if stratum not in reference_strata:
                failures.append(f"required stratum missing from reference: {stratum}")
            required_list.append(stratum)
    subgroups: dict[str, Any] = {}
    for stratum in sorted(reference_strata):
        if stratum in excluded:
            continue
        stratum_items = sorted(reference_strata[stratum])
        observations_in_stratum = observed_by_stratum.get(stratum, [])
        compared_in_stratum = [
            item for item in observations_in_stratum if item["judge_label"] is not None
        ]
        stratum_coverage = len(observations_in_stratum) / len(stratum_items)
        stratum_matches = sum(
            1 for item in compared_in_stratum if item["judge_label"] == item["expert_label"]
        )
        stratum_agreement = (
            stratum_matches / len(compared_in_stratum) if compared_in_stratum else None
        )
        stratum_abstentions = len(observations_in_stratum) - len(compared_in_stratum)
        subgroups[stratum] = {
            "n_items": len(stratum_items),
            "n_observed": len(observations_in_stratum),
            "n_compared": len(compared_in_stratum),
            "n_abstentions": stratum_abstentions,
            "coverage": stratum_coverage,
            "exact_agreement": stratum_agreement,
            "abstention_rate": (
                stratum_abstentions / len(observations_in_stratum)
                if observations_in_stratum
                else 0.0
            ),
        }
        if stratum in required_list:
            if min_per_stratum is not None and len(observations_in_stratum) < min_per_stratum:
                failures.append(f"subgroup {stratum} below minimum sample {min_per_stratum}")
            if min_stratum_coverage is not None and stratum_coverage < min_stratum_coverage:
                failures.append(
                    f"subgroup {stratum} coverage {stratum_coverage:.4f} below threshold"
                )
    decision_errors: dict[str, Any]
    if "positive_label" in thresholds_obj:
        positive = thresholds_obj["positive_label"]
        positives = [item for item in non_abstained if item["expert_label"] == positive]
        negatives = [item for item in non_abstained if item["expert_label"] != positive]
        false_accept_count = sum(1 for item in negatives if item["judge_label"] == positive)
        false_reject_count = sum(1 for item in positives if item["judge_label"] != positive)
        false_accept_rate = false_accept_count / len(negatives) if negatives else None
        false_reject_rate = false_reject_count / len(positives) if positives else None
        false_accept_interval = (
            _wilson_interval(false_accept_count, len(negatives), z) if negatives else None
        )
        false_reject_interval = (
            _wilson_interval(false_reject_count, len(positives), z) if positives else None
        )
        decision_errors = {
            "applicable": True,
            "positive_label": positive,
            "false_accept": {
                "count": false_accept_count,
                "denominator": len(negatives),
                "rate": false_accept_rate,
                "uncertainty": (
                    {"lower": false_accept_interval[0], "upper": false_accept_interval[1]}
                    if false_accept_interval
                    else None
                ),
            },
            "false_reject": {
                "count": false_reject_count,
                "denominator": len(positives),
                "rate": false_reject_rate,
                "uncertainty": (
                    {"lower": false_reject_interval[0], "upper": false_reject_interval[1]}
                    if false_reject_interval
                    else None
                ),
            },
        }
        for key, label, rate, denominator in (
            ("max_false_accept", "false_accept", false_accept_rate, len(negatives)),
            ("max_false_reject", "false_reject", false_reject_rate, len(positives)),
        ):
            if key in thresholds_obj:
                threshold = _probability(thresholds_obj[key], key)
                if denominator == 0 or rate is None:
                    failures.append(f"undefined {label}: insufficient reference support")
                elif rate > threshold:
                    failures.append(f"{label} {rate:.4f} exceeds {threshold}")
        if "max_decision_error" in thresholds_obj:
            threshold = _probability(thresholds_obj["max_decision_error"], "max_decision_error")
            if n_compared == 0:
                failures.append("undefined decision_error: no compared observations")
            else:
                error_rate = (n_compared - matches) / n_compared
                if error_rate > threshold:
                    failures.append(f"decision_error {error_rate:.4f} exceeds {threshold}")
    else:
        decision_errors = {"applicable": False, "reason": "positive_label threshold missing"}
        if any(
            key in thresholds_obj
            for key in ("max_false_accept", "max_false_reject", "max_decision_error")
        ):
            failures.append("decision error thresholds require positive_label")
    probability_calibration: dict[str, Any]
    forecasts = [item for item in non_abstained if item["probability"] is not None]
    if forecasts:
        if "positive_label" not in thresholds_obj:
            failures.append("probability calibration requires positive_label")
            probability_calibration = {"applicable": True, "status": "not_evaluable"}
        elif len(forecasts) != n_compared:
            failures.append("incomplete probability forecasts")
            probability_calibration = {"applicable": True, "status": "incomplete"}
        else:
            positive = thresholds_obj["positive_label"]
            squared = []
            bin_counts = [0] * 10
            bin_prob = [0.0] * 10
            bin_positive = [0.0] * 10
            for item in forecasts:
                outcome = 1.0 if item["expert_label"] == positive else 0.0
                forecast = float(item["probability"])
                squared.append((forecast - outcome) ** 2)
                index = min(9, int(forecast * 10))
                bin_counts[index] += 1
                bin_prob[index] += forecast
                bin_positive[index] += outcome
            brier = _mean(squared)
            ece = 0.0
            bins = []
            for index in range(10):
                count = bin_counts[index]
                if count == 0:
                    continue
                mean_probability = bin_prob[index] / count
                positive_rate = bin_positive[index] / count
                ece += count / len(forecasts) * abs(mean_probability - positive_rate)
                bins.append(
                    {
                        "lower": index / 10.0,
                        "upper": (index + 1) / 10.0,
                        "count": count,
                        "mean_probability": mean_probability,
                        "positive_rate": positive_rate,
                    }
                )
            probability_calibration = {
                "applicable": True,
                "brier": brier,
                "ece": ece,
                "bins": bins,
                "n": len(forecasts),
            }
            if "max_brier" in thresholds_obj:
                threshold = _number(thresholds_obj["max_brier"], "max_brier", minimum=0.0)
                if brier > threshold:
                    failures.append(f"brier {brier:.4f} exceeds {threshold}")
            if "max_ece" in thresholds_obj:
                threshold = _number(thresholds_obj["max_ece"], "max_ece", minimum=0.0)
                if ece > threshold:
                    failures.append(f"ece {ece:.4f} exceeds {threshold}")
    else:
        probability_calibration = {"applicable": False}
        if "max_brier" in thresholds_obj or "max_ece" in thresholds_obj:
            failures.append("missing probability forecasts")
    probe_names = list(dict.fromkeys([*required_probes, *probes_obj.keys()]))
    probe_results: dict[str, Any] = {}
    for probe_name in probe_names:
        threshold_key = PROBE_THRESHOLD_KEYS.get(probe_name)
        if threshold_key is None:
            raise ValidationError(f"unknown calibration probe: {probe_name!r}")
        if threshold_key not in thresholds_obj:
            probe_results[probe_name] = {
                "name": probe_name,
                "passed": False,
                "reason": f"missing tolerance: {threshold_key}",
            }
            if probe_name not in required_probes:
                failures.append(f"missing tolerance: {threshold_key}")
            continue
        probe_threshold = _number(thresholds_obj[threshold_key], threshold_key, minimum=0.0)
        assessment = _probe_assessment(
            probe_name,
            probes_obj.get(probe_name),
            probe_threshold,
            min_n=min_probe_n,
            z=z,
        )
        probe_results[probe_name] = assessment
        if not assessment["passed"]:
            failures.append(assessment.get("reason") or f"probe failed: {probe_name}")
    record = {
        "calibration_id": calibration_id,
        "evaluator_id": evaluator_id,
        "evaluator_revision": evaluator["revision"],
        "reference_population_id": reference_population_id,
        "representation": calibration_representation,
        "rubric_id": calibration_rubric,
        "passed": not failures,
        "failures": failures,
        "thresholds": thresholds_obj,
        "denominators": {
            "n_items": n_items,
            "n_observed": n_observed,
            "n_compared": n_compared,
            "n_abstentions": n_abstentions,
            "coverage": coverage,
            "abstention_rate": abstention_rate,
        },
        "agreement": {
            "exact_agreement": exact_agreement,
            "matches": matches,
            "n_compared": n_compared,
            "uncertainty": (
                {"lower": agreement_interval[0], "upper": agreement_interval[1]}
                if agreement_interval
                else None
            ),
        },
        "subgroups": subgroups,
        "excluded_strata": sorted(excluded),
        "decision_errors": decision_errors,
        "probability_calibration": probability_calibration,
        "probes": probe_results,
        "evidence": {"observations": compared_all, "probes": probes_obj},
        "confidence": confidence,
        "excluded_from_training": reference["excluded_from_training"],
    }
    return _put(store, pid, "calibrations", calibration_id, record)


def _qualification_suspended(store: Store, pid: str, qualification_id: str) -> bool:
    for record in store.list_records(pid, "qualification_suspensions"):
        if record.get("qualification_id") == qualification_id:
            return True
    return False


def _qualification_active(qualification: dict[str, Any], as_of: str) -> bool:
    if qualification.get("status") != "active":
        return False
    valid_until = qualification.get("valid_until")
    return not (valid_until is not None and valid_until <= as_of)


def register_qualification(
    store: Store,
    pid: str,
    qualification_id: str,
    *,
    evaluator_id: str,
    evaluator_revision: str,
    authority: str,
    allowed_decisions: list[str],
    population_ids: list[str],
    representations: list[str],
    rubric_ids: list[str] | None = None,
    calibration_id: str | None = None,
    valid_until: str | None = None,
    as_of: str | None = None,
    conditions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Register a scoped decision authority after checking calibration evidence."""
    check_id(qualification_id, "qualification id")
    _, evaluator_rid = _versioned(evaluator_id, evaluator_revision)
    evaluator = store.get_record(pid, "evaluators", evaluator_rid)
    if authority not in AUTHORITIES:
        raise ValidationError(f"unknown authority: {authority!r}")
    decisions = [
        _nonempty_str(decision, "allowed decision")
        for decision in _nonempty_list(allowed_decisions, "allowed decisions")
    ]
    disallowed = set(decisions) - AUTHORITY_DECISIONS[authority]
    if disallowed:
        raise ValidationError(
            f"authority {authority!r} does not permit decisions: {sorted(disallowed)}"
        )
    populations = [
        _nonempty_str(population_id, "population id")
        for population_id in _nonempty_list(population_ids, "population ids")
    ]
    representations_list = [
        _nonempty_str(rep, "representation")
        for rep in _nonempty_list(representations, "representations")
    ]
    rubrics = [_nonempty_str(rubric, "rubric id") for rubric in (rubric_ids or [])]
    current = as_of or utc_now()
    calibration_basis: dict[str, Any]
    if authority == "diagnostic":
        if calibration_id is None:
            calibration_basis = {
                "kind": "unqualified_diagnostic",
                "declared_absence_of_calibration": True,
            }
        else:
            calibration = store.get_record(pid, "calibrations", calibration_id)
            calibration_basis = {
                "kind": "diagnostic_with_calibration",
                "calibration_id": calibration_id,
                "passed": calibration["passed"],
            }
        if valid_until is not None:
            _nonempty_str(valid_until, "valid_until")
        scope_rubrics = rubrics or ["*"]
    else:
        if not calibration_id:
            raise AccessDenied("qualified authority requires calibration evidence")
        try:
            calibration = store.get_record(pid, "calibrations", calibration_id)
        except NotFound as exc:
            raise AccessDenied("calibration evidence not found") from exc
        if not calibration.get("passed"):
            raise AccessDenied("calibration failed; only diagnostic authority is permitted")
        if (
            calibration["evaluator_id"] != evaluator_id
            or calibration["evaluator_revision"] != evaluator["revision"]
        ):
            raise AccessDenied("calibration evaluator revision does not match")
        if calibration["representation"] not in representations_list:
            raise AccessDenied("calibration representation is outside qualification scope")
        if not rubrics:
            raise AccessDenied("qualified authority requires an explicit rubric scope")
        if calibration.get("rubric_id") is not None:
            if calibration["rubric_id"] not in rubrics and "*" not in rubrics:
                raise AccessDenied("calibration rubric is outside qualification scope")
        elif "*" not in rubrics:
            raise AccessDenied("qualification rubric scope must cover calibration")
        if not valid_until:
            raise AccessDenied("qualified authority requires a validity period")
        _nonempty_str(valid_until, "valid_until")
        if valid_until <= current:
            raise AccessDenied("qualification validity period is expired")
        calibration_basis = {
            "kind": "calibration_qualification",
            "calibration_id": calibration_id,
            "passed": True,
            "agreement": calibration["agreement"],
            "denominators": calibration["denominators"],
            "reference_population_id": calibration["reference_population_id"],
        }
        scope_rubrics = rubrics
    scope = {
        "principal": pid,
        "population_ids": populations,
        "representations": representations_list,
        "rubric_ids": scope_rubrics,
        "allowed_decisions": decisions,
        "conditions": _mapping(conditions or {}, "qualification conditions", nonempty=False),
    }
    return _put(
        store,
        pid,
        "qualifications",
        qualification_id,
        {
            "qualification_id": qualification_id,
            "principal": pid,
            "evaluator_id": evaluator_id,
            "evaluator_revision": evaluator["revision"],
            "authority": authority,
            "status": "active",
            "calibration_id": calibration_id,
            "valid_until": valid_until,
            "calibration_basis": calibration_basis,
            "permitted_scope": scope,
        },
    )


def resolve_authority(
    store: Store,
    pid: str,
    evaluator_id: str,
    evaluator_revision: str,
    *,
    decision: str,
    population_id: str,
    representation: str,
    rubric_id: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any] | None:
    """Return the highest active qualification matching the requested scope, or None."""
    _, evaluator_rid = _versioned(evaluator_id, evaluator_revision)
    evaluator = store.get_record(pid, "evaluators", evaluator_rid)
    current = as_of or utc_now()
    best: dict[str, Any] | None = None
    for qualification in store.list_records(pid, "qualifications"):
        if (
            qualification.get("evaluator_id") != evaluator_id
            or qualification.get("evaluator_revision") != evaluator["revision"]
        ):
            continue
        if not _qualification_active(qualification, current):
            continue
        if _qualification_suspended(store, pid, qualification["qualification_id"]):
            continue
        scope = qualification["permitted_scope"]
        if decision not in scope["allowed_decisions"]:
            continue
        if population_id not in scope["population_ids"]:
            continue
        if representation not in scope["representations"]:
            continue
        if rubric_id is not None:
            if rubric_id not in scope["rubric_ids"] and "*" not in scope["rubric_ids"]:
                continue
        elif "*" not in scope["rubric_ids"] and scope["rubric_ids"]:
            continue
        if (
            best is None
            or AUTHORITY_RANK[qualification["authority"]] > AUTHORITY_RANK[best["authority"]]
        ):
            best = qualification
    return best


def assert_evaluator_authority(
    store: Store,
    pid: str,
    evaluator_id: str,
    evaluator_revision: str,
    *,
    decision: str,
    population_id: str,
    representation: str,
    rubric_id: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Fail closed unless an active qualification permits the requested decision scope."""
    qualification = resolve_authority(
        store,
        pid,
        evaluator_id,
        evaluator_revision,
        decision=decision,
        population_id=population_id,
        representation=representation,
        rubric_id=rubric_id,
        as_of=as_of,
    )
    if qualification is None:
        raise AccessDenied("no active qualification for requested scope")
    return qualification


def suspend_qualification(
    store: Store,
    pid: str,
    suspension_id: str,
    *,
    qualification_id: str,
    reason: str,
    actor: str | None = None,
) -> dict[str, Any]:
    """Suspend a qualification following a material change or failed sentinel."""
    check_id(suspension_id, "suspension id")
    qualification = store.get_record(pid, "qualifications", qualification_id)
    _nonempty_str(reason, "suspension reason")
    return _put(
        store,
        pid,
        "qualification_suspensions",
        suspension_id,
        {
            "suspension_id": suspension_id,
            "qualification_id": qualification_id,
            "evaluator_id": qualification["evaluator_id"],
            "evaluator_revision": qualification["evaluator_revision"],
            "reason": reason,
            "actor": actor or pid,
            "status": "suspended",
        },
    )
