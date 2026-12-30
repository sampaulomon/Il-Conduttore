"""Versioned capability model and traceability (H33).

Capabilities are versioned identifiers with explicit relationships.  Research
objectives/questions, evidence, examples, model roles, benchmarks, releases and
independent evaluation results are linked to a specific capability version via
immutable link records.  Observed change across releases is recorded as metric
deltas, and deprecation/replacement chains are followed when resolving a
capability.  A capability traces from a research objective to an independent
evaluation result only when the required links exist.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from .core import (
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
)

SCHEMA_VERSION = "1.0"

LINK_KINDS: tuple[str, ...] = (
    "objective",
    "question",
    "evidence",
    "example",
    "model_role",
    "benchmark",
    "evaluation",
    "release",
)

RELATIONSHIP_TYPES: tuple[str, ...] = ("requires", "refines", "part_of", "replaces")

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?$")


def parse_version(version: Any) -> tuple[int, int, int]:
    """Parse ``major.minor[.patch]`` into a comparable tuple."""
    if not isinstance(version, str):
        raise ValidationError(f"invalid capability version: {version!r}")
    match = _VERSION_RE.match(version)
    if not match:
        raise ValidationError(f"invalid capability version: {version!r}")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))


def _require_text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _cap_rid(capability_id: str, version: str) -> str:
    return f"{capability_id}.v{version}"


def define_capability(
    store: Store,
    principal: str,
    capability_id: str,
    *,
    version: str,
    name: str,
    description: str,
    relationships: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Define an immutable, versioned capability with typed relationships."""
    check_id(principal, "principal id")
    check_id(capability_id, "capability id")
    parse_version(version)
    _require_text(name, "capability name")
    _require_text(description, "capability description")
    clean_relationships = []
    for relationship in relationships:
        if not isinstance(relationship, Mapping):
            raise ValidationError("capability relationship must be an object")
        rel_type = relationship.get("type")
        if rel_type not in RELATIONSHIP_TYPES:
            raise ValidationError(f"invalid relationship type: {rel_type!r}")
        target_id = check_id(relationship.get("capability_id"), "relationship capability")
        target_version = relationship.get("version")
        parse_version(target_version)
        if target_id == capability_id and target_version == version:
            raise ValidationError("capability cannot relate to itself")
        store.get_record(principal, "capabilities", _cap_rid(target_id, target_version))
        clean_relationships.append(
            {"type": rel_type, "capability_id": target_id, "version": target_version}
        )
    record = {
        "schema_version": SCHEMA_VERSION,
        "capability_id": capability_id,
        "version": version,
        "name": name,
        "description": description,
        "relationships": clean_relationships,
    }
    store.put_record(principal, "capabilities", _cap_rid(capability_id, version), record)
    return record


def get_capability(
    store: Store, principal: str, capability_id: str, version: str
) -> dict[str, Any]:
    """Load a specific capability version."""
    return store.get_record(principal, "capabilities", _cap_rid(capability_id, version))


def list_capabilities(
    store: Store, principal: str, capability_id: str | None = None
) -> list[dict[str, Any]]:
    """List capability records, optionally filtered by identifier."""
    records = store.list_records(principal, "capabilities")
    if capability_id is not None:
        records = [r for r in records if r.get("capability_id") == capability_id]
    records.sort(key=lambda r: (r["capability_id"], parse_version(r["version"])))
    return records


def latest_capability_version(store: Store, principal: str, capability_id: str) -> str:
    """Return the highest defined version of *capability_id*."""
    records = list_capabilities(store, principal, capability_id)
    if not records:
        raise NotFound(f"capability {capability_id}")
    return max(records, key=lambda r: parse_version(r["version"]))["version"]


def _link_rid(capability_id: str, version: str, kind: str, target_id: str) -> str:
    candidate = f"{capability_id}.v{version}.{kind}.{target_id}"
    if len(candidate) <= 80:
        return candidate
    digest = digest_object([capability_id, version, kind, target_id]).split(":", 1)[1]
    return f"link.{digest[:24]}"


def link_capability(
    store: Store,
    principal: str,
    capability_id: str,
    version: str,
    kind: str,
    target_id: str,
    *,
    evidence_refs: Sequence[str] = (),
    label: str = "",
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Link an objective, question, evidence, example, role, benchmark or release."""
    check_id(principal, "principal id")
    get_capability(store, principal, capability_id, version)
    if kind not in LINK_KINDS:
        raise ValidationError(f"invalid capability link kind: {kind!r}")
    check_id(target_id, "link target")
    metadata_dict = dict(metadata or {})
    canonical_json(metadata_dict)
    record = {
        "schema_version": SCHEMA_VERSION,
        "capability_id": capability_id,
        "version": version,
        "kind": kind,
        "target_id": target_id,
        "evidence_refs": [str(ref) for ref in evidence_refs],
        "label": label,
        "metadata": metadata_dict,
    }
    rid = _link_rid(capability_id, version, kind, target_id)
    store.put_record(principal, "capability_links", rid, record)
    return record


def record_capability_evaluation(
    store: Store,
    principal: str,
    evaluation_id: str,
    *,
    capability_id: str,
    version: str,
    benchmark_id: str,
    model_role: str,
    release_id: str,
    metrics: Mapping[str, Any],
    independent: bool,
    evidence_refs: Sequence[str] = (),
    notes: str = "",
) -> dict[str, Any]:
    """Record an evaluation result for a capability version."""
    check_id(principal, "principal id")
    check_id(evaluation_id, "evaluation id")
    get_capability(store, principal, capability_id, version)
    check_id(benchmark_id, "benchmark id")
    check_id(model_role, "model role")
    check_id(release_id, "release id")
    if not isinstance(independent, bool):
        raise ValidationError("independent must be a boolean")
    if not isinstance(metrics, Mapping) or not metrics:
        raise ValidationError("evaluation requires non-empty metrics")
    canonical_json(dict(metrics))
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "capability_id": capability_id,
        "version": version,
        "benchmark_id": benchmark_id,
        "model_role": model_role,
        "release_id": release_id,
        "metrics": dict(metrics),
        "independent": independent,
        "evidence_refs": [str(ref) for ref in evidence_refs],
        "notes": notes,
    }
    store.put_record(principal, "capability_evaluations", evaluation_id, record)
    return record


def record_capability_change(
    store: Store,
    principal: str,
    change_id: str,
    *,
    capability_id: str,
    version: str,
    from_release: str,
    to_release: str,
    metric: str,
    before: float,
    after: float,
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Record an observed capability change between two releases."""
    check_id(principal, "principal id")
    check_id(change_id, "change id")
    get_capability(store, principal, capability_id, version)
    check_id(from_release, "from release")
    check_id(to_release, "to release")
    if from_release == to_release:
        raise ValidationError("capability change requires two distinct releases")
    _require_text(metric, "metric")
    for value, what in ((before, "before"), (after, "after")):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(f"capability change {what} must be numeric")
    delta = after - before
    direction = "increase" if delta > 0 else "decrease" if delta < 0 else "unchanged"
    record = {
        "schema_version": SCHEMA_VERSION,
        "change_id": change_id,
        "capability_id": capability_id,
        "version": version,
        "from_release": from_release,
        "to_release": to_release,
        "metric": metric,
        "before": before,
        "after": after,
        "delta": delta,
        "direction": direction,
        "evidence_refs": [str(ref) for ref in evidence_refs],
        "observed": True,
    }
    store.put_record(principal, "capability_changes", change_id, record)
    return record


def capability_changes(
    store: Store,
    principal: str,
    capability_id: str,
    version: str | None = None,
) -> list[dict[str, Any]]:
    """List recorded changes for a capability (optionally one version)."""
    records = [
        record
        for record in store.list_records(principal, "capability_changes")
        if record.get("capability_id") == capability_id
        and (version is None or record.get("version") == version)
    ]
    records.sort(key=lambda record: record.get("change_id", ""))
    return records


def deprecate_capability(
    store: Store,
    principal: str,
    capability_id: str,
    version: str,
    *,
    deprecated_by: str,
    reason: str,
    replacement: Mapping[str, str] | None = None,
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Deprecate a capability version, optionally naming a replacement."""
    check_id(principal, "principal id")
    get_capability(store, principal, capability_id, version)
    _require_text(deprecated_by, "deprecated_by")
    _require_text(reason, "reason")
    clean_replacement = None
    if replacement is not None:
        if not isinstance(replacement, Mapping):
            raise ValidationError("replacement must be an object")
        replacement_id = check_id(replacement.get("capability_id"), "replacement capability")
        replacement_version = replacement.get("version")
        parse_version(replacement_version)
        if replacement_id == capability_id and replacement_version == version:
            raise ValidationError("capability cannot be replaced by itself")
        store.get_record(principal, "capabilities", _cap_rid(replacement_id, replacement_version))
        clean_replacement = {
            "capability_id": replacement_id,
            "version": replacement_version,
        }
    record = {
        "schema_version": SCHEMA_VERSION,
        "capability_id": capability_id,
        "version": version,
        "deprecated_by": deprecated_by,
        "reason": reason,
        "replacement": clean_replacement,
        "evidence_refs": [str(ref) for ref in evidence_refs],
    }
    store.put_record(principal, "capability_deprecations", _cap_rid(capability_id, version), record)
    return record


def _deprecation_record(
    store: Store, principal: str, capability_id: str, version: str
) -> dict[str, Any] | None:
    if not store.has_record(principal, "capability_deprecations", _cap_rid(capability_id, version)):
        return None
    return store.get_record(principal, "capability_deprecations", _cap_rid(capability_id, version))


def capability_status(
    store: Store,
    principal: str,
    capability_id: str,
    version: str | None = None,
) -> dict[str, Any]:
    """Return active/deprecated status and replacement for a capability version."""
    resolved_version = version or latest_capability_version(store, principal, capability_id)
    get_capability(store, principal, capability_id, resolved_version)
    deprecation = _deprecation_record(store, principal, capability_id, resolved_version)
    return {
        "schema_version": SCHEMA_VERSION,
        "capability_id": capability_id,
        "version": resolved_version,
        "status": "deprecated" if deprecation else "active",
        "deprecation": deprecation,
        "replacement": deprecation.get("replacement") if deprecation else None,
    }


def resolve_capability(
    store: Store,
    principal: str,
    capability_id: str,
    version: str | None = None,
) -> dict[str, Any]:
    """Follow deprecation replacements to the current active capability."""
    current_id = capability_id
    current_version = version or latest_capability_version(store, principal, capability_id)
    visited: set[tuple[str, str]] = set()
    while True:
        key = (current_id, current_version)
        if key in visited:
            raise ValidationError(f"capability replacement cycle at {current_id}@{current_version}")
        visited.add(key)
        record = get_capability(store, principal, current_id, current_version)
        deprecation = _deprecation_record(store, principal, current_id, current_version)
        if deprecation is None:
            return record
        replacement = deprecation.get("replacement")
        if replacement is None:
            raise ValidationError(
                f"capability {current_id}@{current_version} is deprecated without replacement"
            )
        current_id = replacement["capability_id"]
        current_version = replacement["version"]


def trace_capability(
    store: Store,
    principal: str,
    capability_id: str,
    version: str | None = None,
) -> dict[str, Any]:
    """Trace a capability from research objective to independent evaluation."""
    resolved_version = version or latest_capability_version(store, principal, capability_id)
    capability = get_capability(store, principal, capability_id, resolved_version)
    links = [
        record
        for record in store.list_records(principal, "capability_links")
        if record.get("capability_id") == capability_id
        and record.get("version") == resolved_version
    ]
    links.sort(key=lambda record: (record["kind"], record["target_id"]))
    grouped: dict[str, list[str]] = {kind: [] for kind in LINK_KINDS}
    for record in links:
        grouped[record["kind"]].append(record["target_id"])
    evaluations = sorted(
        [
            record
            for record in store.list_records(principal, "capability_evaluations")
            if record.get("capability_id") == capability_id
            and record.get("version") == resolved_version
        ],
        key=lambda record: record["evaluation_id"],
    )
    related = []
    for relationship in capability["relationships"]:
        target = get_capability(
            store,
            principal,
            relationship["capability_id"],
            relationship["version"],
        )
        related.append({"relationship": relationship, "capability": target})
    benchmark_ids = set(grouped["benchmark"])
    model_role_ids = set(grouped["model_role"])
    independent_results = [
        evaluation
        for evaluation in evaluations
        if evaluation["independent"]
        and evaluation["benchmark_id"] in benchmark_ids
        and evaluation["model_role"] in model_role_ids
    ]
    traceable = bool(grouped["objective"]) and bool(independent_results)
    chain: list[dict[str, Any]] = []
    if traceable:
        evaluation = independent_results[0]
        chain = [
            {"kind": "objective", "id": grouped["objective"][0]},
            {"kind": "capability", "id": capability_id, "version": resolved_version},
            {"kind": "benchmark", "id": evaluation["benchmark_id"]},
            {"kind": "model_role", "id": evaluation["model_role"]},
            {"kind": "evaluation", "id": evaluation["evaluation_id"]},
            {"kind": "release", "id": evaluation["release_id"]},
        ]
    status = capability_status(store, principal, capability_id, resolved_version)
    return {
        "schema_version": SCHEMA_VERSION,
        "capability_id": capability_id,
        "version": resolved_version,
        "capability": capability,
        "status": status["status"],
        "deprecation": status["deprecation"],
        "replacement": status["replacement"],
        "related_capabilities": related,
        "links": grouped,
        "evaluations": evaluations,
        "independent_results": independent_results,
        "changes": capability_changes(store, principal, capability_id, resolved_version),
        "traceable": traceable,
        "chain": chain,
    }
