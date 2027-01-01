"""Integration programme for the application workflow and cross-repo contracts.

This module composes the existing artifact, release and principal contracts into
an end-to-end web-interface application workflow:

* authenticated design-brief submission and observable task states (INT-511/512)
* immutable source artifact revisions and isolated browser previews (INT-513/514)
* functional, responsive and accessibility verification adapters (INT-515..517)
* bounded corrective refinement and final source/evidence delivery (INT-518/519)
* cancellation and explicit failure reporting (INT-520)
* model-provider audit/qualification, cross-repository compatibility and the
  integrated release manifest (CON-108/CON-445/INT-501/INT-502)
* representative acceptance scenarios and the four-configuration comparison
  harness (INT-533/534..538)
* rollback drill and private-beta/G5 readiness support (INT-539/540)

All adapters are injected pure callables: tests exercise the contracts with
deterministic fixtures and no network, model download or real browser runs.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import release as release_policy
from .artifacts import ArtifactRegistry
from .core import (
    AccessDenied,
    Conflict,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    sha256_hex,
    utc_now,
)
from .principals import validate_manifest, web_interface_manifest_draft

SCHEMA_VERSION = "1.0"

# -- record kinds -----------------------------------------------------------
PARTICIPANT_KIND = "integration_participants"
TASK_KIND = "integration_tasks"
TASK_STATE_KIND = "integration_task_states"
SOURCE_REVISION_KIND = "integration_source_revisions"
PREVIEW_KIND = "integration_previews"
FUNCTIONAL_KIND = "integration_functional_verifications"
RESPONSIVE_KIND = "integration_responsive_verifications"
ACCESSIBILITY_KIND = "integration_accessibility_verifications"
REFINEMENT_KIND = "integration_refinements"
DELIVERY_KIND = "integration_deliveries"
PROVIDER_KIND = "integration_model_providers"
PROVIDER_AUDIT_KIND = "integration_provider_audits"
PROVIDER_QUALIFICATION_KIND = "integration_provider_qualifications"
COMPATIBILITY_KIND = "integration_compatibility_checks"
RELEASE_MANIFEST_KIND = "integration_release_manifests"
SCENARIO_KIND = "integration_acceptance_scenarios"
WORKFLOW_OUTCOME_KIND = "integration_workflow_outcomes"
COMPARISON_KIND = "integration_configuration_comparisons"
ROLLBACK_DRILL_KIND = "integration_rollback_drills"
APPROVAL_KIND = "integration_human_approvals"
GATE_EVALUATION_KIND = "integration_gate_evaluations"

# -- task states and authorization -----------------------------------------
TASK_STATES = frozenset({"queued", "running", "completed", "failed", "cancelled"})
TERMINAL_TASK_STATES = frozenset({"completed", "failed", "cancelled"})
TASK_TRANSITIONS = {
    "queued": frozenset({"running", "failed", "cancelled"}),
    "running": frozenset({"completed", "failed", "cancelled"}),
}
PARTICIPANT_SCOPES = frozenset({"task:submit", "task:cancel", "task:view"})
FAILURE_CLASSIFICATIONS = frozenset(
    {
        "invalid_brief",
        "authorization_denied",
        "preview_failed",
        "preview_isolation_violation",
        "verification_failed",
        "refinement_exhausted",
        "budget_exhausted",
        "provider_unavailable",
        "adapter_error",
        "delivery_failed",
        "internal_error",
    }
)
FAILURE_GUIDANCE = {
    "invalid_brief": "Correct the design brief and resubmit authenticated task.",
    "authorization_denied": "Grant the participant the required task scope.",
    "preview_failed": "Fix preview rendering in isolation and retry the task.",
    "preview_isolation_violation": "Move the preview outside control-plane privileges.",
    "verification_failed": "Address the reported functional/responsive/accessibility failures.",
    "refinement_exhausted": "Correction attempts or budget were exhausted; review the failures.",
    "budget_exhausted": "Increase the authorized correction budget before retrying.",
    "provider_unavailable": "Retry through an authorized compatible provider route.",
    "adapter_error": "Repair the verification or refinement adapter contract.",
    "delivery_failed": "Inspect immutable source and evidence records and redeliver.",
    "internal_error": "Report the failure with its task id and history for investigation.",
}

_PROVIDER_INTERFACES = frozenset({"remote_transport", "local_contract"})
_EMBEDDED_SECRET_KEYS = frozenset(
    {"api_key", "apikey", "secret", "secret_key", "password", "access_token", "bearer"}
)
_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,80}$")
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


# -- small validation helpers ----------------------------------------------
def _require_text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _require_int(value: Any, what: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValidationError(f"{what} must be an integer >= {minimum}")
    return value


def _require_number(value: Any, what: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a finite number >= {minimum}")
    number = float(value)
    if not math.isfinite(number) or number < minimum:
        raise ValidationError(f"{what} must be a finite number >= {minimum}")
    return number


def _require_mapping(value: Any, what: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValidationError(f"{what} must be an object")
    canonical_json(dict(value))
    return dict(value)


def _require_refs(value: Any, what: str, *, allow_empty: bool = False) -> list[str]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValidationError(f"{what} must be a sequence of references")
    refs = [_require_text(item, f"{what} reference") for item in value]
    if not refs and not allow_empty:
        raise ValidationError(f"{what} requires at least one reference")
    return refs


def _require_evidence(value: Any, what: str) -> Any:
    if isinstance(value, Mapping):
        if not value:
            raise ValidationError(f"{what} must be non-empty evidence")
        canonical_json(dict(value))
        return dict(value)
    if isinstance(value, str):
        return _require_text(value, what)
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        if not value:
            raise ValidationError(f"{what} must be non-empty evidence")
        canonical_json(list(value))
        return list(value)
    raise ValidationError(f"{what} must be non-empty text, object or list")


def _normalize_digest(value: Any, what: str) -> str:
    text = _require_text(value, what)
    if not _DIGEST_RE.match(text):
        raise ValidationError(f"{what} must be a sha256:<64 hex> digest")
    return text


def _derived_id(*parts: str) -> str:
    raw = ".".join(parts)
    if len(raw) <= 80:
        return check_id(raw, "derived id")
    return check_id(f"{raw[:24]}.{sha256_hex(raw)[:32]}", "derived id")


def _check_safe_path(path: Any) -> str:
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path:
        raise ValidationError(f"unsafe generated source path: {path!r}")
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValidationError(f"unsafe generated source path: {path!r}")
    if any(any(ord(ch) < 32 for ch in part) for part in parts):
        raise ValidationError(f"unsafe generated source path: {path!r}")
    return path


def _media_type_for_path(path: str, *, binary: bool) -> str:
    suffix = "." + path.rsplit(".", 1)[1].lower() if "." in path else ""
    mapping = {
        ".html": "text/html",
        ".htm": "text/html",
        ".css": "text/css",
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".json": "application/json",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".txt": "text/plain",
    }
    if suffix in mapping:
        return mapping[suffix]
    return "application/octet-stream" if binary else "text/plain"


# -- validated design briefs ------------------------------------------------
_BRIEF_KEYS = frozenset(
    {
        "title",
        "objective",
        "audience",
        "required_interactions",
        "viewports",
        "accessibility",
        "budget",
    }
)
_INTERACTION_KEYS = frozenset({"id", "description", "criteria"})
_VIEWPORT_KEYS = frozenset({"id", "width", "height", "label"})
_ACCESSIBILITY_KEYS = frozenset({"standard", "requirements"})
_ACCESS_REQUIREMENT_KEYS = frozenset({"id", "description"})


def validate_design_brief(brief: Any) -> dict[str, Any]:
    """Validate and normalise a design brief submitted by an authorized user."""
    data = _require_mapping(brief, "design brief")
    unknown = set(data) - _BRIEF_KEYS
    if unknown:
        raise ValidationError(f"unknown design brief fields: {sorted(unknown)}")
    missing = _BRIEF_KEYS - set(data) - {"budget"}
    if missing:
        raise ValidationError(f"design brief missing fields: {sorted(missing)}")
    normalised: dict[str, Any] = {
        "title": _require_text(data["title"], "brief title"),
        "objective": _require_text(data["objective"], "brief objective"),
        "audience": _require_text(data["audience"], "brief audience"),
    }
    interactions = data["required_interactions"]
    if isinstance(interactions, (str, bytes)) or not isinstance(interactions, Sequence):
        raise ValidationError("required_interactions must be a non-empty list")
    if not interactions:
        raise ValidationError("required_interactions must be a non-empty list")
    seen: set[str] = set()
    normalised_interactions = []
    for item in interactions:
        mapping = _require_mapping(item, "required interaction")
        if set(mapping) != _INTERACTION_KEYS:
            raise ValidationError(
                f"required interaction must have keys {sorted(_INTERACTION_KEYS)}"
            )
        iid = check_id(mapping["id"], "interaction id")
        if iid in seen:
            raise ValidationError(f"duplicate interaction id: {iid}")
        seen.add(iid)
        normalised_interactions.append(
            {
                "id": iid,
                "description": _require_text(mapping["description"], "interaction description"),
                "criteria": _require_text(mapping["criteria"], "interaction criteria"),
            }
        )
    normalised["required_interactions"] = normalised_interactions

    viewports = data["viewports"]
    if isinstance(viewports, (str, bytes)) or not isinstance(viewports, Sequence):
        raise ValidationError("viewports must be a non-empty list")
    if not viewports:
        raise ValidationError("viewports must be a non-empty list")
    seen = set()
    normalised_viewports = []
    for item in viewports:
        mapping = _require_mapping(item, "viewport")
        unknown = set(mapping) - _VIEWPORT_KEYS
        if unknown:
            raise ValidationError(f"unknown viewport fields: {sorted(unknown)}")
        vid = check_id(mapping.get("id"), "viewport id")
        if vid in seen:
            raise ValidationError(f"duplicate viewport id: {vid}")
        seen.add(vid)
        width = _require_int(mapping.get("width"), f"viewport {vid} width", minimum=1)
        height = _require_int(mapping.get("height"), f"viewport {vid} height", minimum=1)
        entry: dict[str, Any] = {"id": vid, "width": width, "height": height}
        if "label" in mapping:
            entry["label"] = _require_text(mapping["label"], "viewport label")
        normalised_viewports.append(entry)
    normalised["viewports"] = normalised_viewports

    accessibility = _require_mapping(data["accessibility"], "accessibility")
    unknown = set(accessibility) - _ACCESSIBILITY_KEYS
    if unknown:
        raise ValidationError(f"unknown accessibility fields: {sorted(unknown)}")
    requirements = accessibility.get("requirements")
    if not isinstance(requirements, Sequence) or isinstance(requirements, (str, bytes)):
        raise ValidationError("accessibility requirements must be a non-empty list")
    if not requirements:
        raise ValidationError("accessibility requirements must be a non-empty list")
    seen = set()
    normalised_requirements = []
    for item in requirements:
        mapping = _require_mapping(item, "accessibility requirement")
        if set(mapping) != _ACCESS_REQUIREMENT_KEYS:
            raise ValidationError(
                f"accessibility requirement must have keys {sorted(_ACCESS_REQUIREMENT_KEYS)}"
            )
        rid = check_id(mapping["id"], "accessibility requirement id")
        if rid in seen:
            raise ValidationError(f"duplicate accessibility requirement id: {rid}")
        seen.add(rid)
        normalised_requirements.append(
            {
                "id": rid,
                "description": _require_text(
                    mapping["description"], "accessibility requirement description"
                ),
            }
        )
    normalised_accessibility: dict[str, Any] = {"requirements": normalised_requirements}
    if "standard" in accessibility:
        normalised_accessibility["standard"] = _require_text(
            accessibility["standard"], "accessibility standard"
        )
    normalised["accessibility"] = normalised_accessibility

    budget = data.get("budget", {"max_attempts": 0, "max_cost": 0})
    budget = _require_mapping(budget, "budget")
    unknown = set(budget) - {"max_attempts", "max_cost"}
    if unknown:
        raise ValidationError(f"unknown budget fields: {sorted(unknown)}")
    normalised["budget"] = {
        "max_attempts": _require_int(budget.get("max_attempts", 0), "budget max_attempts"),
        "max_cost": _require_number(budget.get("max_cost", 0.0), "budget max_cost"),
    }
    return normalised


# -- participants and task submission/status --------------------------------
def register_participant(
    store: Store,
    pid: str,
    participant_id: str,
    *,
    display_name: str,
    scopes: Sequence[str],
    approved_by: str,
    active: bool = True,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Register an approved participant with explicit task scopes."""
    participant_id = check_id(participant_id, "participant id")
    scope_list = _require_refs(scopes, "participant scopes")
    unknown = set(scope_list) - PARTICIPANT_SCOPES
    if unknown:
        raise ValidationError(f"unknown participant scopes: {sorted(unknown)}")
    record = {
        "schema_version": SCHEMA_VERSION,
        "participant_id": participant_id,
        "display_name": _require_text(display_name, "display name"),
        "scopes": sorted(set(scope_list)),
        "approved_by": _require_text(approved_by, "approved_by"),
        "active": bool(active),
        "created_at": created_at or utc_now(),
    }
    existing = store.has_record(pid, PARTICIPANT_KIND, participant_id)
    stored = store.put_record(pid, PARTICIPANT_KIND, participant_id, record, immutable=True)
    if not existing:
        store.append_event(
            pid,
            "integration.participant_registered",
            {"participant_id": participant_id, "scopes": record["scopes"]},
            actor=record["approved_by"],
            timestamp=record["created_at"],
        )
    return stored


def _authorize(store: Store, pid: str, user_id: str, scope: str) -> dict[str, Any]:
    user_id = check_id(user_id, "user id")
    try:
        participant = store.get_record(pid, PARTICIPANT_KIND, user_id)
    except NotFound as exc:
        raise AccessDenied(f"unknown participant: {user_id}") from exc
    if not participant.get("active", False):
        raise AccessDenied(f"participant {user_id} is not active")
    if scope not in participant.get("scopes", []):
        raise AccessDenied(f"participant {user_id} lacks scope {scope}")
    return participant


def submit_design_brief(
    store: Store,
    pid: str,
    *,
    task_id: str,
    user_id: str,
    brief: Mapping[str, Any],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Submit a validated design brief as an authenticated participant."""
    task_id = check_id(task_id, "task id")
    participant = _authorize(store, pid, user_id, "task:submit")
    normalised = validate_design_brief(brief)
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "task_id": task_id,
        "user_id": participant["participant_id"],
        "brief": normalised,
        "created_at": timestamp,
    }
    if store.has_record(pid, TASK_KIND, task_id):
        existing = store.get_record(pid, TASK_KIND, task_id)
        if existing["user_id"] != record["user_id"] or existing["brief"] != normalised:
            raise Conflict(f"task {task_id} already submitted with different content")
        return existing
    stored = store.put_record(pid, TASK_KIND, task_id, record, immutable=True)
    state = {
        "schema_version": SCHEMA_VERSION,
        "task_id": task_id,
        "status": "queued",
        "created_at": timestamp,
        "updated_at": timestamp,
        "history": [{"status": "queued", "at": timestamp, "actor": user_id, "detail": None}],
        "failure": None,
        "cancellation": None,
        "delivery_id": None,
    }
    store.put_record(pid, TASK_STATE_KIND, task_id, state, immutable=False)
    store.append_event(
        pid,
        "integration.task_submitted",
        {"task_id": task_id, "user_id": user_id},
        actor=user_id,
        timestamp=timestamp,
    )
    return stored


def get_task(store: Store, pid: str, task_id: str) -> dict[str, Any]:
    check_id(task_id, "task id")
    return store.get_record(pid, TASK_KIND, task_id)


def get_task_status(store: Store, pid: str, task_id: str) -> dict[str, Any]:
    check_id(task_id, "task id")
    return store.get_record(pid, TASK_STATE_KIND, task_id)


def _save_task_state(store: Store, pid: str, state: dict[str, Any]) -> None:
    store.put_record(pid, TASK_STATE_KIND, state["task_id"], state, immutable=False)


def transition_task_status(
    store: Store,
    pid: str,
    task_id: str,
    status: str,
    *,
    detail: str | None = None,
    actor: str | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    """Move a task through the observable queued/running/terminal state machine."""
    task_id = check_id(task_id, "task id")
    if status not in TASK_STATES:
        raise ValidationError(f"unknown task status: {status!r}")
    state = get_task_status(store, pid, task_id)
    previous = state["status"]
    if previous == status:
        raise ValidationError(f"task {task_id} is already {status}")
    if previous in TERMINAL_TASK_STATES:
        raise Conflict(f"task {task_id} is already terminal ({previous})")
    if status not in TASK_TRANSITIONS.get(previous, frozenset()):
        raise ValidationError(f"invalid task transition {previous} -> {status}")
    timestamp = now or utc_now()
    state["status"] = status
    state["updated_at"] = timestamp
    state["history"].append(
        {"status": status, "at": timestamp, "actor": actor or "harness", "detail": detail}
    )
    _save_task_state(store, pid, state)
    store.append_event(
        pid,
        "integration.task_status",
        {"task_id": task_id, "from": previous, "to": status, "detail": detail},
        actor=actor or "harness",
        timestamp=timestamp,
    )
    return state


def cancel_task(
    store: Store,
    pid: str,
    *,
    task_id: str,
    user_id: str,
    reason: str | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    """Cancel a queued or running task under an authorized cancel scope."""
    task_id = check_id(task_id, "task id")
    _authorize(store, pid, user_id, "task:cancel")
    state = get_task_status(store, pid, task_id)
    if state["status"] == "cancelled":
        return state
    if state["status"] in TERMINAL_TASK_STATES:
        raise Conflict(f"cannot cancel task {task_id} in state {state['status']}")
    timestamp = now or utc_now()
    state = transition_task_status(
        store,
        pid,
        task_id,
        "cancelled",
        detail=reason or "cancelled by user",
        actor=user_id,
        now=timestamp,
    )
    state["cancellation"] = {
        "cancelled_by": user_id,
        "reason": reason,
        "cancelled_at": timestamp,
    }
    _save_task_state(store, pid, state)
    store.append_event(
        pid,
        "integration.task_cancelled",
        {"task_id": task_id, "cancelled_by": user_id, "reason": reason},
        actor=user_id,
        timestamp=timestamp,
    )
    return state


def record_task_failure(
    store: Store,
    pid: str,
    *,
    task_id: str,
    classification: str,
    detail: str,
    retryable: bool = False,
    actor: str | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    """Record a structured task failure with user-facing guidance."""
    task_id = check_id(task_id, "task id")
    if classification not in FAILURE_CLASSIFICATIONS:
        raise ValidationError(f"unknown failure classification: {classification!r}")
    detail_text = _require_text(detail, "failure detail")
    state = get_task_status(store, pid, task_id)
    if state["status"] in TERMINAL_TASK_STATES:
        raise Conflict(f"task {task_id} is already terminal ({state['status']})")
    timestamp = now or utc_now()
    state = transition_task_status(
        store,
        pid,
        task_id,
        "failed",
        detail=detail_text,
        actor=actor,
        now=timestamp,
    )
    state["failure"] = {
        "classification": classification,
        "detail": detail_text,
        "retryable": bool(retryable),
        "reported_at": timestamp,
        "guidance": FAILURE_GUIDANCE[classification],
    }
    _save_task_state(store, pid, state)
    store.append_event(
        pid,
        "integration.task_failed",
        {
            "task_id": task_id,
            "classification": classification,
            "detail": detail_text,
            "retryable": bool(retryable),
        },
        actor=actor or "harness",
        timestamp=timestamp,
    )
    return state


def task_outcome_report(store: Store, pid: str, task_id: str) -> dict[str, Any]:
    """Explain a task's observable state, cancellation and failure outcome."""
    task = get_task(store, pid, task_id)
    state = get_task_status(store, pid, task_id)
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "task_id": state["task_id"],
        "user_id": task["user_id"],
        "title": task["brief"]["title"],
        "status": state["status"],
        "updated_at": state["updated_at"],
        "history": state["history"],
        "allowed_actions": [],
        "outcome": None,
    }
    status = state["status"]
    if status == "failed":
        report["outcome"] = {"kind": "failure", **(state.get("failure") or {})}
    elif status == "cancelled":
        cancellation = state.get("cancellation") or {}
        report["outcome"] = {
            "kind": "cancelled",
            "cancelled_by": cancellation.get("cancelled_by"),
            "reason": cancellation.get("reason"),
            "cancelled_at": cancellation.get("cancelled_at"),
        }
    elif status == "completed":
        delivery_id = state.get("delivery_id")
        delivery = None
        if delivery_id and store.has_record(pid, DELIVERY_KIND, delivery_id):
            delivery = store.get_record(pid, DELIVERY_KIND, delivery_id)
        report["outcome"] = {
            "kind": "completed",
            "delivery_id": delivery_id,
            "verification_status": (
                delivery["verification"]["explicit_status"] if delivery else None
            ),
        }
    elif status == "running":
        report["allowed_actions"] = ["cancel"]
        report["outcome"] = {
            "kind": "in_progress",
            "message": "Task is running; status changes as preview and verification run.",
        }
    else:
        report["allowed_actions"] = ["cancel"]
        report["outcome"] = {
            "kind": "queued",
            "message": "Task is queued waiting for execution.",
        }
    return report


# -- immutable generated source revisions ----------------------------------
def collect_generated_source(
    store: Store,
    pid: str,
    *,
    task_id: str,
    revision: str,
    files: Mapping[str, bytes | bytearray | str],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Retain generated source files under an immutable revision identity."""
    check_id(task_id, "task id")
    task = get_task(store, pid, task_id)
    revision = check_id(revision, "source revision")
    if not isinstance(files, Mapping) or not files:
        raise ValidationError("generated source files must be a non-empty object")
    normalised: list[tuple[str, bytes]] = []
    for path, content in files.items():
        safe_path = _check_safe_path(path)
        if isinstance(content, str):
            data = content.encode("utf-8")
            binary = False
        elif isinstance(content, (bytes, bytearray)):
            data = bytes(content)
            binary = True
        else:
            raise ValidationError(f"source file {path} must be text or bytes")
        normalised.append((safe_path, data, binary))  # type: ignore[arg-type]
    normalised.sort(key=lambda item: item[0])
    if len({path for path, _, _ in normalised}) != len(normalised):
        raise ValidationError("duplicate source path after normalisation")

    file_digests = [
        {"path": path, "byte_digest": f"sha256:{sha256_hex(data)}", "byte_size": len(data)}
        for path, data, _ in normalised
    ]
    content_digest = digest_object({"files": file_digests})
    rid = _derived_id(task_id, revision)
    if store.has_record(pid, SOURCE_REVISION_KIND, rid):
        existing = store.get_record(pid, SOURCE_REVISION_KIND, rid)
        if existing["content_digest"] != content_digest:
            raise Conflict(f"source revision {revision} already collected with different content")
        return existing

    timestamp = created_at or utc_now()
    artifacts = ArtifactRegistry(store, pid)
    key = sha256_hex(f"{task_id}:{revision}")
    entries = []
    for index, (path, data, binary) in enumerate(normalised):
        artifact_id = _derived_id("gen", key[:16], f"f{index:02d}")
        media_type = _media_type_for_path(path, binary=binary)
        manifest = artifacts.create(
            artifact_id,
            owner=task["user_id"],
            artifact_type="generated_source",
            data=data,
            media_type=media_type,
            creation={
                "tool": "harness.integration",
                "task_id": task_id,
                "revision": revision,
                "path": path,
            },
            purposes=("research", "derivation"),
            metadata={"task_id": task_id, "revision": revision, "path": path},
            created_at=timestamp,
        )
        entries.append(
            {
                "path": path,
                "artifact_id": manifest["artifact_id"],
                "byte_digest": manifest["byte_digest"],
                "byte_size": manifest["byte_size"],
                "media_type": media_type,
            }
        )
    record = {
        "schema_version": SCHEMA_VERSION,
        "task_id": task_id,
        "revision": revision,
        "content_digest": content_digest,
        "files": entries,
        "artifact_ids": [entry["artifact_id"] for entry in entries],
        "created_at": timestamp,
    }
    stored = store.put_record(pid, SOURCE_REVISION_KIND, rid, record, immutable=True)
    store.append_event(
        pid,
        "integration.source_collected",
        {
            "task_id": task_id,
            "revision": revision,
            "content_digest": content_digest,
            "file_count": len(entries),
        },
        timestamp=timestamp,
    )
    return stored


def get_generated_source(store: Store, pid: str, task_id: str, revision: str) -> dict[str, Any]:
    check_id(task_id, "task id")
    check_id(revision, "source revision")
    return store.get_record(pid, SOURCE_REVISION_KIND, _derived_id(task_id, revision))


def read_generated_file(store: Store, pid: str, task_id: str, revision: str, path: str) -> bytes:
    """Read a retained source file through its immutable artifact."""
    source = get_generated_source(store, pid, task_id, revision)
    entry = next((item for item in source["files"] if item["path"] == path), None)
    if entry is None:
        raise NotFound(f"source file {path} in task {task_id} revision {revision}")
    return ArtifactRegistry(store, pid).read_bytes(entry["artifact_id"])


# -- isolated browser preview ----------------------------------------------
def evaluate_preview_isolation(boundary: Any) -> dict[str, Any]:
    """Evaluate whether a preview boundary executes outside control-plane privileges."""
    data = _require_mapping(boundary, "preview boundary")
    control_plane_identity = _require_text(
        data.get("control_plane_identity"), "control_plane_identity"
    )
    execution_identity = _require_text(data.get("execution_identity"), "execution_identity")
    control_plane_origin = _require_text(data.get("control_plane_origin"), "control_plane_origin")
    preview_origin = _require_text(data.get("preview_origin"), "preview_origin")
    credentials = data.get("credentials", [])
    if isinstance(credentials, (str, bytes)) or not isinstance(credentials, Sequence):
        raise ValidationError("preview credentials must be a list of references")
    credential_refs = [_require_text(item, "preview credential reference") for item in credentials]
    sandboxed = data.get("sandboxed")
    read_only = data.get("read_only")
    if not isinstance(sandboxed, bool) or not isinstance(read_only, bool):
        raise ValidationError("preview sandboxed and read_only must be booleans")
    network_egress = _require_text(data.get("network_egress"), "network_egress")
    if network_egress not in {"denied", "restricted", "allowed"}:
        raise ValidationError(f"invalid preview network_egress: {network_egress!r}")
    normalised = {
        "control_plane_identity": control_plane_identity,
        "execution_identity": execution_identity,
        "control_plane_origin": control_plane_origin.rstrip("/"),
        "preview_origin": preview_origin.rstrip("/"),
        "credentials": credential_refs,
        "sandboxed": sandboxed,
        "read_only": read_only,
        "network_egress": network_egress,
    }
    checks = {
        "distinct_identity": execution_identity != control_plane_identity,
        "distinct_origin": normalised["preview_origin"] != normalised["control_plane_origin"],
        "no_control_plane_credentials": not credential_refs,
        "sandboxed": sandboxed is True,
        "read_only": read_only is True,
        "network_restricted": network_egress in {"denied", "restricted"},
    }
    violations = sorted(name for name, ok in checks.items() if not ok)
    return {
        "isolated": not violations,
        "checks": checks,
        "violations": violations,
        "boundary": normalised,
    }


def integrate_browser_preview(
    store: Store,
    pid: str,
    *,
    preview_id: str,
    task_id: str,
    revision: str,
    origin: str,
    boundary: Mapping[str, Any],
    adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Register an isolated browser preview and record its observed evidence."""
    preview_id = check_id(preview_id, "preview id")
    check_id(task_id, "task id")
    source = get_generated_source(store, pid, task_id, revision)
    normalised_origin = _require_text(origin, "preview origin").rstrip("/")
    isolation = evaluate_preview_isolation(boundary)
    if not isolation["isolated"]:
        raise ValidationError(f"preview isolation requirements not met: {isolation['violations']}")
    if normalised_origin != isolation["boundary"]["preview_origin"]:
        raise ValidationError("preview origin must match the boundary preview_origin")
    if not callable(adapter):
        raise ValidationError("preview adapter must be callable")
    request = {
        "preview_id": preview_id,
        "task_id": task_id,
        "revision": revision,
        "origin": normalised_origin,
        "files": [
            {
                "path": entry["path"],
                "artifact_id": entry["artifact_id"],
                "byte_digest": entry["byte_digest"],
            }
            for entry in source["files"]
        ],
    }
    result = adapter(request)
    response = _require_mapping(result, "preview adapter result")
    status = response.get("status")
    if status not in {"passed", "failed"}:
        raise ValidationError("preview adapter status must be passed or failed")
    url = _require_text(response.get("url"), "preview url")
    evidence = _require_evidence(response.get("evidence"), "preview evidence")
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "preview_id": preview_id,
        "task_id": task_id,
        "revision": revision,
        "origin": normalised_origin,
        "status": status,
        "url": url,
        "evidence": evidence,
        "isolation": isolation,
        "created_at": timestamp,
    }
    stored = store.put_record(pid, PREVIEW_KIND, preview_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.preview_integrated",
        {
            "preview_id": preview_id,
            "task_id": task_id,
            "revision": revision,
            "status": status,
            "isolated": isolation["isolated"],
        },
        timestamp=timestamp,
    )
    return stored


def get_preview(store: Store, pid: str, preview_id: str) -> dict[str, Any]:
    check_id(preview_id, "preview id")
    return store.get_record(pid, PREVIEW_KIND, preview_id)


def _latest_preview(
    store: Store,
    pid: str,
    task_id: str,
    revision: str,
    preview_id: str | None = None,
) -> dict[str, Any]:
    if preview_id is not None:
        preview = get_preview(store, pid, preview_id)
        if preview["task_id"] != task_id or preview["revision"] != revision:
            raise ValidationError("preview does not cover the requested task revision")
        if preview["status"] != "passed":
            raise ValidationError("preview must pass before verification")
        return preview
    candidates = [
        record
        for record in store.list_records(pid, PREVIEW_KIND)
        if record["task_id"] == task_id and record["revision"] == revision
    ]
    passed = [record for record in candidates if record["status"] == "passed"]
    if not passed:
        raise ValidationError(f"no passing isolated preview for task {task_id} revision {revision}")
    passed.sort(key=lambda record: (record["created_at"], record["preview_id"]))
    return passed[-1]


# -- verification adapters (functional / responsive / accessibility) --------
def _require_verification_subject(
    store: Store, pid: str, task_id: str, revision: str, preview_id: str | None
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    task = get_task(store, pid, task_id)
    source = get_generated_source(store, pid, task_id, revision)
    preview = _latest_preview(store, pid, task_id, revision, preview_id)
    return task, source, preview


def _adapter_response(adapter: Callable[..., Any], request: Mapping[str, Any], what: str) -> dict:
    if not callable(adapter):
        raise ValidationError(f"{what} adapter must be callable")
    response = _require_mapping(adapter(request), f"{what} adapter result")
    return response


def run_functional_verification(
    store: Store,
    pid: str,
    *,
    verification_id: str,
    task_id: str,
    revision: str,
    adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    preview_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Check required interactions against the task criteria via an adapter."""
    verification_id = check_id(verification_id, "functional verification id")
    task, _, preview = _require_verification_subject(store, pid, task_id, revision, preview_id)
    interactions = task["brief"]["required_interactions"]
    request = {
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview": {"preview_id": preview["preview_id"], "origin": preview["origin"]},
        "interactions": interactions,
    }
    response = _adapter_response(adapter, request, "functional verification")
    raw_results = response.get("results")
    if isinstance(raw_results, (str, bytes)) or not isinstance(raw_results, Sequence):
        raise ValidationError("functional adapter results must be a list")
    known = {item["id"] for item in interactions}
    by_id: dict[str, dict[str, Any]] = {}
    for item in raw_results:
        entry = _require_mapping(item, "functional result")
        interaction_id = check_id(entry.get("interaction_id"), "functional interaction id")
        if interaction_id not in known:
            raise ValidationError(f"unknown interaction in functional results: {interaction_id}")
        if interaction_id in by_id:
            raise ValidationError(f"duplicate functional result: {interaction_id}")
        passed = entry.get("passed")
        if not isinstance(passed, bool):
            raise ValidationError("functional result passed must be a boolean")
        evidence = _require_evidence(entry.get("evidence"), f"functional evidence {interaction_id}")
        by_id[interaction_id] = {"passed": passed, "evidence": evidence}
    ordered = []
    failures = []
    missing = []
    for interaction in interactions:
        iid = interaction["id"]
        result = by_id.get(iid)
        if result is None:
            missing.append(iid)
            ordered.append(
                {
                    "interaction_id": iid,
                    "criteria": interaction["criteria"],
                    "covered": False,
                    "passed": False,
                    "evidence": None,
                }
            )
            failures.append(
                {
                    "kind": "functional",
                    "interaction_id": iid,
                    "reason": "interaction_not_checked",
                    "criteria": interaction["criteria"],
                }
            )
            continue
        ordered.append(
            {
                "interaction_id": iid,
                "criteria": interaction["criteria"],
                "covered": True,
                "passed": result["passed"],
                "evidence": result["evidence"],
            }
        )
        if not result["passed"]:
            failures.append(
                {
                    "kind": "functional",
                    "interaction_id": iid,
                    "reason": "criteria_not_met",
                    "criteria": interaction["criteria"],
                }
            )
    status = "passed" if ordered and all(item["passed"] for item in ordered) else "failed"
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview_id": preview["preview_id"],
        "status": status,
        "results": ordered,
        "missing_interactions": missing,
        "failures": failures,
        "created_at": timestamp,
    }
    stored = store.put_record(pid, FUNCTIONAL_KIND, verification_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.functional_verified",
        {
            "verification_id": verification_id,
            "task_id": task_id,
            "revision": revision,
            "status": status,
            "failure_count": len(failures),
        },
        timestamp=timestamp,
    )
    return stored


def run_responsive_verification(
    store: Store,
    pid: str,
    *,
    verification_id: str,
    task_id: str,
    revision: str,
    adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    preview_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Collect required viewport evidence from the preview via an adapter."""
    verification_id = check_id(verification_id, "responsive verification id")
    task, _, preview = _require_verification_subject(store, pid, task_id, revision, preview_id)
    viewports = task["brief"]["viewports"]
    request = {
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview": {"preview_id": preview["preview_id"], "origin": preview["origin"]},
        "viewports": viewports,
    }
    response = _adapter_response(adapter, request, "responsive verification")
    raw_results = response.get("viewports")
    if isinstance(raw_results, (str, bytes)) or not isinstance(raw_results, Sequence):
        raise ValidationError("responsive adapter viewports must be a list")
    required = {item["id"]: item for item in viewports}
    by_id: dict[str, dict[str, Any]] = {}
    for item in raw_results:
        entry = _require_mapping(item, "responsive viewport result")
        viewport_id = check_id(entry.get("viewport_id"), "responsive viewport id")
        expected = required.get(viewport_id)
        if expected is None:
            raise ValidationError(f"unknown viewport in responsive results: {viewport_id}")
        if viewport_id in by_id:
            raise ValidationError(f"duplicate responsive result: {viewport_id}")
        width = _require_int(entry.get("width"), "responsive viewport width", minimum=1)
        height = _require_int(entry.get("height"), "responsive viewport height", minimum=1)
        if (width, height) != (expected["width"], expected["height"]):
            raise ValidationError(
                f"viewport {viewport_id} dimensions do not match required "
                f"{expected['width']}x{expected['height']}"
            )
        status = entry.get("status")
        if status not in {"passed", "failed"}:
            raise ValidationError("responsive viewport status must be passed or failed")
        evidence = _require_evidence(entry.get("evidence"), f"viewport evidence {viewport_id}")
        findings = entry.get("findings", [])
        if isinstance(findings, (str, bytes)) or not isinstance(findings, Sequence):
            raise ValidationError("responsive viewport findings must be a list")
        normalised_findings = []
        for finding in findings:
            item = _require_mapping(finding, "responsive finding")
            normalised_findings.append(
                {
                    "rule": _require_text(item.get("rule"), "responsive finding rule"),
                    "message": _require_text(item.get("message"), "responsive finding message"),
                }
            )
        if status == "failed" and not normalised_findings:
            raise ValidationError("failed responsive viewport requires findings")
        by_id[viewport_id] = {
            "status": status,
            "width": width,
            "height": height,
            "evidence": evidence,
            "findings": normalised_findings,
        }
    ordered = []
    failures = []
    missing = []
    for viewport in viewports:
        vid = viewport["id"]
        result = by_id.get(vid)
        if result is None:
            missing.append(vid)
            ordered.append(
                {
                    "viewport_id": vid,
                    "width": viewport["width"],
                    "height": viewport["height"],
                    "covered": False,
                    "status": "failed",
                    "evidence": None,
                    "findings": [],
                }
            )
            failures.append(
                {
                    "kind": "responsive",
                    "viewport_id": vid,
                    "reason": "viewport_evidence_missing",
                    "width": viewport["width"],
                    "height": viewport["height"],
                }
            )
            continue
        ordered.append(
            {
                "viewport_id": vid,
                "width": result["width"],
                "height": result["height"],
                "covered": True,
                "status": result["status"],
                "evidence": result["evidence"],
                "findings": result["findings"],
            }
        )
        if result["status"] != "passed":
            failures.append(
                {
                    "kind": "responsive",
                    "viewport_id": vid,
                    "reason": "viewport_failed",
                    "findings": result["findings"],
                }
            )
    status = (
        "passed"
        if ordered and all(item["covered"] and item["status"] == "passed" for item in ordered)
        else "failed"
    )
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview_id": preview["preview_id"],
        "status": status,
        "results": ordered,
        "missing_viewports": missing,
        "failures": failures,
        "created_at": timestamp,
    }
    stored = store.put_record(pid, RESPONSIVE_KIND, verification_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.responsive_verified",
        {
            "verification_id": verification_id,
            "task_id": task_id,
            "revision": revision,
            "status": status,
            "viewport_count": len(ordered),
        },
        timestamp=timestamp,
    )
    return stored


def run_accessibility_verification(
    store: Store,
    pid: str,
    *,
    verification_id: str,
    task_id: str,
    revision: str,
    adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    preview_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Return accessibility requirement coverage and findings from an adapter."""
    verification_id = check_id(verification_id, "accessibility verification id")
    task, _, preview = _require_verification_subject(store, pid, task_id, revision, preview_id)
    requirements = task["brief"]["accessibility"]["requirements"]
    request = {
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview": {"preview_id": preview["preview_id"], "origin": preview["origin"]},
        "requirements": requirements,
        "standard": task["brief"]["accessibility"].get("standard"),
    }
    response = _adapter_response(adapter, request, "accessibility verification")
    raw_results = response.get("results")
    if isinstance(raw_results, (str, bytes)) or not isinstance(raw_results, Sequence):
        raise ValidationError("accessibility adapter results must be a list")
    required = {item["id"]: item for item in requirements}
    by_id: dict[str, dict[str, Any]] = {}
    for item in raw_results:
        entry = _require_mapping(item, "accessibility result")
        requirement_id = check_id(entry.get("requirement_id"), "accessibility requirement id")
        if requirement_id not in required:
            raise ValidationError(f"unknown accessibility requirement: {requirement_id}")
        if requirement_id in by_id:
            raise ValidationError(f"duplicate accessibility result: {requirement_id}")
        status = entry.get("status")
        if status not in {"passed", "failed"}:
            raise ValidationError("accessibility requirement status must be passed or failed")
        raw_findings = entry.get("findings")
        if isinstance(raw_findings, (str, bytes)) or not isinstance(raw_findings, Sequence):
            raise ValidationError("accessibility findings must be a list")
        findings = []
        for finding in raw_findings:
            finding_map = _require_mapping(finding, "accessibility finding")
            severity = finding_map.get("severity")
            if severity not in {"error", "warning", "info"}:
                raise ValidationError("accessibility finding severity is invalid")
            normalised = {
                "requirement_id": requirement_id,
                "severity": severity,
                "rule": _require_text(finding_map.get("rule"), "accessibility finding rule"),
                "message": _require_text(
                    finding_map.get("message"), "accessibility finding message"
                ),
            }
            if "evidence" in finding_map:
                normalised["evidence"] = _require_evidence(
                    finding_map["evidence"], "accessibility finding evidence"
                )
            findings.append(normalised)
        error_findings = [finding for finding in findings if finding["severity"] == "error"]
        if status == "failed" and not findings:
            raise ValidationError("failed accessibility requirement requires findings")
        if status == "passed" and error_findings:
            raise ValidationError("passed accessibility requirement cannot have error findings")
        by_id[requirement_id] = {
            "status": status,
            "findings": findings,
            "error_count": len(error_findings),
        }
    ordered = []
    flattened_findings = []
    failures = []
    missing = []
    for requirement in requirements:
        rid = requirement["id"]
        result = by_id.get(rid)
        if result is None:
            missing.append(rid)
            synthetic = {
                "requirement_id": rid,
                "severity": "error",
                "rule": "requirement_not_checked",
                "message": f"Requirement {rid} was not checked.",
            }
            ordered.append(
                {
                    "requirement_id": rid,
                    "description": requirement["description"],
                    "covered": False,
                    "status": "failed",
                    "findings": [synthetic],
                }
            )
            flattened_findings.append(synthetic)
            failures.append(
                {
                    "kind": "accessibility",
                    "requirement_id": rid,
                    "reason": "requirement_not_checked",
                }
            )
            continue
        ordered.append(
            {
                "requirement_id": rid,
                "description": requirement["description"],
                "covered": True,
                "status": result["status"],
                "findings": result["findings"],
            }
        )
        flattened_findings.extend(result["findings"])
        if result["status"] != "passed":
            failures.append(
                {
                    "kind": "accessibility",
                    "requirement_id": rid,
                    "reason": "requirement_failed",
                    "findings": result["findings"],
                }
            )
    status = (
        "passed"
        if ordered and all(item["covered"] and item["status"] == "passed" for item in ordered)
        else "failed"
    )
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "verification_id": verification_id,
        "task_id": task_id,
        "revision": revision,
        "preview_id": preview["preview_id"],
        "status": status,
        "results": ordered,
        "findings": flattened_findings,
        "missing_requirements": missing,
        "failures": failures,
        "created_at": timestamp,
    }
    stored = store.put_record(pid, ACCESSIBILITY_KIND, verification_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.accessibility_verified",
        {
            "verification_id": verification_id,
            "task_id": task_id,
            "revision": revision,
            "status": status,
            "finding_count": len(flattened_findings),
        },
        timestamp=timestamp,
    )
    return stored


def get_functional_verification(store: Store, pid: str, verification_id: str) -> dict[str, Any]:
    return store.get_record(pid, FUNCTIONAL_KIND, check_id(verification_id, "verification id"))


def get_responsive_verification(store: Store, pid: str, verification_id: str) -> dict[str, Any]:
    return store.get_record(pid, RESPONSIVE_KIND, check_id(verification_id, "verification id"))


def get_accessibility_verification(store: Store, pid: str, verification_id: str) -> dict[str, Any]:
    return store.get_record(pid, ACCESSIBILITY_KIND, check_id(verification_id, "verification id"))


# -- workflow adapter bundle and suite --------------------------------------
@dataclass(frozen=True)
class ApplicationAdapters:
    """Injected preview and verification adapters for one application run."""

    preview_boundary: Mapping[str, Any]
    preview: Callable[[Mapping[str, Any]], Mapping[str, Any]]
    functional: Callable[[Mapping[str, Any]], Mapping[str, Any]]
    responsive: Callable[[Mapping[str, Any]], Mapping[str, Any]]
    accessibility: Callable[[Mapping[str, Any]], Mapping[str, Any]]

    def __post_init__(self) -> None:
        if not isinstance(self.preview_boundary, Mapping):
            raise ValidationError("preview_boundary must be an object")
        for name in ("preview", "functional", "responsive", "accessibility"):
            if not callable(getattr(self, name)):
                raise ValidationError(f"{name} adapter must be callable")


def _latest_verification(
    store: Store, pid: str, kind: str, task_id: str, revision: str
) -> dict[str, Any] | None:
    records = [
        record
        for record in store.list_records(pid, kind)
        if record["task_id"] == task_id and record["revision"] == revision
    ]
    if not records:
        return None
    records.sort(key=lambda record: (record["created_at"], record["verification_id"]))
    return records[-1]


def _collect_failures(run: Mapping[str, Any]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    if run.get("preview", {}).get("status") != "passed":
        failures.append(
            {
                "kind": "preview",
                "preview_id": run["preview"]["preview_id"],
                "reason": "preview_failed",
            }
        )
    for name in ("functional", "responsive", "accessibility"):
        record = run.get(name)
        if record is None:
            continue
        failures.extend(record.get("failures", []))
    return failures


def evaluate_revision(
    store: Store,
    pid: str,
    *,
    task_id: str,
    revision: str,
    adapters: ApplicationAdapters,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Run preview isolation plus all three verification adapters for a revision."""
    if not isinstance(adapters, ApplicationAdapters):
        raise ValidationError("adapters must be an ApplicationAdapters instance")
    timestamp = created_at or utc_now()
    boundary = adapters.preview_boundary
    isolation = evaluate_preview_isolation(boundary)
    if not isolation["isolated"]:
        raise ValidationError(f"preview isolation requirements not met: {isolation['violations']}")
    origin = isolation["boundary"]["preview_origin"]
    preview = integrate_browser_preview(
        store,
        pid,
        preview_id=_derived_id("pv", task_id, revision),
        task_id=task_id,
        revision=revision,
        origin=origin,
        boundary=boundary,
        adapter=adapters.preview,
        created_at=timestamp,
    )
    result: dict[str, Any] = {
        "task_id": task_id,
        "revision": revision,
        "preview": preview,
        "functional": None,
        "responsive": None,
        "accessibility": None,
        "status": "failed",
        "failures": [],
    }
    if preview["status"] != "passed":
        result["failures"] = [
            {
                "kind": "preview",
                "preview_id": preview["preview_id"],
                "reason": "preview_failed",
            }
        ]
        return result
    result["functional"] = run_functional_verification(
        store,
        pid,
        verification_id=_derived_id("fv", task_id, revision),
        task_id=task_id,
        revision=revision,
        adapter=adapters.functional,
        preview_id=preview["preview_id"],
        created_at=timestamp,
    )
    result["responsive"] = run_responsive_verification(
        store,
        pid,
        verification_id=_derived_id("rv", task_id, revision),
        task_id=task_id,
        revision=revision,
        adapter=adapters.responsive,
        preview_id=preview["preview_id"],
        created_at=timestamp,
    )
    result["accessibility"] = run_accessibility_verification(
        store,
        pid,
        verification_id=_derived_id("av", task_id, revision),
        task_id=task_id,
        revision=revision,
        adapter=adapters.accessibility,
        preview_id=preview["preview_id"],
        created_at=timestamp,
    )
    result["status"] = (
        "passed"
        if all(
            result[name]["status"] == "passed"
            for name in ("functional", "responsive", "accessibility")
        )
        else "failed"
    )
    result["failures"] = _collect_failures(result)
    return result


# -- bounded corrective refinement ------------------------------------------
def _validate_refinement_authorization(
    task_id: str, authorization: Mapping[str, Any] | None
) -> dict[str, Any]:
    if authorization is None:
        raise AccessDenied("corrective refinement requires explicit authorization")
    auth = _require_mapping(authorization, "refinement authorization")
    if auth.get("revoked") is True or auth.get("active") is False:
        raise AccessDenied("corrective refinement authorization is not active")
    authorized_by = _require_text(auth.get("authorized_by"), "authorization authorized_by")
    if auth.get("task_id") != task_id:
        raise AccessDenied("corrective refinement authorization does not cover this task")
    scope = auth.get("scope", "corrective_refinement")
    if scope != "corrective_refinement":
        raise AccessDenied("authorization scope must be corrective_refinement")
    return {
        "authorized_by": authorized_by,
        "task_id": task_id,
        "scope": scope,
        "allowed_attempts": _require_int(
            auth.get("allowed_attempts"), "authorization allowed_attempts"
        ),
        "max_cost": _require_number(auth.get("max_cost"), "authorization max_cost"),
    }


def run_bounded_corrective_refinement(
    store: Store,
    pid: str,
    *,
    refinement_id: str,
    task_id: str,
    revision: str,
    authorization: Mapping[str, Any] | None,
    adapters: ApplicationAdapters,
    refine_adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    initial_run: Mapping[str, Any] | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Apply verified corrections while enforcing attempt, auth and budget bounds."""
    refinement_id = check_id(refinement_id, "refinement id")
    task = get_task(store, pid, task_id)
    source = get_generated_source(store, pid, task_id, revision)
    auth = _validate_refinement_authorization(task_id, authorization)
    if not callable(refine_adapter):
        raise ValidationError("refine_adapter must be callable")
    if not isinstance(adapters, ApplicationAdapters):
        raise ValidationError("adapters must be an ApplicationAdapters instance")
    timestamp = created_at or utc_now()
    budget = task["brief"]["budget"]
    attempts_limit = min(budget["max_attempts"], auth["allowed_attempts"])
    budget_limit = min(float(budget["max_cost"]), auth["max_cost"])

    if initial_run is None:
        current_run = evaluate_revision(
            store, pid, task_id=task_id, revision=revision, adapters=adapters, created_at=timestamp
        )
    else:
        current_run = dict(initial_run)
        if current_run.get("task_id") != task_id or current_run.get("revision") != revision:
            raise ValidationError("initial_run does not match task and revision")
    initial_verification_status = current_run["status"]
    current_revision = revision
    cost_used = 0.0
    applied_attempts = 0
    attempts: list[dict[str, Any]] = []
    status = "unresolved"
    stop_reason: str | None = None

    if initial_verification_status == "passed":
        status = "not_needed"
    else:
        while True:
            if current_run["status"] == "passed":
                status = "resolved"
                break
            if applied_attempts >= attempts_limit:
                status = "unresolved"
                stop_reason = "attempt_limit"
                break
            remaining = budget_limit - cost_used
            if remaining <= 0:
                status = "unresolved"
                stop_reason = "budget_limit"
                break
            attempt_no = applied_attempts + 1
            request = {
                "refinement_id": refinement_id,
                "task_id": task_id,
                "attempt": attempt_no,
                "brief": task["brief"],
                "revision": current_revision,
                "content_digest": source["content_digest"],
                "failures": current_run.get("failures", []),
                "remaining_budget": remaining,
            }
            response = _adapter_response(refine_adapter, request, "refinement")
            files = response.get("files")
            if not isinstance(files, Mapping) or not files:
                raise ValidationError("refinement adapter must return non-empty files")
            cost = _require_number(response.get("cost"), "refinement cost")
            summary = response.get("summary", "")
            if not isinstance(summary, str):
                raise ValidationError("refinement summary must be a string")
            if cost > remaining:
                attempts.append(
                    {
                        "attempt": attempt_no,
                        "status": "rejected_budget",
                        "requested_cost": cost,
                        "remaining_budget": remaining,
                        "revision": current_revision,
                    }
                )
                status = "unresolved"
                stop_reason = "budget_limit"
                break
            new_revision = check_id(f"{revision}.c{attempt_no}", "corrected revision")
            collected = collect_generated_source(
                store,
                pid,
                task_id=task_id,
                revision=new_revision,
                files=files,
                created_at=timestamp,
            )
            new_run = evaluate_revision(
                store,
                pid,
                task_id=task_id,
                revision=new_revision,
                adapters=adapters,
                created_at=timestamp,
            )
            cost_used += cost
            applied_attempts += 1
            attempts.append(
                {
                    "attempt": attempt_no,
                    "status": "applied",
                    "cost": cost,
                    "revision": new_revision,
                    "content_digest": collected["content_digest"],
                    "verification_status": new_run["status"],
                    "failures": new_run.get("failures", []),
                    "summary": summary,
                }
            )
            current_revision = new_revision
            source = collected
            current_run = new_run

    final_status = current_run["status"]
    record = {
        "schema_version": SCHEMA_VERSION,
        "refinement_id": refinement_id,
        "task_id": task_id,
        "initial_revision": revision,
        "final_revision": current_revision,
        "authorization": auth,
        "limits": {"max_attempts": attempts_limit, "max_cost": budget_limit},
        "attempts": attempts,
        "attempts_used": applied_attempts,
        "cost_used": cost_used,
        "remaining_budget": max(0.0, budget_limit - cost_used),
        "status": status,
        "stop_reason": stop_reason,
        "initial_verification_status": initial_verification_status,
        "final_verification_status": final_status,
        "final_failures": [] if final_status == "passed" else current_run.get("failures", []),
        "created_at": timestamp,
    }
    stored = store.put_record(pid, REFINEMENT_KIND, refinement_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.refinement",
        {
            "refinement_id": refinement_id,
            "task_id": task_id,
            "status": status,
            "attempts_used": applied_attempts,
            "cost_used": cost_used,
            "stop_reason": stop_reason,
        },
        timestamp=timestamp,
    )
    return stored


def get_refinement(store: Store, pid: str, refinement_id: str) -> dict[str, Any]:
    return store.get_record(pid, REFINEMENT_KIND, check_id(refinement_id, "refinement id"))


# -- delivery ---------------------------------------------------------------
def deliver_final_source_and_evidence(
    store: Store,
    pid: str,
    *,
    delivery_id: str,
    task_id: str,
    revision: str,
    preview_id: str | None = None,
    refinement_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Deliver implementation, preview and explicit verification status to the user."""
    delivery_id = check_id(delivery_id, "delivery id")
    task = get_task(store, pid, task_id)
    state = get_task_status(store, pid, task_id)
    if store.has_record(pid, DELIVERY_KIND, delivery_id):
        existing = store.get_record(pid, DELIVERY_KIND, delivery_id)
        if existing["task_id"] == task_id and existing["revision"] == revision:
            return existing
        raise Conflict(f"delivery {delivery_id} already exists for another task revision")
    if state["status"] in ("failed", "cancelled"):
        raise Conflict(f"cannot deliver a task in state {state['status']}")
    if state["status"] == "completed":
        raise Conflict(f"task {task_id} is already completed")
    source = get_generated_source(store, pid, task_id, revision)
    preview = _latest_preview(store, pid, task_id, revision, preview_id)
    functional = _latest_verification(store, pid, FUNCTIONAL_KIND, task_id, revision)
    responsive = _latest_verification(store, pid, RESPONSIVE_KIND, task_id, revision)
    accessibility = _latest_verification(store, pid, ACCESSIBILITY_KIND, task_id, revision)
    if functional is None or responsive is None or accessibility is None:
        raise ValidationError(
            f"missing verification evidence for task {task_id} revision {revision}"
        )
    explicit = {
        "functional": functional["status"],
        "responsive": responsive["status"],
        "accessibility": accessibility["status"],
    }
    overall = "passed" if all(value == "passed" for value in explicit.values()) else "failed"
    if overall != "passed":
        raise ValidationError("cannot deliver final source while verification is not passed")
    refinement_summary = None
    if refinement_id is not None:
        refinement = get_refinement(store, pid, refinement_id)
        if refinement["task_id"] != task_id or refinement["final_revision"] != revision:
            raise ValidationError("refinement does not end at the delivered revision")
        refinement_summary = {
            "refinement_id": refinement["refinement_id"],
            "status": refinement["status"],
            "attempts_used": refinement["attempts_used"],
            "cost_used": refinement["cost_used"],
            "remaining_budget": refinement["remaining_budget"],
        }
    timestamp = created_at or utc_now()
    body = {
        "delivery_id": delivery_id,
        "task_id": task_id,
        "user_id": task["user_id"],
        "title": task["brief"]["title"],
        "revision": revision,
        "source": {
            "revision": revision,
            "content_digest": source["content_digest"],
            "files": source["files"],
            "artifact_ids": source["artifact_ids"],
        },
        "preview": {
            "preview_id": preview["preview_id"],
            "origin": preview["origin"],
            "url": preview["url"],
            "status": preview["status"],
            "isolated": preview["isolation"]["isolated"],
            "isolation_checks": preview["isolation"]["checks"],
            "evidence": preview["evidence"],
        },
        "verification": {
            "functional": {
                "verification_id": functional["verification_id"],
                "status": functional["status"],
                "results": functional["results"],
                "failures": functional["failures"],
            },
            "responsive": {
                "verification_id": responsive["verification_id"],
                "status": responsive["status"],
                "results": responsive["results"],
                "failures": responsive["failures"],
            },
            "accessibility": {
                "verification_id": accessibility["verification_id"],
                "status": accessibility["status"],
                "results": accessibility["results"],
                "findings": accessibility["findings"],
                "failures": accessibility["failures"],
            },
            "explicit_status": explicit,
            "overall_status": overall,
        },
        "refinement": refinement_summary,
        "status": "delivered",
        "created_at": timestamp,
    }
    manifest = ArtifactRegistry(store, pid).create(
        _derived_id("delivery", delivery_id),
        owner=task["user_id"],
        artifact_type="delivery_evidence",
        data=canonical_json(body),
        media_type="application/json",
        creation={"tool": "harness.integration", "delivery_id": delivery_id, "task_id": task_id},
        inputs=[
            {"artifact_id": artifact_id, "role": "source"} for artifact_id in source["artifact_ids"]
        ],
        purposes=("research", "publication"),
        metadata={
            "task_id": task_id,
            "revision": revision,
            "delivery_id": delivery_id,
        },
        created_at=timestamp,
    )
    record = {
        "schema_version": SCHEMA_VERSION,
        **body,
        "evidence": {
            "artifact_id": manifest["artifact_id"],
            "byte_digest": manifest["byte_digest"],
        },
    }
    stored = store.put_record(pid, DELIVERY_KIND, delivery_id, record, immutable=True)
    completed = transition_task_status(
        store,
        pid,
        task_id,
        "completed",
        detail=f"delivered {delivery_id}",
        actor="harness",
        now=timestamp,
    )
    completed["delivery_id"] = delivery_id
    _save_task_state(store, pid, completed)
    store.append_event(
        pid,
        "integration.delivered",
        {
            "delivery_id": delivery_id,
            "task_id": task_id,
            "revision": revision,
            "explicit_status": explicit,
            "evidence_artifact_id": manifest["artifact_id"],
        },
        timestamp=timestamp,
    )
    return stored


def get_delivery(store: Store, pid: str, delivery_id: str) -> dict[str, Any]:
    return store.get_record(pid, DELIVERY_KIND, check_id(delivery_id, "delivery id"))


# -- integrated application workflow ---------------------------------------
def _failure_detail(failures: Sequence[Mapping[str, Any]]) -> str:
    parts = []
    for failure in failures:
        kind = failure.get("kind", "verification")
        target = (
            failure.get("interaction_id")
            or failure.get("viewport_id")
            or failure.get("requirement_id")
            or failure.get("preview_id")
            or "unknown"
        )
        reason = failure.get("reason", "failed")
        parts.append(f"{kind}:{target}:{reason}")
    return "; ".join(parts) or "verification failed without detail"


def run_application_workflow(
    store: Store,
    pid: str,
    *,
    task_id: str,
    user_id: str,
    brief: Mapping[str, Any],
    files: Mapping[str, bytes | bytearray | str],
    revision: str,
    adapters: ApplicationAdapters,
    refine_adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
    refine_authorization: Mapping[str, Any] | None = None,
    delivery_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Run submission → preview → verification → refinement → delivery end to end."""
    timestamp = created_at or utc_now()
    submit_design_brief(
        store, pid, task_id=task_id, user_id=user_id, brief=brief, created_at=timestamp
    )
    transition_task_status(
        store,
        pid,
        task_id,
        "running",
        detail="application workflow started",
        actor="harness",
        now=timestamp,
    )
    collect_generated_source(
        store,
        pid,
        task_id=task_id,
        revision=revision,
        files=files,
        created_at=timestamp,
    )
    run = evaluate_revision(
        store, pid, task_id=task_id, revision=revision, adapters=adapters, created_at=timestamp
    )
    refinement = None
    final_revision = revision
    if run["status"] != "passed" and refine_adapter is not None and refine_authorization:
        refinement = run_bounded_corrective_refinement(
            store,
            pid,
            refinement_id=_derived_id("refine", task_id),
            task_id=task_id,
            revision=revision,
            authorization=refine_authorization,
            adapters=adapters,
            refine_adapter=refine_adapter,
            initial_run=run,
            created_at=timestamp,
        )
        if refinement["status"] == "resolved":
            final_revision = refinement["final_revision"]
            run_passed = True
        else:
            run_passed = False
    else:
        run_passed = run["status"] == "passed"

    if not run_passed:
        failures = refinement["final_failures"] if refinement else run["failures"]
        kinds = {failure.get("kind") for failure in failures}
        if kinds == {"preview"}:
            classification = "preview_failed"
        elif refinement is not None and refinement["status"] == "unresolved":
            classification = "refinement_exhausted"
        else:
            classification = "verification_failed"
        record_task_failure(
            store,
            pid,
            task_id=task_id,
            classification=classification,
            detail=_failure_detail(failures),
            retryable=True,
            actor="harness",
            now=timestamp,
        )
        return {
            "task_id": task_id,
            "status": "failed",
            "delivery": None,
            "verification": run,
            "refinement": refinement,
            "report": task_outcome_report(store, pid, task_id),
        }

    delivery = deliver_final_source_and_evidence(
        store,
        pid,
        delivery_id=delivery_id or _derived_id("dlv", task_id, final_revision),
        task_id=task_id,
        revision=final_revision,
        refinement_id=(
            refinement["refinement_id"]
            if refinement and refinement["status"] == "resolved"
            else None
        ),
        created_at=timestamp,
    )
    return {
        "task_id": task_id,
        "status": "completed",
        "delivery": delivery,
        "verification": delivery["verification"],
        "preview": delivery["preview"],
        "source": delivery["source"],
        "refinement": refinement,
        "report": task_outcome_report(store, pid, task_id),
    }


# -- model-provider integration audit and qualification (CON-108/CON-445) ---
def _assert_no_embedded_secrets(value: Any, path: str = "provider") -> None:
    if isinstance(value, Mapping):
        for key, item in value.items():
            normalised = str(key).lower().replace("-", "_")
            if normalised in _EMBEDDED_SECRET_KEYS and item not in (None, "", [], {}):
                raise ValidationError(
                    f"embedded credential material is not allowed at {path}.{key}; "
                    "reference credentials by environment variable"
                )
            _assert_no_embedded_secrets(item, f"{path}.{key}")
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        for index, item in enumerate(value):
            _assert_no_embedded_secrets(item, f"{path}[{index}]")


def _normalize_provider(provider: Any) -> dict[str, Any]:
    data = _require_mapping(provider, "model provider")
    _assert_no_embedded_secrets(data)
    provider_id = check_id(data.get("provider_id"), "provider id")
    interface = data.get("interface")
    if interface not in _PROVIDER_INTERFACES:
        raise ValidationError(f"provider interface must be one of {sorted(_PROVIDER_INTERFACES)}")
    capabilities = _require_mapping(data.get("capabilities"), "provider capabilities")
    if not capabilities:
        raise ValidationError("provider capabilities must be non-empty")
    clean_capabilities = {}
    for name, detail in capabilities.items():
        capability = _require_text(name, "provider capability")
        if isinstance(detail, str):
            clean_capabilities[capability] = _require_text(detail, "provider capability detail")
        else:
            clean_capabilities[capability] = _require_mapping(
                detail, f"provider capability {capability}"
            )
    auth = _require_mapping(data.get("auth"), "provider authentication boundary")
    mode = auth.get("mode")
    if mode not in {"injected_transport", "env_api_key", "scoped_identity", "none"}:
        raise ValidationError(f"invalid provider authentication mode: {mode!r}")
    client_visible = auth.get("client_visible")
    if not isinstance(client_visible, bool):
        raise ValidationError("provider auth client_visible must be a boolean")
    credential_source = auth.get("credential_source")
    if mode == "env_api_key":
        env_name = _require_text(credential_source, "provider credential_source")
        env_key = env_name.split(":", 1)[1] if env_name.startswith("env:") else env_name
        if not _ENV_NAME_RE.match(env_key):
            raise ValidationError("provider credential_source must name an environment variable")
        credential_source = f"env:{env_key}"
    elif credential_source is not None:
        credential_source = _require_text(credential_source, "provider credential_source")
    auth_scopes = auth.get("scopes")
    scopes = (
        _require_refs(auth_scopes, "provider auth scopes", allow_empty=True)
        if auth_scopes is not None
        else []
    )
    authorization_status = data.get("authorization_status", "unapproved")
    if authorization_status not in {"approved", "unapproved", "suspended"}:
        raise ValidationError("provider authorization_status is invalid")
    endpoint = data.get("endpoint")
    if endpoint is not None:
        endpoint = _require_text(endpoint, "provider endpoint")
        if not endpoint.startswith(("https://", "http://")):
            raise ValidationError("provider endpoint must be an http(s) URL")
    return {
        "provider_id": provider_id,
        "name": _require_text(data.get("name"), "provider name"),
        "interface": interface,
        "capabilities": clean_capabilities,
        "auth": {
            "mode": mode,
            "client_visible": client_visible,
            "credential_source": credential_source,
            "scopes": sorted(set(scopes)),
        },
        "endpoint": endpoint,
        "authorization_status": authorization_status,
        "qualification_id": data.get("qualification_id"),
        "notes": data.get("notes", ""),
    }


def register_model_provider(
    store: Store, pid: str, provider: Mapping[str, Any], *, created_at: str | None = None
) -> dict[str, Any]:
    """Register a provider declaration for audit and qualification."""
    normalised = _normalize_provider(provider)
    record = {
        "schema_version": SCHEMA_VERSION,
        **normalised,
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, PROVIDER_KIND, normalised["provider_id"], record, immutable=True)
    store.append_event(
        pid,
        "integration.model_provider_registered",
        {"provider_id": normalised["provider_id"], "interface": normalised["interface"]},
        timestamp=record["created_at"],
    )
    return stored


def audit_model_provider_integration(
    store: Store,
    pid: str,
    *,
    audit_id: str,
    providers: Sequence[Mapping[str, Any]] | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Audit supported providers, their capabilities and authentication boundaries."""
    audit_id = check_id(audit_id, "provider audit id")
    if providers is None:
        raw_providers = store.list_records(pid, PROVIDER_KIND)
    else:
        raw_providers = list(providers)
    if not raw_providers:
        raise ValidationError("provider audit requires at least one provider declaration")
    normalised = [_normalize_provider(provider) for provider in raw_providers]
    normalised.sort(key=lambda item: item["provider_id"])
    ids = [item["provider_id"] for item in normalised]
    if len(set(ids)) != len(ids):
        raise ValidationError("duplicate provider id in audit")
    capability_matrix: dict[str, list[str]] = {}
    authentication_boundaries: dict[str, dict[str, Any]] = {}
    gaps: list[str] = []
    for provider in normalised:
        capability_matrix[provider["provider_id"]] = sorted(provider["capabilities"])
        authentication_boundaries[provider["provider_id"]] = provider["auth"]
        if provider["auth"]["client_visible"]:
            gaps.append(f"client_visible_credentials:{provider['provider_id']}")
        if provider["authorization_status"] != "approved":
            gaps.append(f"provider_unapproved:{provider['provider_id']}")
        if provider.get("qualification_id") is None:
            gaps.append(f"provider_unqualified:{provider['provider_id']}")
    all_capabilities = sorted({name for item in capability_matrix.values() for name in item})
    record = {
        "schema_version": SCHEMA_VERSION,
        "audit_id": audit_id,
        "providers": normalised,
        "supported_providers": ids,
        "supported_capabilities": all_capabilities,
        "capability_matrix": capability_matrix,
        "authentication_boundaries": authentication_boundaries,
        "gaps": gaps,
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, PROVIDER_AUDIT_KIND, audit_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.provider_audited",
        {
            "audit_id": audit_id,
            "provider_count": len(normalised),
            "gap_count": len(gaps),
        },
        timestamp=record["created_at"],
    )
    return stored


def get_provider_audit(store: Store, pid: str, audit_id: str) -> dict[str, Any]:
    return store.get_record(pid, PROVIDER_AUDIT_KIND, check_id(audit_id, "audit id"))


def qualify_model_provider_adapter(
    store: Store,
    pid: str,
    *,
    qualification_id: str,
    provider: Mapping[str, Any],
    adapter: Callable[[Mapping[str, Any]], Mapping[str, Any]],
    tasks: Sequence[Mapping[str, Any]],
    authorization: Mapping[str, Any],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Run representative provider tasks through an authorized live-transport adapter.

    The adapter is injected so no network call happens here.  Authorization must
    name an approved operator, an environment variable holding the credential
    (never the credential itself), an approved task list and a call budget.
    """
    qualification_id = check_id(qualification_id, "qualification id")
    clean_provider = _normalize_provider(provider)
    if clean_provider["authorization_status"] != "approved":
        raise AccessDenied("provider must be approved before live qualification")
    if not callable(adapter):
        raise ValidationError("provider qualification adapter must be callable")
    if isinstance(tasks, (str, bytes)) or not isinstance(tasks, Sequence) or not tasks:
        raise ValidationError("provider qualification tasks must be a non-empty list")
    auth = _require_mapping(authorization, "provider qualification authorization")
    approved_by = _require_text(auth.get("approved_by"), "authorization approved_by")
    credential_env = _require_text(auth.get("credential_env"), "authorization credential_env")
    env_name = (
        credential_env.split(":", 1)[1] if credential_env.startswith("env:") else credential_env
    )
    if not _ENV_NAME_RE.match(env_name):
        raise ValidationError("credential_env must name an environment variable")
    if not os.environ.get(env_name):
        raise ValidationError(
            f"credential environment variable {env_name} is not configured; "
            "authorized credentials are required for live qualification"
        )
    max_calls = _require_int(auth.get("max_calls"), "authorization max_calls", minimum=1)
    approved_task_ids = _require_refs(auth.get("approved_tasks"), "authorization approved_tasks")
    if len(tasks) > max_calls:
        raise ValidationError("task count exceeds authorized max_calls")
    results = []
    for index, task in enumerate(tasks):
        request = _require_mapping(task, f"qualification task {index}")
        task_id = check_id(request.get("task_id"), "qualification task id")
        if task_id not in approved_task_ids:
            raise AccessDenied(f"task {task_id} is not in the authorized approved_tasks")
        response = _adapter_response(adapter, request, "provider qualification")
        status = response.get("status")
        if status not in {"completed", "failed"}:
            raise ValidationError("provider qualification task status must be completed or failed")
        latency = _require_number(response.get("latency_s"), "provider task latency_s")
        tokens = _require_int(response.get("tokens", 0), "provider task tokens")
        output = response.get("output")
        if status == "completed":
            output = _require_text(output, "provider task output")
        results.append(
            {
                "task_id": task_id,
                "status": status,
                "output": output if status == "completed" else None,
                "latency_s": latency,
                "tokens": tokens,
            }
        )
    passed = all(item["status"] == "completed" for item in results)
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "qualification_id": qualification_id,
        "provider_id": clean_provider["provider_id"],
        "provider": clean_provider,
        "authorization": {
            "approved_by": approved_by,
            "credential_env": f"env:{env_name}",
            "max_calls": max_calls,
            "approved_tasks": sorted(set(approved_task_ids)),
        },
        "results": results,
        "status": "passed" if passed else "failed",
        "created_at": timestamp,
    }
    stored = store.put_record(
        pid, PROVIDER_QUALIFICATION_KIND, qualification_id, record, immutable=True
    )
    store.append_event(
        pid,
        "integration.provider_qualified",
        {
            "qualification_id": qualification_id,
            "provider_id": clean_provider["provider_id"],
            "status": record["status"],
            "task_count": len(results),
        },
        actor=approved_by,
        timestamp=timestamp,
    )
    return stored


def get_provider_qualification(store: Store, pid: str, qualification_id: str) -> dict[str, Any]:
    return store.get_record(
        pid, PROVIDER_QUALIFICATION_KIND, check_id(qualification_id, "qualification id")
    )


# -- cross-repository compatibility checks (INT-501) -----------------------
DEFAULT_REQUIRED_CONTRACTS = (
    "harness",
    "model_artifact_adapter",
    "web_interface_principal",
    "domain_verification_adapter",
)
DEFAULT_CONTRACT_REQUIREMENTS = (
    {
        "consumer": "model_artifact_adapter",
        "contract": "harness",
        "requirement": ">=1.0,<2.0",
    },
    {
        "consumer": "web_interface_principal",
        "contract": "harness",
        "requirement": ">=1.0,<2.0",
    },
    {
        "consumer": "web_interface_principal",
        "contract": "model_artifact_adapter",
        "requirement": ">=1.0,<2.0",
    },
    {
        "consumer": "domain_verification_adapter",
        "contract": "harness",
        "requirement": ">=1.0,<2.0",
    },
    {
        "consumer": "domain_verification_adapter",
        "contract": "web_interface_principal",
        "requirement": ">=1.0,<2.0",
    },
)
_CONTRACT_CLAUSE_RE = re.compile(r"^(>=|<=|>|<|=)?\s*(\d+\.\d+(?:\.\d+)?)$")


def _version_tuple(version: str) -> tuple[int, int, int]:
    return release_policy.parse_version(version)


def _version_matches_requirement(version: str, requirement: str) -> bool:
    clauses = [part.strip() for part in requirement.split(",") if part.strip()]
    if not clauses:
        raise ValidationError("version requirement must not be empty")
    current = _version_tuple(version)
    for clause in clauses:
        match = _CONTRACT_CLAUSE_RE.match(clause)
        if match is None:
            raise ValidationError(f"invalid version requirement clause: {clause!r}")
        operator = match.group(1) or "="
        target = _version_tuple(match.group(2))
        if operator == ">=" and not current >= target:
            return False
        if operator == "<=" and not current <= target:
            return False
        if operator == ">" and not current > target:
            return False
        if operator == "<" and not current < target:
            return False
        if operator == "=" and current != target:
            return False
    return True


def _normalize_contracts(contracts: Any) -> dict[str, dict[str, Any]]:
    data = _require_mapping(contracts, "contracts")
    if not data:
        raise ValidationError("contracts must be non-empty")
    normalised = {}
    for name, declaration in data.items():
        contract_name = check_id(name, "contract name")
        mapping = _require_mapping(declaration, f"contract {contract_name}")
        version = _require_text(mapping.get("version"), f"contract {contract_name} version")
        _version_tuple(version)
        entry: dict[str, Any] = {"version": version}
        for key in ("implementation", "reference"):
            if key in mapping:
                entry[key] = _require_text(mapping[key], f"contract {contract_name} {key}")
        if "digest" in mapping:
            entry["digest"] = _normalize_digest(
                mapping["digest"], f"contract {contract_name} digest"
            )
        normalised[contract_name] = entry
    return normalised


def qualify_contract_combination(
    store: Store,
    pid: str,
    *,
    qualification_id: str,
    contracts: Mapping[str, Mapping[str, Any]],
    requirements: Sequence[Mapping[str, str]] | None = None,
    required_contracts: Sequence[str] | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Qualify a supported combination of cross-repository contracts."""
    qualification_id = check_id(qualification_id, "compatibility qualification id")
    normalised_contracts = _normalize_contracts(contracts)
    required = list(
        DEFAULT_REQUIRED_CONTRACTS if required_contracts is None else required_contracts
    )
    required = [check_id(name, "required contract") for name in required]
    checks_spec = DEFAULT_CONTRACT_REQUIREMENTS if requirements is None else requirements
    if isinstance(checks_spec, (str, bytes)) or not isinstance(checks_spec, Sequence):
        raise ValidationError("contract requirements must be a sequence")
    missing = sorted(name for name in required if name not in normalised_contracts)
    checks = []
    for spec in checks_spec:
        item = _require_mapping(spec, "contract requirement")
        consumer = _require_text(item.get("consumer"), "requirement consumer")
        contract = _require_text(item.get("contract"), "requirement contract")
        requirement = _require_text(item.get("requirement"), "requirement expression")
        version = normalised_contracts.get(contract, {}).get("version")
        satisfied = version is not None and _version_matches_requirement(version, requirement)
        checks.append(
            {
                "consumer": consumer,
                "contract": contract,
                "requirement": requirement,
                "version": version,
                "satisfied": satisfied,
            }
        )
    issues: list[str] = [f"missing_contract:{name}" for name in missing]
    issues.extend(
        f"incompatible:{item['consumer']}->{item['contract']}"
        for item in checks
        if not item["satisfied"]
    )
    record = {
        "schema_version": SCHEMA_VERSION,
        "qualification_id": qualification_id,
        "contracts": normalised_contracts,
        "required_contracts": required,
        "missing_contracts": missing,
        "requirements": checks,
        "qualified": not issues,
        "issues": issues,
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, COMPATIBILITY_KIND, qualification_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.compatibility_checked",
        {
            "qualification_id": qualification_id,
            "qualified": record["qualified"],
            "issue_count": len(issues),
        },
        timestamp=record["created_at"],
    )
    return stored


def get_compatibility_check(store: Store, pid: str, qualification_id: str) -> dict[str, Any]:
    return store.get_record(pid, COMPATIBILITY_KIND, check_id(qualification_id, "qualification id"))


# -- integrated release manifest (INT-502) ----------------------------------
def _normalize_immutable_reference(
    store: Store, pid: str, kind: str, reference: Any
) -> dict[str, Any]:
    data = _require_mapping(reference, f"{kind} reference")
    text = _require_text(data.get("reference"), f"{kind} reference")
    digest = data.get("digest")
    artifact_id = data.get("artifact_id")
    resolved_digest = None
    if artifact_id is not None:
        artifact_id = check_id(artifact_id, f"{kind} artifact id")
        registry = ArtifactRegistry(store, pid)
        if not registry.exists(artifact_id):
            raise ValidationError(f"{kind} artifact {artifact_id} does not exist")
        manifest = registry.get(artifact_id)
        resolved_digest = manifest["byte_digest"]
        if digest is not None:
            given = _normalize_digest(digest, f"{kind} digest")
            if given != resolved_digest:
                raise ValidationError(f"{kind} digest does not match artifact {artifact_id}")
    if digest is not None:
        digest = _normalize_digest(digest, f"{kind} digest")
    digest = resolved_digest or digest
    if digest is None:
        raise ValidationError(f"{kind} reference requires an immutable digest or artifact_id")
    normalized = {"reference": text, "digest": digest}
    if "version" in data:
        normalized["version"] = _require_text(data["version"], f"{kind} version")
    if artifact_id is not None:
        normalized["artifact_id"] = artifact_id
    return normalized


def publish_integrated_release_manifest(
    store: Store,
    pid: str,
    *,
    manifest_id: str,
    model: Mapping[str, Any],
    harness: Mapping[str, Any],
    policy: Mapping[str, Any],
    renderer: Mapping[str, Any],
    compatibility_id: str,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Record immutable model, harness, policy and renderer references."""
    manifest_id = check_id(manifest_id, "release manifest id")
    compatibility = get_compatibility_check(store, pid, compatibility_id)
    if not compatibility.get("qualified"):
        raise ValidationError(
            f"compatibility check {compatibility_id} is not qualified: {compatibility['issues']}"
        )
    references = {
        "model": _normalize_immutable_reference(store, pid, "model", model),
        "harness": _normalize_immutable_reference(store, pid, "harness", harness),
        "policy": _normalize_immutable_reference(store, pid, "policy", policy),
        "renderer": _normalize_immutable_reference(store, pid, "renderer", renderer),
    }
    timestamp = created_at or utc_now()
    unsigned = {
        "schema_version": SCHEMA_VERSION,
        "manifest_id": manifest_id,
        "references": references,
        "compatibility": {
            "qualification_id": compatibility["qualification_id"],
            "contracts": compatibility["contracts"],
            "qualified": True,
        },
        "created_at": timestamp,
    }
    record = {**unsigned, "manifest_digest": digest_object(unsigned)}
    stored = store.put_record(pid, RELEASE_MANIFEST_KIND, manifest_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.release_manifest_published",
        {
            "manifest_id": manifest_id,
            "manifest_digest": record["manifest_digest"],
            "compatibility_id": compatibility["qualification_id"],
        },
        timestamp=timestamp,
    )
    return stored


def get_integrated_release_manifest(store: Store, pid: str, manifest_id: str) -> dict[str, Any]:
    return store.get_record(
        pid, RELEASE_MANIFEST_KIND, check_id(manifest_id, "release manifest id")
    )


def verify_integrated_release_manifest(store: Store, pid: str, manifest_id: str) -> dict[str, Any]:
    """Recompute and verify an integrated release manifest."""
    manifest = get_integrated_release_manifest(store, pid, manifest_id)
    problems: list[str] = []
    unsigned = {key: value for key, value in manifest.items() if key != "manifest_digest"}
    if manifest.get("manifest_digest") != digest_object(unsigned):
        problems.append("manifest_digest_mismatch")
    registry = ArtifactRegistry(store, pid)
    for kind, reference in manifest["references"].items():
        if "artifact_id" in reference:
            artifact_id = reference["artifact_id"]
            if not registry.exists(artifact_id):
                problems.append(f"missing_artifact:{kind}:{artifact_id}")
                continue
            verification = registry.verify(artifact_id)
            if not verification["valid"]:
                problems.append(f"invalid_artifact:{kind}:{artifact_id}")
            if verification["byte_digest"] != reference["digest"]:
                problems.append(f"digest_mismatch:{kind}:{artifact_id}")
    return {"manifest_id": manifest_id, "valid": not problems, "problems": problems}


# -- representative acceptance scenarios (INT-533) ---------------------------
def _default_scenario_specs() -> list[dict[str, Any]]:
    return [
        {
            "scenario_id": "landing_page",
            "title": "Product landing page",
            "description": "A single-page product landing experience with a signup and pricing.",
            "brief": {
                "title": "Product landing page",
                "objective": "Present the product and convert visitors to a trial signup.",
                "audience": "Prospective customers evaluating a web product.",
                "required_interactions": [
                    {
                        "id": "hero_signup",
                        "description": "Primary call to action opens the signup form.",
                        "criteria": "Activating the primary CTA reveals a labelled signup form.",
                    },
                    {
                        "id": "pricing_toggle",
                        "description": "Billing period toggle updates displayed prices.",
                        "criteria": "Selecting annual billing updates every price label.",
                    },
                ],
                "viewports": [
                    {"id": "mobile", "width": 375, "height": 812},
                    {"id": "desktop", "width": 1440, "height": 900},
                ],
                "accessibility": {
                    "standard": "WCAG 2.2 AA",
                    "requirements": [
                        {
                            "id": "contrast",
                            "description": "Text and controls meet AA contrast ratios.",
                        },
                        {
                            "id": "keyboard",
                            "description": "All interactive controls are keyboard reachable.",
                        },
                    ],
                },
                "budget": {"max_attempts": 2, "max_cost": 1.0},
            },
            "expected": {
                "functional": {
                    "interaction_ids": ["hero_signup", "pricing_toggle"],
                    "status": "passed",
                },
                "responsive": {"viewport_ids": ["mobile", "desktop"], "status": "passed"},
                "accessibility": {
                    "requirement_ids": ["contrast", "keyboard"],
                    "status": "passed",
                },
                "overall_status": "passed",
                "preview_isolated": True,
            },
        },
        {
            "scenario_id": "status_dashboard",
            "title": "Status dashboard",
            "description": "A responsive dashboard showing filterable status cards.",
            "brief": {
                "title": "Status dashboard",
                "objective": "Let operators filter and inspect service status cards.",
                "audience": "Operations staff monitoring a service.",
                "required_interactions": [
                    {
                        "id": "range_filter",
                        "description": "Range filter restricts visible status entries.",
                        "criteria": "Choosing the last hour shows only entries from the last hour.",
                    },
                    {
                        "id": "export_events",
                        "description": "Export action produces a downloadable event report.",
                        "criteria": "Activating export creates a labelled download link.",
                    },
                ],
                "viewports": [
                    {"id": "tablet", "width": 768, "height": 1024},
                    {"id": "wide", "width": 1280, "height": 800},
                ],
                "accessibility": {
                    "standard": "WCAG 2.2 AA",
                    "requirements": [
                        {
                            "id": "focus_order",
                            "description": "Keyboard focus order follows visual reading order.",
                        },
                        {
                            "id": "status_messages",
                            "description": "Status updates are exposed as live regions.",
                        },
                    ],
                },
                "budget": {"max_attempts": 1, "max_cost": 0.5},
            },
            "expected": {
                "functional": {
                    "interaction_ids": ["range_filter", "export_events"],
                    "status": "passed",
                },
                "responsive": {"viewport_ids": ["tablet", "wide"], "status": "passed"},
                "accessibility": {
                    "requirement_ids": ["focus_order", "status_messages"],
                    "status": "passed",
                },
                "overall_status": "passed",
                "preview_isolated": True,
            },
        },
    ]


def _validate_scenario_spec(spec: Any) -> dict[str, Any]:
    data = _require_mapping(spec, "acceptance scenario")
    required = {"scenario_id", "title", "description", "brief", "expected"}
    if set(data) != required:
        raise ValidationError(f"acceptance scenario must have keys {sorted(required)}")
    scenario_id = check_id(data["scenario_id"], "scenario id")
    brief = validate_design_brief(data["brief"])
    expected_raw = _require_mapping(data["expected"], "scenario expected behaviour")
    expected_required = {"functional", "responsive", "accessibility", "overall_status"}
    expected_allowed = expected_required | {"preview_isolated"}
    if not expected_required <= set(expected_raw) <= expected_allowed:
        raise ValidationError(f"scenario expected must have keys {sorted(expected_required)}")
    expected: dict[str, Any] = {}
    checks = (
        ("functional", "interaction_ids", "required_interactions"),
        ("responsive", "viewport_ids", "viewports"),
        ("accessibility", "requirement_ids", "accessibility"),
    )
    for name, ids_key, brief_key in checks:
        item = _require_mapping(expected_raw[name], f"scenario expected {name}")
        if set(item) != {ids_key, "status"}:
            raise ValidationError(f"scenario expected {name} must have keys {ids_key} and status")
        ids = _require_refs(item[ids_key], f"scenario expected {name} ids")
        if name == "accessibility":
            brief_ids = [req["id"] for req in brief["accessibility"]["requirements"]]
        else:
            brief_ids = [entry["id"] for entry in brief[brief_key]]
        if sorted(ids) != sorted(brief_ids):
            raise ValidationError(f"scenario expected {name} ids must match the design brief")
        status = item["status"]
        if status not in {"passed", "failed"}:
            raise ValidationError(f"scenario expected {name} status is invalid")
        expected[name] = {ids_key: ids, "status": status}
    if expected_raw["overall_status"] not in {"passed", "failed"}:
        raise ValidationError("scenario expected overall_status is invalid")
    expected["overall_status"] = expected_raw["overall_status"]
    isolated = expected_raw.get("preview_isolated", True)
    if not isinstance(isolated, bool):
        raise ValidationError("scenario preview_isolated must be a boolean")
    expected["preview_isolated"] = isolated
    return {
        "scenario_id": scenario_id,
        "title": _require_text(data["title"], "scenario title"),
        "description": _require_text(data["description"], "scenario description"),
        "brief": brief,
        "expected": expected,
        "created_at": utc_now(),
    }


def register_acceptance_scenarios(
    store: Store,
    pid: str,
    *,
    scenarios: Sequence[Mapping[str, Any]] | None = None,
    created_at: str | None = None,
) -> list[dict[str, Any]]:
    """Register representative acceptance scenarios with observable expectations."""
    specs = _default_scenario_specs() if scenarios is None else list(scenarios)
    if not specs:
        raise ValidationError("at least one acceptance scenario is required")
    records = []
    timestamp = created_at or utc_now()
    for spec in specs:
        scenario = _validate_scenario_spec(spec)
        scenario["created_at"] = timestamp
        stored = store.put_record(
            pid, SCENARIO_KIND, scenario["scenario_id"], scenario, immutable=True
        )
        store.append_event(
            pid,
            "integration.acceptance_scenario_registered",
            {"scenario_id": scenario["scenario_id"]},
            timestamp=timestamp,
        )
        records.append(stored)
    return records


def list_acceptance_scenarios(store: Store, pid: str) -> list[dict[str, Any]]:
    return store.list_records(pid, SCENARIO_KIND)


def get_acceptance_scenario(store: Store, pid: str, scenario_id: str) -> dict[str, Any]:
    return store.get_record(pid, SCENARIO_KIND, check_id(scenario_id, "scenario id"))


def evaluate_acceptance_scenario(
    store: Store, pid: str, *, scenario_id: str, delivery_id: str
) -> dict[str, Any]:
    """Compare a delivered application's explicit evidence with a scenario."""
    scenario = get_acceptance_scenario(store, pid, scenario_id)
    delivery = get_delivery(store, pid, delivery_id)
    task = get_task(store, pid, delivery["task_id"])
    if task["brief"] != scenario["brief"]:
        raise ValidationError("delivery task brief does not match the acceptance scenario")
    expected = scenario["expected"]
    verification = delivery["verification"]
    checks: dict[str, bool] = {}
    functional = verification["functional"]
    checks["functional_ids"] = [
        item["interaction_id"] for item in functional["results"]
    ] == expected["functional"]["interaction_ids"]
    checks["functional_status"] = functional["status"] == expected["functional"]["status"]
    responsive = verification["responsive"]
    checks["responsive_ids"] = [item["viewport_id"] for item in responsive["results"]] == expected[
        "responsive"
    ]["viewport_ids"]
    checks["responsive_status"] = responsive["status"] == expected["responsive"]["status"]
    accessibility = verification["accessibility"]
    checks["accessibility_ids"] = [
        item["requirement_id"] for item in accessibility["results"]
    ] == expected["accessibility"]["requirement_ids"]
    checks["accessibility_status"] = accessibility["status"] == expected["accessibility"]["status"]
    checks["overall_status"] = verification["overall_status"] == expected["overall_status"]
    checks["preview_isolated"] = delivery["preview"]["isolated"] == expected["preview_isolated"]
    return {
        "scenario_id": scenario_id,
        "delivery_id": delivery_id,
        "satisfied": all(checks.values()),
        "checks": checks,
    }


# -- workflow outcomes and four-configuration comparison (INT-534..538) -----
FOUR_CONFIGURATIONS = (
    "direct_original",
    "direct_trained",
    "harness_original",
    "harness_trained",
)


def _normalize_verification_outcome(verification: Any) -> dict[str, Any]:
    data = _require_mapping(verification, "workflow verification")
    passed = _require_int(data.get("passed"), "verification passed count")
    total = _require_int(data.get("total"), "verification total", minimum=1)
    if passed > total:
        raise ValidationError("verification passed count cannot exceed total")
    result: dict[str, Any] = {
        "passed": passed,
        "total": total,
        "score": passed / total,
    }
    if "checks" in data:
        result["checks"] = _require_mapping(data["checks"], "verification checks")
    return result


def _normalize_resources(resources: Any) -> dict[str, Any]:
    data = _require_mapping(resources, "workflow resources")
    return {
        "cost": _require_number(data.get("cost"), "resource cost"),
        "tokens": _require_int(data.get("tokens"), "resource tokens"),
        "latency_s": _require_number(data.get("latency_s"), "resource latency_s"),
    }


def record_workflow_outcome(
    store: Store,
    pid: str,
    *,
    outcome_id: str,
    configuration: str,
    task_id: str,
    source: Mapping[str, Any],
    verification: Mapping[str, Any],
    resources: Mapping[str, Any],
    evidence_refs: Sequence[str],
    harness: Mapping[str, Any] | None = None,
    independent_of_harness: bool | None = None,
    delivery_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Record one qualification outcome for a four-configuration workflow run."""
    outcome_id = check_id(outcome_id, "workflow outcome id")
    if configuration not in FOUR_CONFIGURATIONS:
        raise ValidationError(f"unknown execution configuration: {configuration!r}")
    task_id = check_id(task_id, "outcome task id")
    source_ref = _normalize_immutable_reference(store, pid, "source", source)
    verification_outcome = _normalize_verification_outcome(verification)
    resource_usage = _normalize_resources(resources)
    refs = _require_refs(evidence_refs, "outcome evidence_refs")
    direct = configuration.startswith("direct_")
    if direct:
        if harness is not None:
            raise ValidationError("direct configuration must not record harness components")
        if independent_of_harness is not True:
            raise ValidationError(
                "direct configuration must be recorded independently of the harness"
            )
        delivery_id = None
    else:
        if harness is None:
            raise ValidationError("harness configuration requires a harness reference")
        harness_ref = _normalize_immutable_reference(store, pid, "harness", harness)
        if independent_of_harness is True:
            raise ValidationError("harness configuration cannot claim independence from harness")
        if configuration == "harness_trained":
            if delivery_id is None:
                raise ValidationError("harness_trained outcome requires a delivery_id")
            delivery = get_delivery(store, pid, delivery_id)
            if delivery["task_id"] != task_id:
                raise ValidationError("delivered task does not match the outcome task id")
        harness = harness_ref
    record = {
        "schema_version": SCHEMA_VERSION,
        "outcome_id": outcome_id,
        "configuration": configuration,
        "task_id": task_id,
        "source": source_ref,
        "verification": verification_outcome,
        "resources": resource_usage,
        "harness": harness,
        "independent_of_harness": bool(independent_of_harness),
        "delivery_id": delivery_id,
        "evidence_refs": refs,
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, WORKFLOW_OUTCOME_KIND, outcome_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.workflow_outcome_recorded",
        {
            "outcome_id": outcome_id,
            "configuration": configuration,
            "task_id": task_id,
            "score": verification_outcome["score"],
        },
        timestamp=record["created_at"],
    )
    return stored


def get_workflow_outcome(store: Store, pid: str, outcome_id: str) -> dict[str, Any]:
    return store.get_record(pid, WORKFLOW_OUTCOME_KIND, check_id(outcome_id, "outcome id"))


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def compare_four_execution_configurations(
    store: Store,
    pid: str,
    *,
    comparison_id: str,
    outcome_ids: Mapping[str, str | Sequence[str]],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Independently quantify model and orchestration contributions from four cells."""
    comparison_id = check_id(comparison_id, "comparison id")
    if not isinstance(outcome_ids, Mapping):
        raise ValidationError("outcome_ids must map each configuration to outcome ids")
    if set(outcome_ids) != set(FOUR_CONFIGURATIONS):
        missing = sorted(set(FOUR_CONFIGURATIONS) - set(outcome_ids))
        extra = sorted(set(outcome_ids) - set(FOUR_CONFIGURATIONS))
        raise ValidationError(
            f"comparison requires all four configurations; missing={missing} extra={extra}"
        )
    outcomes_by_config: dict[str, dict[str, dict[str, Any]]] = {}
    referenced_ids: dict[str, list[str]] = {}
    for configuration in FOUR_CONFIGURATIONS:
        raw = outcome_ids[configuration]
        ids = [raw] if isinstance(raw, str) else list(raw)
        if not ids:
            raise ValidationError(f"configuration {configuration} has no outcomes")
        records: dict[str, dict[str, Any]] = {}
        for outcome_id in ids:
            outcome = get_workflow_outcome(store, pid, outcome_id)
            if outcome["configuration"] != configuration:
                raise ValidationError(
                    f"outcome {outcome_id} configuration does not match {configuration}"
                )
            if outcome["task_id"] in records:
                raise ValidationError(
                    f"duplicate outcome for task {outcome['task_id']} in {configuration}"
                )
            records[outcome["task_id"]] = outcome
        outcomes_by_config[configuration] = records
        referenced_ids[configuration] = list(ids)
    task_sets = {
        configuration: set(records) for configuration, records in outcomes_by_config.items()
    }
    reference_tasks = task_sets["direct_original"]
    for configuration, tasks in task_sets.items():
        if tasks != reference_tasks:
            raise ValidationError(f"configuration {configuration} does not cover the same task set")
    ordered_tasks = sorted(reference_tasks)
    if not ordered_tasks:
        raise ValidationError("comparison requires at least one task")

    per_task: list[dict[str, Any]] = []
    model_effects: list[float] = []
    orchestration_effects: list[float] = []
    interactions: list[float] = []
    combined_gains: list[float] = []
    for task_id in ordered_tasks:
        scores = {
            configuration: outcomes_by_config[configuration][task_id]["verification"]["score"]
            for configuration in FOUR_CONFIGURATIONS
        }
        model_direct = scores["direct_trained"] - scores["direct_original"]
        model_harness = scores["harness_trained"] - scores["harness_original"]
        orchestration_original = scores["harness_original"] - scores["direct_original"]
        orchestration_trained = scores["harness_trained"] - scores["direct_trained"]
        model_main = (model_direct + model_harness) / 2
        orchestration_main = (orchestration_original + orchestration_trained) / 2
        interaction = model_harness - model_direct
        combined_gain = scores["harness_trained"] - scores["direct_original"]
        model_effects.append(model_main)
        orchestration_effects.append(orchestration_main)
        interactions.append(interaction)
        combined_gains.append(combined_gain)
        per_task.append(
            {
                "task_id": task_id,
                "scores": scores,
                "model_effect_direct": model_direct,
                "model_effect_harness": model_harness,
                "orchestration_effect_original": orchestration_original,
                "orchestration_effect_trained": orchestration_trained,
                "model_main_effect": model_main,
                "orchestration_main_effect": orchestration_main,
                "interaction": interaction,
                "combined_gain": combined_gain,
            }
        )

    score_summary = {
        configuration: _mean(
            [
                outcomes_by_config[configuration][task]["verification"]["score"]
                for task in ordered_tasks
            ]
        )
        for configuration in FOUR_CONFIGURATIONS
    }
    resources_by_configuration: dict[str, dict[str, float]] = {}
    for configuration in FOUR_CONFIGURATIONS:
        records = [outcomes_by_config[configuration][task] for task in ordered_tasks]
        resources_by_configuration[configuration] = {
            "total_cost": sum(item["resources"]["cost"] for item in records),
            "total_tokens": sum(item["resources"]["tokens"] for item in records),
            "total_latency_s": sum(item["resources"]["latency_s"] for item in records),
            "mean_cost": _mean([item["resources"]["cost"] for item in records]),
            "mean_tokens": _mean([item["resources"]["tokens"] for item in records]),
            "mean_latency_s": _mean([item["resources"]["latency_s"] for item in records]),
        }
    resource_effects = {}
    for metric in ("cost", "tokens", "latency_s"):
        per_task_model = []
        per_task_orchestration = []
        per_task_combined = []
        for task_id in ordered_tasks:
            values = {
                configuration: outcomes_by_config[configuration][task_id]["resources"][metric]
                for configuration in FOUR_CONFIGURATIONS
            }
            per_task_model.append(
                (
                    (values["harness_trained"] - values["harness_original"])
                    + (values["direct_trained"] - values["direct_original"])
                )
                / 2
            )
            per_task_orchestration.append(
                (
                    (values["harness_trained"] - values["direct_trained"])
                    + (values["harness_original"] - values["direct_original"])
                )
                / 2
            )
            per_task_combined.append(values["harness_trained"] - values["direct_original"])
        resource_effects[metric] = {
            "model_main_effect": _mean(per_task_model),
            "orchestration_main_effect": _mean(per_task_orchestration),
            "combined_gain": _mean(per_task_combined),
            "per_task_model": per_task_model,
            "per_task_orchestration": per_task_orchestration,
            "per_task_combined": per_task_combined,
        }
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "comparison_id": comparison_id,
        "configurations": list(FOUR_CONFIGURATIONS),
        "outcome_ids": referenced_ids,
        "tasks": ordered_tasks,
        "per_task": per_task,
        "score_summary": score_summary,
        "model_contribution": {
            "main_effect": _mean(model_effects),
            "per_task": model_effects,
        },
        "orchestration_contribution": {
            "main_effect": _mean(orchestration_effects),
            "per_task": orchestration_effects,
        },
        "interaction": {"mean": _mean(interactions), "per_task": interactions},
        "combined_gain": {"mean": _mean(combined_gains), "per_task": combined_gains},
        "resources_by_configuration": resources_by_configuration,
        "resource_effects": resource_effects,
        "method": (
            "2x2 factorial: model main effect averages direct and harness contrasts; "
            "orchestration main effect averages original and trained contrasts; "
            "interaction is the difference of model contrasts."
        ),
        "created_at": timestamp,
    }
    stored = store.put_record(pid, COMPARISON_KIND, comparison_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.four_configuration_compared",
        {
            "comparison_id": comparison_id,
            "model_main_effect": record["model_contribution"]["main_effect"],
            "orchestration_main_effect": record["orchestration_contribution"]["main_effect"],
        },
        timestamp=timestamp,
    )
    return stored


def get_configuration_comparison(store: Store, pid: str, comparison_id: str) -> dict[str, Any]:
    return store.get_record(pid, COMPARISON_KIND, check_id(comparison_id, "comparison id"))


# -- rollback drill support (INT-539) ---------------------------------------
def execute_rollback_drill(
    store: Store,
    pid: str,
    *,
    drill_id: str,
    principal_id: str,
    known_good_release_id: str,
    approved_by: str,
    incident_procedure_ref: str,
    executed_by: str,
    reason: str,
    evidence_refs: Sequence[str],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Restore a known-good release under an approved incident procedure."""
    drill_id = check_id(drill_id, "rollback drill id")
    principal_id = check_id(principal_id, "principal id")
    known_good_release_id = check_id(known_good_release_id, "known-good release id")
    approved_by = _require_text(approved_by, "approved_by")
    procedure_ref = _require_text(incident_procedure_ref, "incident_procedure_ref")
    executed_by = _require_text(executed_by, "executed_by")
    reason_text = _require_text(reason, "rollback reason")
    refs = _require_refs(evidence_refs, "rollback evidence_refs")
    release_policy.get_principal(store, principal_id)
    release_policy.get_release(store, known_good_release_id)
    deployment = release_policy.current_deployment(store, principal_id)
    if deployment["status"] != "active":
        raise ValidationError(
            f"rollback drill requires an active deployment, got {deployment['status']}"
        )
    if deployment["rollback_to"] != known_good_release_id:
        raise ValidationError(
            "known-good release is not the recorded rollback target of the active deployment"
        )
    if deployment["release_id"] == known_good_release_id:
        raise ValidationError("active release already equals the known-good release")
    reversal = release_policy.rollback_adoption(
        store,
        principal_id,
        reason=reason_text,
        trigger="manual",
        approved_by=approved_by,
        evidence_refs=refs,
        restore_release=known_good_release_id,
    )
    restored = release_policy.current_deployment(store, principal_id)
    checks = {
        "replaced_different_release": deployment["release_id"] != known_good_release_id,
        "restored_release_matches": restored["release_id"] == known_good_release_id,
        "deployment_status_rolled_back": restored["status"] == "rolled_back",
        "reversal_records_restore": reversal["restored_release"] == known_good_release_id,
    }
    if not all(checks.values()):
        raise ValidationError(f"rollback drill checks failed: {sorted(checks)}")
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "drill_id": drill_id,
        "principal_id": principal_id,
        "previous_release": deployment["release_id"],
        "known_good_release_id": known_good_release_id,
        "restored_release": restored["release_id"],
        "reversal_id": reversal["reversal_id"],
        "approved_by": approved_by,
        "executed_by": executed_by,
        "incident_procedure_ref": procedure_ref,
        "reason": reason_text,
        "evidence_refs": refs,
        "checks": checks,
        "status": "restored",
        "created_at": timestamp,
    }
    stored = store.put_record(pid, ROLLBACK_DRILL_KIND, drill_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.rollback_drill",
        {
            "drill_id": drill_id,
            "principal_id": principal_id,
            "restored_release": restored["release_id"],
            "approved_by": approved_by,
        },
        actor=executed_by,
        timestamp=timestamp,
    )
    return stored


def get_rollback_drill(store: Store, pid: str, drill_id: str) -> dict[str, Any]:
    return store.get_record(pid, ROLLBACK_DRILL_KIND, check_id(drill_id, "drill id"))


# -- private-beta / G5 readiness support (INT-540, issue #4) ----------------
G5_CRITERIA = (
    "g3_and_g4_passed",
    "model_harness_contracts_compatible",
    "inference_endpoint_operational",
    "served_model_evaluated",
    "generated_applications_isolated",
    "authentication_verified",
    "source_delivery_and_preview_verified",
    "functional_responsive_verification_operational",
    "four_way_comparison_completed",
    "observability_operational",
    "rollback_drill_successful",
    "private_beta_participants_approved",
)
G5_REQUIRED_APPROVALS = (
    "H02",
    "H03",
    "H09",
    "H10",
    "H11",
    "H12",
    "H13",
    "H16",
    "H18",
    "H21",
    "H22",
)


def record_human_approval(
    store: Store,
    pid: str,
    *,
    approval_id: str,
    dependency_id: str,
    approver: str,
    role: str,
    scope: str,
    evidence_refs: Sequence[str],
    approved: bool = True,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Record an attributable human approval for a named programme dependency."""
    approval_id = check_id(approval_id, "approval id")
    if not re.match(r"^H\d{2}$", dependency_id or ""):
        raise ValidationError("dependency_id must look like H02")
    record = {
        "schema_version": SCHEMA_VERSION,
        "approval_id": approval_id,
        "dependency_id": dependency_id,
        "approver": _require_text(approver, "approver"),
        "role": _require_text(role, "approval role"),
        "scope": _require_text(scope, "approval scope"),
        "evidence_refs": _require_refs(evidence_refs, "approval evidence_refs"),
        "approved": bool(approved),
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, APPROVAL_KIND, approval_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.human_approval_recorded",
        {
            "approval_id": approval_id,
            "dependency_id": dependency_id,
            "approved": bool(approved),
        },
        actor=record["approver"],
        timestamp=record["created_at"],
    )
    return stored


def _resolve_criterion_evidence(
    store: Store, pid: str, criterion: str, references: Sequence[str]
) -> list[str]:
    """Check record-backed criteria against actual repository records."""
    problems: list[str] = []
    matched_any = False
    verification_kinds: set[str] = set()
    for reference in references:
        if criterion == "model_harness_contracts_compatible":
            try:
                record = get_compatibility_check(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if not record.get("qualified"):
                problems.append(f"{criterion}:{reference}:not_qualified")
        elif criterion == "four_way_comparison_completed":
            try:
                record = get_configuration_comparison(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if len(record.get("configurations", [])) != len(FOUR_CONFIGURATIONS):
                problems.append(f"{criterion}:{reference}:incomplete_configurations")
        elif criterion == "rollback_drill_successful":
            try:
                record = get_rollback_drill(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if record.get("status") != "restored":
                problems.append(f"{criterion}:{reference}:not_restored")
        elif criterion == "source_delivery_and_preview_verified":
            try:
                record = get_delivery(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if record["verification"]["overall_status"] != "passed":
                problems.append(f"{criterion}:{reference}:verification_not_passed")
            if not record["preview"]["isolated"]:
                problems.append(f"{criterion}:{reference}:preview_not_isolated")
        elif criterion == "generated_applications_isolated":
            try:
                record = get_preview(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if not record["isolation"]["isolated"]:
                problems.append(f"{criterion}:{reference}:preview_not_isolated")
        elif criterion == "authentication_verified":
            try:
                record = get_task(store, pid, reference)
            except (NotFound, ValidationError):
                continue
            matched_any = True
            if not record.get("user_id"):
                problems.append(f"{criterion}:{reference}:task_not_authenticated")
        elif criterion == "functional_responsive_verification_operational":
            for kind, getter in (
                ("functional", get_functional_verification),
                ("responsive", get_responsive_verification),
                ("accessibility", get_accessibility_verification),
            ):
                try:
                    record = getter(store, pid, reference)
                except (NotFound, ValidationError):
                    continue
                matched_any = True
                verification_kinds.add(kind)
                if record.get("status") != "passed":
                    problems.append(f"{criterion}:{reference}:verification_not_passed")
    if (
        criterion == "functional_responsive_verification_operational"
        and verification_kinds
        and verification_kinds != {"functional", "responsive", "accessibility"}
    ):
        problems.append(f"{criterion}:incomplete_verification_coverage")
    if not matched_any:
        # External deployment/security/operating evidence can be attributed by
        # arbitrary immutable references stored elsewhere.
        pass
    return problems


def evaluate_g5_readiness(
    store: Store,
    pid: str,
    *,
    evaluation_id: str,
    evidence_refs: Mapping[str, Sequence[str]],
    approval_ids: Sequence[str],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Assemble the G5/private-beta readiness checklist from evidence and approvals."""
    evaluation_id = check_id(evaluation_id, "gate evaluation id")
    evidence = _require_mapping(evidence_refs, "G5 evidence_refs")
    missing_criteria = sorted(set(G5_CRITERIA) - set(evidence))
    if missing_criteria:
        raise ValidationError(f"G5 evidence missing criteria: {missing_criteria}")
    unexpected = sorted(set(evidence) - set(G5_CRITERIA))
    if unexpected:
        raise ValidationError(f"unknown G5 criteria: {unexpected}")
    criteria_report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for criterion in G5_CRITERIA:
        refs = _require_refs(evidence[criterion], f"G5 evidence {criterion}")
        criterion_problems = _resolve_criterion_evidence(store, pid, criterion, refs)
        problems.extend(criterion_problems)
        criteria_report[criterion] = {
            "evidence_refs": refs,
            "satisfied": not criterion_problems,
            "problems": criterion_problems,
        }
    approvals = []
    seen_dependencies = set()
    for approval_id in _require_refs(approval_ids, "G5 approval_ids"):
        approval = store.get_record(pid, APPROVAL_KIND, check_id(approval_id, "approval id"))
        if not approval.get("approved"):
            problems.append(f"approval_not_approved:{approval_id}")
        approvals.append(approval)
        seen_dependencies.add(approval["dependency_id"])
    missing_approvals = sorted(set(G5_REQUIRED_APPROVALS) - seen_dependencies)
    for dependency in missing_approvals:
        problems.append(f"missing_human_approval:{dependency}")
    ready = not problems and not missing_criteria
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "criteria": criteria_report,
        "approvals": [
            {
                "approval_id": approval["approval_id"],
                "dependency_id": approval["dependency_id"],
                "approver": approval["approver"],
                "role": approval["role"],
            }
            for approval in approvals
        ],
        "missing_approvals": missing_approvals,
        "missing_criteria": missing_criteria,
        "problems": problems,
        "ready_for_human_decision": ready,
        "passed": False,
        "gate": "G5",
        "created_at": created_at or utc_now(),
    }
    stored = store.put_record(pid, GATE_EVALUATION_KIND, evaluation_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.g5_readiness_evaluated",
        {
            "evaluation_id": evaluation_id,
            "ready_for_human_decision": ready,
            "problem_count": len(problems),
        },
        timestamp=record["created_at"],
    )
    return stored


def get_g5_readiness(store: Store, pid: str, evaluation_id: str) -> dict[str, Any]:
    return store.get_record(pid, GATE_EVALUATION_KIND, check_id(evaluation_id, "evaluation id"))


# -- G4 / workflow / web-interface readiness support (issues #6, #72, #75, #110) -*-
G4_CRITERIA = (
    "principal_independent_execution",
    "unsupported_contracts_rejected",
    "migration_security_semantics_preserved",
    "tool_permissions_enforced_externally",
    "cross_session_isolation_demonstrated",
    "cancellation_and_timeout_tested",
    "resource_budgets_enforced",
    "duplicate_effects_prevented",
    "restart_recovery_verified",
    "context_restrictions_preserved",
    "security_review_completed",
    "real_provider_integration_qualified",
)
G4_REQUIRED_APPROVALS = ("H05", "H13", "H17", "H19", "H22")
WORKFLOW_QUALIFICATION_CRITERIA = (
    "direct_original_baseline_recorded",
    "direct_trained_candidate_recorded",
    "harness_original_contribution_measurable",
    "harness_trained_integrated_outcomes_retained",
)
WORKFLOW_QUALIFICATION_REQUIRED_APPROVALS = ("H09",)
WEB_INTERFACE_CRITERIA = (
    "required_capabilities_declared",
    "operation_budgets_declared",
    "completion_conditions_declared",
)
WEB_INTERFACE_REQUIRED_APPROVALS = ("H02",)

_WORKFLOW_QUALIFICATION_CONFIGURATIONS = {
    "direct_original_baseline_recorded": "direct_original",
    "direct_trained_candidate_recorded": "direct_trained",
    "harness_original_contribution_measurable": "harness_original",
    "harness_trained_integrated_outcomes_retained": "harness_trained",
}


def _collect_attributable_approvals(
    store: Store,
    pid: str,
    approval_ids: Sequence[str],
    required_dependencies: Sequence[str],
    what: str,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Load attributable human approvals and report rejected or missing dependencies."""
    approvals: list[dict[str, Any]] = []
    problems: list[str] = []
    seen_dependencies: set[str] = set()
    for approval_id in _require_refs(approval_ids, what, allow_empty=True):
        approval = store.get_record(pid, APPROVAL_KIND, check_id(approval_id, "approval id"))
        if not approval.get("approved"):
            problems.append(f"approval_not_approved:{approval_id}")
        approvals.append(approval)
        seen_dependencies.add(approval["dependency_id"])
    missing_dependencies = sorted(set(required_dependencies) - seen_dependencies)
    for dependency in missing_dependencies:
        problems.append(f"missing_human_approval:{dependency}")
    return approvals, missing_dependencies, problems


def _approval_summaries(approvals: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "approval_id": approval["approval_id"],
            "dependency_id": approval["dependency_id"],
            "approver": approval["approver"],
            "role": approval["role"],
        }
        for approval in approvals
    ]


def evaluate_g4_readiness(
    store: Store,
    pid: str,
    *,
    evaluation_id: str,
    evidence_refs: Mapping[str, Sequence[str]],
    approval_ids: Sequence[str],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Assemble the G4 harness-qualification checklist from evidence and approvals."""
    evaluation_id = check_id(evaluation_id, "gate evaluation id")
    evidence = _require_mapping(evidence_refs, "G4 evidence_refs")
    missing_criteria = sorted(set(G4_CRITERIA) - set(evidence))
    if missing_criteria:
        raise ValidationError(f"G4 evidence missing criteria: {missing_criteria}")
    unexpected = sorted(set(evidence) - set(G4_CRITERIA))
    if unexpected:
        raise ValidationError(f"unknown G4 criteria: {unexpected}")
    criteria_report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for criterion in G4_CRITERIA:
        refs = _require_refs(evidence[criterion], f"G4 evidence {criterion}")
        criterion_problems: list[str] = []
        if criterion == "real_provider_integration_qualified":
            resolved = False
            for reference in refs:
                try:
                    qualification = get_provider_qualification(store, pid, reference)
                except (NotFound, ValidationError):
                    continue
                resolved = True
                if qualification.get("status") != "passed":
                    criterion_problems.append(f"{criterion}:{reference}:not_passed")
            if not resolved:
                criterion_problems.append(f"{criterion}:no_qualification_record")
        problems.extend(criterion_problems)
        criteria_report[criterion] = {
            "evidence_refs": refs,
            "satisfied": not criterion_problems,
            "problems": criterion_problems,
        }
    approvals, missing_approvals, approval_problems = _collect_attributable_approvals(
        store, pid, approval_ids, G4_REQUIRED_APPROVALS, "G4 approval_ids"
    )
    problems.extend(approval_problems)
    ready = not problems and not missing_criteria
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "criteria": criteria_report,
        "approvals": _approval_summaries(approvals),
        "missing_approvals": missing_approvals,
        "missing_criteria": missing_criteria,
        "problems": problems,
        "ready_for_human_decision": ready,
        "passed": False,
        "gate": "G4",
        "created_at": timestamp,
    }
    stored = store.put_record(pid, GATE_EVALUATION_KIND, evaluation_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.g4_readiness_evaluated",
        {
            "evaluation_id": evaluation_id,
            "ready_for_human_decision": ready,
            "problem_count": len(problems),
        },
        timestamp=timestamp,
    )
    return stored


def get_g4_readiness(store: Store, pid: str, evaluation_id: str) -> dict[str, Any]:
    return store.get_record(pid, GATE_EVALUATION_KIND, check_id(evaluation_id, "evaluation id"))


def _evaluate_workflow_qualification_criterion(
    store: Store,
    pid: str,
    *,
    criterion: str,
    configuration: str,
    comparison: Mapping[str, Any],
    comparison_problems: Sequence[str],
) -> dict[str, Any]:
    problems = list(comparison_problems)
    configurations = comparison.get("configurations", [])
    if not isinstance(configurations, Sequence) or isinstance(configurations, (str, bytes)):
        problems.append(f"{criterion}:invalid_comparison_configurations")
    elif configuration not in configurations:
        problems.append(f"{criterion}:comparison_missing_configuration")
    outcome_ids_by_configuration = comparison.get("outcome_ids", {})
    raw_ids = (
        outcome_ids_by_configuration.get(configuration, [])
        if isinstance(outcome_ids_by_configuration, Mapping)
        else []
    )
    if isinstance(raw_ids, (str, bytes)) or not isinstance(raw_ids, Sequence):
        outcome_ids: list[str] = []
        problems.append(f"{criterion}:invalid_outcome_ids")
    else:
        outcome_ids = list(raw_ids)
    if not outcome_ids:
        problems.append(f"{criterion}:no_outcomes")
    comparison_tasks = comparison.get("tasks", [])
    if isinstance(comparison_tasks, (str, bytes)) or not isinstance(comparison_tasks, Sequence):
        comparison_tasks = []
    comparison_task_ids = set(comparison_tasks)
    evidence_refs: set[str] = set()
    observed_tasks: set[str] = set()
    for outcome_id in outcome_ids:
        try:
            outcome = get_workflow_outcome(store, pid, outcome_id)
        except (NotFound, ValidationError):
            problems.append(f"{criterion}:{outcome_id}:outcome_not_found")
            continue
        if outcome.get("configuration") != configuration:
            problems.append(f"{criterion}:{outcome_id}:configuration_mismatch")
        task_id = outcome.get("task_id")
        if isinstance(task_id, str):
            observed_tasks.add(task_id)
        if comparison_task_ids and task_id not in comparison_task_ids:
            problems.append(f"{criterion}:{outcome_id}:task_not_in_comparison")
        if configuration.startswith("direct_"):
            if outcome.get("independent_of_harness") is not True:
                problems.append(f"{criterion}:{outcome_id}:not_independent_of_harness")
            if outcome.get("harness") is not None:
                problems.append(f"{criterion}:{outcome_id}:unexpected_harness")
        elif outcome.get("harness") is None:
            problems.append(f"{criterion}:{outcome_id}:missing_harness")
        if configuration == "harness_trained" and outcome.get("delivery_id") is None:
            problems.append(f"{criterion}:{outcome_id}:missing_delivery")
        for reference in outcome.get("evidence_refs", []):
            if isinstance(reference, str):
                evidence_refs.add(reference)
    if comparison_task_ids and observed_tasks != comparison_task_ids:
        problems.append(f"{criterion}:task_coverage_mismatch")
    return {
        "outcome_ids": outcome_ids,
        "evidence_refs": sorted(evidence_refs),
        "satisfied": not problems,
        "problems": problems,
    }


def evaluate_workflow_qualification_readiness(
    store: Store,
    pid: str,
    *,
    evaluation_id: str,
    comparison_id: str,
    approval_ids: Sequence[str],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Assemble the workflow-qualification checklist from a four-cell comparison."""
    evaluation_id = check_id(evaluation_id, "gate evaluation id")
    comparison_id = check_id(comparison_id, "comparison id")
    comparison = get_configuration_comparison(store, pid, comparison_id)
    comparison_problems: list[str] = []
    configurations = comparison.get("configurations", [])
    if not isinstance(configurations, Sequence) or isinstance(configurations, (str, bytes)):
        comparison_problems.append("comparison:invalid_configurations")
    elif set(configurations) != set(FOUR_CONFIGURATIONS):
        comparison_problems.append("comparison:configurations_mismatch")
    if not comparison.get("tasks"):
        comparison_problems.append("comparison:no_tasks")
    outcome_ids_by_configuration = comparison.get("outcome_ids", {})
    if not isinstance(outcome_ids_by_configuration, Mapping):
        comparison_problems.append("comparison:invalid_outcome_ids")
    else:
        extra_configurations = sorted(set(outcome_ids_by_configuration) - set(FOUR_CONFIGURATIONS))
        if extra_configurations:
            comparison_problems.append(
                f"comparison:unexpected_configurations:{extra_configurations}"
            )
    criteria_report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    for criterion in WORKFLOW_QUALIFICATION_CRITERIA:
        configuration = _WORKFLOW_QUALIFICATION_CONFIGURATIONS[criterion]
        report = _evaluate_workflow_qualification_criterion(
            store,
            pid,
            criterion=criterion,
            configuration=configuration,
            comparison=comparison,
            comparison_problems=comparison_problems,
        )
        problems.extend(report["problems"])
        criteria_report[criterion] = report
    approvals, missing_approvals, approval_problems = _collect_attributable_approvals(
        store,
        pid,
        approval_ids,
        WORKFLOW_QUALIFICATION_REQUIRED_APPROVALS,
        "workflow qualification approval_ids",
    )
    problems.extend(approval_problems)
    ready = not problems
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "comparison_id": comparison_id,
        "criteria": criteria_report,
        "approvals": _approval_summaries(approvals),
        "missing_approvals": missing_approvals,
        "problems": problems,
        "ready_for_human_decision": ready,
        "passed": False,
        "gate": "G5",
        "programme_items": ["INT-534", "INT-535", "INT-536", "INT-537"],
        "score_summary": dict(comparison.get("score_summary", {})),
        "resources_by_configuration": {
            configuration: dict(resources)
            for configuration, resources in comparison.get("resources_by_configuration", {}).items()
        },
        "created_at": timestamp,
    }
    stored = store.put_record(pid, GATE_EVALUATION_KIND, evaluation_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.workflow_qualification_evaluated",
        {
            "evaluation_id": evaluation_id,
            "comparison_id": comparison_id,
            "ready_for_human_decision": ready,
            "problem_count": len(problems),
        },
        timestamp=timestamp,
    )
    return stored


def get_workflow_qualification_readiness(
    store: Store, pid: str, evaluation_id: str
) -> dict[str, Any]:
    return store.get_record(pid, GATE_EVALUATION_KIND, check_id(evaluation_id, "evaluation id"))


def evaluate_web_interface_principal_readiness(
    store: Store,
    pid: str,
    *,
    evaluation_id: str,
    approval_ids: Sequence[str],
    manifest: Mapping[str, Any] | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Assemble the web-interface principal readiness checklist for human decision."""
    evaluation_id = check_id(evaluation_id, "gate evaluation id")
    selected = web_interface_manifest_draft() if manifest is None else manifest
    validated = validate_manifest(selected, expected_principal="web_interface")
    manifest_digest = digest_object(validated)
    capabilities = {item["id"] for item in validated.get("capabilities", [])}
    operations = validated.get("operations", [])
    completion = validated.get("completion")
    criteria_report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []

    capability_problems = [
        f"required_capabilities_declared:missing_capability:{capability}"
        for capability in ("web-submission", "web-retrieval")
        if capability not in capabilities
    ]
    criteria_report["required_capabilities_declared"] = {
        "satisfied": not capability_problems,
        "problems": capability_problems,
    }
    problems.extend(capability_problems)

    budget_problems: list[str] = []
    if not operations:
        budget_problems.append("operation_budgets_declared:no_operations")
    for operation in operations:
        operation_id = operation.get("id", "?")
        budget = operation.get("budget")
        if not isinstance(budget, Mapping) or not budget:
            budget_problems.append(f"operation_budgets_declared:{operation_id}:missing_budget")
            continue
        max_attempts = budget.get("max_attempts")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
            budget_problems.append(
                f"operation_budgets_declared:{operation_id}:invalid_max_attempts"
            )
        max_runtime = budget.get("max_runtime_s")
        if (
            isinstance(max_runtime, bool)
            or not isinstance(max_runtime, (int, float))
            or not math.isfinite(max_runtime)
            or max_runtime <= 0
        ):
            budget_problems.append(
                f"operation_budgets_declared:{operation_id}:invalid_max_runtime_s"
            )
    criteria_report["operation_budgets_declared"] = {
        "satisfied": not budget_problems,
        "problems": budget_problems,
    }
    problems.extend(budget_problems)

    completion_problems: list[str] = []
    if not isinstance(completion, Mapping):
        completion_problems.append("completion_conditions_declared:missing_completion")
    else:
        if not isinstance(completion.get("require_all"), bool):
            completion_problems.append("completion_conditions_declared:invalid_require_all")
        conditions = completion.get("conditions")
        if (
            isinstance(conditions, (str, bytes))
            or not isinstance(conditions, Sequence)
            or not conditions
        ):
            completion_problems.append("completion_conditions_declared:no_conditions")
        else:
            for index, condition in enumerate(conditions):
                if not isinstance(condition, Mapping):
                    completion_problems.append(
                        f"completion_conditions_declared:condition_{index}:invalid"
                    )
                    continue
                if not condition.get("id"):
                    completion_problems.append(
                        f"completion_conditions_declared:condition_{index}:missing_id"
                    )
                if not condition.get("kind"):
                    completion_problems.append(
                        f"completion_conditions_declared:condition_{index}:missing_kind"
                    )
    criteria_report["completion_conditions_declared"] = {
        "satisfied": not completion_problems,
        "problems": completion_problems,
    }
    problems.extend(completion_problems)

    approvals, missing_approvals, approval_problems = _collect_attributable_approvals(
        store,
        pid,
        approval_ids,
        WEB_INTERFACE_REQUIRED_APPROVALS,
        "web-interface approval_ids",
    )
    problems.extend(approval_problems)
    ready = not problems
    timestamp = created_at or utc_now()
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "principal_id": "web_interface",
        "manifest_version": validated["identity"]["version"],
        "manifest_digest": manifest_digest,
        "criteria": criteria_report,
        "approvals": _approval_summaries(approvals),
        "missing_approvals": missing_approvals,
        "problems": problems,
        "ready_for_human_decision": ready,
        "passed": False,
        "gate": "G5",
        "programme_items": ["CON-502"],
        "created_at": timestamp,
    }
    stored = store.put_record(pid, GATE_EVALUATION_KIND, evaluation_id, record, immutable=True)
    store.append_event(
        pid,
        "integration.web_interface_principal_evaluated",
        {
            "evaluation_id": evaluation_id,
            "principal_id": "web_interface",
            "ready_for_human_decision": ready,
            "problem_count": len(problems),
        },
        timestamp=timestamp,
    )
    return stored


def get_web_interface_principal_readiness(
    store: Store, pid: str, evaluation_id: str
) -> dict[str, Any]:
    return store.get_record(pid, GATE_EVALUATION_KIND, check_id(evaluation_id, "evaluation id"))
