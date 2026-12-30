"""Data engineering contracts for the principal-independent harness.

Implements H13 (extraction), H14 (governed data domains and eligibility),
H15 (modulation and curriculum recipes), H16 (quality and contamination),
H35 (synthetic data governance), H36 (threshold calibration) and H37
(dataset contribution).  All persisted state goes through :class:`Store`;
every measurement is deterministic over caller-supplied inputs.
"""

from __future__ import annotations

import json
import math
from html.parser import HTMLParser
from itertools import combinations
from typing import Any

from .core import (
    AccessDenied,
    NotFound,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    sha256_hex,
)

SCHEMA_VERSION = "1.0"

SUPPORTED_MODALITIES = ("html", "text", "image", "structured")
_SEMANTIC_SUBSET_KEY_BUDGET = 2048
TRAINING_FORMATS = (
    "instruction",
    "explanation",
    "critique",
    "comparison",
    "correction",
    "preference",
    "multimodal",
)
DOMAIN_PURPOSES: dict[str, frozenset[str]] = {
    "research": frozenset({"research", "derivation", "publication"}),
    "knowledge": frozenset({"research", "retrieval", "derivation", "publication"}),
    "retrieval": frozenset({"retrieval"}),
    "training": frozenset({"training", "derivation"}),
    "evaluation": frozenset({"evaluation"}),
}
DATA_DOMAINS = frozenset(DOMAIN_PURPOSES)
REQUIRED_GATES: dict[str, tuple[str, ...]] = {
    "research": ("provenance",),
    "derivation": ("provenance", "rights"),
    "retrieval": ("membership", "quality", "provenance"),
    "training": ("membership", "quality", "rights", "contamination", "protection"),
    "evaluation": ("membership", "quality", "contamination", "independence"),
    "publication": ("membership", "quality", "rights", "provenance"),
}
MODULATION_AXES = ("capability", "difficulty", "modality", "source", "reliability", "type")
SAMPLING_STRATEGIES = ("uniform", "weighted", "stratified", "curriculum")
PROTECTED_EXPOSURES = (
    "generation",
    "retrieval",
    "annotation",
    "tuning",
    "selection",
    "demonstrations",
    "qualification_reserve",
    "confirmatory",
)
SYNTHETIC_ORIGINS = (
    "deterministic_projection",
    "transformed",
    "model_generated",
    "imported_synthetic",
)
KNOWN_PERMISSIONS = ("training", "derivation", "redistribution", "evaluation")
THRESHOLD_ROLES = ("discovery", "exclusion")


# -- validation helpers ----------------------------------------------------
def _record(store: Any, pid: str, kind: str, rid: str) -> dict[str, Any]:
    if not store.has_record(pid, kind, rid):
        raise NotFound(f"{kind}/{rid}")
    return store.get_record(pid, kind, rid)


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _number(
    value: Any,
    what: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValidationError(f"{what} must be finite")
    if minimum is not None and number < minimum:
        raise ValidationError(f"{what} must be >= {minimum}")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{what} must be <= {maximum}")
    return number


def _integer(value: Any, what: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{what} must be an integer")
    if value < minimum:
        raise ValidationError(f"{what} must be >= {minimum}")
    return value


def _string_list(value: Any, what: str, *, non_empty: bool = False) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what} must be a list")
    items = [_text(item, what) for item in value]
    if non_empty and not items:
        raise ValidationError(f"{what} must not be empty")
    return items


def _dict_list(value: Any, what: str) -> list[dict[str, Any]]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what} must be a list")
    result = []
    for item in value:
        if not isinstance(item, dict):
            raise ValidationError(f"{what} entries must be objects")
        result.append(item)
    return result


# -- H13: extraction contract ---------------------------------------------
_RECORD_TAGS = {
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "li",
    "td",
    "th",
    "blockquote",
    "figcaption",
    "pre",
    "code",
    "a",
    "img",
    "caption",
}
_CONTAINER_TAGS = {
    "main",
    "section",
    "article",
    "header",
    "footer",
    "nav",
    "aside",
    "figure",
    "form",
}
_VOID_TAGS = {"img", "br", "hr", "meta", "link", "input", "source", "area", "base"}


class _HTMLExtractor(HTMLParser):
    """Deterministic structural extraction preserving order and links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict[str, Any]] = []
        self.nodes: list[dict[str, Any]] = []
        self.regions: list[dict[str, Any]] = []
        self.links: list[dict[str, Any]] = []

    def _parent_path(self) -> str:
        if self.stack:
            return self.stack[-1]["path"]
        return ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        path = f"{self._parent_path()}/{tag}"
        attr_map = {key.lower(): (value or "") for key, value in attrs}
        if tag in _RECORD_TAGS:
            node: dict[str, Any] = {
                "order": len(self.nodes),
                "tag": tag,
                "path": path,
                "depth": len(self.stack),
                "text": "",
            }
            if tag == "img":
                node["src"] = attr_map.get("src", "")
                node["alt"] = attr_map.get("alt", "")
            if tag == "a":
                node["href"] = attr_map.get("href", "")
            self.nodes.append(node)
            if tag == "img" and attr_map.get("src"):
                self.links.append(
                    {"order": node["order"], "kind": "image", "target": attr_map["src"]}
                )
            if tag == "a" and attr_map.get("href"):
                self.links.append(
                    {"order": node["order"], "kind": "link", "target": attr_map["href"]}
                )
        if tag in _CONTAINER_TAGS:
            self.regions.append(
                {"order": len(self.regions), "tag": tag, "path": path, "depth": len(self.stack)}
            )
        if tag not in _VOID_TAGS:
            self.stack.append(
                {
                    "tag": tag,
                    "path": path,
                    "order": (self.nodes[-1]["order"] if tag in _RECORD_TAGS else -1),
                    "buffer": [] if tag in _RECORD_TAGS else None,
                }
            )

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        for entry in reversed(self.stack):
            if entry["buffer"] is not None:
                entry["buffer"].append(data)
                break

    def _close_entry(self, entry: dict[str, Any]) -> None:
        if entry["buffer"] is None:
            return
        text = " ".join("".join(entry["buffer"]).split())
        order = entry["order"]
        if 0 <= order < len(self.nodes):
            self.nodes[order]["text"] = text

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                for entry in self.stack[index:]:
                    self._close_entry(entry)
                del self.stack[index:]
                return

    def finish(self) -> dict[str, Any]:
        for entry in self.stack:
            self._close_entry(entry)
        captions = []
        for node in self.nodes:
            if node["tag"] == "figcaption" and node["text"]:
                captions.append({"order": node["order"], "text": node["text"]})
            if node["tag"] == "img" and node.get("alt"):
                captions.append({"order": node["order"], "text": node["alt"]})
        layout = [
            {"order": node["order"], "tag": node["tag"], "path": node["path"]}
            for node in self.nodes
        ]
        return {
            "structure": self.nodes,
            "regions": self.regions,
            "captions": captions,
            "layout": layout,
            "order": [node["order"] for node in self.nodes],
            "links": self.links,
        }


def _flatten_structure(value: Any, path: str = "$", depth: int = 0) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        kind = "object"
    elif isinstance(value, list):
        kind = "array"
    else:
        kind = type(value).__name__
    nodes = [{"path": path, "kind": kind, "depth": depth}]
    if isinstance(value, dict):
        for key in sorted(value):
            nodes.extend(_flatten_structure(value[key], f"{path}.{key}", depth + 1))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            nodes.extend(_flatten_structure(item, f"{path}[{index}]", depth + 1))
    return nodes


def extract_material(
    store: Any,
    pid: str,
    extraction_id: str,
    *,
    source_id: str,
    modality: str,
    content: bytes | str,
    confidence: float = 1.0,
    linked_evidence: list[str] | tuple[str, ...] = (),
    regions: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    captions: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    layout: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract structural evidence for a supported modality and record it."""
    check_id(extraction_id, "extraction id")
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    _text(source_id, "source id")
    confidence_value = _number(confidence, "confidence", minimum=0.0, maximum=1.0)
    evidence_links = _string_list(linked_evidence, "linked_evidence")
    if isinstance(content, str):
        raw = content.encode("utf-8")
    elif isinstance(content, (bytes, bytearray)):
        raw = bytes(content)
    elif modality in {"image", "structured"}:
        raw = canonical_json(content).encode("utf-8")
    else:
        raise ValidationError("content must be bytes or str")
    meta = metadata or {}
    if not isinstance(meta, dict):
        raise ValidationError("metadata must be an object")

    extra_regions = _dict_list(regions, "regions")
    extra_captions = _dict_list(captions, "captions")
    extra_layout = _dict_list(layout, "layout")
    if modality == "html":
        parser = _HTMLExtractor()
        parser.feed(raw.decode("utf-8", errors="replace"))
        parser.close()
        parsed = parser.finish()
        output: dict[str, Any] = {
            "modality": "html",
            "structure": parsed["structure"],
            "regions": parsed["regions"] + extra_regions,
            "captions": parsed["captions"] + extra_captions,
            "layout": parsed["layout"] + extra_layout,
            "order": parsed["order"],
            "links": parsed["links"],
            "linked_evidence": evidence_links,
        }
        non_empty = bool(parsed["structure"] or parsed["regions"] or parsed["links"])
    elif modality == "text":
        text = raw.decode("utf-8", errors="replace")
        output = {
            "modality": "text",
            "text": text,
            "structure": [{"order": 0, "tag": "text", "path": "/text", "depth": 0, "text": text}],
            "regions": extra_regions,
            "captions": extra_captions,
            "layout": [{"order": 0, "tag": "text", "path": "/text"}] + extra_layout,
            "order": [0],
            "linked_evidence": evidence_links,
        }
        non_empty = bool(text.strip())
    elif modality == "structured":
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(f"structured content is not valid JSON: {exc}") from exc
        structure = _flatten_structure(data)
        output = {
            "modality": "structured",
            "data": data,
            "structure": structure,
            "regions": extra_regions,
            "captions": extra_captions,
            "layout": extra_layout,
            "order": list(range(len(structure))),
            "linked_evidence": evidence_links,
        }
        non_empty = data not in (None, "", [], {})
    else:
        image_regions = extra_regions or [{"order": 0, "path": "/image", "kind": "full_frame"}]
        output = {
            "modality": "image",
            "regions": image_regions,
            "captions": extra_captions,
            "layout": extra_layout,
            "order": list(range(len(image_regions))),
            "linked_evidence": evidence_links,
            "dimensions": meta.get("dimensions"),
            "pixel_digest": f"sha256:{sha256_hex(raw)}",
        }
        non_empty = len(raw) > 0

    content_digest = store.put_blob(pid, raw)
    output_digest = store.put_blob(pid, canonical_json(output))
    record = {
        "id": extraction_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "extraction",
        "source_id": source_id,
        "modality": modality,
        "status": "completed",
        "parser": "structural-v1",
        "confidence": confidence_value,
        "linked_evidence": evidence_links,
        "content_digest": content_digest,
        "output_digest": output_digest,
        "non_empty": non_empty,
        "structure_count": len(output.get("structure", [])),
        "region_count": len(output.get("regions", [])),
        "caption_count": len(output.get("captions", [])),
    }
    store.put_record(pid, "extractions", extraction_id, record)
    return record


def record_extraction_failure(
    store: Any,
    pid: str,
    extraction_id: str,
    *,
    source_id: str,
    modality: str,
    error: str,
) -> dict[str, Any]:
    """Record an extraction failure with zero confidence and no output."""
    check_id(extraction_id, "extraction id")
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    _text(source_id, "source id")
    _text(error, "error")
    record = {
        "id": extraction_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "extraction",
        "source_id": source_id,
        "modality": modality,
        "status": "failed",
        "parser": "structural-v1",
        "confidence": 0.0,
        "linked_evidence": [],
        "content_digest": None,
        "output_digest": None,
        "non_empty": False,
        "error": error,
    }
    store.put_record(pid, "extractions", extraction_id, record)
    return record


def require_extraction_evidence(store: Any, pid: str, extraction_id: str) -> dict[str, Any]:
    """Return extracted output only when a completed, non-empty output exists."""
    record = _record(store, pid, "extractions", extraction_id)
    if record.get("status") != "completed":
        raise ValidationError(
            f"extraction {extraction_id} failed; missing output is never evidence"
        )
    if not record.get("non_empty") or not record.get("output_digest"):
        raise ValidationError(
            f"extraction {extraction_id} produced no output; missing output is never evidence"
        )
    try:
        payload = store.get_blob(pid, record["output_digest"])
    except NotFound as exc:
        raise ValidationError(
            f"extraction {extraction_id} output blob is missing; missing output is never evidence"
        ) from exc
    return json.loads(payload.decode("utf-8"))


# -- H14: data domains, manifests and eligibility --------------------------
def _numeric_map(value: Any, what: str) -> dict[str, float]:
    if not isinstance(value, dict):
        raise ValidationError(f"{what} must be an object")
    result = {}
    for key, item in value.items():
        _text(key, f"{what} key")
        result[key] = _number(item, f"{what}.{key}")
    return result


def define_dataset(
    store: Any,
    pid: str,
    dataset_id: str,
    *,
    domain: str,
    members: list[str] | tuple[str, ...],
    sources: list[str] | tuple[str, ...] = (),
    concepts: list[str] | tuple[str, ...] = (),
    ancestry: list[str] | tuple[str, ...] = (),
    transformations: list[str] | tuple[str, ...] = (),
    composition: dict[str, float] | None = None,
    quality: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Create an immutable dataset definition in one governed domain."""
    check_id(dataset_id, "dataset id")
    if domain not in DATA_DOMAINS:
        raise ValidationError(f"unknown data domain: {domain!r}")
    member_ids = _string_list(members, "members")
    if len(set(member_ids)) != len(member_ids):
        raise ValidationError("members must be unique")
    record = {
        "id": dataset_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "dataset",
        "domain": domain,
        "members": member_ids,
        "sources": _string_list(sources, "sources"),
        "concepts": _string_list(concepts, "concepts"),
        "ancestry": _string_list(ancestry, "ancestry"),
        "transformations": _string_list(transformations, "transformations"),
        "composition": _numeric_map(composition or {}, "composition"),
        "quality": _numeric_map(quality or {}, "quality"),
    }
    store.put_record(pid, "datasets", dataset_id, record)
    return record


def record_acquisition(
    store: Any,
    pid: str,
    acquisition_id: str,
    *,
    source_id: str,
    dataset_id: str | None = None,
    modality: str | None = None,
) -> dict[str, Any]:
    """Record acquisition or extraction activity without granting eligibility."""
    check_id(acquisition_id, "acquisition id")
    _text(source_id, "source id")
    if modality is not None and modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    record = {
        "id": acquisition_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "acquisition",
        "source_id": source_id,
        "dataset_id": dataset_id,
        "modality": modality,
    }
    store.put_record(pid, "acquisitions", acquisition_id, record)
    return record


def evaluate_eligibility(
    dataset: dict[str, Any], purpose: str, gates: dict[str, bool]
) -> dict[str, Any]:
    """Evaluate explicit gates for a purpose on a dataset definition."""
    if purpose not in REQUIRED_GATES:
        raise ValidationError(f"unknown eligibility purpose: {purpose!r}")
    if not isinstance(gates, dict):
        raise ValidationError("gates must be an object")
    domain = dataset["domain"]
    domain_allows = purpose in DOMAIN_PURPOSES[domain]
    required = REQUIRED_GATES[purpose]
    missing = [gate for gate in required if gates.get(gate) is not True]
    return {
        "eligible": domain_allows and not missing,
        "purpose": purpose,
        "domain": domain,
        "domain_allows_purpose": domain_allows,
        "required_gates": list(required),
        "missing_gates": sorted(missing),
    }


def record_eligibility(
    store: Any,
    pid: str,
    *,
    dataset_id: str,
    purpose: str,
    gates: dict[str, bool],
    evidence: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Persist an explicit, purpose-specific eligibility decision."""
    dataset = _record(store, pid, "datasets", dataset_id)
    evidence_ids = _string_list(evidence, "evidence", non_empty=True)
    report = evaluate_eligibility(dataset, purpose, gates)
    record = {
        "id": f"{dataset_id}--{purpose}",
        "schema_version": SCHEMA_VERSION,
        "kind": "eligibility",
        "dataset_id": dataset_id,
        "dataset_digest": digest_object(dataset),
        "purpose": purpose,
        "gates": {key: bool(value) for key, value in sorted(gates.items())},
        "evidence": evidence_ids,
        **report,
    }
    store.put_record(pid, "eligibilities", record["id"], record)
    return record


def require_eligible(store: Any, pid: str, dataset_id: str, purpose: str) -> dict[str, Any]:
    """Fail closed unless an explicit eligibility gate passed for the purpose."""
    rid = f"{dataset_id}--{purpose}"
    if not store.has_record(pid, "eligibilities", rid):
        raise AccessDenied(f"dataset {dataset_id} has no eligibility gate for {purpose}")
    record = store.get_record(pid, "eligibilities", rid)
    if not record.get("eligible"):
        raise AccessDenied(
            f"dataset {dataset_id} is not eligible for {purpose}: "
            f"domain_allows={record.get('domain_allows_purpose')}, "
            f"missing={record.get('missing_gates')}"
        )
    return record


def compare_datasets(store: Any, pid: str, left_id: str, right_id: str) -> dict[str, Any]:
    """Compare datasets at record, source, concept, distribution and transformation level."""
    left = _record(store, pid, "datasets", left_id)
    right = _record(store, pid, "datasets", right_id)

    def diff(left_values: list[str], right_values: list[str]) -> dict[str, list[str]]:
        left_set, right_set = set(left_values), set(right_values)
        return {
            "shared": sorted(left_set & right_set),
            "left_only": sorted(left_set - right_set),
            "right_only": sorted(right_set - left_set),
        }

    left_dist = {**left.get("composition", {}), **left.get("quality", {})}
    right_dist = {**right.get("composition", {}), **right.get("quality", {})}
    delta = {
        key: right_dist.get(key, 0.0) - left_dist.get(key, 0.0)
        for key in sorted(set(left_dist) | set(right_dist))
    }
    return {
        "left": left_id,
        "right": right_id,
        "levels": {
            "record": diff(left["members"], right["members"]),
            "source": diff(left["sources"], right["sources"]),
            "concept": diff(left["concepts"], right["concepts"]),
            "distribution": {
                "left": left_dist,
                "right": right_dist,
                "delta": delta,
            },
            "transformation": diff(left["transformations"], right["transformations"]),
        },
    }


# -- H15: modulation, curriculum and representation recipes ---------------
def record_modulation_recipe(
    store: Any,
    pid: str,
    recipe_id: str,
    *,
    version: int,
    formats: list[str] | tuple[str, ...],
    composition: dict[str, dict[str, float]],
    sampling: dict[str, Any],
    curriculum: dict[str, Any],
    transformation: list[str] | tuple[str, ...],
    negative_examples: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Version a transformation, sampling and curriculum recipe with negatives."""
    check_id(recipe_id, "recipe id")
    version_number = _integer(version, "version")
    format_list = _string_list(formats, "formats", non_empty=True)
    unknown_formats = [item for item in format_list if item not in TRAINING_FORMATS]
    if unknown_formats:
        raise ValidationError(f"unknown training formats: {unknown_formats}")
    if not isinstance(composition, dict) or not composition:
        raise ValidationError("composition must be a non-empty object")
    normalized_composition: dict[str, dict[str, float]] = {}
    any_weight = False
    for axis, weights in composition.items():
        if axis not in MODULATION_AXES:
            raise ValidationError(f"unknown modulation axis: {axis!r}")
        weight_map = _numeric_map(weights, f"composition.{axis}")
        for weight in weight_map.values():
            if weight < 0:
                raise ValidationError("composition weights must be non-negative")
            any_weight = any_weight or weight > 0
        normalized_composition[axis] = weight_map
    if not any_weight:
        raise ValidationError("composition must assign at least one positive weight")
    if not isinstance(sampling, dict):
        raise ValidationError("sampling must be an object")
    strategy = sampling.get("strategy")
    if strategy not in SAMPLING_STRATEGIES:
        raise ValidationError(f"unknown sampling strategy: {strategy!r}")
    if not isinstance(curriculum, dict):
        raise ValidationError("curriculum must be an object")
    stages = curriculum.get("stages")
    if not isinstance(stages, (list, tuple)) or not stages:
        raise ValidationError("curriculum.stages must be a non-empty list")
    stage_names = _string_list(stages, "curriculum.stages")
    transformation_ids = _string_list(transformation, "transformation", non_empty=True)
    negatives = _string_list(negative_examples, "negative_examples", non_empty=True)
    record = {
        "id": recipe_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "modulation_recipe",
        "version": version_number,
        "formats": format_list,
        "composition": normalized_composition,
        "sampling": dict(sampling),
        "curriculum": {"stages": stage_names},
        "transformation": transformation_ids,
        "negative_examples": negatives,
    }
    store.put_record(pid, "recipes", recipe_id, record)
    return record


def record_representation(
    store: Any,
    pid: str,
    representation_id: str,
    *,
    parent_dataset_id: str,
    format: str,
    recipe_id: str,
    conditions: dict[str, Any],
) -> dict[str, Any]:
    """Project an approved parent dataset into an alternative representation."""
    check_id(representation_id, "representation id")
    if format not in TRAINING_FORMATS:
        raise ValidationError(f"unknown training format: {format!r}")
    recipe = _record(store, pid, "recipes", recipe_id)
    if format not in recipe["formats"]:
        raise ValidationError(f"recipe {recipe_id} does not declare format {format!r}")
    parent = _record(store, pid, "datasets", parent_dataset_id)
    require_eligible(store, pid, parent_dataset_id, "derivation")
    if not isinstance(conditions, dict):
        raise ValidationError("conditions must be an object")
    normalized_conditions = {
        "population_id": _text(conditions.get("population_id"), "conditions.population_id"),
        "objective": _text(conditions.get("objective"), "conditions.objective"),
        "budget": _number(conditions.get("budget"), "conditions.budget", minimum=0.0),
    }
    record = {
        "id": representation_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "representation",
        "parent_dataset_id": parent_dataset_id,
        "evidence_digest": digest_object(parent),
        "format": format,
        "recipe_id": recipe_id,
        "recipe_version": recipe["version"],
        "conditions": normalized_conditions,
    }
    store.put_record(pid, "representations", representation_id, record)
    return record


def record_representation_result(
    store: Any,
    pid: str,
    result_id: str,
    *,
    representation_id: str,
    metric: str,
    score: float,
) -> dict[str, Any]:
    """Store a deterministic evaluation result for a representation arm."""
    check_id(result_id, "result id")
    representation = _record(store, pid, "representations", representation_id)
    record = {
        "id": result_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "representation_result",
        "representation_id": representation_id,
        "evidence_digest": representation["evidence_digest"],
        "conditions": representation["conditions"],
        "metric": _text(metric, "metric"),
        "score": _number(score, "score"),
    }
    store.put_record(pid, "representation_results", result_id, record)
    return record


def _results_for(store: Any, pid: str, representation_id: str) -> dict[str, float]:
    found: dict[str, float] = {}
    for record in store.list_records(pid, "representation_results"):
        if record.get("representation_id") != representation_id:
            continue
        metric = record["metric"]
        if metric in found and found[metric] != record["score"]:
            raise ValidationError(f"conflicting results for {representation_id} metric {metric}")
        found[metric] = record["score"]
    return found


def compare_representations(store: Any, pid: str, left_id: str, right_id: str) -> dict[str, Any]:
    """Compare representations only when evidence and conditions are equal."""
    left = _record(store, pid, "representations", left_id)
    right = _record(store, pid, "representations", right_id)
    if left["evidence_digest"] != right["evidence_digest"]:
        raise ValidationError("representations do not derive from the same approved evidence")
    if left["conditions"] != right["conditions"]:
        raise ValidationError("representations were not evaluated under equal conditions")
    left_results = _results_for(store, pid, left_id)
    right_results = _results_for(store, pid, right_id)
    if not left_results or not right_results:
        raise ValidationError("both representations require recorded results")
    if set(left_results) != set(right_results):
        raise ValidationError("representations must be evaluated on the same metrics")
    metrics = {}
    for metric in sorted(left_results):
        delta = right_results[metric] - left_results[metric]
        if delta > 0:
            higher = right_id
        elif delta < 0:
            higher = left_id
        else:
            higher = None
        metrics[metric] = {
            "left": left_results[metric],
            "right": right_results[metric],
            "delta": delta,
            "higher": higher,
        }
    return {
        "left": left_id,
        "right": right_id,
        "evidence_digest": left["evidence_digest"],
        "conditions": left["conditions"],
        "metrics": metrics,
    }


# -- H16/H36: quality, contamination, protection and calibration ----------
DETECTION_LIMITS: dict[str, str] = {
    "exact": (
        "Exact and normalised comparison cannot detect paraphrase, translation or "
        "re-rendering; residual overlap remains possible."
    ),
    "perceptual": (
        "Perceptual hashes miss crops, colour shifts, rotation and derivative layouts; "
        "residual overlap remains possible."
    ),
    "semantic": (
        "Hashed bag-of-words semantic similarity is lexical; synonyms and conceptual "
        "re-expression are not reliably detected."
    ),
    "calibration": (
        "Thresholds are calibrated on the supplied labelled population only; measured "
        "characteristics may not transfer to other domains or providers."
    ),
    "cross_principal": (
        "Cross-principal contamination is only partially observable unless both "
        "principals share authorised calibration and exclusion evidence."
    ),
}


def detection_limits(modality: str | None = None) -> list[str]:
    """Return documented residual detection limits, optionally for one modality."""
    if modality is None:
        return [f"{key}: {value}" for key, value in sorted(DETECTION_LIMITS.items())]
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    return [
        DETECTION_LIMITS["exact"],
        DETECTION_LIMITS["perceptual"] if modality == "image" else DETECTION_LIMITS["semantic"],
        DETECTION_LIMITS["calibration"],
        DETECTION_LIMITS["cross_principal"],
    ]


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def normalized_digest(value: Any) -> str:
    """Exact fingerprint over normalised content."""
    if isinstance(value, str):
        normalized = _normalize_text(value)
    elif isinstance(value, (bytes, bytearray)):
        normalized = bytes(value).hex()
    else:
        normalized = canonical_json(value)
    return f"sha256:{sha256_hex(normalized.encode('utf-8'))}"


def _collect_tokens(value: Any, out: list[str]) -> None:
    if isinstance(value, str):
        out.extend(_normalize_text(value).split())
    elif isinstance(value, dict):
        for key in sorted(value):
            _collect_tokens(value[key], out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_tokens(item, out)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        out.append(str(value))


def _simhash(tokens: list[str]) -> int:
    vector = [0] * 64
    if not tokens:
        return 0
    for token in tokens:
        digest = bytes.fromhex(sha256_hex(token))
        value = int.from_bytes(digest[:8], "big")
        for bit in range(64):
            if (value >> bit) & 1:
                vector[bit] += 1
            else:
                vector[bit] -= 1
    result = 0
    for bit in range(64):
        if vector[bit] > 0:
            result |= 1 << bit
    return result


def _semantic_vector(tokens: list[str]) -> list[float]:
    vector = [0.0] * 64
    for token in tokens:
        digest = bytes.fromhex(sha256_hex(token))
        index = int.from_bytes(digest[:2], "big") % 64
        vector[index] += 1.0
    norm = math.sqrt(sum(item * item for item in vector))
    if norm:
        vector = [item / norm for item in vector]
    return vector


def _semantic_similarity(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def _image_grid(value: Any) -> list[float] | None:
    grid: list[float] = []

    def visit(item: Any) -> bool:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            grid.append(float(item))
            return True
        if isinstance(item, (list, tuple)):
            return all(visit(child) for child in item)
        if isinstance(item, dict) and "pixels" in item:
            return visit(item["pixels"])
        return False

    if not visit(value) or not grid:
        return None
    return grid


def _ahash(grid: list[float]) -> int | None:
    if len(grid) != 64:
        return None
    mean = sum(grid) / len(grid)
    result = 0
    for index, value in enumerate(grid):
        if value >= mean:
            result |= 1 << index
    return result


def _hamming_similarity(left: int, right: int, bits: int = 64) -> float:
    return 1.0 - ((left ^ right).bit_count() / bits)


def fingerprint(modality: str, content: Any) -> dict[str, Any]:
    """Compute exact, perceptual and semantic fingerprints for inspectable matching."""
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    tokens: list[str] = []
    _collect_tokens(content, tokens)
    result: dict[str, Any] = {
        "modality": modality,
        "exact": normalized_digest(content),
        "semantic": _semantic_vector(tokens),
    }
    if modality == "image":
        grid = _image_grid(content)
        result["perceptual"] = _ahash(grid) if grid is not None else None
    else:
        result["perceptual"] = _simhash(tokens)
    return result


def _pair_similarity(
    modality: str, left: dict[str, Any], right: dict[str, Any]
) -> tuple[float, str]:
    if left["exact"] == right["exact"]:
        return 1.0, "exact"
    if modality == "image":
        if left["perceptual"] is not None and right["perceptual"] is not None:
            perceptual = _hamming_similarity(left["perceptual"], right["perceptual"])
        else:
            perceptual = 0.0
    else:
        perceptual = _hamming_similarity(left["perceptual"], right["perceptual"])
    semantic = _semantic_similarity(left["semantic"], right["semantic"])
    if perceptual >= semantic:
        return perceptual, "perceptual"
    return semantic, "semantic"


def _add_bucket_pairs(candidates: set[int], indices: list[int], size: int) -> None:
    for position, left in enumerate(indices):
        base = left * size
        for right in indices[position + 1 :]:
            candidates.add(base + right)


def _perceptual_block_positions(block_count: int) -> list[list[tuple[int, ...]]]:
    partitions = []
    for multiplier in (1, 37, 17):
        ordered = [(bit * multiplier) % 64 for bit in range(64)]
        blocks = []
        for block in range(block_count):
            start = block * 64 // block_count
            end = (block + 1) * 64 // block_count
            blocks.append(tuple(ordered[start:end]))
        partitions.append(blocks)
    return partitions


def _block_value(signature: int, positions: tuple[int, ...]) -> int:
    value = 0
    for offset, position in enumerate(positions):
        if (signature >> position) & 1:
            value |= 1 << offset
    return value


def _semantic_required_overlap(
    vector: list[float], threshold: float
) -> tuple[list[int], int] | None:
    support = [(index, value) for index, value in enumerate(vector) if value > 0.0]
    if not support:
        return None
    cumulative = 0.0
    required = len(support)
    for rank, (_, value) in enumerate(
        sorted(support, key=lambda pair: pair[1], reverse=True), start=1
    ):
        cumulative += value * value
        if math.sqrt(cumulative) >= threshold - 1e-12:
            required = rank
            break
    return [index for index, _ in support], required


def find_near_duplicates(
    items: list[dict[str, Any]],
    *,
    modality: str,
    threshold: float = 0.9,
) -> list[dict[str, Any]]:
    """Find exact, perceptual or semantic near-duplicates with inspectable matches."""
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    threshold_value = _number(threshold, "threshold", minimum=0.0, maximum=1.0)
    if not isinstance(items, (list, tuple)):
        raise ValidationError("items must be a list")
    prepared = []
    for item in items:
        if not isinstance(item, dict):
            raise ValidationError("items entries must be objects")
        identifier = _text(item.get("id"), "item id")
        if "content" not in item:
            raise ValidationError(f"item {identifier} has no content")
        prepared.append((identifier, fingerprint(modality, item["content"])))
    count = len(prepared)
    if threshold_value == 0.0:
        pair_codes: Any = (
            left * count + right for left in range(count) for right in range(left + 1, count)
        )
    else:
        candidates: set[int] = set()
        exact_groups: dict[str, list[int]] = {}
        max_hamming = min(63, max(0, math.floor((1.0 - threshold_value) * 64 + 1e-12)))
        block_count = max_hamming + 1
        block_partitions = _perceptual_block_positions(block_count)
        perceptual_buckets: list[dict[tuple[int, int], list[int]]] = [{} for _ in block_partitions]
        for index, (_, item) in enumerate(prepared):
            exact_groups.setdefault(item["exact"], []).append(index)
            perceptual = item["perceptual"]
            if perceptual is not None:
                shared_candidates: set[int] | None = None
                for partition_index, blocks in enumerate(block_partitions):
                    bucket_map = perceptual_buckets[partition_index]
                    hits: set[int] = set()
                    keys = []
                    for block_index, positions in enumerate(blocks):
                        key = (block_index, _block_value(perceptual, positions))
                        keys.append(key)
                        bucket = bucket_map.get(key)
                        if bucket:
                            hits.update(bucket)
                    if shared_candidates is None:
                        shared_candidates = hits
                    else:
                        shared_candidates &= hits
                    for key in keys:
                        bucket_map.setdefault(key, []).append(index)
                for other in shared_candidates or ():
                    candidates.add(other * count + index)
        for indices in exact_groups.values():
            _add_bucket_pairs(candidates, indices, count)
        semantic_info = [
            _semantic_required_overlap(item["semantic"], threshold_value) for _, item in prepared
        ]
        overlap_sizes = sorted({info[1] for info in semantic_info if info is not None})
        use_subset = []
        for info in semantic_info:
            if info is None:
                use_subset.append(False)
                continue
            dims, required = info
            keys = sum(
                math.comb(len(dims), size)
                for size in overlap_sizes
                if required <= size <= len(dims)
            )
            use_subset.append(keys <= _SEMANTIC_SUBSET_KEY_BUDGET)
        dim_frequency: dict[int, int] = {}
        for info in semantic_info:
            if info is not None:
                for dim in info[0]:
                    dim_frequency[dim] = dim_frequency.get(dim, 0) + 1
        subset_buckets: dict[tuple[int, tuple[int, ...]], list[int]] = {}
        prefix_postings: dict[int, list[int]] = {}
        prefixes: list[list[int] | None] = []
        for index, info in enumerate(semantic_info):
            if info is None:
                prefixes.append(None)
                continue
            dims, required = info
            if use_subset[index]:
                for size in overlap_sizes:
                    if size < required or size > len(dims):
                        continue
                    for combination in combinations(dims, size):
                        key = (size, combination)
                        bucket = subset_buckets.setdefault(key, [])
                        for other in bucket:
                            candidates.add(other * count + index)
                        bucket.append(index)
            ordered = sorted(dims, key=lambda dim: (dim_frequency[dim], dim))
            prefix = ordered[: len(dims) - required + 1]
            prefixes.append(prefix)
            for dim in prefix:
                prefix_postings.setdefault(dim, []).append(index)
        for index, info in enumerate(semantic_info):
            if info is None or use_subset[index]:
                continue
            for dim in prefixes[index] or []:
                for other in prefix_postings.get(dim, ()):
                    if other == index:
                        continue
                    if other < index:
                        candidates.add(other * count + index)
                    else:
                        candidates.add(index * count + other)
        pair_codes = sorted(candidates)
    matches = []
    for code in pair_codes:
        index, right_index = divmod(code, count)
        left_id, left = prepared[index]
        right_id, right = prepared[right_index]
        score, method = _pair_similarity(modality, left, right)
        if score >= threshold_value:
            matches.append(
                {
                    "left": left_id,
                    "right": right_id,
                    "score": round(score, 6),
                    "method": method,
                    "threshold": threshold_value,
                    "inspectable": {
                        "left_exact": left["exact"],
                        "right_exact": right["exact"],
                        "modality": modality,
                    },
                }
            )
    return matches


def partition_source_families(
    sources: list[str] | tuple[str, ...], *, families: int = 2
) -> dict[str, str]:
    """Deterministically assign each source to one source family before derivation."""
    source_ids = _string_list(sources, "sources")
    if len(set(source_ids)) != len(source_ids):
        raise ValidationError("sources must be unique")
    family_count = _integer(families, "families", minimum=2)
    ordered = sorted(source_ids, key=lambda item: sha256_hex(item))
    return {source: f"family-{index % family_count}" for index, source in enumerate(ordered)}


def derive_partition(
    source_families: dict[str, str], *, eval_families: int = 1
) -> dict[str, list[str]]:
    """Split sources into train/eval keeping every source family intact."""
    if not isinstance(source_families, dict) or not source_families:
        raise ValidationError("source_families must be a non-empty object")
    count = _integer(eval_families, "eval_families", minimum=1)
    names = sorted(set(source_families.values()))
    if count >= len(names):
        raise ValidationError("eval_families must leave at least one training family")
    eval_names = set(names[-count:])
    partition: dict[str, list[str]] = {"train": [], "eval": []}
    for source, family in sorted(source_families.items()):
        if family in eval_names:
            partition["eval"].append(source)
        else:
            partition["train"].append(source)
    return partition


def assert_disjoint_families(
    source_families: dict[str, str], left: list[str], right: list[str]
) -> None:
    """Block overlap between derivation sides that shares a source family."""
    left_families = {source_families[source] for source in left if source in source_families}
    right_families = {source_families[source] for source in right if source in source_families}
    overlap = sorted(left_families & right_families)
    if overlap:
        raise ValidationError(f"derivation partitions share source families: {overlap}")


def dataset_health(
    records: list[dict[str, Any]],
    *,
    expected_concepts: list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Measure coverage, label imbalance and annotation disagreement."""
    if not isinstance(records, (list, tuple)):
        raise ValidationError("records must be a list")
    expected = set(_string_list(expected_concepts, "expected_concepts", non_empty=True))
    covered = set()
    label_counts: dict[str, int] = {}
    disagreements = []
    for record in records:
        if not isinstance(record, dict):
            raise ValidationError("records entries must be objects")
        concepts = record.get("concepts", [])
        if isinstance(concepts, (list, tuple)):
            covered.update(str(item) for item in concepts)
        label = record.get("label")
        if label is not None:
            key = str(label)
            label_counts[key] = label_counts.get(key, 0) + 1
        annotations = record.get("annotations")
        if isinstance(annotations, (list, tuple)) and annotations:
            counts: dict[str, int] = {}
            for annotation in annotations:
                key = str(annotation)
                counts[key] = counts.get(key, 0) + 1
            agreement = max(counts.values()) / len(annotations)
            disagreements.append(1.0 - agreement)
    total_concepts = len(expected)
    covered_expected = expected & covered
    total_labels = sum(label_counts.values())
    imbalance = (max(label_counts.values()) / total_labels) if total_labels else 0.0
    mean_disagreement = sum(disagreements) / len(disagreements) if disagreements else 0.0
    return {
        "record_count": len(records),
        "coverage": len(covered_expected) / total_concepts,
        "missing_concepts": sorted(expected - covered),
        "label_counts": dict(sorted(label_counts.items())),
        "imbalance": imbalance,
        "annotation_disagreement": {
            "mean": mean_disagreement,
            "disputed_records": sum(1 for value in disagreements if value > 0),
            "measured_records": len(disagreements),
        },
    }


def protect_partition(
    store: Any,
    pid: str,
    partition_id: str,
    *,
    dataset_id: str,
    protected: bool = True,
    allowed_uses: list[str] | tuple[str, ...] = (),
    exclusion_sources: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Register a partition protection policy against protected exposures."""
    check_id(partition_id, "partition id")
    _record(store, pid, "datasets", dataset_id)
    allowed = _string_list(allowed_uses, "allowed_uses")
    for use in allowed:
        if use not in PROTECTED_EXPOSURES:
            raise ValidationError(f"unknown protected exposure: {use!r}")
    sources = _string_list(exclusion_sources, "exclusion_sources")
    record = {
        "id": partition_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "protected_partition",
        "dataset_id": dataset_id,
        "protected": bool(protected),
        "allowed_uses": allowed,
        "exclusion_sources": sources,
        "limits": [
            DETECTION_LIMITS["cross_principal"],
            DETECTION_LIMITS["calibration"],
        ],
    }
    store.put_record(pid, "protected_partitions", partition_id, record)
    return record


def check_partition_use(
    store: Any,
    pid: str,
    partition_id: str,
    use: str,
    *,
    exclusion_source_available: bool = False,
) -> dict[str, Any]:
    """Fail closed when protected evaluation data leaks into a protected use."""
    partition = _record(store, pid, "protected_partitions", partition_id)
    if use not in PROTECTED_EXPOSURES and use != "evaluation":
        raise ValidationError(f"unknown protected exposure: {use!r}")
    if use == "evaluation" or not partition.get("protected"):
        return {"allowed": True, "partition_id": partition_id, "use": use, "guarded": False}
    if use in partition.get("allowed_uses", []):
        return {"allowed": True, "partition_id": partition_id, "use": use, "guarded": False}
    required = partition.get("exclusion_sources", [])
    if not required:
        raise AccessDenied(
            f"partition {partition_id} blocks {use}: no exclusion source removes overlap"
        )
    if not exclusion_source_available:
        raise AccessDenied(
            f"partition {partition_id} blocks {use}: required exclusion source "
            f"{required[0]!r} is unavailable"
        )
    return {
        "allowed": True,
        "partition_id": partition_id,
        "use": use,
        "guarded": True,
        "exclusion_sources": required,
    }


def assert_no_contamination(
    store: Any,
    pid: str,
    training_dataset_id: str,
    evaluation_dataset_id: str,
) -> dict[str, Any]:
    """Block known prohibited overlap between training and evaluation material."""
    training = _record(store, pid, "datasets", training_dataset_id)
    evaluation = _record(store, pid, "datasets", evaluation_dataset_id)
    member_overlap = sorted(set(training["members"]) & set(evaluation["members"]))
    source_overlap = sorted(set(training["sources"]) & set(evaluation["sources"]))
    if member_overlap or source_overlap:
        raise ValidationError(
            "known prohibited overlap between training and evaluation: "
            f"members={member_overlap}, sources={source_overlap}"
        )
    return {
        "clean": True,
        "training": training_dataset_id,
        "evaluation": evaluation_dataset_id,
        "residual_limits": detection_limits(),
    }


def record_calibration_population(
    store: Any,
    pid: str,
    population_id: str,
    *,
    provider: str,
    modality: str,
    samples: list[dict[str, Any]],
) -> dict[str, Any]:
    """Store a labelled calibration population for one provider and modality."""
    check_id(population_id, "population id")
    _text(provider, "provider")
    if modality not in SUPPORTED_MODALITIES:
        raise ValidationError(f"unsupported modality: {modality!r}")
    if not isinstance(samples, (list, tuple)) or not samples:
        raise ValidationError("samples must be a non-empty list")
    labels = set()
    cleaned = []
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValidationError("samples entries must be objects")
        label = sample.get("label")
        if not isinstance(label, bool):
            raise ValidationError("sample label must be a boolean")
        score = _number(sample.get("score"), "sample score", minimum=0.0, maximum=1.0)
        transformation = sample.get("transformation", "clean")
        cleaned.append(
            {
                "id": _text(sample.get("id"), "sample id"),
                "label": label,
                "score": score,
                "transformation": _text(transformation, "sample transformation"),
            }
        )
        labels.add(label)
    if labels != {True, False}:
        raise ValidationError("calibration population requires positive and negative labels")
    record = {
        "id": population_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "calibration_population",
        "provider": provider,
        "modality": modality,
        "samples": cleaned,
        "positive_count": sum(1 for item in cleaned if item["label"]),
        "negative_count": sum(1 for item in cleaned if not item["label"]),
    }
    store.put_record(pid, "calibration_populations", population_id, record)
    return record


def _confusion(samples: list[dict[str, Any]], threshold: float) -> dict[str, int]:
    tp = fp = tn = fn = 0
    for sample in samples:
        predicted = sample["score"] >= threshold
        if sample["label"]:
            tp += int(predicted)
            fn += int(not predicted)
        else:
            fp += int(predicted)
            tn += int(not predicted)
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def _wilson_interval(successes: int, total: int) -> tuple[float, float] | None:
    if total == 0:
        return None
    z = 1.96
    phat = successes / total
    denominator = 1 + z * z / total
    centre = (phat + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * total)) / total) / denominator
    return round(max(0.0, centre - margin), 6), round(min(1.0, centre + margin), 6)


def measured_characteristics(samples: list[dict[str, Any]], threshold: float) -> dict[str, Any]:
    """Compute measured detection characteristics for one threshold."""
    threshold_value = _number(threshold, "threshold", minimum=0.0, maximum=1.0)
    counts = _confusion(samples, threshold_value)
    tp, fp, tn, fn = counts["tp"], counts["fp"], counts["tn"], counts["fn"]
    positives = tp + fn
    negatives = tn + fp
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / positives if positives else 0.0
    specificity = tn / negatives if negatives else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    counts_by_transformation: dict[str, list[dict[str, Any]]] = {}
    for sample in samples:
        counts_by_transformation.setdefault(sample["transformation"], []).append(sample)
    by_transformation = {
        name: _confusion(group, threshold_value)
        for name, group in sorted(counts_by_transformation.items())
    }
    return {
        "threshold": threshold_value,
        "confusion": counts,
        "recall": recall,
        "precision": precision,
        "specificity": specificity,
        "f1": f1,
        "false_positive_rate": fp / negatives if negatives else 0.0,
        "recall_ci95": _wilson_interval(tp, positives),
        "by_transformation": by_transformation,
        "limits": [
            DETECTION_LIMITS["calibration"],
            DETECTION_LIMITS["semantic"],
        ],
    }


def record_threshold(
    store: Any,
    pid: str,
    threshold_id: str,
    *,
    population_id: str,
    role: str,
    version: int,
    threshold: float,
) -> dict[str, Any]:
    """Version a discovery or exclusion threshold using a labelled population."""
    check_id(threshold_id, "threshold id")
    if role not in THRESHOLD_ROLES:
        raise ValidationError(f"unknown threshold role: {role!r}")
    version_number = _integer(version, "version")
    population = _record(store, pid, "calibration_populations", population_id)
    provider = population["provider"]
    modality = population["modality"]
    for existing in store.list_records(pid, "thresholds"):
        if (
            existing.get("provider") == provider
            and existing.get("modality") == modality
            and existing.get("role") == role
        ):
            if existing["version"] == version_number:
                raise ValidationError(
                    f"threshold version {version_number} already exists for "
                    f"{provider}/{modality}/{role}"
                )
            if existing["version"] > version_number:
                raise ValidationError(
                    f"threshold version {version_number} is older than "
                    f"{existing['version']} for {provider}/{modality}/{role}"
                )
    record = {
        "id": threshold_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "threshold",
        "population_id": population_id,
        "provider": provider,
        "modality": modality,
        "role": role,
        **measured_characteristics(population["samples"], threshold),
        "version": version_number,
        "discovery_separate_from_exclusion": True,
    }
    store.put_record(pid, "thresholds", threshold_id, record)
    return record


def _filter_matches(
    store: Any, pid: str, threshold_id: str, role: str, matches: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    threshold = _record(store, pid, "thresholds", threshold_id)
    if threshold["role"] != role:
        raise ValidationError(
            f"threshold {threshold_id} has role {threshold['role']}, expected {role}"
        )
    if not isinstance(matches, (list, tuple)):
        raise ValidationError("matches must be a list")
    results = []
    for match in matches:
        if not isinstance(match, dict):
            raise ValidationError("matches entries must be objects")
        identifier = _text(match.get("id"), "match id")
        score = _number(match.get("score"), "match score", minimum=0.0, maximum=1.0)
        matched = score >= threshold["threshold"]
        results.append(
            {
                "id": identifier,
                "score": score,
                "threshold": threshold["threshold"],
                "matched": matched,
                "inspectable": dict(match),
                "role": role,
            }
        )
    return results


def discover_matches(
    store: Any, pid: str, threshold_id: str, matches: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Apply the discovery threshold, keeping candidate matches inspectable."""
    return _filter_matches(store, pid, threshold_id, "discovery", matches)


def exclude_matches(
    store: Any, pid: str, threshold_id: str, matches: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Apply the exclusion threshold to decide prohibited overlap."""
    return _filter_matches(store, pid, threshold_id, "exclusion", matches)


# -- H35: synthetic data ancestry and governance ---------------------------
def register_original(
    store: Any,
    pid: str,
    original_id: str,
    *,
    source_id: str,
    content: Any,
    permissions: list[str] | tuple[str, ...],
    partition: str,
) -> dict[str, Any]:
    """Register observed source evidence with ancestry depth zero."""
    check_id(original_id, "original id")
    _text(source_id, "source id")
    partition_id = _text(partition, "partition")
    permission_set = _permission_set(permissions)
    if "derivation" not in permission_set:
        raise ValidationError("original evidence must allow derivation for synthetic use")
    content_digest = normalized_digest(content)
    for existing in store.list_records(pid, "originals"):
        if existing.get("content_digest") == content_digest:
            raise ValidationError(
                f"original evidence duplicate of {existing['id']} is not accepted"
            )
    record = {
        "id": original_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "original",
        "source_id": source_id,
        "content": content,
        "content_digest": content_digest,
        "permissions": sorted(permission_set),
        "partition": partition_id,
        "ancestry": [],
        "generation_depth": 0,
        "origin": "observed",
        "status": "registered",
    }
    store.put_record(pid, "originals", original_id, record)
    return record


def _permission_set(permissions: list[str] | tuple[str, ...]) -> set[str]:
    values = set(_string_list(permissions, "permissions"))
    unknown = sorted(values - set(KNOWN_PERMISSIONS))
    if unknown:
        raise ValidationError(f"unknown permissions: {unknown}")
    if not values:
        raise ValidationError("permissions must not be empty")
    return values


def _parent_record(store: Any, pid: str, parent_id: str) -> dict[str, Any]:
    if store.has_record(pid, "synthetics", parent_id):
        return store.get_record(pid, "synthetics", parent_id)
    if store.has_record(pid, "originals", parent_id):
        return store.get_record(pid, "originals", parent_id)
    raise ValidationError(f"synthetic parent {parent_id} does not exist")


def _synthetic_depth(origin: str, parents: list[dict[str, Any]], declared: Any) -> int | None:
    depths = [parent.get("generation_depth") for parent in parents]
    if origin == "imported_synthetic":
        if declared is None:
            return None
        return _integer(declared, "generation_depth", minimum=0)
    if any(depth is None for depth in depths):
        return None
    maximum = max(int(depth) for depth in depths)
    if origin == "model_generated":
        computed = maximum + 1
    else:
        computed = maximum
    if declared is not None:
        declared_value = _integer(declared, "generation_depth", minimum=0)
        if declared_value != computed:
            raise ValidationError(
                f"declared generation_depth {declared_value} does not match computed {computed}"
            )
    return computed


def _protected_partition(store: Any, pid: str, partition: str) -> bool:
    for protected in store.list_records(pid, "protected_partitions"):
        if protected.get("protected") and partition in (
            protected.get("id"),
            protected.get("dataset_id"),
        ):
            return True
    return False


def register_synthetic(
    store: Any,
    pid: str,
    synthetic_id: str,
    *,
    origin: str,
    parents: list[str] | tuple[str, ...],
    instructions: str | None = None,
    generator_revision: str | None = None,
    permissions: list[str] | tuple[str, ...],
    partition: str,
    content: Any,
    generation_depth: int | None = None,
) -> dict[str, Any]:
    """Register an attributable synthetic example with inherited permissions."""
    check_id(synthetic_id, "synthetic id")
    if origin not in SYNTHETIC_ORIGINS:
        raise ValidationError(f"unsupported synthetic origin: {origin!r}")
    if origin == "observed":
        raise ValidationError("observed material is not synthetic")
    parent_ids = _string_list(parents, "parents", non_empty=True)
    if synthetic_id in parent_ids:
        raise ValidationError("synthetic example cannot derive from itself")
    partition_id = _text(partition, "partition")
    requested = _permission_set(permissions)
    parent_records = [_parent_record(store, pid, parent_id) for parent_id in parent_ids]
    for parent in parent_records:
        if parent["partition"] != partition_id:
            raise ValidationError(
                f"cross-partition ancestry: parent {parent['id']} is in "
                f"{parent['partition']!r}, child in {partition_id!r}"
            )
        if "derivation" not in parent["permissions"]:
            raise ValidationError(f"parent {parent['id']} does not permit derivation")
        if parent.get("origin") == "observed" and "derivation" not in parent["permissions"]:
            raise ValidationError("parent does not permit derivation")
    if _protected_partition(store, pid, partition_id):
        raise ValidationError(
            f"protected partition {partition_id} cannot be used for synthetic generation"
        )
    inherited = set(parent_records[0]["permissions"])
    for parent in parent_records[1:]:
        inherited &= set(parent["permissions"])
    unauthorized = sorted(requested - inherited)
    if unauthorized:
        raise ValidationError(f"synthetic permissions exceed inherited permissions: {unauthorized}")
    if origin == "model_generated":
        _text(instructions, "instructions")
        _text(generator_revision, "generator_revision")
    elif instructions is not None:
        _text(instructions, "instructions")
    if generator_revision is not None:
        _text(generator_revision, "generator_revision")
    depth = _synthetic_depth(origin, parent_records, generation_depth)
    content_digest = normalized_digest(content)
    if any(parent.get("content_digest") == content_digest for parent in parent_records):
        raise ValidationError(
            "synthetic content duplicates a parent; every synthetic example must be "
            "distinct from original evidence"
        )
    for original in store.list_records(pid, "originals"):
        if original.get("content_digest") == content_digest:
            raise ValidationError(
                f"synthetic content duplicates original evidence {original['id']}"
            )
    ancestry: set[str] = set()
    for parent in parent_records:
        ancestry.add(parent["id"])
        ancestry.update(parent.get("ancestry", []))
    if synthetic_id in ancestry:
        raise ValidationError("recursive derivation detected in ancestry")
    record = {
        "id": synthetic_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "synthetic",
        "origin": origin,
        "parents": parent_ids,
        "ancestry": sorted(ancestry),
        "generation_depth": depth,
        "generator_revision": generator_revision,
        "instructions": instructions,
        "permissions": sorted(requested),
        "partition": partition_id,
        "content": content,
        "content_digest": content_digest,
        "status": "registered",
    }
    store.put_record(pid, "synthetics", synthetic_id, record)
    return record


def detect_recursive_derivation(store: Any, pid: str) -> list[list[str]]:
    """Return any derivation cycles among synthetic records."""
    records = store.list_records(pid, "synthetics")
    synthetic_ids = {record["id"] for record in records}
    graph: dict[str, list[str]] = {}
    for record in records:
        graph[record["id"]] = [
            parent for parent in record.get("parents", []) if parent in synthetic_ids
        ]
    cycles: list[list[str]] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str, stack: list[str]) -> None:
        if node in visiting:
            start = stack.index(node)
            cycles.append(stack[start:] + [node])
            return
        if node in visited:
            return
        visiting.add(node)
        stack.append(node)
        for child in graph.get(node, []):
            visit(child, stack)
        stack.pop()
        visiting.remove(node)
        visited.add(node)

    for node in sorted(graph):
        visit(node, [])
    return cycles


def detect_prohibited_ancestry(store: Any, pid: str) -> list[dict[str, Any]]:
    """Report prohibited ancestry links: missing parents, cross-partition, protected."""
    issues: list[dict[str, Any]] = []
    protected_ids = {
        record["id"]
        for record in store.list_records(pid, "protected_partitions")
        if record.get("protected")
    }
    originals = {record["id"]: record for record in store.list_records(pid, "originals")}
    synthetics = {record["id"]: record for record in store.list_records(pid, "synthetics")}
    for record in store.list_records(pid, "synthetics"):
        if record.get("partition") in protected_ids:
            issues.append({"synthetic_id": record["id"], "reason": "protected_partition_ancestry"})
        for parent_id in record.get("parents", []):
            parent = synthetics.get(parent_id) or originals.get(parent_id)
            if parent is None:
                issues.append(
                    {
                        "synthetic_id": record["id"],
                        "parent_id": parent_id,
                        "reason": "missing_parent",
                    }
                )
            elif parent.get("partition") != record.get("partition"):
                issues.append(
                    {
                        "synthetic_id": record["id"],
                        "parent_id": parent_id,
                        "reason": "cross_partition_ancestry",
                    }
                )
            elif "derivation" not in parent.get("permissions", []):
                issues.append(
                    {
                        "synthetic_id": record["id"],
                        "parent_id": parent_id,
                        "reason": "parent_lacks_derivation_permission",
                    }
                )
    return issues


def validate_synthetic_use(
    store: Any,
    pid: str,
    synthetic_id: str,
    purpose: str,
) -> dict[str, Any]:
    """Authorise a synthetic example for a purpose and record the validation."""
    if purpose not in KNOWN_PERMISSIONS:
        raise ValidationError(f"unknown synthetic permission: {purpose!r}")
    record = _record(store, pid, "synthetics", synthetic_id)
    reasons: list[str] = []
    if purpose not in record.get("permissions", []):
        reasons.append(f"permission_denied:{purpose}")
    if record.get("origin") == "model_generated":
        if not record.get("instructions"):
            reasons.append("missing_instructions")
        if not record.get("generator_revision"):
            reasons.append("missing_generator_revision")
    if record.get("generation_depth") is None and purpose == "training":
        reasons.append("unknown_generation_depth")
    for original in store.list_records(pid, "originals"):
        if original.get("content_digest") == record["content_digest"]:
            reasons.append(f"duplicate_of_original:{original['id']}")
        else:
            matches = find_near_duplicates(
                [
                    {"id": original["id"], "content": original.get("content")},
                    {"id": synthetic_id, "content": record["content"]},
                ],
                modality=_infer_modality(record["content"]),
                threshold=0.95,
            )
            if matches:
                reasons.append(f"near_duplicate_of_original:{original['id']}")
    if record.get("partition") in {
        item["id"]
        for item in store.list_records(pid, "protected_partitions")
        if item.get("protected")
    }:
        reasons.append("protected_partition")
    latest = [
        item
        for item in store.list_records(pid, "synthetic_validations")
        if item.get("synthetic_id") == synthetic_id
    ]
    validation_id = f"{synthetic_id}--{purpose}--{len(latest) + 1}"
    validation = {
        "id": validation_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "synthetic_validation",
        "synthetic_id": synthetic_id,
        "purpose": purpose,
        "valid": not reasons,
        "reasons": sorted(reasons),
    }
    store.put_record(pid, "synthetic_validations", validation_id, validation)
    if reasons:
        raise ValidationError(f"synthetic {synthetic_id} is not eligible for {purpose}: {reasons}")
    return validation


def _infer_modality(content: Any) -> str:
    if isinstance(content, str):
        return "text"
    if isinstance(content, dict) and "pixels" in content:
        return "image"
    return "structured"


def synthetic_report(store: Any, pid: str) -> dict[str, Any]:
    """Summarise synthetic provenance, diversity and validation outcomes."""
    originals = store.list_records(pid, "originals")
    synthetics = store.list_records(pid, "synthetics")
    validations = store.list_records(pid, "synthetic_validations")
    by_origin: dict[str, int] = {}
    by_depth: dict[str, int] = {}
    digests = set()
    for record in synthetics:
        by_origin[record["origin"]] = by_origin.get(record["origin"], 0) + 1
        depth_key = (
            "unknown" if record.get("generation_depth") is None else str(record["generation_depth"])
        )
        by_depth[depth_key] = by_depth.get(depth_key, 0) + 1
        digests.add(record["content_digest"])
    return {
        "original_count": len(originals),
        "synthetic_count": len(synthetics),
        "by_origin": dict(sorted(by_origin.items())),
        "by_generation_depth": dict(sorted(by_depth.items())),
        "distinct_content_ratio": (len(digests) / len(synthetics)) if synthetics else 0.0,
        "validation_count": len(validations),
        "accepted_validations": sum(1 for item in validations if item["valid"]),
        "rejected_validations": sum(1 for item in validations if not item["valid"]),
        "recursive_cycles": detect_recursive_derivation(store, pid),
        "prohibited_ancestry": detect_prohibited_ancestry(store, pid),
    }


# -- H37: dataset contribution, ablations and learning curves --------------
def _scores_map(value: Any, what: str) -> dict[str, float]:
    if not isinstance(value, dict) or not value:
        raise ValidationError(f"{what} must be a non-empty object")
    result: dict[str, float] = {}
    for key, item in value.items():
        identifier = _text(key, f"{what} item id")
        result[identifier] = _number(item, f"{what}.{identifier}")
    return result


def _require_same_items(baseline: dict[str, float], candidate: dict[str, float]) -> list[str]:
    if set(baseline) != set(candidate):
        raise ValidationError("baseline and candidate results must cover the same evaluation items")
    return sorted(baseline)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _paired_ci95(differences: list[float]) -> list[float] | None:
    count = len(differences)
    if count < 2:
        return None
    mean = _mean(differences)
    variance = sum((item - mean) ** 2 for item in differences) / (count - 1)
    margin = 1.96 * math.sqrt(variance / count)
    return [round(mean - margin, 6), round(mean + margin, 6)]


def _paired_summary(
    baseline_results: dict[str, float], candidate_results: dict[str, float]
) -> dict[str, Any]:
    keys = _require_same_items(baseline_results, candidate_results)
    differences = [candidate_results[key] - baseline_results[key] for key in keys]
    delta = _mean(differences)
    return {
        "n": len(keys),
        "baseline_mean": _mean([baseline_results[key] for key in keys]),
        "candidate_mean": _mean([candidate_results[key] for key in keys]),
        "delta": delta,
        "wins": sum(1 for item in differences if item > 0),
        "losses": sum(1 for item in differences if item < 0),
        "ties": sum(1 for item in differences if item == 0),
        "ci95": _paired_ci95(differences),
    }


def analyze_dataset_change(
    store: Any,
    pid: str,
    change_id: str,
    *,
    baseline_id: str,
    candidate_id: str,
    population_id: str,
    metric: str,
    baseline_results: dict[str, float],
    candidate_results: dict[str, float],
    min_effect: float = 0.0,
) -> dict[str, Any]:
    """Judge whether a dataset change produced a measurable improvement."""
    check_id(change_id, "change id")
    _text(baseline_id, "baseline id")
    _text(candidate_id, "candidate id")
    population = _text(population_id, "population id")
    metric_name = _text(metric, "metric")
    baseline = _scores_map(baseline_results, "baseline_results")
    candidate = _scores_map(candidate_results, "candidate_results")
    threshold = _number(min_effect, "min_effect")
    summary = _paired_summary(baseline, candidate)
    ci = summary["ci95"]
    improved = summary["delta"] > threshold and (ci is None or ci[0] > 0)
    degraded = summary["delta"] < -threshold and (ci is None or ci[1] < 0)
    if improved:
        verdict = "improved"
    elif degraded:
        verdict = "degraded"
    else:
        verdict = "no_measurable_change"
    record = {
        "id": change_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "dataset_change",
        "baseline_id": baseline_id,
        "candidate_id": candidate_id,
        "population_id": population,
        "metric": metric_name,
        "min_effect": threshold,
        "verdict": verdict,
        **summary,
    }
    store.put_record(pid, "dataset_changes", change_id, record)
    return record


def measure_modulation_contribution(
    store: Any,
    pid: str,
    contribution_id: str,
    *,
    baseline_id: str,
    treated_id: str,
    population_id: str,
    metric: str,
    baseline_results: dict[str, float],
    treated_results: dict[str, float],
    acquisition_cost: float,
    training_cost: float,
) -> dict[str, Any]:
    """Measure modulation contribution net of acquisition and training cost."""
    check_id(contribution_id, "contribution id")
    _text(baseline_id, "baseline id")
    _text(treated_id, "treated id")
    population = _text(population_id, "population id")
    metric_name = _text(metric, "metric")
    baseline = _scores_map(baseline_results, "baseline_results")
    treated = _scores_map(treated_results, "treated_results")
    acquisition = _number(acquisition_cost, "acquisition_cost", minimum=0.0)
    training = _number(training_cost, "training_cost", minimum=0.0)
    summary = _paired_summary(baseline, treated)
    total_cost = acquisition + training
    net = summary["delta"] - total_cost
    record = {
        "id": contribution_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "contribution",
        "baseline_id": baseline_id,
        "treated_id": treated_id,
        "population_id": population,
        "metric": metric_name,
        "gross_delta": summary["delta"],
        "acquisition_cost": acquisition,
        "training_cost": training,
        "total_cost": total_cost,
        "net_contribution": net,
        "positive": net > 0,
        **summary,
    }
    store.put_record(pid, "contributions", contribution_id, record)
    return record


def ablation_table(
    store: Any,
    pid: str,
    study_id: str,
    *,
    population_id: str,
    metric: str,
    base_results: dict[str, float],
    arms: list[dict[str, Any]],
    epsilon: float = 0.0,
) -> dict[str, Any]:
    """Classify subset or source-family ablations as contributing, harmful or redundant."""
    check_id(study_id, "study id")
    _text(population_id, "population id")
    metric_name = _text(metric, "metric")
    base = _scores_map(base_results, "base_results")
    tolerance = _number(epsilon, "epsilon", minimum=0.0)
    if not isinstance(arms, (list, tuple)) or not arms:
        raise ValidationError("arms must be a non-empty list")
    seen: set[str] = set()
    rows = []
    harmful = []
    redundant = []
    contributing = []
    base_mean = _mean(list(base.values()))
    for arm in arms:
        if not isinstance(arm, dict):
            raise ValidationError("arms entries must be objects")
        arm_id = _text(arm.get("arm_id"), "arm_id")
        if arm_id in seen:
            raise ValidationError(f"duplicate ablation arm: {arm_id}")
        seen.add(arm_id)
        results = _scores_map(arm.get("results"), f"arms.{arm_id}")
        _require_same_items(base, results)
        arm_mean = _mean([results[key] for key in sorted(results)])
        delta = arm_mean - base_mean
        if delta > tolerance:
            classification = "harmful"
            harmful.append(arm_id)
        elif abs(delta) <= tolerance:
            classification = "redundant"
            redundant.append(arm_id)
        else:
            classification = "contributing"
            contributing.append(arm_id)
        rows.append(
            {
                "arm_id": arm_id,
                "description": arm.get("description", ""),
                "mean": arm_mean,
                "delta": delta,
                "classification": classification,
            }
        )
    rows.sort(key=lambda item: item["arm_id"])
    record = {
        "id": study_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "ablation_study",
        "population_id": population_id,
        "metric": metric_name,
        "base_mean": base_mean,
        "epsilon": tolerance,
        "arms": rows,
        "contributing": sorted(contributing),
        "harmful": sorted(harmful),
        "redundant": sorted(redundant),
    }
    store.put_record(pid, "ablation_studies", study_id, record)
    return record


def learning_curve(
    store: Any,
    pid: str,
    curve_id: str,
    *,
    dataset_id: str,
    population_id: str,
    metric: str,
    points: list[dict[str, Any]],
    epsilon: float = 0.005,
    target_score: float | None = None,
) -> dict[str, Any]:
    """Measure learning-curve gains, saturation and optionally time to target."""
    check_id(curve_id, "curve id")
    _text(dataset_id, "dataset id")
    _text(population_id, "population id")
    metric_name = _text(metric, "metric")
    tolerance = _number(epsilon, "epsilon", minimum=0.0)
    if not isinstance(points, (list, tuple)) or len(points) < 2:
        raise ValidationError("learning curve requires at least two points")
    cleaned = []
    sizes: set[int] = set()
    for point in points:
        if not isinstance(point, dict):
            raise ValidationError("points entries must be objects")
        size = _integer(point.get("size"), "point size")
        if size in sizes:
            raise ValidationError(f"duplicate learning-curve size: {size}")
        sizes.add(size)
        score = _number(point.get("score"), "point score")
        cleaned.append({"size": size, "score": score})
    cleaned.sort(key=lambda item: item["size"])
    gains = [
        cleaned[index]["score"] - cleaned[index - 1]["score"] for index in range(1, len(cleaned))
    ]
    saturating = all(gain <= tolerance for gain in gains[-2:]) if len(gains) >= 2 else False
    saturation_size = None
    for index in range(len(gains)):
        if all(gain <= tolerance for gain in gains[index:]):
            saturation_size = cleaned[index]["size"]
            break
    target_size = None
    if target_score is not None:
        target = _number(target_score, "target_score")
        for point in cleaned:
            if point["score"] >= target:
                target_size = point["size"]
                break
    record = {
        "id": curve_id,
        "schema_version": SCHEMA_VERSION,
        "kind": "learning_curve",
        "dataset_id": dataset_id,
        "population_id": population_id,
        "metric": metric_name,
        "points": cleaned,
        "gains": gains,
        "epsilon": tolerance,
        "saturating": saturating,
        "saturation_size": saturation_size,
        "target_score": target_score,
        "target_size": target_size,
    }
    store.put_record(pid, "learning_curves", curve_id, record)
    return record
