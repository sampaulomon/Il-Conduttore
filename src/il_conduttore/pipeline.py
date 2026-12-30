"""Declarative, resumable pipelines and immutable experiment/run specs (H08).

Pipelines are versioned stage DAGs.  Experiment and run specifications are
resolved and persisted immutably before work starts; stage attempts,
interruptions, reuse, failures, metering and completion are recorded separately.
Completion is committed only after every stage output validates and mandatory
metering is complete.  All execution is deterministic and offline.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .artifacts import ArtifactRegistry
from .core import (
    Conflict,
    HarnessError,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    utc_now,
)
from .execution import MeteringRegistry, check_metering

SCHEMA_VERSION = "1.0"
PIPELINE_KIND = "pipelines"
EXPERIMENT_KIND = "experiments"
RUN_KIND = "runs"
RUN_STATE_KIND = "run_states"
STAGE_ATTEMPT_KIND = "stage_attempts"

RUN_STATES = frozenset({"pending", "running", "succeeded", "failed", "cancelled", "interrupted"})
TERMINAL_STATES = frozenset({"succeeded", "failed", "cancelled"})
STAGE_KEYS = frozenset(
    {
        "stage_id",
        "implementation",
        "version",
        "depends_on",
        "params",
        "recovery",
        "external_inputs",
    }
)
RECOVERY_MODES = frozenset({"recompute"})


class PipelineInterrupted(HarnessError):
    """Raised by an interruption hook at a named pipeline boundary."""


@dataclass(frozen=True)
class OutputSpec:
    artifact_id: str
    data: bytes | str
    artifact_type: str = "stage_output"
    media_type: str = "application/octet-stream"
    fingerprint_type: str = "content"
    fingerprint_payload: Any = None
    representation: Any = None
    purposes: tuple[str, ...] = ("research",)


@dataclass(frozen=True)
class StageOutcome:
    outputs: tuple[OutputSpec, ...] = ()
    metering_fields: Mapping[str, Any] | None = None
    accepted: bool = True
    result: Any = None


@dataclass(frozen=True)
class StageContext:
    run_id: str
    experiment_id: str
    pipeline_id: str
    pipeline_version: str
    stage_id: str
    implementation: str
    version: str
    params: Mapping[str, Any]
    attempt: int
    inputs: Mapping[str, tuple[str, ...]]
    input_artifact_ids: tuple[str, ...]
    environment: Mapping[str, Any]
    attempts_before: int = 0

    def artifact_id(self, suffix: str = "out") -> str:
        """Return a unique artifact id for the current attempt."""
        return f"{self.run_id}.{self.stage_id}.{suffix}.a{self.attempt}"


def _validate_stage_spec(stage: Any) -> dict[str, Any]:
    if not isinstance(stage, Mapping):
        raise ValidationError("stage spec must be a mapping")
    unknown = sorted(set(stage) - STAGE_KEYS)
    if unknown:
        raise ValidationError(f"unknown stage spec fields: {unknown}")
    stage_id = check_id(stage.get("stage_id"), "stage id")
    implementation = stage.get("implementation")
    version = stage.get("version")
    if not isinstance(implementation, str) or not implementation:
        raise ValidationError(f"stage {stage_id} requires non-empty implementation")
    if not isinstance(version, str) or not version:
        raise ValidationError(f"stage {stage_id} requires non-empty version")
    depends_on = stage.get("depends_on", [])
    if not isinstance(depends_on, Sequence) or isinstance(depends_on, (str, bytes)):
        raise ValidationError(f"stage {stage_id} depends_on must be a sequence")
    deps = [check_id(dep, "dependency stage id") for dep in depends_on]
    if len(set(deps)) != len(deps):
        raise ValidationError(f"stage {stage_id} has duplicate dependencies")
    if stage_id in deps:
        raise ValidationError(f"stage {stage_id} cannot depend on itself")
    params = stage.get("params", {})
    if not isinstance(params, Mapping):
        raise ValidationError(f"stage {stage_id} params must be a mapping")
    recovery = stage.get("recovery", "recompute")
    if recovery not in RECOVERY_MODES:
        raise ValidationError(f"stage {stage_id} has unsupported recovery {recovery!r}")
    external_inputs = stage.get("external_inputs", [])
    if not isinstance(external_inputs, Sequence) or isinstance(external_inputs, (str, bytes)):
        raise ValidationError(f"stage {stage_id} external_inputs must be a sequence")
    external = sorted({check_id(item, "external input id") for item in external_inputs})
    canonical_json(dict(params))
    return {
        "stage_id": stage_id,
        "implementation": implementation,
        "version": version,
        "depends_on": sorted(deps),
        "params": dict(params),
        "recovery": recovery,
        "external_inputs": external,
    }


def resolve_pipeline(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and topologically resolve a versioned stage DAG."""
    if not isinstance(spec, Mapping):
        raise ValidationError("pipeline spec must be a mapping")
    pipeline_id = check_id(spec.get("pipeline_id"), "pipeline id")
    version = spec.get("version")
    if not isinstance(version, str) or not version:
        raise ValidationError("pipeline version must be non-empty")
    stages_in = spec.get("stages")
    if not isinstance(stages_in, Sequence) or isinstance(stages_in, (str, bytes)):
        raise ValidationError("pipeline stages must be a sequence")
    if not stages_in:
        raise ValidationError("pipeline requires at least one stage")
    stages = [_validate_stage_spec(stage) for stage in stages_in]
    ids = [stage["stage_id"] for stage in stages]
    if len(set(ids)) != len(ids):
        raise ValidationError("duplicate stage id in pipeline")
    by_id = {stage["stage_id"]: stage for stage in stages}
    for stage in stages:
        for dep in stage["depends_on"]:
            if dep not in by_id:
                raise ValidationError(f"stage {stage['stage_id']} depends on unknown stage {dep}")
    # Kahn topological sort with declaration order as deterministic tie-break.
    order: list[str] = []
    remaining = {stage["stage_id"]: set(stage["depends_on"]) for stage in stages}
    declaration = {stage["stage_id"]: index for index, stage in enumerate(stages)}
    while remaining:
        ready = sorted(
            (sid for sid, deps in remaining.items() if not deps),
            key=lambda sid: declaration[sid],
        )
        if not ready:
            raise ValidationError("pipeline contains a dependency cycle")
        for sid in ready:
            order.append(sid)
            del remaining[sid]
        for deps in remaining.values():
            deps.difference_update(ready)
    resolved: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "pipeline_id": pipeline_id,
        "version": version,
        "stages": stages,
        "order": order,
        "dependents": {
            sid: sorted(other["stage_id"] for other in stages if sid in other["depends_on"])
            for sid in order
        },
    }
    resolved["pipeline_digest"] = digest_object(resolved)
    return resolved


def _recipe_for(pipeline: Mapping[str, Any], stage: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "pipeline_id": pipeline["pipeline_id"],
        "pipeline_version": pipeline["version"],
        "stage_id": stage["stage_id"],
        "implementation": stage["implementation"],
        "version": stage["version"],
        "params": stage["params"],
    }


class PipelineRunner:
    """Persists immutable specs, runs stage DAGs and supports verified resume."""

    def __init__(self, store: Store, pid: str):
        self.store = store
        self.pid = check_id(pid, "principal id")
        self.artifacts = ArtifactRegistry(store, pid)
        self.meter = MeteringRegistry(store, pid)
        self._executors: dict[tuple[str, str], Callable[[StageContext], StageOutcome]] = {}

    # -- registries and immutable specs --------------------------------
    def register_executor(
        self,
        implementation: str,
        version: str,
        fn: Callable[[StageContext], StageOutcome],
    ) -> None:
        if not callable(fn):
            raise ValidationError("executor must be callable")
        key = (implementation, version)
        if key in self._executors:
            raise Conflict(f"executor {implementation}@{version} already registered")
        self._executors[key] = fn

    def register_pipeline(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        resolved = resolve_pipeline(spec)
        rid = f"{resolved['pipeline_id']}.v{resolved['version']}"
        existing = (
            self.store.get_record(self.pid, PIPELINE_KIND, rid)
            if self.store.has_record(self.pid, PIPELINE_KIND, rid)
            else None
        )
        if existing is not None and existing.get("pipeline_digest") != resolved["pipeline_digest"]:
            raise Conflict(f"pipeline {rid} already registered with different content")
        return self.store.put_record(self.pid, PIPELINE_KIND, rid, resolved)

    def get_pipeline(self, pipeline_id: str, version: str) -> dict[str, Any]:
        rid = f"{check_id(pipeline_id, 'pipeline id')}.v{version}"
        return self.store.get_record(self.pid, PIPELINE_KIND, rid)

    def register_experiment(
        self,
        experiment_id: str,
        *,
        study_id: str,
        pipeline_id: str,
        pipeline_version: str,
        inputs: Mapping[str, Any] | None = None,
        environment: Mapping[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        check_id(experiment_id, "experiment id")
        check_id(study_id, "study id")
        check_id(pipeline_id, "pipeline id")
        check_id(pipeline_version, "pipeline version")
        pipeline = self.get_pipeline(pipeline_id, pipeline_version)
        normalized_inputs = dict(inputs) if inputs is not None else {}
        normalized_env = dict(environment) if environment is not None else {}
        canonical_json(normalized_inputs)
        canonical_json(normalized_env)
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "experiment_id": experiment_id,
            "study_id": study_id,
            "pipeline_id": pipeline_id,
            "pipeline_version": pipeline_version,
            "pipeline_digest": pipeline["pipeline_digest"],
            "inputs": normalized_inputs,
            "environment": normalized_env,
            "created_at": created_at or utc_now(),
        }
        record["spec_digest"] = digest_object(
            {k: v for k, v in record.items() if k != "spec_digest"}
        )
        if self.store.has_record(self.pid, EXPERIMENT_KIND, experiment_id):
            existing = self.store.get_record(self.pid, EXPERIMENT_KIND, experiment_id)
            if existing != record:
                raise Conflict(f"experiment {experiment_id} already exists")
            return existing
        stored = self.store.put_record(self.pid, EXPERIMENT_KIND, experiment_id, record)
        self.store.append_event(
            self.pid,
            "experiment.registered",
            {"experiment_id": experiment_id, "spec_digest": record["spec_digest"]},
            timestamp=record["created_at"],
        )
        return stored

    def resolve_run(
        self,
        run_id: str,
        *,
        experiment_id: str,
        environment: Mapping[str, Any] | None = None,
        parameters: Mapping[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Persist an immutable resolved run specification before any work."""
        check_id(run_id, "run id")
        experiment = self.store.get_record(
            self.pid, EXPERIMENT_KIND, check_id(experiment_id, "experiment id")
        )
        pipeline = self.get_pipeline(experiment["pipeline_id"], experiment["pipeline_version"])
        call_env = dict(environment) if environment is not None else dict(experiment["environment"])
        canonical_json(call_env)
        call_params = dict(parameters) if parameters is not None else {}
        canonical_json(call_params)
        stage_specs = {stage["stage_id"]: stage for stage in pipeline["stages"]}
        resolved_stages = []
        for stage_id in pipeline["order"]:
            stage = stage_specs[stage_id]
            resolved_stages.append(
                {
                    "stage_id": stage_id,
                    "implementation": stage["implementation"],
                    "version": stage["version"],
                    "depends_on": list(stage["depends_on"]),
                    "params": dict(stage["params"]),
                    "recovery": stage["recovery"],
                    "external_inputs": list(stage.get("external_inputs", [])),
                    "recipe_digest": digest_object(_recipe_for(pipeline, stage)),
                }
            )
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "experiment_id": experiment_id,
            "study_id": experiment["study_id"],
            "pipeline_id": experiment["pipeline_id"],
            "pipeline_version": experiment["pipeline_version"],
            "pipeline_digest": experiment["pipeline_digest"],
            "experiment_spec_digest": experiment["spec_digest"],
            "order": list(pipeline["order"]),
            "stages": resolved_stages,
            "dependents": pipeline["dependents"],
            "environment": call_env,
            "parameters": call_params,
            "created_at": created_at or utc_now(),
        }
        record["spec_digest"] = digest_object(
            {k: v for k, v in record.items() if k != "spec_digest"}
        )
        if self.store.has_record(self.pid, RUN_KIND, run_id):
            existing = self.store.get_record(self.pid, RUN_KIND, run_id)
            if existing.get("spec_digest") != record["spec_digest"]:
                raise Conflict(f"run {run_id} already resolved with different specification")
            return existing
        stored = self.store.put_record(self.pid, RUN_KIND, run_id, record)
        state: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "run_id": run_id,
            "experiment_id": experiment_id,
            "spec_digest": record["spec_digest"],
            "status": "pending",
            "stages": {
                stage["stage_id"]: {
                    "status": "pending",
                    "attempts": [],
                    "outputs": [],
                    "metering_id": None,
                    "failure_classification": None,
                    "updated_at": record["created_at"],
                }
                for stage in resolved_stages
            },
            "reuse_count": 0,
            "created_at": record["created_at"],
            "updated_at": record["created_at"],
            "completed_at": None,
        }
        self._save_state(state)
        self.store.append_event(
            self.pid,
            "run.resolved",
            {"run_id": run_id, "spec_digest": record["spec_digest"]},
            timestamp=record["created_at"],
        )
        return stored

    def get_run(self, run_id: str) -> dict[str, Any]:
        return self.store.get_record(self.pid, RUN_KIND, check_id(run_id, "run id"))

    def get_state(self, run_id: str) -> dict[str, Any]:
        return self.store.get_record(self.pid, RUN_STATE_KIND, check_id(run_id, "run id"))

    def _save_state(self, state: dict[str, Any]) -> None:
        state["updated_at"] = utc_now()
        self.store.put_record(self.pid, RUN_STATE_KIND, state["run_id"], state, immutable=False)

    def _transition(self, state: dict[str, Any], stage_id: str, status: str, **extra: Any) -> None:
        stage_state = state["stages"][stage_id]
        stage_state["status"] = status
        stage_state["updated_at"] = utc_now()
        stage_state.update(extra)
        self._save_state(state)
        self.store.append_event(
            self.pid,
            "stage.state",
            {"run_id": state["run_id"], "stage_id": stage_id, "status": status},
        )

    # -- execution -----------------------------------------------------
    def _stage_inputs(
        self,
        run: Mapping[str, Any],
        state: Mapping[str, Any],
        stage: Mapping[str, Any],
    ) -> tuple[dict[str, tuple[str, ...]], list[dict[str, str]]]:
        inputs: dict[str, tuple[str, ...]] = {}
        declarations: list[dict[str, str]] = []
        for dep in stage["depends_on"]:
            dep_outputs = tuple(output["artifact_id"] for output in state["stages"][dep]["outputs"])
            inputs[dep] = dep_outputs
            for artifact_id in dep_outputs:
                declarations.append({"artifact_id": artifact_id, "role": f"stage:{dep}"})
        for artifact_id in stage.get("external_inputs", []):
            if not self.artifacts.exists(artifact_id):
                raise ValidationError(
                    f"stage {stage['stage_id']} external input {artifact_id} does not exist"
                )
            declarations.append({"artifact_id": artifact_id, "role": "source"})
        return inputs, declarations

    def _verify_stage_reusable(
        self,
        run: Mapping[str, Any],
        state: Mapping[str, Any],
        stage: Mapping[str, Any],
    ) -> tuple[bool, list[str]]:
        stage_state = state["stages"][stage["stage_id"]]
        if stage_state["status"] != "succeeded":
            return False, ["stage_not_succeeded"]
        reasons: list[str] = []
        outputs = stage_state.get("outputs", [])
        if not outputs:
            return False, ["no_outputs"]
        inputs, declarations = self._stage_inputs(run, state, stage)
        dep_stage_ids = stage["depends_on"]
        for dep in dep_stage_ids:
            if not inputs.get(dep):
                reasons.append(f"missing_upstream_output:{dep}")
        if reasons:
            return False, reasons
        recipe = {
            "pipeline_id": run["pipeline_id"],
            "pipeline_version": run["pipeline_version"],
            "stage_id": stage["stage_id"],
            "implementation": stage["implementation"],
            "version": stage["version"],
            "params": stage["params"],
        }
        metering_id = stage_state.get("metering_id")
        if not metering_id or not self.meter.exists(metering_id):
            reasons.append("metering_missing")
        elif not check_metering(self.meter.get(metering_id), purpose="execution")["complete"]:
            reasons.append("metering_incomplete")
        for output in outputs:
            artifact_id = output["artifact_id"]
            if not self.artifacts.exists(artifact_id):
                reasons.append(f"output_missing:{artifact_id}")
                continue
            decision = self.artifacts.check_reuse(
                artifact_id,
                inputs=declarations,
                recipe=recipe,
                execution_conditions=dict(run["environment"]),
            )
            if not decision.reusable:
                reasons.extend(f"{artifact_id}:{reason}" for reason in decision.reasons)
        return not reasons, sorted(set(reasons))

    def _dirty_closure(self, run: Mapping[str, Any], seeds: Iterable[str]) -> set[str]:
        dirty = set()
        stack = list(seeds)
        while stack:
            current = stack.pop()
            if current in dirty:
                continue
            dirty.add(current)
            stack.extend(run["dependents"].get(current, []))
        return dirty

    def run(
        self,
        run_id: str,
        *,
        recompute: Iterable[str] = (),
        interrupt_hook: Callable[[str, str], None] | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Run or resume a resolved run; verified boundaries are reused."""
        run = self.get_run(run_id)
        state = self.get_state(run_id)
        if state["status"] == "succeeded":
            raise Conflict(f"run {run_id} is already committed as succeeded")
        recompute_set = {check_id(sid, "stage id") for sid in recompute}
        stage_by_id = {stage["stage_id"]: stage for stage in run["stages"]}
        unknown = sorted(recompute_set - set(stage_by_id))
        if unknown:
            raise ValidationError(f"unknown recompute stage ids: {unknown}")

        stage_states_before = state["stages"]
        seeds = set(recompute_set)
        for stage_id, stage in stage_by_id.items():
            if stage_states_before[stage_id]["status"] in (
                "interrupted",
                "failed",
                "running",
                "cancelled",
            ):
                seeds.add(stage_id)
        dirty = self._dirty_closure(run, seeds)
        # Invalid succeeded boundaries (changed inputs/recipe/environment) also
        # force recomputation of themselves and their dependents.
        for stage_id in run["order"]:
            stage = stage_by_id[stage_id]
            if stage_id in dirty:
                continue
            if state["stages"][stage_id]["status"] == "succeeded":
                reusable, _reasons = self._verify_stage_reusable(run, state, stage)
                if not reusable:
                    dirty |= self._dirty_closure(run, [stage_id])

        state["status"] = "running"
        state["recompute"] = sorted(recompute_set)
        state["updated_at"] = utc_now()
        self._save_state(state)
        self.store.append_event(
            self.pid,
            "run.started",
            {"run_id": run_id, "recompute": sorted(recompute_set)},
        )

        for stage_id in run["order"]:
            stage = stage_by_id[stage_id]
            stage_state = state["stages"][stage_id]
            if stage_id not in dirty and stage_state["status"] == "succeeded":
                stage_state["reuse_count"] = stage_state.get("reuse_count", 0) + 1
                stage_state["attempts"].append(
                    {
                        "attempt": len(stage_state["attempts"]) + 1,
                        "status": "reused",
                        "reused_at": utc_now(),
                    }
                )
                state["reuse_count"] += 1
                self._save_state(state)
                self.store.append_event(
                    self.pid,
                    "stage.reused",
                    {"run_id": run_id, "stage_id": stage_id},
                )
                continue

            attempt_number = len(stage_state["attempts"]) + 1
            attempt_id = f"{run_id}-{stage_id}-a{attempt_number}"
            attempt_record = {
                "attempt": attempt_number,
                "status": "running",
                "started_at": utc_now(),
                "outputs": [],
                "failure_classification": None,
            }
            stage_state["attempts"].append(attempt_record)
            self._transition(state, stage_id, "running")

            executor = self._executors.get((stage["implementation"], stage["version"]))
            if executor is None:
                self._fail_stage(state, stage_id, attempt_record, "executor_missing")
                state["status"] = "failed"
                self._save_state(state)
                return state

            inputs, declarations = self._stage_inputs(run, state, stage)
            context = StageContext(
                run_id=run_id,
                experiment_id=run["experiment_id"],
                pipeline_id=run["pipeline_id"],
                pipeline_version=run["pipeline_version"],
                stage_id=stage_id,
                implementation=stage["implementation"],
                version=stage["version"],
                params=dict(stage["params"]),
                attempt=attempt_number,
                inputs=inputs,
                input_artifact_ids=tuple(
                    [artifact_id for ids in inputs.values() for artifact_id in ids]
                    + list(stage.get("external_inputs", []))
                ),
                environment=dict(run["environment"]),
                attempts_before=attempt_number - 1,
            )
            try:
                outcome = executor(context)
                if not isinstance(outcome, StageOutcome):
                    raise ValidationError("executor must return StageOutcome")
                if interrupt_hook is not None:
                    interrupt_hook("before_publication", stage_id)
            except PipelineInterrupted as exc:
                attempt_record["status"] = "interrupted"
                attempt_record["completed_at"] = utc_now()
                attempt_record["reason"] = str(exc)
                self._transition(
                    state,
                    stage_id,
                    "interrupted",
                    failure_classification="interrupted",
                )
                state["status"] = "interrupted"
                self._save_state(state)
                self.store.append_event(
                    self.pid,
                    "run.interrupted",
                    {"run_id": run_id, "stage_id": stage_id, "phase": "before_publication"},
                )
                return state
            except Exception as exc:  # noqa: BLE001 - executor boundary records failure
                self._fail_stage(state, stage_id, attempt_record, "executor_error", str(exc))
                state["status"] = "failed"
                self._save_state(state)
                return state

            if not outcome.accepted:
                self._fail_stage(state, stage_id, attempt_record, "output_not_accepted")
                state["status"] = "failed"
                self._save_state(state)
                return state

            recipe = {
                "pipeline_id": run["pipeline_id"],
                "pipeline_version": run["pipeline_version"],
                "stage_id": stage_id,
                "implementation": stage["implementation"],
                "version": stage["version"],
                "params": stage["params"],
            }
            registered: list[dict[str, str]] = []
            for output in outcome.outputs:
                manifest = self.artifacts.create(
                    output.artifact_id,
                    owner=run["study_id"],
                    artifact_type=output.artifact_type,
                    data=output.data,
                    media_type=output.media_type,
                    creation={
                        "tool": "harness.pipeline",
                        "run_id": run_id,
                        "stage_id": stage_id,
                        "attempt": attempt_number,
                        "implementation": stage["implementation"],
                        "version": stage["version"],
                    },
                    inputs=declarations,
                    fingerprint_type=output.fingerprint_type,
                    fingerprint_payload=output.fingerprint_payload,
                    representation=output.representation,
                    recipe=recipe,
                    execution_conditions=dict(run["environment"]),
                    purposes=output.purposes,
                    created_at=created_at,
                )
                registered.append(
                    {
                        "artifact_id": output.artifact_id,
                        "digest": manifest["byte_digest"],
                    }
                )

            metering_id = f"metering.{run_id}.{stage_id}.a{attempt_number}"
            metering_record = None
            if outcome.metering_fields is not None:
                metering_record = self.meter.build(
                    metering_id,
                    run_id=run_id,
                    attempt_id=attempt_id,
                    fields=dict(outcome.metering_fields),
                    stage_id=stage_id,
                    study_id=run["study_id"],
                    created_at=created_at,
                )
                self.meter.record(metering_record)

            try:
                if interrupt_hook is not None:
                    interrupt_hook("after_publication", stage_id)
            except PipelineInterrupted as exc:
                attempt_record["status"] = "interrupted"
                attempt_record["completed_at"] = utc_now()
                attempt_record["outputs"] = registered
                attempt_record["metering_id"] = metering_id if metering_record else None
                attempt_record["reason"] = str(exc)
                stage_state["outputs"] = registered
                stage_state["metering_id"] = metering_id if metering_record else None
                self._transition(
                    state,
                    stage_id,
                    "interrupted",
                    failure_classification="interrupted",
                )
                state["status"] = "interrupted"
                self._save_state(state)
                self.store.append_event(
                    self.pid,
                    "run.interrupted",
                    {"run_id": run_id, "stage_id": stage_id, "phase": "after_publication"},
                )
                return state

            if metering_record is None:
                attempt_record["outputs"] = registered
                stage_state["outputs"] = registered
                self._fail_stage(
                    state, stage_id, attempt_record, "metering_missing", outputs=registered
                )
                state["status"] = "failed"
                self._save_state(state)
                return state
            completeness = check_metering(metering_record, purpose="execution")
            if not completeness["complete"]:
                attempt_record["outputs"] = registered
                attempt_record["metering_id"] = metering_id
                stage_state["outputs"] = registered
                stage_state["metering_id"] = metering_id
                self._fail_stage(
                    state,
                    stage_id,
                    attempt_record,
                    "metering_incomplete",
                    outputs=registered,
                    metering_id=metering_id,
                    metering_missing=completeness["missing"] + completeness["invalid"],
                )
                state["status"] = "failed"
                self._save_state(state)
                return state

            attempt_record["status"] = "succeeded"
            attempt_record["completed_at"] = utc_now()
            attempt_record["outputs"] = registered
            attempt_record["metering_id"] = metering_id
            stage_state["outputs"] = registered
            stage_state["metering_id"] = metering_id
            self._transition(
                state,
                stage_id,
                "succeeded",
                failure_classification=None,
                metering_id=metering_id,
                outputs=registered,
            )

        # Completion is committed only after every stage boundary validates.
        if interrupt_hook is not None:
            try:
                interrupt_hook("before_completion", run["order"][-1])
            except PipelineInterrupted as exc:
                state["status"] = "interrupted"
                state["updated_at"] = utc_now()
                self._save_state(state)
                self.store.append_event(
                    self.pid,
                    "run.interrupted",
                    {
                        "run_id": run_id,
                        "stage_id": run["order"][-1],
                        "phase": "before_completion",
                        "reason": str(exc),
                    },
                )
                return state
        return self.complete_run(run_id)

    def complete_run(self, run_id: str) -> dict[str, Any]:
        """Validate all stage evidence and commit run completion."""
        run = self.get_run(run_id)
        state = self.get_state(run_id)
        if state["status"] == "succeeded":
            raise Conflict(f"run {run_id} already committed as succeeded")
        stage_by_id = {stage["stage_id"]: stage for stage in run["stages"]}
        for stage_id in run["order"]:
            stage_state = state["stages"][stage_id]
            if stage_state["status"] != "succeeded":
                raise ValidationError(
                    f"cannot complete run {run_id}: stage {stage_id} is {stage_state['status']}"
                )
            reusable, reasons = self._verify_stage_reusable(run, state, stage_by_id[stage_id])
            if not reusable:
                raise ValidationError(
                    f"cannot complete run {run_id}: stage {stage_id} failed verification: {reasons}"
                )
        state["status"] = "succeeded"
        completed_at = utc_now()
        state["completed_at"] = completed_at
        self._save_state(state)
        self.store.append_event(
            self.pid,
            "run.completed",
            {"run_id": run_id, "spec_digest": run["spec_digest"]},
            timestamp=completed_at,
        )
        return state

    def _fail_stage(
        self,
        state: dict[str, Any],
        stage_id: str,
        attempt_record: dict[str, Any],
        classification: str,
        detail: str | None = None,
        **extra: Any,
    ) -> None:
        attempt_record["status"] = "failed"
        attempt_record["completed_at"] = utc_now()
        attempt_record["failure_classification"] = classification
        if detail is not None:
            attempt_record["detail"] = detail
        self._transition(
            state,
            stage_id,
            "failed",
            failure_classification=classification,
            **extra,
        )

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        state = self.get_state(run_id)
        if state["status"] == "succeeded":
            raise Conflict(f"run {run_id} already committed as succeeded")
        for stage_state in state["stages"].values():
            if stage_state["status"] in ("pending", "running"):
                stage_state["status"] = "cancelled"
                stage_state["updated_at"] = utc_now()
        state["status"] = "cancelled"
        self._save_state(state)
        self.store.append_event(self.pid, "run.cancelled", {"run_id": run_id})
        return state

    # -- lineage -------------------------------------------------------
    def lineage(self, run_id: str) -> dict[str, Any]:
        """Verified derivation graph over every output artifact of the run."""
        state = self.get_state(run_id)
        order: list[str] = []
        seen: set[str] = set()
        edges: list[dict[str, str]] = []
        for stage_id in state["stages"]:
            for output in state["stages"][stage_id]["outputs"]:
                graph = self.artifacts.lineage(output["artifact_id"])
                for node in graph["order"]:
                    if node not in seen:
                        seen.add(node)
                        order.append(node)
                for edge in graph["edges"]:
                    if edge not in edges:
                        edges.append(edge)
        return {
            "run_id": run_id,
            "artifact_ids": order,
            "edges": edges,
            "targets": [
                output["artifact_id"]
                for stage_state in state["stages"].values()
                for output in stage_state["outputs"]
            ],
        }
