"""Platform release policy and continuous improvement registry (H31, H44).

H31: independent versions for the harness, principals, schemas, recipes,
adapters and benchmarks; compatibility/migration rules; release verification
across registered principals; controlled adoption with attributable approval,
evidence, environment conditions, deployment identity, monitoring and a
rollback path; suspension and rollback after contradictory findings,
authorization withdrawal, evidence withdrawal, environment changes or
dependency changes, while historical decisions are preserved and current
eligibility is recomputed.

H44: a shared continuous-improvement registry tracing every improvement from
originating findings through qualification evidence, compatibility scope,
release, adoption by another principal, regressions, withdrawal and rollback.
Release and improvement registries live in the shared registry and contain only
published records.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from .core import (
    NotFound,
    Store,
    ValidationError,
    check_id,
    digest_object,
)

SCHEMA_VERSION = "1.0"

COMPONENT_KINDS: tuple[str, ...] = (
    "harness",
    "principals",
    "schemas",
    "recipes",
    "adapters",
    "benchmarks",
)
_MAPPING_KINDS: tuple[str, ...] = ("principals", "schemas", "recipes", "adapters", "benchmarks")

REVERSAL_TRIGGERS: tuple[str, ...] = (
    "contradictory_finding",
    "authorization_withdrawal",
    "environment_change",
    "evidence_withdrawal",
    "dependency_change",
    "manual",
)

FINDING_STATUSES: tuple[str, ...] = ("observed", "validated", "contradicted", "withdrawn")

IMPROVEMENT_CATEGORIES: tuple[str, ...] = (
    "engineering",
    "methodological",
    "algorithmic",
    "operational",
    "domain_specific",
)

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)(?:\.(\d+))?$")


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def parse_version(version: Any) -> tuple[int, int, int]:
    """Parse ``major.minor[.patch]`` into a comparable tuple."""
    if not isinstance(version, str):
        raise ValidationError(f"invalid version: {version!r}")
    match = _VERSION_RE.match(version)
    if not match:
        raise ValidationError(f"invalid version: {version!r}")
    return (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))


def _bump(old: str, new: str) -> str:
    old_t, new_t = parse_version(old), parse_version(new)
    if old_t == new_t:
        return "same"
    if old_t[0] != new_t[0]:
        return "major"
    if old_t[1] != new_t[1]:
        return "minor"
    return "patch"


def _require_text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _require_refs(refs: Any, what: str) -> list[str]:
    if isinstance(refs, str) or not isinstance(refs, Sequence) or not refs:
        raise ValidationError(f"{what} requires non-empty evidence references")
    values = []
    for ref in refs:
        values.append(_require_text(ref, f"{what} reference"))
    return values


def _require_object(value: Any, what: str) -> dict[str, Any]:
    if isinstance(value, str):
        if not value.strip():
            raise ValidationError(f"{what} must be non-empty")
        return {"value": value}
    if not isinstance(value, Mapping) or not value:
        raise ValidationError(f"{what} must be a non-empty object or string")
    return dict(value)


def validate_components(components: Any, *, require_harness: bool = False) -> dict[str, Any]:
    """Validate an independent component-version map."""
    if not isinstance(components, Mapping):
        raise ValidationError("components must be an object")
    unknown = set(components) - set(COMPONENT_KINDS)
    if unknown:
        raise ValidationError(f"unknown component kinds: {sorted(unknown)}")
    clean: dict[str, Any] = {}
    if "harness" in components:
        parse_version(components["harness"])
        clean["harness"] = components["harness"]
    elif require_harness:
        raise ValidationError("components require a harness version")
    for kind in _MAPPING_KINDS:
        if kind not in components:
            continue
        mapping = components[kind]
        if not isinstance(mapping, Mapping) or not mapping:
            raise ValidationError(f"components.{kind} must be a non-empty object")
        clean_map: dict[str, str] = {}
        for name, version in mapping.items():
            check_id(name, f"{kind} name")
            parse_version(version)
            clean_map[name] = version
        clean[kind] = clean_map
    return clean


def _component_version(components: Mapping[str, Any], path: str) -> str | None:
    parts = path.split(".", 1)
    kind = parts[0]
    if kind not in COMPONENT_KINDS:
        return None
    if kind == "harness":
        value = components.get("harness")
        return value if isinstance(value, str) else None
    mapping = components.get(kind)
    if not isinstance(mapping, Mapping) or len(parts) != 2:
        return None
    value = mapping.get(parts[1])
    return value if isinstance(value, str) else None


def _satisfies(version: str, requirement: str) -> bool:
    requirement = _require_text(requirement, "version requirement")
    if requirement == "*":
        return True
    parsed = parse_version(version)
    for clause in requirement.split(","):
        clause = clause.strip()
        if clause.startswith(">="):
            if parsed < parse_version(clause[2:].strip()):
                return False
        elif clause.startswith("<="):
            if parsed > parse_version(clause[2:].strip()):
                return False
        elif clause.startswith("<"):
            if parsed >= parse_version(clause[1:].strip()):
                return False
        else:
            if parsed != parse_version(clause):
                return False
    return True


# ---------------------------------------------------------------------------
# Platform releases (H31)
# ---------------------------------------------------------------------------
def build_release(
    store: Store,
    release_id: str,
    *,
    harness: str,
    principals: Mapping[str, str] | None = None,
    schemas: Mapping[str, str] | None = None,
    recipes: Mapping[str, str] | None = None,
    adapters: Mapping[str, str] | None = None,
    benchmarks: Mapping[str, str] | None = None,
    supersedes: str | None = None,
    conditions: Mapping[str, str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Publish an immutable platform release with independent component versions."""
    check_id(release_id, "release id")
    components_input: dict[str, Any] = {"harness": harness}
    for kind, mapping in (
        ("principals", principals),
        ("schemas", schemas),
        ("recipes", recipes),
        ("adapters", adapters),
        ("benchmarks", benchmarks),
    ):
        if mapping is not None:
            components_input[kind] = dict(mapping)
    components = validate_components(components_input, require_harness=True)
    if supersedes is not None:
        check_id(supersedes, "supersedes")
        get_release(store, supersedes)
    clean_conditions: dict[str, str] = {}
    if conditions is not None:
        if not isinstance(conditions, Mapping):
            raise ValidationError("conditions must be an object")
        for key, value in conditions.items():
            clean_conditions[_require_text(key, "condition key")] = _require_text(
                value, "condition value"
            )
    record = {
        "schema_version": SCHEMA_VERSION,
        "release_id": release_id,
        "components": components,
        "components_digest": digest_object(components),
        "supersedes": supersedes,
        "conditions": clean_conditions,
        "notes": notes,
    }
    store.put_shared_record("releases", release_id, record)
    return record


def get_release(store: Store, release_id: str) -> dict[str, Any]:
    """Load a published release."""
    return store.get_shared_record("releases", release_id)


def list_releases(store: Store) -> list[dict[str, Any]]:
    """List published releases in deterministic id order."""
    return store.list_shared_records("releases")


def register_principal(
    store: Store,
    principal_id: str,
    *,
    version: str = "1.0.0",
    components: Mapping[str, Any] | None = None,
    environment: Mapping[str, str] | None = None,
    authorization: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Publish a registered principal's versions and deployment conditions."""
    check_id(principal_id, "principal id")
    parse_version(version)
    clean_components = validate_components(components or {"harness": "1.0.0"})
    env = {}
    if environment is not None:
        if not isinstance(environment, Mapping):
            raise ValidationError("environment must be an object")
        env = {
            _require_text(k, "environment key"): _require_text(v, "environment value")
            for k, v in environment.items()
        }
    auth_input = dict(authorization or {})
    auth_status = auth_input.get("status", "active")
    if auth_status not in ("active", "withdrawn"):
        raise ValidationError(f"invalid authorization status: {auth_status!r}")
    record = {
        "schema_version": SCHEMA_VERSION,
        "principal_id": principal_id,
        "version": version,
        "components": clean_components,
        "environment": env,
        "authorization": {"status": auth_status, **auth_input},
    }
    store.put_shared_record("principals", principal_id, record)
    return record


def get_principal(store: Store, principal_id: str) -> dict[str, Any]:
    """Load a registered principal."""
    return store.get_shared_record("principals", principal_id)


def list_principals(store: Store) -> list[dict[str, Any]]:
    """List registered principals in deterministic id order."""
    return store.list_shared_records("principals")


def record_migration(
    store: Store,
    migration_id: str,
    *,
    from_release: str,
    to_release: str,
    component: str,
    steps: Sequence[str],
    approved_by: str,
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Record an approved migration covering a breaking component change."""
    check_id(migration_id, "migration id")
    check_id(from_release, "from release")
    check_id(to_release, "to release")
    get_release(store, from_release)
    get_release(store, to_release)
    _require_text(component, "component")
    if not steps:
        raise ValidationError("migration requires steps")
    clean_steps = [_require_text(step, "migration step") for step in steps]
    record = {
        "schema_version": SCHEMA_VERSION,
        "migration_id": migration_id,
        "from_release": from_release,
        "to_release": to_release,
        "component": component,
        "steps": clean_steps,
        "approved_by": _require_text(approved_by, "approved_by"),
        "evidence_refs": _require_refs(evidence_refs, "migration"),
    }
    store.put_shared_record("migrations", migration_id, record)
    return record


def compare_releases(
    previous: Mapping[str, Any] | None, current: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Classify component changes between two releases."""
    if previous is None:
        return []
    changes: list[dict[str, Any]] = []
    old_components = previous["components"]
    new_components = current["components"]
    old_harness = old_components.get("harness")
    new_harness = new_components.get("harness")
    if old_harness is not None and new_harness is not None and old_harness != new_harness:
        change = _bump(old_harness, new_harness)
        changes.append(
            {
                "component": "harness",
                "old": old_harness,
                "new": new_harness,
                "change": change,
                "breaking": change == "major",
            }
        )
    for kind in _MAPPING_KINDS:
        old_map = old_components.get(kind, {})
        new_map = new_components.get(kind, {})
        for name in sorted(set(old_map) | set(new_map)):
            path = f"{kind}.{name}"
            old_version = old_map.get(name)
            new_version = new_map.get(name)
            if old_version is None:
                changes.append(
                    {
                        "component": path,
                        "old": None,
                        "new": new_version,
                        "change": "added",
                        "breaking": False,
                    }
                )
            elif new_version is None:
                changes.append(
                    {
                        "component": path,
                        "old": old_version,
                        "new": None,
                        "change": "removed",
                        "breaking": True,
                    }
                )
            elif old_version != new_version:
                change = _bump(old_version, new_version)
                changes.append(
                    {
                        "component": path,
                        "old": old_version,
                        "new": new_version,
                        "change": change,
                        "breaking": change == "major",
                    }
                )
    return changes


def _principal_report(
    principal: Mapping[str, Any],
    current: Mapping[str, Any],
    previous_id: str | None,
    changes: Sequence[Mapping[str, Any]],
    migrations: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    pid = principal["principal_id"]
    components = principal.get("components", {})
    allow_breaking = set((principal.get("compatibility") or {}).get("allow_breaking", []))
    covered_components = {
        migration["component"]
        for migration in migrations
        if migration["to_release"] == current["release_id"]
        and migration["from_release"] == previous_id
    }
    breaking_unmigrated: list[str] = []
    migration_required: list[str] = []
    for change in changes:
        if not change["breaking"]:
            continue
        path = change["component"]
        if path in allow_breaking:
            continue
        used = _component_version(components, path) is not None
        if not used:
            continue
        if path in covered_components:
            continue
        breaking_unmigrated.append(path)
        if change["change"] == "major":
            migration_required.append(path)
    issues: list[str] = []
    authorization = principal.get("authorization") or {}
    if authorization.get("status", "active") != "active":
        issues.append("authorization_inactive")
    environment = principal.get("environment") or {}
    for key, expected in (current.get("conditions") or {}).items():
        if environment.get(key) != expected:
            issues.append(f"environment_mismatch:{key}")
    if breaking_unmigrated:
        issues.append("breaking_change_unmigrated")
    return {
        "principal_id": pid,
        "adoptable": not issues,
        "breaking_unmigrated": breaking_unmigrated,
        "migration_required": migration_required,
        "issues": issues,
    }


def verify_release(
    store: Store,
    release_id: str,
    *,
    base_release: str | None = None,
) -> dict[str, Any]:
    """Verify a release against component digests, migrations and principals."""
    release = get_release(store, release_id)
    if release.get("components_digest") != digest_object(release.get("components")):
        raise ValidationError(f"release {release_id} component digest mismatch")
    validate_components(release.get("components"), require_harness=True)
    previous_id = base_release
    if previous_id is None:
        previous_id = release.get("supersedes")
    previous = get_release(store, previous_id) if previous_id else None
    changes = compare_releases(previous, release)
    migrations = [
        migration
        for migration in store.list_shared_records("migrations")
        if migration["to_release"] == release_id
    ]
    principal_reports = {}
    for principal in list_principals(store):
        principal_reports[principal["principal_id"]] = _principal_report(
            principal,
            release,
            previous["release_id"] if previous else None,
            changes,
            migrations,
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "release_id": release_id,
        "components_digest": release["components_digest"],
        "base_release": previous["release_id"] if previous else None,
        "changes": changes,
        "breaking_changes": [c for c in changes if c["breaking"]],
        "migrations": sorted(m["migration_id"] for m in migrations),
        "principals": principal_reports,
        "ok": True,
    }


def record_verification(
    store: Store,
    release_id: str,
    *,
    verifier: str,
    evidence_refs: Sequence[str] | None = None,
    base_release: str | None = None,
) -> dict[str, Any]:
    """Record a deterministic verification snapshot for a release."""
    _require_text(verifier, "verifier")
    refs = [str(ref) for ref in (evidence_refs or [])]
    report = verify_release(store, release_id, base_release=base_release)
    verification_digest = digest_object(
        {"release_id": release_id, "verifier": verifier, "report": report}
    )
    suffix = verification_digest.split(":", 1)[1][:12]
    rid = f"{release_id}.verify.{suffix}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "verification_id": rid,
        "release_id": release_id,
        "verifier": verifier,
        "evidence_refs": refs,
        "report": report,
    }
    store.put_shared_record("release_verifications", rid, record)
    return record


def get_verification(store: Store, verification_id: str) -> dict[str, Any]:
    """Load a recorded release verification."""
    return store.get_shared_record("release_verifications", verification_id)


def withdraw_authorization(
    store: Store,
    principal_id: str,
    *,
    withdrawn_by: str,
    reason: str,
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Withdraw a principal's authorization; historical records remain."""
    get_principal(store, principal_id)
    existing = [
        record
        for record in store.list_shared_records("authorization_withdrawals")
        if record.get("principal_id") == principal_id
    ]
    rid = f"{principal_id}.withdrawal.{len(existing) + 1:03d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "withdrawal_id": rid,
        "principal_id": principal_id,
        "withdrawn_by": _require_text(withdrawn_by, "withdrawn_by"),
        "reason": _require_text(reason, "reason"),
        "evidence_refs": [str(ref) for ref in evidence_refs],
    }
    store.put_shared_record("authorization_withdrawals", rid, record)
    return record


def withdraw_evidence(
    store: Store,
    evidence_id: str,
    *,
    withdrawn_by: str,
    reason: str,
) -> dict[str, Any]:
    """Record withdrawal of an evidence reference."""
    check_id(evidence_id, "evidence id")
    existing = [
        record
        for record in store.list_shared_records("evidence_withdrawals")
        if record.get("evidence_id") == evidence_id
    ]
    rid = f"{evidence_id}.withdrawal.{len(existing) + 1:03d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "withdrawal_id": rid,
        "evidence_id": evidence_id,
        "withdrawn_by": _require_text(withdrawn_by, "withdrawn_by"),
        "reason": _require_text(reason, "reason"),
    }
    store.put_shared_record("evidence_withdrawals", rid, record)
    return record


def record_finding(
    store: Store,
    finding_id: str,
    *,
    discovered_by: str,
    summary: str,
    status: str = "observed",
    evidence_refs: Sequence[str] = (),
    contradicts: str | None = None,
    affects: Sequence[str] = (),
    category: str = "engineering",
) -> dict[str, Any]:
    """Publish a finding, optionally contradicting an earlier finding."""
    check_id(finding_id, "finding id")
    check_id(discovered_by, "discovered_by")
    _require_text(summary, "finding summary")
    if status not in FINDING_STATUSES:
        raise ValidationError(f"invalid finding status: {status!r}")
    if category not in IMPROVEMENT_CATEGORIES:
        raise ValidationError(f"invalid finding category: {category!r}")
    if contradicts is not None:
        check_id(contradicts, "contradicts")
        store.get_shared_record("findings", contradicts)
    affects_list = []
    for target in affects:
        affects_list.append(_require_text(target, "finding target"))
    record = {
        "schema_version": SCHEMA_VERSION,
        "finding_id": finding_id,
        "discovered_by": discovered_by,
        "summary": summary,
        "status": status,
        "category": category,
        "evidence_refs": [str(ref) for ref in evidence_refs],
        "contradicts": contradicts,
        "affects": affects_list,
    }
    store.put_shared_record("findings", finding_id, record)
    return record


# ---------------------------------------------------------------------------
# Adoption, suspension, rollback and eligibility (H31)
# ---------------------------------------------------------------------------
def _adoptions(store: Store, principal_id: str) -> list[dict[str, Any]]:
    records = store.list_records(principal_id, "adoptions")
    records.sort(key=lambda record: record.get("sequence", 0))
    return records


def _reversals(store: Store, principal_id: str) -> list[dict[str, Any]]:
    records = store.list_records(principal_id, "reversals")
    records.sort(key=lambda record: record.get("sequence", 0))
    return records


def _latest_reversal(store: Store, principal_id: str, adoption_id: str) -> dict[str, Any] | None:
    matches = [
        record
        for record in _reversals(store, principal_id)
        if record.get("adoption_id") == adoption_id
    ]
    return matches[-1] if matches else None


def current_deployment(store: Store, principal_id: str) -> dict[str, Any]:
    """Return the principal's effective deployment derived from history."""
    check_id(principal_id, "principal id")
    adoptions = _adoptions(store, principal_id)
    if not adoptions:
        return {
            "principal_id": principal_id,
            "status": "none",
            "release_id": None,
            "adoption_id": None,
            "rollback_to": None,
        }
    latest = adoptions[-1]
    reversal = _latest_reversal(store, principal_id, latest["adoption_id"])
    if reversal is None:
        return {
            "principal_id": principal_id,
            "status": "active",
            "release_id": latest["release_id"],
            "adoption_id": latest["adoption_id"],
            "rollback_to": latest["rollback_to"],
        }
    if reversal["status"] == "rolled_back":
        return {
            "principal_id": principal_id,
            "status": "rolled_back",
            "release_id": reversal["restored_release"],
            "adoption_id": latest["adoption_id"],
            "rollback_to": latest["rollback_to"],
            "reversal_id": reversal["reversal_id"],
        }
    return {
        "principal_id": principal_id,
        "status": "suspended",
        "release_id": latest["release_id"],
        "adoption_id": latest["adoption_id"],
        "rollback_to": latest["rollback_to"],
        "reversal_id": reversal["reversal_id"],
    }


def current_authorization(store: Store, principal_id: str) -> dict[str, Any]:
    """Return the principal's current authorization status."""
    principal = get_principal(store, principal_id)
    withdrawals = [
        record
        for record in store.list_shared_records("authorization_withdrawals")
        if record.get("principal_id") == principal_id
    ]
    if withdrawals:
        return {
            "principal_id": principal_id,
            "status": "withdrawn",
            "withdrawal_id": withdrawals[-1]["withdrawal_id"],
        }
    status = (principal.get("authorization") or {}).get("status", "active")
    return {"principal_id": principal_id, "status": status}


def adopt_release(
    store: Store,
    principal_id: str,
    release_id: str,
    *,
    verification_id: str,
    approved_by: str,
    evidence_refs: Sequence[str],
    deployment_id: str,
    monitoring: Any,
    rollback_to: str | None = None,
    environment: Mapping[str, str] | None = None,
    approval_role: str = "",
    adoption_id: str | None = None,
) -> dict[str, Any]:
    """Adopt a verified release under attributable approval with rollback."""
    principal = get_principal(store, principal_id)
    release = get_release(store, release_id)
    try:
        verification = get_verification(store, verification_id)
    except NotFound as exc:
        raise ValidationError(f"unknown verification: {verification_id}") from exc
    if verification.get("release_id") != release_id:
        raise ValidationError("verification does not cover the requested release")
    report_entry = verification.get("report", {}).get("principals", {}).get(principal_id)
    if report_entry is None:
        raise ValidationError(f"principal {principal_id} is not in the verification")
    if not report_entry.get("adoptable"):
        raise ValidationError(
            f"principal {principal_id} is not adoptable: {report_entry.get('issues')}"
        )
    fresh = verify_release(store, release_id).get("principals", {}).get(principal_id)
    if fresh is None or not fresh.get("adoptable"):
        raise ValidationError(
            f"principal {principal_id} lost eligibility: {(fresh or {}).get('issues')}"
        )
    if current_authorization(store, principal_id)["status"] != "active":
        raise ValidationError(f"authorization for {principal_id} is not active")
    _require_text(approved_by, "approved_by")
    refs = _require_refs(evidence_refs, "adoption")
    _require_text(deployment_id, "deployment_id")
    monitoring_record = _require_object(monitoring, "monitoring")
    effective_environment = dict(principal.get("environment") or {})
    if environment is not None:
        for key, value in environment.items():
            effective_environment[_require_text(key, "environment key")] = _require_text(
                value, "environment value"
            )
    for key, expected in (release.get("conditions") or {}).items():
        if effective_environment.get(key) != expected:
            raise ValidationError(f"environment condition failed: {key}={expected}")
    deployment = current_deployment(store, principal_id)
    if rollback_to is None:
        if deployment["status"] in ("active", "rolled_back"):
            rollback_to = deployment["release_id"]
        else:
            raise ValidationError("adoption requires a rollback target release")
    check_id(rollback_to, "rollback target")
    get_release(store, rollback_to)
    if rollback_to == release_id:
        raise ValidationError("rollback target must differ from the adopted release")
    existing = _adoptions(store, principal_id)
    sequence = len(existing) + 1
    rid = adoption_id or f"{release_id}.adoption.{sequence:03d}"
    check_id(rid, "adoption id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "adoption_id": rid,
        "sequence": sequence,
        "principal_id": principal_id,
        "release_id": release_id,
        "previous_release": deployment["release_id"],
        "verification_id": verification_id,
        "approved_by": approved_by,
        "approval_role": approval_role,
        "evidence_refs": refs,
        "environment": effective_environment,
        "deployment_id": deployment_id,
        "monitoring": monitoring_record,
        "rollback_to": rollback_to,
        "release_components_digest": release["components_digest"],
    }
    store.put_record(principal_id, "adoptions", rid, record)
    store.append_event(
        principal_id,
        "release_adopted",
        {
            "adoption_id": rid,
            "release_id": release_id,
            "rollback_to": rollback_to,
        },
        actor=approved_by,
    )
    return record


def _record_reversal(
    store: Store,
    principal_id: str,
    *,
    status: str,
    reason: str,
    trigger: str,
    approved_by: str,
    evidence_refs: Sequence[str],
    restore_release: str | None = None,
) -> dict[str, Any]:
    if trigger not in REVERSAL_TRIGGERS:
        raise ValidationError(f"invalid reversal trigger: {trigger!r}")
    _require_text(reason, "reason")
    _require_text(approved_by, "approved_by")
    refs = _require_refs(evidence_refs, "reversal")
    adoption = _adoptions(store, principal_id)
    if not adoption:
        raise ValidationError(f"principal {principal_id} has no adoption")
    latest = adoption[-1]
    previous = _latest_reversal(store, principal_id, latest["adoption_id"])
    if previous is not None and previous["status"] == "rolled_back":
        raise ValidationError("adoption is already rolled back")
    if status == "suspended" and previous is not None:
        raise ValidationError("adoption is already suspended")
    if status == "rolled_back":
        target = restore_release or latest["rollback_to"]
        check_id(target, "restored release")
        get_release(store, target)
    else:
        target = latest["release_id"]
    existing = [
        record
        for record in _reversals(store, principal_id)
        if record.get("adoption_id") == latest["adoption_id"]
    ]
    sequence = len(existing) + 1
    rid = f"{latest['adoption_id']}.r{sequence:02d}"
    check_id(rid, "reversal id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "reversal_id": rid,
        "sequence": sequence,
        "principal_id": principal_id,
        "adoption_id": latest["adoption_id"],
        "status": status,
        "reason": reason,
        "trigger": trigger,
        "approved_by": approved_by,
        "evidence_refs": refs,
        "release_id": latest["release_id"],
        "restored_release": target,
    }
    store.put_record(principal_id, "reversals", rid, record)
    store.append_event(
        principal_id,
        f"release_{status}",
        {
            "adoption_id": latest["adoption_id"],
            "release_id": latest["release_id"],
            "restored_release": target,
            "trigger": trigger,
        },
        actor=approved_by,
    )
    return record


def suspend_adoption(
    store: Store,
    principal_id: str,
    *,
    reason: str,
    trigger: str,
    approved_by: str,
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Suspend the active adoption while preserving its decision history."""
    return _record_reversal(
        store,
        principal_id,
        status="suspended",
        reason=reason,
        trigger=trigger,
        approved_by=approved_by,
        evidence_refs=evidence_refs,
    )


def rollback_adoption(
    store: Store,
    principal_id: str,
    *,
    reason: str,
    trigger: str,
    approved_by: str,
    evidence_refs: Sequence[str],
    restore_release: str | None = None,
) -> dict[str, Any]:
    """Roll the active adoption back to its recorded rollback target."""
    return _record_reversal(
        store,
        principal_id,
        status="rolled_back",
        reason=reason,
        trigger=trigger,
        approved_by=approved_by,
        evidence_refs=evidence_refs,
        restore_release=restore_release,
    )


def record_environment_change(
    store: Store,
    principal_id: str,
    *,
    changed_by: str,
    environment: Mapping[str, str],
    reason: str,
) -> dict[str, Any]:
    """Record a material environment change affecting a principal."""
    get_principal(store, principal_id)
    if not isinstance(environment, Mapping) or not environment:
        raise ValidationError("environment change requires changed values")
    existing = [
        record
        for record in store.list_shared_records("environment_changes")
        if record.get("principal_id") == principal_id
    ]
    rid = f"{principal_id}.env.{len(existing) + 1:03d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "change_id": rid,
        "principal_id": principal_id,
        "changed_by": _require_text(changed_by, "changed_by"),
        "environment": {
            _require_text(k, "environment key"): _require_text(v, "environment value")
            for k, v in environment.items()
        },
        "reason": _require_text(reason, "reason"),
    }
    store.put_shared_record("environment_changes", rid, record)
    return record


def record_dependency_change(
    store: Store,
    principal_id: str,
    *,
    changed_by: str,
    component: str,
    version: str,
    reason: str,
    incompatible: bool = True,
) -> dict[str, Any]:
    """Record a dependency change for a principal's deployment."""
    get_principal(store, principal_id)
    _require_text(component, "component")
    parse_version(version)
    existing = [
        record
        for record in store.list_shared_records("dependency_changes")
        if record.get("principal_id") == principal_id
    ]
    rid = f"{principal_id}.dep.{len(existing) + 1:03d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "change_id": rid,
        "principal_id": principal_id,
        "changed_by": _require_text(changed_by, "changed_by"),
        "component": component,
        "version": version,
        "reason": _require_text(reason, "reason"),
        "incompatible": bool(incompatible),
    }
    store.put_shared_record("dependency_changes", rid, record)
    return record


def recompute_eligibility(store: Store, principal_id: str) -> dict[str, Any]:
    """Recompute current deployment eligibility from current records."""
    deployment = current_deployment(store, principal_id)
    authorization = current_authorization(store, principal_id)
    reasons: list[str] = []
    if authorization["status"] != "active":
        reasons.append("authorization_withdrawn")
    if deployment["status"] == "none":
        reasons.append("no_deployment")
    if deployment["status"] == "suspended":
        reasons.append("adoption_suspended")
    adoption = None
    if deployment["adoption_id"] is not None:
        adoption = store.get_record(principal_id, "adoptions", deployment["adoption_id"])
        withdrawn = {
            record["evidence_id"] for record in store.list_shared_records("evidence_withdrawals")
        }
        if any(ref in withdrawn for ref in adoption.get("evidence_refs", [])):
            reasons.append("evidence_withdrawn")
    release = None
    if deployment["release_id"] is not None:
        release = get_release(store, deployment["release_id"])
    for finding in store.list_shared_records("findings"):
        if finding.get("status") != "contradicted":
            continue
        affects = set(finding.get("affects", []))
        if deployment["release_id"] in affects or principal_id in affects:
            reasons.append(f"contradictory_finding:{finding['finding_id']}")
    for change in store.list_shared_records("environment_changes"):
        if change.get("principal_id") != principal_id:
            continue
        for key, value in change.get("environment", {}).items():
            if release is not None:
                expected = (release.get("conditions") or {}).get(key)
                if expected is not None and expected != value:
                    reasons.append(f"environment_changed:{key}")
    for change in store.list_shared_records("dependency_changes"):
        if change.get("principal_id") == principal_id and change.get("incompatible"):
            reasons.append(f"dependency_change:{change['component']}")
    eligible = not reasons and deployment["status"] in ("active", "rolled_back")
    return {
        "schema_version": SCHEMA_VERSION,
        "principal_id": principal_id,
        "release_id": deployment["release_id"],
        "adoption_id": deployment["adoption_id"],
        "status": deployment["status"],
        "rollback_to": deployment["rollback_to"],
        "authorization": authorization["status"],
        "eligible": eligible,
        "reasons": sorted(set(reasons)),
    }


# ---------------------------------------------------------------------------
# Continuous improvement registry (H44)
# ---------------------------------------------------------------------------
def _improvement(store: Store, improvement_id: str) -> dict[str, Any]:
    return store.get_shared_record("improvements", improvement_id)


def _validate_compatibility_scope(scope: Any) -> dict[str, Any]:
    if scope is None:
        return {}
    if not isinstance(scope, Mapping):
        raise ValidationError("compatibility scope must be an object")
    clean: dict[str, Any] = {}
    components = scope.get("components")
    if components is not None:
        if not isinstance(components, Mapping) or not components:
            raise ValidationError("compatibility.components must be a non-empty object")
        clean_components: dict[str, str] = {}
        for path, requirement in components.items():
            _require_text(path, "compatibility component")
            if not isinstance(requirement, str):
                raise ValidationError(f"invalid version requirement for {path}")
            # Parse requirement by probing against the minimum version in clauses.
            for clause in requirement.split(","):
                clause = clause.strip()
                if clause == "*":
                    continue
                for prefix in (">=", "<=", "<"):
                    if clause.startswith(prefix):
                        clause = clause[len(prefix) :].strip()
                        break
                parse_version(clause)
            clean_components[path] = requirement
        clean["components"] = clean_components
    environments = scope.get("environments")
    if environments is not None:
        if not isinstance(environments, Mapping):
            raise ValidationError("compatibility.environments must be an object")
        clean["environments"] = {
            _require_text(k, "environment key"): _require_text(v, "environment value")
            for k, v in environments.items()
        }
    exclude = scope.get("exclude_principals")
    if exclude is not None:
        if not isinstance(exclude, (list, tuple)):
            raise ValidationError("compatibility.exclude_principals must be a list")
        clean["exclude_principals"] = [check_id(pid, "principal id") for pid in exclude]
    return clean


def propose_improvement(
    store: Store,
    improvement_id: str,
    *,
    title: str,
    summary: str,
    discovered_by: str,
    category: str,
    originating_findings: Sequence[str],
    compatibility: Mapping[str, Any] | None = None,
    transferable_object: str = "",
) -> dict[str, Any]:
    """Publish an improvement proposal linked to its originating findings."""
    check_id(improvement_id, "improvement id")
    _require_text(title, "title")
    _require_text(summary, "summary")
    check_id(discovered_by, "discovered_by")
    if category not in IMPROVEMENT_CATEGORIES:
        raise ValidationError(f"invalid improvement category: {category!r}")
    if not originating_findings:
        raise ValidationError("improvement requires originating findings")
    findings = []
    for finding_id in originating_findings:
        check_id(finding_id, "finding id")
        store.get_shared_record("findings", finding_id)
        findings.append(finding_id)
    record = {
        "schema_version": SCHEMA_VERSION,
        "improvement_id": improvement_id,
        "title": title,
        "summary": summary,
        "discovered_by": discovered_by,
        "category": category,
        "originating_findings": findings,
        "compatibility": _validate_compatibility_scope(compatibility),
        "transferable_object": transferable_object,
        "status": "proposed",
    }
    store.put_shared_record("improvements", improvement_id, record)
    return record


def record_qualification(
    store: Store,
    improvement_id: str,
    qualification_id: str,
    *,
    qualified_by: str,
    evidence_refs: Sequence[str],
    baseline: Any,
    result: Any,
    target_principal: str | None = None,
) -> dict[str, Any]:
    """Record qualification evidence for an improvement proposal."""
    _improvement(store, improvement_id)
    check_id(qualification_id, "qualification id")
    target = None
    if target_principal is not None:
        target = check_id(target_principal, "target principal")
    record = {
        "schema_version": SCHEMA_VERSION,
        "qualification_id": qualification_id,
        "improvement_id": improvement_id,
        "qualified_by": _require_text(qualified_by, "qualified_by"),
        "evidence_refs": _require_refs(evidence_refs, "qualification"),
        "baseline": _require_object(baseline, "baseline"),
        "result": _require_object(result, "result"),
        "target_principal": target,
    }
    store.put_shared_record("qualifications", qualification_id, record)
    return record


def release_improvement(
    store: Store,
    improvement_id: str,
    version: str,
    *,
    release_id: str,
    released_by: str,
    evidence_refs: Sequence[str] = (),
    notes: str = "",
) -> dict[str, Any]:
    """Link a qualified improvement to a published platform release."""
    _improvement(store, improvement_id)
    parse_version(version)
    check_id(release_id, "release id")
    get_release(store, release_id)
    qualifications = [
        record
        for record in store.list_shared_records("qualifications")
        if record.get("improvement_id") == improvement_id
    ]
    if not qualifications:
        raise ValidationError(f"improvement {improvement_id} has no qualification evidence")
    improvement_release_id = f"{improvement_id}.v{version}"
    check_id(improvement_release_id, "improvement release id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "improvement_release_id": improvement_release_id,
        "improvement_id": improvement_id,
        "version": version,
        "release_id": release_id,
        "released_by": _require_text(released_by, "released_by"),
        "evidence_refs": [str(ref) for ref in evidence_refs],
        "notes": notes,
    }
    store.put_shared_record("improvement_releases", improvement_release_id, record)
    return record


def check_improvement_compatibility(
    store: Store,
    improvement_id: str,
    principal_id: str,
    *,
    environment: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Check a principal against an improvement's compatibility scope."""
    improvement = _improvement(store, improvement_id)
    principal = get_principal(store, principal_id)
    scope = improvement.get("compatibility") or {}
    issues: list[str] = []
    if principal_id in scope.get("exclude_principals", []):
        issues.append("principal_excluded")
    components = principal.get("components", {})
    for path, requirement in (scope.get("components") or {}).items():
        version = _component_version(components, path)
        if version is None:
            issues.append(f"missing_component:{path}")
        elif not _satisfies(version, requirement):
            issues.append(f"incompatible_component:{path}")
    effective_environment = dict(principal.get("environment") or {})
    if environment is not None:
        effective_environment.update(environment)
    for key, expected in (scope.get("environments") or {}).items():
        if effective_environment.get(key) != expected:
            issues.append(f"environment_mismatch:{key}")
    if current_authorization(store, principal_id)["status"] != "active":
        issues.append("authorization_inactive")
    return {
        "schema_version": SCHEMA_VERSION,
        "improvement_id": improvement_id,
        "principal_id": principal_id,
        "compatible": not issues,
        "issues": issues,
    }


def _improvement_adoptions(store: Store) -> list[dict[str, Any]]:
    records = store.list_shared_records("improvement_adoptions")
    records.sort(key=lambda record: record.get("adoption_id", ""))
    return records


def _find_improvement_adoption(store: Store, adoption_id: str) -> dict[str, Any]:
    for record in _improvement_adoptions(store):
        if record.get("adoption_id") == adoption_id:
            return record
    raise NotFound(f"improvement adoption {adoption_id}")


def adopt_improvement(
    store: Store,
    principal_id: str,
    improvement_id: str,
    improvement_release_id: str,
    *,
    approved_by: str,
    evidence_refs: Sequence[str],
    deployment_id: str,
    monitoring: Any,
    rollback_to: str,
    target_local_result: Any,
    environment: Mapping[str, str] | None = None,
    adoption_id: str | None = None,
) -> dict[str, Any]:
    """Adopt a released improvement in a principal's environment."""
    _improvement(store, improvement_id)
    release = store.get_shared_record("improvement_releases", improvement_release_id)
    if release.get("improvement_id") != improvement_id:
        raise ValidationError("improvement release does not belong to the improvement")
    for withdrawal in store.list_shared_records("improvement_withdrawals"):
        if withdrawal.get("improvement_id") == improvement_id:
            raise ValidationError(f"improvement {improvement_id} is withdrawn")
    for regression in store.list_shared_records("improvement_regressions"):
        if regression.get("improvement_id") == improvement_id:
            raise ValidationError(f"improvement {improvement_id} has a recorded regression")
    compatibility = check_improvement_compatibility(
        store, improvement_id, principal_id, environment=environment
    )
    if not compatibility["compatible"]:
        raise ValidationError(
            f"principal {principal_id} is incompatible with {improvement_id}: "
            f"{compatibility['issues']}"
        )
    check_id(rollback_to, "rollback target")
    rollback_known = any(
        record["improvement_release_id"] == rollback_to
        for record in store.list_shared_records("improvement_releases")
    ) or any(record["release_id"] == rollback_to for record in list_releases(store))
    if not rollback_known:
        raise ValidationError(f"unknown rollback target: {rollback_to}")
    existing = [
        record
        for record in _improvement_adoptions(store)
        if record.get("principal_id") == principal_id
        and record.get("improvement_id") == improvement_id
    ]
    rid = adoption_id or f"{improvement_id}.{principal_id}.a{len(existing) + 1:03d}"
    check_id(rid, "improvement adoption id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "adoption_id": rid,
        "principal_id": principal_id,
        "improvement_id": improvement_id,
        "improvement_release_id": improvement_release_id,
        "approved_by": _require_text(approved_by, "approved_by"),
        "evidence_refs": _require_refs(evidence_refs, "improvement adoption"),
        "deployment_id": _require_text(deployment_id, "deployment_id"),
        "monitoring": _require_object(monitoring, "monitoring"),
        "rollback_to": rollback_to,
        "target_local_result": _require_object(target_local_result, "target_local_result"),
        "environment": dict(environment or {}),
        "compatibility": compatibility,
    }
    store.put_shared_record("improvement_adoptions", rid, record)
    store.append_event(
        principal_id,
        "improvement_adopted",
        {
            "improvement_id": improvement_id,
            "improvement_release_id": improvement_release_id,
            "adoption_id": rid,
        },
        actor=approved_by,
    )
    return record


def record_improvement_regression(
    store: Store,
    improvement_id: str,
    regression_id: str,
    *,
    principal_id: str,
    reported_by: str,
    description: str,
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Record a target-local regression observed after adoption."""
    _improvement(store, improvement_id)
    check_id(regression_id, "regression id")
    check_id(principal_id, "principal id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "regression_id": regression_id,
        "improvement_id": improvement_id,
        "principal_id": principal_id,
        "reported_by": _require_text(reported_by, "reported_by"),
        "description": _require_text(description, "description"),
        "evidence_refs": _require_refs(evidence_refs, "regression"),
    }
    store.put_shared_record("improvement_regressions", regression_id, record)
    return record


def withdraw_improvement(
    store: Store,
    improvement_id: str,
    *,
    withdrawn_by: str,
    reason: str,
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Withdraw an improvement from future adoption while preserving history."""
    _improvement(store, improvement_id)
    existing = [
        record
        for record in store.list_shared_records("improvement_withdrawals")
        if record.get("improvement_id") == improvement_id
    ]
    rid = f"{improvement_id}.withdrawal.{len(existing) + 1:03d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "withdrawal_id": rid,
        "improvement_id": improvement_id,
        "withdrawn_by": _require_text(withdrawn_by, "withdrawn_by"),
        "reason": _require_text(reason, "reason"),
        "evidence_refs": _require_refs(evidence_refs, "withdrawal"),
    }
    store.put_shared_record("improvement_withdrawals", rid, record)
    return record


def improvement_reversals(store: Store) -> list[dict[str, Any]]:
    """List improvement adoption reversals in deterministic order."""
    return store.list_shared_records("improvement_reversals")


def rollback_improvement_adoption(
    store: Store,
    adoption_id: str,
    *,
    reason: str,
    trigger: str,
    approved_by: str,
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Roll back an improvement adoption to its recorded rollback target."""
    if trigger not in REVERSAL_TRIGGERS:
        raise ValidationError(f"invalid reversal trigger: {trigger!r}")
    adoption = _find_improvement_adoption(store, adoption_id)
    existing = [
        record
        for record in improvement_reversals(store)
        if record.get("adoption_id") == adoption_id
    ]
    if any(record.get("status") == "rolled_back" for record in existing):
        raise ValidationError("improvement adoption is already rolled back")
    rid = f"{adoption_id}.reversal.{len(existing) + 1:02d}"
    check_id(rid, "reversal id")
    record = {
        "schema_version": SCHEMA_VERSION,
        "reversal_id": rid,
        "adoption_id": adoption_id,
        "principal_id": adoption["principal_id"],
        "improvement_id": adoption["improvement_id"],
        "status": "rolled_back",
        "trigger": trigger,
        "reason": _require_text(reason, "reason"),
        "approved_by": _require_text(approved_by, "approved_by"),
        "evidence_refs": _require_refs(evidence_refs, "reversal"),
        "restored_release": adoption["rollback_to"],
    }
    store.put_shared_record("improvement_reversals", rid, record)
    store.append_event(
        adoption["principal_id"],
        "improvement_rolled_back",
        {"improvement_id": adoption["improvement_id"], "adoption_id": adoption_id},
        actor=approved_by,
    )
    return record


def improvement_eligibility(store: Store, adoption_id: str) -> dict[str, Any]:
    """Recompute eligibility of an improvement adoption from current records."""
    adoption = _find_improvement_adoption(store, adoption_id)
    improvement_id = adoption["improvement_id"]
    principal_id = adoption["principal_id"]
    reasons: list[str] = []
    if current_authorization(store, principal_id)["status"] != "active":
        reasons.append("authorization_withdrawn")
    for withdrawal in store.list_shared_records("improvement_withdrawals"):
        if withdrawal.get("improvement_id") == improvement_id:
            reasons.append("improvement_withdrawn")
    for regression in store.list_shared_records("improvement_regressions"):
        if regression.get("improvement_id") == improvement_id:
            reasons.append(f"regression:{regression['regression_id']}")
    for finding in store.list_shared_records("findings"):
        if finding.get("status") != "contradicted":
            continue
        affects = set(finding.get("affects", []))
        if improvement_id in affects or principal_id in affects or adoption_id in affects:
            reasons.append(f"contradictory_finding:{finding['finding_id']}")
    reversals = [
        record
        for record in improvement_reversals(store)
        if record.get("adoption_id") == adoption_id and record.get("status") == "rolled_back"
    ]
    if reversals:
        reasons.append("adoption_rolled_back")
    compatibility = check_improvement_compatibility(
        store,
        improvement_id,
        principal_id,
        environment=adoption.get("environment") or None,
    )
    if not compatibility["compatible"]:
        reasons.extend(f"incompatible:{issue}" for issue in compatibility["issues"])
    return {
        "schema_version": SCHEMA_VERSION,
        "adoption_id": adoption_id,
        "principal_id": principal_id,
        "improvement_id": improvement_id,
        "eligible": not reasons,
        "reasons": sorted(set(reasons)),
        "status": "rolled_back" if reversals else "adopted",
    }


def trace_improvement(store: Store, improvement_id: str) -> dict[str, Any]:
    """Trace an improvement from discovery through adoption and reversals."""
    improvement = _improvement(store, improvement_id)
    findings = [
        store.get_shared_record("findings", finding_id)
        for finding_id in improvement["originating_findings"]
    ]
    qualifications = sorted(
        [
            record
            for record in store.list_shared_records("qualifications")
            if record.get("improvement_id") == improvement_id
        ],
        key=lambda record: record["qualification_id"],
    )
    releases = sorted(
        [
            record
            for record in store.list_shared_records("improvement_releases")
            if record.get("improvement_id") == improvement_id
        ],
        key=lambda record: record["improvement_release_id"],
    )
    adoptions = [
        record
        for record in _improvement_adoptions(store)
        if record.get("improvement_id") == improvement_id
    ]
    regressions = sorted(
        [
            record
            for record in store.list_shared_records("improvement_regressions")
            if record.get("improvement_id") == improvement_id
        ],
        key=lambda record: record["regression_id"],
    )
    withdrawals = sorted(
        [
            record
            for record in store.list_shared_records("improvement_withdrawals")
            if record.get("improvement_id") == improvement_id
        ],
        key=lambda record: record["withdrawal_id"],
    )
    reversals = sorted(
        [
            record
            for record in improvement_reversals(store)
            if record.get("improvement_id") == improvement_id
        ],
        key=lambda record: record["reversal_id"],
    )
    adoption_trace = []
    for adoption in adoptions:
        eligibility = improvement_eligibility(store, adoption["adoption_id"])
        adoption_trace.append(
            {
                "adoption_id": adoption["adoption_id"],
                "principal_id": adoption["principal_id"],
                "improvement_release_id": adoption["improvement_release_id"],
                "rollback_to": adoption["rollback_to"],
                "status": eligibility["status"],
                "eligible": eligibility["eligible"],
                "reasons": eligibility["reasons"],
            }
        )
    chain: list[dict[str, Any]] = [
        {"kind": "finding", "id": finding["finding_id"]} for finding in findings
    ]
    chain.append({"kind": "improvement", "id": improvement_id})
    chain.extend(
        {"kind": "qualification", "id": record["qualification_id"]} for record in qualifications
    )
    chain.extend(
        {"kind": "improvement_release", "id": record["improvement_release_id"]}
        for record in releases
    )
    chain.extend(
        {"kind": "adoption", "id": record["adoption_id"], "principal": record["principal_id"]}
        for record in adoptions
    )
    if withdrawals:
        status = "withdrawn"
    elif regressions:
        status = "regressed"
    elif releases:
        status = "released"
    elif qualifications:
        status = "qualified"
    else:
        status = "proposed"
    adopted_by = sorted({record["principal_id"] for record in adoptions})
    return {
        "schema_version": SCHEMA_VERSION,
        "improvement_id": improvement_id,
        "improvement": improvement,
        "discovered_by": improvement["discovered_by"],
        "originating_findings": findings,
        "qualifications": qualifications,
        "improvement_releases": releases,
        "adoptions": adoption_trace,
        "adopted_by": adopted_by,
        "cross_principal_adopted": any(pid != improvement["discovered_by"] for pid in adopted_by),
        "regressions": regressions,
        "withdrawals": withdrawals,
        "reversals": reversals,
        "status": status,
        "chain": chain,
    }
