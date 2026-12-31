"""Versioned principals, deny-by-default authorization and onboarding scaffolding.

A principal is a versioned manifest plus principal-scoped records, blobs, caches,
indexes, scratch state, logs, jobs, grants and credentials in a harness ``Store``.
The broker is the only supported access interface for principal assets: every
operation authenticates an opaque session, authorizes an explicit purpose and
action grant, and records protected denial evidence before raising.  A supplied
principal identifier never establishes permission by itself.

Extensible configuration is declarative.  Executable extensions are referenced
by name and version and are never imported by this module or by authority
components.
"""

from __future__ import annotations

import hmac
import json
import math
import re
import uuid
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any, NoReturn

from .core import (
    PURPOSES,
    AccessDenied,
    Conflict,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_digest,
    check_id,
    digest_object,
    sha256_hex,
    utc_now,
)

HARNESS_CONTRACT_VERSION = "1"
MANIFEST_SCHEMA_VERSION = 1
SUPPORTED_HARNESS_CONTRACT_VERSIONS = frozenset({HARNESS_CONTRACT_VERSION})
SUPPORTED_MANIFEST_SCHEMA_VERSIONS = frozenset({MANIFEST_SCHEMA_VERSION})
MANIFEST_REQUIRED_FIELDS = (
    "schema_version",
    "identity",
    "harness_compatibility",
    "modalities",
    "capabilities",
    "policies",
    "data_domains",
    "execution_scope",
)
MANIFEST_OPTIONAL_FIELDS = (
    "programmes",
    "extensions",
    "resources",
    "operations",
    "completion",
    "domain",
)
OPERATION_BUDGET_KEYS = frozenset(
    {"max_attempts", "max_runtime_s", "max_tokens", "max_cost", "max_bytes"}
)
COMPLETION_CONDITION_KINDS = frozenset(
    {
        "operation_completed",
        "output_available",
        "record_present",
        "verification_passed",
        "description",
    }
)
SUPPORTED_MODALITIES = frozenset({"text", "image", "html", "audio", "video", "tabular"})
TRUST_LEVELS = frozenset({"public", "principal", "protected"})
DISCLOSURE_LEVELS = frozenset({"public", "principal_only", "purpose_bound"})
POLICY_KEYS = ("programmes", "ontology", "evaluation_policy", "model_selection")
EXTENSION_KINDS = frozenset(
    {"extraction", "research_method", "model_provider", "training_recipe", "evaluator"}
)
SUPPORTED_EXECUTORS = frozenset({"broker", "local_sandbox", "remote_worker"})
AUTHORITY_EXECUTORS = frozenset({"broker"})
AUTHORITY_COMPONENTS = frozenset(
    {"broker", "permissions", "decisions", "releases", "publication", "audit"}
)

EXECUTABLE_EXTENSION_KEYS = frozenset(
    {
        "code",
        "module",
        "entrypoint",
        "import",
        "script",
        "command",
        "exec",
        "eval",
        "source",
        "path",
        "binary",
        "callable",
        "class",
        "function",
    }
)
DOMAIN_FORBIDDEN_KEYS = frozenset(
    {
        "code",
        "exec",
        "eval",
        "__import__",
        "module",
        "entrypoint",
        "script",
        "command",
        "secret",
        "password",
        "token",
        "api_key",
        "credential_value",
    }
)

ACTIONS = frozenset(
    {
        "read",
        "write",
        "list",
        "search",
        "cache",
        "index",
        "scratch",
        "log",
        "lookup",
        "publish",
        "job",
        "worker",
        "withdraw",
    }
)
RESOURCE_KINDS = frozenset(
    {
        "all",
        "records",
        "blobs",
        "cache",
        "index",
        "scratch",
        "logs",
        "jobs",
        "publications",
        "worker",
    }
)
RESOURCE_CONTRACT_KINDS = RESOURCE_KINDS - {"all"}
DERIVATIVE_DISPOSITIONS = frozenset({"quarantine", "retain_history", "export_recall"})

DEFAULT_PROTECTED_KINDS = frozenset({"evaluations"})
DEFAULT_PROTECTED_ALLOWED_PURPOSES = frozenset({"evaluation"})

AUDIT_PRINCIPAL = "harness_audit"
DENIAL_EVENT = "authorization_denied"

ISOLATION_INTERFACES = (
    "records",
    "blobs",
    "cache",
    "index",
    "scratch",
    "logs",
    "jobs",
    "workers",
    "fingerprint",
    "publication",
    "credentials",
    "grants",
)

_SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_PREREQ = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")
_RESOURCE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")
_SENSITIVE_LOG_KEYS = frozenset(
    {"secret", "password", "token", "api_key", "credential", "credentials", "authorization"}
)
_CREDENTIAL_KIND = "credentials"


class PrincipalAccessDenied(AccessDenied):
    """An authorization denial recorded in the protected audit ledger."""

    def __init__(self, reason: str, correlation_id: str):
        super().__init__("access denied")
        self.reason = reason
        self.correlation_id = correlation_id


class UnsupportedVersionError(ValidationError):
    """A manifest requires a schema or harness contract version this runtime does not support."""


# ---------------------------------------------------------------------------
# Validation helpers


def _fail(path: str, message: str) -> NoReturn:
    raise ValidationError(f"{path}: {message}")


def _check_timestamp(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _TIMESTAMP.match(value):
        raise ValidationError(f"{what}: expected UTC timestamp YYYY-MM-DDTHH:MM:SSZ")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValidationError(f"{what}: invalid calendar timestamp {value!r}") from exc
    return value


def _check_version(value: Any, path: str) -> str:
    if not isinstance(value, str) or not _SEMVER.match(value):
        _fail(path, "expected a semantic version such as 1.0.0")
    return value


def _check_reference(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        _fail(path, "expected a relative repository reference")
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        _fail(path, "reference must not contain empty, '.' or '..' path segments")
    if not re.match(r"^[A-Za-z0-9._/-]+$", value):
        _fail(path, "reference contains unsupported characters")
    return value


def _check_str_list(
    value: Any,
    path: str,
    *,
    allowed: frozenset[str] | None = None,
    nonempty: bool = True,
    unique: bool = True,
) -> list[str]:
    if not isinstance(value, list) or (nonempty and not value):
        _fail(path, "expected a non-empty list")
    seen: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item:
            _fail(f"{path}[{index}]", "expected a non-empty string")
        if allowed is not None and item not in allowed:
            _fail(f"{path}[{index}]", f"unsupported value {item!r}; allowed: {sorted(allowed)}")
        if unique and item in seen:
            _fail(f"{path}[{index}]", f"duplicate value {item!r}")
        seen.add(item)
    return list(value)


def _validate_declarative(value: Any, path: str, *, banned: frozenset[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key:
                _fail(path, "object keys must be non-empty strings")
            if key in banned:
                _fail(f"{path}.{key}", "executable or secret-bearing key is not allowed")
            _validate_declarative(item, f"{path}.{key}", banned=banned)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _validate_declarative(item, f"{path}[{index}]", banned=banned)
    elif isinstance(value, (str, bool, int, float)) or value is None:
        return
    else:
        _fail(path, f"unsupported declarative value type {type(value).__name__}")


def _validate_budget(budget: Any, path: str) -> dict[str, Any]:
    if not isinstance(budget, dict) or not budget:
        _fail(path, "expected a non-empty object")
    unknown = set(budget) - OPERATION_BUDGET_KEYS
    if unknown:
        _fail(path, f"unknown budget fields: {sorted(unknown)}")
    parsed: dict[str, Any] = {}
    for key, value in budget.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            _fail(f"{path}.{key}", "expected a positive number")
        if not math.isfinite(value) or value <= 0:
            _fail(f"{path}.{key}", "expected a positive finite number")
        if key == "max_attempts" and (not isinstance(value, int) or value < 1):
            _fail(f"{path}.{key}", "expected a positive integer")
        parsed[key] = value
    return parsed


def _validate_resources(
    resources: Any,
    capability_purposes: Mapping[str, set[str]],
    data_domain_ids: set[str],
    *,
    path: str = "resources",
) -> dict[str, dict[str, Any]]:
    if not isinstance(resources, list) or not resources:
        _fail(path, "expected a non-empty list")
    allowed = {"id", "description", "kind", "capabilities", "purposes", "data_domains", "actions"}
    parsed: dict[str, dict[str, Any]] = {}
    for index, resource in enumerate(resources):
        item_path = f"{path}[{index}]"
        if not isinstance(resource, dict):
            _fail(item_path, "expected an object")
        unknown = set(resource) - allowed
        if unknown:
            _fail(item_path, f"unknown fields: {sorted(unknown)}")
        for required in (
            "id",
            "description",
            "kind",
            "capabilities",
            "purposes",
            "data_domains",
            "actions",
        ):
            if required not in resource:
                _fail(item_path, f"missing required field {required!r}")
        rid = check_id(resource["id"], f"{item_path}.id")
        if rid in parsed:
            _fail(f"{item_path}.id", f"duplicate resource id {rid!r}")
        if not isinstance(resource["description"], str) or not resource["description"].strip():
            _fail(f"{item_path}.description", "expected a non-empty string")
        kind = resource["kind"]
        if kind not in RESOURCE_CONTRACT_KINDS:
            _fail(f"{item_path}.kind", f"unsupported resource kind {kind!r}")
        caps = _check_str_list(resource["capabilities"], f"{item_path}.capabilities")
        for capability_id in caps:
            if capability_id not in capability_purposes:
                _fail(f"{item_path}.capabilities", f"unknown capability {capability_id!r}")
        purposes = _check_str_list(resource["purposes"], f"{item_path}.purposes", allowed=PURPOSES)
        for purpose in purposes:
            if not any(purpose in capability_purposes[capability_id] for capability_id in caps):
                _fail(
                    f"{item_path}.purposes",
                    f"purpose {purpose!r} is not allowed by the resource capabilities",
                )
        domains = _check_str_list(resource["data_domains"], f"{item_path}.data_domains")
        unknown_domains = set(domains) - data_domain_ids
        if unknown_domains:
            _fail(
                f"{item_path}.data_domains",
                f"data domains {sorted(unknown_domains)} are not declared by the principal",
            )
        actions = _check_str_list(resource["actions"], f"{item_path}.actions", allowed=ACTIONS)
        parsed[rid] = {
            "id": rid,
            "description": resource["description"],
            "kind": kind,
            "capabilities": caps,
            "purposes": purposes,
            "data_domains": domains,
            "actions": actions,
        }
    return parsed


def _validate_operations(
    operations: Any,
    resources: Mapping[str, Mapping[str, Any]],
    capability_purposes: Mapping[str, set[str]],
    *,
    path: str = "operations",
) -> dict[str, dict[str, Any]]:
    if not isinstance(operations, list) or not operations:
        _fail(path, "expected a non-empty list")
    allowed = {
        "id",
        "description",
        "capability",
        "action",
        "resource",
        "purpose",
        "budget",
        "requires",
    }
    parsed: dict[str, dict[str, Any]] = {}
    pending_requires: dict[str, list[str]] = {}
    for index, operation in enumerate(operations):
        item_path = f"{path}[{index}]"
        if not isinstance(operation, dict):
            _fail(item_path, "expected an object")
        unknown = set(operation) - allowed
        if unknown:
            _fail(item_path, f"unknown fields: {sorted(unknown)}")
        for required in (
            "id",
            "description",
            "capability",
            "action",
            "resource",
            "purpose",
            "budget",
        ):
            if required not in operation:
                _fail(item_path, f"missing required field {required!r}")
        oid = check_id(operation["id"], f"{item_path}.id")
        if oid in parsed:
            _fail(f"{item_path}.id", f"duplicate operation id {oid!r}")
        if not isinstance(operation["description"], str) or not operation["description"].strip():
            _fail(f"{item_path}.description", "expected a non-empty string")
        capability_id = check_id(operation["capability"], f"{item_path}.capability")
        if capability_id not in capability_purposes:
            _fail(f"{item_path}.capability", f"unknown capability {capability_id!r}")
        rid = check_id(operation["resource"], f"{item_path}.resource")
        if rid not in resources:
            _fail(f"{item_path}.resource", f"unknown resource {rid!r}")
        resource = resources[rid]
        action = operation["action"]
        if action not in ACTIONS:
            _fail(f"{item_path}.action", f"unsupported action {action!r}")
        if action not in resource["actions"]:
            _fail(f"{item_path}.action", f"resource {rid!r} does not allow action {action!r}")
        purpose = operation["purpose"]
        if purpose not in PURPOSES:
            _fail(f"{item_path}.purpose", f"unsupported purpose {purpose!r}")
        if purpose not in capability_purposes[capability_id]:
            _fail(f"{item_path}.purpose", f"capability does not allow purpose {purpose!r}")
        if purpose not in resource["purposes"]:
            _fail(f"{item_path}.purpose", f"resource {rid!r} does not allow purpose {purpose!r}")
        if capability_id not in resource["capabilities"]:
            _fail(
                f"{item_path}.capability",
                f"resource {rid!r} is not declared for capability {capability_id!r}",
            )
        budget = _validate_budget(operation["budget"], f"{item_path}.budget")
        requires_raw = operation.get("requires", [])
        if not isinstance(requires_raw, list):
            _fail(f"{item_path}.requires", "expected a list")
        requires = []
        for required_index, dependency in enumerate(requires_raw):
            dep = check_id(dependency, f"{item_path}.requires[{required_index}]")
            if dep == oid:
                _fail(f"{item_path}.requires", "operation cannot require itself")
            if dep in requires:
                _fail(f"{item_path}.requires", f"duplicate required operation {dep!r}")
            requires.append(dep)
        pending_requires[oid] = requires
        parsed[oid] = {
            "id": oid,
            "description": operation["description"],
            "capability": capability_id,
            "action": action,
            "resource": rid,
            "purpose": purpose,
            "budget": budget,
            "requires": requires,
        }
    for oid, requires in pending_requires.items():
        for dependency in requires:
            if dependency not in parsed:
                _fail(f"{path}.{oid}.requires", f"unknown operation {dependency!r}")
    return parsed


def _validate_completion(
    completion: Any,
    operations: Mapping[str, Mapping[str, Any]],
    *,
    path: str = "completion",
) -> dict[str, Any]:
    if not isinstance(completion, dict):
        _fail(path, "expected an object")
    allowed = {"conditions", "require_all"}
    unknown = set(completion) - allowed
    if unknown:
        _fail(path, f"unknown fields: {sorted(unknown)}")
    conditions_raw = completion.get("conditions")
    if not isinstance(conditions_raw, list) or not conditions_raw:
        _fail(f"{path}.conditions", "expected a non-empty list")
    require_all = completion.get("require_all", True)
    if not isinstance(require_all, bool):
        _fail(f"{path}.require_all", "expected a boolean")
    condition_allowed = {"id", "kind", "description", "operation", "record_kind"}
    conditions = []
    seen: set[str] = set()
    for index, condition in enumerate(conditions_raw):
        item_path = f"{path}.conditions[{index}]"
        if not isinstance(condition, dict):
            _fail(item_path, "expected an object")
        unknown_condition = set(condition) - condition_allowed
        if unknown_condition:
            _fail(item_path, f"unknown fields: {sorted(unknown_condition)}")
        for required in ("id", "kind", "description"):
            if required not in condition:
                _fail(item_path, f"missing required field {required!r}")
        cid = check_id(condition["id"], f"{item_path}.id")
        if cid in seen:
            _fail(f"{item_path}.id", f"duplicate completion condition id {cid!r}")
        seen.add(cid)
        kind = condition["kind"]
        if kind not in COMPLETION_CONDITION_KINDS:
            _fail(f"{item_path}.kind", f"unsupported completion condition kind {kind!r}")
        if not isinstance(condition["description"], str) or not condition["description"].strip():
            _fail(f"{item_path}.description", "expected a non-empty string")
        operation_id = condition.get("operation")
        if kind in {"operation_completed", "output_available"} and operation_id is None:
            _fail(f"{item_path}.operation", f"condition kind {kind!r} requires an operation")
        if operation_id is not None:
            oid = check_id(operation_id, f"{item_path}.operation")
            if oid not in operations:
                _fail(f"{item_path}.operation", f"unknown operation {oid!r}")
        record_kind = condition.get("record_kind")
        if kind == "record_present" and record_kind is None:
            _fail(
                f"{item_path}.record_kind", "condition kind 'record_present' requires record_kind"
            )
        if record_kind is not None:
            check_id(record_kind, f"{item_path}.record_kind")
        conditions.append(dict(condition))
    return {"conditions": conditions, "require_all": require_all}


def _validate_extension_descriptor(ext: Any, path: str) -> dict[str, Any]:
    if not isinstance(ext, dict):
        _fail(path, "expected an object")
    for key in ext:
        if key in EXECUTABLE_EXTENSION_KEYS:
            _fail(
                f"{path}.{key}",
                "programme-supplied executable code is not allowed in a manifest extension; "
                "extensions are declarative references loaded only by the execution plane",
            )
    allowed_keys = {"id", "kind", "adapter", "version", "prerequisites"}
    unknown = set(ext) - allowed_keys
    if unknown:
        _fail(path, f"unknown extension fields: {sorted(unknown)}")
    for required in ("id", "kind", "adapter", "version"):
        if required not in ext:
            _fail(path, f"missing required field {required!r}")
    ext_id = check_id(ext["id"], f"{path}.id")
    kind = ext["kind"]
    if kind not in EXTENSION_KINDS:
        _fail(f"{path}.kind", f"unsupported extension kind {kind!r}")
    adapter = check_id(ext["adapter"], f"{path}.adapter")
    version = _check_version(ext["version"], f"{path}.version")
    prerequisites = ext.get("prerequisites", [])
    if not isinstance(prerequisites, list):
        _fail(f"{path}.prerequisites", "expected a list")
    for index, item in enumerate(prerequisites):
        if not isinstance(item, str) or not _PREREQ.match(item):
            _fail(
                f"{path}.prerequisites[{index}]", "expected a declarative prerequisite identifier"
            )
    return {
        "id": ext_id,
        "kind": kind,
        "adapter": adapter,
        "version": version,
        "prerequisites": list(prerequisites),
    }


def _validate_manifest(
    manifest: Any,
    *,
    expected_principal: str | None = None,
) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ValidationError("manifest: expected a JSON object")
    allowed_top = {
        "schema_version",
        "identity",
        "harness_compatibility",
        "modalities",
        "capabilities",
        "policies",
        "data_domains",
        "programmes",
        "execution_scope",
        "extensions",
        "domain",
        "resources",
        "operations",
        "completion",
    }
    unknown = set(manifest) - allowed_top
    if unknown:
        _fail("manifest", f"unknown top-level fields: {sorted(unknown)}")

    schema_version = manifest.get("schema_version")
    if isinstance(schema_version, bool) or not isinstance(schema_version, int):
        _fail(
            "schema_version",
            f"expected integer {MANIFEST_SCHEMA_VERSION!r} (got {schema_version!r})",
        )
    if schema_version not in SUPPORTED_MANIFEST_SCHEMA_VERSIONS:
        raise UnsupportedVersionError(
            f"manifest schema_version: unsupported version {schema_version!r}; "
            f"supported: {sorted(SUPPORTED_MANIFEST_SCHEMA_VERSIONS)}"
        )

    identity = manifest.get("identity")
    if not isinstance(identity, dict):
        _fail("identity", "expected an object")
    identity_allowed = {"id", "name", "version", "description"}
    if set(identity) - identity_allowed:
        _fail("identity", f"unknown fields: {sorted(set(identity) - identity_allowed)}")
    for required in ("id", "name", "version"):
        if required not in identity:
            _fail("identity", f"missing required field {required!r}")
    pid = check_id(identity["id"], "identity.id")
    if not isinstance(identity["name"], str) or not identity["name"].strip():
        _fail("identity.name", "expected a non-empty string")
    _check_version(identity["version"], "identity.version")
    if "description" in identity and not isinstance(identity["description"], str):
        _fail("identity.description", "expected a string")
    if expected_principal is not None and pid != expected_principal:
        _fail("identity.id", f"manifest id {pid!r} does not match expected {expected_principal!r}")

    compat = manifest.get("harness_compatibility")
    if not isinstance(compat, dict):
        _fail("harness_compatibility", "expected an object")
    if set(compat) - {"contract_versions"}:
        _fail(
            "harness_compatibility",
            f"unknown fields: {sorted(set(compat) - {'contract_versions'})}",
        )
    versions = _check_str_list(
        compat.get("contract_versions"), "harness_compatibility.contract_versions"
    )
    if not any(version in SUPPORTED_HARNESS_CONTRACT_VERSIONS for version in versions):
        supported = ", ".join(repr(v) for v in sorted(SUPPORTED_HARNESS_CONTRACT_VERSIONS))
        raise UnsupportedVersionError(
            f"harness_compatibility.contract_versions: unsupported harness contract versions "
            f"{versions!r}; requires a supported harness contract {supported}"
        )

    modalities = _check_str_list(
        manifest.get("modalities"), "modalities", allowed=SUPPORTED_MODALITIES
    )
    modality_set = set(modalities)

    extensions_raw = manifest.get("extensions", [])
    if not isinstance(extensions_raw, list):
        _fail("extensions", "expected a list")
    extensions = []
    extension_ids: set[str] = set()
    for index, ext in enumerate(extensions_raw):
        parsed = _validate_extension_descriptor(ext, f"extensions[{index}]")
        if parsed["id"] in extension_ids:
            _fail(f"extensions[{index}].id", f"duplicate extension id {parsed['id']!r}")
        extension_ids.add(parsed["id"])
        extensions.append(parsed)

    capabilities_raw = manifest.get("capabilities")
    if not isinstance(capabilities_raw, list) or not capabilities_raw:
        _fail("capabilities", "expected a non-empty list")
    capabilities = []
    capability_ids: set[str] = set()
    capability_purposes: dict[str, set[str]] = {}
    cap_allowed = {
        "id",
        "description",
        "purposes",
        "modalities",
        "trust",
        "disclosure",
        "extension",
    }
    for index, cap in enumerate(capabilities_raw):
        path = f"capabilities[{index}]"
        if not isinstance(cap, dict):
            _fail(path, "expected an object")
        if set(cap) - cap_allowed:
            _fail(path, f"unknown fields: {sorted(set(cap) - cap_allowed)}")
        for required in ("id", "description", "purposes", "modalities", "trust", "disclosure"):
            if required not in cap:
                _fail(path, f"missing required field {required!r}")
        cid = check_id(cap["id"], f"{path}.id")
        if cid in capability_ids:
            _fail(f"{path}.id", f"duplicate capability id {cid!r}")
        capability_ids.add(cid)
        if not isinstance(cap["description"], str) or not cap["description"].strip():
            _fail(f"{path}.description", "expected a non-empty string")
        cap_purposes = _check_str_list(cap["purposes"], f"{path}.purposes", allowed=PURPOSES)
        capability_purposes[cid] = set(cap_purposes)
        cap_modalities = _check_str_list(
            cap["modalities"], f"{path}.modalities", allowed=SUPPORTED_MODALITIES
        )
        unknown_modalities = set(cap_modalities) - modality_set
        if unknown_modalities:
            _fail(
                f"{path}.modalities",
                f"modalities {sorted(unknown_modalities)} are not declared by the principal",
            )
        trust = cap["trust"]
        disclosure = cap["disclosure"]
        if trust not in TRUST_LEVELS:
            _fail(f"{path}.trust", f"unsupported trust level {trust!r}")
        if disclosure not in DISCLOSURE_LEVELS:
            _fail(f"{path}.disclosure", f"unsupported disclosure constraint {disclosure!r}")
        if trust == "public" and disclosure != "public":
            _fail(f"{path}.disclosure", "public trust requires public disclosure")
        if trust != "public" and disclosure == "public":
            _fail(f"{path}.disclosure", f"{trust} trust contradicts public disclosure")
        if "extension" in cap:
            ext_id = check_id(cap["extension"], f"{path}.extension")
            if ext_id not in extension_ids:
                _fail(f"{path}.extension", f"unknown extension {ext_id!r}")
        capabilities.append(dict(cap))

    policies_raw = manifest.get("policies")
    if not isinstance(policies_raw, dict):
        _fail("policies", "expected an object")
    unknown_policies = set(policies_raw) - set(POLICY_KEYS)
    if unknown_policies:
        _fail("policies", f"unknown policy dimensions: {sorted(unknown_policies)}")
    policies = {}
    for key in POLICY_KEYS:
        entry = policies_raw.get(key)
        path = f"policies.{key}"
        if not isinstance(entry, dict):
            _fail(path, "expected an object with independently versioned 'version' and 'reference'")
        if set(entry) - {"version", "reference"}:
            _fail(path, f"unknown fields: {sorted(set(entry) - {'version', 'reference'})}")
        if "version" not in entry or "reference" not in entry:
            _fail(path, "requires both 'version' and 'reference'")
        _check_version(entry["version"], f"{path}.version")
        _check_reference(entry["reference"], f"{path}.reference")
        policies[key] = {"version": entry["version"], "reference": entry["reference"]}

    data_domains = manifest.get("data_domains")
    if not isinstance(data_domains, list) or not data_domains:
        _fail("data_domains", "expected a non-empty list")
    domain_ids: set[str] = set()
    for index, domain_id in enumerate(data_domains):
        safe = check_id(domain_id, f"data_domains[{index}]")
        if safe in domain_ids:
            _fail(f"data_domains[{index}]", f"duplicate data domain {safe!r}")
        domain_ids.add(safe)

    programmes_raw = manifest.get("programmes", [])
    if not isinstance(programmes_raw, list):
        _fail("programmes", "expected a list")
    programmes = []
    programme_ids: set[str] = set()
    for index, programme in enumerate(programmes_raw):
        path = f"programmes[{index}]"
        if not isinstance(programme, dict):
            _fail(path, "expected an object")
        if set(programme) - {"id", "title", "capability", "description"}:
            _fail(
                path,
                f"unknown fields: {sorted(set(programme) - {'id', 'title', 'capability', 'description'})}",
            )
        for required in ("id", "title", "capability"):
            if required not in programme:
                _fail(path, f"missing required field {required!r}")
        prog_id = check_id(programme["id"], f"{path}.id")
        if prog_id in programme_ids:
            _fail(f"{path}.id", f"duplicate programme id {prog_id!r}")
        programme_ids.add(prog_id)
        if not isinstance(programme["title"], str) or not programme["title"].strip():
            _fail(f"{path}.title", "expected a non-empty string")
        if programme["capability"] not in capability_ids:
            _fail(f"{path}.capability", f"unknown capability {programme['capability']!r}")
        if "description" in programme and not isinstance(programme["description"], str):
            _fail(f"{path}.description", "expected a string")
        programmes.append(dict(programme))

    resources = (
        _validate_resources(manifest["resources"], capability_purposes, domain_ids)
        if "resources" in manifest
        else {}
    )
    operations = (
        _validate_operations(manifest["operations"], resources, capability_purposes)
        if "operations" in manifest
        else {}
    )
    if "operations" in manifest and "resources" not in manifest:
        _fail("resources", "operations require declared resources")
    if "completion" in manifest:
        _validate_completion(manifest["completion"], operations)

    scope = manifest.get("execution_scope")
    if not isinstance(scope, dict):
        _fail("execution_scope", "expected an object")
    scope_allowed = {"allowed_executors", "network", "disclosure", "authority_executor"}
    if set(scope) - scope_allowed:
        _fail("execution_scope", f"unknown fields: {sorted(set(scope) - scope_allowed)}")
    for required in ("allowed_executors", "network", "disclosure"):
        if required not in scope:
            _fail("execution_scope", f"missing required field {required!r}")
    executors = _check_str_list(
        scope["allowed_executors"], "execution_scope.allowed_executors", allowed=SUPPORTED_EXECUTORS
    )
    if "broker" not in executors:
        _fail("execution_scope.allowed_executors", "authority executor 'broker' must be allowed")
    if not isinstance(scope["network"], bool):
        _fail("execution_scope.network", "expected a boolean")
    if scope["network"] and "remote_worker" not in executors:
        _fail(
            "execution_scope.network",
            "network access contradicts allowed_executors without 'remote_worker'",
        )
    if scope["disclosure"] not in DISCLOSURE_LEVELS:
        _fail(
            "execution_scope.disclosure",
            f"unsupported disclosure constraint {scope['disclosure']!r}",
        )
    if "authority_executor" in scope:
        auth_exec = scope["authority_executor"]
        if auth_exec not in AUTHORITY_EXECUTORS:
            _fail(
                "execution_scope.authority_executor",
                f"unsupported authority executor {auth_exec!r}; allowed: {sorted(AUTHORITY_EXECUTORS)}",
            )
        if auth_exec not in executors:
            _fail(
                "execution_scope.authority_executor",
                "authority executor must be listed in allowed_executors",
            )

    domain = manifest.get("domain", {})
    if not isinstance(domain, dict):
        _fail("domain", "expected an object")
    _validate_declarative(domain, "domain", banned=DOMAIN_FORBIDDEN_KEYS)
    evaluation_protection = domain.get("evaluation_protection")
    if evaluation_protection is not None:
        path = "domain.evaluation_protection"
        if not isinstance(evaluation_protection, dict):
            _fail(path, "expected an object")
        allowed_ep = {
            "protected_kinds",
            "allowed_purposes",
            "publication_requires_protected_approval",
            "holdout_registry",
            "export_guard",
        }
        if set(evaluation_protection) - allowed_ep:
            _fail(path, f"unknown fields: {sorted(set(evaluation_protection) - allowed_ep)}")
        if "protected_kinds" in evaluation_protection:
            kinds = _check_str_list(
                evaluation_protection["protected_kinds"], f"{path}.protected_kinds"
            )
            for kind in kinds:
                check_id(kind, f"{path}.protected_kinds")
        if "allowed_purposes" in evaluation_protection:
            _check_str_list(
                evaluation_protection["allowed_purposes"],
                f"{path}.allowed_purposes",
                allowed=PURPOSES,
            )
        if "publication_requires_protected_approval" in evaluation_protection and not isinstance(
            evaluation_protection["publication_requires_protected_approval"], bool
        ):
            _fail(f"{path}.publication_requires_protected_approval", "expected a boolean")

    normalized = json.loads(canonical_json(manifest))
    if "extensions" not in normalized:
        normalized["extensions"] = extensions
    if "programmes" not in normalized:
        normalized["programmes"] = programmes
    return normalized


def validate_manifest(
    manifest: Mapping[str, Any], *, expected_principal: str | None = None
) -> dict[str, Any]:
    """Validate a principal manifest with actionable diagnostics; return a JSON copy."""
    return _validate_manifest(manifest, expected_principal=expected_principal)


def manifest_requirements(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Formalise declared manifest fields and runtime compatibility requirements."""
    validated = validate_manifest(manifest)
    completion = validated.get("completion", {})
    return {
        "schema_version": validated["schema_version"],
        "harness_contract_versions": list(validated["harness_compatibility"]["contract_versions"]),
        "supported_schema_versions": sorted(SUPPORTED_MANIFEST_SCHEMA_VERSIONS),
        "supported_harness_contract_versions": sorted(SUPPORTED_HARNESS_CONTRACT_VERSIONS),
        "required_fields": list(MANIFEST_REQUIRED_FIELDS),
        "optional_fields": list(MANIFEST_OPTIONAL_FIELDS),
        "capability_ids": sorted(capability["id"] for capability in validated["capabilities"]),
        "resource_ids": sorted(resource["id"] for resource in validated.get("resources", [])),
        "operation_ids": sorted(operation["id"] for operation in validated.get("operations", [])),
        "completion_condition_ids": sorted(
            condition["id"] for condition in completion.get("conditions", [])
        ),
        "extension_ids": sorted(extension["id"] for extension in validated.get("extensions", [])),
        "policy_versions": {key: validated["policies"][key]["version"] for key in POLICY_KEYS},
        "modalities": list(validated["modalities"]),
        "data_domains": list(validated["data_domains"]),
        "execution_scope": dict(validated["execution_scope"]),
    }


def supported_contract_matrix() -> dict[str, Any]:
    """Return the runtime-supported principal contract matrix."""
    return {
        "harness_contract_versions": sorted(SUPPORTED_HARNESS_CONTRACT_VERSIONS),
        "manifest_schema_versions": sorted(SUPPORTED_MANIFEST_SCHEMA_VERSIONS),
        "required_fields": list(MANIFEST_REQUIRED_FIELDS),
        "optional_fields": list(MANIFEST_OPTIONAL_FIELDS),
        "modalities": sorted(SUPPORTED_MODALITIES),
        "purposes": sorted(PURPOSES),
        "trust_levels": sorted(TRUST_LEVELS),
        "disclosure_levels": sorted(DISCLOSURE_LEVELS),
        "resource_kinds": sorted(RESOURCE_CONTRACT_KINDS),
        "actions": sorted(ACTIONS),
        "operation_budget_keys": sorted(OPERATION_BUDGET_KEYS),
        "completion_condition_kinds": sorted(COMPLETION_CONDITION_KINDS),
        "extension_kinds": sorted(EXTENSION_KINDS),
        "supported_executors": sorted(SUPPORTED_EXECUTORS),
    }


def inventory_principal_contracts(manifests: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Inventory active principal manifests and their contract requirements."""
    entries = []
    for manifest in manifests:
        validated = validate_manifest(manifest)
        requirements = manifest_requirements(validated)
        entries.append(
            {
                "principal": validated["identity"]["id"],
                "identity_version": validated["identity"]["version"],
                "schema_version": validated["schema_version"],
                "harness_contract_versions": requirements["harness_contract_versions"],
                "policy_versions": requirements["policy_versions"],
                "capability_ids": requirements["capability_ids"],
                "resource_ids": requirements["resource_ids"],
                "operation_ids": requirements["operation_ids"],
                "completion_condition_ids": requirements["completion_condition_ids"],
                "extension_ids": requirements["extension_ids"],
                "manifest_digest": digest_object(validated),
            }
        )
    return sorted(entries, key=lambda entry: entry["principal"])


def load_manifest_inventory(paths: Iterable[str | Path]) -> list[dict[str, Any]]:
    """Load principal manifest files from disk and return their contract inventory."""
    loaded = []
    for raw_path in paths:
        path = Path(raw_path)
        with path.open(encoding="utf-8") as handle:
            loaded.append(validate_manifest(json.load(handle)))
    return inventory_principal_contracts(loaded)


def _validate_execution_extension(ext: Any, path: str) -> dict[str, Any]:
    return _validate_extension_descriptor(ext, path)


def assert_authority_component(component: Mapping[str, Any]) -> dict[str, Any]:
    """Reject unsupported executors and executable extensions in authority components."""
    if not isinstance(component, Mapping):
        raise ValidationError("authority component: expected an object")
    allowed = {"name", "executor", "extensions", "load_extension_code"}
    unknown = set(component) - allowed
    if unknown:
        raise ValidationError(f"authority component: unknown fields {sorted(unknown)}")
    name = component.get("name")
    if name not in AUTHORITY_COMPONENTS:
        raise ValidationError(
            f"authority component: unsupported component {name!r}; "
            f"allowed: {sorted(AUTHORITY_COMPONENTS)}"
        )
    executor = component.get("executor", "broker")
    if executor not in AUTHORITY_EXECUTORS:
        raise ValidationError(
            f"authority component {name!r}: unsupported executor {executor!r}; "
            f"privileged authority must run on {sorted(AUTHORITY_EXECUTORS)}"
        )
    if component.get("load_extension_code"):
        raise ValidationError(
            f"authority component {name!r}: loading programme extension code is prohibited"
        )
    extensions = component.get("extensions", [])
    if not isinstance(extensions, list):
        raise ValidationError(f"authority component {name!r}: extensions must be a list")
    for index, ext in enumerate(extensions):
        _validate_execution_extension(ext, f"authority component {name!r}.extensions[{index}]")
    return {"name": name, "executor": executor}


# ---------------------------------------------------------------------------
# Manifest registry


def register_principal(store: Store, manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and register a principal manifest immutably."""
    validated = validate_manifest(manifest)
    pid = validated["identity"]["id"]
    if store.has_record(pid, "principals", pid):
        existing = store.get_record(pid, "principals", pid)
        if existing != validated:
            raise Conflict(f"principal {pid!r} is already registered with a different manifest")
        return existing
    record = store.put_record(pid, "principals", pid, validated)
    store.append_event(
        pid,
        "principal_registered",
        {
            "manifest_digest": digest_object(record),
            "version": validated["identity"]["version"],
            "harness_contract": HARNESS_CONTRACT_VERSION,
        },
        actor=pid,
    )
    return record


def load_principal(store: Store, principal_id: str) -> dict[str, Any]:
    """Load and re-validate a registered principal manifest."""
    check_id(principal_id, "principal id")
    record = store.get_record(principal_id, "principals", principal_id)
    return validate_manifest(record, expected_principal=principal_id)


def discover_principals(store: Store) -> list[dict[str, Any]]:
    """Return every registered principal manifest found in the store."""
    manifests = []
    for pid in store.principal_ids():
        if pid == AUDIT_PRINCIPAL:
            continue
        if store.has_record(pid, "principals", pid):
            manifests.append(load_principal(store, pid))
    return sorted(manifests, key=lambda item: item["identity"]["id"])


def policy_versions(manifest: Mapping[str, Any]) -> dict[str, str]:
    """Return the independent version of each principal policy dimension."""
    validated = validate_manifest(manifest)
    return {key: validated["policies"][key]["version"] for key in POLICY_KEYS}


# ---------------------------------------------------------------------------
# Credentials and opaque sessions


class AuthContext:
    """Opaque proof of authentication for one broker instance."""

    __slots__ = ("_issuer", "actor", "credential_id", "principal")

    def __init__(self, principal: str, actor: str, credential_id: str, *, _issuer: object):
        self.principal = principal
        self.actor = actor
        self.credential_id = credential_id
        self._issuer = _issuer

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"AuthContext(principal={self.principal!r}, actor={self.actor!r})"


def _credential_digest(principal_id: str, credential_id: str, secret: str) -> str:
    return sha256_hex(f"ildivino-credential-v1|{principal_id}|{credential_id}|{secret}")


def register_credential(
    store: Store,
    principal_id: str,
    credential_id: str,
    secret: str,
    *,
    kind: str = "api_key",
    created_at: str | None = None,
) -> dict[str, Any]:
    """Provision a principal-scoped credential without ever returning its value."""
    check_id(principal_id, "principal id")
    check_id(credential_id, "credential id")
    if not store.has_record(principal_id, "principals", principal_id):
        raise ValidationError(f"principal {principal_id!r} is not registered")
    if not isinstance(secret, str) or not secret:
        raise ValidationError("credential secret must be a non-empty string")
    if not isinstance(kind, str) or not kind:
        raise ValidationError("credential kind must be a non-empty string")
    timestamp = created_at or utc_now()
    _check_timestamp(timestamp, "created_at")
    record = {
        "schema_version": 1,
        "credential_id": credential_id,
        "principal": principal_id,
        "kind": kind,
        "secret_digest": _credential_digest(principal_id, credential_id, secret),
        "created_at": timestamp,
    }
    stored = store.put_record(principal_id, _CREDENTIAL_KIND, credential_id, record)
    return _credential_metadata(stored)


def _credential_metadata(record: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "credential_id": record["credential_id"],
        "principal": record["principal"],
        "kind": record["kind"],
        "created_at": record["created_at"],
    }


def credential_metadata(store: Store, principal_id: str, credential_id: str) -> dict[str, Any]:
    """Return credential metadata only; the secret digest is never exposed."""
    check_id(principal_id, "principal id")
    check_id(credential_id, "credential id")
    record = store.get_record(principal_id, _CREDENTIAL_KIND, credential_id)
    return _credential_metadata(record)


def _verify_credential(store: Store, principal_id: str, credential_id: str, secret: str) -> bool:
    try:
        record = store.get_record(principal_id, _CREDENTIAL_KIND, credential_id)
    except (NotFound, ValidationError):
        return False
    if record.get("principal") != principal_id:
        return False
    expected = record.get("secret_digest")
    if not isinstance(expected, str) or not isinstance(secret, str):
        return False
    actual = _credential_digest(principal_id, credential_id, secret)
    return hmac.compare_digest(expected, actual)


def append_denial(
    store: Store,
    *,
    actor: str,
    effective_principal: str | None,
    action: str,
    purpose: str | None,
    reason: str,
    policy_version: str,
    target_principal: str | None = None,
    resource_kind: str | None = None,
    timestamp: str | None = None,
) -> str:
    """Record protected denial evidence in the central audit ledger."""
    correlation_id = uuid.uuid4().hex
    data = {
        "correlation_id": correlation_id,
        "actor": actor,
        "effective_principal": effective_principal,
        "action": action,
        "purpose": purpose,
        "decision": "deny",
        "reason": reason,
        "policy_version": policy_version,
        "target_principal": target_principal,
        "resource_kind": resource_kind,
    }
    store.append_event(
        AUDIT_PRINCIPAL,
        DENIAL_EVENT,
        data,
        actor=actor or "anonymous",
        timestamp=timestamp or utc_now(),
    )
    return correlation_id


def denial_events(store: Store) -> list[dict[str, Any]]:
    """Return protected denial events for an authorized auditor or verifier."""
    return store.read_events(AUDIT_PRINCIPAL, DENIAL_EVENT)


def read_denials(
    store: Store,
    *,
    reason: str | None = None,
    correlation_id: str | None = None,
    action: str | None = None,
) -> list[dict[str, Any]]:
    events = []
    for event in denial_events(store):
        data = event.get("data", {})
        if reason is not None and data.get("reason") != reason:
            continue
        if correlation_id is not None and data.get("correlation_id") != correlation_id:
            continue
        if action is not None and data.get("action") != action:
            continue
        events.append(event)
    return events


def _policy_version_for(store: Store, principal_id: str | None) -> str:
    if not isinstance(principal_id, str):
        return "unregistered"
    try:
        check_id(principal_id, "principal id")
        if store.has_record(principal_id, "principals", principal_id):
            manifest = store.get_record(principal_id, "principals", principal_id)
            return "policies:" + digest_object(manifest.get("policies", {}))
    except (ValidationError, NotFound):
        pass
    return "unregistered"


def _evaluation_protection(store: Store, owner: str) -> tuple[frozenset[str], frozenset[str]]:
    try:
        if store.has_record(owner, "principals", owner):
            manifest = store.get_record(owner, "principals", owner)
            domain = manifest.get("domain") or {}
            policy = domain.get("evaluation_protection") if isinstance(domain, dict) else None
            if isinstance(policy, dict):
                kinds = frozenset(policy.get("protected_kinds", sorted(DEFAULT_PROTECTED_KINDS)))
                purposes = frozenset(
                    policy.get("allowed_purposes", sorted(DEFAULT_PROTECTED_ALLOWED_PURPOSES))
                )
                return kinds, purposes
    except (ValidationError, NotFound):
        pass
    return DEFAULT_PROTECTED_KINDS, DEFAULT_PROTECTED_ALLOWED_PURPOSES


# ---------------------------------------------------------------------------
# Broker


def _sanitize_log_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]"
            if str(key).lower() in _SENSITIVE_LOG_KEYS
            else _sanitize_log_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_sanitize_log_value(item) for item in value]
    return value


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class PrincipalBroker:
    """Deny-by-default authorization broker over principal-scoped assets."""

    def __init__(self, store: Store, *, executor: str = "broker"):
        self.store = store
        authority = assert_authority_component({"name": "broker", "executor": executor})
        self.executor = authority["executor"]
        self._issuer = object()

    # -- clock and audit -------------------------------------------------
    def _now(self, now: str | None) -> str:
        return _check_timestamp(now, "now") if now is not None else utc_now()

    def _require_session(
        self,
        session: Any,
        *,
        action: str,
        purpose: str | None = None,
        target_principal: str | None = None,
        resource_kind: str | None = None,
        timestamp: str,
    ) -> AuthContext:
        if isinstance(session, AuthContext) and session._issuer is self._issuer:
            try:
                load_principal(self.store, session.principal)
            except (ValidationError, NotFound):
                self._deny(
                    actor=session.actor,
                    effective_principal=session.principal,
                    action=action,
                    purpose=purpose,
                    reason="manifest_incompatible",
                    target_principal=session.principal,
                    resource_kind=resource_kind,
                    timestamp=timestamp,
                )
            return session
        self._deny(
            actor="anonymous",
            effective_principal=None,
            action=action,
            purpose=purpose,
            reason="unauthenticated",
            target_principal=target_principal,
            resource_kind=resource_kind,
            timestamp=timestamp,
        )

    def _deny(
        self,
        *,
        actor: str,
        effective_principal: str | None,
        action: str,
        purpose: str | None,
        reason: str,
        target_principal: str | None,
        resource_kind: str | None,
        timestamp: str,
    ) -> NoReturn:
        correlation_id = append_denial(
            self.store,
            actor=actor,
            effective_principal=effective_principal,
            action=action,
            purpose=purpose,
            reason=reason,
            policy_version=_policy_version_for(self.store, effective_principal),
            target_principal=target_principal,
            resource_kind=resource_kind,
            timestamp=timestamp,
        )
        raise PrincipalAccessDenied(reason, correlation_id)

    def _policy_deny(
        self,
        session: AuthContext,
        *,
        action: str,
        purpose: str | None,
        reason: str,
        target_principal: str | None = None,
        resource_kind: str | None = None,
        timestamp: str,
    ) -> NoReturn:
        self._deny(
            actor=session.actor,
            effective_principal=session.principal,
            action=action,
            purpose=purpose,
            reason=reason,
            target_principal=target_principal,
            resource_kind=resource_kind,
            timestamp=timestamp,
        )

    # -- authentication --------------------------------------------------
    def authenticate(
        self, principal_id: str, credential_id: str, secret: str, *, now: str | None = None
    ) -> AuthContext:
        timestamp = self._now(now)
        valid_ids = True
        try:
            check_id(principal_id, "principal id")
            check_id(credential_id, "credential id")
        except ValidationError:
            valid_ids = False
        registered = valid_ids and self.store.has_record(principal_id, "principals", principal_id)
        if (
            not valid_ids
            or not registered
            or not _verify_credential(self.store, principal_id, credential_id, secret)
        ):
            self._deny(
                actor="anonymous",
                effective_principal=None,
                action="authenticate",
                purpose=None,
                reason="authentication_failed",
                target_principal=principal_id if valid_ids else None,
                resource_kind=_CREDENTIAL_KIND,
                timestamp=timestamp,
            )
        try:
            load_principal(self.store, principal_id)
        except (ValidationError, NotFound):
            self._deny(
                actor=principal_id,
                effective_principal=principal_id,
                action="authenticate",
                purpose=None,
                reason="manifest_incompatible",
                target_principal=principal_id,
                resource_kind="principals",
                timestamp=timestamp,
            )
        return AuthContext(
            principal=principal_id,
            actor=principal_id,
            credential_id=credential_id,
            _issuer=self._issuer,
        )

    # -- grants ----------------------------------------------------------
    def _latest_grants(self, owner: str) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for record in self.store.list_records(owner, "grants"):
            gid = record.get("grant_id")
            if not isinstance(gid, str):
                continue
            if gid not in latest or record.get("version", 0) > latest[gid].get("version", 0):
                latest[gid] = record
        return latest

    def _withdrawals(self, owner: str) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for record in self.store.list_records(owner, "grant_withdrawals"):
            grouped.setdefault(record["grant_id"], []).append(record)
        return grouped

    def _authorize(
        self,
        session: AuthContext,
        owner: str,
        action: str,
        purpose: str,
        *,
        resource_kind: str,
        protected_kind: str | None = None,
        rid: str | None = None,
        timestamp: str,
    ) -> dict[str, Any]:
        if action not in ACTIONS:
            self._policy_deny(
                session,
                action=action,
                purpose=purpose,
                reason="unsupported_action",
                target_principal=owner,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        if purpose not in PURPOSES:
            self._policy_deny(
                session,
                action=action,
                purpose=purpose,
                reason="invalid_purpose",
                target_principal=owner,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        if owner == AUDIT_PRINCIPAL:
            self._policy_deny(
                session,
                action=action,
                purpose=purpose,
                reason="reserved_principal",
                target_principal=owner,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        grants = self._latest_grants(owner)
        withdrawals = self._withdrawals(owner)
        eligible: list[dict[str, Any]] = []
        refusal_reasons: set[str] = set()
        for grant in grants.values():
            if grant.get("grantee") != session.principal:
                continue
            if action not in grant.get("actions", []):
                continue
            if purpose not in grant.get("purposes", []):
                continue
            kinds = grant.get("resource_kinds", [])
            if "all" not in kinds and resource_kind not in kinds:
                continue
            resource_ids = grant.get("resource_ids") or []
            if resource_ids and (rid is None or rid not in resource_ids):
                continue
            gid = grant["grant_id"]
            if any(item["effective_at"] <= timestamp for item in withdrawals.get(gid, [])):
                refusal_reasons.add("withdrawn")
                continue
            if timestamp < grant["effective_at"]:
                refusal_reasons.add("not_yet_effective")
                continue
            expires_at = grant.get("expires_at")
            if expires_at is not None and timestamp >= expires_at:
                refusal_reasons.add("expired")
                continue
            eligible.append(grant)
        if not eligible:
            if "withdrawn" in refusal_reasons:
                reason = "withdrawn"
            elif "expired" in refusal_reasons:
                reason = "expired"
            elif "not_yet_effective" in refusal_reasons:
                reason = "not_yet_effective"
            else:
                reason = "not_authorized"
            self._policy_deny(
                session,
                action=action,
                purpose=purpose,
                reason=reason,
                target_principal=owner,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        kind_for_protection = protected_kind or resource_kind
        protected_kinds, allowed_purposes = _evaluation_protection(self.store, owner)
        if kind_for_protection in protected_kinds and purpose not in allowed_purposes:
            eligible = [grant for grant in eligible if grant.get("allow_protected")]
            if not eligible:
                self._policy_deny(
                    session,
                    action=action,
                    purpose=purpose,
                    reason="protected_asset",
                    target_principal=owner,
                    resource_kind=resource_kind,
                    timestamp=timestamp,
                )
        return eligible[0]

    def grant_permission(
        self,
        session: Any,
        grantee: str,
        *,
        purposes: Iterable[str],
        actions: Iterable[str],
        resource_kinds: Iterable[str],
        resource_ids: Iterable[str] | None = None,
        grant_id: str | None = None,
        effective_at: str | None = None,
        expires_at: str | None = None,
        allow_protected: bool = False,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="withdraw",
            purpose=None,
            resource_kind="grants",
            timestamp=timestamp,
        )
        owner = session.principal
        grantee_id = check_id(grantee, "grantee")
        if grantee_id == AUDIT_PRINCIPAL:
            raise ValidationError("grants cannot target the reserved audit principal")
        if not self.store.has_record(grantee_id, "principals", grantee_id):
            raise ValidationError(f"grantee {grantee_id!r} is not a registered principal")
        purpose_list = _check_str_list(list(purposes), "purposes", allowed=PURPOSES)
        action_list = _check_str_list(list(actions), "actions", allowed=ACTIONS)
        kind_list = _check_str_list(list(resource_kinds), "resource_kinds", allowed=RESOURCE_KINDS)
        ids_list: list[str] = []
        if resource_ids is not None:
            for index, item in enumerate(resource_ids):
                if not isinstance(item, str) or not _RESOURCE_ID.match(item):
                    _fail(f"resource_ids[{index}]", "expected a resource identifier")
                if item in ids_list:
                    _fail(f"resource_ids[{index}]", f"duplicate resource id {item!r}")
                ids_list.append(item)
        if "all" in kind_list and len(kind_list) > 1:
            _fail("resource_kinds", "'all' cannot be combined with specific resource kinds")
        if not isinstance(allow_protected, bool):
            _fail("allow_protected", "expected a boolean")
        effective = _check_timestamp(effective_at, "effective_at") if effective_at else timestamp
        expires = _check_timestamp(expires_at, "expires_at") if expires_at else None
        if expires is not None and expires <= effective:
            _fail("expires_at", "expiry must be after the grant effective time")
        if grant_id is None:
            seed = {
                "owner": owner,
                "grantee": grantee_id,
                "purposes": purpose_list,
                "actions": action_list,
                "resource_kinds": kind_list,
                "resource_ids": ids_list,
                "allow_protected": allow_protected,
            }
            grant_id = f"grant-{sha256_hex(canonical_json(seed))[:16]}"
        else:
            grant_id = check_id(grant_id, "grant id")
        if len(grant_id) + 4 > 80:
            _fail("grant_id", "grant id is too long for versioned record identifiers")
        record = {
            "schema_version": 1,
            "grant_id": grant_id,
            "version": 1,
            "owner": owner,
            "grantee": grantee_id,
            "purposes": purpose_list,
            "actions": action_list,
            "resource_kinds": kind_list,
            "resource_ids": ids_list,
            "allow_protected": allow_protected,
            "effective_at": effective,
            "expires_at": expires,
            "issued_by": owner,
            "issued_at": timestamp,
        }
        rid = _grant_record_id(grant_id, 1)
        stored = self.store.put_record(owner, "grants", rid, record)
        self.store.append_event(
            owner,
            "permission_granted",
            {
                "grant_id": grant_id,
                "version": 1,
                "grantee": grantee_id,
                "purposes": purpose_list,
                "actions": action_list,
                "resource_kinds": kind_list,
                "allow_protected": allow_protected,
                "effective_at": effective,
                "expires_at": expires,
            },
            actor=session.principal,
            timestamp=timestamp,
        )
        return stored

    def revise_grant(
        self,
        session: Any,
        grant_id: str,
        *,
        purposes: Iterable[str] | None = None,
        actions: Iterable[str] | None = None,
        resource_kinds: Iterable[str] | None = None,
        resource_ids: Iterable[str] | None = None,
        expires_at: str | None = None,
        allow_protected: bool | None = None,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="withdraw",
            purpose=None,
            resource_kind="grants",
            timestamp=timestamp,
        )
        owner = session.principal
        gid = check_id(grant_id, "grant id")
        previous = self._latest_grants(owner).get(gid)
        if previous is None:
            raise NotFound(f"grant {gid}")
        if len(gid) + 4 > 80:
            _fail("grant_id", "grant id is too long for versioned record identifiers")
        record = dict(previous)
        record["version"] = previous["version"] + 1
        record["issued_at"] = timestamp
        record["effective_at"] = timestamp
        if purposes is not None:
            record["purposes"] = _check_str_list(list(purposes), "purposes", allowed=PURPOSES)
        if actions is not None:
            record["actions"] = _check_str_list(list(actions), "actions", allowed=ACTIONS)
        if resource_kinds is not None:
            kinds = _check_str_list(list(resource_kinds), "resource_kinds", allowed=RESOURCE_KINDS)
            if "all" in kinds and len(kinds) > 1:
                _fail("resource_kinds", "'all' cannot be combined with specific resource kinds")
            record["resource_kinds"] = kinds
        if resource_ids is not None:
            ids_list: list[str] = []
            for index, item in enumerate(resource_ids):
                if not isinstance(item, str) or not _RESOURCE_ID.match(item):
                    _fail(f"resource_ids[{index}]", "expected a resource identifier")
                if item in ids_list:
                    _fail(f"resource_ids[{index}]", f"duplicate resource id {item!r}")
                ids_list.append(item)
            record["resource_ids"] = ids_list
        if expires_at is not None:
            expires = _check_timestamp(expires_at, "expires_at")
            if expires <= timestamp:
                _fail("expires_at", "expiry must be after the revision effective time")
            record["expires_at"] = expires
        if allow_protected is not None:
            if not isinstance(allow_protected, bool):
                _fail("allow_protected", "expected a boolean")
            record["allow_protected"] = allow_protected
        rid = _grant_record_id(gid, record["version"])
        stored = self.store.put_record(owner, "grants", rid, record)
        self.store.append_event(
            owner,
            "permission_revised",
            {
                "grant_id": gid,
                "version": record["version"],
                "grantee": record["grantee"],
                "purposes": record["purposes"],
                "actions": record["actions"],
                "resource_kinds": record["resource_kinds"],
                "allow_protected": record["allow_protected"],
            },
            actor=session.principal,
            timestamp=timestamp,
        )
        return stored

    def withdraw_grant(
        self,
        session: Any,
        grant_id: str,
        *,
        effective_at: str | None = None,
        reason: str = "",
        derivative_disposition: str = "quarantine",
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="withdraw",
            purpose=None,
            resource_kind="grants",
            timestamp=timestamp,
        )
        owner = session.principal
        gid = check_id(grant_id, "grant id")
        if gid not in self._latest_grants(owner):
            raise NotFound(f"grant {gid}")
        effective = _check_timestamp(effective_at, "effective_at") if effective_at else timestamp
        if not isinstance(reason, str) or len(reason) > 500:
            _fail("reason", "expected a string of at most 500 characters")
        if derivative_disposition not in DERIVATIVE_DISPOSITIONS:
            _fail(
                "derivative_disposition",
                f"unsupported disposition {derivative_disposition!r}; "
                f"allowed: {sorted(DERIVATIVE_DISPOSITIONS)}",
            )
        existing = self.store.list_records(owner, "grant_withdrawals")
        count = sum(1 for item in existing if item.get("grant_id") == gid) + 1
        record = {
            "schema_version": 1,
            "withdrawal_id": f"{gid}-w{count}",
            "grant_id": gid,
            "owner": owner,
            "effective_at": effective,
            "recorded_at": timestamp,
            "reason": reason,
            "derivative_disposition": derivative_disposition,
            "withdrawn_by": session.principal,
        }
        rid = f"{gid}-w{count}"
        stored = self.store.put_record(owner, "grant_withdrawals", rid, record)
        self.store.append_event(
            owner,
            "permission_withdrawn",
            {
                "grant_id": gid,
                "withdrawal_id": rid,
                "effective_at": effective,
                "reason": reason,
                "derivative_disposition": derivative_disposition,
            },
            actor=session.principal,
            timestamp=timestamp,
        )
        return stored

    def list_grants(
        self, session: Any, *, grant_id: str | None = None, now: str | None = None
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="withdraw",
            purpose=None,
            resource_kind="grants",
            timestamp=timestamp,
        )
        records = self.store.list_records(session.principal, "grants")
        if grant_id is not None:
            records = [item for item in records if item.get("grant_id") == grant_id]
        return sorted(records, key=lambda item: (item.get("grant_id", ""), item.get("version", 0)))

    def list_withdrawals(
        self, session: Any, *, grant_id: str | None = None, now: str | None = None
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="withdraw",
            purpose=None,
            resource_kind="grants",
            timestamp=timestamp,
        )
        records = self.store.list_records(session.principal, "grant_withdrawals")
        if grant_id is not None:
            records = [item for item in records if item.get("grant_id") == grant_id]
        return sorted(records, key=lambda item: item.get("withdrawal_id", ""))

    # -- records and blobs ----------------------------------------------
    def write_record(
        self,
        session: Any,
        kind: str,
        rid: str,
        data: Mapping[str, Any],
        *,
        purpose: str,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="write", purpose=purpose, resource_kind="records", timestamp=timestamp
        )
        kind_id = check_id(kind, "record kind")
        rid_id = check_id(rid, "record id")
        self._authorize(
            session,
            session.principal,
            "write",
            purpose,
            resource_kind="records",
            protected_kind=kind_id,
            rid=rid_id,
            timestamp=timestamp,
        )
        if not isinstance(data, Mapping):
            raise ValidationError("record data must be an object")
        record = json.loads(canonical_json(dict(data)))
        return self.store.put_record(session.principal, kind_id, rid_id, record)

    def read_record(
        self,
        session: Any,
        owner: str,
        kind: str,
        rid: str,
        *,
        purpose: str,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        owner_id = check_id(owner, "principal id")
        kind_id = check_id(kind, "record kind")
        rid_id = check_id(rid, "record id")
        session = self._require_session(
            session,
            action="read",
            purpose=purpose,
            target_principal=owner_id,
            resource_kind="records",
            timestamp=timestamp,
        )
        self._authorize(
            session,
            owner_id,
            "read",
            purpose,
            resource_kind="records",
            protected_kind=kind_id,
            rid=rid_id,
            timestamp=timestamp,
        )
        return self.store.get_record(owner_id, kind_id, rid_id)

    def list_records(
        self,
        session: Any,
        owner: str,
        kind: str,
        *,
        purpose: str,
        now: str | None = None,
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        owner_id = check_id(owner, "principal id")
        kind_id = check_id(kind, "record kind")
        session = self._require_session(
            session,
            action="list",
            purpose=purpose,
            target_principal=owner_id,
            resource_kind="records",
            timestamp=timestamp,
        )
        self._authorize(
            session,
            owner_id,
            "list",
            purpose,
            resource_kind="records",
            protected_kind=kind_id,
            timestamp=timestamp,
        )
        return self.store.list_records(owner_id, kind_id)

    def store_blob(
        self, session: Any, data: bytes | str, *, purpose: str, now: str | None = None
    ) -> str:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="write", purpose=purpose, resource_kind="blobs", timestamp=timestamp
        )
        self._authorize(
            session,
            session.principal,
            "write",
            purpose,
            resource_kind="blobs",
            protected_kind="blobs",
            timestamp=timestamp,
        )
        return self.store.put_blob(session.principal, data)

    def read_blob(
        self,
        session: Any,
        owner: str,
        digest: str,
        *,
        purpose: str,
        now: str | None = None,
    ) -> bytes:
        timestamp = self._now(now)
        owner_id = check_id(owner, "principal id")
        digest_id = check_digest(digest)
        session = self._require_session(
            session,
            action="read",
            purpose=purpose,
            target_principal=owner_id,
            resource_kind="blobs",
            timestamp=timestamp,
        )
        self._authorize(
            session,
            owner_id,
            "read",
            purpose,
            resource_kind="blobs",
            protected_kind="blobs",
            rid=digest_id,
            timestamp=timestamp,
        )
        return self.store.get_blob(owner_id, digest_id)

    def fingerprint_lookup(
        self, session: Any, digest: str, *, purpose: str, now: str | None = None
    ) -> dict[str, Any]:
        """Look up a digest only within the caller's own scope.

        A foreign principal's digest and an absent digest return the same shape
        and values; neither reveals foreign membership or deduplication.
        """
        timestamp = self._now(now)
        digest_id = check_digest(digest)
        session = self._require_session(
            session,
            action="lookup",
            purpose=purpose,
            resource_kind="blobs",
            timestamp=timestamp,
        )
        self._authorize(
            session,
            session.principal,
            "lookup",
            purpose,
            resource_kind="blobs",
            protected_kind="blobs",
            rid=digest_id,
            timestamp=timestamp,
        )
        found = self.store.has_blob(session.principal, digest_id)
        reference = (
            {"kind": "blobs", "owner": session.principal, "digest": digest_id} if found else None
        )
        return {"found": found, "reference": reference}

    # -- cache and index -------------------------------------------------
    def _cache_record_id(
        self, principal: str, key: str, purpose: str, recipe: str, inputs: str
    ) -> str:
        seed = {
            "principal": principal,
            "key": key,
            "purpose": purpose,
            "recipe_version": recipe,
            "input_version": inputs,
        }
        return "cache-" + sha256_hex(canonical_json(seed))[:24]

    def cache_put(
        self,
        session: Any,
        key: str,
        value: Any,
        *,
        purpose: str,
        recipe_version: str = "1",
        input_version: str = "1",
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="cache", purpose=purpose, resource_kind="cache", timestamp=timestamp
        )
        if not isinstance(key, str) or not key:
            raise ValidationError("cache key must be a non-empty string")
        if not isinstance(recipe_version, str) or not recipe_version:
            raise ValidationError("recipe_version must be a non-empty string")
        if not isinstance(input_version, str) or not input_version:
            raise ValidationError("input_version must be a non-empty string")
        self._authorize(
            session,
            session.principal,
            "cache",
            purpose,
            resource_kind="cache",
            protected_kind="cache",
            timestamp=timestamp,
        )
        rid = self._cache_record_id(session.principal, key, purpose, recipe_version, input_version)
        record = {
            "schema_version": 1,
            "owner": session.principal,
            "key": key,
            "purpose": purpose,
            "recipe_version": recipe_version,
            "input_version": input_version,
            "value": json.loads(canonical_json(value)),
        }
        return self.store.put_record(session.principal, "cache_entries", rid, record)

    def cache_get(
        self,
        session: Any,
        key: str,
        *,
        purpose: str,
        recipe_version: str = "1",
        input_version: str = "1",
        now: str | None = None,
    ) -> dict[str, Any] | None:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="cache", purpose=purpose, resource_kind="cache", timestamp=timestamp
        )
        if not isinstance(key, str) or not key:
            raise ValidationError("cache key must be a non-empty string")
        if not isinstance(recipe_version, str) or not recipe_version:
            raise ValidationError("recipe_version must be a non-empty string")
        if not isinstance(input_version, str) or not input_version:
            raise ValidationError("input_version must be a non-empty string")
        self._authorize(
            session,
            session.principal,
            "cache",
            purpose,
            resource_kind="cache",
            protected_kind="cache",
            timestamp=timestamp,
        )
        rid = self._cache_record_id(session.principal, key, purpose, recipe_version, input_version)
        if not self.store.has_record(session.principal, "cache_entries", rid):
            return None
        return self.store.get_record(session.principal, "cache_entries", rid)

    def index_add(
        self,
        session: Any,
        entry_id: str,
        content: str,
        *,
        purpose: str,
        metadata: Mapping[str, Any] | None = None,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="index", purpose=purpose, resource_kind="index", timestamp=timestamp
        )
        rid = check_id(entry_id, "index entry id")
        if not isinstance(content, str) or not content:
            raise ValidationError("index content must be a non-empty string")
        meta = dict(metadata or {})
        _validate_declarative(meta, "metadata", banned=DOMAIN_FORBIDDEN_KEYS)
        self._authorize(
            session,
            session.principal,
            "index",
            purpose,
            resource_kind="index",
            protected_kind="index",
            rid=rid,
            timestamp=timestamp,
        )
        record = {
            "schema_version": 1,
            "owner": session.principal,
            "entry_id": rid,
            "purpose": purpose,
            "content": content,
            "metadata": meta,
        }
        return self.store.put_record(session.principal, "index_entries", rid, record)

    def index_search(
        self,
        session: Any,
        query: str,
        *,
        purpose: str,
        limit: int = 10,
        now: str | None = None,
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="search", purpose=purpose, resource_kind="index", timestamp=timestamp
        )
        if not isinstance(query, str) or not query.strip():
            raise ValidationError("search query must be a non-empty string")
        if not isinstance(limit, int) or limit < 1:
            raise ValidationError("limit must be a positive integer")
        self._authorize(
            session,
            session.principal,
            "search",
            purpose,
            resource_kind="index",
            protected_kind="index",
            timestamp=timestamp,
        )
        query_tokens = _tokenize(query)
        scored = []
        for record in self.store.list_records(session.principal, "index_entries"):
            if record.get("purpose") != purpose:
                continue
            overlap = len(query_tokens & _tokenize(record.get("content", "")))
            if overlap:
                scored.append(
                    {
                        "entry_id": record["entry_id"],
                        "content": record["content"],
                        "metadata": record["metadata"],
                        "score": overlap,
                    }
                )
        scored.sort(key=lambda item: (-item["score"], item["entry_id"]))
        return scored[:limit]

    # -- scratch (temp files) -------------------------------------------
    _SCRATCH_RID = "state"

    def _scratch_state(self, owner: str) -> dict[str, Any]:
        if not self.store.has_record(owner, "scratch", self._SCRATCH_RID):
            return {"schema_version": 1, "owner": owner, "files": {}}
        return self.store.get_record(owner, "scratch", self._SCRATCH_RID)

    def scratch_write(
        self,
        session: Any,
        name: str,
        data: bytes | str,
        *,
        purpose: str,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="scratch", purpose=purpose, resource_kind="scratch", timestamp=timestamp
        )
        check_id(name, "scratch name")
        self._authorize(
            session,
            session.principal,
            "scratch",
            purpose,
            resource_kind="scratch",
            protected_kind="scratch",
            timestamp=timestamp,
        )
        digest = self.store.put_blob(session.principal, data)
        state = self._scratch_state(session.principal)
        files = dict(state.get("files", {}))
        files[name] = {"digest": digest, "purpose": purpose, "written_at": timestamp}
        updated = {
            "schema_version": 1,
            "owner": session.principal,
            "files": files,
        }
        self.store.put_record(
            session.principal, "scratch", self._SCRATCH_RID, updated, immutable=False
        )
        return {"name": name, "digest": digest}

    def scratch_read(
        self, session: Any, name: str, *, purpose: str, now: str | None = None
    ) -> bytes:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="scratch", purpose=purpose, resource_kind="scratch", timestamp=timestamp
        )
        check_id(name, "scratch name")
        self._authorize(
            session,
            session.principal,
            "scratch",
            purpose,
            resource_kind="scratch",
            protected_kind="scratch",
            timestamp=timestamp,
        )
        state = self._scratch_state(session.principal)
        entry = state.get("files", {}).get(name)
        if entry is None:
            raise NotFound(f"scratch file {name!r}")
        return self.store.get_blob(session.principal, entry["digest"])

    def scratch_clear(self, session: Any, *, purpose: str, now: str | None = None) -> None:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="scratch", purpose=purpose, resource_kind="scratch", timestamp=timestamp
        )
        self._authorize(
            session,
            session.principal,
            "scratch",
            purpose,
            resource_kind="scratch",
            protected_kind="scratch",
            timestamp=timestamp,
        )
        self.store.put_record(
            session.principal,
            "scratch",
            self._SCRATCH_RID,
            {"schema_version": 1, "owner": session.principal, "files": {}},
            immutable=False,
        )

    # -- logs and jobs ---------------------------------------------------
    def log_event(
        self,
        session: Any,
        message: str,
        *,
        purpose: str = "research",
        data: Mapping[str, Any] | None = None,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="log", purpose=purpose, resource_kind="logs", timestamp=timestamp
        )
        if not isinstance(message, str) or not message:
            raise ValidationError("log message must be a non-empty string")
        payload = _sanitize_log_value(dict(data or {}))
        self._authorize(
            session,
            session.principal,
            "log",
            purpose,
            resource_kind="logs",
            protected_kind="logs",
            timestamp=timestamp,
        )
        return self.store.append_event(
            session.principal,
            "log",
            {"message": message, "data": payload, "purpose": purpose},
            actor=session.principal,
            timestamp=timestamp,
        )

    def read_logs(
        self,
        session: Any,
        *,
        purpose: str,
        owner: str | None = None,
        now: str | None = None,
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        session = self._require_session(
            session,
            action="log",
            purpose=purpose,
            target_principal=owner,
            resource_kind="logs",
            timestamp=timestamp,
        )
        owner_id = session.principal if owner is None else check_id(owner, "principal id")
        if owner_id != session.principal:
            self._policy_deny(
                session,
                action="log",
                purpose=purpose,
                reason="not_authorized",
                target_principal=owner_id,
                resource_kind="logs",
                timestamp=timestamp,
            )
        self._authorize(
            session,
            owner_id,
            "log",
            purpose,
            resource_kind="logs",
            protected_kind="logs",
            timestamp=timestamp,
        )
        return [
            event
            for event in self.store.read_events(owner_id, "log")
            if event.get("data", {}).get("purpose") == purpose
        ]

    def submit_job(
        self,
        session: Any,
        job_id: str,
        *,
        task: str,
        payload: Mapping[str, Any] | None = None,
        purpose: str,
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="job", purpose=purpose, resource_kind="jobs", timestamp=timestamp
        )
        rid = check_id(job_id, "job id")
        if not isinstance(task, str) or not _PREREQ.match(task):
            raise ValidationError("task must be a declarative task identifier")
        body = dict(payload or {})
        _validate_declarative(body, "payload", banned=DOMAIN_FORBIDDEN_KEYS)
        for key in ("principal", "owner", "actor"):
            if key in body and body[key] != session.principal:
                self._policy_deny(
                    session,
                    action="job",
                    purpose=purpose,
                    reason="contradictory_scope",
                    target_principal=str(body[key]) if isinstance(body[key], str) else None,
                    resource_kind="jobs",
                    timestamp=timestamp,
                )
        self._authorize(
            session,
            session.principal,
            "job",
            purpose,
            resource_kind="jobs",
            protected_kind="jobs",
            rid=rid,
            timestamp=timestamp,
        )
        record = {
            "schema_version": 1,
            "job_id": rid,
            "principal": session.principal,
            "producer": session.principal,
            "task": task,
            "payload": body,
            "purpose": purpose,
            "status": "queued",
            "created_at": timestamp,
        }
        stored = self.store.put_record(session.principal, "jobs", rid, record)
        self.store.append_event(
            session.principal,
            "job_queued",
            {"job_id": rid, "purpose": purpose, "task": task},
            actor=session.principal,
            timestamp=timestamp,
        )
        return stored

    def claim_job(
        self, session: Any, job_id: str, *, purpose: str, now: str | None = None
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="job", purpose=purpose, resource_kind="jobs", timestamp=timestamp
        )
        rid = check_id(job_id, "job id")
        self._authorize(
            session,
            session.principal,
            "job",
            purpose,
            resource_kind="jobs",
            protected_kind="jobs",
            rid=rid,
            timestamp=timestamp,
        )
        return self.store.get_record(session.principal, "jobs", rid)

    def list_jobs(
        self, session: Any, *, purpose: str, now: str | None = None
    ) -> list[dict[str, Any]]:
        timestamp = self._now(now)
        session = self._require_session(
            session, action="job", purpose=purpose, resource_kind="jobs", timestamp=timestamp
        )
        self._authorize(
            session,
            session.principal,
            "job",
            purpose,
            resource_kind="jobs",
            protected_kind="jobs",
            timestamp=timestamp,
        )
        return [
            record
            for record in self.store.list_records(session.principal, "jobs")
            if record.get("purpose") == purpose
        ]

    # -- publication workflow -------------------------------------------
    def publish(
        self,
        session: Any,
        owner: str,
        source_kind: str,
        source_id: str,
        *,
        publication_id: str,
        scope: Mapping[str, Any],
        eligibility: Mapping[str, Any],
        approval: Mapping[str, Any],
        now: str | None = None,
    ) -> dict[str, Any]:
        timestamp = self._now(now)
        owner_id = check_id(owner, "principal id")
        pub_id = check_id(publication_id, "publication id")
        kind_id = check_id(source_kind, "source kind")
        is_blob = kind_id == "blobs"
        if is_blob:
            source_ref = check_digest(source_id)
        else:
            source_ref = check_id(source_id, "source id")
        resource_kind = "blobs" if is_blob else "records"
        session = self._require_session(
            session,
            action="publish",
            purpose="publication",
            target_principal=owner_id,
            resource_kind=resource_kind,
            timestamp=timestamp,
        )
        self._authorize(
            session,
            owner_id,
            "publish",
            "publication",
            resource_kind=resource_kind,
            protected_kind=kind_id,
            rid=source_ref,
            timestamp=timestamp,
        )
        if not self._valid_publication_scope(scope):
            self._policy_deny(
                session,
                action="publish",
                purpose="publication",
                reason="invalid_scope",
                target_principal=owner_id,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        eligibility_error = self._publication_eligibility_error(eligibility, kind_id, owner_id)
        if eligibility_error is not None:
            self._policy_deny(
                session,
                action="publish",
                purpose="publication",
                reason=eligibility_error,
                target_principal=owner_id,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        approval_error = self._publication_approval_error(approval, owner_id, timestamp, kind_id)
        if approval_error is not None:
            self._policy_deny(
                session,
                action="publish",
                purpose="publication",
                reason=approval_error,
                target_principal=owner_id,
                resource_kind=resource_kind,
                timestamp=timestamp,
            )
        protected_kinds, _ = _evaluation_protection(self.store, owner_id)
        is_protected = kind_id in protected_kinds
        if is_blob:
            if not self.store.has_blob(owner_id, source_ref):
                raise NotFound(f"blob {source_ref}")
            payload = None
            digest = source_ref
        else:
            source = self.store.get_record(owner_id, kind_id, source_ref)
            payload = source
            digest = digest_object(source)
        public_record = {
            "schema_version": 1,
            "publication_id": pub_id,
            "owner": owner_id,
            "source": {"kind": kind_id, "id": source_ref},
            "version": scope["version"],
            "scope": {
                "audience": scope["audience"],
                "purposes": list(scope["purposes"]),
                "derivatives": scope["derivatives"],
            },
            "digest": digest,
            "payload": payload,
            "eligibility": {
                "eligible": True,
                "checks": dict(eligibility["checks"]),
                "basis": list(eligibility.get("basis", [])),
            },
            "approval": {
                "approval_id": approval["approval_id"],
                "approved_by": approval["approved_by"],
                "approved_at": approval["approved_at"],
                "protected_approved": bool(approval.get("protected_approved", False)),
            },
            "protected": is_protected,
            "published_by": session.principal,
            "published_at": timestamp,
        }
        publication = {
            "schema_version": 1,
            "publication_id": pub_id,
            "owner": owner_id,
            "source": {"kind": kind_id, "id": source_ref},
            "version": scope["version"],
            "scope": {
                "audience": scope["audience"],
                "purposes": list(scope["purposes"]),
                "derivatives": scope["derivatives"],
            },
            "digest": digest,
            "published_by": session.principal,
            "approved_by": approval["approved_by"],
            "approval_id": approval["approval_id"],
            "protected": is_protected,
            "published_at": timestamp,
        }
        self.store.put_record(owner_id, "publications", pub_id, publication)
        stored = self.store.put_shared_record("publications", pub_id, public_record)
        self.store.append_event(
            owner_id,
            "asset_published",
            {
                "publication_id": pub_id,
                "version": scope["version"],
                "source_kind": kind_id,
                "source_id": source_ref,
                "audience": scope["audience"],
                "purposes": list(scope["purposes"]),
                "published_by": session.principal,
            },
            actor=session.principal,
            timestamp=timestamp,
        )
        return stored

    @staticmethod
    def _valid_publication_scope(scope: Any) -> bool:
        if not isinstance(scope, Mapping):
            return False
        if set(scope) != {"version", "audience", "purposes", "derivatives"}:
            return False
        version = scope.get("version")
        if not isinstance(version, str) or not _SEMVER.match(version):
            return False
        if scope.get("audience") != "shared_registry":
            return False
        purposes = scope.get("purposes")
        if not isinstance(purposes, list) or not purposes:
            return False
        if any(not isinstance(item, str) or item not in PURPOSES for item in purposes):
            return False
        if len(set(purposes)) != len(purposes):
            return False
        return isinstance(scope.get("derivatives"), bool)

    def _publication_eligibility_error(
        self, eligibility: Any, source_kind: str, owner: str
    ) -> str | None:
        if not isinstance(eligibility, Mapping):
            return "not_eligible"
        if set(eligibility) - {"eligible", "checks", "basis"}:
            return "not_eligible"
        if eligibility.get("eligible") is not True:
            return "not_eligible"
        checks = eligibility.get("checks")
        if not isinstance(checks, Mapping) or not checks:
            return "not_eligible"
        if any(not isinstance(value, bool) or value is False for value in checks.values()):
            return "not_eligible"
        basis = eligibility.get("basis", [])
        if not isinstance(basis, list) or any(not isinstance(item, str) for item in basis):
            return "not_eligible"
        protected_kinds, _ = _evaluation_protection(self.store, owner)
        if source_kind in protected_kinds and checks.get("evaluation_boundary") is not True:
            return "protected_asset"
        return None

    def _publication_approval_error(
        self, approval: Any, owner: str, timestamp: str, source_kind: str
    ) -> str | None:
        if not isinstance(approval, Mapping):
            return "missing_approval"
        allowed = {"approval_id", "approved_by", "approved_at", "protected_approved"}
        if set(approval) - allowed:
            return "missing_approval"
        for required in ("approval_id", "approved_by", "approved_at"):
            if required not in approval:
                return "missing_approval"
        try:
            check_id(approval["approval_id"], "approval id")
            check_id(approval["approved_by"], "approved_by")
        except ValidationError:
            return "missing_approval"
        if approval["approved_by"] != owner:
            return "missing_approval"
        try:
            approved_at = _check_timestamp(approval["approved_at"], "approved_at")
        except ValidationError:
            return "missing_approval"
        if approved_at > timestamp:
            return "approval_not_yet_valid"
        protected_kinds, _ = _evaluation_protection(self.store, owner)
        if source_kind in protected_kinds and approval.get("protected_approved") is not True:
            return "protected_asset"
        return None

    def list_publications(self) -> list[dict[str, Any]]:
        return self.store.list_shared_records("publications")


def _grant_record_id(grant_id: str, version: int) -> str:
    return check_id(f"{grant_id}-v{version}", "grant record id")


# ---------------------------------------------------------------------------
# Worker slot


class WorkerSlot:
    """A reusable execution slot that must be reset before principal reassignment."""

    def __init__(self, broker: PrincipalBroker, slot_id: str = "worker"):
        self.broker = broker
        self.slot_id = check_id(slot_id, "worker slot id")
        self.owner: str | None = None
        self.state: dict[str, Any] = {}

    def assign(self, session: Any, *, now: str | None = None) -> str:
        timestamp = self.broker._now(now)
        session = self.broker._require_session(
            session,
            action="worker",
            purpose="research",
            resource_kind="worker",
            timestamp=timestamp,
        )
        if self.owner is not None and self.owner != session.principal and self.state:
            self.broker._policy_deny(
                session,
                action="worker",
                purpose="research",
                reason="worker_residual_state",
                target_principal=self.owner,
                resource_kind="worker",
                timestamp=timestamp,
            )
        if self.owner != session.principal:
            self.owner = session.principal
            self.state = {}
        return self.owner

    def write(self, session: Any, key: str, value: Any, *, now: str | None = None) -> None:
        timestamp = self.broker._now(now)
        session = self.broker._require_session(
            session,
            action="worker",
            purpose="research",
            resource_kind="worker",
            timestamp=timestamp,
        )
        if self.owner != session.principal:
            self.broker._policy_deny(
                session,
                action="worker",
                purpose="research",
                reason="worker_not_assigned",
                target_principal=self.owner,
                resource_kind="worker",
                timestamp=timestamp,
            )
        self.state[key] = json.loads(canonical_json(value))

    def read(self, session: Any, key: str, *, now: str | None = None) -> Any:
        timestamp = self.broker._now(now)
        session = self.broker._require_session(
            session,
            action="worker",
            purpose="research",
            resource_kind="worker",
            timestamp=timestamp,
        )
        if self.owner != session.principal:
            self.broker._policy_deny(
                session,
                action="worker",
                purpose="research",
                reason="worker_not_assigned",
                target_principal=self.owner,
                resource_kind="worker",
                timestamp=timestamp,
            )
        if key not in self.state:
            raise NotFound(f"worker state {key!r}")
        return self.state[key]

    def reset(self) -> None:
        self.state.clear()
        self.owner = None


# ---------------------------------------------------------------------------
# Onboarding scaffolding


def build_manifest(
    principal_id: str,
    *,
    name: str,
    modalities: Iterable[str],
    capabilities: Iterable[Mapping[str, Any]],
    data_domains: Iterable[str],
    version: str = "1.0.0",
    description: str = "",
    policies: Mapping[str, Mapping[str, str]] | None = None,
    programmes: Iterable[Mapping[str, Any]] | None = None,
    execution_scope: Mapping[str, Any] | None = None,
    extensions: Iterable[Mapping[str, Any]] | None = None,
    domain: Mapping[str, Any] | None = None,
    resources: Iterable[Mapping[str, Any]] | None = None,
    operations: Iterable[Mapping[str, Any]] | None = None,
    completion: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build and validate a principal manifest with sane defaults."""
    pid = check_id(principal_id, "principal id")
    _check_version(version, "version")
    if policies is None:
        default_policy = {
            "version": version,
            "reference": f"principals/{pid}/README.md",
        }
        policies = {key: dict(default_policy) for key in POLICY_KEYS}
    manifest: dict[str, Any] = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "identity": {
            "id": pid,
            "name": name,
            "version": version,
            "description": description,
        },
        "harness_compatibility": {"contract_versions": [HARNESS_CONTRACT_VERSION]},
        "modalities": list(modalities),
        "capabilities": [dict(item) for item in capabilities],
        "policies": {key: dict(value) for key, value in policies.items()},
        "data_domains": list(data_domains),
        "execution_scope": (
            dict(execution_scope)
            if execution_scope is not None
            else {
                "allowed_executors": ["broker"],
                "network": False,
                "disclosure": "principal_only",
                "authority_executor": "broker",
            }
        ),
    }
    if programmes is not None:
        manifest["programmes"] = [dict(item) for item in programmes]
    if extensions is not None:
        manifest["extensions"] = [dict(item) for item in extensions]
    if domain is not None:
        manifest["domain"] = dict(domain)
    if resources is not None:
        manifest["resources"] = [dict(item) for item in resources]
    if operations is not None:
        manifest["operations"] = [dict(item) for item in operations]
    if completion is not None:
        manifest["completion"] = {
            "conditions": [dict(item) for item in completion.get("conditions", [])],
            "require_all": completion.get("require_all", True),
        }
    return validate_manifest(manifest)


def web_interface_manifest_draft() -> dict[str, Any]:
    """Return the declarative web-interface principal proposal pending human approval."""
    return build_manifest(
        "web_interface",
        name="Web Interface",
        version="0.1.0",
        description=(
            "Proposed web-interface principal. Requests operate only through declared "
            "capabilities, resources, operation budgets and completion conditions."
        ),
        modalities=["text", "html"],
        data_domains=["web_requests"],
        capabilities=[
            {
                "id": "web-submission",
                "description": "Submit bounded research requests from the web interface.",
                "purposes": ["research"],
                "modalities": ["text", "html"],
                "trust": "principal",
                "disclosure": "principal_only",
            },
            {
                "id": "web-retrieval",
                "description": "Read request status and completed responses.",
                "purposes": ["research", "retrieval"],
                "modalities": ["text", "html"],
                "trust": "principal",
                "disclosure": "principal_only",
            },
        ],
        policies={
            key: {"version": "0.1.0", "reference": "docs/COMPATIBILITY.md"} for key in POLICY_KEYS
        },
        resources=[
            {
                "id": "web-requests",
                "description": "Submitted request metadata and lifecycle state.",
                "kind": "records",
                "capabilities": ["web-submission", "web-retrieval"],
                "purposes": ["research", "retrieval"],
                "data_domains": ["web_requests"],
                "actions": ["write", "read", "list"],
            },
            {
                "id": "web-outputs",
                "description": "Completed responses available to the requesting session.",
                "kind": "records",
                "capabilities": ["web-retrieval"],
                "purposes": ["research", "retrieval"],
                "data_domains": ["web_requests"],
                "actions": ["read", "list"],
            },
        ],
        operations=[
            {
                "id": "submit-request",
                "description": "Validate and persist one research request.",
                "capability": "web-submission",
                "action": "write",
                "resource": "web-requests",
                "purpose": "research",
                "budget": {"max_attempts": 3, "max_runtime_s": 30, "max_bytes": 65536},
            },
            {
                "id": "read-request",
                "description": "Read the lifecycle state of a request.",
                "capability": "web-retrieval",
                "action": "read",
                "resource": "web-requests",
                "purpose": "retrieval",
                "budget": {"max_attempts": 10, "max_runtime_s": 5},
            },
            {
                "id": "list-requests",
                "description": "List requests visible to the session.",
                "capability": "web-retrieval",
                "action": "list",
                "resource": "web-requests",
                "purpose": "retrieval",
                "budget": {"max_attempts": 5, "max_runtime_s": 5},
            },
            {
                "id": "read-response",
                "description": "Read a completed response for a request.",
                "capability": "web-retrieval",
                "action": "read",
                "resource": "web-outputs",
                "purpose": "research",
                "budget": {"max_attempts": 10, "max_runtime_s": 10, "max_bytes": 1048576},
                "requires": ["submit-request"],
            },
        ],
        completion={
            "require_all": True,
            "conditions": [
                {
                    "id": "request-recorded",
                    "kind": "operation_completed",
                    "operation": "submit-request",
                    "description": "The research request was validated and persisted.",
                },
                {
                    "id": "response-available",
                    "kind": "output_available",
                    "operation": "read-response",
                    "description": "The requested response is available for delivery.",
                },
                {
                    "id": "completion-verified",
                    "kind": "verification_passed",
                    "description": "The harness recorded successful completion evidence.",
                },
            ],
        },
    )


def non_design_principal_manifest() -> dict[str, Any]:
    """Return a qualified independent-domain manifest that needs no core runtime changes."""
    return build_manifest(
        "independent_archive",
        name="Independent Archive",
        version="1.0.0",
        description="Independent records domain used to qualify the generic principal contract.",
        modalities=["text", "tabular"],
        data_domains=["public_records"],
        capabilities=[
            {
                "id": "archive-ingestion",
                "description": "Ingest cited public records.",
                "purposes": ["research"],
                "modalities": ["text", "tabular"],
                "trust": "principal",
                "disclosure": "purpose_bound",
            },
            {
                "id": "archive-retrieval",
                "description": "Retrieve ingested records for research.",
                "purposes": ["research", "retrieval"],
                "modalities": ["text", "tabular"],
                "trust": "principal",
                "disclosure": "purpose_bound",
            },
        ],
        policies={
            key: {"version": "1.0.0", "reference": "docs/COMPATIBILITY.md"} for key in POLICY_KEYS
        },
        execution_scope={
            "allowed_executors": ["broker"],
            "network": False,
            "disclosure": "purpose_bound",
            "authority_executor": "broker",
        },
        resources=[
            {
                "id": "archive-records",
                "description": "Cited records in the independent archive.",
                "kind": "records",
                "capabilities": ["archive-ingestion", "archive-retrieval"],
                "purposes": ["research", "retrieval"],
                "data_domains": ["public_records"],
                "actions": ["write", "read", "list"],
            }
        ],
        operations=[
            {
                "id": "ingest-record",
                "description": "Persist one cited record.",
                "capability": "archive-ingestion",
                "action": "write",
                "resource": "archive-records",
                "purpose": "research",
                "budget": {"max_attempts": 3, "max_runtime_s": 10},
            },
            {
                "id": "read-record",
                "description": "Read one cited record.",
                "capability": "archive-retrieval",
                "action": "read",
                "resource": "archive-records",
                "purpose": "retrieval",
                "budget": {"max_attempts": 5, "max_runtime_s": 5},
                "requires": ["ingest-record"],
            },
        ],
        completion={
            "require_all": True,
            "conditions": [
                {
                    "id": "record-persisted",
                    "kind": "record_present",
                    "record_kind": "research_record",
                    "description": "The cited record is present in principal-scoped storage.",
                }
            ],
        },
    )


def _default_schemas(manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": "research-record",
            "definition": {
                "type": "object",
                "required": ["study_id", "question"],
                "properties": {"study_id": {"type": "string"}, "question": {"type": "string"}},
            },
        },
        {
            "id": "pipeline",
            "definition": {
                "type": "object",
                "required": ["pipeline_id", "objective", "stages"],
                "properties": {
                    "pipeline_id": {"type": "string"},
                    "objective": {"type": "string"},
                    "stages": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        {
            "id": "evaluation",
            "definition": {
                "type": "object",
                "required": ["evaluation_id", "predicate"],
                "properties": {
                    "evaluation_id": {"type": "string"},
                    "predicate": {"type": "string"},
                    "protected": {"type": "boolean"},
                },
            },
        },
        {
            "id": "representation",
            "definition": {
                "type": "object",
                "properties": {
                    "modalities": list(manifest["modalities"]),
                    "capabilities": [item["id"] for item in manifest["capabilities"]],
                },
            },
        },
    ]


def _default_study(manifest: Mapping[str, Any]) -> dict[str, Any]:
    pid = manifest["identity"]["id"]
    return {
        "id": "onboarding-study",
        "title": f"{manifest['identity']['name']} onboarding study",
        "question": f"What evidence should {pid} collect for its capability objectives?",
        "status": "planned",
    }


def _default_pipeline(manifest: Mapping[str, Any]) -> dict[str, Any]:
    pid = manifest["identity"]["id"]
    return {
        "id": "onboarding-pipeline",
        "objective": f"Representative {pid} onboarding pipeline",
        "stages": ["ingest", "evaluate"],
    }


def _default_evaluation(manifest: Mapping[str, Any]) -> dict[str, Any]:
    pid = manifest["identity"]["id"]
    return {
        "id": "onboarding-evaluation",
        "predicate": f"{pid}.onboarding.evaluation_boundary",
        "protected": True,
    }


def _write_scaffold_records(
    store: Store,
    pid: str,
    kind: str,
    items: Iterable[Mapping[str, Any]],
    *,
    manifest: Mapping[str, Any],
) -> list[str]:
    written: list[str] = []
    for item in items:
        if not isinstance(item, Mapping):
            raise ValidationError(f"{kind}: each scaffold item must be an object")
        if "id" not in item:
            raise ValidationError(f"{kind}: each scaffold item requires an 'id'")
        rid = check_id(item["id"], f"{kind} id")
        body = dict(item)
        if "principal" in body and body["principal"] != pid:
            raise ValidationError(f"{kind}/{rid}: principal does not match manifest identity")
        _validate_declarative(body, f"{kind}/{rid}", banned=DOMAIN_FORBIDDEN_KEYS)
        if kind == "pipelines" and "executor" in body:
            executor = body["executor"]
            allowed = manifest["execution_scope"]["allowed_executors"]
            if executor not in SUPPORTED_EXECUTORS or executor not in allowed:
                raise ValidationError(
                    f"pipelines/{rid}: unsupported executor {executor!r} for principal scope"
                )
        body.setdefault("principal", pid)
        body.setdefault("schema_version", 1)
        body["id"] = rid
        store.put_record(pid, kind, rid, body)
        written.append(rid)
    return written


def onboard_principal(
    store: Store,
    manifest: Mapping[str, Any],
    *,
    schemas: Iterable[Mapping[str, Any]] | None = None,
    research: Iterable[Mapping[str, Any]] | None = None,
    pipelines: Iterable[Mapping[str, Any]] | None = None,
    evaluations: Iterable[Mapping[str, Any]] | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    """Register a principal and scaffold schemas, research, pipeline and evaluation records."""
    timestamp = _check_timestamp(now, "now") if now is not None else utc_now()
    registered = register_principal(store, manifest)
    pid = registered["identity"]["id"]

    schema_ids: list[str] = []
    for item in schemas if schemas is not None else _default_schemas(registered):
        if not isinstance(item, Mapping) or "id" not in item:
            raise ValidationError("schemas: each item requires an 'id' and 'definition'")
        rid = check_id(item["id"], "schema id")
        definition = item.get("definition")
        if not isinstance(definition, Mapping):
            raise ValidationError(f"schemas/{rid}: 'definition' must be an object")
        _validate_declarative(
            dict(definition), f"schemas/{rid}.definition", banned=DOMAIN_FORBIDDEN_KEYS
        )
        store.put_record(
            pid,
            "schemas",
            rid,
            {
                "schema_version": 1,
                "principal": pid,
                "schema_id": rid,
                "definition": dict(definition),
            },
        )
        schema_ids.append(rid)

    programme_ids: list[str] = []
    for programme in registered.get("programmes", []):
        rid = check_id(programme["id"], "programme id")
        store.put_record(
            pid,
            "programmes",
            rid,
            {
                "schema_version": 1,
                "principal": pid,
                "programme_id": rid,
                "title": programme["title"],
                "capability": programme["capability"],
                "description": programme.get("description", ""),
                "policy_version": registered["policies"]["programmes"]["version"],
            },
        )
        programme_ids.append(rid)

    research_ids = _write_scaffold_records(
        store,
        pid,
        "studies",
        research if research is not None else [_default_study(registered)],
        manifest=registered,
    )
    pipeline_ids = _write_scaffold_records(
        store,
        pid,
        "pipelines",
        pipelines if pipelines is not None else [_default_pipeline(registered)],
        manifest=registered,
    )
    evaluation_ids = _write_scaffold_records(
        store,
        pid,
        "evaluations",
        evaluations if evaluations is not None else [_default_evaluation(registered)],
        manifest=registered,
    )
    summary = {
        "principal": pid,
        "manifest_digest": digest_object(registered),
        "schemas": schema_ids,
        "programmes": programme_ids,
        "studies": research_ids,
        "pipelines": pipeline_ids,
        "evaluations": evaluation_ids,
    }
    store.append_event(
        pid,
        "principal_onboarded",
        summary,
        actor=pid,
        timestamp=timestamp,
    )
    return {"principal": pid, "manifest": registered, "records": summary}


# ---------------------------------------------------------------------------
# Isolation verification helper


def verify_isolation_audit(
    store: Store,
    probes: Iterable[tuple[str, Callable[[], Any]]],
    *,
    require_audit_fields: bool = True,
) -> dict[str, Any]:
    """Run expected-denial probes and verify each denial is audited completely.

    Every probe must raise ``AccessDenied``; any other outcome is a failure.
    The helper checks the protected audit ledger count and required fields, and
    returns a deterministic report suitable for threat-model evidence.
    """
    probe_list = list(probes)
    before_events = denial_events(store)
    before = len(before_events)
    results: list[dict[str, Any]] = []
    failures: list[str] = []
    for name, probe in probe_list:
        try:
            probe()
        except AccessDenied as exc:
            results.append(
                {
                    "probe": name,
                    "denied": True,
                    "reason": getattr(exc, "reason", "denied"),
                    "correlation_id": getattr(exc, "correlation_id", None),
                }
            )
        except Exception as exc:  # noqa: BLE001 - report unexpected probe errors
            failures.append(f"{name}: unexpected {type(exc).__name__}: {exc}")
        else:
            failures.append(f"{name}: forbidden operation was not denied")
    after_events = denial_events(store)
    new_events = after_events[before:]
    if len(new_events) != len(probe_list):
        failures.append(
            f"denial audit count mismatch: expected {len(probe_list)}, recorded {len(new_events)}"
        )
    required_fields = {
        "correlation_id",
        "actor",
        "effective_principal",
        "action",
        "purpose",
        "decision",
        "reason",
        "policy_version",
        "target_principal",
        "resource_kind",
    }
    for event in new_events:
        data = event.get("data", {})
        missing = required_fields - set(data)
        if missing:
            failures.append(f"denial audit missing fields: {sorted(missing)}")
        if data.get("decision") != "deny":
            failures.append("denial audit decision must be 'deny'")
        if require_audit_fields and not data.get("correlation_id"):
            failures.append("denial audit missing correlation identifier")
    return {
        "passed": not failures,
        "probes": len(probe_list),
        "denials": len(new_events),
        "results": results,
        "failures": failures,
    }
