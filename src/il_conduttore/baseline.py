"""Repeatable baselines for Il Divino workflows and failure semantics (H03).

This module captures representative workflow manifests from acquisition to
evaluation as immutable, digest-addressed records, defines data-driven tolerance
categories, and probes interruption, timeout, cancellation and incomplete
metering properties.  Everything runs on deterministic local fixtures and static
reference commands: no browser rendering, network access, model training or
benchmarks on this host.

``baseline_check()`` executes every migration-scope path twice on fresh stores
and compares canonical observations for deterministic equivalence.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .core import (
    DIGEST_RE,
    Store,
    ValidationError,
    canonical_json,
    digest_object,
    sha256_hex,
)

SCHEMA_VERSION = "1.0"
DEFAULT_PRINCIPAL = "il_divino"
BASELINE_KIND = "baselines"
BASELINE_ID = "baseline_il_divino_v1"
RUN_KIND = "runs"
REFERENCE_REVISION = "dfd4595"
REFERENCE_DATASET = "ds_webui_20261229_14"
REFERENCE_CAPTURED_AT = "2026-12-30T00:00:00Z"

# ---------------------------------------------------------------------------
# Deterministic local fixtures
# ---------------------------------------------------------------------------

_FIXTURE_SOURCE: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "id": "fixture_source",
    "kind": "html_gallery",
    "url": "https://example.invalid/design/fixture-alpha",
    "license": "CC0-1.0",
}

_FIXTURE_HTML = (
    '<!doctype html><html lang="en"><head><title>Fixture Alpha</title></head>'
    "<body><main><h1>Fixture Alpha</h1><p>Deterministic local design fixture.</p>"
    '<section aria-label="hero"><h2>Hierarchy</h2><p>Static content.</p></section>'
    "</main></body></html>"
)

_FIXTURE_RUBRIC: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "rubric": "aesthetic_v1",
    "min_points": 60,
    "max_points": 100,
}


class _FeatureParser(HTMLParser):
    """Count deterministic structural features in a small HTML fixture."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings = 0
        self.sections = 0
        self.paragraphs = 0
        self.links = 0
        self.images = 0
        self.buttons = 0
        self.text_chars = 0
        self.lang = ""
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings += 1
        elif tag == "section":
            self.sections += 1
        elif tag == "p":
            self.paragraphs += 1
        elif tag == "a":
            self.links += 1
        elif tag == "img":
            self.images += 1
        elif tag == "button":
            self.buttons += 1
        elif tag == "title":
            self._in_title = True
        if tag == "html":
            for key, value in attrs:
                if key == "lang" and value:
                    self.lang = value

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        self.text_chars += len(text)
        if self._in_title:
            self.title += text


def _html_features(html_text: str) -> dict[str, Any]:
    parser = _FeatureParser()
    parser.feed(html_text)
    parser.close()
    return {
        "lang": parser.lang,
        "title": parser.title,
        "headings": parser.headings,
        "sections": parser.sections,
        "paragraphs": parser.paragraphs,
        "links": parser.links,
        "images": parser.images,
        "buttons": parser.buttons,
        "text_chars": parser.text_chars,
    }


def _fixture_signals() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "source_id": _FIXTURE_SOURCE["id"],
        "features": _html_features(_FIXTURE_HTML),
    }


def _fixture_annotation(signals: Mapping[str, Any]) -> dict[str, Any]:
    features = signals["features"]
    points = 50
    points += 10 * int(features["headings"])
    points += 5 * int(features["sections"])
    points += 2 * int(features["paragraphs"])
    points += 5 if features["lang"] else 0
    points += 5 if features["links"] else 0
    points = min(int(_FIXTURE_RUBRIC["max_points"]), points)
    return {
        "schema_version": SCHEMA_VERSION,
        "rubric": _FIXTURE_RUBRIC["rubric"],
        "points": points,
        "signals_digest": digest_object(dict(signals)),
    }


def _fixture_slop_index(features: Mapping[str, Any]) -> int:
    value = 100
    value -= 15 * int(features["headings"])
    value -= 10 * int(features["sections"])
    value -= 2 * int(features["paragraphs"])
    value -= 5 if features["lang"] else 0
    return max(0, min(100, value))


def _fixture_dataset() -> dict[str, Any]:
    signals = _fixture_signals()
    annotation = _fixture_annotation(signals)
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": "fixture_dataset_v1",
        "samples": [
            {
                "id": "sample_alpha",
                "source_digest": digest_object(_FIXTURE_SOURCE),
                "signals_digest": digest_object(signals),
                "annotation_digest": digest_object(annotation),
                "html_digest": sha256_hex(_FIXTURE_HTML),
            }
        ],
    }


# ---------------------------------------------------------------------------
# Tolerance contracts
# ---------------------------------------------------------------------------

TOLERANCE_CATEGORIES: dict[str, dict[str, Any]] = {
    "deterministic": {
        "description": "Byte-identical deterministic outputs identified by canonical digests.",
        "units": ("digest",),
        "comparisons": ("exact",),
        "required_fields": ("category", "unit", "comparison", "limit"),
        "mechanism": (
            "Record digest_object(canonical_json(output)) and require exact equality; "
            "limit is the maximum number of differing records and must be zero."
        ),
    },
    "stochastic": {
        "description": "Sampled results that must carry an explicit seed and minimum sample size.",
        "units": ("proportion", "rate"),
        "comparisons": ("abs_diff_lte", "rel_diff_lte"),
        "required_fields": (
            "category",
            "unit",
            "comparison",
            "limit",
            "seed",
            "min_samples",
        ),
        "mechanism": (
            "Record seed, minimum sample count and the observed proportion/rate; "
            "compare the difference against the declared numeric limit."
        ),
    },
    "model_quality": {
        "description": "Evaluator-scored quality metrics compared against a reference score.",
        "units": ("score", "points", "accuracy"),
        "comparisons": ("abs_diff_lte", "rel_diff_lte", "gte", "lte"),
        "required_fields": ("category", "unit", "comparison", "limit", "metric"),
        "mechanism": (
            "Record metric name, evaluator contract, reference score and observed score; "
            "compare delta or absolute threshold against the declared limit."
        ),
    },
    "performance": {
        "description": "Resource measurements recorded with host, sample count and explicit unit.",
        "units": ("ms", "seconds", "bytes", "MiB", "records_per_second"),
        "comparisons": ("abs_diff_lte", "rel_diff_lte", "gte", "lte"),
        "required_fields": ("category", "unit", "comparison", "limit", "samples"),
        "mechanism": (
            "Record host, sample count and measured value with unit; compare relative "
            "or absolute difference against the declared limit."
        ),
    },
}

DEFAULT_TOLERANCES: dict[str, dict[str, Any]] = {
    "deterministic": {
        "category": "deterministic",
        "unit": "digest",
        "comparison": "exact",
        "limit": 0,
    },
    "stochastic": {
        "category": "stochastic",
        "unit": "proportion",
        "comparison": "abs_diff_lte",
        "limit": 0.05,
        "seed": 0,
        "min_samples": 100,
    },
    "model_quality": {
        "category": "model_quality",
        "unit": "points",
        "comparison": "abs_diff_lte",
        "limit": 1.0,
        "metric": "design_points",
    },
    "performance": {
        "category": "performance",
        "unit": "ms",
        "comparison": "rel_diff_lte",
        "limit": 0.25,
        "samples": 5,
    },
}


def tolerance_categories() -> dict[str, dict[str, Any]]:
    """Return a JSON-serializable copy of the tolerance category metadata."""
    result: dict[str, dict[str, Any]] = {}
    for name, spec in TOLERANCE_CATEGORIES.items():
        copied = dict(spec)
        for key in ("units", "comparisons", "required_fields"):
            copied[key] = list(copied[key])
        result[name] = copied
    return result


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_tolerance_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a tolerance specification and return its canonical copy."""
    if not isinstance(spec, Mapping):
        raise ValidationError("tolerance spec must be an object")
    category = spec.get("category")
    if category not in TOLERANCE_CATEGORIES:
        raise ValidationError(f"unknown tolerance category: {category!r}")
    meta = TOLERANCE_CATEGORIES[category]
    for field_name in meta["required_fields"]:
        if field_name not in spec:
            raise ValidationError(f"tolerance {category} missing field {field_name!r}")
    unit = spec.get("unit")
    if unit not in meta["units"]:
        raise ValidationError(f"unsupported unit {unit!r} for {category}")
    comparison = spec.get("comparison")
    if comparison not in meta["comparisons"]:
        raise ValidationError(f"unsupported comparison {comparison!r} for {category}")
    limit = spec.get("limit")
    if not _is_number(limit) or not math.isfinite(float(limit)):
        raise ValidationError("tolerance limit must be a finite number")
    if category == "deterministic" and (comparison != "exact" or limit != 0 or unit != "digest"):
        raise ValidationError("deterministic tolerance requires exact digest limit 0")
    if category == "stochastic":
        seed = spec.get("seed")
        min_samples = spec.get("min_samples")
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ValidationError("stochastic tolerance requires integer seed")
        if not isinstance(min_samples, int) or isinstance(min_samples, bool) or min_samples < 1:
            raise ValidationError("stochastic tolerance requires min_samples >= 1")
        if limit < 0:
            raise ValidationError("stochastic tolerance limit must be non-negative")
    if category == "model_quality":
        metric = spec.get("metric")
        if not isinstance(metric, str) or not metric:
            raise ValidationError("model_quality tolerance requires metric name")
        if comparison in {"abs_diff_lte", "rel_diff_lte"} and limit < 0:
            raise ValidationError("model_quality delta limit must be non-negative")
    if category == "performance":
        samples = spec.get("samples")
        if not isinstance(samples, int) or isinstance(samples, bool) or samples < 1:
            raise ValidationError("performance tolerance requires samples >= 1")
        if comparison in {"abs_diff_lte", "rel_diff_lte"} and limit < 0:
            raise ValidationError("performance delta limit must be non-negative")
    return dict(spec)


def _numeric_value(value: Any, what: str) -> float:
    if not _is_number(value) or not math.isfinite(float(value)):
        raise ValidationError(f"{what} must be a finite number")
    return float(value)


def evaluate_tolerance(
    spec: Mapping[str, Any],
    reference: Any,
    observed: Any,
) -> dict[str, Any]:
    """Evaluate an observation against a data-defined tolerance specification."""
    validated = validate_tolerance_spec(spec)
    category = validated["category"]
    unit = validated["unit"]
    comparison = validated["comparison"]
    limit = validated["limit"]
    result: dict[str, Any] = {
        "category": category,
        "unit": unit,
        "comparison": comparison,
        "limit": limit,
        "reference": reference,
        "observed": observed,
        "delta": None,
        "passed": False,
        "reason": "",
    }
    if category == "deterministic":
        if not isinstance(reference, str) or not DIGEST_RE.match(reference):
            raise ValidationError("deterministic reference must be a sha256 digest")
        if not isinstance(observed, str) or not DIGEST_RE.match(observed):
            raise ValidationError("deterministic observation must be a sha256 digest")
        passed = reference == observed
        result["passed"] = passed
        result["reason"] = "digest match" if passed else "digest mismatch"
        return result

    reference_num: float | None
    if comparison in {"gte", "lte"}:
        if reference is not None:
            reference_num = _numeric_value(reference, "reference")
        else:
            reference_num = None
    else:
        if reference is None:
            raise ValidationError(f"{comparison} requires a reference value")
        reference_num = _numeric_value(reference, "reference")
    observed_num = _numeric_value(observed, "observed")

    if unit in {"proportion", "rate", "accuracy"} and not 0.0 <= observed_num <= 1.0:
        raise ValidationError(f"observed {unit} must be within [0, 1]")
    if (
        reference_num is not None
        and unit in {"proportion", "rate", "accuracy"}
        and not 0.0 <= reference_num <= 1.0
    ):
        raise ValidationError(f"reference {unit} must be within [0, 1]")
    if unit in {"ms", "seconds", "bytes", "MiB", "records_per_second"} and (
        observed_num < 0 or (reference_num is not None and reference_num < 0)
    ):
        raise ValidationError(f"{unit} measurement must be non-negative")

    if reference_num is not None:
        result["delta"] = observed_num - reference_num
    if comparison == "abs_diff_lte":
        assert reference_num is not None
        passed = abs(observed_num - reference_num) <= limit
        reason = f"|delta|={abs(observed_num - reference_num):.6g} <= {limit}"
    elif comparison == "rel_diff_lte":
        assert reference_num is not None
        if reference_num == 0:
            passed = observed_num == 0
            reason = f"zero reference requires zero observed ({observed_num})"
        else:
            rel = abs(observed_num - reference_num) / abs(reference_num)
            passed = rel <= limit
            reason = f"relative delta={rel:.6g} <= {limit}"
    elif comparison == "gte":
        passed = observed_num >= limit
        reason = f"observed={observed_num} >= {limit}"
    else:  # lte
        passed = observed_num <= limit
        reason = f"observed={observed_num} <= {limit}"
    result["passed"] = bool(passed)
    result["reason"] = reason
    return result


# ---------------------------------------------------------------------------
# Migration-scope path registry and deterministic probes
# ---------------------------------------------------------------------------


@dataclass
class _PathContext:
    store: Store
    principal: str
    inputs: list[dict[str, str]] = field(default_factory=list)
    outputs: list[dict[str, str]] = field(default_factory=list)
    records: list[dict[str, str]] = field(default_factory=list)
    blobs: list[str] = field(default_factory=list)
    events: list[dict[str, str]] = field(default_factory=list)
    objects: dict[str, str] = field(default_factory=dict)

    def input_digest(self, name: str, obj: Any) -> str:
        digest = digest_object(obj)
        self.inputs.append({"name": name, "digest": digest})
        self.objects[digest] = canonical_json(obj)
        return digest

    def output_digest(self, name: str, obj: Any) -> str:
        digest = digest_object(obj)
        self.outputs.append({"name": name, "digest": digest})
        self.objects[digest] = canonical_json(obj)
        return digest

    def record(self, kind: str, rid: str, data: dict[str, Any]) -> str:
        self.store.put_record(self.principal, kind, rid, data)
        digest = digest_object(data)
        self.records.append({"kind": kind, "id": rid, "digest": digest})
        return digest

    def blob(self, data: bytes | str) -> str:
        digest = self.store.put_blob(self.principal, data)
        self.blobs.append(digest)
        return digest

    def event(self, event_type: str, data: dict[str, Any]) -> None:
        self.store.append_event(self.principal, event_type, data)
        self.events.append({"type": event_type, "data_digest": digest_object(data)})


def _path_collect(ctx: _PathContext) -> None:
    source_digest = ctx.input_digest("source", _FIXTURE_SOURCE)
    html_digest = ctx.input_digest("raw_html", _FIXTURE_HTML)
    ctx.record(
        "sources",
        "fixture_source",
        {**_FIXTURE_SOURCE, "source_digest": source_digest},
    )
    blob_digest = ctx.blob(_FIXTURE_HTML)
    ctx.event(
        "source_collected",
        {"source_id": "fixture_source", "raw_html_digest": html_digest},
    )
    ctx.output_digest(
        "collected",
        {"source_digest": source_digest, "raw_html_blob": blob_digest},
    )


def _path_render(ctx: _PathContext) -> None:
    html_digest = ctx.input_digest("raw_html", _FIXTURE_HTML)
    plan = {
        "schema_version": SCHEMA_VERSION,
        "stage": "render",
        "mode": "static_plan",
        "html_digest": html_digest,
        "viewport": {"width": 1280, "height": 720},
        "browser": False,
    }
    ctx.record("job_manifests", "fixture_render_plan", plan)
    ctx.event("render_planned", {"html_digest": html_digest})
    ctx.output_digest("render_plan", plan)


def _path_signals(ctx: _PathContext) -> None:
    html_digest = ctx.input_digest("raw_html", _FIXTURE_HTML)
    signals = {**_fixture_signals(), "html_digest": html_digest}
    ctx.record("signals", "fixture_signals", signals)
    ctx.event("signals_extracted", {"signals_digest": digest_object(signals)})
    ctx.output_digest("signals", signals)


def _path_annotate(ctx: _PathContext) -> None:
    signals = _fixture_signals()
    ctx.input_digest("signals", signals)
    rubric_digest = ctx.input_digest("rubric", _FIXTURE_RUBRIC)
    annotation = {
        **_fixture_annotation(signals),
        "rubric_digest": rubric_digest,
    }
    ctx.record("annotations", "fixture_annotation", annotation)
    ctx.event("annotated", {"points": annotation["points"]})
    ctx.output_digest("annotation", annotation)


def _path_build(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    sample = dataset["samples"][0]
    ctx.input_digest("source", _FIXTURE_SOURCE)
    ctx.input_digest("signals", _fixture_signals())
    ctx.input_digest("annotation", _fixture_annotation(_fixture_signals()))
    ctx.record("datasets", "fixture_dataset_v1", dataset)
    ctx.event(
        "dataset_built",
        {"dataset_digest": digest_object(dataset), "sample_id": sample["id"]},
    )
    ctx.output_digest("dataset", dataset)


def _path_curated(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    ctx.input_digest("rubric", _FIXTURE_RUBRIC)
    annotation = _fixture_annotation(_fixture_signals())
    selected = annotation["points"] >= _FIXTURE_RUBRIC["min_points"]
    export = {
        "schema_version": SCHEMA_VERSION,
        "dataset_digest": dataset_digest,
        "selected": selected,
        "count": 1 if selected else 0,
        "format": "jsonl",
    }
    ctx.record("artifacts", "curated_export", export)
    ctx.event("curated_exported", {"selected": selected})
    ctx.output_digest("curated_export", export)


def _path_bench(ctx: _PathContext) -> None:
    signals = _fixture_signals()
    annotation = _fixture_annotation(signals)
    suite = {
        "schema_version": SCHEMA_VERSION,
        "suite_id": "fixture_design_suite",
        "metric": "design_points",
        "cases": 1,
    }
    suite_digest = ctx.input_digest("suite", suite)
    ctx.input_digest("signals", signals)
    evaluation = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": "fixture_bench_eval",
        "suite_digest": suite_digest,
        "observed_points": annotation["points"],
        "unit": "points",
        "evaluator": "deterministic_fixture_v1",
    }
    ctx.record("benchmarks", "fixture_design_suite", suite)
    ctx.record("evaluations", "fixture_bench_eval", evaluation)
    ctx.event("benchmarked", {"evaluation_digest": digest_object(evaluation)})
    ctx.output_digest("evaluation", evaluation)


def _path_slop_bench(ctx: _PathContext) -> None:
    html_digest = ctx.input_digest("raw_html", _FIXTURE_HTML)
    features = _html_features(_FIXTURE_HTML)
    evaluation = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": "fixture_slop_eval",
        "html_digest": html_digest,
        "slop_index": _fixture_slop_index(features),
        "unit": "index",
        "evaluator": "deterministic_slop_v1",
    }
    ctx.record("evaluations", "fixture_slop_eval", evaluation)
    ctx.event("slop_evaluated", {"slop_index": evaluation["slop_index"]})
    ctx.output_digest("slop_evaluation", evaluation)


def _path_pilot(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    ctx.input_digest("holdout", {"ids": ["holdout_alpha"]})
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "pilot_id": "fixture_pilot_v1",
        "dataset_digest": dataset_digest,
        "blinded": True,
        "rater_packets": 0,
        "frozen": True,
    }
    ctx.record("artifacts", "fixture_pilot_manifest", manifest)
    ctx.event("pilot_frozen", {"manifest_digest": digest_object(manifest)})
    ctx.output_digest("pilot_manifest", manifest)


def _path_train(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    row = {
        "schema_version": SCHEMA_VERSION,
        "dataset_digest": dataset_digest,
        "modality": "html",
        "split": "train",
        "sample_id": "sample_alpha",
    }
    row_blob = ctx.blob(canonical_json(row) + "\n")
    plan = {
        "schema_version": SCHEMA_VERSION,
        "platform": "local-export-plan",
        "dataset_digest": dataset_digest,
        "export_blob_digest": row_blob,
        "rows": 1,
    }
    ctx.record("artifacts", "fixture_training_export_plan", plan)
    ctx.event("training_export_planned", {"export_blob_digest": row_blob})
    ctx.output_digest("training_export_plan", plan)


def _path_readiness(ctx: _PathContext) -> None:
    annotation = _fixture_annotation(_fixture_signals())
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    evaluation = {"points": annotation["points"], "unit": "points"}
    evaluation_digest = ctx.input_digest("evaluation", evaluation)
    blockers = []
    if annotation["points"] < _FIXTURE_RUBRIC["min_points"]:
        blockers.append("quality_below_threshold")
    decision = {
        "schema_version": SCHEMA_VERSION,
        "decision_id": "fixture_readiness",
        "ready": not blockers,
        "blockers": blockers,
        "dataset_digest": dataset_digest,
        "evaluation_digest": evaluation_digest,
    }
    ctx.record("decisions", "fixture_readiness", decision)
    ctx.event("readiness_checked", {"ready": decision["ready"]})
    ctx.output_digest("readiness_decision", decision)


def _path_release(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    ctx.record("datasets", "fixture_dataset_v1", dataset)
    ctx.event("dataset_registered", {"dataset_digest": dataset_digest})
    verified = ctx.store.verify_ledger(ctx.principal)
    release = {
        "schema_version": SCHEMA_VERSION,
        "release_id": "fixture_release_v1",
        "dataset_digest": dataset_digest,
        "ledger_verified": verified,
        "ledger_events": len(ctx.store.read_events(ctx.principal)),
        "weights": None,
    }
    ctx.record("releases", "fixture_release_v1", release)
    ctx.event("release_verified", {"release_digest": digest_object(release)})
    ctx.output_digest("release", release)


def _path_pipeline(ctx: _PathContext) -> None:
    dataset = _fixture_dataset()
    dataset_digest = ctx.input_digest("dataset", dataset)
    state = {
        "schema_version": SCHEMA_VERSION,
        "pipeline_id": "fixture_pipeline",
        "stages": [
            {"stage": "signals", "status": "completed"},
            {"stage": "annotate", "status": "completed"},
            {"stage": "build", "status": "completed"},
        ],
        "dataset_digest": dataset_digest,
        "resumed": False,
    }
    ctx.record("runs", "fixture_pipeline_run", state)
    ctx.event("pipeline_completed", {"dataset_digest": dataset_digest})
    ctx.output_digest("pipeline_state", state)


def _path_ledger(ctx: _PathContext) -> None:
    payload = {"check": "fixture_ledger", "events": ["source_collected", "dataset_built"]}
    payload_digest = ctx.input_digest("ledger_fixture", payload)
    ctx.event("source_collected", {"fixture_digest": payload_digest})
    ctx.event("dataset_built", {"fixture_digest": payload_digest})
    verified = ctx.store.verify_ledger(ctx.principal)
    summary = {
        "schema_version": SCHEMA_VERSION,
        "verified": verified,
        "events": len(ctx.store.read_events(ctx.principal)),
        "fixture_digest": payload_digest,
    }
    ctx.record("artifacts", "fixture_ledger_summary", summary)
    ctx.event("ledger_verified", {"verified": verified})
    ctx.output_digest("ledger_summary", summary)


def _path_supervision(ctx: _PathContext) -> None:
    annotation = _fixture_annotation(_fixture_signals())
    annotation_digest = ctx.input_digest("annotation", annotation)
    export = {
        "schema_version": SCHEMA_VERSION,
        "export_id": "fixture_supervision_export",
        "annotation_digest": annotation_digest,
        "rows": 1,
    }
    blob_digest = ctx.blob(canonical_json(export))
    round_trip = ctx.store.get_blob(ctx.principal, blob_digest) == canonical_json(export).encode()
    ctx.record(
        "artifacts",
        "fixture_supervision_export",
        {**export, "verified": round_trip},
    )
    ctx.event(
        "supervision_exported",
        {"export_digest": digest_object(export), "blob_digest": blob_digest},
    )
    ctx.output_digest(
        "supervision_export",
        {**export, "blob_digest": blob_digest, "verified": round_trip},
    )


@dataclass(frozen=True)
class MigrationPath:
    path: str
    stage: str
    module: str
    commands: tuple[str, ...]
    stages: tuple[str, ...]
    limitations: tuple[str, ...]
    handler: Callable[[_PathContext], None]


MIGRATION_PATHS: tuple[MigrationPath, ...] = (
    MigrationPath(
        path="collect.acquire",
        stage="acquisition",
        module="collect",
        commands=("uv run ildivino collect sources --json", "uv run ildivino collect --help"),
        stages=("acquire source fixture", "store raw HTML blob"),
        limitations=("No network fetch; the source and HTML are local static fixtures.",),
        handler=_path_collect,
    ),
    MigrationPath(
        path="render.plan",
        stage="acquisition",
        module="render",
        commands=("uv run ildivino render --help",),
        stages=("plan deterministic viewport", "record job manifest without browser"),
        limitations=(
            "No browser rendering on this host; only the static render plan is recorded.",
        ),
        handler=_path_render,
    ),
    MigrationPath(
        path="signals.extract",
        stage="curation",
        module="signals",
        commands=("uv run ildivino signals --help",),
        stages=("parse local HTML fixture", "record structural signals"),
        limitations=("Fixture signals use only local deterministic structural features.",),
        handler=_path_signals,
    ),
    MigrationPath(
        path="annotate.score",
        stage="curation",
        module="annotate",
        commands=("uv run ildivino annotate --help",),
        stages=("apply local rubric fixture", "record annotation points"),
        limitations=("No judge model or network call; deterministic rubric fixture only.",),
        handler=_path_annotate,
    ),
    MigrationPath(
        path="build.assemble",
        stage="build",
        module="build",
        commands=("uv run ildivino build --help",),
        stages=("compose source, signals and annotation", "record dataset record"),
        limitations=(
            "Bounded single-sample fixture instead of the 6,035-sample reference dataset.",
        ),
        handler=_path_build,
    ),
    MigrationPath(
        path="curated.export",
        stage="build",
        module="curated",
        commands=("uv run ildivino curated select --help", "uv run ildivino curated verify --help"),
        stages=("select fixture above rubric threshold", "record curated export manifest"),
        limitations=("Selection is deterministic on the fixture; no full-corpus export is run.",),
        handler=_path_curated,
    ),
    MigrationPath(
        path="bench.evaluate",
        stage="evaluation",
        module="bench",
        commands=("uv run ildivino bench --help",),
        stages=("evaluate fixture against design suite", "record benchmark and evaluation"),
        limitations=("No model inference; scoring is deterministic fixture output.",),
        handler=_path_bench,
    ),
    MigrationPath(
        path="slop_bench.evaluate",
        stage="evaluation",
        module="slop_bench",
        commands=("uv run ildivino slop-bench --help",),
        stages=("extract local structural features", "record deterministic slop index"),
        limitations=("No detector model or human calibration; structural index only.",),
        handler=_path_slop_bench,
    ),
    MigrationPath(
        path="pilot.freeze",
        stage="evaluation",
        module="pilot",
        commands=("uv run ildivino pilot check --help", "uv run ildivino pilot freeze --help"),
        stages=("freeze fixture pilot manifest", "record blinded state"),
        limitations=("No rater packets or human pilot run; manifest shape only.",),
        handler=_path_pilot,
    ),
    MigrationPath(
        path="train.export",
        stage="training",
        module="train",
        commands=("uv run ildivino train --help",),
        stages=("serialize deterministic JSONL row blob", "record training export plan"),
        limitations=("No model training, GPU use or Colab execution on this host.",),
        handler=_path_train,
    ),
    MigrationPath(
        path="readiness.gate",
        stage="readiness",
        module="readiness",
        commands=("uv run ildivino readiness --help",),
        stages=("evaluate fixture quality gate", "record readiness decision"),
        limitations=("Gate decision covers fixture blockers only, not full release evidence.",),
        handler=_path_readiness,
    ),
    MigrationPath(
        path="release.verify",
        stage="release",
        module="release",
        commands=(
            "uv run ildivino release verify --help",
            "uv run ildivino release extract --help",
        ),
        stages=("verify ledger chain", "record release manifest without weights"),
        limitations=("No weights, model card or external verification; manifest-only fixture.",),
        handler=_path_release,
    ),
    MigrationPath(
        path="pipeline.orchestrate",
        stage="orchestration",
        module="pipeline",
        commands=("uv run ildivino pipeline complete --help",),
        stages=("compose deterministic stage state", "record pipeline run"),
        limitations=("No full research-complete pipeline run; bounded fixture state only.",),
        handler=_path_pipeline,
    ),
    MigrationPath(
        path="ledger.verify",
        stage="provenance",
        module="ledger",
        commands=("uv run ildivino ledger verify",),
        stages=("append deterministic events", "verify hash-chain ledger"),
        limitations=("Ledger verification covers fixture events only.",),
        handler=_path_ledger,
    ),
    MigrationPath(
        path="supervision_exports.verify",
        stage="export",
        module="supervision_exports",
        commands=("uv run ildivino supervision-exports verify --help",),
        stages=("serialize supervision artifact blob", "verify blob round-trip"),
        limitations=("Single-row deterministic export; no training supervision campaign is run.",),
        handler=_path_supervision,
    ),
)

MIGRATION_SCOPE_PATHS: tuple[str, ...] = tuple(p.path for p in MIGRATION_PATHS)
_PATH_BY_ID: dict[str, MigrationPath] = {p.path: p for p in MIGRATION_PATHS}


def _run_migration_path(path_id: str, *, principal: str = DEFAULT_PRINCIPAL) -> dict[str, Any]:
    path = _PATH_BY_ID[path_id]
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "store")
        ctx = _PathContext(store=store, principal=principal)
        path.handler(ctx)
        structural = {
            "path": path.path,
            "inputs": sorted(ctx.inputs, key=lambda item: (item["name"], item["digest"])),
            "outputs": sorted(ctx.outputs, key=lambda item: (item["name"], item["digest"])),
            "records": sorted(
                ctx.records, key=lambda item: (item["kind"], item["id"], item["digest"])
            ),
            "blobs": sorted(set(ctx.blobs)),
            "events": sorted(ctx.events, key=lambda item: (item["type"], item["data_digest"])),
        }
        observation = {
            **structural,
            "observation_digest": digest_object(structural),
        }
    return observation


def _run_migration_path_with_blobs(
    path_id: str, *, principal: str = DEFAULT_PRINCIPAL
) -> tuple[dict[str, Any], dict[str, str]]:
    path = _PATH_BY_ID[path_id]
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "store")
        ctx = _PathContext(store=store, principal=principal)
        path.handler(ctx)
        structural = {
            "path": path.path,
            "inputs": sorted(ctx.inputs, key=lambda item: (item["name"], item["digest"])),
            "outputs": sorted(ctx.outputs, key=lambda item: (item["name"], item["digest"])),
            "records": sorted(
                ctx.records, key=lambda item: (item["kind"], item["id"], item["digest"])
            ),
            "blobs": sorted(set(ctx.blobs)),
            "events": sorted(ctx.events, key=lambda item: (item["type"], item["data_digest"])),
        }
        observation = {**structural, "observation_digest": digest_object(structural)}
        objects = dict(ctx.objects)
    return observation, objects


# ---------------------------------------------------------------------------
# Manifest capture and immutability
# ---------------------------------------------------------------------------


def build_baseline_manifest() -> dict[str, Any]:
    """Build the deterministic baseline manifest without writing to a store."""
    workflows = []
    for path in MIGRATION_PATHS:
        observation = _run_migration_path(path.path)
        workflows.append(
            {
                "path": path.path,
                "stage": path.stage,
                "module": path.module,
                "commands": list(path.commands),
                "stages": list(path.stages),
                "inputs": observation["inputs"],
                "outputs": observation["outputs"],
                "records": observation["records"],
                "events": observation["events"],
                "observation_digest": observation["observation_digest"],
                "limitations": list(path.limitations),
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "baseline_id": BASELINE_ID,
        "principal": DEFAULT_PRINCIPAL,
        "reference": {
            "revision": REFERENCE_REVISION,
            "dataset": REFERENCE_DATASET,
            "captured_at": REFERENCE_CAPTURED_AT,
        },
        "migration_scope": list(MIGRATION_SCOPE_PATHS),
        "workflows": workflows,
        "tolerance_categories": tolerance_categories(),
        "tolerances": {name: dict(spec) for name, spec in DEFAULT_TOLERANCES.items()},
        "failure_semantics": {
            "timeout": "stop at the deterministic timeout checkpoint and preserve prior records/blobs",
            "cancelled": "stop on cancellation checkpoint and preserve prior records/blobs",
            "interrupted": "stop on interruption checkpoint and preserve prior records/blobs",
            "incomplete_metering": (
                "mark run unaccepted when required measurements are missing while preserving "
                "committed artifacts"
            ),
            "preservation": (
                "records and blobs written before failure remain immutable in Store; a failure "
                "event and run outcome are recorded; no completion is recorded without all "
                "required measurements"
            ),
        },
        "limitations": [
            "Deterministic local fixtures only; no browser rendering, network fetches, model training or benchmarks on this host.",
            "Reference dataset ds_webui_20261229_14 is cited as provenance but not read or downloaded here.",
            "Performance, stochastic and model-quality tolerances are recorded as data; measurements requiring authorised hosts remain unmeasured.",
            "Structural checks, resource measurements and principal-specific scientific outcomes are recorded separately.",
            "The existing implementation remains the behavioural comparator until H27 migration is accepted.",
        ],
    }


def capture_baseline(
    store: Store,
    *,
    principal: str = DEFAULT_PRINCIPAL,
) -> dict[str, Any]:
    """Capture the immutable baseline manifest and its reference blobs."""
    manifest = build_baseline_manifest()
    for path in MIGRATION_PATHS:
        observation, objects = _run_migration_path_with_blobs(path.path, principal=principal)
        assert observation["observation_digest"] == next(
            w["observation_digest"] for w in manifest["workflows"] if w["path"] == path.path
        )
        for digest, text in objects.items():
            stored_digest = store.put_blob(principal, text)
            if stored_digest != digest:
                raise ValidationError(f"reference blob digest mismatch for {digest}")
    return store.put_record(principal, BASELINE_KIND, BASELINE_ID, manifest)


# ---------------------------------------------------------------------------
# Failure probes: interruption, timeout, cancellation, incomplete metering
# ---------------------------------------------------------------------------


class ProbeAbort(Exception):
    """Deterministic abort raised at a probe checkpoint."""

    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


@dataclass(frozen=True)
class ProbeHooks:
    timeout_after_steps: int | None = None
    cancel_after_steps: int | None = None
    interrupt_after_steps: int | None = None
    required_measurements: tuple[str, ...] = ("steps", "bytes_written")


class ProbeMeter:
    """Record explicit measurements with units for probe metering."""

    def __init__(self) -> None:
        self.measurements: dict[str, dict[str, Any]] = {}

    def record(self, name: str, value: Any, unit: str) -> None:
        if not isinstance(name, str) or not name:
            raise ValidationError("measurement name must be non-empty")
        if not isinstance(unit, str) or not unit:
            raise ValidationError("measurement unit must be non-empty")
        if not _is_number(value):
            raise ValidationError("measurement value must be numeric")
        if name in self.measurements:
            raise ValidationError(f"duplicate measurement {name!r}")
        self.measurements[name] = {"value": value, "unit": unit}

    def snapshot(self, required: Iterable[str]) -> dict[str, Any]:
        required_tuple = tuple(required)
        missing = [name for name in required_tuple if name not in self.measurements]
        return {
            "complete": not missing,
            "required": list(required_tuple),
            "missing": missing,
            "measurements": {name: dict(item) for name, item in self.measurements.items()},
        }


class ProbeContext:
    def __init__(
        self,
        store: Store,
        principal: str,
        probe_id: str,
        hooks: ProbeHooks,
        meter: ProbeMeter,
    ) -> None:
        self.store = store
        self.principal = principal
        self.probe_id = probe_id
        self.hooks = hooks
        self.meter = meter
        self.steps = 0
        self.preserved_records: list[dict[str, str]] = []
        self.preserved_blobs: list[str] = []

    def checkpoint(self) -> None:
        self.steps += 1
        if self.hooks.timeout_after_steps == self.steps:
            raise ProbeAbort("timeout")
        if self.hooks.cancel_after_steps == self.steps:
            raise ProbeAbort("cancelled")
        if self.hooks.interrupt_after_steps == self.steps:
            raise ProbeAbort("interrupted")

    def record(self, kind: str, rid: str, data: dict[str, Any]) -> str:
        self.store.put_record(self.principal, kind, rid, data)
        digest = digest_object(data)
        self.preserved_records.append({"kind": kind, "id": rid, "digest": digest})
        return digest

    def blob(self, data: bytes | str) -> str:
        digest = self.store.put_blob(self.principal, data)
        self.preserved_blobs.append(digest)
        return digest


def _standard_probe_action(ctx: ProbeContext) -> dict[str, Any]:
    """Deterministic task with a pre-failure artifact and a completion marker."""
    ctx.meter.record("steps", 1, "count")
    payload = canonical_json(
        {"probe_id": ctx.probe_id, "stage": "artifact", "unit": "bytes"}
    ).encode("utf-8")
    ctx.checkpoint()  # step 1
    artifact = {"probe_id": ctx.probe_id, "stage": "artifact", "payload": "deterministic"}
    artifact_digest = ctx.record("artifacts", f"{ctx.probe_id}.artifact", artifact)
    blob_digest = ctx.blob(payload)
    ctx.checkpoint()  # step 2: timeout/cancel/interrupt hooks fire here
    ctx.meter.record("bytes_written", len(payload), "bytes")
    ctx.record("runs", f"{ctx.probe_id}.action_completed", {"completed": True})
    ctx.checkpoint()  # step 3
    return {"artifact_digest": artifact_digest, "blob_digest": blob_digest}


def run_probe(
    probe_id: str,
    action: Callable[[ProbeContext], dict[str, Any]],
    *,
    store: Store,
    principal: str = DEFAULT_PRINCIPAL,
    hooks: ProbeHooks | None = None,
    meter: ProbeMeter | None = None,
) -> dict[str, Any]:
    """Run one deterministic probe and record its outcome with failure preservation."""
    hooks = hooks or ProbeHooks()
    meter = meter or ProbeMeter()
    ctx = ProbeContext(store, principal, probe_id, hooks, meter)
    status: str
    error: str | None = None
    result_digest: str | None = None
    try:
        result = action(ctx)
        result_digest = digest_object(result)
        metering = meter.snapshot(hooks.required_measurements)
        if metering["complete"]:
            status = "completed"
        else:
            status = "incomplete_metering"
            error = "missing required measurements: " + ",".join(metering["missing"])
    except ProbeAbort as exc:
        status = exc.status
        error = exc.status
        metering = meter.snapshot(hooks.required_measurements)
    except Exception as exc:  # noqa: BLE001 - record unexpected probe failures
        status = "failed"
        error = f"{type(exc).__name__}: {exc}"
        metering = meter.snapshot(hooks.required_measurements)
    completed = status == "completed"
    accepted = completed and metering["complete"]
    outcome = {
        "probe_id": probe_id,
        "status": status,
        "completed": completed,
        "accepted": accepted,
        "steps_completed": ctx.steps,
        "preserved_records": ctx.preserved_records,
        "preserved_blobs": ctx.preserved_blobs,
        "metering": metering,
        "error": error,
        "result_digest": result_digest,
    }
    outcome_digest = digest_object(outcome)
    rid = f"{probe_id}.outcome.{outcome_digest.split(':', 1)[1][:12]}"
    store.put_record(principal, RUN_KIND, rid, {**outcome, "outcome_digest": outcome_digest})
    store.append_event(
        principal,
        f"probe_{status}",
        {
            "probe_id": probe_id,
            "preserved_records": ctx.preserved_records,
            "preserved_blobs": ctx.preserved_blobs,
            "metering_complete": metering["complete"],
        },
    )
    preserved_ok = all(
        store.has_record(principal, item["kind"], item["id"])
        and digest_object(store.get_record(principal, item["kind"], item["id"])) == item["digest"]
        for item in ctx.preserved_records
    ) and all(store.has_blob(principal, digest) for digest in ctx.preserved_blobs)
    return {
        **outcome,
        "outcome_digest": outcome_digest,
        "outcome_record_id": rid,
        "preserved_ok": preserved_ok,
    }


def run_failure_probes(
    store: Store,
    *,
    principal: str = DEFAULT_PRINCIPAL,
) -> dict[str, dict[str, Any]]:
    """Run the four deterministic failure/partial-semantics probes."""
    scenarios = {
        "timeout": ProbeHooks(timeout_after_steps=2),
        "cancelled": ProbeHooks(cancel_after_steps=2),
        "interrupted": ProbeHooks(interrupt_after_steps=2),
        "incomplete_metering": ProbeHooks(
            required_measurements=("steps", "bytes_written", "peak_memory_bytes")
        ),
    }
    results: dict[str, dict[str, Any]] = {}
    for name, hooks in scenarios.items():
        probe_id = f"probe_{name}"
        results[name] = run_probe(
            probe_id,
            _standard_probe_action,
            store=store,
            principal=principal,
            hooks=hooks,
        )
    return results


def run_subprocess_probe(
    probe_id: str,
    command: Sequence[str],
    *,
    timeout_s: float,
    store: Store | None = None,
    principal: str = DEFAULT_PRINCIPAL,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Run a bounded subprocess probe to exercise real timeout/cancellation."""
    if timeout_s <= 0:
        raise ValidationError("timeout_s must be positive")
    started = time.perf_counter()
    proc = subprocess.Popen(
        list(command),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    status = "failed"
    try:
        while proc.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                status = "cancelled"
                proc.terminate()
                break
            if time.perf_counter() - started >= timeout_s:
                status = "timeout"
                proc.terminate()
                break
            time.sleep(0.005)
        if status != "failed" and proc.poll() is None:
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=1.0)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=1.0)
        stdout, stderr = proc.communicate()
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 3)
    if status == "failed" and proc.returncode == 0:
        status = "completed"
    result = {
        "probe_id": probe_id,
        "status": status,
        "completed": status == "completed",
        "accepted": status == "completed",
        "returncode": proc.returncode,
        "elapsed_ms": elapsed_ms,
        "stdout": stdout,
        "stderr": stderr,
    }
    if store is not None:
        digest = digest_object(
            {"probe_id": probe_id, "status": status, "returncode": proc.returncode}
        )
        rid = f"{probe_id}.subprocess.{digest.split(':', 1)[1][:12]}"
        store.put_record(
            principal,
            RUN_KIND,
            rid,
            {
                "probe_id": probe_id,
                "status": status,
                "completed": result["completed"],
                "accepted": result["accepted"],
                "returncode": proc.returncode,
            },
        )
        store.append_event(
            principal,
            f"probe_{status}",
            {"probe_id": probe_id, "returncode": proc.returncode},
        )
        result["outcome_record_id"] = rid
    return result


def _verify_failure_semantics(results: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    checks["timeout_status"] = results["timeout"]["status"] == "timeout"
    checks["cancelled_status"] = results["cancelled"]["status"] == "cancelled"
    checks["interrupted_status"] = results["interrupted"]["status"] == "interrupted"
    checks["incomplete_metering_status"] = (
        results["incomplete_metering"]["status"] == "incomplete_metering"
    )
    checks["aborts_not_completed"] = all(
        not results[name]["completed"] and not results[name]["accepted"]
        for name in ("timeout", "cancelled", "interrupted", "incomplete_metering")
    )
    checks["preserved_artifacts"] = all(
        bool(item["preserved_records"]) and bool(item["preserved_blobs"])
        for item in results.values()
    )
    checks["preserved_ok"] = all(bool(item["preserved_ok"]) for item in results.values())
    checks["incomplete_metering_missing"] = (
        "peak_memory_bytes" in results["incomplete_metering"]["metering"]["missing"]
    )
    checks["no_accepted_metric_for_aborts"] = all(
        not results[name]["metering"]["complete"]
        for name in ("timeout", "cancelled", "interrupted")
    )
    return {"checks": checks, "passed": all(checks.values())}


# ---------------------------------------------------------------------------
# Repeatable baseline check
# ---------------------------------------------------------------------------


def baseline_check(
    store: Store,
    *,
    principal: str = DEFAULT_PRINCIPAL,
    record: bool = True,
) -> dict[str, Any]:
    """Run repeatable checks covering every migration-scope execution path."""
    started = time.perf_counter()
    if not store.has_record(principal, BASELINE_KIND, BASELINE_ID):
        capture_baseline(store, principal=principal)
    manifest = store.get_record(principal, BASELINE_KIND, BASELINE_ID)
    manifest_digest = digest_object(manifest)

    manifest_paths = [w["path"] for w in manifest.get("workflows", [])]
    registered_paths = list(MIGRATION_SCOPE_PATHS)
    missing = sorted(set(registered_paths) - set(manifest_paths))
    unexpected = sorted(set(manifest_paths) - set(registered_paths))
    duplicates = sorted({p for p in manifest_paths if manifest_paths.count(p) > 1})
    coverage = {
        "expected": registered_paths,
        "covered": sorted(manifest_paths),
        "missing": missing,
        "unexpected": unexpected,
        "duplicates": duplicates,
        "complete": not missing
        and not unexpected
        and not duplicates
        and set(manifest_paths) == set(_PATH_BY_ID),
    }

    tolerances = manifest.get("tolerances", {})
    tolerance_validation: dict[str, bool] = {}
    for name, spec in tolerances.items():
        try:
            validate_tolerance_spec(spec)
            tolerance_validation[name] = True
        except ValidationError:
            tolerance_validation[name] = False
    tolerances_valid = set(tolerances) == set(TOLERANCE_CATEGORIES) and all(
        tolerance_validation.values()
    )

    workflow_by_path = {w["path"]: w for w in manifest.get("workflows", [])}
    path_reports: dict[str, dict[str, Any]] = {}
    resources: dict[str, Any] = {"paths": {}}
    all_paths_passed = True
    for path_id in registered_paths:
        t0 = time.perf_counter()
        first = _run_migration_path(path_id, principal=principal)
        second = _run_migration_path(path_id, principal=principal)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        resources["paths"][path_id] = {"elapsed_ms": elapsed_ms}
        repeatable = first["observation_digest"] == second["observation_digest"] and canonical_json(
            first
        ) == canonical_json(second)
        reference = workflow_by_path.get(path_id)
        reference_digest = reference["observation_digest"] if reference is not None else None
        tolerance_result = evaluate_tolerance(
            tolerances["deterministic"],
            reference_digest or "sha256:" + "0" * 64,
            first["observation_digest"],
        )
        outputs_match = reference is not None and reference["outputs"] == first["outputs"]
        blobs_present = False
        if reference is not None:
            digests = [
                item["digest"]
                for item in reference.get("inputs", []) + reference.get("outputs", [])
            ]
            blobs_present = all(store.has_blob(principal, digest) for digest in digests)
        path_passed = bool(
            repeatable and tolerance_result["passed"] and outputs_match and blobs_present
        )
        all_paths_passed = all_paths_passed and path_passed
        path_reports[path_id] = {
            "repeatable": repeatable,
            "reference_match": bool(tolerance_result["passed"] and outputs_match),
            "blobs_present": blobs_present,
            "structural_digest": first["observation_digest"],
            "tolerance": tolerance_result,
            "passed": path_passed,
        }

    with tempfile.TemporaryDirectory() as tmp:
        probe_store = Store(Path(tmp) / "probes")
        failure_results = run_failure_probes(probe_store, principal=principal)
        failure_semantics = _verify_failure_semantics(failure_results)
    failures = {
        "results": failure_results,
        "semantics": failure_semantics,
    }

    structural = {
        "baseline_id": BASELINE_ID,
        "manifest_digest": manifest_digest,
        "coverage": coverage,
        "paths": path_reports,
        "tolerances_valid": tolerances_valid,
        "failure_semantics": failure_semantics,
    }
    structural_digest = digest_object(structural)
    passed = bool(
        coverage["complete"]
        and tolerances_valid
        and all_paths_passed
        and failure_semantics["passed"]
    )
    resources["total_elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    resources["distinction"] = (
        "structural checks guarantee deterministic equivalence; resource measurements are "
        "recorded separately; principal-specific scientific outcomes are not evaluated here."
    )
    report: dict[str, Any] = {
        "baseline_id": BASELINE_ID,
        "manifest_digest": manifest_digest,
        "passed": passed,
        "coverage": coverage,
        "paths": path_reports,
        "tolerances": {
            "valid": tolerances_valid,
            "validation": tolerance_validation,
            "categories": list(TOLERANCE_CATEGORIES),
        },
        "failures": failures,
        "structural": structural,
        "structural_digest": structural_digest,
        "resources": resources,
    }
    if record:
        resources_blob = store.put_blob(principal, canonical_json(resources))
        report["resources"]["blob_digest"] = resources_blob
        rid = f"baseline_check.{structural_digest.split(':', 1)[1][:12]}"
        store.put_record(
            principal,
            RUN_KIND,
            rid,
            {
                "run_type": "baseline_check",
                "baseline_id": BASELINE_ID,
                "manifest_digest": manifest_digest,
                "structural_digest": structural_digest,
                "passed": passed,
                "coverage_complete": coverage["complete"],
                "tolerances_valid": tolerances_valid,
                "failure_semantics_passed": failure_semantics["passed"],
                "resources_blob_digest": resources_blob,
            },
        )
        store.append_event(
            principal,
            "baseline_checked",
            {
                "baseline_id": BASELINE_ID,
                "structural_digest": structural_digest,
                "passed": passed,
                "coverage_complete": coverage["complete"],
            },
        )
        report["run_record_id"] = rid
    return report
