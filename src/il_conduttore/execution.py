"""Execution manifests, metering and compute-economics contracts (H20/H21/H39).

Everything here is deterministic and offline: hosts are registered capability
records, workloads are simulated by caller-supplied pure processors, and no
network call or real model execution occurs.  Missing measurements are
represented explicitly as ``unavailable`` with a reason and are never coerced
to zero.  Incomplete mandatory metering downgrades a successful attempt while
keeping its outputs.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .artifacts import ArtifactRegistry
from .core import (
    AccessDenied,
    HarnessError,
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
        import json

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
