"""Model discovery, qualification, inference and lifecycle contracts.

Implements four work packages of the principal-independent harness:

* H17 (#125): immutable model revisions, approved-catalogue discovery,
  separated licence/deployment rights, reported versus measured capabilities
  and safe weight-cache reuse.
* H18 (#158): registered research roles, cheap probes before full
  qualification, multi-objective comparison and attributable selections.
* H19 (#126): common inference request/result contracts and remote adapters
  driven by injected transports (no network access).
* H38 (#162): candidate/qualified/approved/deprecated/withdrawn lifecycle,
  staged qualification, requalification and retained rejection reasons.

All persisted state goes through :class:`il_conduttore.core.Store`.  The
module imports only ``core`` and the standard library.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .core import (
    AccessDenied,
    Conflict,
    HarnessError,
    NotFound,
    Store,
    ValidationError,
    check_digest,
    check_id,
    digest_object,
    sha256_hex,
)

SCHEMA_VERSION = "1.0"

# Record kinds (lowercase plural slugs, matching the architecture entities).
MODELS = "models"
CATALOGUES = "catalogues"
MODEL_RIGHTS = "model_rights"
MODEL_COMPATIBILITY = "model_compatibility"
CAPABILITIES = "capabilities"
ROLES = "model_roles"
QUALIFICATIONS = "qualifications"
MODEL_REJECTIONS = "model_rejections"
MODEL_SELECTIONS = "model_selections"
MODEL_LIFECYCLE = "model_lifecycle"
INFERENCE_RUNS = "inference_runs"
WEIGHT_CACHE = "weight_cache"
MODEL_ARTIFACTS = "model_artifacts"
DOMAIN_VERIFICATIONS = "domain_verifications"


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def _mapping(value: Any, what: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValidationError(f"{what} must be an object")
    return dict(value)


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _string_list(value: Any, what: str, *, non_empty: bool = False) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what} must be a list")
    items = [_text(item, what) for item in value]
    if non_empty and not items:
        raise ValidationError(f"{what} must not be empty")
    return items


def _no_unknown(value: Mapping[str, Any], allowed: frozenset[str], what: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ValidationError(f"unsupported {what} key(s): {', '.join(unknown)}")


def _canonical_check(value: Any, what: str) -> None:
    try:
        json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{what} is not canonical JSON: {exc}") from exc


def _derived_id(prefix: str, value: str) -> str:
    return f"{prefix}-{sha256_hex(value)[:40]}"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# ---------------------------------------------------------------------------
# H17: immutable model revisions
# ---------------------------------------------------------------------------
REVISION_SPEC_FIELDS = (
    "architecture",
    "publisher",
    "weights",
    "tokenizer",
    "preprocessing",
    "adaptations",
    "runtime",
)
MATERIAL_FIELDS = (
    "architecture",
    "publisher",
    "weights.digest",
    "tokenizer",
    "preprocessing",
    "adaptations",
    "runtime",
)
_RESERVED_REVISION_KEYS = frozenset(
    {
        "licence",
        "license",
        "deployment_conditions",
        "compatibility",
        "performance",
        "measured",
        "measured_performance",
        "reported_capabilities",
        "measured_capabilities",
    }
)
_REVISION_ALLOWED_KEYS = frozenset({"model_id", "revision", "supersedes", *REVISION_SPEC_FIELDS})


def _validate_tokenizer(value: Any) -> dict[str, Any]:
    tokenizer = _mapping(value, "tokenizer")
    _no_unknown(tokenizer, frozenset({"kind", "revision", "digest"}), "tokenizer")
    normalized = {
        "kind": _text(tokenizer.get("kind"), "tokenizer.kind"),
        "revision": _text(tokenizer.get("revision"), "tokenizer.revision"),
    }
    if "digest" in tokenizer:
        normalized["digest"] = check_digest(tokenizer["digest"])
    return normalized


def _validate_weights(value: Any) -> dict[str, Any]:
    weights = _mapping(value, "weights")
    _no_unknown(weights, frozenset({"digest", "format", "size_bytes"}), "weights")
    normalized: dict[str, Any] = {"digest": check_digest(weights.get("digest"))}
    if "format" in weights:
        normalized["format"] = _text(weights["format"], "weights.format")
    if "size_bytes" in weights:
        size = weights["size_bytes"]
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValidationError("weights.size_bytes must be a non-negative integer")
        normalized["size_bytes"] = size
    return normalized


def _validate_adaptations(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError("adaptations must be a list")
    normalized = []
    for index, item in enumerate(value):
        entry = _mapping(item, f"adaptations[{index}]")
        _no_unknown(
            entry,
            frozenset({"kind", "id", "digest", "revision"}),
            f"adaptations[{index}]",
        )
        adapter: dict[str, Any] = {"kind": _text(entry.get("kind"), f"adaptations[{index}].kind")}
        for key in ("id", "revision"):
            if key in entry:
                adapter[key] = _text(entry[key], f"adaptations[{index}].{key}")
        if "digest" in entry:
            adapter["digest"] = check_digest(entry["digest"])
        if "id" not in adapter and "digest" not in adapter:
            raise ValidationError(f"adaptations[{index}] requires id or digest")
        normalized.append(adapter)
    return normalized


def _validate_runtime(value: Any) -> dict[str, Any]:
    runtime = _mapping(value, "runtime")
    _no_unknown(runtime, frozenset({"engine", "engine_versions", "precisions"}), "runtime")
    normalized: dict[str, Any] = {
        "engine": _text(runtime.get("engine"), "runtime.engine"),
        "precisions": _string_list(runtime.get("precisions"), "runtime.precisions", non_empty=True),
    }
    if "engine_versions" in runtime:
        normalized["engine_versions"] = _string_list(
            runtime["engine_versions"], "runtime.engine_versions"
        )
    return normalized


def validate_revision_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalise the fields of an immutable model revision."""
    data = _mapping(spec, "model revision")
    forbidden = _RESERVED_REVISION_KEYS & set(data)
    if forbidden:
        raise ValidationError(
            "model revision must not embed licence, deployment, compatibility or "
            f"performance fields: {', '.join(sorted(forbidden))}"
        )
    _no_unknown(data, _REVISION_ALLOWED_KEYS, "model revision")
    normalized: dict[str, Any] = {
        "model_id": _text(data.get("model_id"), "model_id"),
        "revision": _text(data.get("revision"), "revision"),
        "architecture": _text(data.get("architecture"), "architecture"),
        "publisher": _text(data.get("publisher"), "publisher"),
        "weights": _validate_weights(data.get("weights")),
        "tokenizer": _validate_tokenizer(data.get("tokenizer")),
        "preprocessing": _mapping(data.get("preprocessing"), "preprocessing"),
        "adaptations": _validate_adaptations(data.get("adaptations")),
        "runtime": _validate_runtime(data.get("runtime")),
    }
    if "supersedes" in data:
        normalized["supersedes"] = check_id(data["supersedes"], "supersedes")
    _canonical_check(normalized, "model revision")
    return normalized


def register_model_revision(
    store: Store,
    pid: str,
    revision_id: str,
    spec: Mapping[str, Any],
    *,
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Persist an immutable model revision under ``revision_id``."""
    check_id(revision_id, "model revision id")
    normalized = validate_revision_spec(spec)
    if supersedes is not None:
        check_id(supersedes, "supersedes")
        if "supersedes" in normalized and normalized["supersedes"] != supersedes:
            raise ValidationError("conflicting supersedes values in spec and keyword")
        normalized["supersedes"] = supersedes
    if "supersedes" in normalized:
        if normalized["supersedes"] == revision_id:
            raise ValidationError("a model revision cannot supersede itself")
        previous = get_model_revision(store, pid, normalized["supersedes"])
        if previous["model_id"] != normalized["model_id"]:
            raise ValidationError(
                "a model revision may only supersede a revision of the same model_id"
            )
    record = {"id": revision_id, "schema_version": SCHEMA_VERSION, **normalized}
    return store.put_record(pid, MODELS, revision_id, record)


def get_model_revision(store: Store, pid: str, revision_id: str) -> dict[str, Any]:
    check_id(revision_id, "model revision id")
    return store.get_record(pid, MODELS, revision_id)


def _nested(record: Mapping[str, Any], dotted: str) -> Any:
    value: Any = record
    for part in dotted.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return None
        value = value[part]
    return value


def material_changes(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """Return the identity fields that changed between two revision records."""
    changed = []
    for field_name in MATERIAL_FIELDS:
        old_value = _nested(old, field_name)
        new_value = _nested(new, field_name)
        if digest_object(old_value) != digest_object(new_value):
            changed.append(field_name)
    return changed


# ---------------------------------------------------------------------------
# H17: approved catalogues and candidate discovery
# ---------------------------------------------------------------------------
def _validate_catalogue_entries(entries: Any) -> list[dict[str, Any]]:
    if not isinstance(entries, (list, tuple)) or not entries:
        raise ValidationError("catalogue entries must be a non-empty list")
    normalized = []
    seen = set()
    for index, item in enumerate(entries):
        entry = _mapping(item, f"entries[{index}]")
        _no_unknown(entry, frozenset({"revision_id", "spec"}), f"entries[{index}]")
        revision_id = check_id(entry.get("revision_id"), f"entries[{index}].revision_id")
        if revision_id in seen:
            raise ValidationError(f"duplicate catalogue entry: {revision_id}")
        seen.add(revision_id)
        spec = validate_revision_spec(_mapping(entry.get("spec"), f"entries[{index}].spec"))
        normalized.append({"revision_id": revision_id, "spec": spec})
    return normalized


def register_catalogue(
    store: Store,
    pid: str,
    catalogue_id: str,
    *,
    publisher: str,
    entries: Sequence[Mapping[str, Any]],
    approved: bool = False,
    approved_by: str | None = None,
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Persist a catalogue of candidate model revisions."""
    check_id(catalogue_id, "catalogue id")
    publisher_value = _text(publisher, "publisher")
    if not isinstance(approved, bool):
        raise ValidationError("approved must be a boolean")
    if approved:
        if approved_by is None:
            raise ValidationError("an approved catalogue requires approved_by")
        approver = _text(approved_by, "approved_by")
    else:
        if approved_by is not None:
            raise ValidationError("approved_by is only valid for an approved catalogue")
        approver = None
    normalized_entries = _validate_catalogue_entries(entries)
    record: dict[str, Any] = {
        "id": catalogue_id,
        "schema_version": SCHEMA_VERSION,
        "publisher": publisher_value,
        "approved": approved,
        "approved_by": approver,
        "entries": normalized_entries,
    }
    if supersedes is not None:
        check_id(supersedes, "supersedes")
        previous = get_catalogue(store, pid, supersedes)
        if previous["publisher"] != publisher_value:
            raise ValidationError("a superseding catalogue must share the publisher")
        record["supersedes"] = supersedes
    return store.put_record(pid, CATALOGUES, catalogue_id, record)


def get_catalogue(store: Store, pid: str, catalogue_id: str) -> dict[str, Any]:
    check_id(catalogue_id, "catalogue id")
    return store.get_record(pid, CATALOGUES, catalogue_id)


def approve_catalogue(
    store: Store,
    pid: str,
    proposed_id: str,
    approved_id: str,
    *,
    approved_by: str,
) -> dict[str, Any]:
    """Approve a proposed catalogue by writing a new superseding record."""
    proposed = get_catalogue(store, pid, proposed_id)
    if proposed["approved"]:
        raise ValidationError(f"catalogue {proposed_id} is already approved")
    return register_catalogue(
        store,
        pid,
        approved_id,
        publisher=proposed["publisher"],
        entries=proposed["entries"],
        approved=True,
        approved_by=approved_by,
        supersedes=proposed_id,
    )


def discover_candidates(
    store: Store, pid: str, *, catalogue_id: str | None = None
) -> list[dict[str, Any]]:
    """List candidate revisions from approved catalogues only."""
    if catalogue_id is not None:
        catalogue = get_catalogue(store, pid, catalogue_id)
        if not catalogue["approved"]:
            raise AccessDenied(f"catalogue {catalogue_id} is not approved")
        catalogues = [catalogue]
    else:
        catalogues = [
            record
            for record in store.list_records(pid, CATALOGUES)
            if record.get("approved") is True
        ]
    candidates = []
    for catalogue in catalogues:
        for entry in catalogue["entries"]:
            spec = entry["spec"]
            candidates.append(
                {
                    "catalogue_id": catalogue["id"],
                    "revision_id": entry["revision_id"],
                    "model_id": spec["model_id"],
                    "revision": spec["revision"],
                    "spec_digest": digest_object(spec),
                    "spec": spec,
                }
            )
    candidates.sort(key=lambda item: (item["catalogue_id"], item["revision_id"]))
    return candidates


def resolve_candidate(
    store: Store, pid: str, *, catalogue_id: str, revision_id: str
) -> dict[str, Any]:
    """Resolve a catalogue entry into an immutable model revision record."""
    catalogue = get_catalogue(store, pid, catalogue_id)
    if not catalogue["approved"]:
        raise AccessDenied(f"catalogue {catalogue_id} is not approved")
    check_id(revision_id, "model revision id")
    for entry in catalogue["entries"]:
        if entry["revision_id"] == revision_id:
            return register_model_revision(store, pid, revision_id, entry["spec"])
    raise NotFound(f"candidate {revision_id} in catalogue {catalogue_id}")


# ---------------------------------------------------------------------------
# H17: licence and deployment conditions (separate from compatibility/performance)
# ---------------------------------------------------------------------------
LICENCE_USES = (
    "hosted_use",
    "commercial_use",
    "redistribution",
    "derivative_training",
    "synthetic_data_transfer",
)
DEPLOYMENT_CONDITIONS = (
    "attribution_required",
    "no_rehosting",
    "no_weight_caching",
    "no_synthetic_data_transfer",
    "regional_processing_required",
)
_LICENCE_ALLOWED_KEYS = frozenset({"name", "spdx", "terms_ref", "notes", *LICENCE_USES})


def _validate_licence(licence: Any) -> dict[str, Any]:
    data = _mapping(licence, "licence")
    _no_unknown(data, _LICENCE_ALLOWED_KEYS, "licence")
    normalized: dict[str, Any] = {"name": _text(data.get("name"), "licence.name")}
    for optional in ("spdx", "terms_ref", "notes"):
        if optional in data:
            normalized[optional] = _text(data[optional], f"licence.{optional}")
    for use in LICENCE_USES:
        value = data.get(use)
        if not isinstance(value, bool):
            raise ValidationError(f"licence.{use} must be an explicit boolean")
        normalized[use] = value
    return normalized


def _validate_deployment_conditions(conditions: Any) -> list[str]:
    items = _string_list(conditions, "deployment_conditions")
    for item in items:
        if item not in DEPLOYMENT_CONDITIONS:
            raise ValidationError(f"unsupported deployment condition: {item}")
    if len(set(items)) != len(items):
        raise ValidationError("deployment_conditions must be unique")
    return items


def register_rights(
    store: Store,
    pid: str,
    rights_id: str,
    revision_id: str,
    *,
    licence: Mapping[str, Any],
    deployment_conditions: Sequence[str],
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Persist governing licence and deployment conditions for a revision."""
    check_id(rights_id, "rights record id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    normalized_licence = _validate_licence(licence)
    conditions = _validate_deployment_conditions(deployment_conditions)
    current = current_rights(store, pid, revision_id)
    if supersedes is not None:
        check_id(supersedes, "supersedes")
        if current is None or current["id"] != supersedes:
            raise Conflict("superseding rights must reference the current rights record")
        if rights_id == supersedes:
            raise ValidationError("superseding record requires a new rights record id")
    elif current is not None:
        raise Conflict(f"rights for {revision_id} already exist; pass supersedes={current['id']!r}")
    record: dict[str, Any] = {
        "id": rights_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "licence": normalized_licence,
        "deployment_conditions": conditions,
    }
    if supersedes is not None:
        record["supersedes"] = supersedes
    return store.put_record(pid, MODEL_RIGHTS, rights_id, record)


def current_rights(store: Store, pid: str, revision_id: str) -> dict[str, Any] | None:
    check_id(revision_id, "model revision id")
    records = [
        record
        for record in store.list_records(pid, MODEL_RIGHTS)
        if record.get("revision_id") == revision_id
    ]
    if not records:
        return None
    ids = {record["id"] for record in records}
    superseded = {record["supersedes"] for record in records if record.get("supersedes")}
    if not superseded <= ids:
        raise ValidationError(f"rights chain for {revision_id} references an unknown record")
    heads = [record for record in records if record["id"] not in superseded]
    if len(heads) != 1:
        raise ValidationError(f"rights chain for {revision_id} is not linear")
    return heads[0]


def licence_decision(
    rights: Mapping[str, Any] | None, required_uses: Sequence[str]
) -> tuple[bool, list[str]]:
    """Evaluate mandatory licence and deployment gates; never compensable."""
    uses = _string_list(required_uses, "required_uses")
    for use in uses:
        if use not in LICENCE_USES:
            raise ValidationError(f"unsupported licence use: {use}")
    if rights is None:
        return False, ["rights_missing"]
    licence = _mapping(rights.get("licence"), "licence")
    reasons = [f"licence_denied:{use}" for use in uses if licence.get(use) is not True]
    conditions = rights.get("deployment_conditions", [])
    if "no_rehosting" in conditions and "hosted_use" in uses:
        reasons.append("deployment_condition:no_rehosting")
    return not reasons, reasons


def licence_allows(rights: Mapping[str, Any], use: str) -> bool:
    allowed, _ = licence_decision(rights, [use])
    return allowed


# ---------------------------------------------------------------------------
# H17: effective runtime compatibility and reported vs measured capabilities
# ---------------------------------------------------------------------------
_ENVIRONMENT_REQUIRED = ("engine", "engine_version", "precision", "provider", "provider_revision")
_ENVIRONMENT_ALLOWED = frozenset({*_ENVIRONMENT_REQUIRED, "hardware", "device"})
COMPATIBILITY_STATUSES = ("supported", "unsupported")


def _validate_environment(environment: Any, what: str = "environment") -> dict[str, Any]:
    data = _mapping(environment, what)
    _no_unknown(data, _ENVIRONMENT_ALLOWED, what)
    normalized = {key: _text(data.get(key), f"{what}.{key}") for key in _ENVIRONMENT_REQUIRED}
    for optional in ("hardware", "device"):
        if optional in data:
            normalized[optional] = _text(data[optional], f"{what}.{optional}")
    return normalized


def register_compatibility(
    store: Store,
    pid: str,
    compatibility_id: str,
    revision_id: str,
    *,
    environment: Mapping[str, Any],
    status: str,
    reason_codes: Sequence[str] = (),
    evidence_ref: str | None = None,
) -> dict[str, Any]:
    """Record effective runtime support of a revision in a concrete environment."""
    check_id(compatibility_id, "compatibility id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    if status not in COMPATIBILITY_STATUSES:
        raise ValidationError(f"unsupported compatibility status: {status}")
    normalized_environment = _validate_environment(environment)
    reasons = _string_list(reason_codes, "reason_codes")
    if status == "unsupported" and not reasons:
        raise ValidationError("unsupported compatibility requires reason_codes")
    record: dict[str, Any] = {
        "id": compatibility_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "environment": normalized_environment,
        "status": status,
        "reason_codes": reasons,
    }
    if evidence_ref is not None:
        record["evidence_ref"] = _text(evidence_ref, "evidence_ref")
    return store.put_record(pid, MODEL_COMPATIBILITY, compatibility_id, record)


def record_reported_capability(
    store: Store,
    pid: str,
    capability_id: str,
    revision_id: str,
    *,
    capability: str,
    value: Any,
    source: str | Mapping[str, Any],
) -> dict[str, Any]:
    """Record a publisher-reported capability; never treated as measured."""
    check_id(capability_id, "capability id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    name = _text(capability, "capability")
    if value is None:
        raise ValidationError("capability value must not be null")
    _canonical_check(value, "capability value")
    if isinstance(source, Mapping):
        source_value: Any = _mapping(source, "source")
        if not source_value:
            raise ValidationError("capability source must not be empty")
        _canonical_check(source_value, "capability source")
    else:
        source_value = _text(source, "source")
    record = {
        "id": capability_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "capability": name,
        "status": "reported",
        "value": value,
        "source": source_value,
    }
    return store.put_record(pid, CAPABILITIES, capability_id, record)


def record_measured_capability(
    store: Store,
    pid: str,
    capability_id: str,
    revision_id: str,
    *,
    capability: str,
    value: Any,
    qualification_id: str,
    environment: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a measured capability tied to a stored qualification record."""
    check_id(capability_id, "capability id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    qualification_ref = check_id(qualification_id, "qualification id")
    qualification = store.get_record(pid, QUALIFICATIONS, qualification_ref)
    if qualification.get("revision_id") != revision_id:
        raise ValidationError("capability qualification belongs to another revision")
    name = _text(capability, "capability")
    if value is None:
        raise ValidationError("capability value must not be null")
    _canonical_check(value, "capability value")
    stored_environment = qualification["environment"]
    if environment is not None:
        provided = _validate_environment(environment)
        if provided != stored_environment:
            raise ValidationError(
                "measured capability environment must match the qualification environment"
            )
    record = {
        "id": capability_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "capability": name,
        "status": "measured",
        "value": value,
        "environment": dict(stored_environment),
        "evidence": {"kind": "qualification", "qualification_id": qualification_ref},
    }
    return store.put_record(pid, CAPABILITIES, capability_id, record)


def capabilities_for(store: Store, pid: str, revision_id: str) -> dict[str, list[dict[str, Any]]]:
    """Return reported and measured capabilities as separate lists."""
    check_id(revision_id, "model revision id")
    records = [
        record
        for record in store.list_records(pid, CAPABILITIES)
        if record.get("revision_id") == revision_id
    ]
    reported = sorted(
        (record for record in records if record.get("status") == "reported"),
        key=lambda record: record["id"],
    )
    measured = sorted(
        (record for record in records if record.get("status") == "measured"),
        key=lambda record: record["id"],
    )
    return {"reported": reported, "measured": measured}


def measured_capability(
    store: Store, pid: str, revision_id: str, capability: str
) -> dict[str, Any] | None:
    for record in capabilities_for(store, pid, revision_id)["measured"]:
        if record.get("capability") == capability:
            return record
    return None


# ---------------------------------------------------------------------------
# H17: safe weight-cache reuse
# ---------------------------------------------------------------------------
def _cache_record_id(revision_id: str) -> str:
    return _derived_id("wc", revision_id)


def cache_weights(
    store: Store, pid: str, revision_id: str, payload: bytes | bytearray
) -> dict[str, Any]:
    """Store a verified weight payload in the principal-scoped cache."""
    revision_id = check_id(revision_id, "model revision id")
    revision = get_model_revision(store, pid, revision_id)
    if not isinstance(payload, (bytes, bytearray)):
        raise ValidationError("weights payload must be bytes")
    raw = bytes(payload)
    if not raw:
        raise ValidationError("weights payload must not be empty")
    expected = revision["weights"]["digest"]
    digest = f"sha256:{sha256_hex(raw)}"
    if digest != expected:
        raise ValidationError(
            f"weights payload digest {digest} does not match revision digest {expected}"
        )
    store.put_blob(pid, raw)
    cache_id = _cache_record_id(revision_id)
    record = {
        "id": cache_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "model_id": revision["model_id"],
        "revision": revision["revision"],
        "digest": expected,
        "size_bytes": len(raw),
    }
    return store.put_record(pid, WEIGHT_CACHE, cache_id, record)


def weight_cache_entry(store: Store, pid: str, revision_id: str) -> dict[str, Any] | None:
    check_id(revision_id, "model revision id")
    try:
        return store.get_record(pid, WEIGHT_CACHE, _cache_record_id(revision_id))
    except NotFound:
        return None


def reuse_cached_weights(
    store: Store,
    pid: str,
    revision_id: str,
    *,
    required_use: str = "hosted_use",
    require_approved: bool = False,
    provider_revision: str | None = None,
) -> bytes:
    """Reuse cached weights only after identity, integrity and rights checks."""
    revision_id = check_id(revision_id, "model revision id")
    if required_use not in LICENCE_USES:
        raise ValidationError(f"unsupported licence use: {required_use}")
    revision = get_model_revision(store, pid, revision_id)
    entry = store.get_record(pid, WEIGHT_CACHE, _cache_record_id(revision_id))
    expected = revision["weights"]["digest"]
    if (
        entry.get("revision_id") != revision_id
        or entry.get("model_id") != revision["model_id"]
        or entry.get("revision") != revision["revision"]
        or entry.get("digest") != expected
    ):
        raise ValidationError(f"weight cache entry for {revision_id} is stale")
    rights = current_rights(store, pid, revision_id)
    allowed, reasons = licence_decision(rights, [required_use])
    if not allowed:
        raise AccessDenied(f"weight cache reuse denied for {revision_id}: {', '.join(reasons)}")
    assert rights is not None
    if "no_weight_caching" in rights.get("deployment_conditions", []):
        raise AccessDenied(f"deployment conditions prohibit weight caching for {revision_id}")
    if require_approved:
        target_provider = provider_revision
        if target_provider is None:
            raise ValidationError("require_approved needs a provider_revision")
        head = current_lifecycle(
            store,
            pid,
            revision_id=revision_id,
            role=_approved_role_for(store, pid, revision_id, target_provider),
            provider_revision=target_provider,
        )
        if head is None or head["state"] != "approved":
            raise AccessDenied(f"{revision_id} is not approved for provider {target_provider}")
    if not store.has_blob(pid, expected):
        raise ValidationError(f"cached weights blob is missing for {revision_id}")
    payload = store.get_blob(pid, expected)
    if len(payload) != entry.get("size_bytes") or f"sha256:{sha256_hex(payload)}" != expected:
        raise ValidationError(f"cached weights payload failed integrity check for {revision_id}")
    return payload


def _approved_role_for(store: Store, pid: str, revision_id: str, provider_revision: str) -> str:
    roles = sorted(
        {
            record["role"]
            for record in store.list_records(pid, MODEL_LIFECYCLE)
            if record.get("revision_id") == revision_id
            and record.get("provider_revision") == provider_revision
        }
    )
    if not roles:
        raise ValidationError(f"no lifecycle records exist for {revision_id}")
    return roles[0]


# ---------------------------------------------------------------------------
# H18: research roles
# ---------------------------------------------------------------------------
ROLE_NAMES = (
    "extraction",
    "embeddings",
    "research",
    "generation",
    "critique",
    "teacher",
    "verifier",
    "deployment",
)


def register_role(
    store: Store,
    pid: str,
    role: str,
    *,
    downstream_decision: str,
    protected_behaviors: Sequence[str],
    description: str | None = None,
) -> dict[str, Any]:
    """Register a research role with its downstream decision and safeguards."""
    if role not in ROLE_NAMES:
        raise ValidationError(f"unsupported model role: {role}")
    decision = _text(downstream_decision, "downstream_decision")
    behaviors = _string_list(protected_behaviors, "protected_behaviors", non_empty=True)
    if len(set(behaviors)) != len(behaviors):
        raise ValidationError("protected_behaviors must be unique")
    record: dict[str, Any] = {
        "id": role,
        "schema_version": SCHEMA_VERSION,
        "role": role,
        "downstream_decision": decision,
        "protected_behaviors": behaviors,
    }
    if description is not None:
        record["description"] = _text(description, "description")
    return store.put_record(pid, ROLES, role, record)


def get_role(store: Store, pid: str, role: str) -> dict[str, Any]:
    if role not in ROLE_NAMES:
        raise ValidationError(f"unsupported model role: {role}")
    return store.get_record(pid, ROLES, role)


# ---------------------------------------------------------------------------
# H18: staged qualification records
# ---------------------------------------------------------------------------
DIMENSIONS = ("quality", "resources", "latency", "cost", "adaptability")
QUALIFICATION_STAGES = ("probe", "full")
QUALIFICATION_STATUSES = ("passed", "failed")
QUALIFICATION_EVIDENCE_KINDS = (
    "qualification_probe",
    "controlled_experiment",
    "paired_evaluation",
)
NON_QUALIFYING_EVIDENCE_KINDS = ("descriptive_baseline", "smoke_run")
_PRESENTATION_ALLOWED = frozenset(
    {"template", "prompt", "system_prompt", "examples", "format", "sampling"}
)


def _validate_tokenizer_ref(value: Any) -> str | dict[str, Any]:
    if isinstance(value, str):
        return _text(value, "tokenizer")
    data = _mapping(value, "tokenizer")
    if not data:
        raise ValidationError("tokenizer must not be empty")
    _canonical_check(data, "tokenizer")
    return data


def _validate_presentation(presentation: Any) -> dict[str, Any]:
    data = _mapping(presentation, "presentation")
    _no_unknown(data, _PRESENTATION_ALLOWED, "presentation")
    normalized: dict[str, Any] = {}
    for key in ("template", "prompt", "system_prompt", "format"):
        if key in data:
            normalized[key] = _text(data[key], f"presentation.{key}")
    if "template" not in normalized and "prompt" not in normalized:
        raise ValidationError("presentation requires a prompt or template")
    if "examples" in data:
        _canonical_check(data["examples"], "presentation.examples")
        normalized["examples"] = data["examples"]
    if "sampling" in data:
        normalized["sampling"] = _mapping(data["sampling"], "presentation.sampling")
        _canonical_check(normalized["sampling"], "presentation.sampling")
    return normalized


def _validate_evidence(evidence: Any) -> list[dict[str, Any]]:
    if not isinstance(evidence, (list, tuple)) or not evidence:
        raise ValidationError("evidence must be a non-empty list")
    normalized = []
    for index, item in enumerate(evidence):
        entry = _mapping(item, f"evidence[{index}]")
        _no_unknown(entry, frozenset({"kind", "ref", "notes"}), f"evidence[{index}]")
        kind = _text(entry.get("kind"), f"evidence[{index}].kind")
        if kind in NON_QUALIFYING_EVIDENCE_KINDS:
            raise ValidationError(f"evidence kind {kind!r} cannot establish qualification")
        if kind not in QUALIFICATION_EVIDENCE_KINDS:
            raise ValidationError(f"unsupported evidence kind: {kind}")
        item_record: dict[str, Any] = {
            "kind": kind,
            "ref": _text(entry.get("ref"), f"evidence[{index}].ref"),
        }
        if "notes" in entry:
            item_record["notes"] = _text(entry["notes"], f"evidence[{index}].notes")
        normalized.append(item_record)
    return normalized


def _validate_measurements(measurements: Any) -> dict[str, dict[str, Any]]:
    data = _mapping(measurements, "measurements")
    _no_unknown(data, frozenset(DIMENSIONS), "measurements")
    normalized: dict[str, dict[str, Any]] = {}
    for dimension, item in data.items():
        entry = _mapping(item, f"measurements.{dimension}")
        _no_unknown(
            entry,
            frozenset({"metric", "value", "direction", "units", "notes"}),
            f"measurements.{dimension}",
        )
        value = entry.get("value")
        if isinstance(value, bool):
            pass
        elif _is_number(value):
            if not math.isfinite(float(value)):
                raise ValidationError(f"measurements.{dimension}.value must be finite")
        else:
            raise ValidationError(f"measurements.{dimension}.value must be numeric or boolean")
        direction = entry.get("direction", "higher_is_better")
        if direction not in ("higher_is_better", "lower_is_better"):
            raise ValidationError(f"invalid direction for measurements.{dimension}")
        normalized_entry: dict[str, Any] = {
            "metric": _text(entry.get("metric"), f"measurements.{dimension}.metric"),
            "value": value,
            "direction": direction,
        }
        for optional in ("units", "notes"):
            if optional in entry:
                normalized_entry[optional] = _text(
                    entry[optional], f"measurements.{dimension}.{optional}"
                )
        normalized[dimension] = normalized_entry
    return normalized


def record_qualification(
    store: Store,
    pid: str,
    qualification_id: str,
    *,
    revision_id: str,
    role: str,
    stage: str,
    status: str,
    capability_measured: str,
    tokenizer: str | Mapping[str, Any],
    presentation: Mapping[str, Any],
    environment: Mapping[str, Any],
    evidence: Sequence[Mapping[str, Any]],
    measurements: Mapping[str, Any] | None = None,
    protected_behaviors: Mapping[str, bool] | None = None,
    limitations: Sequence[str] = (),
    reasons: Sequence[str] = (),
) -> dict[str, Any]:
    """Record a probe or full qualification for a registered role."""
    check_id(qualification_id, "qualification id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    role_record = get_role(store, pid, role)
    if stage not in QUALIFICATION_STAGES:
        raise ValidationError(f"unsupported qualification stage: {stage}")
    if status not in QUALIFICATION_STATUSES:
        raise ValidationError(f"unsupported qualification status: {status}")
    capability = _text(capability_measured, "capability_measured")
    tokenizer_value = _validate_tokenizer_ref(tokenizer)
    presentation_value = _validate_presentation(presentation)
    environment_value = _validate_environment(environment)
    evidence_value = _validate_evidence(evidence)
    measurements_value = _validate_measurements(measurements or {})
    limitations_value = _string_list(limitations, "limitations")
    reasons_value = _string_list(reasons, "reasons")
    if status == "failed" and not reasons_value:
        raise ValidationError("a failed qualification requires reasons")
    behaviors_value: dict[str, bool] = {}
    if protected_behaviors is not None:
        behaviors = _mapping(protected_behaviors, "protected_behaviors")
        for key, value in behaviors.items():
            _text(key, "protected behavior name")
            if not isinstance(value, bool):
                raise ValidationError(f"protected behavior {key!r} must be boolean")
        behaviors_value = dict(behaviors)
    if stage == "full":
        required_behaviors = set(role_record["protected_behaviors"])
        if set(behaviors_value) != required_behaviors:
            missing = sorted(required_behaviors - set(behaviors_value))
            extra = sorted(set(behaviors_value) - required_behaviors)
            raise ValidationError(
                f"full qualification must evaluate every role protected behavior "
                f"(missing={missing}, extra={extra})"
            )
        probes = [
            record
            for record in qualifications_for(
                store, pid, revision_id, role=role, stage="probe", status="passed"
            )
            if record["capability_measured"] == capability
            and record["environment"]["provider"] == environment_value["provider"]
            and record["environment"]["provider_revision"] == environment_value["provider_revision"]
        ]
        if not probes:
            raise ValidationError(
                "full qualification requires a passed probe for the same revision, "
                "role, capability and provider revision"
            )
        probe_ids = {record["id"] for record in probes}
        cited = [
            entry
            for entry in evidence_value
            if entry["kind"] == "qualification_probe" and entry["ref"] in probe_ids
        ]
        if not cited:
            raise ValidationError("full qualification evidence must cite the passed probe")
        if status == "passed" and "quality" not in measurements_value:
            raise ValidationError("a passed full qualification requires a quality measurement")
    record: dict[str, Any] = {
        "id": qualification_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "role": role,
        "stage": stage,
        "status": status,
        "capability_measured": capability,
        "tokenizer": tokenizer_value,
        "presentation": presentation_value,
        "environment": environment_value,
        "measurements": measurements_value,
        "evidence": evidence_value,
        "protected_behaviors": behaviors_value,
        "limitations": limitations_value,
        "reasons": reasons_value,
    }
    return store.put_record(pid, QUALIFICATIONS, qualification_id, record)


def qualifications_for(
    store: Store,
    pid: str,
    revision_id: str,
    *,
    role: str | None = None,
    stage: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    check_id(revision_id, "model revision id")
    records = []
    for record in store.list_records(pid, QUALIFICATIONS):
        if record.get("revision_id") != revision_id:
            continue
        if role is not None and record.get("role") != role:
            continue
        if stage is not None and record.get("stage") != stage:
            continue
        if status is not None and record.get("status") != status:
            continue
        records.append(record)
    records.sort(key=lambda record: record["id"])
    return records


def latest_passed_full_qualification(
    store: Store,
    pid: str,
    revision_id: str,
    role: str,
    *,
    provider_revision: str | None = None,
    capability: str | None = None,
) -> dict[str, Any] | None:
    matches = []
    for record in qualifications_for(
        store, pid, revision_id, role=role, stage="full", status="passed"
    ):
        if (
            provider_revision is not None
            and record["environment"].get("provider_revision") != provider_revision
        ):
            continue
        if capability is not None and record["capability_measured"] != capability:
            continue
        matches.append(record)
    if not matches:
        return None
    return matches[-1]


# ---------------------------------------------------------------------------
# H18: multi-objective comparison and attributable selection
# ---------------------------------------------------------------------------
def compare_candidates(
    store: Store,
    pid: str,
    role: str,
    revision_ids: Sequence[str],
    *,
    required_uses: Sequence[str] = ("hosted_use",),
) -> list[dict[str, Any]]:
    """Compare candidates across all six dimensions without one aggregate score."""
    get_role(store, pid, role)
    uses = _string_list(required_uses, "required_uses")
    for use in uses:
        if use not in LICENCE_USES:
            raise ValidationError(f"unsupported licence use: {use}")
    if not isinstance(revision_ids, (list, tuple)) or not revision_ids:
        raise ValidationError("revision_ids must be a non-empty sequence")
    seen = set()
    results = []
    for raw_id in revision_ids:
        revision_id = check_id(raw_id, "model revision id")
        if revision_id in seen:
            raise ValidationError(f"duplicate candidate revision: {revision_id}")
        seen.add(revision_id)
        revision = get_model_revision(store, pid, revision_id)
        rights = current_rights(store, pid, revision_id)
        qualification = latest_passed_full_qualification(store, pid, revision_id, role)
        gate_failures: list[str] = []
        rights_allowed, rights_reasons = licence_decision(rights, uses)
        if not rights_allowed:
            gate_failures.extend(rights_reasons)
        if qualification is None:
            probes = qualifications_for(
                store, pid, revision_id, role=role, stage="probe", status="passed"
            )
            gate_failures.append(
                "full_qualification_required" if probes else "qualification_missing"
            )
        else:
            for behavior, passed in sorted(qualification["protected_behaviors"].items()):
                if not passed:
                    gate_failures.append(f"protected_behavior_failed:{behavior}")
        dimensions: dict[str, dict[str, Any]] = {}
        for dimension in DIMENSIONS:
            if qualification is not None and dimension in qualification["measurements"]:
                measurement = qualification["measurements"][dimension]
                dimensions[dimension] = {
                    "status": "measured",
                    "metric": measurement["metric"],
                    "value": measurement["value"],
                    "direction": measurement["direction"],
                    "units": measurement.get("units"),
                    "qualification_id": qualification["id"],
                }
            else:
                dimensions[dimension] = {"status": "unavailable"}
        if rights is None:
            dimensions["licence"] = {"status": "unavailable", "required_uses": uses}
        else:
            dimensions["licence"] = {
                "status": "permitted" if rights_allowed else "denied",
                "required_uses": uses,
                "rights_id": rights["id"],
                "licence_name": rights["licence"]["name"],
                "uses": {use: rights["licence"][use] for use in LICENCE_USES},
                "deployment_conditions": list(rights["deployment_conditions"]),
            }
        evidence_refs = []
        if qualification is not None:
            evidence_refs.append(qualification["id"])
        if rights is not None:
            evidence_refs.append(rights["id"])
        results.append(
            {
                "revision_id": revision_id,
                "model_id": revision["model_id"],
                "revision": revision["revision"],
                "role": role,
                "eligible": not gate_failures,
                "gate_failures": gate_failures,
                "dimensions": dimensions,
                "evidence_refs": evidence_refs,
                "limitations": list(qualification["limitations"])
                if qualification is not None
                else [],
                "qualification_id": qualification["id"] if qualification is not None else None,
                "rights_id": rights["id"] if rights is not None else None,
            }
        )
    return results


def _numeric_measurement(measurement: Mapping[str, Any]) -> float:
    value = measurement["value"]
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    return float(value)


def _dominates(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    left_dimensions = left["dimensions"]
    right_dimensions = right["dimensions"]
    shared = [
        dimension
        for dimension in DIMENSIONS
        if left_dimensions[dimension]["status"] == "measured"
        and right_dimensions[dimension]["status"] == "measured"
    ]
    if not shared:
        return False
    strictly_better = False
    for dimension in shared:
        left_measurement = left_dimensions[dimension]
        right_measurement = right_dimensions[dimension]
        left_value = _numeric_measurement(left_measurement)
        right_value = _numeric_measurement(right_measurement)
        if left_measurement["direction"] == "lower_is_better":
            better = left_value < right_value
            worse = left_value > right_value
        else:
            better = left_value > right_value
            worse = left_value < right_value
        if worse:
            return False
        if better:
            strictly_better = True
    return strictly_better


def pareto_front(candidates: Sequence[Mapping[str, Any]]) -> list[str]:
    """Return eligible revision ids not dominated on any shared measured dimension."""
    eligible = [candidate for candidate in candidates if candidate.get("eligible")]
    front = []
    for candidate in eligible:
        dominated = any(
            _dominates(other, candidate) for other in eligible if other is not candidate
        )
        if not dominated:
            front.append(candidate["revision_id"])
    return front


def create_selection(
    store: Store,
    pid: str,
    selection_id: str,
    *,
    role: str,
    revision_ids: Sequence[str],
    decision_rule: str,
    selected: str | None = None,
    required_uses: Sequence[str] = ("hosted_use",),
    limitations: Sequence[str] = (),
    reconsideration_conditions: Sequence[str] = (),
) -> dict[str, Any]:
    """Publish non-dominated alternatives and an attributable selection."""
    check_id(selection_id, "selection id")
    get_role(store, pid, role)
    rule = _text(decision_rule, "decision_rule")
    limitations_value = _string_list(limitations, "limitations")
    reconsideration_value = _string_list(reconsideration_conditions, "reconsideration_conditions")
    comparisons = compare_candidates(store, pid, role, revision_ids, required_uses=required_uses)
    non_dominated = pareto_front(comparisons)
    by_id = {candidate["revision_id"]: candidate for candidate in comparisons}
    if selected is not None:
        check_id(selected, "selected revision id")
        if selected not in by_id:
            raise ValidationError("selected revision is not part of the comparison")
        if not by_id[selected]["eligible"]:
            raise ValidationError(
                "cannot select an ineligible candidate: "
                + ", ".join(by_id[selected]["gate_failures"])
            )
        if selected not in non_dominated:
            raise ValidationError(
                "cannot select a dominated candidate; amend the decision rule or evidence"
            )
    for candidate in comparisons:
        if candidate["eligible"] and not candidate["evidence_refs"]:
            raise ValidationError("eligible candidate lacks attributable evidence")
    rejections = {
        candidate["revision_id"]: {
            "gate_failures": list(candidate["gate_failures"]),
            "evidence_refs": list(candidate["evidence_refs"]),
            "limitations": list(candidate["limitations"]),
        }
        for candidate in comparisons
        if not candidate["eligible"]
    }
    record = {
        "id": selection_id,
        "schema_version": SCHEMA_VERSION,
        "role": role,
        "decision_rule": rule,
        "revision_ids": [candidate["revision_id"] for candidate in comparisons],
        "selected": selected,
        "non_dominated": non_dominated,
        "comparisons": comparisons,
        "rejections": rejections,
        "limitations": limitations_value,
        "reconsideration_conditions": reconsideration_value,
    }
    return store.put_record(pid, MODEL_SELECTIONS, selection_id, record)


def record_rejection(
    store: Store,
    pid: str,
    rejection_id: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
    reasons: Sequence[str],
    reconsideration_conditions: Sequence[str],
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Retain limitations, rejection reasons and reconsideration conditions."""
    check_id(rejection_id, "rejection id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    get_role(store, pid, role)
    provider = _text(provider_revision, "provider_revision")
    reasons_value = _string_list(reasons, "reasons", non_empty=True)
    reconsider_value = _string_list(
        reconsideration_conditions, "reconsideration_conditions", non_empty=True
    )
    refs = _string_list(evidence_refs, "evidence_refs", non_empty=True)
    for ref in refs:
        if not (
            store.has_record(pid, QUALIFICATIONS, ref) or store.has_record(pid, CAPABILITIES, ref)
        ):
            raise ValidationError(f"unknown rejection evidence reference: {ref}")
    record = {
        "id": rejection_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "role": role,
        "provider_revision": provider,
        "reasons": reasons_value,
        "reconsideration_conditions": reconsider_value,
        "evidence_refs": refs,
    }
    return store.put_record(pid, MODEL_REJECTIONS, rejection_id, record)


def rejections_for(
    store: Store,
    pid: str,
    *,
    revision_id: str | None = None,
    role: str | None = None,
) -> list[dict[str, Any]]:
    records = []
    for record in store.list_records(pid, MODEL_REJECTIONS):
        if revision_id is not None and record.get("revision_id") != revision_id:
            continue
        if role is not None and record.get("role") != role:
            continue
        records.append(record)
    records.sort(key=lambda record: record["id"])
    return records


# ---------------------------------------------------------------------------
# H19: common inference contracts and errors
# ---------------------------------------------------------------------------
class InferenceError(HarnessError):
    """Base class for inference adapter failures."""


class InferenceTimeout(InferenceError):
    """The backend call exceeded its timeout budget."""


class InferenceCancelled(InferenceError):
    """The caller or transport cancelled the request."""


class InferenceBackendError(InferenceError):
    """A transport or provider reported an explicit backend error."""

    def __init__(self, code: str, message: str = "", *, retryable: bool = False) -> None:
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message
        self.retryable = retryable


class InferenceProtocolError(InferenceError):
    """The transport response violates the inference contract."""


class InferenceIdentityError(InferenceProtocolError):
    """The response model, revision or provider revision is not the requested one."""


class UnsupportedParameterError(ValidationError):
    """A request parameter is not supported by the selected backend."""


class UnsupportedTaskError(ValidationError):
    """A request task is not supported by the selected backend."""


class UnsupportedCapabilityError(ValidationError):
    """Declared model capabilities cannot satisfy the requested task or feature."""


class TransportError(HarnessError):
    """An injected transport failure with explicit error semantics."""

    def __init__(self, code: str, message: str = "", *, retryable: bool = False) -> None:
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code
        self.message = message
        self.retryable = retryable


class LocalExecutionUnavailable(HarnessError):
    """Local adapters are contracts only; model execution is forbidden here."""


class CancelToken:
    """Simple cooperative cancellation token forwarded to transports."""

    def __init__(self) -> None:
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled

    def raise_if_cancelled(self) -> None:
        if self._cancelled:
            raise InferenceCancelled("inference request cancelled")


TASKS = ("text", "image", "embedding", "structured", "multimodal")
STREAMABLE_TASKS = frozenset({"text", "structured"})
DEFAULT_SAMPLING = frozenset({"temperature", "top_p", "max_tokens", "stop", "seed"})
_JSON_TYPES = {
    "object": lambda value: isinstance(value, Mapping),
    "array": lambda value: isinstance(value, (list, tuple)),
    "string": lambda value: isinstance(value, str),
    "number": lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
    "boolean": lambda value: isinstance(value, bool),
    "null": lambda value: value is None,
}


def _validate_schema(schema: Any) -> dict[str, Any]:
    data = _mapping(schema, "schema")
    if not data:
        raise ValidationError("structured schema must not be empty")
    if "type" in data and data["type"] not in _JSON_TYPES:
        raise ValidationError(f"unsupported schema type: {data['type']}")
    if "required" in data:
        _string_list(data["required"], "schema.required")
    if "properties" in data:
        properties = _mapping(data["properties"], "schema.properties")
        for key, spec in properties.items():
            _text(key, "schema property name")
            prop = _mapping(spec, f"schema.properties.{key}")
            if "type" in prop and prop["type"] not in _JSON_TYPES:
                raise ValidationError(f"unsupported schema property type for {key}")
    _canonical_check(data, "schema")
    return data


def _validate_text_input(inputs: Mapping[str, Any]) -> None:
    _no_unknown(inputs, frozenset({"prompt", "messages"}), "text inputs")
    has_prompt = "prompt" in inputs
    has_messages = "messages" in inputs
    if has_prompt == has_messages:
        raise ValidationError("text input requires exactly one of prompt or messages")
    if has_prompt:
        if not isinstance(inputs["prompt"], str) or not inputs["prompt"]:
            raise ValidationError("prompt must be a non-empty string")
        return
    messages = inputs["messages"]
    if not isinstance(messages, (list, tuple)) or not messages:
        raise ValidationError("messages must be a non-empty list")
    for index, message in enumerate(messages):
        item = _mapping(message, f"messages[{index}]")
        _no_unknown(item, frozenset({"role", "content"}), f"messages[{index}]")
        _text(item.get("role"), f"messages[{index}].role")
        content = item.get("content")
        if not isinstance(content, str) or not content:
            raise ValidationError(f"messages[{index}].content must be a non-empty string")


def _validate_inputs(task: str, inputs: Mapping[str, Any]) -> None:
    if task == "text":
        _validate_text_input(inputs)
        return
    if task == "image":
        _no_unknown(inputs, frozenset({"image", "prompt"}), "image inputs")
        image = inputs.get("image")
        if not isinstance(image, str) or not image:
            raise ValidationError("image input requires a non-empty image reference")
        if "prompt" in inputs and (not isinstance(inputs["prompt"], str) or not inputs["prompt"]):
            raise ValidationError("image prompt must be a non-empty string")
        return
    if task == "embedding":
        _no_unknown(inputs, frozenset({"texts"}), "embedding inputs")
        texts = inputs.get("texts")
        if not isinstance(texts, (list, tuple)) or not texts:
            raise ValidationError("embedding input requires a non-empty list of texts")
        for index, text in enumerate(texts):
            if not isinstance(text, str) or not text:
                raise ValidationError(f"texts[{index}] must be a non-empty string")
        return
    if task == "structured":
        _no_unknown(inputs, frozenset({"prompt", "messages", "schema"}), "structured inputs")
        if "schema" not in inputs:
            raise ValidationError("structured input requires schema")
        _validate_schema(inputs["schema"])
        _validate_text_input(
            {key: value for key, value in inputs.items() if key in ("prompt", "messages")}
        )
        return
    if task == "multimodal":
        _no_unknown(
            inputs,
            frozenset({"prompt", "messages", "image", "images"}),
            "multimodal inputs",
        )
        _validate_text_input(
            {key: value for key, value in inputs.items() if key in ("prompt", "messages")}
        )
        has_image = "image" in inputs
        has_images = "images" in inputs
        if has_image == has_images:
            raise ValidationError("multimodal input requires exactly one of image or images")
        if has_image:
            image = inputs["image"]
            if not isinstance(image, str) or not image:
                raise ValidationError("image must be a non-empty reference string")
        else:
            images = inputs["images"]
            if not isinstance(images, (list, tuple)) or not images:
                raise ValidationError("images must be a non-empty list")
            for index, image in enumerate(images):
                if not isinstance(image, str) or not image:
                    raise ValidationError(f"images[{index}] must be a non-empty reference string")
        return
    raise ValidationError(f"unsupported inference task: {task}")


def _validate_timeout(value: Any, what: str = "timeout_s") -> float:
    if isinstance(value, bool) or not _is_number(value):
        raise ValidationError(f"{what} must be a positive number")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValidationError(f"{what} must be a positive number")
    return number


@dataclass(frozen=True)
class InferenceRequest:
    """Common request contract for every inference task."""

    request_id: str
    workload_id: str
    task: str
    inputs: Mapping[str, Any]
    parameters: Mapping[str, Any] = field(default_factory=dict)
    sampling: Mapping[str, Any] = field(default_factory=dict)
    template: str | None = None
    precision: str | None = None
    stream: bool = False
    timeout_s: float | None = None

    def __post_init__(self) -> None:
        check_id(self.request_id, "request id")
        check_id(self.workload_id, "workload id")
        if self.task not in TASKS:
            raise ValidationError(f"unsupported inference task: {self.task}")
        inputs = _mapping(self.inputs, "inputs")
        _validate_inputs(self.task, inputs)
        parameters = _mapping(self.parameters, "parameters")
        sampling = _mapping(self.sampling, "sampling")
        _canonical_check(parameters, "parameters")
        _canonical_check(sampling, "sampling")
        object.__setattr__(self, "inputs", inputs)
        object.__setattr__(self, "parameters", parameters)
        object.__setattr__(self, "sampling", sampling)
        if not isinstance(self.stream, bool):
            raise ValidationError("stream must be a boolean")
        if self.stream and self.task not in STREAMABLE_TASKS:
            raise UnsupportedParameterError(f"streaming is not supported for task: {self.task}")
        if self.template is not None:
            _text(self.template, "template")
        if self.precision is not None:
            _text(self.precision, "precision")
        if self.timeout_s is not None:
            _validate_timeout(self.timeout_s)

    def request_record(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "workload_id": self.workload_id,
            "task": self.task,
            "inputs": dict(self.inputs),
            "parameters": dict(self.parameters),
            "sampling": dict(self.sampling),
            "template": self.template,
            "precision": self.precision,
            "stream": self.stream,
        }


@dataclass(frozen=True)
class InferenceResult:
    """Attributable inference output and measurements for one request/backend."""

    request_id: str
    workload_id: str
    task: str
    backend_id: str
    model_id: str
    revision_id: str
    revision: str
    publisher: str
    provider: str
    provider_revision: str
    precision: str
    output: Any
    usage: Mapping[str, Any]
    measurements: Mapping[str, Any]
    sampling: Mapping[str, Any]
    template: str | None
    template_digest: str | None
    streamed: bool
    chunk_count: int | None
    batch_size: int
    qualification_id: str | None

    def to_record(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "workload_id": self.workload_id,
            "task": self.task,
            "backend_id": self.backend_id,
            "model_id": self.model_id,
            "revision_id": self.revision_id,
            "revision": self.revision,
            "publisher": self.publisher,
            "provider": self.provider,
            "provider_revision": self.provider_revision,
            "precision": self.precision,
            "output": self.output,
            "usage": dict(self.usage),
            "measurements": dict(self.measurements),
            "sampling": dict(self.sampling),
            "template": self.template,
            "template_digest": self.template_digest,
            "streamed": self.streamed,
            "chunk_count": self.chunk_count,
            "batch_size": self.batch_size,
            "qualification_id": self.qualification_id,
        }


def _protocol_canonical(value: Any, what: str) -> None:
    try:
        _canonical_check(value, what)
    except ValidationError as exc:
        raise InferenceProtocolError(str(exc)) from exc


def _validate_structured_output(output: Any, schema: Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(output, str):
        try:
            output = json.loads(output)
        except json.JSONDecodeError as exc:
            raise InferenceProtocolError(f"structured output is not valid JSON: {exc}") from exc
    if not isinstance(output, Mapping):
        raise InferenceProtocolError("structured output must be a JSON object")
    result = dict(output)
    _protocol_canonical(result, "structured output")
    for key in schema.get("required", []):
        if key not in result:
            raise InferenceProtocolError(f"structured output missing required field: {key}")
    properties = schema.get("properties", {})
    for key, spec in properties.items():
        if key in result and isinstance(spec, Mapping) and "type" in spec:
            checker = _JSON_TYPES.get(spec["type"])
            if checker is not None and not checker(result[key]):
                raise InferenceProtocolError(
                    f"structured output field {key!r} has wrong type: {spec['type']}"
                )
    return result


def _validate_image_output(output: Any) -> dict[str, Any]:
    if not isinstance(output, Mapping):
        raise InferenceProtocolError("image output must be an object")
    result = dict(output)
    _protocol_canonical(result, "image output")
    try:
        check_digest(result.get("artifact_digest"))
    except ValidationError as exc:
        raise InferenceProtocolError(f"image output requires artifact_digest: {exc}") from exc
    return result


def _validate_embedding_output(
    output: Any, inputs: Mapping[str, Any], parameters: Mapping[str, Any]
) -> list[list[float]]:
    if isinstance(output, Mapping) and "vectors" in output:
        output = output["vectors"]
    if not isinstance(output, (list, tuple)) or not output:
        raise InferenceProtocolError("embedding output must be a non-empty list of vectors")
    texts = inputs["texts"]
    if len(output) != len(texts):
        raise InferenceProtocolError(
            f"embedding count {len(output)} does not match input count {len(texts)}"
        )
    dimensions = parameters.get("dimensions")
    vectors: list[list[float]] = []
    width: int | None = None
    for index, vector in enumerate(output):
        if not isinstance(vector, (list, tuple)) or not vector:
            raise InferenceProtocolError(f"embedding vector {index} must be a non-empty list")
        normalized: list[float] = []
        for value in vector:
            if not _is_number(value) or not math.isfinite(float(value)):
                raise InferenceProtocolError("embedding values must be finite numbers")
            normalized.append(float(value))
        if width is None:
            width = len(normalized)
        elif len(normalized) != width:
            raise InferenceProtocolError("embedding vectors must have equal dimensions")
        if dimensions is not None and len(normalized) != dimensions:
            raise InferenceProtocolError("embedding dimension does not match requested dimensions")
        vectors.append(normalized)
    return vectors


def _validate_output(request: InferenceRequest, output: Any) -> Any:
    if request.task == "text":
        if not isinstance(output, str) or not output:
            raise InferenceProtocolError("text output must be a non-empty string")
        return output
    if request.task == "image":
        return _validate_image_output(output)
    if request.task == "embedding":
        return _validate_embedding_output(output, request.inputs, request.parameters)
    if request.task == "structured":
        return _validate_structured_output(output, request.inputs["schema"])
    if isinstance(output, str):
        if not output:
            raise InferenceProtocolError("multimodal output must not be empty")
        return output
    if isinstance(output, Mapping):
        result = dict(output)
        _protocol_canonical(result, "multimodal output")
        if not result:
            raise InferenceProtocolError("multimodal output object must not be empty")
        return result
    raise InferenceProtocolError("multimodal output must be a string or object")


# ---------------------------------------------------------------------------
# H19: remote adapter with injected transport
# ---------------------------------------------------------------------------
_MODEL_IDENTITY_KEYS = frozenset({"model_id", "revision_id", "revision", "publisher"})
_STREAM_CHUNK_KEYS = frozenset(
    {"delta", "usage", "done", "model_id", "revision_id", "provider_revision"}
)


def _validate_model_identity(identity: Any) -> dict[str, str]:
    data = _mapping(identity, "model identity")
    _no_unknown(data, _MODEL_IDENTITY_KEYS, "model identity")
    return {
        "model_id": _text(data.get("model_id"), "model_identity.model_id"),
        "revision_id": check_id(data.get("revision_id"), "model_identity.revision_id"),
        "revision": _text(data.get("revision"), "model_identity.revision"),
        "publisher": _text(data.get("publisher"), "model_identity.publisher"),
    }


class RemoteAdapter:
    """Remote inference adapter driven by an injected transport callable.

    The transport receives ``(call, cancel=CancelToken)`` and returns either a
    response object (single call) or a list of response objects (batch call);
    streaming calls return an iterable of chunk objects.  No network access is
    performed by this module.
    """

    def __init__(
        self,
        *,
        backend_id: str,
        model_identity: Mapping[str, Any],
        provider: str,
        provider_revision: str,
        precision: str,
        transport: Callable[..., Any],
        supported_parameters: Mapping[str, Sequence[str]],
        supported_precisions: Sequence[str] | None = None,
        supported_sampling: Sequence[str] = DEFAULT_SAMPLING,
        supported_templates: Sequence[str] | None = None,
        supported_features: Sequence[str] | None = None,
        supported_modalities: Sequence[str] | None = None,
        supported_output_formats: Sequence[str] | None = None,
        max_input_tokens: int | None = None,
        max_output_tokens: int | None = None,
        max_batch_size: int = 8,
        default_timeout_s: float | None = None,
        qualification_id: str | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.backend_id = check_id(backend_id, "backend id")
        self.model_identity = _validate_model_identity(model_identity)
        self.provider = _text(provider, "provider")
        self.provider_revision = _text(provider_revision, "provider_revision")
        self.precision = _text(precision, "precision")
        if not callable(transport):
            raise ValidationError("transport must be callable")
        self.transport = transport
        parameters = _mapping(supported_parameters, "supported_parameters")
        if not parameters:
            raise ValidationError("supported_parameters must not be empty")
        normalized_parameters: dict[str, frozenset[str]] = {}
        for task, values in parameters.items():
            if task not in TASKS:
                raise ValidationError(f"unsupported task in supported_parameters: {task}")
            normalized_parameters[task] = frozenset(
                _string_list(values, f"supported_parameters.{task}")
            )
        self.supported_parameters = normalized_parameters
        if supported_precisions is None:
            self.supported_precisions = frozenset({self.precision})
        else:
            self.supported_precisions = frozenset(
                _string_list(supported_precisions, "supported_precisions", non_empty=True)
            )
            if self.precision not in self.supported_precisions:
                raise ValidationError("default precision must be in supported_precisions")
        sampling_values = (
            sorted(supported_sampling)
            if isinstance(supported_sampling, (set, frozenset))
            else supported_sampling
        )
        self.supported_sampling = frozenset(_string_list(sampling_values, "supported_sampling"))
        self.supported_templates = (
            None
            if supported_templates is None
            else frozenset(_string_list(supported_templates, "supported_templates"))
        )
        if supported_features is None:
            derived_features: set[str] = set()
            for task in normalized_parameters:
                derived_features.update(_TASK_DEFAULT_FEATURES[task])
                if task in {"text", "structured"}:
                    derived_features.add("streaming")
            if self.supported_templates is not None:
                derived_features.add("chat_template")
            features_values: set[str] | frozenset[str] = derived_features
        else:
            features_values = frozenset(_string_list(supported_features, "supported_features"))
        self.supported_features = frozenset(features_values)
        unknown_features = sorted(self.supported_features - MODEL_FEATURES)
        if unknown_features:
            raise ValidationError(f"unsupported model feature: {', '.join(unknown_features)}")
        if supported_modalities is None:
            derived_modalities: set[str] = set()
            for task in normalized_parameters:
                derived_modalities.update(TASK_REQUIRED_MODALITIES[task])
            modalities_values: set[str] | frozenset[str] = derived_modalities
        else:
            modalities_values = frozenset(
                _string_list(supported_modalities, "supported_modalities")
            )
        self.supported_modalities = frozenset(modalities_values)
        unknown_modalities = sorted(self.supported_modalities - MODEL_MODALITIES)
        if unknown_modalities:
            raise ValidationError(f"unsupported model modality: {', '.join(unknown_modalities)}")
        if supported_output_formats is None:
            derived_formats: set[str] = set()
            for task in normalized_parameters:
                derived_formats.add(_TASK_DEFAULT_OUTPUT_FORMAT[task])
            formats_values: set[str] | frozenset[str] = derived_formats
        else:
            formats_values = frozenset(
                _string_list(supported_output_formats, "supported_output_formats")
            )
        self.supported_output_formats = frozenset(formats_values)
        unknown_formats = sorted(self.supported_output_formats - MODEL_OUTPUT_FORMATS)
        if unknown_formats:
            raise ValidationError(f"unsupported model output format: {', '.join(unknown_formats)}")
        self.max_input_tokens = _validate_optional_positive_int(
            max_input_tokens, "max_input_tokens"
        )
        self.max_output_tokens = _validate_optional_positive_int(
            max_output_tokens, "max_output_tokens"
        )
        if isinstance(max_batch_size, bool) or not isinstance(max_batch_size, int):
            raise ValidationError("max_batch_size must be a positive integer")
        if max_batch_size <= 0:
            raise ValidationError("max_batch_size must be a positive integer")
        self.max_batch_size = max_batch_size
        if self.max_batch_size > 1 and "batch" not in self.supported_features:
            self.supported_features = self.supported_features | {"batch"}
        declared_capabilities = {
            "modalities": sorted(self.supported_modalities),
            "features": sorted(self.supported_features),
            "supported_output_formats": sorted(self.supported_output_formats),
        }
        for task in normalized_parameters:
            validate_model_capabilities(declared_capabilities, task=task)
        self.default_timeout_s = (
            None
            if default_timeout_s is None
            else _validate_timeout(default_timeout_s, "default_timeout_s")
        )
        self.qualification_id = (
            None if qualification_id is None else check_id(qualification_id, "qualification id")
        )
        self.clock = clock if clock is not None else time.monotonic

    def _prepare(self, request: InferenceRequest) -> str:
        if not isinstance(request, InferenceRequest):
            raise ValidationError("request must be an InferenceRequest")
        if request.task not in self.supported_parameters:
            raise UnsupportedTaskError(
                f"backend {self.backend_id} does not support task: {request.task}"
            )
        allowed = self.supported_parameters[request.task]
        unsupported = sorted(set(request.parameters) - allowed)
        if unsupported:
            raise UnsupportedParameterError(
                f"unsupported parameters for {request.task}: {', '.join(unsupported)}"
            )
        unsupported_sampling = sorted(set(request.sampling) - self.supported_sampling)
        if unsupported_sampling:
            raise UnsupportedParameterError(
                f"unsupported sampling parameters: {', '.join(unsupported_sampling)}"
            )
        if request.stream and request.task not in STREAMABLE_TASKS:
            raise UnsupportedParameterError(f"streaming is not supported for task: {request.task}")
        if (
            request.template is not None
            and self.supported_templates is not None
            and request.template not in self.supported_templates
        ):
            raise UnsupportedParameterError(f"unsupported template: {request.template}")
        precision = request.precision if request.precision is not None else self.precision
        if precision not in self.supported_precisions:
            raise UnsupportedParameterError(f"unsupported precision: {precision}")
        if "dimensions" in request.parameters:
            dimensions = request.parameters["dimensions"]
            if isinstance(dimensions, bool) or not isinstance(dimensions, int) or dimensions <= 0:
                raise UnsupportedParameterError("dimensions must be a positive integer")
        validate_model_capabilities(
            {
                "modalities": sorted(self.supported_modalities),
                "features": sorted(self.supported_features),
                "supported_output_formats": sorted(self.supported_output_formats),
            },
            task=request.task,
            stream=request.stream,
        )
        if self.max_output_tokens is not None:
            for mapping_name, mapping in (
                ("sampling", request.sampling),
                ("parameters", request.parameters),
            ):
                for key in ("max_tokens", "max_output_tokens"):
                    if key not in mapping:
                        continue
                    value = mapping[key]
                    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                        raise UnsupportedParameterError(
                            f"{mapping_name}.{key} must be a positive integer"
                        )
                    if value > self.max_output_tokens:
                        raise UnsupportedCapabilityError(
                            f"{mapping_name}.{key} {value} exceeds declared max_output_tokens "
                            f"{self.max_output_tokens}"
                        )
        return precision

    def _effective_timeout(
        self, request: InferenceRequest, timeout_s: float | None
    ) -> float | None:
        if timeout_s is not None:
            return _validate_timeout(timeout_s)
        if request.timeout_s is not None:
            return float(request.timeout_s)
        return self.default_timeout_s

    def _call_for(
        self, request: InferenceRequest, precision: str, timeout_s: float | None
    ) -> dict[str, Any]:
        identity = self.model_identity
        return {
            "request_id": request.request_id,
            "workload_id": request.workload_id,
            "task": request.task,
            "inputs": dict(request.inputs),
            "parameters": dict(request.parameters),
            "sampling": dict(request.sampling),
            "template": request.template,
            "precision": precision,
            "stream": request.stream,
            "timeout_s": timeout_s,
            "model": {
                "backend_id": self.backend_id,
                "model_id": identity["model_id"],
                "revision_id": identity["revision_id"],
                "revision": identity["revision"],
                "publisher": identity["publisher"],
                "provider": self.provider,
                "provider_revision": self.provider_revision,
            },
        }

    def _check_model_identity(self, response: Mapping[str, Any], *, require: bool) -> None:
        present = any(key in response for key in ("model_id", "revision_id", "provider_revision"))
        if require and not present:
            raise InferenceIdentityError("transport response is missing model identity")
        if not present:
            return
        if response.get("model_id") != self.model_identity["model_id"]:
            raise InferenceIdentityError(
                f"model_id mismatch: expected {self.model_identity['model_id']!r}, "
                f"got {response.get('model_id')!r}"
            )
        if response.get("revision_id") != self.model_identity["revision_id"]:
            raise InferenceIdentityError(
                f"revision_id mismatch: expected {self.model_identity['revision_id']!r}, "
                f"got {response.get('revision_id')!r}"
            )
        provider_revision = response.get("provider_revision")
        if provider_revision != self.provider_revision:
            raise InferenceIdentityError(
                f"provider revision mismatch: expected {self.provider_revision!r}, "
                f"got {provider_revision!r}"
            )

    def _raise_response_error(self, error: Any) -> None:
        if not isinstance(error, Mapping):
            raise InferenceProtocolError("transport error payload must be an object")
        code = error.get("code")
        if not isinstance(code, str) or not code:
            raise InferenceProtocolError("transport error payload requires a code")
        message = error.get("message", "")
        if not isinstance(message, str):
            raise InferenceProtocolError("transport error message must be a string")
        retryable = error.get("retryable", False)
        if not isinstance(retryable, bool):
            raise InferenceProtocolError("transport error retryable must be a boolean")
        raise InferenceBackendError(code, message, retryable=retryable)

    def _check_response_identity(
        self, response: Mapping[str, Any], *, expected_request_id: str | None = None
    ) -> tuple[Any, dict[str, Any]]:
        if expected_request_id is not None and response.get("request_id") != expected_request_id:
            raise InferenceProtocolError(
                f"batch response request_id mismatch: expected {expected_request_id!r}, "
                f"got {response.get('request_id')!r}"
            )
        if (
            "model_id" not in response
            or "revision_id" not in response
            or "provider_revision" not in response
        ):
            raise InferenceIdentityError("transport response is missing model identity")
        self._check_model_identity(response, require=True)
        if "output" not in response:
            raise InferenceProtocolError("transport response is missing output")
        usage = response.get("usage", {})
        if not isinstance(usage, Mapping):
            raise InferenceProtocolError("transport usage must be an object")
        usage_dict = dict(usage)
        _protocol_canonical(usage_dict, "transport usage")
        return response["output"], usage_dict

    def _check_deadline(self, start: float, timeout_s: float | None) -> None:
        if timeout_s is not None and (self.clock() - start) > timeout_s:
            raise InferenceTimeout(f"backend {self.backend_id} exceeded timeout of {timeout_s}s")

    def _validate_chunk(self, chunk: Any, *, require_identity: bool) -> dict[str, Any]:
        if not isinstance(chunk, Mapping):
            raise InferenceProtocolError("stream chunk must be an object")
        if "error" in chunk:
            self._raise_response_error(chunk["error"])
        _no_unknown(chunk, _STREAM_CHUNK_KEYS, "stream chunk")
        self._check_model_identity(chunk, require=require_identity)
        if "delta" in chunk and not isinstance(chunk["delta"], str):
            raise InferenceProtocolError("stream chunk delta must be a string")
        if "usage" in chunk:
            if not isinstance(chunk["usage"], Mapping):
                raise InferenceProtocolError("stream chunk usage must be an object")
            _protocol_canonical(chunk["usage"], "stream chunk usage")
        if "done" in chunk and not isinstance(chunk["done"], bool):
            raise InferenceProtocolError("stream chunk done must be a boolean")
        if not any(key in chunk for key in ("delta", "usage", "done")):
            raise InferenceProtocolError("stream chunk has no delta, usage or done")
        return dict(chunk)

    def _build_result(
        self,
        request: InferenceRequest,
        *,
        output: Any,
        usage: Mapping[str, Any],
        precision: str,
        start: float,
        streamed: bool,
        chunk_count: int | None,
        batch_size: int,
        latency_ms: float | None = None,
    ) -> InferenceResult:
        if latency_ms is None:
            latency_ms = round((self.clock() - start) * 1000.0, 6)
        identity = self.model_identity
        measurements = {
            "latency_ms": latency_ms,
            "batch_size": batch_size,
            "streamed": streamed,
            "chunks": chunk_count if chunk_count is not None else 0,
        }
        return InferenceResult(
            request_id=request.request_id,
            workload_id=request.workload_id,
            task=request.task,
            backend_id=self.backend_id,
            model_id=identity["model_id"],
            revision_id=identity["revision_id"],
            revision=identity["revision"],
            publisher=identity["publisher"],
            provider=self.provider,
            provider_revision=self.provider_revision,
            precision=precision,
            output=output,
            usage=dict(usage),
            measurements=measurements,
            sampling=dict(request.sampling),
            template=request.template,
            template_digest=(
                digest_object(request.template) if request.template is not None else None
            ),
            streamed=streamed,
            chunk_count=chunk_count,
            batch_size=batch_size,
            qualification_id=self.qualification_id,
        )

    def _transport_call(self, call: Mapping[str, Any], cancel: CancelToken) -> Any:
        cancel.raise_if_cancelled()
        try:
            return self.transport(call, cancel=cancel)
        except InferenceError:
            raise
        except TimeoutError as exc:
            raise InferenceTimeout(f"backend {self.backend_id} timed out") from exc
        except TransportError as exc:
            raise InferenceBackendError(exc.code, exc.message, retryable=exc.retryable) from exc

    def _consume_stream(
        self,
        request: InferenceRequest,
        response: Any,
        *,
        cancel: CancelToken,
        start: float,
        timeout_s: float | None,
    ) -> tuple[Any, dict[str, Any], int]:
        if isinstance(response, Mapping):
            if "error" in response:
                self._raise_response_error(response["error"])
            raise InferenceProtocolError("streaming request requires an iterable of chunks")
        try:
            iterator = iter(response)
        except TypeError as exc:
            raise InferenceProtocolError(
                "streaming transport response must be an iterable of chunks"
            ) from exc
        deltas: list[str] = []
        usage: dict[str, Any] = {}
        chunk_count = 0
        done = False
        while True:
            cancel.raise_if_cancelled()
            self._check_deadline(start, timeout_s)
            try:
                chunk = next(iterator)
            except StopIteration:
                break
            except TimeoutError as exc:
                raise InferenceTimeout(f"backend {self.backend_id} timed out") from exc
            except TransportError as exc:
                raise InferenceBackendError(exc.code, exc.message, retryable=exc.retryable) from exc
            chunk_count += 1
            cancel.raise_if_cancelled()
            self._check_deadline(start, timeout_s)
            validated = self._validate_chunk(chunk, require_identity=(chunk_count == 1))
            if "delta" in validated:
                deltas.append(validated["delta"])
            if "usage" in validated:
                usage = dict(validated["usage"])
            if validated.get("done") is True:
                done = True
                break
        if chunk_count == 0:
            raise InferenceProtocolError("stream produced no chunks")
        if not done:
            raise InferenceProtocolError("stream ended without a done chunk")
        if not deltas:
            raise InferenceProtocolError("stream produced no content")
        output = _validate_output(request, "".join(deltas))
        return output, usage, chunk_count

    def invoke(
        self,
        request: InferenceRequest,
        *,
        cancel: CancelToken | None = None,
        timeout_s: float | None = None,
    ) -> InferenceResult:
        if not isinstance(request, InferenceRequest):
            raise ValidationError("request must be an InferenceRequest")
        cancel = cancel if cancel is not None else CancelToken()
        precision = self._prepare(request)
        effective_timeout = self._effective_timeout(request, timeout_s)
        call = self._call_for(request, precision, effective_timeout)
        start = self.clock()
        response = self._transport_call(call, cancel)
        cancel.raise_if_cancelled()
        self._check_deadline(start, effective_timeout)
        if request.stream:
            if not isinstance(response, Mapping):
                pass
            elif "error" in response:
                self._raise_response_error(response["error"])
                raise InferenceProtocolError("unreachable")
            output, usage, chunk_count = self._consume_stream(
                request, response, cancel=cancel, start=start, timeout_s=effective_timeout
            )
            self._check_deadline(start, effective_timeout)
            return self._build_result(
                request,
                output=output,
                usage=usage,
                precision=precision,
                start=start,
                streamed=True,
                chunk_count=chunk_count,
                batch_size=1,
            )
        if not isinstance(response, Mapping):
            raise InferenceProtocolError("non-streaming transport response must be an object")
        if "error" in response:
            self._raise_response_error(response["error"])
        output_raw, usage = self._check_response_identity(response)
        output = _validate_output(request, output_raw)
        self._check_deadline(start, effective_timeout)
        return self._build_result(
            request,
            output=output,
            usage=usage,
            precision=precision,
            start=start,
            streamed=False,
            chunk_count=None,
            batch_size=1,
        )

    def batch(
        self,
        requests: Sequence[InferenceRequest],
        *,
        batch_size: int | None = None,
        cancel: CancelToken | None = None,
        timeout_s: float | None = None,
    ) -> list[InferenceResult]:
        if not isinstance(requests, (list, tuple)) or not requests:
            raise ValidationError("requests must be a non-empty sequence of InferenceRequest")
        for request in requests:
            if not isinstance(request, InferenceRequest):
                raise ValidationError("requests must contain InferenceRequest instances")
            if request.stream:
                raise UnsupportedParameterError("batch execution does not support streaming")
        if batch_size is None:
            effective_batch_size = min(len(requests), self.max_batch_size)
        else:
            if isinstance(batch_size, bool) or not isinstance(batch_size, int):
                raise ValidationError("batch_size must be a positive integer")
            if batch_size <= 0:
                raise ValidationError("batch_size must be a positive integer")
            if batch_size > self.max_batch_size:
                raise UnsupportedParameterError(
                    f"batch_size {batch_size} exceeds max_batch_size {self.max_batch_size}"
                )
            effective_batch_size = batch_size
        cancel = cancel if cancel is not None else CancelToken()
        prepared = [
            (request, self._prepare(request), self._effective_timeout(request, timeout_s))
            for request in requests
        ]
        results: list[InferenceResult] = []
        for offset in range(0, len(prepared), effective_batch_size):
            chunk = prepared[offset : offset + effective_batch_size]
            batch_timeout = max((item[2] for item in chunk if item[2] is not None), default=None)
            calls = [
                self._call_for(request, precision, timeout) for request, precision, timeout in chunk
            ]
            identity = self.model_identity
            batch_call = {
                "batch_size": len(calls),
                "timeout_s": batch_timeout,
                "model": {
                    "backend_id": self.backend_id,
                    "model_id": identity["model_id"],
                    "revision_id": identity["revision_id"],
                    "revision": identity["revision"],
                    "publisher": identity["publisher"],
                    "provider": self.provider,
                    "provider_revision": self.provider_revision,
                },
                "requests": calls,
            }
            start = self.clock()
            response = self._transport_call(batch_call, cancel)
            cancel.raise_if_cancelled()
            self._check_deadline(start, batch_timeout)
            if not isinstance(response, (list, tuple)) or len(response) != len(calls):
                raise InferenceProtocolError(f"batch response must contain {len(calls)} results")
            elapsed_ms = round((self.clock() - start) * 1000.0, 6)
            for (request, precision, _), raw in zip(chunk, response):
                if not isinstance(raw, Mapping):
                    raise InferenceProtocolError("batch response item must be an object")
                if "error" in raw:
                    self._raise_response_error(raw["error"])
                output_raw, usage = self._check_response_identity(
                    raw, expected_request_id=request.request_id
                )
                output = _validate_output(request, output_raw)
                results.append(
                    self._build_result(
                        request,
                        output=output,
                        usage=usage,
                        precision=precision,
                        start=start,
                        streamed=False,
                        chunk_count=None,
                        batch_size=len(chunk),
                        latency_ms=elapsed_ms,
                    )
                )
        return results


def run_workload(
    store: Store,
    pid: str,
    run_id: str,
    *,
    workload_id: str,
    role: str,
    requests: Sequence[InferenceRequest],
    adapters: Sequence[RemoteAdapter],
) -> dict[str, Any]:
    """Run one workload on two or more qualified backends with attribution."""
    check_id(run_id, "run id")
    check_id(workload_id, "workload id")
    get_role(store, pid, role)
    if not isinstance(requests, (list, tuple)) or not requests:
        raise ValidationError("requests must be a non-empty sequence of InferenceRequest")
    for request in requests:
        if not isinstance(request, InferenceRequest):
            raise ValidationError("requests must contain InferenceRequest instances")
        if request.workload_id != workload_id:
            raise ValidationError(
                f"request {request.request_id} belongs to workload {request.workload_id}, "
                f"not {workload_id}"
            )
    if not isinstance(adapters, (list, tuple)) or not adapters:
        raise ValidationError("adapters must be a non-empty sequence")
    backend_ids = [adapter.backend_id for adapter in adapters]
    if len(set(backend_ids)) != len(backend_ids):
        raise ValidationError("adapter backend ids must be unique")
    backend_records = []
    for adapter in adapters:
        if not isinstance(adapter, RemoteAdapter):
            raise ValidationError("adapters must be RemoteAdapter instances")
        if adapter.qualification_id is None:
            raise ValidationError(f"backend {adapter.backend_id} has no qualification reference")
        qualification = store.get_record(pid, QUALIFICATIONS, adapter.qualification_id)
        if qualification.get("stage") != "full" or qualification.get("status") != "passed":
            raise ValidationError(
                f"backend {adapter.backend_id} is not qualified by {adapter.qualification_id}"
            )
        if qualification.get("revision_id") != adapter.model_identity["revision_id"]:
            raise ValidationError(f"backend {adapter.backend_id} qualification revision mismatch")
        if qualification.get("role") != role:
            raise ValidationError(f"backend {adapter.backend_id} qualification role mismatch")
        if qualification["environment"].get("provider_revision") != adapter.provider_revision:
            raise ValidationError(
                f"backend {adapter.backend_id} provider revision does not match qualification"
            )
        if qualification["environment"].get("precision") != adapter.precision:
            raise ValidationError(
                f"backend {adapter.backend_id} precision does not match qualification"
            )
        backend_records.append(
            {
                "backend_id": adapter.backend_id,
                "model_id": adapter.model_identity["model_id"],
                "revision_id": adapter.model_identity["revision_id"],
                "revision": adapter.model_identity["revision"],
                "publisher": adapter.model_identity["publisher"],
                "provider": adapter.provider,
                "provider_revision": adapter.provider_revision,
                "precision": adapter.precision,
                "qualification_id": adapter.qualification_id,
            }
        )
    results = []
    for adapter in adapters:
        for request in requests:
            results.append(adapter.invoke(request).to_record())
    record = {
        "id": run_id,
        "schema_version": SCHEMA_VERSION,
        "workload_id": workload_id,
        "role": role,
        "backends": backend_records,
        "results": results,
    }
    return store.put_record(pid, INFERENCE_RUNS, run_id, record)


# ---------------------------------------------------------------------------
# CON-403 / CON-501: model capabilities and approved model artifact contract
# ---------------------------------------------------------------------------
MODEL_ARTIFACT_CONTRACT_VERSION = "1.0"
SUPPORTED_MODEL_ARTIFACT_CONTRACT_VERSIONS = frozenset({MODEL_ARTIFACT_CONTRACT_VERSION})

MODEL_MODALITIES = frozenset({"text", "image", "audio", "video"})
MODEL_FEATURES = frozenset(
    {
        "streaming",
        "structured_output",
        "embeddings",
        "batch",
        "multimodal",
        "chat_template",
        "tool_calling",
        "reasoning",
        "vision",
    }
)
MODEL_OUTPUT_FORMATS = frozenset({"text", "image", "embedding", "json", "multimodal"})

TASK_REQUIRED_MODALITIES: dict[str, frozenset[str]] = {
    "text": frozenset({"text"}),
    "image": frozenset({"image"}),
    "embedding": frozenset({"text"}),
    "structured": frozenset({"text"}),
    "multimodal": frozenset({"text", "image"}),
}
TASK_REQUIRED_FEATURES: dict[str, frozenset[str]] = {
    "text": frozenset(),
    "image": frozenset(),
    "embedding": frozenset({"embeddings"}),
    "structured": frozenset({"structured_output"}),
    "multimodal": frozenset({"multimodal"}),
}
TASK_OUTPUT_FORMATS: dict[str, frozenset[str]] = {
    "text": frozenset({"text"}),
    "image": frozenset({"image"}),
    "embedding": frozenset({"embedding"}),
    "structured": frozenset({"json"}),
    "multimodal": frozenset({"text", "multimodal"}),
}
_TASK_DEFAULT_FEATURES: dict[str, frozenset[str]] = {
    "text": frozenset({"streaming"}),
    "image": frozenset(),
    "embedding": frozenset({"embeddings"}),
    "structured": frozenset({"structured_output", "streaming"}),
    "multimodal": frozenset({"multimodal"}),
}
_TASK_DEFAULT_OUTPUT_FORMAT = {
    "text": "text",
    "image": "image",
    "embedding": "embedding",
    "structured": "json",
    "multimodal": "text",
}
_CAPABILITY_ALLOWED_FIELDS = frozenset(
    {
        "modalities",
        "features",
        "supported_output_formats",
        "max_input_tokens",
        "max_output_tokens",
        "max_batch_size",
        "default_sampling",
    }
)


def _validate_optional_positive_int(value: Any, what: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"{what} must be a positive integer")
    return value


def _validate_bool(value: Any, what: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(f"{what} must be a boolean")
    return value


def _normalize_model_capabilities(capabilities: Any) -> dict[str, Any]:
    data = _mapping(capabilities, "model capabilities")
    _no_unknown(data, _CAPABILITY_ALLOWED_FIELDS, "model capabilities")
    for required in ("modalities", "features", "supported_output_formats"):
        if required not in data:
            raise ValidationError(f"model capabilities require {required}")
    modalities = _string_list(data["modalities"], "model capabilities.modalities", non_empty=True)
    if len(set(modalities)) != len(modalities):
        raise ValidationError("model capabilities.modalities must not contain duplicates")
    unknown_modalities = sorted(set(modalities) - MODEL_MODALITIES)
    if unknown_modalities:
        raise ValidationError(f"unsupported model modality: {', '.join(unknown_modalities)}")
    features = _string_list(data["features"], "model capabilities.features")
    if len(set(features)) != len(features):
        raise ValidationError("model capabilities.features must not contain duplicates")
    unknown_features = sorted(set(features) - MODEL_FEATURES)
    if unknown_features:
        raise ValidationError(f"unsupported model feature: {', '.join(unknown_features)}")
    output_formats = _string_list(
        data["supported_output_formats"],
        "model capabilities.supported_output_formats",
        non_empty=True,
    )
    if len(set(output_formats)) != len(output_formats):
        raise ValidationError(
            "model capabilities.supported_output_formats must not contain duplicates"
        )
    unknown_formats = sorted(set(output_formats) - MODEL_OUTPUT_FORMATS)
    if unknown_formats:
        raise ValidationError(f"unsupported model output format: {', '.join(unknown_formats)}")
    normalized: dict[str, Any] = {
        "modalities": sorted(modalities),
        "features": sorted(features),
        "supported_output_formats": sorted(output_formats),
    }
    for key in ("max_input_tokens", "max_output_tokens", "max_batch_size"):
        if key in data:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValidationError(f"model capabilities.{key} must be a positive integer")
            normalized[key] = value
    if "default_sampling" in data:
        sampling = _mapping(data["default_sampling"], "model capabilities.default_sampling")
        _no_unknown(sampling, DEFAULT_SAMPLING, "model capabilities.default_sampling")
        _canonical_check(sampling, "model capabilities.default_sampling")
        normalized["default_sampling"] = dict(sampling)
    return normalized


def validate_model_capabilities(
    capabilities: Mapping[str, Any], *, task: str, stream: bool = False
) -> dict[str, Any]:
    """Validate a declared capability object against *task* requirements.

    Capability declarations only name supported modalities, features and output
    formats; callers never assume an undeclared feature.  Unsupported modalities
    and features fail explicitly with :class:`UnsupportedCapabilityError`.
    """
    if task not in TASKS:
        raise ValidationError(f"unsupported task: {task}")
    if not isinstance(stream, bool):
        raise ValidationError("stream must be a boolean")
    normalized = _normalize_model_capabilities(capabilities)
    modalities = set(normalized["modalities"])
    features = set(normalized["features"])
    output_formats = set(normalized["supported_output_formats"])
    missing_modalities = sorted(TASK_REQUIRED_MODALITIES[task] - modalities)
    if missing_modalities:
        raise UnsupportedCapabilityError(
            f"model capabilities cannot satisfy task {task!r}: unsupported modalities "
            f"{', '.join(missing_modalities)}"
        )
    missing_features = sorted(TASK_REQUIRED_FEATURES[task] - features)
    if missing_features:
        raise UnsupportedCapabilityError(
            f"model capabilities cannot satisfy task {task!r}: unsupported features "
            f"{', '.join(missing_features)}"
        )
    if stream:
        if task not in STREAMABLE_TASKS:
            raise UnsupportedCapabilityError(
                f"model capabilities cannot stream task {task!r}: streaming unsupported"
            )
        if "streaming" not in features:
            raise UnsupportedCapabilityError(
                f"model capabilities cannot satisfy task {task!r}: unsupported feature streaming"
            )
    expected_formats = TASK_OUTPUT_FORMATS[task]
    if not (expected_formats & output_formats):
        raise UnsupportedCapabilityError(
            f"model capabilities cannot satisfy task {task!r}: unsupported output format; "
            f"expected one of {', '.join(sorted(expected_formats))}"
        )
    return normalized


MODEL_ARTIFACT_REQUIRED_FIELDS = frozenset(
    {
        "contract_version",
        "model_id",
        "revision_id",
        "revision",
        "publisher",
        "architecture",
        "artifact_digest",
        "tokenizer",
        "chat_template",
        "capabilities",
        "supported_tasks",
        "runtime_compatibility",
        "evaluation_report",
        "licensing",
        "known_limitations",
    }
)
MODEL_ARTIFACT_ALLOWED_FIELDS = MODEL_ARTIFACT_REQUIRED_FIELDS | frozenset(
    {
        "supersedes",
        "preprocessing",
        "adaptations",
        "artifact_size_bytes",
        "artifact_format",
        "quantization",
    }
)


def _validate_chat_template(value: Any) -> str | dict[str, Any]:
    if isinstance(value, str):
        return _text(value, "chat_template")
    data = _mapping(value, "chat_template")
    if not data:
        raise ValidationError("chat_template must not be empty")
    _canonical_check(data, "chat_template")
    return data


def _validate_evaluation_report(value: Any) -> dict[str, Any]:
    data = _mapping(value, "evaluation_report")
    allowed = frozenset({"report_id", "digest", "ref", "notes"})
    _no_unknown(data, allowed, "evaluation_report")
    normalized: dict[str, Any] = {
        "report_id": check_id(data.get("report_id"), "evaluation_report.report_id"),
        "digest": check_digest(data.get("digest")),
    }
    for key in ("ref", "notes"):
        if key in data:
            normalized[key] = _text(data[key], f"evaluation_report.{key}")
    return normalized


def _validate_licensing(value: Any) -> dict[str, Any]:
    data = _mapping(value, "licensing")
    allowed = frozenset({"license_id", "rights_ref", "commercial_use", "notes"})
    _no_unknown(data, allowed, "licensing")
    normalized: dict[str, Any] = {
        "license_id": _text(data.get("license_id"), "licensing.license_id"),
        "rights_ref": _text(data.get("rights_ref"), "licensing.rights_ref"),
    }
    if "commercial_use" in data:
        normalized["commercial_use"] = _validate_bool(
            data["commercial_use"], "licensing.commercial_use"
        )
    if "notes" in data:
        normalized["notes"] = _text(data["notes"], "licensing.notes")
    return normalized


def validate_model_artifact(artifact: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a public model artifact contract before it is consumed."""
    data = _mapping(artifact, "model artifact")
    version = _text(data.get("contract_version"), "model artifact.contract_version")
    if version not in SUPPORTED_MODEL_ARTIFACT_CONTRACT_VERSIONS:
        raise ValidationError(f"unsupported model artifact contract_version: {version!r}")
    _no_unknown(data, MODEL_ARTIFACT_ALLOWED_FIELDS, "model artifact")
    missing = sorted(MODEL_ARTIFACT_REQUIRED_FIELDS - set(data))
    if missing:
        raise ValidationError(f"model artifact missing required fields: {', '.join(missing)}")
    normalized: dict[str, Any] = {
        "contract_version": version,
        "model_id": _text(data["model_id"], "model artifact.model_id"),
        "revision_id": check_id(data["revision_id"], "model artifact.revision_id"),
        "revision": _text(data["revision"], "model artifact.revision"),
        "publisher": _text(data["publisher"], "model artifact.publisher"),
        "architecture": _text(data["architecture"], "model artifact.architecture"),
        "artifact_digest": check_digest(data["artifact_digest"]),
        "tokenizer": _validate_tokenizer_ref(data["tokenizer"]),
        "chat_template": _validate_chat_template(data["chat_template"]),
    }
    capabilities = _normalize_model_capabilities(data["capabilities"])
    for required in (
        "max_input_tokens",
        "max_output_tokens",
        "max_batch_size",
        "default_sampling",
    ):
        if required not in capabilities:
            raise ValidationError(f"model artifact capabilities require {required}")
    normalized["capabilities"] = capabilities
    supported_tasks = _string_list(
        data["supported_tasks"], "model artifact.supported_tasks", non_empty=True
    )
    if len(set(supported_tasks)) != len(supported_tasks):
        raise ValidationError("model artifact.supported_tasks must not contain duplicates")
    for task in supported_tasks:
        if task not in TASKS:
            raise ValidationError(f"unsupported task in model artifact: {task}")
        validate_model_capabilities(capabilities, task=task)
    normalized["supported_tasks"] = sorted(supported_tasks)
    compatibility_raw = data["runtime_compatibility"]
    if not isinstance(compatibility_raw, (list, tuple)) or not compatibility_raw:
        raise ValidationError("model artifact.runtime_compatibility must be a non-empty list")
    normalized["runtime_compatibility"] = [
        _validate_environment(entry, f"model artifact.runtime_compatibility[{index}]")
        for index, entry in enumerate(compatibility_raw)
    ]
    normalized["evaluation_report"] = _validate_evaluation_report(data["evaluation_report"])
    normalized["licensing"] = _validate_licensing(data["licensing"])
    limitations_raw = data["known_limitations"]
    if not isinstance(limitations_raw, (list, tuple)):
        raise ValidationError("model artifact.known_limitations must be a list")
    normalized["known_limitations"] = [
        _text(item, f"model artifact.known_limitations[{index}]")
        for index, item in enumerate(limitations_raw)
    ]
    if "supersedes" in data:
        normalized["supersedes"] = check_id(data["supersedes"], "model artifact.supersedes")
    if "preprocessing" in data:
        preprocessing = _mapping(data["preprocessing"], "model artifact.preprocessing")
        _canonical_check(preprocessing, "model artifact.preprocessing")
        normalized["preprocessing"] = dict(preprocessing)
    if "adaptations" in data:
        adaptations = data["adaptations"]
        if not isinstance(adaptations, (list, tuple)):
            raise ValidationError("model artifact.adaptations must be a list")
        normalized_adaptations = []
        for index, item in enumerate(adaptations):
            entry = _mapping(item, f"model artifact.adaptations[{index}]")
            _canonical_check(entry, f"model artifact.adaptations[{index}]")
            normalized_adaptations.append(dict(entry))
        normalized["adaptations"] = normalized_adaptations
    if "artifact_size_bytes" in data:
        size = data["artifact_size_bytes"]
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ValidationError("model artifact.artifact_size_bytes must be a positive integer")
        normalized["artifact_size_bytes"] = size
    for key in ("artifact_format", "quantization"):
        if key in data:
            normalized[key] = _text(data[key], f"model artifact.{key}")
    return normalized


def register_model_artifact(
    store: Store,
    principal: str,
    artifact_id: str,
    artifact: Mapping[str, Any],
    *,
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Validate and persist an immutable public model artifact contract."""
    check_id(principal, "principal id")
    check_id(artifact_id, "artifact id")
    normalized = validate_model_artifact(artifact)
    declared_supersedes = normalized.get("supersedes")
    if supersedes is not None:
        check_id(supersedes, "supersedes")
        if declared_supersedes is not None and declared_supersedes != supersedes:
            raise ValidationError(
                "model artifact supersedes field does not match registry argument"
            )
        declared_supersedes = supersedes
    if declared_supersedes is not None:
        if declared_supersedes == artifact_id:
            raise ValidationError("a model artifact cannot supersede itself")
        previous = store.get_record(principal, MODEL_ARTIFACTS, declared_supersedes)
        if previous.get("model_id") != normalized["model_id"]:
            raise ValidationError(
                "a model artifact can only supersede an artifact for the same model"
            )
        normalized["supersedes"] = declared_supersedes
    record = {
        "id": artifact_id,
        "schema_version": SCHEMA_VERSION,
        **normalized,
    }
    return store.put_record(principal, MODEL_ARTIFACTS, artifact_id, record)


def get_model_artifact(store: Store, principal: str, artifact_id: str) -> dict[str, Any]:
    """Return a registered model artifact contract."""
    check_id(principal, "principal id")
    check_id(artifact_id, "artifact id")
    return store.get_record(principal, MODEL_ARTIFACTS, artifact_id)


_DEFAULT_TASK_PARAMETERS = {
    "text": ("max_output_tokens",),
    "image": ("max_output_tokens",),
    "embedding": ("dimensions",),
    "structured": ("max_output_tokens", "json_mode"),
    "multimodal": ("max_output_tokens",),
}


def build_model_artifact_adapter(
    artifact: Mapping[str, Any],
    *,
    backend_id: str,
    transport: Callable[..., Any],
    provider: str,
    provider_revision: str,
    precision: str,
    qualification_id: str | None = None,
    supported_parameters: Mapping[str, Sequence[str]] | None = None,
    supported_templates: Sequence[str] | None = None,
    default_timeout_s: float | None = None,
    clock: Callable[[], float] | None = None,
) -> RemoteAdapter:
    """Build a remote adapter from a validated public model artifact contract.

    The adapter consumes only the public artifact contract; the caller still
    injects the transport so no network or model execution occurs here.
    """
    normalized = validate_model_artifact(artifact)
    provider = _text(provider, "provider")
    provider_revision = _text(provider_revision, "provider_revision")
    precision = _text(precision, "precision")
    matching = [
        entry
        for entry in normalized["runtime_compatibility"]
        if entry["provider"] == provider and entry["provider_revision"] == provider_revision
    ]
    if not matching:
        raise UnsupportedCapabilityError(
            f"model artifact does not declare runtime compatibility for provider "
            f"{provider!r} revision {provider_revision!r}"
        )
    precisions = {entry["precision"] for entry in matching}
    if precision not in precisions:
        raise UnsupportedCapabilityError(
            f"model artifact does not declare precision {precision!r} for provider "
            f"{provider!r} revision {provider_revision!r}"
        )
    tasks = list(normalized["supported_tasks"])
    if supported_parameters is None:
        task_parameters = {task: _DEFAULT_TASK_PARAMETERS[task] for task in tasks}
    else:
        task_parameters = _mapping(supported_parameters, "supported_parameters")
        if not task_parameters:
            raise ValidationError("supported_parameters must not be empty")
        unknown_tasks = sorted(set(task_parameters) - set(tasks))
        if unknown_tasks:
            raise ValidationError(
                "supported_parameters declares tasks not supported by model artifact: "
                + ", ".join(unknown_tasks)
            )
    if supported_templates is None:
        chat_template = normalized["chat_template"]
        if isinstance(chat_template, str):
            templates = [chat_template]
        elif "id" in chat_template:
            templates = [str(chat_template["id"])]
        elif "name" in chat_template:
            templates = [str(chat_template["name"])]
        else:
            templates = None
    else:
        templates = supported_templates
    capabilities = normalized["capabilities"]
    identity = {
        "model_id": normalized["model_id"],
        "revision_id": normalized["revision_id"],
        "revision": normalized["revision"],
        "publisher": normalized["publisher"],
    }
    return RemoteAdapter(
        backend_id=backend_id,
        model_identity=identity,
        provider=provider,
        provider_revision=provider_revision,
        precision=precision,
        transport=transport,
        supported_parameters=task_parameters,
        supported_precisions=sorted(precisions),
        supported_sampling=sorted(capabilities["default_sampling"]),
        supported_templates=templates,
        supported_features=capabilities["features"],
        supported_modalities=capabilities["modalities"],
        supported_output_formats=capabilities["supported_output_formats"],
        max_input_tokens=capabilities["max_input_tokens"],
        max_output_tokens=capabilities["max_output_tokens"],
        max_batch_size=capabilities["max_batch_size"],
        default_timeout_s=default_timeout_s,
        qualification_id=qualification_id,
        clock=clock,
    )


# ---------------------------------------------------------------------------
# CON-503: domain verification adapter (structured external evaluations)
# ---------------------------------------------------------------------------
DOMAIN_EVALUATION_CONTRACT_VERSION = "1.0"
SUPPORTED_DOMAIN_EVALUATION_CONTRACT_VERSIONS = frozenset({DOMAIN_EVALUATION_CONTRACT_VERSION})
DOMAIN_EVALUATION_STATUSES = frozenset({"completed", "failed", "blocked"})
QUALITY_FINDING_STATUSES = frozenset({"passed", "failed", "warning", "blocked", "not_evaluated"})
QUALITY_FINDING_SEVERITIES = frozenset({"info", "warning", "error", "critical"})
_DOMAIN_EVALUATION_REQUIRED = frozenset(
    {
        "contract_version",
        "evaluation_id",
        "status",
        "subject",
        "provenance",
        "quality_findings",
    }
)
_DOMAIN_EVALUATION_ALLOWED = _DOMAIN_EVALUATION_REQUIRED | frozenset(
    {"failure", "blocked", "generated_at"}
)


def _validate_evaluation_subject(value: Any) -> dict[str, Any]:
    data = _mapping(value, "domain evaluation.subject")
    _no_unknown(
        data,
        frozenset({"model_id", "revision_id", "artifact_digest", "scope"}),
        "domain evaluation.subject",
    )
    normalized: dict[str, Any] = {}
    if "model_id" in data:
        normalized["model_id"] = _text(data["model_id"], "domain evaluation.subject.model_id")
    if "revision_id" in data:
        normalized["revision_id"] = check_id(
            data["revision_id"], "domain evaluation.subject.revision_id"
        )
    if "artifact_digest" in data:
        normalized["artifact_digest"] = check_digest(data["artifact_digest"])
    if "scope" in data:
        normalized["scope"] = _text(data["scope"], "domain evaluation.subject.scope")
    if not ({"model_id", "revision_id", "artifact_digest"} & set(normalized)):
        raise ValidationError(
            "domain evaluation.subject requires model_id, revision_id or artifact_digest"
        )
    return normalized


def _validate_evaluation_provenance(value: Any) -> dict[str, Any]:
    data = _mapping(value, "domain evaluation.provenance")
    _no_unknown(
        data,
        frozenset({"producer", "producer_version", "command", "environment", "evidence_ref"}),
        "domain evaluation.provenance",
    )
    normalized: dict[str, Any] = {
        "producer": _text(data.get("producer"), "domain evaluation.provenance.producer"),
        "producer_version": _text(
            data.get("producer_version"),
            "domain evaluation.provenance.producer_version",
        ),
    }
    if "command" in data:
        command = data["command"]
        if not isinstance(command, (list, tuple)) or not command:
            raise ValidationError("domain evaluation.provenance.command must be a non-empty list")
        normalized["command"] = [
            _text(part, f"domain evaluation.provenance.command[{index}]")
            for index, part in enumerate(command)
        ]
    if "environment" in data:
        environment = _mapping(data["environment"], "domain evaluation.provenance.environment")
        _canonical_check(environment, "domain evaluation.provenance.environment")
        normalized["environment"] = dict(environment)
    if "evidence_ref" in data:
        normalized["evidence_ref"] = _text(
            data["evidence_ref"], "domain evaluation.provenance.evidence_ref"
        )
    return normalized


def _validate_quality_findings(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError("domain evaluation.quality_findings must be a list")
    normalized = []
    for index, item in enumerate(value):
        data = _mapping(item, f"domain evaluation.quality_findings[{index}]")
        _no_unknown(
            data,
            frozenset({"id", "code", "status", "severity", "summary", "evidence_refs", "metrics"}),
            f"domain evaluation.quality_findings[{index}]",
        )
        status = _text(data.get("status"), f"domain evaluation.quality_findings[{index}].status")
        if status not in QUALITY_FINDING_STATUSES:
            raise ValidationError(f"invalid quality finding status: {status!r}")
        severity = _text(
            data.get("severity"),
            f"domain evaluation.quality_findings[{index}].severity",
        )
        if severity not in QUALITY_FINDING_SEVERITIES:
            raise ValidationError(f"invalid quality finding severity: {severity!r}")
        finding: dict[str, Any] = {
            "id": check_id(data.get("id"), f"domain evaluation.quality_findings[{index}].id"),
            "code": _text(data.get("code"), f"domain evaluation.quality_findings[{index}].code"),
            "status": status,
            "severity": severity,
            "summary": _text(
                data.get("summary"),
                f"domain evaluation.quality_findings[{index}].summary",
            ),
        }
        if "evidence_refs" in data:
            refs_raw = data["evidence_refs"]
            if not isinstance(refs_raw, (list, tuple)):
                raise ValidationError(
                    f"domain evaluation.quality_findings[{index}].evidence_refs must be a list"
                )
            finding["evidence_refs"] = [
                _text(
                    ref,
                    f"domain evaluation.quality_findings[{index}].evidence_refs",
                )
                for ref in refs_raw
            ]
        if "metrics" in data:
            metrics = _mapping(
                data["metrics"], f"domain evaluation.quality_findings[{index}].metrics"
            )
            _canonical_check(metrics, f"domain evaluation.quality_findings[{index}].metrics")
            finding["metrics"] = dict(metrics)
        normalized.append(finding)
    return normalized


def validate_domain_evaluation(evaluation: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a structured domain evaluation payload at the contract boundary.

    The adapter accepts normalized cross-repository findings plus explicit
    failure and blocked states without importing any domain runtime.
    """
    data = _mapping(evaluation, "domain evaluation")
    version = _text(data.get("contract_version"), "domain evaluation.contract_version")
    if version not in SUPPORTED_DOMAIN_EVALUATION_CONTRACT_VERSIONS:
        raise ValidationError(f"unsupported domain evaluation contract_version: {version!r}")
    _no_unknown(data, _DOMAIN_EVALUATION_ALLOWED, "domain evaluation")
    missing = sorted(_DOMAIN_EVALUATION_REQUIRED - set(data))
    if missing:
        raise ValidationError(f"domain evaluation missing required fields: {', '.join(missing)}")
    status = _text(data["status"], "domain evaluation.status")
    if status not in DOMAIN_EVALUATION_STATUSES:
        raise ValidationError(f"invalid domain evaluation status: {status!r}")
    normalized: dict[str, Any] = {
        "contract_version": version,
        "evaluation_id": check_id(data["evaluation_id"], "domain evaluation.evaluation_id"),
        "status": status,
        "subject": _validate_evaluation_subject(data["subject"]),
        "provenance": _validate_evaluation_provenance(data["provenance"]),
        "quality_findings": _validate_quality_findings(data["quality_findings"]),
    }
    if "failure" in data:
        if status != "failed":
            raise ValidationError("domain evaluation.failure is only valid when status is 'failed'")
        failure = _mapping(data["failure"], "domain evaluation.failure")
        _no_unknown(
            failure,
            frozenset({"code", "message", "retryable", "evidence_ref"}),
            "domain evaluation.failure",
        )
        normalized_failure: dict[str, Any] = {
            "code": _text(failure.get("code"), "domain evaluation.failure.code"),
            "message": _text(failure.get("message"), "domain evaluation.failure.message"),
        }
        if "retryable" in failure:
            normalized_failure["retryable"] = _validate_bool(
                failure["retryable"], "domain evaluation.failure.retryable"
            )
        if "evidence_ref" in failure:
            normalized_failure["evidence_ref"] = _text(
                failure["evidence_ref"], "domain evaluation.failure.evidence_ref"
            )
        normalized["failure"] = normalized_failure
    elif status == "failed":
        raise ValidationError("domain evaluation with status 'failed' requires failure")
    if "blocked" in data:
        if status != "blocked":
            raise ValidationError(
                "domain evaluation.blocked is only valid when status is 'blocked'"
            )
        blocked = _mapping(data["blocked"], "domain evaluation.blocked")
        _no_unknown(
            blocked,
            frozenset({"reasons", "human_required", "required_action", "evidence_ref"}),
            "domain evaluation.blocked",
        )
        reasons_raw = blocked.get("reasons")
        if not isinstance(reasons_raw, (list, tuple)) or not reasons_raw:
            raise ValidationError("domain evaluation.blocked.reasons must be a non-empty list")
        normalized_blocked: dict[str, Any] = {
            "reasons": [
                _text(reason, "domain evaluation.blocked.reasons") for reason in reasons_raw
            ]
        }
        if "human_required" in blocked:
            normalized_blocked["human_required"] = _validate_bool(
                blocked["human_required"],
                "domain evaluation.blocked.human_required",
            )
        if "required_action" in blocked:
            normalized_blocked["required_action"] = _text(
                blocked["required_action"],
                "domain evaluation.blocked.required_action",
            )
        if "evidence_ref" in blocked:
            normalized_blocked["evidence_ref"] = _text(
                blocked["evidence_ref"], "domain evaluation.blocked.evidence_ref"
            )
        normalized["blocked"] = normalized_blocked
    elif status == "blocked":
        raise ValidationError("domain evaluation with status 'blocked' requires blocked")
    if "generated_at" in data:
        normalized["generated_at"] = _text(data["generated_at"], "domain evaluation.generated_at")
    return normalized


class DomainVerificationAdapter:
    """Consume structured domain evaluation payloads without domain logic."""

    name = "domain-evaluation"

    def __init__(
        self,
        *,
        supported_versions: Sequence[str] = tuple(
            sorted(SUPPORTED_DOMAIN_EVALUATION_CONTRACT_VERSIONS)
        ),
    ) -> None:
        values = _string_list(supported_versions, "supported_versions", non_empty=True)
        if len(set(values)) != len(values):
            raise ValidationError("supported_versions must not contain duplicates")
        unknown = sorted(set(values) - SUPPORTED_DOMAIN_EVALUATION_CONTRACT_VERSIONS)
        if unknown:
            raise ValidationError(
                f"unsupported domain evaluation contract_version: {', '.join(unknown)}"
            )
        self.supported_versions = frozenset(values)

    def accept(self, evaluation: Mapping[str, Any]) -> dict[str, Any]:
        """Validate and normalize an evaluation payload for the harness."""
        data = _mapping(evaluation, "domain evaluation")
        version = _text(data.get("contract_version"), "domain evaluation.contract_version")
        if version not in self.supported_versions:
            raise ValidationError(f"unsupported domain evaluation contract_version: {version!r}")
        return validate_domain_evaluation(data)


def record_domain_verification(
    store: Store,
    principal: str,
    evaluation: Mapping[str, Any],
    *,
    evaluation_id: str | None = None,
    adapter: DomainVerificationAdapter | None = None,
) -> dict[str, Any]:
    """Persist an accepted structured evaluation through the adapter boundary."""
    check_id(principal, "principal id")
    accepted = (
        adapter.accept(evaluation)
        if adapter is not None
        else validate_domain_evaluation(evaluation)
    )
    accepted_id = accepted["evaluation_id"]
    if evaluation_id is None:
        evaluation_id = accepted_id
    else:
        check_id(evaluation_id, "evaluation id")
        if evaluation_id != accepted_id:
            raise ValidationError("evaluation_id does not match domain evaluation.evaluation_id")
    record = {
        "id": evaluation_id,
        "schema_version": SCHEMA_VERSION,
        **accepted,
    }
    return store.put_record(principal, DOMAIN_VERIFICATIONS, evaluation_id, record)


@dataclass(frozen=True)
class LocalAdapterContract:
    """Declarative local adapter contract; execution is intentionally absent."""

    backend_id: str
    model_identity: Mapping[str, Any]
    runtime: Mapping[str, Any]
    supported_parameters: Mapping[str, Sequence[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        check_id(self.backend_id, "backend id")
        identity = _validate_model_identity(self.model_identity)
        runtime = _mapping(self.runtime, "runtime")
        _no_unknown(runtime, frozenset({"engine", "engine_versions", "precisions"}), "runtime")
        normalized_runtime: dict[str, Any] = {
            "engine": _text(runtime.get("engine"), "runtime.engine"),
            "precisions": _string_list(
                runtime.get("precisions"), "runtime.precisions", non_empty=True
            ),
        }
        if "engine_versions" in runtime:
            normalized_runtime["engine_versions"] = _string_list(
                runtime["engine_versions"], "runtime.engine_versions"
            )
        parameters = _mapping(self.supported_parameters, "supported_parameters")
        normalized_parameters: dict[str, frozenset[str]] = {}
        for task, values in parameters.items():
            if task not in TASKS:
                raise ValidationError(f"unsupported task in supported_parameters: {task}")
            normalized_parameters[task] = frozenset(
                _string_list(values, f"supported_parameters.{task}")
            )
        object.__setattr__(self, "model_identity", identity)
        object.__setattr__(self, "runtime", normalized_runtime)
        object.__setattr__(self, "supported_parameters", normalized_parameters)

    def as_record(self) -> dict[str, Any]:
        return {
            "backend_id": self.backend_id,
            "model_identity": dict(self.model_identity),
            "runtime": dict(self.runtime),
            "supported_parameters": {
                task: sorted(values) for task, values in sorted(self.supported_parameters.items())
            },
        }

    def invoke(
        self,
        request: InferenceRequest,
        *,
        cancel: CancelToken | None = None,
        timeout_s: float | None = None,
    ) -> InferenceResult:
        raise LocalExecutionUnavailable(
            "local adapters are contracts only; model execution is forbidden on this Mac"
        )

    def batch(
        self,
        requests: Sequence[InferenceRequest],
        *,
        batch_size: int | None = None,
        cancel: CancelToken | None = None,
        timeout_s: float | None = None,
    ) -> list[InferenceResult]:
        raise LocalExecutionUnavailable(
            "local adapters are contracts only; model execution is forbidden on this Mac"
        )


# ---------------------------------------------------------------------------
# H38: lifecycle, staged promotion and requalification
# ---------------------------------------------------------------------------

LIFECYCLE_STATES = ("candidate", "qualified", "approved", "deprecated", "withdrawn")
_LIFECYCLE_TRANSITIONS: dict[str | None, frozenset[str]] = {
    None: frozenset({"candidate"}),
    "candidate": frozenset({"qualified", "withdrawn"}),
    "qualified": frozenset({"approved", "withdrawn"}),
    "approved": frozenset({"deprecated", "withdrawn"}),
    "deprecated": frozenset({"withdrawn"}),
    "withdrawn": frozenset(),
}
_LIFECYCLE_EVIDENCE_KINDS = (QUALIFICATIONS, CAPABILITIES, MODEL_RIGHTS, MODEL_COMPATIBILITY)


class RequalificationRequired(Conflict):
    """Raised when a new revision or provider needs fresh qualification."""


def _lifecycle_chain(
    store: Store,
    pid: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
) -> list[dict[str, Any]]:
    records = [
        record
        for record in store.list_records(pid, MODEL_LIFECYCLE)
        if record.get("revision_id") == revision_id
        and record.get("role") == role
        and record.get("provider_revision") == provider_revision
    ]
    records.sort(key=lambda record: record.get("sequence", 0))
    previous_id: str | None = None
    previous_state: str | None = None
    for index, record in enumerate(records, start=1):
        if record.get("sequence") != index:
            raise ValidationError(f"broken lifecycle chain for {revision_id}: sequence gap")
        if record.get("supersedes") != previous_id:
            raise ValidationError(f"broken lifecycle chain for {revision_id}: supersedes mismatch")
        if record.get("state") not in _LIFECYCLE_TRANSITIONS[previous_state]:
            raise ValidationError(f"broken lifecycle chain for {revision_id}: illegal transition")
        previous_id = record["id"]
        previous_state = record["state"]
    return records


def current_lifecycle(
    store: Store,
    pid: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
) -> dict[str, Any] | None:
    """Return the current lifecycle head for one revision, role and provider."""
    revision_id = check_id(revision_id, "model revision id")
    role = check_id(role, "role")
    provider = _text(provider_revision, "provider_revision")
    chain = _lifecycle_chain(
        store, pid, revision_id=revision_id, role=role, provider_revision=provider
    )
    return chain[-1] if chain else None


def lifecycle_history(
    store: Store,
    pid: str,
    *,
    revision_id: str | None = None,
    role: str | None = None,
    provider_revision: str | None = None,
    state: str | None = None,
) -> list[dict[str, Any]]:
    """Return lifecycle records sorted by chain key and sequence."""
    if state is not None and state not in LIFECYCLE_STATES:
        raise ValidationError(f"unknown lifecycle state: {state}")
    records = []
    for record in store.list_records(pid, MODEL_LIFECYCLE):
        if revision_id is not None and record.get("revision_id") != revision_id:
            continue
        if role is not None and record.get("role") != role:
            continue
        if provider_revision is not None and record.get("provider_revision") != provider_revision:
            continue
        if state is not None and record.get("state") != state:
            continue
        records.append(record)
    records.sort(
        key=lambda record: (
            record["revision_id"],
            record["role"],
            record["provider_revision"],
            record["sequence"],
        )
    )
    return records


def transition_lifecycle(
    store: Store,
    pid: str,
    lifecycle_id: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
    state: str,
    evidence_refs: Sequence[str] = (),
    reasons: Sequence[str] = (),
    limitations: Sequence[str] = (),
    reconsideration_conditions: Sequence[str] = (),
    required_uses: Sequence[str] = ("hosted_use",),
    supersedes: str | None = None,
) -> dict[str, Any]:
    """Append one validated lifecycle transition to a linear per-provider chain."""
    lifecycle_id = check_id(lifecycle_id, "lifecycle id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    role_record = get_role(store, pid, role)
    provider = _text(provider_revision, "provider_revision")
    if state not in LIFECYCLE_STATES:
        raise ValidationError(f"unknown lifecycle state: {state}")
    refs = _string_list(evidence_refs, "evidence_refs")
    reasons_value = _string_list(reasons, "reasons")
    limitations_value = _string_list(limitations, "limitations")
    reconsider_value = _string_list(reconsideration_conditions, "reconsideration_conditions")

    head = current_lifecycle(
        store, pid, revision_id=revision_id, role=role, provider_revision=provider
    )
    previous_state = head["state"] if head is not None else None
    expected_supersedes = head["id"] if head is not None else None
    if supersedes != expected_supersedes:
        raise Conflict(
            f"lifecycle supersedes mismatch for {revision_id}: expected {expected_supersedes}"
        )
    if state not in _LIFECYCLE_TRANSITIONS[previous_state]:
        raise Conflict(
            f"illegal lifecycle transition for {revision_id}: {previous_state or 'none'} -> {state}"
        )

    qualification: dict[str, Any] | None = None
    rights: dict[str, Any] | None = None
    if state in ("qualified", "approved"):
        qualification = latest_passed_full_qualification(
            store, pid, revision_id, role=role, provider_revision=provider
        )
        if qualification is None:
            other_providers = {
                record["environment"].get("provider_revision")
                for record in store.list_records(pid, QUALIFICATIONS)
                if record.get("revision_id") == revision_id
                and record.get("role") == role
                and record.get("stage") == "full"
                and record.get("status") == "passed"
                and record["environment"].get("provider_revision") != provider
            } | {
                record.get("provider_revision")
                for record in store.list_records(pid, MODEL_LIFECYCLE)
                if record.get("revision_id") == revision_id
                and record.get("role") == role
                and record.get("state") in ("qualified", "approved")
                and record.get("provider_revision") != provider
            }
            if other_providers:
                raise RequalificationRequired(
                    f"{revision_id} must be requalified for role {role} under provider {provider}"
                )
            raise ValidationError(
                f"{revision_id} lacks a passed full qualification for role {role} "
                f"under provider {provider}"
            )
        behaviors = qualification.get("protected_behaviors") or {}
        if not isinstance(behaviors, Mapping):
            raise ValidationError("qualification protected_behaviors must be a mapping")
        failed = sorted(name for name, ok in behaviors.items() if not ok)
        if failed:
            raise ValidationError(
                f"qualification protected behaviors failed for {revision_id}: {', '.join(failed)}"
            )
        rights = current_rights(store, pid, revision_id)
        allowed, licence_reasons = licence_decision(rights, required_uses)
        if not allowed:
            raise AccessDenied(
                f"licence gate failed for {revision_id}: {', '.join(licence_reasons)}"
            )
        assert rights is not None
        for required_ref in (qualification["id"], rights["id"]):
            if required_ref not in refs:
                refs.append(required_ref)
        for ref in refs:
            if not any(store.has_record(pid, kind, ref) for kind in _LIFECYCLE_EVIDENCE_KINDS):
                raise ValidationError(f"unknown lifecycle evidence reference: {ref}")
    elif state in ("deprecated", "withdrawn"):
        if not reasons_value:
            raise ValidationError(f"lifecycle state {state} requires reasons")
        for ref in refs:
            if not any(store.has_record(pid, kind, ref) for kind in _LIFECYCLE_EVIDENCE_KINDS):
                raise ValidationError(f"unknown lifecycle evidence reference: {ref}")

    carried_qualification = head.get("qualification_id") if head is not None else None
    carried_rights = head.get("rights_id") if head is not None else None
    record = {
        "id": lifecycle_id,
        "schema_version": SCHEMA_VERSION,
        "revision_id": revision_id,
        "role": role,
        "provider_revision": provider,
        "state": state,
        "sequence": (head["sequence"] + 1) if head is not None else 1,
        "supersedes": supersedes,
        "previous_state": previous_state,
        "evidence_refs": refs,
        "reasons": reasons_value,
        "limitations": limitations_value,
        "reconsideration_conditions": reconsider_value,
        "qualification_id": qualification["id"] if qualification else carried_qualification,
        "rights_id": rights["id"] if rights else carried_rights,
    }
    _canonical_check(record, "lifecycle record")
    _ = role_record
    return store.put_record(pid, MODEL_LIFECYCLE, lifecycle_id, record)


def register_candidate(
    store: Store,
    pid: str,
    lifecycle_id: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
    evidence_refs: Sequence[str] = (),
    limitations: Sequence[str] = (),
    reconsideration_conditions: Sequence[str] = (),
) -> dict[str, Any]:
    """Register a revision as a lifecycle candidate for one role and provider."""
    return transition_lifecycle(
        store,
        pid,
        lifecycle_id,
        revision_id=revision_id,
        role=role,
        provider_revision=provider_revision,
        state="candidate",
        evidence_refs=evidence_refs,
        limitations=limitations,
        reconsideration_conditions=reconsideration_conditions,
        supersedes=None,
    )


def approved_models(
    store: Store,
    pid: str,
    *,
    role: str,
    provider_revision: str,
) -> list[dict[str, Any]]:
    """Return approved revisions for a role and provider without pipeline edits."""
    get_role(store, pid, role)
    provider = _text(provider_revision, "provider_revision")
    revision_ids = sorted(
        {
            record["revision_id"]
            for record in store.list_records(pid, MODEL_LIFECYCLE)
            if record.get("role") == role and record.get("provider_revision") == provider
        }
    )
    approved = []
    for revision_id in revision_ids:
        head = current_lifecycle(
            store, pid, revision_id=revision_id, role=role, provider_revision=provider
        )
        if head is not None and head["state"] == "approved":
            approved.append(get_model_revision(store, pid, revision_id))
    return approved


def requalification_reasons(
    store: Store,
    pid: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str | None = None,
    previous_revision_id: str | None = None,
) -> list[str]:
    """Return why a prior qualification or approval cannot carry over."""
    revision_id = check_id(revision_id, "model revision id")
    revision = get_model_revision(store, pid, revision_id)
    get_role(store, pid, role)
    if provider_revision is not None:
        provider_revision = _text(provider_revision, "provider_revision")
    reasons: list[str] = []
    if previous_revision_id is not None:
        previous_revision_id = check_id(previous_revision_id, "previous model revision id")
        if previous_revision_id == revision_id:
            raise ValidationError("previous_revision_id must differ from revision_id")
        previous = get_model_revision(store, pid, previous_revision_id)
        if previous["model_id"] != revision["model_id"]:
            reasons.append("model_id_changed")
        for field_name in material_changes(previous, revision):
            reasons.append(f"material_change:{field_name}")
    qualified_providers = {
        record["environment"].get("provider_revision")
        for record in store.list_records(pid, QUALIFICATIONS)
        if record.get("revision_id") == revision_id
        and record.get("role") == role
        and record.get("stage") == "full"
        and record.get("status") == "passed"
    }
    known_providers = qualified_providers | {
        record.get("provider_revision")
        for record in store.list_records(pid, MODEL_LIFECYCLE)
        if record.get("revision_id") == revision_id
        and record.get("role") == role
        and record.get("state") in ("qualified", "approved", "deprecated")
    }
    if previous_revision_id is not None:
        previous_providers = sorted(
            {
                record.get("provider_revision")
                for record in store.list_records(pid, MODEL_LIFECYCLE)
                if record.get("revision_id") == previous_revision_id
                and record.get("role") == role
                and record.get("state") == "approved"
                and record.get("provider_revision")
            }
        )
        for provider in previous_providers:
            if provider not in qualified_providers:
                reasons.append(f"qualification_missing:{provider}")
    if provider_revision is not None and provider_revision not in qualified_providers:
        others = sorted(other for other in known_providers if other and other != provider_revision)
        if others:
            for other in others:
                reasons.append(f"provider_revision_changed:{other}->{provider_revision}")
        missing = f"qualification_missing:{provider_revision}"
        if missing not in reasons:
            reasons.append(missing)
    return reasons


def reject_candidate(
    store: Store,
    pid: str,
    rejection_id: str,
    *,
    revision_id: str,
    role: str,
    provider_revision: str,
    reasons: Sequence[str],
    reconsideration_conditions: Sequence[str],
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Reject an unapproved revision and retain reasons plus reconsideration terms."""
    check_id(rejection_id, "rejection id")
    revision_id = check_id(revision_id, "model revision id")
    get_model_revision(store, pid, revision_id)
    get_role(store, pid, role)
    provider = _text(provider_revision, "provider_revision")
    head = current_lifecycle(
        store, pid, revision_id=revision_id, role=role, provider_revision=provider
    )
    if head is not None and head["state"] not in ("candidate", "qualified"):
        raise Conflict(f"cannot reject {revision_id} from lifecycle state {head['state']}")
    rejection = record_rejection(
        store,
        pid,
        rejection_id,
        revision_id=revision_id,
        role=role,
        provider_revision=provider,
        reasons=reasons,
        reconsideration_conditions=reconsideration_conditions,
        evidence_refs=evidence_refs,
    )
    if head is not None:
        transition_lifecycle(
            store,
            pid,
            _derived_id("lc", f"reject:{rejection_id}"),
            revision_id=revision_id,
            role=role,
            provider_revision=provider,
            state="withdrawn",
            evidence_refs=evidence_refs,
            reasons=reasons,
            reconsideration_conditions=reconsideration_conditions,
            supersedes=head["id"],
        )
    return rejection
