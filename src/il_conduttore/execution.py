"""Execution manifests, metering and compute-economics contracts (H20/H21/H39).

Everything here is deterministic and offline: hosts are registered capability
records, workloads are simulated by caller-supplied pure processors, and no
network call or real model execution occurs.  Missing measurements are
represented explicitly as ``unavailable`` with a reason and are never coerced
to zero.  Incomplete mandatory metering downgrades a successful attempt while
keeping its outputs.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .artifacts import ArtifactRegistry
from .core import (
    AccessDenied,
    Conflict,
    HarnessError,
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
HOST_KIND = "hosts"
MANIFEST_KIND = "job_manifests"
METERING_KIND = "metering"
CHECKPOINT_KIND = "checkpoints"
ATTEMPT_KIND = "attempts"
WORKLOAD_PROFILE_KIND = "workload_profiles"
PLACEMENT_REPORT_KIND = "placement_reports"

TIMING_FIELDS = (
    "queue_s",
    "install_s",
    "load_s",
    "execute_s",
    "checkpoint_s",
    "export_s",
    "recovery_s",
    "transfer_s",
)
REQUIRED_EXECUTION_FIELDS = (
    "elapsed_s",
    "timings",
    "work_done",
    "outcomes",
    "resource_attribution",
    "accelerator",
    "memory_peak_bytes",
    "precision",
    "software_versions",
)
REQUIRED_ECONOMIC_FIELDS = (
    "cost",
    "throughput",
    "native_units",
    "billing",
    "pricing_revision",
)
EXTRA_METERING_FIELDS = (
    "requested_hardware",
    "actual_hardware",
    "effective_configuration",
    "model_revision",
    "failure_classification",
    "output_disposition",
    "notes",
)
KNOWN_METERING_FIELDS = frozenset(
    REQUIRED_EXECUTION_FIELDS + REQUIRED_ECONOMIC_FIELDS + EXTRA_METERING_FIELDS + TIMING_FIELDS
)
NUMERIC_MEASURE_FIELDS = frozenset(
    {
        "elapsed_s",
        "memory_peak_bytes",
        "work_done",
        "cost",
        "throughput",
        "native_units",
    }
)
UNIT_REQUIRED_FIELDS = frozenset({"work_done", "cost", "throughput", "native_units"})
ATTEMPT_STATUSES = frozenset({"succeeded", "failed", "cancelled", "interrupted"})


# -- measurement descriptors -----------------------------------------------


def observed(value: Any, unit: str | None = None, **extra: Any) -> dict[str, Any]:
    """Construct an observed measurement (including a genuine observed zero)."""
    if value is None or isinstance(value, bool):
        raise ValidationError(f"observed value cannot be {value!r}")
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)) or value < 0:
            raise ValidationError("observed numeric value must be finite and non-negative")
    elif isinstance(value, str):
        if not value.strip():
            raise ValidationError("observed string value must be non-empty")
    elif isinstance(value, Mapping):
        if not value:
            raise ValidationError("observed mapping value must be non-empty")
        canonical_json(dict(value))
    elif not isinstance(value, (list, tuple)):
        raise ValidationError(f"unsupported observed value: {type(value).__name__}")
    result: dict[str, Any] = {"availability": "observed", "value": value}
    if unit is not None:
        result["unit"] = unit
    result.update(extra)
    return result


def unavailable(reason: str, unit: str | None = None, **extra: Any) -> dict[str, Any]:
    """Construct an unavailable measurement with an explicit reason."""
    if not isinstance(reason, str) or not reason.strip():
        raise ValidationError("unavailable measurement requires a non-empty reason")
    result: dict[str, Any] = {
        "availability": "unavailable",
        "value": None,
        "reason": reason,
    }
    if unit is not None:
        result["unit"] = unit
    result.update(extra)
    return result


def _validate_measurement(field: str, value: Any) -> list[str]:
    if not isinstance(value, Mapping):
        return [f"{field}:not_measurement"]
    availability = value.get("availability")
    if availability == "unavailable":
        reason = value.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return [f"{field}:missing_reason"]
        return []
    if availability != "observed":
        return [f"{field}:invalid_availability"]
    if "value" not in value or value["value"] is None:
        return [f"{field}:missing_value"]
    item = value["value"]
    if (
        isinstance(item, (int, float))
        and not isinstance(item, bool)
        and (not math.isfinite(float(item)) or item < 0)
    ):
        return [f"{field}:invalid_numeric_value"]
    if field in NUMERIC_MEASURE_FIELDS and (
        isinstance(item, bool) or not isinstance(item, (int, float))
    ):
        return [f"{field}:numeric_value_required"]
    if field in UNIT_REQUIRED_FIELDS:
        unit = value.get("unit")
        if not isinstance(unit, str) or not unit:
            return [f"{field}:unit_required"]
    if isinstance(item, Mapping) and not item:
        return [f"{field}:empty_value"]
    if isinstance(item, str) and not item.strip():
        return [f"{field}:empty_value"]
    return []


def check_metering(record: Mapping[str, Any], *, purpose: str = "execution") -> dict[str, Any]:
    """Assess metering completeness for execution or economic claims."""
    if purpose not in ("execution", "economics"):
        raise ValidationError(f"unknown metering purpose: {purpose!r}")
    if not isinstance(record, Mapping):
        raise ValidationError("metering record must be a mapping")
    required = list(REQUIRED_EXECUTION_FIELDS)
    if purpose == "economics":
        required.extend(REQUIRED_ECONOMIC_FIELDS)
    missing: list[str] = []
    invalid: list[str] = []
    for field in required:
        if field not in record:
            missing.append(field)
            continue
        if field == "timings":
            timings = record["timings"]
            if not isinstance(timings, Mapping):
                invalid.append("timings:not_mapping")
                continue
            for phase in TIMING_FIELDS:
                if phase not in timings:
                    invalid.append(f"timings.{phase}:missing")
                else:
                    invalid.extend(_validate_measurement(f"timings.{phase}", timings[phase]))
            continue
        invalid.extend(_validate_measurement(field, record[field]))
    return {
        "complete": not missing and not invalid,
        "missing": missing,
        "invalid": invalid,
        "purpose": purpose,
    }


class MeteringRegistry:
    """Principal-scoped immutable metering records."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")

    def build(
        self,
        metering_id: str,
        *,
        run_id: str,
        attempt_id: str,
        fields: Mapping[str, Any],
        stage_id: str | None = None,
        study_id: str | None = None,
        host_id: str | None = None,
        profile_id: str | None = None,
        profile_version: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(metering_id, "metering id")
        check_id(run_id, "run id")
        check_id(attempt_id, "attempt id")
        if not isinstance(fields, Mapping):
            raise ValidationError("metering fields must be a mapping")
        unknown = sorted(set(fields) - KNOWN_METERING_FIELDS)
        if unknown:
            raise ValidationError(f"unknown metering fields: {unknown}")
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "metering_id": metering_id,
            "principal": self.pid,
            "run_id": run_id,
            "attempt_id": attempt_id,
            "created_at": created_at or utc_now(),
        }
        for key, value in (
            ("stage_id", stage_id),
            ("study_id", study_id),
            ("host_id", host_id),
            ("profile_id", profile_id),
            ("profile_version", profile_version),
        ):
            if value is not None:
                record[key] = check_id(value, key.replace("_", " "))
        record.update(fields)
        return record

    def record(self, data: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(data, Mapping):
            raise ValidationError("metering record must be a mapping")
        payload = dict(data)
        for key in ("metering_id", "run_id", "attempt_id"):
            check_id(payload.get(key), key.replace("_", " "))
        return self.store.put_record(self.pid, METERING_KIND, payload["metering_id"], payload)

    def get(self, metering_id: str) -> dict[str, Any]:
        return self.store.get_record(self.pid, METERING_KIND, check_id(metering_id, "metering id"))

    def exists(self, metering_id: str) -> bool:
        return self.store.has_record(self.pid, METERING_KIND, check_id(metering_id, "metering id"))

    def completeness(self, metering_id: str, *, purpose: str = "execution") -> dict[str, Any]:
        return check_metering(self.get(metering_id), purpose=purpose)

    def list(self) -> list[dict[str, Any]]:
        return self.store.list_records(self.pid, METERING_KIND)


# -- attempt finalisation (metering gate) ----------------------------------


def finalize_attempt(
    store: Store,
    pid: str,
    *,
    attempt_id: str,
    run_id: str,
    manifest_digest: str,
    status: str,
    meter: MeteringRegistry,
    metering_id: str | None = None,
    outputs: Sequence[Mapping[str, Any]] = (),
    failure_classification: str | None = None,
    host_id: str | None = None,
    stage_id: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Commit an attempt; a successful attempt requires complete metering.

    When mandatory execution metering is missing or incomplete the attempt is
    downgraded to ``failed`` with ``failure_classification='metering_incomplete'``
    while its recorded outputs are preserved.
    """
    check_id(pid, "principal id")
    check_id(attempt_id, "attempt id")
    check_id(run_id, "run id")
    if status not in ATTEMPT_STATUSES:
        raise ValidationError(f"unknown attempt status: {status!r}")
    metering_missing: list[str] = []
    if status == "succeeded":
        if metering_id is None or not meter.exists(metering_id):
            status = "failed"
            failure_classification = "metering_missing"
            metering_missing.append("metering_record")
        else:
            report = meter.completeness(metering_id, purpose="execution")
            if not report["complete"]:
                status = "failed"
                failure_classification = "metering_incomplete"
                metering_missing.extend(report["missing"])
                metering_missing.extend(report["invalid"])
    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "attempt_id": attempt_id,
        "principal": check_id(pid, "principal id"),
        "run_id": run_id,
        "manifest_digest": manifest_digest,
        "status": status,
        "outputs": [dict(output) for output in outputs],
        "metering_id": metering_id,
        "failure_classification": failure_classification,
        "metering_missing": sorted(set(metering_missing)),
        "created_at": created_at or utc_now(),
    }
    if host_id is not None:
        record["host_id"] = host_id
    if stage_id is not None:
        record["stage_id"] = stage_id
    stored = store.put_record(pid, ATTEMPT_KIND, attempt_id, record)
    store.append_event(
        pid,
        "attempt.finalized",
        {
            "attempt_id": attempt_id,
            "run_id": run_id,
            "status": status,
            "failure_classification": failure_classification,
            "output_count": len(record["outputs"]),
        },
        timestamp=record["created_at"],
    )
    return stored


# -- capability discovery --------------------------------------------------


class CapabilityRegistry:
    """Registered host capabilities; authorization is separate from capability."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")

    def register_host(
        self,
        host_id: str,
        *,
        provider: str,
        accelerator: str,
        accelerator_class: str,
        memory_bytes: int,
        cpu_cores: int,
        software: Mapping[str, Any],
        supported_precisions: Sequence[str],
        authorized_workloads: Sequence[str],
        transfer_permission: Mapping[str, Any],
        privacy_classes: Sequence[str],
        cost_model: Mapping[str, Any] | None = None,
        observed: bool = True,
        discovered_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(host_id, "host id")
        if not isinstance(provider, str) or not provider:
            raise ValidationError("host provider must be non-empty")
        if memory_bytes < 0 or cpu_cores <= 0:
            raise ValidationError("invalid host resource values")
        if not isinstance(software, Mapping) or not software:
            raise ValidationError("host software must be a non-empty mapping")
        if not isinstance(transfer_permission, Mapping) or "allowed" not in transfer_permission:
            raise ValidationError("transfer_permission requires 'allowed'")
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "host_id": host_id,
            "provider": provider,
            "accelerator": accelerator,
            "accelerator_class": accelerator_class,
            "memory_bytes": int(memory_bytes),
            "cpu_cores": int(cpu_cores),
            "software": dict(software),
            "supported_precisions": sorted({str(p) for p in supported_precisions}),
            "authorized_workloads": sorted({str(w) for w in authorized_workloads}),
            "transfer_permission": dict(transfer_permission),
            "privacy_classes": sorted({str(c) for c in privacy_classes}),
            "cost_model": dict(cost_model) if cost_model is not None else None,
            "observed": bool(observed),
            "discovered_at": discovered_at or utc_now(),
        }
        record["host_digest"] = digest_object(record)
        return self.store.put_record(self.pid, HOST_KIND, host_id, record)

    def get_host(self, host_id: str) -> dict[str, Any]:
        return self.store.get_record(self.pid, HOST_KIND, check_id(host_id, "host id"))

    def list_hosts(self) -> list[dict[str, Any]]:
        return self.store.list_records(self.pid, HOST_KIND)

    def discover(self, workload_id: str | None = None) -> dict[str, Any]:
        """Return permitted hosts for a workload, plus excluded hosts and reasons."""
        permitted = []
        excluded = []
        for host in self.list_hosts():
            if workload_id is None or workload_id in host["authorized_workloads"]:
                permitted.append(host)
            else:
                excluded.append(
                    {"host_id": host["host_id"], "reasons": ["workload_not_authorized"]}
                )
        return {"permitted": permitted, "excluded": excluded}


# -- portable execution manifests ------------------------------------------


def build_execution_manifest(
    manifest_id: str,
    *,
    workload_id: str,
    study_id: str,
    run_id: str,
    code: Mapping[str, Any],
    environment: Mapping[str, Any],
    inputs: Sequence[Mapping[str, Any]],
    model_refs: Sequence[str],
    resources: Mapping[str, Any],
    outputs: Sequence[Mapping[str, Any]],
    entrypoint: str,
    checkpoint: Mapping[str, Any] | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a portable, host-independent execution manifest."""
    check_id(manifest_id, "manifest id")
    check_id(study_id, "study id")
    check_id(run_id, "run id")
    if not isinstance(workload_id, str) or not workload_id:
        raise ValidationError("workload_id must be non-empty")
    if not isinstance(entrypoint, str) or not entrypoint:
        raise ValidationError("entrypoint must be non-empty")
    if not isinstance(code, Mapping) or not code:
        raise ValidationError("code section must be a non-empty mapping")
    if "revision" not in code:
        raise ValidationError("code section requires 'revision'")
    if not isinstance(environment, Mapping) or "software" not in environment:
        raise ValidationError("environment section requires 'software'")
    normalized_inputs = []
    for item in inputs:
        if not isinstance(item, Mapping):
            raise ValidationError("manifest inputs must be mappings")
        artifact_id = check_id(item.get("artifact_id"), "input artifact id")
        digest = item.get("digest")
        if not isinstance(digest, str) or not digest.startswith("sha256:"):
            raise ValidationError("manifest input requires a sha256 digest")
        normalized_inputs.append({"artifact_id": artifact_id, "digest": digest})
    normalized_outputs = []
    if not outputs:
        raise ValidationError("manifest outputs must be non-empty")
    for item in outputs:
        if not isinstance(item, Mapping):
            raise ValidationError("manifest outputs must be mappings")
        normalized_outputs.append(
            {
                "artifact_id": check_id(item.get("artifact_id"), "output artifact id"),
                "media_type": str(item.get("media_type", "application/octet-stream")),
            }
        )
    if not isinstance(resources, Mapping):
        raise ValidationError("resources must be a mapping")
    for key in ("accelerator_class", "min_memory_bytes", "time_limit_s"):
        if key not in resources:
            raise ValidationError(f"resources require {key!r}")
    if not isinstance(resources["min_memory_bytes"], int) or resources["min_memory_bytes"] < 0:
        raise ValidationError("min_memory_bytes must be a non-negative integer")
    if not isinstance(model_refs, Sequence) or isinstance(model_refs, (str, bytes)):
        raise ValidationError("model_refs must be a sequence")
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "manifest_id": manifest_id,
        "workload_id": workload_id,
        "study_id": study_id,
        "run_id": run_id,
        "entrypoint": entrypoint,
        "code": dict(code),
        "environment": dict(environment),
        "inputs": normalized_inputs,
        "model_refs": [str(ref) for ref in model_refs],
        "resources": dict(resources),
        "outputs": normalized_outputs,
        "checkpoint": dict(checkpoint) if checkpoint is not None else None,
        "metadata": dict(metadata) if metadata is not None else {},
    }
    manifest["manifest_digest"] = digest_object(manifest)
    return manifest


def verify_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    problems: list[str] = []
    if not isinstance(manifest, Mapping):
        raise ValidationError("manifest must be a mapping")
    recorded = manifest.get("manifest_digest")
    if not isinstance(recorded, str):
        problems.append("missing_manifest_digest")
    else:
        unsigned = {k: v for k, v in manifest.items() if k != "manifest_digest"}
        if digest_object(unsigned) != recorded:
            problems.append("manifest_digest_mismatch")
    for key in (
        "manifest_id",
        "workload_id",
        "study_id",
        "run_id",
        "code",
        "environment",
        "inputs",
        "model_refs",
        "resources",
        "outputs",
    ):
        if key not in manifest:
            problems.append(f"missing_{key}")
    return {"valid": not problems, "problems": problems}


def store_manifest(store: Store, pid: str, manifest: Mapping[str, Any]) -> dict[str, Any]:
    check_id(pid, "principal id")
    verification = verify_manifest(manifest)
    if not verification["valid"]:
        raise ValidationError(f"invalid execution manifest: {verification['problems']}")
    return store.put_record(pid, MANIFEST_KIND, manifest["manifest_id"], dict(manifest))


# -- checkpoints and simulated execution -----------------------------------


class CheckpointStore:
    """Content-addressed checkpoints with verification before recovery."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")

    def write(
        self,
        checkpoint_id: str,
        *,
        run_id: str,
        attempt_id: str,
        unit_index: int,
        state: Any,
        manifest_digest: str,
        stage_id: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(checkpoint_id, "checkpoint id")
        check_id(run_id, "run id")
        check_id(attempt_id, "attempt id")
        if not isinstance(unit_index, int) or unit_index < 0:
            raise ValidationError("checkpoint unit_index must be a non-negative integer")
        payload = canonical_json({"unit_index": unit_index, "state": state}).encode("utf-8")
        digest = self.store.put_blob(self.pid, payload)
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "checkpoint_id": checkpoint_id,
            "run_id": run_id,
            "attempt_id": attempt_id,
            "unit_index": unit_index,
            "state_digest": digest,
            "state_size": len(payload),
            "manifest_digest": manifest_digest,
            "created_at": created_at or utc_now(),
        }
        if stage_id is not None:
            record["stage_id"] = stage_id
        record["record_digest"] = digest_object(record)
        return self.store.put_record(self.pid, CHECKPOINT_KIND, checkpoint_id, record)

    def verify(self, checkpoint_id: str) -> dict[str, Any]:
        record = self.store.get_record(
            self.pid, CHECKPOINT_KIND, check_id(checkpoint_id, "checkpoint id")
        )
        problems: list[str] = []
        unsigned = {k: v for k, v in record.items() if k != "record_digest"}
        if digest_object(unsigned) != record.get("record_digest"):
            problems.append("record_digest_mismatch")
        digest = record.get("state_digest")
        if not isinstance(digest, str) or not self.store.has_blob(self.pid, digest):
            problems.append("blob_missing")
        else:
            blob = self.store.get_blob(self.pid, digest)
            if f"sha256:{sha256_hex(blob)}" != digest:
                problems.append("blob_digest_mismatch")
            if len(blob) != record.get("state_size"):
                problems.append("state_size_mismatch")
        return {"valid": not problems, "problems": problems, "checkpoint": record}

    def load(self, checkpoint_id: str) -> dict[str, Any]:
        verification = self.verify(checkpoint_id)
        if not verification["valid"]:
            raise ValidationError(
                f"checkpoint {checkpoint_id} failed verification: {verification['problems']}"
            )
        record = verification["checkpoint"]
        blob = self.store.get_blob(self.pid, record["state_digest"])
        payload = json.loads(blob.decode("utf-8"))
        return {
            "checkpoint_id": checkpoint_id,
            "unit_index": payload["unit_index"],
            "state": payload["state"],
            "manifest_digest": record["manifest_digest"],
            "run_id": record["run_id"],
            "attempt_id": record["attempt_id"],
        }


class SimulatedExecution:
    """Deterministic simulated workload execution with checkpoints and metering."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.artifacts = ArtifactRegistry(store, pid)
        self.meter = MeteringRegistry(store, pid)
        self.checkpoints = CheckpointStore(store, pid)
        self.capabilities = CapabilityRegistry(store, pid)

    def run(
        self,
        manifest: Mapping[str, Any],
        host_id: str,
        *,
        attempt_id: str,
        processor: Callable[[Any, int], Any],
        total_units: int,
        metering_fields: Mapping[str, Any],
        checkpoint_every: int = 0,
        cancel_after: int | None = None,
        interrupt_after: int | None = None,
        resume_checkpoint_id: str | None = None,
        metering_id: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(attempt_id, "attempt id")
        if total_units <= 0:
            raise ValidationError("total_units must be positive")
        verification = verify_manifest(manifest)
        if not verification["valid"]:
            raise ValidationError(f"invalid manifest: {verification['problems']}")
        stored_manifest = self.store.get_record(
            self.pid, MANIFEST_KIND, check_id(manifest["manifest_id"], "manifest id")
        )
        if stored_manifest.get("manifest_digest") != manifest["manifest_digest"]:
            raise ValidationError("execution manifest does not match stored manifest")
        host = self.capabilities.get_host(host_id)
        if (
            manifest["workload_id"] not in host["authorized_workloads"]
            and "*" not in host["authorized_workloads"]
        ):
            raise AccessDenied(f"host {host_id} is not authorized for {manifest['workload_id']}")
        if (
            manifest["resources"]["accelerator_class"] != host["accelerator_class"]
            or manifest["resources"]["min_memory_bytes"] > host["memory_bytes"]
        ):
            raise ValidationError(f"host {host_id} cannot satisfy manifest resources")

        unit_index = 0
        state: Any = {}
        recovered_from: str | None = None
        if resume_checkpoint_id is not None:
            checkpoint = self.checkpoints.load(resume_checkpoint_id)
            if checkpoint["manifest_digest"] != manifest["manifest_digest"]:
                raise ValidationError("checkpoint belongs to a different manifest")
            if checkpoint["run_id"] != manifest["run_id"]:
                raise ValidationError("checkpoint belongs to a different run")
            unit_index = checkpoint["unit_index"]
            state = checkpoint["state"]
            recovered_from = resume_checkpoint_id

        last_checkpoint: str | None = recovered_from
        status = "succeeded"
        if unit_index >= total_units:
            status = "succeeded"
        while unit_index < total_units:
            state = processor(state, unit_index)
            canonical_json(state)
            unit_index += 1
            if (
                checkpoint_every > 0
                and unit_index % checkpoint_every == 0
                and unit_index < total_units
            ):
                checkpoint_id = f"{attempt_id}.cp{unit_index}"
                self.checkpoints.write(
                    checkpoint_id,
                    run_id=manifest["run_id"],
                    attempt_id=attempt_id,
                    unit_index=unit_index,
                    state=state,
                    manifest_digest=manifest["manifest_digest"],
                    created_at=created_at,
                )
                last_checkpoint = checkpoint_id
            if cancel_after is not None and unit_index >= cancel_after:
                status = "cancelled"
                break
            if interrupt_after is not None and unit_index >= interrupt_after:
                status = "interrupted"
                break

        output_artifact_id: str | None = None
        output_digest: str | None = None
        if status == "succeeded":
            output_spec = manifest["outputs"][0]
            output_artifact_id = f"{attempt_id}.{output_spec['artifact_id']}"
            output_bytes = canonical_json({"state": state}).encode("utf-8")
            artifact = self.artifacts.create(
                output_artifact_id,
                owner=self.pid,
                artifact_type="execution_output",
                data=output_bytes,
                media_type=output_spec.get("media_type", "application/octet-stream"),
                creation={
                    "tool": "harness.execution.simulated",
                    "host_id": host_id,
                    "attempt_id": attempt_id,
                    "manifest_id": manifest["manifest_id"],
                },
                inputs=[item["artifact_id"] for item in manifest["inputs"]],
                recipe={"manifest_digest": manifest["manifest_digest"]},
                execution_conditions={
                    "host_id": host_id,
                    "accelerator": host["accelerator"],
                    "software": host["software"],
                },
                created_at=created_at,
            )
            output_digest = artifact["byte_digest"]

        resolved_metering_id = metering_id or f"metering.{attempt_id}"
        record = self.meter.build(
            resolved_metering_id,
            run_id=manifest["run_id"],
            attempt_id=attempt_id,
            fields=dict(metering_fields),
            study_id=manifest["study_id"],
            host_id=host_id,
            created_at=created_at,
        )
        self.meter.record(record)
        outputs = (
            [{"artifact_id": output_artifact_id, "digest": output_digest}]
            if output_artifact_id is not None
            else []
        )
        attempt = finalize_attempt(
            self.store,
            self.pid,
            attempt_id=attempt_id,
            run_id=manifest["run_id"],
            manifest_digest=manifest["manifest_digest"],
            status=status,
            meter=self.meter,
            metering_id=resolved_metering_id,
            outputs=outputs,
            host_id=host_id,
            created_at=created_at,
        )
        self.store.append_event(
            self.pid,
            "execution.attempt",
            {
                "attempt_id": attempt_id,
                "manifest_digest": manifest["manifest_digest"],
                "host_id": host_id,
                "status": attempt["status"],
                "recovered_from": recovered_from,
            },
            timestamp=created_at,
        )
        return {
            "attempt": attempt,
            "manifest_digest": manifest["manifest_digest"],
            "host_id": host_id,
            "output_artifact_id": output_artifact_id,
            "output_digest": output_digest,
            "checkpoint_id": last_checkpoint,
            "units_processed": unit_index,
            "recovered_from": recovered_from,
        }


# -- workload profiles and compute economics (H39) -------------------------


class WorkloadProfileRegistry:
    """Versioned workload profiles for comparable economic measurement."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")

    def register(
        self,
        profile_id: str,
        version: str,
        *,
        description: str,
        accepted_result_unit: str,
        quality_margin: str,
        deadline_s: int | None,
        authorized_routes: Sequence[str],
        resource_ceiling: Mapping[str, Any],
        equivalence_class: str,
        fixture_distribution: str,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(profile_id, "profile id")
        check_id(version, "profile version")
        for name, value in (
            ("description", description),
            ("accepted_result_unit", accepted_result_unit),
            ("quality_margin", quality_margin),
            ("equivalence_class", equivalence_class),
            ("fixture_distribution", fixture_distribution),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValidationError(f"workload profile requires non-empty {name}")
        if not isinstance(resource_ceiling, Mapping) or not resource_ceiling:
            raise ValidationError("resource_ceiling must be a non-empty mapping")
        routes = [str(route) for route in authorized_routes]
        if not routes:
            raise ValidationError("authorized_routes must be non-empty")
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "profile_id": profile_id,
            "version": version,
            "description": description,
            "accepted_result_unit": accepted_result_unit,
            "quality_margin": quality_margin,
            "deadline_s": deadline_s,
            "authorized_routes": sorted(set(routes)),
            "resource_ceiling": dict(resource_ceiling),
            "equivalence_class": equivalence_class,
            "fixture_distribution": fixture_distribution,
            "created_at": created_at or utc_now(),
        }
        record["profile_digest"] = digest_object(record)
        return self.store.put_record(
            self.pid, WORKLOAD_PROFILE_KIND, f"{profile_id}.v{version}", record
        )

    def get(self, profile_id: str, version: str) -> dict[str, Any]:
        check_id(profile_id, "profile id")
        check_id(version, "profile version")
        return self.store.get_record(self.pid, WORKLOAD_PROFILE_KIND, f"{profile_id}.v{version}")

    def list(self) -> list[dict[str, Any]]:
        return self.store.list_records(self.pid, WORKLOAD_PROFILE_KIND)


def _observed_value(record: Mapping[str, Any], field: str) -> Any:
    value = record.get(field)
    if isinstance(value, Mapping) and value.get("availability") == "observed":
        return value.get("value")
    return None


class EconomicLedger:
    """Aggregates all physical attempts into workload/host economic summaries."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.meter = MeteringRegistry(store, pid)

    def _records(
        self,
        profile_id: str,
        profile_version: str | None = None,
        host_id: str | None = None,
    ) -> list[dict[str, Any]]:
        records = []
        for record in self.meter.list():
            if record.get("profile_id") != profile_id:
                continue
            if profile_version is not None and record.get("profile_version") != profile_version:
                continue
            if host_id is not None and record.get("host_id") != host_id:
                continue
            records.append(record)
        return records

    def summarize(
        self,
        profile_id: str,
        profile_version: str | None = None,
        *,
        host_id: str | None = None,
    ) -> dict[str, Any]:
        records = self._records(profile_id, profile_version, host_id)
        reasons: list[str] = []
        if not records:
            reasons.append("no_measurements")
        accepted_values: list[int] = []
        accepted_unknown = False
        total_cost = 0.0
        cost_unknown = False
        costs_observed = 0
        currencies: set[str] = set()
        pricing_revisions: set[str] = set()
        billing_reconciled = True
        billing_evidence: list[str] = []
        native_units: dict[str, float] = {}
        native_unknown = False
        overhead: dict[str, float] = {phase: 0.0 for phase in TIMING_FIELDS}
        overhead_observed: dict[str, bool] = {phase: False for phase in TIMING_FIELDS}
        hardware_history: list[dict[str, Any]] = []
        metering_ids: list[str] = []
        successful = 0
        failed = 0
        incomplete_records: list[str] = []

        for record in records:
            metering_ids.append(record["metering_id"])
            completeness = check_metering(record, purpose="execution")
            if not completeness["complete"]:
                incomplete_records.append(record["metering_id"])
            outcomes = _observed_value(record, "outcomes")
            status = "unknown"
            if isinstance(outcomes, Mapping):
                status = str(outcomes.get("status", "unknown"))
                accepted = outcomes.get("accepted_count")
                if isinstance(accepted, int) and not isinstance(accepted, bool) and accepted >= 0:
                    accepted_values.append(accepted)
                else:
                    accepted_unknown = True
            else:
                accepted_unknown = True
            if status == "succeeded":
                successful += 1
            elif status in ("failed", "cancelled", "interrupted"):
                failed += 1

            cost_value = _observed_value(record, "cost")
            if isinstance(cost_value, (int, float)) and not isinstance(cost_value, bool):
                total_cost += float(cost_value)
                costs_observed += 1
                cost_field = record["cost"]
                if isinstance(cost_field.get("unit"), str):
                    currencies.add(cost_field["unit"])
            else:
                cost_unknown = True

            pricing_revision = _observed_value(record, "pricing_revision")
            if isinstance(pricing_revision, str) and pricing_revision:
                pricing_revisions.add(pricing_revision)
            else:
                pricing_revisions.add("")
            billing = _observed_value(record, "billing")
            if isinstance(billing, Mapping) and isinstance(billing.get("reconciled"), bool):
                if not billing["reconciled"]:
                    billing_reconciled = False
                evidence = billing.get("evidence")
                if isinstance(evidence, str) and evidence:
                    billing_evidence.append(evidence)
                else:
                    billing_reconciled = False
                    reasons.append("billing_evidence_missing")
            else:
                billing_reconciled = False

            native_value = _observed_value(record, "native_units")
            native_field = record.get("native_units")
            if isinstance(native_value, (int, float)) and isinstance(
                native_field.get("unit") if isinstance(native_field, Mapping) else None, str
            ):
                unit = native_field["unit"]
                native_units[unit] = native_units.get(unit, 0.0) + float(native_value)
            else:
                native_unknown = True

            timings = record.get("timings")
            if isinstance(timings, Mapping):
                for phase in TIMING_FIELDS:
                    item = timings.get(phase)
                    if isinstance(item, Mapping) and item.get("availability") == "observed":
                        value = item.get("value")
                        if isinstance(value, (int, float)) and not isinstance(value, bool):
                            overhead[phase] += float(value)
                            overhead_observed[phase] = True

            hardware_history.append(
                {
                    "attempt_id": record.get("attempt_id"),
                    "host_id": record.get("host_id"),
                    "requested_hardware": _observed_value(record, "requested_hardware"),
                    "actual_hardware": _observed_value(record, "actual_hardware"),
                    "accelerator": _observed_value(record, "accelerator"),
                    "status": status,
                    "metering_id": record.get("metering_id"),
                }
            )

        accepted_results: int | None
        if accepted_unknown:
            accepted_results = None
            reasons.append("accepted_results_unavailable")
        else:
            accepted_results = sum(accepted_values)
            if accepted_results == 0:
                reasons.append("no_accepted_results")
        if records and cost_unknown:
            reasons.append("cost_unavailable")
            total_cost_value: float | None = None
        elif records:
            total_cost_value = total_cost
        else:
            total_cost_value = None
        if len(pricing_revisions) > 1:
            reasons.append("pricing_revisions_mixed")
        if "" in pricing_revisions or not pricing_revisions:
            reasons.append("pricing_revision_unavailable")
        if len(currencies) > 1:
            reasons.append("currency_mismatch")
        if not billing_reconciled:
            reasons.append("billing_not_reconciled")
        if incomplete_records:
            reasons.append("metering_incomplete")
        if native_unknown:
            reasons.append("native_units_unavailable")

        cost_per_accepted = None
        accepted_per_spend = None
        if total_cost_value is not None and accepted_results is not None:
            if accepted_results > 0:
                cost_per_accepted = total_cost_value / accepted_results
            if total_cost_value > 0:
                accepted_per_spend = accepted_results / total_cost_value
        unique_reasons = list(dict.fromkeys(reasons))
        overhead_summary = {
            phase: (
                observed(value, "s")
                if overhead_observed[phase]
                else unavailable("no observed phase timing")
            )
            for phase, value in overhead.items()
        }
        record_digests = [
            {"metering_id": r["metering_id"], "digest": digest_object(r)} for r in records
        ]
        summary: dict[str, Any] = {
            "profile_id": profile_id,
            "profile_version": profile_version,
            "host_id": host_id,
            "attempts": len(records),
            "successful_attempts": successful,
            "failed_attempts": failed,
            "accepted_results": accepted_results,
            "total_cost": total_cost_value,
            "currency": next(iter(currencies)) if len(currencies) == 1 else None,
            "cost_per_accepted_result": cost_per_accepted,
            "accepted_per_unit_spend": accepted_per_spend,
            "native_units": native_units if not native_unknown else None,
            "overhead": overhead_summary,
            "billing_reconciled": billing_reconciled,
            "billing_evidence": sorted(set(billing_evidence)),
            "pricing_revisions": sorted(r for r in pricing_revisions if r),
            "metering_ids": sorted(metering_ids),
            "incomplete_metering_ids": sorted(incomplete_records),
            "hardware_history": hardware_history,
            "unranked_reasons": unique_reasons,
        }
        summary["evidence_digest"] = digest_object(
            {
                "summary": {k: v for k, v in summary.items() if k != "evidence_digest"},
                "records": record_digests,
            }
        )
        return summary


@dataclass(frozen=True)
class PlacementPolicy:
    """Constraints applied before recorded measurements are considered."""

    accelerator_class: str | None = None
    min_memory_bytes: int = 0
    required_precision: str | None = None
    require_transfer_permission: bool = True
    privacy_class: str | None = None
    max_cost_per_accepted_result: float | None = None
    require_reconciled_billing: bool = True


class PlacementEngine:
    """Measurement-backed placement classification and ranking."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.capabilities = CapabilityRegistry(store, pid)
        self.profiles = WorkloadProfileRegistry(store, pid)
        self.ledger = EconomicLedger(store, pid)
        self.meter = MeteringRegistry(store, pid)

    def _classify_host(
        self,
        host: Mapping[str, Any],
        *,
        manifest: Mapping[str, Any],
        policy: PlacementPolicy,
    ) -> tuple[str, list[str]]:
        if (
            manifest["workload_id"] not in host["authorized_workloads"]
            and "*" not in host["authorized_workloads"]
        ):
            return "ineligible", ["workload_not_authorized"]
        reasons: list[str] = []
        required_class = policy.accelerator_class or manifest["resources"]["accelerator_class"]
        if host["accelerator_class"] != required_class:
            reasons.append("accelerator_incompatible")
        min_memory = max(
            int(policy.min_memory_bytes), int(manifest["resources"]["min_memory_bytes"])
        )
        if host["memory_bytes"] < min_memory:
            reasons.append("insufficient_memory")
        if (
            policy.required_precision is not None
            and policy.required_precision not in host["supported_precisions"]
        ):
            reasons.append("precision_unsupported")
        if policy.require_transfer_permission and not host["transfer_permission"].get("allowed"):
            reasons.append("transfer_not_permitted")
        max_bytes = host["transfer_permission"].get("max_bytes")
        transfer_bytes = manifest["resources"].get("transfer_bytes")
        if (
            isinstance(max_bytes, int)
            and isinstance(transfer_bytes, int)
            and transfer_bytes > max_bytes
        ):
            reasons.append("transfer_size_exceeded")
        if policy.privacy_class is not None and (
            policy.privacy_class not in host["privacy_classes"]
        ):
            reasons.append("privacy_unsupported")
        if reasons:
            return "infeasible", reasons
        return "eligible", []

    def evaluate(
        self,
        profile_id: str,
        profile_version: str,
        *,
        manifest: Mapping[str, Any],
        policy: PlacementPolicy | None = None,
        candidates: Sequence[str] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        profile = self.profiles.get(profile_id, profile_version)
        policy = policy or PlacementPolicy()
        manifest_verification = verify_manifest(manifest)
        if not manifest_verification["valid"]:
            raise ValidationError(
                f"invalid execution manifest: {manifest_verification['problems']}"
            )
        if manifest["workload_id"] not in profile["authorized_routes"]:
            raise ValidationError("workload is not an authorized route for this profile")
        if candidates is None:
            hosts = self.capabilities.list_hosts()
        else:
            hosts = [self.capabilities.get_host(host_id) for host_id in candidates]
        host_ids = {host["host_id"] for host in self.capabilities.list_hosts()}
        for host_id in candidates or ():
            if host_id not in host_ids:
                raise ValidationError(f"unknown candidate host: {host_id}")

        entries: list[dict[str, Any]] = []
        qualified: list[dict[str, Any]] = []
        for host in hosts:
            classification, reasons = self._classify_host(host, manifest=manifest, policy=policy)
            summary: dict[str, Any] | None = None
            if classification == "eligible":
                summary = self.ledger.summarize(
                    profile_id, profile_version, host_id=host["host_id"]
                )
                if summary["unranked_reasons"]:
                    classification = "unranked"
                    reasons = list(summary["unranked_reasons"])
                elif (
                    policy.max_cost_per_accepted_result is not None
                    and summary["cost_per_accepted_result"] is not None
                    and summary["cost_per_accepted_result"] > policy.max_cost_per_accepted_result
                ):
                    classification = "infeasible"
                    reasons = ["cost_exceeds_ceiling"]
                else:
                    classification = "qualified"
            entry = {
                "host_id": host["host_id"],
                "classification": classification,
                "reasons": sorted(set(reasons)),
                "host_digest": host["host_digest"],
            }
            if summary is not None:
                entry.update(
                    {
                        "accepted_results": summary["accepted_results"],
                        "total_cost": summary["total_cost"],
                        "cost_per_accepted_result": summary["cost_per_accepted_result"],
                        "accepted_per_unit_spend": summary["accepted_per_unit_spend"],
                        "billing_reconciled": summary["billing_reconciled"],
                        "metering_ids": summary["metering_ids"],
                        "hardware_history": summary["hardware_history"],
                        "evidence_digest": summary["evidence_digest"],
                    }
                )
            entries.append(entry)
            if classification == "qualified":
                qualified.append(entry)

        qualified.sort(
            key=lambda item: (
                item["cost_per_accepted_result"]
                if item["cost_per_accepted_result"] is not None
                else float("inf"),
                item["host_id"],
            )
        )
        if not qualified:
            verdict = "no_qualified_placement"
            recommended = None
        elif len(qualified) == 1:
            verdict = "single_feasible_candidate"
            recommended = None
        else:
            verdict = "measured_ranking"
            recommended = qualified[0]["host_id"]
        report: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "profile_id": profile_id,
            "profile_version": profile_version,
            "profile_digest": profile["profile_digest"],
            "manifest_digest": manifest["manifest_digest"],
            "generated_at": created_at or utc_now(),
            "policy": {
                "accelerator_class": policy.accelerator_class,
                "min_memory_bytes": policy.min_memory_bytes,
                "required_precision": policy.required_precision,
                "require_transfer_permission": policy.require_transfer_permission,
                "privacy_class": policy.privacy_class,
                "max_cost_per_accepted_result": policy.max_cost_per_accepted_result,
                "require_reconciled_billing": policy.require_reconciled_billing,
            },
            "candidates": entries,
            "qualified_hosts": [item["host_id"] for item in qualified],
            "verdict": verdict,
            "recommended_host": recommended,
            "evidence": {
                "metering_ids": sorted(
                    {mid for item in entries for mid in item.get("metering_ids", [])}
                ),
                "method": "total attributable cost per accepted result over all recorded attempts",
            },
            "invalidation_conditions": [
                "material model or tokenizer revision change",
                "runtime or software version change",
                "pricing revision or tariff change",
                "quota or authorization change",
                "workload profile version change",
            ],
        }
        report["evidence_digest"] = digest_object(
            {
                "profile": profile["profile_digest"],
                "manifest": manifest["manifest_digest"],
                "candidates": [
                    {
                        "host_id": e["host_id"],
                        "host_digest": e["host_digest"],
                        "classification": e["classification"],
                        "evidence_digest": e.get("evidence_digest"),
                    }
                    for e in sorted(entries, key=lambda x: x["host_id"])
                ],
            }
        )
        return report

    def record_report(self, report_id: str, report: Mapping[str, Any]) -> dict[str, Any]:
        check_id(report_id, "report id")
        payload = dict(report)
        return self.store.put_record(self.pid, PLACEMENT_REPORT_KIND, report_id, payload)

    def report_is_current(self, report: Mapping[str, Any]) -> dict[str, Any]:
        """Recompute the report's evidence digest from current store state."""
        reasons: list[str] = []
        profile_id = report.get("profile_id")
        profile_version = report.get("profile_version")
        try:
            profile = self.profiles.get(profile_id, profile_version)
        except HarnessError:
            return {"current": False, "reasons": ["profile_missing"]}
        if profile.get("profile_digest") != report.get("profile_digest"):
            reasons.append("profile_changed")
        for entry in report.get("candidates", []):
            try:
                host = self.capabilities.get_host(entry["host_id"])
            except HarnessError:
                reasons.append(f"host_missing:{entry['host_id']}")
                continue
            if host.get("host_digest") != entry.get("host_digest"):
                reasons.append(f"host_changed:{entry['host_id']}")
            if "evidence_digest" in entry:
                summary = self.ledger.summarize(
                    profile_id, profile_version, host_id=entry["host_id"]
                )
                if summary["evidence_digest"] != entry["evidence_digest"]:
                    reasons.append(f"measurements_changed:{entry['host_id']}")
        return {"current": not reasons, "reasons": reasons}


# ---------------------------------------------------------------------------
# Execution lifecycle state machine, budgets and cancellation (CON-409..418)
# ---------------------------------------------------------------------------

LIFECYCLE_STATES = (
    "Created",
    "Validating",
    "Ready",
    "Running",
    "AwaitingApproval",
    "Verifying",
    "Interrupted",
    "Completed",
    "Rejected",
    "Failed",
    "Cancelled",
    "TimedOut",
    "BudgetExhausted",
)
TERMINAL_LIFECYCLE_STATES = frozenset(
    {"Rejected", "Completed", "Failed", "Cancelled", "TimedOut", "BudgetExhausted"}
)
LIFECYCLE_TRANSITIONS: dict[str, frozenset[str]] = {
    "Created": frozenset({"Validating", "Cancelled"}),
    "Validating": frozenset({"Ready", "Rejected", "Failed", "Cancelled"}),
    "Ready": frozenset({"Running", "Cancelled", "Failed"}),
    "Running": frozenset(
        {
            "Verifying",
            "AwaitingApproval",
            "Failed",
            "Cancelled",
            "TimedOut",
            "BudgetExhausted",
            "Interrupted",
        }
    ),
    "AwaitingApproval": frozenset({"Running", "Cancelled", "TimedOut"}),
    "Verifying": frozenset({"Running", "Completed", "Failed", "Cancelled"}),
    "Interrupted": frozenset({"Running", "Cancelled"}),
}
SESSION_RECORD_KIND = "execution_sessions"
DURABLE_EXECUTION_KIND = "execution_records"
OPERATION_KIND = "operations"
PARTIAL_ARTIFACT_KIND = "partial_artifacts"


class TerminalStateError(Conflict):
    """Raised when code tries to mutate or resume a terminal execution state."""


class ExecutionCancelled(HarnessError):
    """Raised when work observes that its cancellation scope is cancelled."""


class BudgetExceeded(HarnessError):
    """Raised when a metered resource would exceed a fail-closed budget."""

    def __init__(
        self,
        violation: str,
        message: str | None = None,
        *,
        details: Mapping[str, Any] | None = None,
    ):
        self.violation = violation
        self.details = dict(details or {})
        super().__init__(message or violation)


class LoopDetected(HarnessError):
    """Raised when repeated unproductive actions are detected."""

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None):
        self.details = dict(details or {})
        super().__init__(message)


class AmbiguousOutcome(HarnessError):
    """Raised when an operation may have executed but its response was lost."""


class ExecutionStateMachine:
    """Explicit lifecycle state machine with an audit history."""

    def __init__(
        self,
        initial: str = "Created",
        *,
        history: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        if initial not in LIFECYCLE_STATES:
            raise ValidationError(f"unknown execution state: {initial!r}")
        self.state = initial
        self.history: list[dict[str, Any]] = [dict(entry) for entry in (history or ())]
        if history:
            last = self.history[-1]
            if last.get("to") != initial:
                raise ValidationError("state machine history does not end at the initial state")
        else:
            self.history.append(
                {"from": None, "to": initial, "reason": "initialized", "at": utc_now()}
            )

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_LIFECYCLE_STATES

    def allowed_transitions(self) -> tuple[str, ...]:
        return tuple(sorted(LIFECYCLE_TRANSITIONS.get(self.state, frozenset())))

    def can_transition(self, target: str) -> bool:
        if target not in LIFECYCLE_STATES:
            return False
        if self.state in TERMINAL_LIFECYCLE_STATES:
            return False
        return target in LIFECYCLE_TRANSITIONS.get(self.state, frozenset())

    def transition(
        self,
        target: str,
        *,
        reason: str | None = None,
        failure_classification: str | None = None,
    ) -> dict[str, Any]:
        if target not in LIFECYCLE_STATES:
            raise ValidationError(f"unknown execution state: {target!r}")
        if self.state in TERMINAL_LIFECYCLE_STATES:
            raise TerminalStateError(f"cannot transition terminal state {self.state} to {target}")
        if target not in LIFECYCLE_TRANSITIONS.get(self.state, frozenset()):
            raise ValidationError(f"invalid execution transition: {self.state} -> {target}")
        entry = {
            "from": self.state,
            "to": target,
            "reason": reason or "transition",
            "at": utc_now(),
        }
        if failure_classification:
            entry["failure_classification"] = failure_classification
        self.state = target
        self.history.append(entry)
        return entry


class CancellationScope:
    """Cooperative cancellation token that propagates to children and operations."""

    def __init__(self, *, name: str | None = None, parent: CancellationScope | None = None) -> None:
        self.name = name
        self._lock = threading.RLock()
        self._cancelled = False
        self._reason: str | None = None
        self._callbacks: list[Callable[[str], None]] = []
        self._children: list[CancellationScope] = []
        self._operations: dict[str, dict[str, Any]] = {}
        self._parent = parent
        if parent is not None:
            parent._add_child(self)

    def _add_child(self, child: CancellationScope) -> None:
        with self._lock:
            self._children.append(child)
            if self._cancelled:
                child.cancel(self._reason or "parent_cancelled")

    def child(self, *, name: str | None = None) -> CancellationScope:
        return CancellationScope(name=name, parent=self)

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    @property
    def reason(self) -> str | None:
        with self._lock:
            return self._reason

    def on_cancel(self, callback: Callable[[str], None]) -> None:
        with self._lock:
            if self._cancelled:
                reason = self._reason or "cancelled"
            else:
                self._callbacks.append(callback)
                return
        callback(reason)

    def register_operation(self, operation_id: str) -> dict[str, Any]:
        operation_id = check_id(operation_id, "operation id")
        with self._lock:
            if operation_id in self._operations:
                raise ValidationError(f"operation already registered: {operation_id}")
            record = {
                "operation_id": operation_id,
                "status": "cancelled" if self._cancelled else "pending",
            }
            self._operations[operation_id] = record
            return dict(record)

    def start_operation(self, operation_id: str) -> dict[str, Any]:
        with self._lock:
            record = self._operations.get(operation_id)
            if record is None:
                raise ValidationError(f"operation is not registered: {operation_id}")
            if record["status"] in {"completed", "failed", "cancelled"}:
                return {"operation_id": operation_id, "status": record["status"], "changed": False}
            record["status"] = "cancelled" if self._cancelled else "started"
            return {
                "operation_id": operation_id,
                "status": record["status"],
                "changed": record["status"] == "started",
            }

    def complete_operation(self, operation_id: str, *, failed: bool = False) -> dict[str, Any]:
        with self._lock:
            record = self._operations.get(operation_id)
            if record is None:
                raise ValidationError(f"operation is not registered: {operation_id}")
            if record["status"] == "completed":
                return {"operation_id": operation_id, "status": "completed", "changed": False}
            if record["status"] in {"cancelled", "failed"}:
                return {"operation_id": operation_id, "status": record["status"], "changed": False}
            if record["status"] != "started":
                raise ValidationError(f"operation is not started: {operation_id}")
            record["status"] = "failed" if failed else "completed"
            return {"operation_id": operation_id, "status": record["status"], "changed": True}

    def operation_status(self, operation_id: str) -> str:
        with self._lock:
            record = self._operations.get(operation_id)
            if record is None:
                raise ValidationError(f"operation is not registered: {operation_id}")
            return str(record["status"])

    def cancel(self, reason: str = "cancelled") -> None:
        with self._lock:
            if self._cancelled:
                return
            self._cancelled = True
            self._reason = reason
            for record in self._operations.values():
                if record["status"] in {"pending", "started"}:
                    record["status"] = "cancelled"
            callbacks = list(self._callbacks)
            self._callbacks.clear()
            children = list(self._children)
        for callback in callbacks:
            callback(reason)
        for child in children:
            child.cancel(reason)

    def check(self) -> None:
        if self.cancelled:
            raise ExecutionCancelled(self.reason or "cancelled")

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "name": self.name,
                "cancelled": self._cancelled,
                "reason": self._reason,
                "children": len(self._children),
                "operations": {key: dict(value) for key, value in self._operations.items()},
            }


def check_cancellation(scope: CancellationScope | None) -> None:
    if scope is not None:
        scope.check()


def propagate_cancellation(
    parent: CancellationScope, child: CancellationScope, reason: str = "cancelled"
) -> None:
    parent.cancel(reason)


def _check_amount(value: Any, what: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise ValidationError(f"{what} must be a finite number")
    if value < 0:
        raise ValidationError(f"{what} must not be negative")
    return float(value)


class ExecutionBudget:
    """Wall-clock, token and financial budget with fail-closed accounting."""

    def __init__(
        self,
        *,
        max_wall_s: float | None = None,
        max_tokens: int | None = None,
        max_cost: float | None = None,
        cost_currency: str = "USD",
        cost_fails_closed: bool = True,
        clock: Callable[[], float] | None = None,
        started_at: float | None = None,
    ) -> None:
        self.max_wall_s = None if max_wall_s is None else _check_amount(max_wall_s, "max_wall_s")
        self.max_tokens = None if max_tokens is None else _check_amount(max_tokens, "max_tokens")
        self.max_cost = None if max_cost is None else _check_amount(max_cost, "max_cost")
        self.cost_currency = str(cost_currency or "USD")
        self.cost_fails_closed = bool(cost_fails_closed)
        self._clock = clock or time.monotonic
        self._started_at = started_at
        self._used_tokens = 0.0
        self._used_cost = 0.0
        self._used_wall_s = 0.0
        self._unmeasured_tokens = False
        self._unmeasured_cost = False
        self._violation: dict[str, Any] | None = None
        self._lock = threading.RLock()

    def start(self) -> float:
        with self._lock:
            if self._started_at is None:
                self._started_at = float(self._clock())
            return self._started_at

    @property
    def started_at(self) -> float | None:
        return self._started_at

    @property
    def elapsed_s(self) -> float:
        with self._lock:
            if self._started_at is None:
                return 0.0
            return max(0.0, float(self._clock()) - self._started_at)

    def _flag(self, violation: dict[str, Any]) -> dict[str, Any]:
        if self._violation is None:
            self._violation = violation
        return violation

    def check_time(self, now: float | None = None) -> dict[str, Any] | None:
        with self._lock:
            elapsed = (
                self.elapsed_s
                if now is None
                else max(0.0, _check_amount(now, "now") - self._check_started())
            )
            self._used_wall_s = max(self._used_wall_s, elapsed)
            if self.max_wall_s is not None and elapsed > self.max_wall_s:
                return self._flag(
                    {
                        "code": "time_budget_exceeded",
                        "limit_s": self.max_wall_s,
                        "elapsed_s": elapsed,
                        "message": f"elapsed time {elapsed:.3f}s exceeds limit {self.max_wall_s:.3f}s",
                    }
                )
            return None

    def _check_started(self) -> float:
        if self._started_at is None:
            self._started_at = float(self._clock())
        return self._started_at

    def check_tokens(
        self, tokens: float | None, *, measured: bool = True, model: str | None = None
    ) -> dict[str, Any] | None:
        with self._lock:
            if not measured or tokens is None:
                self._unmeasured_tokens = True
                if self.max_tokens is not None:
                    return self._flag(
                        {
                            "code": "token_usage_unknown",
                            "limit_tokens": self.max_tokens,
                            "model": model,
                            "message": "token usage could not be measured against a token budget",
                        }
                    )
                return None
            amount = _check_amount(tokens, "tokens")
            self._used_tokens += amount
            if self.max_tokens is not None and self._used_tokens > self.max_tokens:
                return self._flag(
                    {
                        "code": "token_budget_exceeded",
                        "limit_tokens": self.max_tokens,
                        "used_tokens": self._used_tokens,
                        "model": model,
                        "message": f"token usage {self._used_tokens:g} exceeds limit {self.max_tokens:g}",
                    }
                )
            return None

    def check_cost(
        self,
        cost: float | None,
        *,
        measured: bool = True,
        currency: str = "USD",
        model: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            if currency != self.cost_currency:
                raise ValidationError(
                    f"cost currency {currency!r} does not match budget currency {self.cost_currency!r}"
                )
            if not measured or cost is None:
                self._unmeasured_cost = True
                if self.max_cost is not None and self.cost_fails_closed:
                    return self._flag(
                        {
                            "code": "cost_unavailable",
                            "limit_cost": self.max_cost,
                            "currency": self.cost_currency,
                            "model": model,
                            "message": "cost could not be measured against a fail-closed cost budget",
                        }
                    )
                return None
            amount = _check_amount(cost, "cost")
            self._used_cost += amount
            if self.max_cost is not None and self._used_cost > self.max_cost:
                return self._flag(
                    {
                        "code": "cost_budget_exceeded",
                        "limit_cost": self.max_cost,
                        "used_cost": self._used_cost,
                        "currency": self.cost_currency,
                        "model": model,
                        "message": f"cost {self._used_cost:g} exceeds limit {self.max_cost:g}",
                    }
                )
            return None

    def check(self, now: float | None = None) -> dict[str, Any] | None:
        violation = self.check_time(now)
        with self._lock:
            if violation is None and self._violation is not None:
                violation = dict(self._violation)
            return violation

    def enforce(self, now: float | None = None) -> None:
        violation = self.check(now)
        if violation is not None:
            raise BudgetExceeded(violation["code"], violation["message"], details=violation)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "max_wall_s": self.max_wall_s,
                "max_tokens": self.max_tokens,
                "max_cost": self.max_cost,
                "cost_currency": self.cost_currency,
                "cost_fails_closed": self.cost_fails_closed,
                "started": self._started_at is not None,
                "used_wall_s": self._used_wall_s,
                "used_tokens": self._used_tokens,
                "used_cost": self._used_cost,
                "unmeasured_tokens": self._unmeasured_tokens,
                "unmeasured_cost": self._unmeasured_cost,
                "violation": dict(self._violation) if self._violation is not None else None,
            }


class LoopDetector:
    """Detects repeated unproductive action signatures in a bounded window."""

    def __init__(self, *, max_repeats: int = 3, window: int = 8) -> None:
        if isinstance(max_repeats, bool) or not isinstance(max_repeats, int) or max_repeats < 2:
            raise ValidationError("max_repeats must be an integer >= 2")
        if isinstance(window, bool) or not isinstance(window, int) or window < max_repeats:
            raise ValidationError("window must be >= max_repeats")
        self.max_repeats = max_repeats
        self.window = window
        self._signatures: list[str] = []
        self._progressed_actions = 0
        self._violation: dict[str, Any] | None = None
        self._lock = threading.RLock()

    def observe(self, signature: str, *, progressed: bool = False) -> dict[str, Any] | None:
        if not isinstance(signature, str) or not signature.strip():
            raise ValidationError("action signature must be a non-empty string")
        with self._lock:
            if self._violation is not None:
                return dict(self._violation)
            if progressed:
                self._progressed_actions += 1
                self._signatures.clear()
                return None
            self._signatures.append(signature.strip())
            if len(self._signatures) > self.window:
                self._signatures = self._signatures[-self.window :]
            for size in range(1, len(self._signatures) // 2 + 1):
                pattern = self._signatures[-size:]
                repeats = 0
                index = len(self._signatures)
                while index >= size and self._signatures[index - size : index] == pattern:
                    repeats += 1
                    index -= size
                if repeats >= self.max_repeats:
                    self._violation = {
                        "code": "repeated_loop",
                        "action": signature.strip(),
                        "pattern": list(pattern),
                        "repeats": repeats,
                        "window": list(self._signatures),
                        "message": f"repeated unproductive action {signature.strip()!r} x{repeats}",
                    }
                    return dict(self._violation)
            return None

    def detected(self) -> dict[str, Any] | None:
        with self._lock:
            return dict(self._violation) if self._violation is not None else None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "max_repeats": self.max_repeats,
                "window": self.window,
                "signatures": list(self._signatures),
                "progressed_actions": self._progressed_actions,
                "violation": dict(self._violation) if self._violation is not None else None,
            }


def evaluate_acceptance_criteria(criteria: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """All acceptance criteria must be explicitly verified for a passing result."""

    if isinstance(criteria, (str, bytes)) or not isinstance(criteria, Sequence) or not criteria:
        raise ValidationError("acceptance criteria must be a non-empty sequence")
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in criteria:
        if not isinstance(item, Mapping):
            raise ValidationError("acceptance criterion must be a mapping")
        criterion_id = check_id(item.get("criterion_id", item.get("id")), "acceptance criterion id")
        if criterion_id in seen:
            raise ValidationError(f"duplicate acceptance criterion: {criterion_id}")
        seen.add(criterion_id)
        verified = item.get("verified") is True or item.get("status") == "verified"
        results.append(
            {
                "criterion_id": criterion_id,
                "verified": bool(verified),
                "detail": item.get("detail", item.get("evidence")),
            }
        )
    failed = [result["criterion_id"] for result in results if not result["verified"]]
    return {
        "outcome": "passed" if not failed else "failed",
        "criteria": results,
        "failed_criteria": failed,
        "verified_count": len(results) - len(failed),
        "total_count": len(results),
    }


class ExecutionSession:
    """Durable, lock-protected execution lifecycle with budgets and cancellation."""

    def __init__(
        self,
        session_id: str,
        *,
        store: Store | None = None,
        pid: str | None = None,
        task_id: str | None = None,
        budget: ExecutionBudget | None = None,
        loop_detector: LoopDetector | None = None,
        parent: ExecutionSession | None = None,
        tracer: Any = None,
        created_at: str | None = None,
        _initial_state: str = "Created",
        _history: Sequence[Mapping[str, Any]] | None = None,
        _failure_classification: str | None = None,
        _criteria: Mapping[str, Any] | None = None,
        _verification: Mapping[str, Any] | None = None,
        _updated_at: str | None = None,
    ) -> None:
        self.session_id = check_id(session_id, "session id")
        if (store is None) != (pid is None):
            raise ValidationError("store and pid must be provided together")
        self.store = store
        self.pid = pid
        self.task_id = task_id
        self.created_at = created_at or utc_now()
        self.updated_at = _updated_at or self.created_at
        self._lock = threading.RLock()
        self._machine = ExecutionStateMachine(_initial_state, history=_history)
        self._failure_classification = _failure_classification
        self._criteria = dict(_criteria) if _criteria is not None else None
        self._verification = dict(_verification) if _verification is not None else None
        self._revision = len(self._machine.history)
        self._budget = budget or ExecutionBudget()
        self._loop = loop_detector or LoopDetector()
        self._cancellation_scope = (
            CancellationScope(name=self.session_id)
            if parent is None
            else parent.cancellation_scope.child(name=self.session_id)
        )
        self._tracer = tracer
        if self.store is not None:
            self._persist(previous_state=None, event="execution.session.created", reason="created")

    @property
    def state(self) -> str:
        with self._lock:
            return self._machine.state

    @property
    def terminal(self) -> bool:
        with self._lock:
            return self._machine.terminal

    @property
    def failure_classification(self) -> str | None:
        with self._lock:
            return self._failure_classification

    @property
    def cancellation_scope(self) -> CancellationScope:
        return self._cancellation_scope

    @property
    def budget(self) -> ExecutionBudget:
        return self._budget

    @property
    def loop_detector(self) -> LoopDetector:
        return self._loop

    @property
    def history(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(entry) for entry in self._machine.history]

    def allowed_transitions(self) -> tuple[str, ...]:
        with self._lock:
            return self._machine.allowed_transitions()

    def transition(
        self,
        target: str,
        *,
        reason: str | None = None,
        failure_classification: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            previous = self._machine.state
            self._machine.transition(
                target, reason=reason, failure_classification=failure_classification
            )
            if failure_classification is not None:
                self._failure_classification = failure_classification
            if target == "Cancelled" and not self._cancellation_scope.cancelled:
                self._cancellation_scope.cancel(reason or "cancelled")
            self._persist(
                previous_state=previous,
                event="execution.session.transition",
                reason=reason or "transition",
            )
            self._emit_trace(
                "lifecycle", target, {"from": previous, "reason": reason or "transition"}
            )
            return self.snapshot()

    def _transition_locked(
        self,
        target: str,
        *,
        reason: str | None = None,
        failure_classification: str | None = None,
    ) -> dict[str, Any]:
        previous = self._machine.state
        self._machine.transition(
            target, reason=reason, failure_classification=failure_classification
        )
        if failure_classification is not None:
            self._failure_classification = failure_classification
        if target == "Cancelled" and not self._cancellation_scope.cancelled:
            self._cancellation_scope.cancel(reason or "cancelled")
        self._persist(
            previous_state=previous,
            event="execution.session.transition",
            reason=reason or "transition",
        )
        self._emit_trace("lifecycle", target, {"from": previous, "reason": reason or "transition"})
        return self.snapshot()

    def _emit_trace(
        self, kind: str, name: str, attributes: Mapping[str, Any] | None = None
    ) -> None:
        if self._tracer is not None:
            self._tracer.emit(
                kind=kind,
                name=name,
                task_id=self.task_id or self.session_id,
                session_id=self.session_id,
                attributes=dict(attributes or {}),
            )

    def validate(self) -> dict[str, Any]:
        with self._lock:
            if self._machine.state != "Created":
                raise ValidationError(
                    f"session validation requires Created state, found {self._machine.state}"
                )
            self._transition_locked("Validating", reason="validation_started")
            return self.snapshot()

    def reject(self, reason: str = "validation_rejected") -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            if self._machine.state == "Validating":
                pass
            elif self._machine.state == "Created":
                self._transition_locked("Validating", reason="validation_started")
            else:
                raise ValidationError(f"cannot reject session from {self._machine.state}")
            return self._transition_locked(
                "Rejected", reason=reason, failure_classification="validation_rejected"
            )

    def start(self) -> dict[str, Any]:
        with self._lock:
            state = self._machine.state
            if state == "Created":
                self._transition_locked("Validating", reason="validation_started")
                state = "Validating"
            if state == "Validating":
                self._transition_locked("Ready", reason="validated")
                state = "Ready"
            if state != "Ready":
                raise ValidationError(f"cannot start session from {self._machine.state}")
            self._budget.start()
            return self._transition_locked("Running", reason="started")

    def await_approval(self, reason: str = "approval_required") -> dict[str, Any]:
        with self._lock:
            return self._transition_locked("AwaitingApproval", reason=reason)

    def approve(self, reason: str = "approved") -> dict[str, Any]:
        with self._lock:
            return self._transition_locked("Running", reason=reason)

    def submit_for_verification(self, reason: str = "work_complete") -> dict[str, Any]:
        with self._lock:
            return self._transition_locked("Verifying", reason=reason)

    def verify_completion(self, criteria: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        with self._lock:
            if self._machine.state != "Verifying":
                raise ValidationError(
                    f"verified completion requires Verifying state, found {self._machine.state}"
                )
            evaluation = evaluate_acceptance_criteria(criteria)
            self._criteria = dict(evaluation)
            self._verification = evaluation
            if evaluation["outcome"] == "passed":
                return self._transition_locked("Completed", reason="acceptance_criteria_verified")
            return self._transition_locked(
                "Failed",
                reason="acceptance_criteria_failed",
                failure_classification="verification_failed",
            )

    def complete(self) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            if self._machine.state != "Verifying":
                raise ValidationError(
                    f"verified completion requires Verifying state, found {self._machine.state}"
                )
            return self._transition_locked("Completed", reason="completed")

    def interrupt(self, reason: str = "interrupted") -> dict[str, Any]:
        with self._lock:
            return self._transition_locked("Interrupted", reason=reason)

    def resume(self, *, reason: str = "resumed") -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                raise TerminalStateError(
                    f"terminal session {self.session_id} in state {self._machine.state} cannot resume"
                )
            if self._machine.state != "Interrupted":
                raise ValidationError(
                    f"only Interrupted sessions can resume, found {self._machine.state}"
                )
            self._budget.start()
            return self._transition_locked("Running", reason=reason)

    def cancel(self, reason: str = "cancelled") -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            self._cancellation_scope.cancel(reason)
            result = self._transition_locked("Cancelled", reason=reason)
            return {**result, "changed": True}

    def fail(self, reason: str, *, classification: str = "execution_failed") -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            return self._transition_locked(
                "Failed", reason=reason, failure_classification=classification
            )

    def enforce_limits(self, now: float | None = None) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            violation = self._budget.check_time(now)
            if violation is not None:
                return self._transition_locked(
                    "TimedOut",
                    reason=violation["message"],
                    failure_classification="time_budget_exceeded",
                )
            if self._cancellation_scope.cancelled:
                self._cancellation_scope.check()
            return self.snapshot()

    def consume_tokens(
        self,
        tokens: float | None,
        *,
        measured: bool = True,
        model: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                raise TerminalStateError(
                    f"terminal session {self.session_id} in state {self._machine.state} cannot consume tokens"
                )
            violation = self._budget.check_tokens(tokens, measured=measured, model=model)
            if violation is not None:
                self._transition_locked(
                    "BudgetExhausted",
                    reason=violation["message"],
                    failure_classification=violation["code"],
                )
                raise BudgetExceeded(violation["code"], violation["message"], details=violation)
            self._persist(
                previous_state=self._machine.state,
                event="execution.session.budget",
                reason="tokens_consumed",
            )
            return self.snapshot()

    def record_cost(
        self,
        cost: float | None,
        *,
        measured: bool = True,
        currency: str = "USD",
        model: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                raise TerminalStateError(
                    f"terminal session {self.session_id} in state {self._machine.state} cannot record cost"
                )
            violation = self._budget.check_cost(
                cost, measured=measured, currency=currency, model=model
            )
            if violation is not None:
                self._transition_locked(
                    "BudgetExhausted",
                    reason=violation["message"],
                    failure_classification=violation["code"],
                )
                raise BudgetExceeded(violation["code"], violation["message"], details=violation)
            self._persist(
                previous_state=self._machine.state,
                event="execution.session.budget",
                reason="cost_recorded",
            )
            return self.snapshot()

    def observe_action(self, signature: str, *, progressed: bool = False) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                raise TerminalStateError(
                    f"terminal session {self.session_id} in state {self._machine.state} cannot observe actions"
                )
            violation = self._loop.observe(signature, progressed=progressed)
            if violation is not None:
                return self._transition_locked(
                    "Failed", reason=violation["message"], failure_classification="loop_detected"
                )
            return self.snapshot()

    def check_guards(self, now: float | None = None) -> dict[str, Any]:
        with self._lock:
            if self._machine.terminal:
                return self._unchanged_snapshot()
            if self._cancellation_scope.cancelled:
                self._cancellation_scope.check()
            return self.enforce_limits(now=now)

    def _unchanged_snapshot(self) -> dict[str, Any]:
        snapshot = self.snapshot()
        snapshot["changed"] = False
        return snapshot

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "schema_version": SCHEMA_VERSION,
                "session_id": self.session_id,
                "task_id": self.task_id,
                "state": self._machine.state,
                "terminal": self._machine.terminal,
                "failure_classification": self._failure_classification,
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "history": [dict(entry) for entry in self._machine.history],
                "allowed_transitions": list(self._machine.allowed_transitions()),
                "budget": self._budget.snapshot(),
                "loop_detector": self._loop.snapshot(),
                "cancellation": self._cancellation_scope.snapshot(),
                "verification": dict(self._verification)
                if self._verification is not None
                else None,
                "revision": self._revision,
            }

    def _record_payload(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "session_id": self.session_id,
            "task_id": self.task_id,
            "state": self._machine.state,
            "terminal": self._machine.terminal,
            "failure_classification": self._failure_classification,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": [dict(entry) for entry in self._machine.history],
            "verification": dict(self._verification) if self._verification is not None else None,
            "budget": self._budget.snapshot(),
            "loop_detector": self._loop.snapshot(),
            "cancellation": self._cancellation_scope.snapshot(),
            "revision": self._revision,
        }

    def _persist(self, *, previous_state: str | None, event: str, reason: str) -> None:
        self.updated_at = utc_now()
        self._revision = len(self._machine.history)
        if self.store is None or self.pid is None:
            return
        payload = self._record_payload()
        payload["record_digest"] = digest_object(payload)
        self.store.put_record(
            self.pid, SESSION_RECORD_KIND, self.session_id, payload, immutable=False
        )
        self.store.append_event(
            self.pid,
            event,
            {
                "session_id": self.session_id,
                "task_id": self.task_id,
                "from_state": previous_state,
                "to_state": self._machine.state,
                "reason": reason,
                "failure_classification": self._failure_classification,
            },
        )

    @classmethod
    def load(cls, store: Store, pid: str, session_id: str) -> ExecutionSession:
        record = store.get_record(pid, SESSION_RECORD_KIND, check_id(session_id, "session id"))
        stored_digest = record.get("record_digest")
        payload = {key: value for key, value in record.items() if key != "record_digest"}
        if stored_digest != digest_object(payload):
            raise ValidationError(f"execution session record digest mismatch: {session_id}")
        budget_data = record.get("budget") or {}
        saved_budget = ExecutionBudget(
            max_wall_s=budget_data.get("max_wall_s"),
            max_tokens=budget_data.get("max_tokens"),
            max_cost=budget_data.get("max_cost"),
            cost_currency=budget_data.get("cost_currency", "USD"),
            cost_fails_closed=bool(budget_data.get("cost_fails_closed", True)),
        )
        saved_budget._used_tokens = float(budget_data.get("used_tokens") or 0.0)
        saved_budget._used_cost = float(budget_data.get("used_cost") or 0.0)
        saved_budget._unmeasured_tokens = bool(budget_data.get("unmeasured_tokens"))
        saved_budget._unmeasured_cost = bool(budget_data.get("unmeasured_cost"))
        loop_data = record.get("loop_detector") or {}
        saved_loop = LoopDetector(
            max_repeats=int(loop_data.get("max_repeats") or 3),
            window=int(loop_data.get("window") or 8),
        )
        saved_loop._signatures = list(loop_data.get("signatures") or [])
        saved_loop._progressed_actions = int(loop_data.get("progressed_actions") or 0)
        saved_loop._violation = (
            dict(loop_data["violation"]) if loop_data.get("violation") is not None else None
        )
        session = cls(
            record["session_id"],
            store=store,
            pid=pid,
            task_id=record.get("task_id"),
            budget=saved_budget,
            loop_detector=saved_loop,
            created_at=record.get("created_at"),
            _initial_state=record["state"],
            _history=record.get("history") or None,
            _failure_classification=record.get("failure_classification"),
            _criteria=record.get("verification"),
            _verification=record.get("verification"),
            _updated_at=record.get("updated_at"),
        )
        session._revision = int(record.get("revision") or session._revision)
        return session


# ---------------------------------------------------------------------------
# Retry safety, idempotency and ambiguous outcomes (CON-431..434)
# ---------------------------------------------------------------------------

RETRY_SAFETIES = ("read_only", "idempotent", "consequential")


def check_retry_safety(safety: str) -> str:
    if not isinstance(safety, str) or safety not in RETRY_SAFETIES:
        raise ValidationError(
            f"retry safety must be one of {', '.join(RETRY_SAFETIES)}; got {safety!r}"
        )
    return safety


def classify_operation(
    operation: str, *, safety: str, description: str | None = None
) -> dict[str, Any]:
    if not isinstance(operation, str) or not operation.strip():
        raise ValidationError("operation must be a non-empty string")
    safety = check_retry_safety(safety)
    if safety == "read_only":
        retryable = True
        requires_key = False
        requires_reconciliation = False
        reason = "read-only operations have no side effects and may be retried automatically"
    elif safety == "idempotent":
        retryable = True
        requires_key = True
        requires_reconciliation = False
        reason = (
            "idempotent operations may be retried automatically when keyed by an idempotency key"
        )
    else:
        retryable = False
        requires_key = True
        requires_reconciliation = True
        reason = "consequential operations may not be repeated blindly; reconcile the outcome first"
    return {
        "operation": operation.strip(),
        "safety": safety,
        "description": description,
        "retryable_automatically": retryable,
        "requires_idempotency_key": requires_key,
        "requires_reconciliation": requires_reconciliation,
        "reason": reason,
    }


class ProviderError(HarnessError):
    """Base class for provider failures with retry classification."""

    classification = "provider_error"
    transient = False

    def __init__(
        self,
        message: str | None = None,
        *,
        classification: str | None = None,
        transient: bool | None = None,
    ) -> None:
        if classification is not None:
            self.classification = classification
        if transient is not None:
            self.transient = transient
        super().__init__(message or self.classification)


class ProviderDisconnected(ProviderError):
    classification = "disconnect"
    transient = True

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "provider connection lost")


class ProviderRateLimited(ProviderError):
    classification = "rate_limited"
    transient = True

    def __init__(self, message: str | None = None, *, retry_after_s: float | None = None) -> None:
        if retry_after_s is not None:
            retry_after_s = _check_amount(retry_after_s, "retry_after_s")
        self.retry_after_s = retry_after_s
        super().__init__(message or "provider rate limited")


class ProviderMalformedOutput(ProviderError):
    classification = "malformed_output"
    transient = False

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "provider returned malformed output")


def classify_provider_failure(error: BaseException) -> dict[str, Any]:
    if isinstance(error, ProviderRateLimited):
        return {
            "classification": "rate_limited",
            "transient": True,
            "retryable": True,
            "retry_after_s": error.retry_after_s,
            "message": str(error),
        }
    if isinstance(error, ProviderDisconnected):
        return {
            "classification": "disconnect",
            "transient": True,
            "retryable": True,
            "retry_after_s": None,
            "message": str(error),
        }
    if isinstance(error, ProviderMalformedOutput):
        return {
            "classification": "malformed_output",
            "transient": False,
            "retryable": False,
            "retry_after_s": None,
            "message": str(error),
        }
    if isinstance(error, ProviderError):
        return {
            "classification": error.classification,
            "transient": bool(error.transient),
            "retryable": bool(error.transient),
            "retry_after_s": getattr(error, "retry_after_s", None),
            "message": str(error),
        }
    if isinstance(error, (TimeoutError, ConnectionError, OSError)):
        return {
            "classification": "disconnect",
            "transient": True,
            "retryable": True,
            "retry_after_s": None,
            "message": str(error),
        }
    return {
        "classification": "unknown",
        "transient": False,
        "retryable": False,
        "retry_after_s": None,
        "message": str(error),
    }


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_s: float = 0.5
    max_delay_s: float = 30.0

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or self.max_attempts < 1
        ):
            raise ValidationError("max_attempts must be an integer >= 1")
        base = _check_amount(self.base_delay_s, "base_delay_s")
        maximum = _check_amount(self.max_delay_s, "max_delay_s")
        if maximum < base:
            raise ValidationError("max_delay_s must be >= base_delay_s")

    def delay_for(self, failed_attempt: int) -> float:
        if failed_attempt < 1:
            raise ValidationError("failed_attempt must be >= 1")
        return min(self.max_delay_s, self.base_delay_s * (2 ** (failed_attempt - 1)))

    def run(
        self,
        operation: Callable[[int], Any],
        *,
        safety: str = "idempotent",
        is_transient: Callable[[BaseException], bool] | None = None,
        retry_after: Callable[[BaseException], float | None] | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> dict[str, Any]:
        safety = check_retry_safety(safety)
        if not callable(operation):
            raise ValidationError("operation must be callable")
        sleeper = sleep or time.sleep
        transient_check = is_transient or (
            lambda error: classify_provider_failure(error)["transient"]
        )
        name = getattr(operation, "__name__", "operation")
        delays: list[float] = []
        retry_suppressed: str | None = None
        last_error: BaseException | None = None
        exhausted = False
        attempts = 0
        if safety == "consequential":
            retry_suppressed = "consequential_operation_requires_reconciliation"
        limit = 1 if safety == "consequential" else self.max_attempts
        for attempt in range(1, limit + 1):
            attempts = attempt
            try:
                value = operation(attempt)
            except Exception as error:  # noqa: BLE001 - classified below
                last_error = error
                classification = classify_provider_failure(error)
                if safety == "consequential":
                    retry_suppressed = "consequential_operation_requires_reconciliation"
                    break
                if not transient_check(error):
                    retry_suppressed = "non_transient_failure"
                    break
                if attempt >= self.max_attempts:
                    exhausted = True
                    break
                delay = self.delay_for(attempt)
                if retry_after is not None:
                    extra = retry_after(error)
                    if extra is not None:
                        delay = max(delay, _check_amount(extra, "retry_after_s"))
                delays.append(delay)
                sleeper(delay)
            else:
                result: dict[str, Any] = {
                    "operation": name,
                    "safety": safety,
                    "succeeded": True,
                    "attempts": attempts,
                    "value": value,
                    "error": None,
                    "failure_classification": None,
                    "transient": False,
                    "delays": delays,
                    "exhausted": False,
                    "retry_suppressed": None,
                }
                if safety != "read_only":
                    result["requires_idempotency_key"] = safety == "idempotent"
                return result
        assert last_error is not None
        classification = classify_provider_failure(last_error)
        return {
            "operation": name,
            "safety": safety,
            "succeeded": False,
            "attempts": attempts,
            "value": None,
            "error": str(last_error),
            "failure_classification": classification["classification"],
            "transient": classification["transient"],
            "delays": delays,
            "exhausted": exhausted,
            "retry_suppressed": retry_suppressed,
        }


def execute_with_retries(
    operation: Callable[[int], Any],
    *,
    policy: RetryPolicy | None = None,
    safety: str = "idempotent",
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    return (policy or RetryPolicy()).run(operation, safety=safety, sleep=sleep)


def execute_provider_call(
    call: Callable[[int], Any],
    *,
    policy: RetryPolicy | None = None,
    provider_id: str | None = None,
    validator: Callable[[Any], bool] | None = None,
    safety: str = "read_only",
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    if not callable(call):
        raise ValidationError("call must be callable")
    check_retry_safety(safety)

    def attempt(attempt_number: int) -> Any:
        value = call(attempt_number)
        if validator is not None:
            try:
                valid = validator(value)
            except Exception as error:
                raise ProviderMalformedOutput(
                    f"provider output failed validation: {error}"
                ) from error
            if not valid:
                raise ProviderMalformedOutput("provider output failed validation")
        return value

    result = (policy or RetryPolicy()).run(
        attempt,
        safety=safety,
        is_transient=lambda error: classify_provider_failure(error)["transient"],
        retry_after=lambda error: classify_provider_failure(error)["retry_after_s"],
        sleep=sleep,
    )
    result["provider_id"] = provider_id
    return result


class OperationJournal:
    """Persistent operation idempotency with reconciliation for ambiguous outcomes."""

    def __init__(self, store: Store, pid: str) -> None:
        self.store = store
        self.pid = check_id(pid, "principal id")
        self._lock = threading.RLock()

    def _record(self, operation_key: str) -> dict[str, Any]:
        record = self.store.get_record(
            self.pid, OPERATION_KIND, check_id(operation_key, "operation key")
        )
        stored_digest = record.get("record_digest")
        payload = {key: value for key, value in record.items() if key != "record_digest"}
        if stored_digest != digest_object(payload):
            raise ValidationError(f"operation record digest mismatch: {operation_key}")
        return record

    def _write(self, record: dict[str, Any]) -> dict[str, Any]:
        record = dict(record)
        record["updated_at"] = utc_now()
        record["record_digest"] = digest_object(
            {key: value for key, value in record.items() if key != "record_digest"}
        )
        self.store.put_record(
            self.pid, OPERATION_KIND, record["operation_key"], record, immutable=False
        )
        return dict(record)

    def get(self, operation_key: str) -> dict[str, Any]:
        return dict(self._record(operation_key))

    def begin(
        self,
        operation_key: str,
        request: Mapping[str, Any],
        *,
        safety: str = "consequential",
        retry_reconciled: bool = False,
    ) -> dict[str, Any]:
        check_id(operation_key, "operation key")
        if not isinstance(request, Mapping):
            raise ValidationError("request must be a mapping")
        safety = check_retry_safety(safety)
        request_digest = digest_object(dict(request))
        with self._lock:
            if not self.store.has_record(self.pid, OPERATION_KIND, operation_key):
                record = {
                    "schema_version": SCHEMA_VERSION,
                    "operation_key": operation_key,
                    "request_digest": request_digest,
                    "safety": safety,
                    "status": "pending",
                    "attempts": 1,
                    "created_at": utc_now(),
                    "updated_at": utc_now(),
                    "result": None,
                    "result_digest": None,
                    "error": None,
                    "reconciled": False,
                    "reconciliation": None,
                }
                record = self._write(record)
                self.store.append_event(
                    self.pid,
                    "operation.started",
                    {
                        "operation_key": operation_key,
                        "request_digest": request_digest,
                        "safety": safety,
                        "attempts": 1,
                    },
                )
                return {
                    "operation_key": operation_key,
                    "status": "pending",
                    "execute": True,
                    "safety": safety,
                    "replayed": False,
                    "in_progress": False,
                    "requires_reconciliation": False,
                    "retry_allowed": True,
                    "attempts": 1,
                    "result": None,
                }
            record = self._record(operation_key)
            if record["request_digest"] != request_digest:
                raise Conflict(
                    f"idempotency key {operation_key} was already used with a different request"
                )
            status = record["status"]
            if status == "committed":
                return {
                    "operation_key": operation_key,
                    "status": "committed",
                    "execute": False,
                    "safety": record["safety"],
                    "replayed": True,
                    "in_progress": False,
                    "requires_reconciliation": False,
                    "retry_allowed": False,
                    "attempts": record["attempts"],
                    "result": record.get("result"),
                }
            if status == "ambiguous":
                return {
                    "operation_key": operation_key,
                    "status": "ambiguous",
                    "execute": False,
                    "safety": record["safety"],
                    "replayed": True,
                    "in_progress": False,
                    "requires_reconciliation": True,
                    "retry_allowed": False,
                    "attempts": record["attempts"],
                    "result": None,
                    "message": "outcome is ambiguous; reconcile before retrying",
                }
            if status == "pending":
                return {
                    "operation_key": operation_key,
                    "status": "pending",
                    "execute": False,
                    "safety": record["safety"],
                    "replayed": True,
                    "in_progress": True,
                    "requires_reconciliation": False,
                    "retry_allowed": False,
                    "attempts": record["attempts"],
                    "result": None,
                    "message": "operation is already in progress",
                }
            if status == "failed":
                if record.get("reconciled") and not retry_reconciled:
                    return {
                        "operation_key": operation_key,
                        "status": "failed",
                        "execute": False,
                        "safety": record["safety"],
                        "replayed": True,
                        "in_progress": False,
                        "requires_reconciliation": False,
                        "retry_allowed": True,
                        "attempts": record["attempts"],
                        "result": None,
                        "message": "reconciliation found no committed effect; retry requires retry_reconciled=True",
                    }
                record["status"] = "pending"
                record["attempts"] = int(record["attempts"]) + 1
                record["error"] = None
                record["reconciled"] = False
                record["reconciliation"] = None
                record = self._write(record)
                self.store.append_event(
                    self.pid,
                    "operation.retried",
                    {
                        "operation_key": operation_key,
                        "attempts": record["attempts"],
                        "retry_reconciled": bool(retry_reconciled),
                    },
                )
                return {
                    "operation_key": operation_key,
                    "status": "pending",
                    "execute": True,
                    "safety": record["safety"],
                    "replayed": True,
                    "in_progress": False,
                    "requires_reconciliation": False,
                    "retry_allowed": True,
                    "attempts": record["attempts"],
                    "result": None,
                }
            raise ValidationError(f"unknown operation status: {status}")

    def commit(self, operation_key: str, result: Any) -> dict[str, Any]:
        result_digest = digest_object({"result": result})
        with self._lock:
            record = self._record(operation_key)
            if record["status"] == "committed":
                if record.get("result_digest") != result_digest:
                    raise Conflict(
                        f"operation {operation_key} already committed with a different result"
                    )
                return dict(record)
            if record["status"] not in {"pending", "ambiguous"}:
                raise ValidationError(
                    f"cannot commit operation {operation_key} from status {record['status']}"
                )
            record["status"] = "committed"
            record["result"] = result
            record["result_digest"] = result_digest
            record["error"] = None
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "operation.committed",
                {
                    "operation_key": operation_key,
                    "result_digest": result_digest,
                    "attempts": record["attempts"],
                },
            )
            return dict(record)

    def mark_ambiguous(
        self, operation_key: str, detail: str | None = None, *, error: str | None = None
    ) -> dict[str, Any]:
        with self._lock:
            record = self._record(operation_key)
            if record["status"] == "committed":
                return dict(record)
            record["status"] = "ambiguous"
            record["reconciled"] = False
            record["reconciliation"] = None
            record["error"] = error or detail or "ambiguous outcome"
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "operation.ambiguous",
                {
                    "operation_key": operation_key,
                    "attempts": record["attempts"],
                    "detail": detail,
                },
            )
            return dict(record)

    def mark_failed(self, operation_key: str, error: str) -> dict[str, Any]:
        with self._lock:
            record = self._record(operation_key)
            if record["status"] == "committed":
                raise Conflict(f"operation {operation_key} is already committed")
            record["status"] = "failed"
            record["error"] = error
            record["reconciled"] = False
            record["reconciliation"] = None
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "operation.failed",
                {"operation_key": operation_key, "error": error, "attempts": record["attempts"]},
            )
            return dict(record)

    def execute(
        self,
        operation_key: str,
        request: Mapping[str, Any],
        effect: Callable[[], Any],
        *,
        safety: str = "consequential",
        retry_reconciled: bool = False,
    ) -> dict[str, Any]:
        if not callable(effect):
            raise ValidationError("effect must be callable")
        decision = self.begin(
            operation_key, request, safety=safety, retry_reconciled=retry_reconciled
        )
        if not decision["execute"]:
            return {
                "operation_key": operation_key,
                "status": decision["status"],
                "executed": False,
                "result": decision.get("result"),
                "requires_reconciliation": decision["requires_reconciliation"],
                "replayed": decision["replayed"],
                "in_progress": decision.get("in_progress", False),
                "retry_allowed": decision["retry_allowed"],
                "attempts": decision["attempts"],
                "message": decision.get("message"),
            }
        attempts = decision["attempts"]
        try:
            value = effect()
        except AmbiguousOutcome as error:
            self.mark_ambiguous(operation_key, str(error), error=str(error))
            return {
                "operation_key": operation_key,
                "status": "ambiguous",
                "executed": True,
                "result": None,
                "requires_reconciliation": True,
                "replayed": False,
                "in_progress": False,
                "retry_allowed": False,
                "attempts": attempts,
                "error": str(error),
            }
        except Exception as error:  # noqa: BLE001 - recorded as a failed operation
            self.mark_failed(operation_key, str(error))
            return {
                "operation_key": operation_key,
                "status": "failed",
                "executed": True,
                "result": None,
                "requires_reconciliation": False,
                "replayed": False,
                "in_progress": False,
                "retry_allowed": True,
                "attempts": attempts,
                "error": str(error),
            }
        self.commit(operation_key, value)
        return {
            "operation_key": operation_key,
            "status": "committed",
            "executed": True,
            "result": value,
            "requires_reconciliation": False,
            "replayed": False,
            "in_progress": False,
            "retry_allowed": False,
            "attempts": attempts,
        }

    def reconcile(self, operation_key: str, resolver: Callable[[], Any]) -> dict[str, Any]:
        if not callable(resolver):
            raise ValidationError("resolver must be callable")
        with self._lock:
            record = self._record(operation_key)
            if record["status"] == "committed":
                return {
                    "operation_key": operation_key,
                    "status": "committed",
                    "result": record.get("result"),
                    "reconciled": False,
                    "requires_reconciliation": False,
                    "retry_allowed": False,
                    "message": "operation was already committed",
                }
            if record["status"] != "ambiguous":
                raise ValidationError(
                    f"only ambiguous operations can be reconciled; {operation_key} is {record['status']}"
                )
            decision = resolver()
            if isinstance(decision, str):
                outcome = decision
                result = None
            elif isinstance(decision, Mapping):
                outcome = decision.get("outcome", decision.get("status"))
                result = decision.get("result")
            else:
                raise ValidationError("resolver must return an outcome string or mapping")
            if outcome == "committed":
                record["status"] = "committed"
                record["result"] = result
                record["result_digest"] = digest_object({"result": result})
                record["reconciled"] = True
                record["reconciliation"] = "committed"
                record["error"] = None
                record = self._write(record)
                self.store.append_event(
                    self.pid,
                    "operation.reconciled",
                    {
                        "operation_key": operation_key,
                        "outcome": "committed",
                        "result_digest": record["result_digest"],
                    },
                )
                return {
                    "operation_key": operation_key,
                    "status": "committed",
                    "result": result,
                    "reconciled": True,
                    "requires_reconciliation": False,
                    "retry_allowed": False,
                }
            if outcome == "not_committed":
                record["status"] = "failed"
                record["error"] = "reconciliation found no committed effect"
                record["reconciled"] = True
                record["reconciliation"] = "not_committed"
                record = self._write(record)
                self.store.append_event(
                    self.pid,
                    "operation.reconciled",
                    {"operation_key": operation_key, "outcome": "not_committed"},
                )
                return {
                    "operation_key": operation_key,
                    "status": "failed",
                    "result": None,
                    "reconciled": True,
                    "requires_reconciliation": False,
                    "retry_allowed": True,
                }
            if outcome == "unknown":
                self.store.append_event(
                    self.pid,
                    "operation.reconciled",
                    {"operation_key": operation_key, "outcome": "unknown"},
                )
                return {
                    "operation_key": operation_key,
                    "status": "ambiguous",
                    "result": None,
                    "reconciled": False,
                    "requires_reconciliation": True,
                    "retry_allowed": False,
                }
            raise ValidationError(
                "resolver outcome must be 'committed', 'not_committed' or 'unknown'"
            )


# ---------------------------------------------------------------------------
# Durable execution records and partial artifact recovery (CON-435..438)
# ---------------------------------------------------------------------------


def _clone_json(value: Any) -> Any:
    if value is None:
        return None
    return json.loads(canonical_json(value))


class DurableExecutionLog:
    """Durable unit-by-unit execution records over verified checkpoints."""

    def __init__(self, store: Store, pid: str) -> None:
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.checkpoints = CheckpointStore(store, self.pid)
        self._lock = threading.RLock()

    def _checkpoint_id(self, execution_id: str, unit_index: int) -> str:
        return f"{execution_id}.u{unit_index}"

    def load(self, execution_id: str) -> dict[str, Any]:
        verification = self.verify(execution_id)
        if not verification["valid"]:
            raise ValidationError(
                f"execution record {execution_id} failed verification: {verification['problems']}"
            )
        return verification["record"]

    def verify(self, execution_id: str) -> dict[str, Any]:
        problems: list[str] = []
        execution_id = check_id(execution_id, "execution id")
        if not self.store.has_record(self.pid, DURABLE_EXECUTION_KIND, execution_id):
            raise NotFound(f"execution record does not exist: {execution_id}")
        record = self.store.get_record(self.pid, DURABLE_EXECUTION_KIND, execution_id)
        unsigned = {key: value for key, value in record.items() if key != "record_digest"}
        if digest_object(unsigned) != record.get("record_digest"):
            problems.append("record_digest_mismatch")
        completed = record.get("completed_units")
        if not isinstance(completed, list) or completed != list(range(len(completed))):
            problems.append("completed_units_not_contiguous")
            completed = []
        if record.get("next_unit_index") != len(completed):
            problems.append("next_unit_index_mismatch")
        total_units = record.get("total_units")
        if isinstance(total_units, bool) or not isinstance(total_units, int) or total_units < 0:
            problems.append("total_units_invalid")
        elif len(completed) > total_units:
            problems.append("completed_units_exceed_total")
        checkpoint_id = record.get("checkpoint_id")
        if checkpoint_id is not None:
            try:
                verification = self.checkpoints.verify(checkpoint_id)
            except NotFound:
                problems.append("checkpoint_missing")
            except HarnessError:
                problems.append("checkpoint_unreadable")
            else:
                if not verification["valid"]:
                    problems.append("checkpoint_invalid")
                elif verification["checkpoint"].get("unit_index") != record.get("next_unit_index"):
                    problems.append("checkpoint_unit_index_mismatch")
        elif completed:
            problems.append("checkpoint_missing")
        try:
            ledger_ok = self.store.verify_ledger(self.pid)
        except HarnessError:
            problems.append("ledger_invalid")
        else:
            if not ledger_ok:
                problems.append("ledger_invalid")
        return {"valid": not problems, "problems": problems, "record": record}

    def begin(
        self,
        execution_id: str,
        *,
        total_units: int,
        task_id: str | None = None,
        spec_digest: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        execution_id = check_id(execution_id, "execution id")
        if isinstance(total_units, bool) or not isinstance(total_units, int) or total_units < 0:
            raise ValidationError("total_units must be a non-negative integer")
        with self._lock:
            if self.store.has_record(self.pid, DURABLE_EXECUTION_KIND, execution_id):
                raise Conflict(f"execution record already exists: {execution_id}")
            now = created_at or utc_now()
            record = {
                "schema_version": SCHEMA_VERSION,
                "execution_id": execution_id,
                "task_id": task_id,
                "total_units": total_units,
                "spec_digest": spec_digest
                or digest_object({"execution_id": execution_id, "total_units": total_units}),
                "status": "running",
                "next_unit_index": 0,
                "completed_units": [],
                "state": None,
                "checkpoint_id": None,
                "created_at": now,
                "updated_at": now,
            }
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "execution.record.started",
                {
                    "execution_id": execution_id,
                    "task_id": task_id,
                    "total_units": total_units,
                },
            )
            return dict(record)

    def _write(self, record: dict[str, Any]) -> dict[str, Any]:
        record = dict(record)
        record["updated_at"] = utc_now()
        record["record_digest"] = digest_object(
            {key: value for key, value in record.items() if key != "record_digest"}
        )
        self.store.put_record(
            self.pid, DURABLE_EXECUTION_KIND, record["execution_id"], record, immutable=False
        )
        return record

    def _load_raw(self, execution_id: str) -> dict[str, Any]:
        return self.store.get_record(
            self.pid, DURABLE_EXECUTION_KIND, check_id(execution_id, "execution id")
        )

    def commit_unit(
        self,
        execution_id: str,
        unit_index: int,
        state: Any,
        *,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        if isinstance(unit_index, bool) or not isinstance(unit_index, int) or unit_index < 0:
            raise ValidationError("unit_index must be a non-negative integer")
        with self._lock:
            record = self._load_raw(execution_id)
            if record.get("status") == "completed":
                raise TerminalStateError(
                    f"completed execution {execution_id} cannot accept more units"
                )
            if record.get("status") == "interrupted":
                raise ValidationError(
                    f"execution {execution_id} is interrupted and must be resumed before committing units"
                )
            if unit_index != record["next_unit_index"]:
                raise ValidationError(
                    f"unit_index {unit_index} does not follow committed index {record['next_unit_index']}"
                )
            if unit_index >= record["total_units"]:
                raise ValidationError("unit_index exceeds total_units")
            cloned = _clone_json(state)
            checkpoint_id = self._checkpoint_id(execution_id, unit_index)
            self.checkpoints.write(
                checkpoint_id,
                run_id=execution_id,
                attempt_id=f"{execution_id}.durable",
                unit_index=unit_index + 1,
                state=cloned,
                manifest_digest=record["spec_digest"],
                created_at=created_at,
            )
            record["completed_units"] = [*record["completed_units"], unit_index]
            record["next_unit_index"] = unit_index + 1
            record["state"] = cloned
            record["checkpoint_id"] = checkpoint_id
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "execution.unit.committed",
                {
                    "execution_id": execution_id,
                    "unit_index": unit_index,
                    "next_unit_index": record["next_unit_index"],
                    "checkpoint_id": checkpoint_id,
                },
            )
            return dict(record)

    def interrupt(self, execution_id: str, reason: str = "interrupted") -> dict[str, Any]:
        with self._lock:
            record = self._load_raw(execution_id)
            if record.get("status") == "completed":
                raise TerminalStateError(
                    f"completed execution {execution_id} cannot be interrupted"
                )
            record["status"] = "interrupted"
            record["interrupt_reason"] = reason
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "execution.record.interrupted",
                {
                    "execution_id": execution_id,
                    "reason": reason,
                    "next_unit_index": record["next_unit_index"],
                },
            )
            return dict(record)

    def resume(self, execution_id: str, *, reason: str = "resumed") -> dict[str, Any]:
        with self._lock:
            record = self.load(execution_id)
            if record.get("status") == "completed":
                raise TerminalStateError(f"completed execution {execution_id} cannot resume")
            if record.get("status") != "interrupted":
                raise ValidationError(
                    f"execution {execution_id} is not interrupted; status is {record.get('status')}"
                )
            record["status"] = "running"
            record["resume_reason"] = reason
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "execution.record.resumed",
                {
                    "execution_id": execution_id,
                    "next_unit_index": record["next_unit_index"],
                    "reason": reason,
                },
            )
            return dict(record)

    def finalize(self, execution_id: str, state: Any = None) -> dict[str, Any]:
        with self._lock:
            record = self.load(execution_id)
            if record.get("status") == "completed":
                return record
            if record.get("next_unit_index") != record["total_units"]:
                raise ValidationError(
                    f"execution {execution_id} has {record['next_unit_index']} of {record['total_units']} units committed"
                )
            if state is not None:
                record["state"] = _clone_json(state)
            record["status"] = "completed"
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "execution.record.finalized",
                {
                    "execution_id": execution_id,
                    "total_units": record["total_units"],
                    "next_unit_index": record["next_unit_index"],
                },
            )
            return dict(record)

    def recover(self, execution_id: str) -> dict[str, Any]:
        verification = self.verify(execution_id)
        if not verification["valid"]:
            raise ValidationError(
                f"execution record {execution_id} failed verification: {verification['problems']}"
            )
        record = verification["record"]
        if record.get("status") == "completed":
            raise TerminalStateError(
                f"completed execution {execution_id} cannot be recovered as an interrupted execution"
            )
        if record.get("status") != "interrupted":
            raise ValidationError(
                f"execution {execution_id} is not interrupted; status is {record.get('status')}"
            )
        checkpoint = None
        checkpoint_id = record.get("checkpoint_id")
        if checkpoint_id is not None:
            checkpoint = self.checkpoints.load(checkpoint_id)
        return {
            "execution_id": execution_id,
            "status": "interrupted",
            "next_unit_index": record["next_unit_index"],
            "state": _clone_json(record.get("state")),
            "completed_units": list(record["completed_units"]),
            "checkpoint_id": checkpoint_id,
            "checkpoint": checkpoint,
            "total_units": record["total_units"],
            "recoverable": True,
        }


def run_durable_execution(
    store: Store,
    pid: str,
    execution_id: str,
    processor: Callable[[int, Any], Any],
    total_units: int,
    *,
    task_id: str | None = None,
    spec_digest: str | None = None,
    interrupt_after: int | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    if not callable(processor):
        raise ValidationError("processor must be callable")
    if isinstance(total_units, bool) or not isinstance(total_units, int) or total_units < 1:
        raise ValidationError("total_units must be an integer >= 1")
    if interrupt_after is not None and (
        isinstance(interrupt_after, bool)
        or not isinstance(interrupt_after, int)
        or interrupt_after < 1
    ):
        raise ValidationError("interrupt_after must be an integer >= 1")
    pid = check_id(pid, "principal id")
    log = DurableExecutionLog(store, pid)
    execution_id = check_id(execution_id, "execution id")
    if store.has_record(pid, DURABLE_EXECUTION_KIND, execution_id):
        existing = log._load_raw(execution_id)
        if existing.get("total_units") != total_units:
            raise ValidationError(
                f"total_units {total_units} does not match existing execution record {existing.get('total_units')}"
            )
        record = log.resume(execution_id)
        resumed = True
    else:
        record = log.begin(
            execution_id,
            total_units=total_units,
            task_id=task_id,
            spec_digest=spec_digest,
            created_at=created_at,
        )
        resumed = False
    start_index = record["next_unit_index"]
    state = _clone_json(record.get("state"))
    try:
        for unit_index in range(start_index, total_units):
            state = processor(unit_index, state)
            state = _clone_json(state)
            record = log.commit_unit(execution_id, unit_index, state)
            if interrupt_after is not None and unit_index + 1 == interrupt_after:
                record = log.interrupt(execution_id, reason="simulated_interruption")
                return {
                    "execution_id": execution_id,
                    "status": "interrupted",
                    "next_unit_index": record["next_unit_index"],
                    "completed_units": list(record["completed_units"]),
                    "state": _clone_json(record["state"]),
                    "checkpoint_id": record["checkpoint_id"],
                    "total_units": total_units,
                    "resumed": resumed,
                    "record": record,
                }
    except Exception:
        log.interrupt(execution_id, reason="processor_failed")
        raise
    record = log.finalize(execution_id, state=state)
    return {
        "execution_id": execution_id,
        "status": "completed",
        "next_unit_index": record["next_unit_index"],
        "completed_units": list(record["completed_units"]),
        "state": _clone_json(record["state"]),
        "checkpoint_id": record["checkpoint_id"],
        "total_units": total_units,
        "resumed": resumed,
        "record": record,
    }


class PartialArtifactStore:
    """Incomplete outputs stay partial until every verified chunk is committed."""

    def __init__(self, store: Store, pid: str) -> None:
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.registry = ArtifactRegistry(store, self.pid)
        self._lock = threading.RLock()

    def _artifact_id(self, partial_id: str) -> str:
        return f"{partial_id}.output"

    def _load(self, partial_id: str) -> dict[str, Any]:
        partial_id = check_id(partial_id, "partial artifact id")
        record = self.store.get_record(self.pid, PARTIAL_ARTIFACT_KIND, partial_id)
        unsigned = {key: value for key, value in record.items() if key != "record_digest"}
        if digest_object(unsigned) != record.get("record_digest"):
            raise ValidationError(f"partial artifact record digest mismatch: {partial_id}")
        return record

    def _write(self, record: dict[str, Any]) -> dict[str, Any]:
        record = dict(record)
        record["updated_at"] = utc_now()
        record["record_digest"] = digest_object(
            {key: value for key, value in record.items() if key != "record_digest"}
        )
        self.store.put_record(
            self.pid, PARTIAL_ARTIFACT_KIND, record["partial_id"], record, immutable=False
        )
        return dict(record)

    def begin(
        self,
        partial_id: str,
        *,
        expected_bytes: int,
        media_type: str = "application/octet-stream",
        created_at: str | None = None,
    ) -> dict[str, Any]:
        partial_id = check_id(partial_id, "partial artifact id")
        if (
            isinstance(expected_bytes, bool)
            or not isinstance(expected_bytes, int)
            or expected_bytes < 0
        ):
            raise ValidationError("expected_bytes must be a non-negative integer")
        if not isinstance(media_type, str) or not media_type:
            raise ValidationError("media_type must be a non-empty string")
        with self._lock:
            if self.store.has_record(self.pid, PARTIAL_ARTIFACT_KIND, partial_id):
                raise Conflict(f"partial artifact already exists: {partial_id}")
            now = created_at or utc_now()
            record = {
                "schema_version": SCHEMA_VERSION,
                "partial_id": partial_id,
                "artifact_id": self._artifact_id(partial_id),
                "expected_bytes": expected_bytes,
                "recorded_bytes": 0,
                "chunks": [],
                "media_type": media_type,
                "status": "partial",
                "output_digest": None,
                "created_at": now,
                "updated_at": now,
            }
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "artifact.partial.started",
                {
                    "partial_id": partial_id,
                    "expected_bytes": expected_bytes,
                    "artifact_id": record["artifact_id"],
                },
            )
            return dict(record)

    def append(self, partial_id: str, data: bytes) -> dict[str, Any]:
        if not isinstance(data, (bytes, bytearray)) or not data:
            raise ValidationError("partial artifact chunk must be non-empty bytes")
        chunk = bytes(data)
        with self._lock:
            record = self._load(partial_id)
            if record["status"] == "completed":
                raise ValidationError(f"partial artifact {partial_id} is already completed")
            if record["recorded_bytes"] + len(chunk) > record["expected_bytes"]:
                raise ValidationError("partial artifact chunk exceeds expected_bytes")
            digest = self.store.put_blob(self.pid, chunk)
            record["chunks"] = [
                *record["chunks"],
                {
                    "index": len(record["chunks"]),
                    "digest": digest,
                    "size": len(chunk),
                },
            ]
            record["recorded_bytes"] = record["recorded_bytes"] + len(chunk)
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "artifact.partial.chunk",
                {
                    "partial_id": partial_id,
                    "chunk_index": len(record["chunks"]) - 1,
                    "digest": digest,
                    "size": len(chunk),
                    "recorded_bytes": record["recorded_bytes"],
                },
            )
            return dict(record)

    def verify(self, partial_id: str) -> dict[str, Any]:
        problems: list[str] = []
        try:
            record = self._load(partial_id)
        except ValidationError:
            return {"valid": False, "problems": ["record_digest_mismatch"], "record": None}
        recorded_bytes = 0
        chunks = record.get("chunks") or []
        for position, chunk in enumerate(chunks):
            if chunk.get("index") != position:
                problems.append(f"chunk_index_mismatch:{position}")
            digest = chunk.get("digest")
            if not isinstance(digest, str) or not self.store.has_blob(self.pid, digest):
                problems.append(f"chunk_blob_missing:{position}")
                continue
            blob = self.store.get_blob(self.pid, digest)
            if f"sha256:{sha256_hex(blob)}" != digest:
                problems.append(f"chunk_blob_digest_mismatch:{position}")
            if len(blob) != chunk.get("size"):
                problems.append(f"chunk_size_mismatch:{position}")
            recorded_bytes += len(blob)
        if recorded_bytes != record.get("recorded_bytes"):
            problems.append("recorded_bytes_mismatch")
        if record["status"] == "completed":
            if not self.registry.exists(record["artifact_id"]):
                problems.append("completed_output_missing")
            elif not problems:
                assembled = b"".join(self._read_chunks(record))
                if record.get("output_digest") != f"sha256:{sha256_hex(assembled)}":
                    problems.append("output_digest_mismatch")
                if len(assembled) != record.get("recorded_bytes"):
                    problems.append("output_size_mismatch")
        return {"valid": not problems, "problems": problems, "record": record}

    def _read_chunks(self, record: Mapping[str, Any]) -> list[bytes]:
        return [
            self.store.get_blob(self.pid, chunk["digest"]) for chunk in record.get("chunks") or []
        ]

    def status(self, partial_id: str) -> dict[str, Any]:
        record = self._load(partial_id)
        return {
            "partial_id": record["partial_id"],
            "status": record["status"],
            "recorded_bytes": record["recorded_bytes"],
            "expected_bytes": record["expected_bytes"],
            "complete": record["recorded_bytes"] == record["expected_bytes"],
            "artifact_id": record["artifact_id"],
        }

    def recover(self, partial_id: str) -> dict[str, Any]:
        verification = self.verify(partial_id)
        record = verification["record"]
        if record is None:
            return {
                "partial_id": partial_id,
                "valid": False,
                "problems": verification["problems"],
                "complete": False,
                "next_chunk_index": 0,
                "recorded_bytes": 0,
                "expected_bytes": 0,
                "status": "unknown",
            }
        recorded = record.get("recorded_bytes", 0)
        return {
            "partial_id": partial_id,
            "valid": verification["valid"],
            "problems": verification["problems"],
            "complete": verification["valid"] and recorded == record["expected_bytes"],
            "next_chunk_index": len(record.get("chunks") or []),
            "recorded_bytes": recorded,
            "expected_bytes": record["expected_bytes"],
            "status": record["status"],
            "artifact_id": record["artifact_id"],
        }

    def finalize(self, partial_id: str) -> dict[str, Any]:
        with self._lock:
            verification = self.verify(partial_id)
            if not verification["valid"]:
                raise ValidationError(
                    f"partial artifact {partial_id} failed verification: {verification['problems']}"
                )
            record = verification["record"]
            if record["status"] == "completed":
                artifact = self.registry.get(record["artifact_id"])
                return {
                    "partial_id": partial_id,
                    "status": "completed",
                    "artifact_id": record["artifact_id"],
                    "artifact": artifact,
                    "bytes": record["recorded_bytes"],
                    "output_digest": record["output_digest"],
                }
            if record["recorded_bytes"] != record["expected_bytes"]:
                raise ValidationError(
                    f"partial artifact {partial_id} is incomplete: "
                    f"{record['recorded_bytes']} of {record['expected_bytes']} bytes"
                )
            assembled = b"".join(self._read_chunks(record))
            output_digest = f"sha256:{sha256_hex(assembled)}"
            artifact_id = record["artifact_id"]
            if self.registry.exists(artifact_id):
                existing = self.registry.read_bytes(artifact_id)
                if existing != assembled:
                    raise Conflict(
                        f"existing output artifact {artifact_id} does not match finalized bytes"
                    )
                artifact = self.registry.get(artifact_id)
            else:
                artifact = self.registry.create(
                    artifact_id,
                    owner=self.pid,
                    artifact_type="execution_output",
                    data=assembled,
                    media_type=record["media_type"],
                    metadata={
                        "partial_id": partial_id,
                        "expected_bytes": record["expected_bytes"],
                        "chunks": len(record["chunks"]),
                    },
                )
            record["status"] = "completed"
            record["output_digest"] = output_digest
            record = self._write(record)
            self.store.append_event(
                self.pid,
                "artifact.partial.finalized",
                {
                    "partial_id": partial_id,
                    "artifact_id": artifact_id,
                    "output_digest": output_digest,
                    "bytes": len(assembled),
                },
            )
            return {
                "partial_id": partial_id,
                "status": "completed",
                "artifact_id": artifact_id,
                "artifact": artifact,
                "bytes": len(assembled),
                "output_digest": output_digest,
            }

    def as_completed(self, partial_id: str) -> dict[str, Any]:
        record = self._load(partial_id)
        if record["status"] != "completed":
            raise ValidationError(
                f"partial artifact {partial_id} is {record['status']} and cannot be used as a completed output"
            )
        artifact_id = record["artifact_id"]
        if not self.registry.exists(artifact_id):
            raise ValidationError(f"completed output artifact is missing: {artifact_id}")
        verification = self.registry.verify(artifact_id)
        if not verification.get("valid", False):
            raise ValidationError(
                f"completed output artifact failed verification: {verification.get('problems')}"
            )
        return self.registry.get(artifact_id)
