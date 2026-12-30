from __future__ import annotations

import pytest

from il_conduttore.artifacts import (
    FINGERPRINT_KINDS,
    ArtifactRegistry,
    FingerprintProvider,
    FingerprintRegistry,
)
from il_conduttore.core import AccessDenied, Conflict, Store, ValidationError
from il_conduttore.execution import (
    TIMING_FIELDS,
    CapabilityRegistry,
    CheckpointStore,
    EconomicLedger,
    MeteringRegistry,
    PlacementEngine,
    PlacementPolicy,
    SimulatedExecution,
    WorkloadProfileRegistry,
    build_execution_manifest,
    check_metering,
    finalize_attempt,
    observed,
    store_manifest,
    unavailable,
)
from il_conduttore.pipeline import (
    OutputSpec,
    PipelineInterrupted,
    PipelineRunner,
    StageOutcome,
    resolve_pipeline,
)

PID = "il_divino"


def _timings(**overrides):
    timings = {
        phase: (
            observed(0.0, "s")
            if phase == "queue_s"
            else unavailable(f"{phase} not exposed on this host", "s")
        )
        for phase in TIMING_FIELDS
    }
    timings.update(overrides)
    return timings


def _execution_metering(**overrides):
    fields = {
        "elapsed_s": observed(1.0, "s"),
        "timings": _timings(),
        "work_done": observed(4, "units"),
        "outcomes": observed({"status": "succeeded", "accepted_count": 1, "rejected_count": 0}),
        "resource_attribution": observed({"host": "simulated", "cpu_cores": 2}),
        "accelerator": observed("T4"),
        "memory_peak_bytes": observed(1024, "bytes"),
        "precision": observed("fp16"),
        "software_versions": observed({"python": "3.12"}),
    }
    fields.update(overrides)
    return fields


def _economics_metering(
    *,
    status="succeeded",
    accepted=1,
    cost=1.0,
    reconciled=True,
    pricing_revision="price_v1",
    native_units=2.0,
    throughput=1.5,
    timings=None,
    **overrides,
):
    fields = _execution_metering()
    if timings is not None:
        fields["timings"] = timings
    fields.update(
        {
            "outcomes": observed(
                {"status": status, "accepted_count": accepted, "rejected_count": 0}
            ),
            "cost": observed(cost, "USD"),
            "throughput": observed(throughput, "accepted_results/hour"),
            "native_units": observed(native_units, "compute_units"),
            "billing": observed(
                {
                    "reconciled": reconciled,
                    "evidence": "account-ledger-2026-12" if reconciled else "unreconciled estimate",
                }
            ),
            "pricing_revision": observed(pricing_revision),
            "requested_hardware": observed("T4"),
            "actual_hardware": observed("T4"),
        }
    )
    fields.update(overrides)
    return fields


def _source_artifact(store: Store):
    artifacts = ArtifactRegistry(store, PID)
    return artifacts.create(
        "evidence.src",
        owner="researcher",
        artifact_type="evidence",
        data=b"raw evidence",
        creation={"tool": "manual", "note": "fixture"},
        purposes=("research", "training"),
    )


def _register_host(
    store: Store,
    host_id: str,
    *,
    accelerator: str = "T4",
    accelerator_class: str = "cuda",
    memory_bytes: int = 16 * 10**9,
    authorized=("text_adapter_training",),
    transfer_allowed: bool = True,
    privacy=("research",),
    precisions=("fp16", "bf16"),
):
    registry = CapabilityRegistry(store, PID)
    return registry.register_host(
        host_id,
        provider="colab",
        accelerator=accelerator,
        accelerator_class=accelerator_class,
        memory_bytes=memory_bytes,
        cpu_cores=2,
        software={"python": "3.12", "torch": "2.6"},
        supported_precisions=precisions,
        authorized_workloads=authorized,
        transfer_permission={"allowed": transfer_allowed, "max_bytes": 10**9},
        privacy_classes=privacy,
        cost_model={"unit": "compute_unit"},
    )


def _manifest(store: Store, source, *, manifest_id="job.1", output_id="portable.out"):
    manifest = build_execution_manifest(
        manifest_id,
        workload_id="text_adapter_training",
        study_id="study_one",
        run_id="run.1",
        code={"revision": "abc123", "files": ["train.py"]},
        environment={"software": {"python": "3.12", "torch": "2.6"}},
        inputs=[{"artifact_id": source["artifact_id"], "digest": source["byte_digest"]}],
        model_refs=["inkling-mini@rev1"],
        resources={
            "accelerator_class": "cuda",
            "min_memory_bytes": 8 * 10**9,
            "time_limit_s": 3600,
        },
        outputs=[{"artifact_id": output_id, "media_type": "application/json"}],
        entrypoint="train.py",
        checkpoint={"enabled": True, "every_units": 2},
    )
    return store_manifest(store, PID, manifest)


class _InterruptOnce:
    def __init__(self, phase: str, stage_id: str):
        self.target = (phase, stage_id)
        self.fired = False

    def __call__(self, phase: str, stage_id: str) -> None:
        if not self.fired and (phase, stage_id) == self.target:
            self.fired = True
            raise PipelineInterrupted(f"injected at {phase}:{stage_id}")


# -- H07 artifacts ---------------------------------------------------------


def test_lineage_traces_evidence_to_model_and_fingerprint_providers_are_typed(store: Store):
    registry = ArtifactRegistry(store, PID)
    assert set(FINGERPRINT_KINDS) == set(registry.fingerprints.kinds)

    evidence = registry.create(
        "evidence.raw",
        owner="researcher",
        artifact_type="evidence",
        data=b"supporting evidence",
        creation={"tool": "manual"},
        purposes=("research", "training"),
    )
    dataset = registry.create(
        "dataset.clean",
        owner="researcher",
        artifact_type="dataset",
        data=b"normalised rows",
        creation={"tool": "builder", "version": "1"},
        inputs=[evidence["artifact_id"]],
        fingerprint_type="dataset",
        fingerprint_payload={"items": [evidence["byte_digest"]], "schema": "v1"},
    )
    model = registry.create(
        "model.trained",
        owner="researcher",
        artifact_type="model",
        data=b"weights",
        creation={"tool": "trainer", "version": "2"},
        inputs=[dataset["artifact_id"]],
        fingerprint_type="model",
        fingerprint_payload={
            "weights": dataset["byte_digest"],
            "tokenizer": "tokenizer@rev1",
            "precision": "fp16",
        },
        representation={"tokenizer": "tokenizer@rev1"},
    )

    graph = registry.lineage(model["artifact_id"])
    assert graph["order"] == [
        evidence["artifact_id"],
        dataset["artifact_id"],
        model["artifact_id"],
    ]
    assert graph["sources"] == [evidence["artifact_id"]]
    assert graph["edges"] == [
        {
            "from": evidence["artifact_id"],
            "to": dataset["artifact_id"],
            "role": "input",
        },
        {
            "from": dataset["artifact_id"],
            "to": model["artifact_id"],
            "role": "input",
        },
    ]
    assert all(registry.verify(node["artifact_id"])["valid"] for node in graph["nodes"])

    custom = FingerprintRegistry()
    custom.register(
        FingerprintProvider(
            "semantic",
            "custom.embedding",
            "2",
            lambda payload: {"meaning": payload["topic"], "dim": 8},
        ),
        replace=True,
    )
    first = custom.fingerprint("semantic", {"topic": "aesthetic"})
    second = custom.fingerprint("semantic", {"topic": "aesthetic"})
    changed = custom.fingerprint("semantic", {"topic": "layout"})
    assert first["digest"] == second["digest"]
    assert first["digest"] != changed["digest"]
    assert first["provider"] == "custom.embedding" and first["version"] == "2"
    with pytest.raises(ValidationError):
        custom.fingerprint("unknown_kind", {"x": 1})


def test_changed_inputs_recipes_or_conditions_prevent_reuse(store: Store):
    registry = ArtifactRegistry(store, PID)
    root = registry.create(
        "source.a",
        owner="researcher",
        artifact_type="evidence",
        data=b"alpha",
        creation={"tool": "manual"},
    )
    other = registry.create(
        "source.b",
        owner="researcher",
        artifact_type="evidence",
        data=b"beta",
        creation={"tool": "manual"},
    )
    recipe = {"tool": "transform", "version": "1", "params": {"mode": "trim"}}
    environment = {"python": "3.12", "device": "cpu"}
    derived = registry.create(
        "derived.a",
        owner="researcher",
        artifact_type="derived",
        data=b"transformed",
        creation={"tool": "transform", "version": "1"},
        inputs=[root["artifact_id"]],
        recipe=recipe,
        execution_conditions=environment,
        purposes=("research", "training"),
    )
    artifact_id = derived["artifact_id"]

    assert registry.check_reuse(
        artifact_id,
        inputs=[root["artifact_id"]],
        recipe=recipe,
        execution_conditions=environment,
        purpose="research",
    ).reusable
    assert registry.check_reuse(
        artifact_id, inputs=[other["artifact_id"]], recipe=recipe, execution_conditions=environment
    ).reasons == ("inputs_changed",)
    assert registry.check_reuse(
        artifact_id,
        inputs=[root["artifact_id"]],
        recipe={"tool": "transform", "version": "2", "params": {"mode": "trim"}},
        execution_conditions=environment,
    ).reasons == ("recipe_changed",)
    assert registry.check_reuse(
        artifact_id,
        inputs=[root["artifact_id"]],
        recipe=recipe,
        execution_conditions={"python": "3.13", "device": "cpu"},
    ).reasons == ("execution_changed",)
    assert registry.check_reuse(
        artifact_id,
        inputs=[root["artifact_id"]],
        recipe=recipe,
        execution_conditions=environment,
        representation={"renderer": "v2"},
    ).reasons == ("representation_changed",)
    assert registry.check_reuse(
        artifact_id,
        inputs=[root["artifact_id"]],
        recipe=recipe,
        execution_conditions=environment,
        purpose="evaluation",
    ).reasons == ("purpose_not_authorized",)

    # Tampered or missing blobs invalidate reuse and verification.
    store.blob_path(PID, derived["byte_digest"]).unlink()
    decision = registry.check_reuse(artifact_id, recipe=recipe)
    assert not decision.reusable
    assert "blob_missing" in decision.reasons
    assert registry.verify(artifact_id)["valid"] is False

    with pytest.raises(ValidationError):
        registry.create(
            "derived.bad",
            owner="researcher",
            artifact_type="derived",
            data=b"x",
            creation={"tool": "manual"},
            inputs=["does.not.exist"],
        )


def test_same_bytes_different_purpose_or_representation_need_explicit_equivalence(store: Store):
    registry = ArtifactRegistry(store, PID)
    first = registry.create(
        "bytes.research",
        owner="researcher",
        artifact_type="render",
        data=b"same bytes",
        creation={"tool": "render", "version": "1"},
        representation={"renderer": "browser@1", "viewport": "1024x768"},
        purposes=("research",),
    )
    second = registry.create(
        "bytes.evaluation",
        owner="researcher",
        artifact_type="render",
        data=b"same bytes",
        creation={"tool": "render", "version": "1"},
        representation={"renderer": "browser@1", "viewport": "1024x768"},
        purposes=("evaluation",),
    )
    assert first["byte_digest"] == second["byte_digest"]
    # Matching bytes neither authorizes reuse nor proves semantic equivalence.
    decision = registry.check_reuse(second["artifact_id"], purpose="training")
    assert decision.reasons == ("purpose_not_authorized",)
    assert not registry.semantically_equivalent(
        first["artifact_id"],
        second["artifact_id"],
        contract="rendered-input",
        version="1",
    )

    equivalent = registry.create(
        "bytes.research.v2",
        owner="researcher",
        artifact_type="render",
        data=b"same bytes",
        creation={"tool": "render", "version": "1"},
        representation={"renderer": "browser@2", "viewport": "1024x768"},
        purposes=("research",),
        supersedes=first["artifact_id"],
        semantic_equivalence=[
            {
                "equivalent_to": second["artifact_id"],
                "contract": "rendered-input",
                "version": "1",
                "evidence": "pixel diff below registered threshold",
            }
        ],
    )
    assert registry.semantically_equivalent(
        equivalent["artifact_id"],
        second["artifact_id"],
        contract="rendered-input",
        version="1",
    )
    assert registry.correction_chain(equivalent["artifact_id"]) == [
        "bytes.research.v2",
        "bytes.research",
    ]
    # Same bytes under a different interpretation are not reusable without
    # matching representation conditions.
    assert registry.check_reuse(
        first["artifact_id"],
        representation={"renderer": "browser@2", "viewport": "1024x768"},
    ).reasons == ("representation_changed",)
    # Scoped lookup honours purpose filtering within this principal store.
    fingerprint_digest = first["derivation"]["fingerprint"]["digest"]
    matches = registry.find_by_fingerprint("content", fingerprint_digest, purpose="evaluation")
    assert [m["artifact_id"] for m in matches] == ["bytes.evaluation"]


# -- H08 pipeline ---------------------------------------------------------


def _pipeline_fixtures(store: Store):
    artifacts = ArtifactRegistry(store, PID)
    runner = PipelineRunner(store, PID)
    source = artifacts.create(
        "evidence.pipeline",
        owner="researcher",
        artifact_type="evidence",
        data=b"pipeline input",
        creation={"tool": "manual"},
        purposes=("research",),
    )
    spec = {
        "pipeline_id": "demo_pipeline",
        "version": "1",
        "stages": [
            {
                "stage_id": "ingest",
                "implementation": "load",
                "version": "1",
                "external_inputs": [source["artifact_id"]],
                "params": {"encoding": "utf-8"},
            },
            {
                "stage_id": "clean",
                "implementation": "clean",
                "version": "1",
                "depends_on": ["ingest"],
                "params": {"mode": "trim"},
            },
            {
                "stage_id": "score",
                "implementation": "score",
                "version": "1",
                "depends_on": ["clean"],
                "params": {"metric": "f1"},
            },
        ],
    }
    runner.register_pipeline(spec)

    def transform(stage_suffix: str):
        def executor(context):
            upstream = list(context.input_artifact_ids)
            parts = [runner.artifacts.read_bytes(artifact_id) for artifact_id in upstream]
            payload = b"|".join(parts) + f"|{stage_suffix}".encode()
            return StageOutcome(
                outputs=(
                    OutputSpec(
                        artifact_id=context.artifact_id("out"),
                        data=payload,
                        artifact_type="stage_output",
                    ),
                ),
                metering_fields=_execution_metering(),
            )

        return executor

    runner.register_executor("load", "1", transform("ingest"))
    runner.register_executor("clean", "1", transform("clean"))
    runner.register_executor("score", "1", transform("score"))
    runner.register_experiment(
        "experiment.one",
        study_id="study_one",
        pipeline_id="demo_pipeline",
        pipeline_version="1",
        inputs={"source": source["artifact_id"]},
        environment={"python": "3.12", "device": "cpu"},
        created_at="2026-12-30T00:00:00Z",
    )
    runner.resolve_run(
        "run.one",
        experiment_id="experiment.one",
        created_at="2026-12-30T00:01:00Z",
    )
    return runner, source, artifacts


def test_resolved_specs_are_immutable_and_dags_reject_cycles(store: Store):
    runner, _source, _artifacts = _pipeline_fixtures(store)
    run_record = runner.get_run("run.one")
    assert run_record["order"] == ["ingest", "clean", "score"]
    assert run_record["spec_digest"].startswith("sha256:")
    # Re-resolving with identical arguments is idempotent.
    again = runner.resolve_run(
        "run.one", experiment_id="experiment.one", created_at="2026-12-30T00:01:00Z"
    )
    assert again == run_record
    # Changed environment cannot silently alter an already-resolved run spec.
    with pytest.raises(Conflict):
        runner.resolve_run(
            "run.one",
            experiment_id="experiment.one",
            environment={"python": "3.13", "device": "cpu"},
            created_at="2026-12-30T00:01:00Z",
        )
    # Underlying store record is immutable as well.
    with pytest.raises(Conflict):
        store.put_record(
            PID,
            "runs",
            "run.one",
            {**run_record, "environment": {"python": "3.13", "device": "cpu"}},
        )
    with pytest.raises(ValidationError):
        resolve_pipeline(
            {
                "pipeline_id": "cyclic",
                "version": "1",
                "stages": [
                    {
                        "stage_id": "a",
                        "implementation": "x",
                        "version": "1",
                        "depends_on": ["b"],
                    },
                    {
                        "stage_id": "b",
                        "implementation": "y",
                        "version": "1",
                        "depends_on": ["a"],
                    },
                ],
            }
        )


def test_pipeline_interrupted_recovered_and_selectively_recomputed_with_lineage(store: Store):
    runner, source, artifacts = _pipeline_fixtures(store)
    state = runner.run(
        "run.one",
        interrupt_hook=_InterruptOnce("after_publication", "clean"),
        created_at="2026-12-30T00:02:00Z",
    )
    assert state["status"] == "interrupted"
    assert state["stages"]["ingest"]["status"] == "succeeded"
    assert state["stages"]["clean"]["status"] == "interrupted"
    assert state["stages"]["score"]["status"] == "pending"
    published = state["stages"]["clean"]["outputs"]
    assert len(published) == 1 and artifacts.exists(published[0]["artifact_id"])
    assert any(event["type"] == "run.interrupted" for event in store.read_events(PID))

    resumed = runner.run(
        "run.one",
        recompute={"clean"},
        created_at="2026-12-30T00:03:00Z",
    )
    assert resumed["status"] == "succeeded"
    assert resumed["reuse_count"] == 1
    ingest = resumed["stages"]["ingest"]
    assert ingest["attempts"][-1]["status"] == "reused"
    clean = resumed["stages"]["clean"]
    assert [attempt["status"] for attempt in clean["attempts"]] == [
        "interrupted",
        "succeeded",
    ]
    score = resumed["stages"]["score"]
    assert score["status"] == "succeeded"

    # Every output's verified lineage reaches the declared source evidence.
    score_artifact = score["outputs"][0]["artifact_id"]
    ancestry = artifacts.ancestry(score_artifact)
    assert ancestry[0] == source["artifact_id"]
    assert ingest["outputs"][0]["artifact_id"] in ancestry
    assert score_artifact in ancestry
    graph = runner.lineage("run.one")
    assert source["artifact_id"] in graph["artifact_ids"]
    assert set(graph["targets"]) == {
        ingest["outputs"][0]["artifact_id"],
        clean["outputs"][0]["artifact_id"],
        score_artifact,
    }
    assert all(artifacts.verify(artifact_id)["valid"] for artifact_id in graph["artifact_ids"])

    # Duplicate committed completion is rejected; false completion is rejected.
    with pytest.raises(Conflict):
        runner.complete_run("run.one")


def test_pipeline_interruption_phases_and_metering_gate_keep_outputs(store: Store):
    artifacts = ArtifactRegistry(store, PID)
    runner = PipelineRunner(store, PID)
    source = artifacts.create(
        "evidence.gate",
        owner="researcher",
        artifact_type="evidence",
        data=b"gate input",
        creation={"tool": "manual"},
    )

    def register_pipeline(pipeline_id: str, *, incomplete: bool, accepted: bool = True):
        spec = {
            "pipeline_id": pipeline_id,
            "version": "1",
            "stages": [
                {
                    "stage_id": "only",
                    "implementation": f"impl_{pipeline_id}",
                    "version": "1",
                    "external_inputs": [source["artifact_id"]],
                }
            ],
        }
        runner.register_pipeline(spec)

        def executor(context):
            payload = runner.artifacts.read_bytes(source["artifact_id"]) + b"|out"
            fields = _execution_metering()
            if incomplete:
                fields.pop("memory_peak_bytes")
            return StageOutcome(
                outputs=(OutputSpec(artifact_id=context.artifact_id("out"), data=payload),),
                metering_fields=fields,
                accepted=accepted,
            )

        runner.register_executor(f"impl_{pipeline_id}", "1", executor)
        runner.register_experiment(
            f"exp_{pipeline_id}",
            study_id="study_one",
            pipeline_id=pipeline_id,
            pipeline_version="1",
            environment={"python": "3.12"},
        )

    # Interruption before publication leaves no output; resume succeeds.
    register_pipeline("before_pub", incomplete=False)
    runner.resolve_run("run.before_pub", experiment_id="exp_before_pub")
    interrupted = runner.run(
        "run.before_pub", interrupt_hook=_InterruptOnce("before_publication", "only")
    )
    assert interrupted["status"] == "interrupted"
    assert interrupted["stages"]["only"]["outputs"] == []
    resumed = runner.run("run.before_pub")
    assert resumed["status"] == "succeeded"

    # Interruption before completion keeps succeeded stage outputs; resume reuses.
    register_pipeline("before_complete", incomplete=False)
    runner.resolve_run("run.before_complete", experiment_id="exp_before_complete")
    interrupted = runner.run(
        "run.before_complete",
        interrupt_hook=_InterruptOnce("before_completion", "only"),
    )
    assert interrupted["status"] == "interrupted"
    assert interrupted["stages"]["only"]["status"] == "succeeded"
    resumed = runner.run("run.before_complete")
    assert resumed["status"] == "succeeded"
    assert resumed["reuse_count"] == 1

    # Incomplete metering fails the stage and blocks completion while outputs stay.
    register_pipeline("incomplete_meter", incomplete=True)
    runner.resolve_run("run.incomplete_meter", experiment_id="exp_incomplete_meter")
    failed = runner.run("run.incomplete_meter")
    assert failed["status"] == "failed"
    stage = failed["stages"]["only"]
    assert stage["status"] == "failed"
    assert stage["failure_classification"] == "metering_incomplete"
    assert stage["outputs"] and artifacts.exists(stage["outputs"][0]["artifact_id"])
    with pytest.raises(ValidationError):
        runner.complete_run("run.incomplete_meter")

    # A rejected executor outcome cannot be completed either.
    register_pipeline("rejected", incomplete=False, accepted=False)
    runner.resolve_run("run.rejected", experiment_id="exp_rejected")
    rejected = runner.run("run.rejected")
    assert rejected["status"] == "failed"
    assert rejected["stages"]["only"]["failure_classification"] == "output_not_accepted"
    with pytest.raises(ValidationError):
        runner.complete_run("run.rejected")


# -- H20 execution --------------------------------------------------------


def test_manifest_moves_unchanged_between_two_compatible_environments(store: Store):
    source = _source_artifact(store)
    manifest = _manifest(store, source)
    _register_host(store, "colab_t4", accelerator="T4", memory_bytes=16 * 10**9)
    _register_host(store, "colab_l4", accelerator="L4", memory_bytes=24 * 10**9)
    _register_host(store, "proxy_only", authorized=("generation",), accelerator_class="api")
    capabilities = CapabilityRegistry(store, PID)
    discovery = capabilities.discover("text_adapter_training")
    assert {host["host_id"] for host in discovery["permitted"]} == {"colab_t4", "colab_l4"}
    assert discovery["excluded"] == [
        {"host_id": "proxy_only", "reasons": ["workload_not_authorized"]}
    ]

    execution = SimulatedExecution(store, PID)

    def processor(state, unit_index):
        return {"sum": state.get("sum", 0) + (unit_index + 1), "count": state.get("count", 0) + 1}

    t4 = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.t4",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(accelerator=observed("T4")),
        created_at="2026-12-30T00:05:00Z",
    )
    l4 = execution.run(
        manifest,
        "colab_l4",
        attempt_id="attempt.l4",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(accelerator=observed("L4")),
        created_at="2026-12-30T00:05:00Z",
    )
    assert t4["manifest_digest"] == l4["manifest_digest"] == manifest["manifest_digest"]
    assert t4["output_digest"] == l4["output_digest"]
    assert t4["attempt"]["status"] == l4["attempt"]["status"] == "succeeded"
    artifacts = ArtifactRegistry(store, PID)
    t4_artifact = artifacts.get(t4["output_artifact_id"])
    l4_artifact = artifacts.get(l4["output_artifact_id"])
    assert t4_artifact["byte_digest"] == l4_artifact["byte_digest"]
    assert t4_artifact["derivation"]["execution_conditions"]["accelerator"] == "T4"
    assert l4_artifact["derivation"]["execution_conditions"]["accelerator"] == "L4"
    assert artifact_is_stored(artifacts, t4["output_artifact_id"]) is True

    with pytest.raises(AccessDenied):
        execution.run(
            manifest,
            "proxy_only",
            attempt_id="attempt.proxy",
            processor=processor,
            total_units=1,
            metering_fields=_execution_metering(),
        )


def artifact_is_stored(artifacts: ArtifactRegistry, artifact_id: str) -> bool:
    return artifacts.exists(artifact_id)


def test_cancellation_checkpoint_verified_recovery_and_corruption_rejection(store: Store):
    source = _source_artifact(store)
    manifest = _manifest(store, source)
    _register_host(store, "colab_t4")
    execution = SimulatedExecution(store, PID)

    def processor(state, unit_index):
        return {"sum": state.get("sum", 0) + (unit_index + 1), "count": state.get("count", 0) + 1}

    baseline = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.base",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(),
    )
    assert baseline["attempt"]["status"] == "succeeded"
    expected_digest = baseline["output_digest"]

    cancelled = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.cancel",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(),
        checkpoint_every=2,
        cancel_after=2,
    )
    assert cancelled["attempt"]["status"] == "cancelled"
    assert cancelled["units_processed"] == 2
    assert cancelled["checkpoint_id"] == "attempt.cancel.cp2"
    checkpoints = CheckpointStore(store, PID)
    assert checkpoints.verify("attempt.cancel.cp2")["valid"]

    recovered = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.recovered",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(),
        checkpoint_every=2,
        resume_checkpoint_id="attempt.cancel.cp2",
    )
    assert recovered["attempt"]["status"] == "succeeded"
    assert recovered["recovered_from"] == "attempt.cancel.cp2"
    assert recovered["output_digest"] == expected_digest

    interrupted = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.interrupt",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(),
        checkpoint_every=2,
        interrupt_after=2,
    )
    assert interrupted["attempt"]["status"] == "interrupted"
    resumed = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.interrupt.resume",
        processor=processor,
        total_units=4,
        metering_fields=_execution_metering(),
        checkpoint_every=2,
        resume_checkpoint_id=interrupted["checkpoint_id"],
    )
    assert resumed["attempt"]["status"] == "succeeded"
    assert resumed["output_digest"] == expected_digest
    attempts = store.list_records(PID, "attempts")
    assert {
        "attempt.base",
        "attempt.cancel",
        "attempt.recovered",
        "attempt.interrupt",
        "attempt.interrupt.resume",
    } <= {record["attempt_id"] for record in attempts}

    # A corrupted checkpoint is rejected instead of silently restarting work.
    checkpoint_record = store.get_record(PID, "checkpoints", "attempt.cancel.cp2")
    store.blob_path(PID, checkpoint_record["state_digest"]).write_bytes(b"tampered")
    assert checkpoints.verify("attempt.cancel.cp2")["valid"] is False
    with pytest.raises(ValidationError):
        execution.run(
            manifest,
            "colab_t4",
            attempt_id="attempt.bad_checkpoint",
            processor=processor,
            total_units=4,
            metering_fields=_execution_metering(),
            resume_checkpoint_id="attempt.cancel.cp2",
        )


# -- H21 metering ---------------------------------------------------------


def test_unavailable_is_distinct_from_zero_and_incomplete_metering_fails_success(store: Store):
    zero = observed(0.0, "s")
    missing = unavailable("timer not exposed on host", "s")
    assert zero != missing
    assert zero["availability"] == "observed" and zero["value"] == 0.0
    assert missing["availability"] == "unavailable" and missing["value"] is None
    with pytest.raises(ValidationError):
        unavailable("")
    with pytest.raises(ValidationError):
        observed(-1, "s")

    complete_fields = _execution_metering(elapsed_s=zero)
    complete_record = {
        "schema_version": "1.0",
        "metering_id": "m.complete",
        "run_id": "run.m",
        "attempt_id": "attempt.m",
        **complete_fields,
    }
    assert check_metering(complete_record)["complete"]
    assert check_metering(complete_record, purpose="economics")["complete"] is False

    unavailable_fields = _execution_metering(elapsed_s=missing)
    unavailable_record = {**complete_record, **unavailable_fields}
    assert check_metering(unavailable_record)["complete"]

    incomplete = dict(complete_record)
    incomplete.pop("memory_peak_bytes")
    report = check_metering(incomplete)
    assert report["complete"] is False
    assert report["missing"] == ["memory_peak_bytes"]

    bad_reason = dict(complete_record)
    bad_reason["precision"] = {"availability": "unavailable", "value": None}
    assert "precision:missing_reason" in check_metering(bad_reason)["invalid"]

    # Through the execution path: missing required metering downgrades success
    # to failure while the produced output artifact is preserved.
    source = _source_artifact(store)
    manifest = _manifest(store, source)
    _register_host(store, "colab_t4")
    execution = SimulatedExecution(store, PID)

    def processor(state, unit_index):
        return {"units": state.get("units", 0) + 1}

    fields = _execution_metering()
    fields.pop("memory_peak_bytes")
    gated = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.incomplete",
        processor=processor,
        total_units=2,
        metering_fields=fields,
    )
    assert gated["attempt"]["status"] == "failed"
    assert gated["attempt"]["failure_classification"] == "metering_incomplete"
    assert "memory_peak_bytes" in gated["attempt"]["metering_missing"]
    assert gated["output_artifact_id"] is not None
    assert gated["attempt"]["outputs"][0]["artifact_id"] == gated["output_artifact_id"]
    assert ArtifactRegistry(store, PID).exists(gated["output_artifact_id"])

    # Complete execution metering (without economic fields) still succeeds.
    succeeded = execution.run(
        manifest,
        "colab_t4",
        attempt_id="attempt.complete",
        processor=processor,
        total_units=2,
        metering_fields=_execution_metering(),
    )
    assert succeeded["attempt"]["status"] == "succeeded"
    meter = MeteringRegistry(store, PID)
    assert meter.completeness(f"metering.{succeeded['attempt']['attempt_id']}")["complete"]
    assert (
        meter.completeness(f"metering.{succeeded['attempt']['attempt_id']}", purpose="economics")[
            "complete"
        ]
        is False
    )

    # finalize_attempt with no metering record fails with metering_missing.
    record = finalize_attempt(
        store,
        PID,
        attempt_id="attempt.no_meter",
        run_id=manifest["run_id"],
        manifest_digest=manifest["manifest_digest"],
        status="succeeded",
        meter=meter,
        metering_id=None,
        outputs=[{"artifact_id": "kept.output", "digest": "sha256:" + "0" * 64}],
    )
    assert record["status"] == "failed"
    assert record["failure_classification"] == "metering_missing"
    assert record["outputs"][0]["artifact_id"] == "kept.output"


# -- H39 compute economics ------------------------------------------------


def _profile(store: Store):
    profiles = WorkloadProfileRegistry(store, PID)
    return profiles.register(
        "text_adapter_training",
        "1",
        description="Bounded text adapter training on a frozen fixture",
        accepted_result_unit="completed run meeting held-out criteria",
        quality_margin=">= 0.02 over baseline",
        deadline_s=3600,
        authorized_routes=["text_adapter_training"],
        resource_ceiling={"accelerator_class": "cuda", "memory_bytes": 8 * 10**9},
        equivalence_class="matched-text-adapter-v1",
        fixture_distribution="ds_webui_frozen_fixture",
        created_at="2026-12-30T00:00:00Z",
    )


def _record_economics(
    meter: MeteringRegistry,
    metering_id: str,
    *,
    host_id: str,
    attempt_id: str,
    fields,
):
    record = meter.build(
        metering_id,
        run_id="run.econ",
        attempt_id=attempt_id,
        fields=fields,
        study_id="study_one",
        host_id=host_id,
        profile_id="text_adapter_training",
        profile_version="1",
        created_at="2026-12-30T00:10:00Z",
    )
    return meter.record(record)


def test_economics_workload_profile_overhead_and_measurement_backed_placement(store: Store):
    source = _source_artifact(store)
    manifest = _manifest(store, source)
    _profile(store)
    _register_host(store, "colab_t4", accelerator="T4", memory_bytes=16 * 10**9)
    _register_host(store, "colab_l4", accelerator="L4", memory_bytes=24 * 10**9)
    _register_host(
        store,
        "colab_restricted",
        accelerator="T4",
        memory_bytes=16 * 10**9,
        transfer_allowed=False,
    )
    _register_host(
        store,
        "cpu_only",
        accelerator="CPU",
        accelerator_class="cpu",
        memory_bytes=64 * 10**9,
    )
    _register_host(
        store,
        "small_gpu",
        accelerator="T4",
        memory_bytes=1 * 10**9,
    )
    _register_host(store, "proxy_only", authorized=("generation",), accelerator_class="api")
    meter = MeteringRegistry(store, PID)
    ledger = EconomicLedger(store, PID)
    engine = PlacementEngine(store, PID)

    # No measurements yet: eligible candidates are unranked, never guessed.
    cold = engine.evaluate(
        "text_adapter_training", "1", manifest=manifest, created_at="2026-12-30T00:11:00Z"
    )
    assert cold["verdict"] == "no_qualified_placement"
    assert cold["recommended_host"] is None
    by_host = {entry["host_id"]: entry for entry in cold["candidates"]}
    assert by_host["colab_t4"]["classification"] == "unranked"
    assert "no_measurements" in by_host["colab_t4"]["reasons"]
    assert by_host["proxy_only"]["classification"] == "ineligible"
    assert "workload_not_authorized" in by_host["proxy_only"]["reasons"]
    assert by_host["colab_restricted"]["classification"] == "infeasible"
    assert "transfer_not_permitted" in by_host["colab_restricted"]["reasons"]
    assert by_host["cpu_only"]["classification"] == "infeasible"
    assert "accelerator_incompatible" in by_host["cpu_only"]["reasons"]
    assert by_host["small_gpu"]["classification"] == "infeasible"
    assert "insufficient_memory" in by_host["small_gpu"]["reasons"]

    # Record all attempts, including failures and recovery overhead, per host.
    failure_timings = _timings(transfer_s=observed(0.5, "s"), recovery_s=observed(0.25, "s"))
    _record_economics(
        meter,
        "meter.t4.failed",
        host_id="colab_t4",
        attempt_id="attempt.t4.failed",
        fields=_economics_metering(status="failed", accepted=0, cost=1.0, timings=failure_timings),
    )
    _record_economics(
        meter,
        "meter.t4.ok",
        host_id="colab_t4",
        attempt_id="attempt.t4.ok",
        fields=_economics_metering(status="succeeded", accepted=2, cost=4.0),
    )
    _record_economics(
        meter,
        "meter.l4.ok",
        host_id="colab_l4",
        attempt_id="attempt.l4.ok",
        fields=_economics_metering(status="succeeded", accepted=2, cost=3.0),
    )

    t4_summary = ledger.summarize("text_adapter_training", "1", host_id="colab_t4")
    assert t4_summary["attempts"] == 2
    assert t4_summary["successful_attempts"] == 1
    assert t4_summary["failed_attempts"] == 1
    assert t4_summary["accepted_results"] == 2
    assert t4_summary["total_cost"] == pytest.approx(5.0)
    assert t4_summary["cost_per_accepted_result"] == pytest.approx(2.5)
    assert t4_summary["accepted_per_unit_spend"] == pytest.approx(0.4)
    assert t4_summary["native_units"]["compute_units"] == pytest.approx(4.0)
    assert t4_summary["overhead"]["queue_s"]["availability"] == "observed"
    assert t4_summary["overhead"]["queue_s"]["value"] == 0.0
    assert t4_summary["overhead"]["transfer_s"]["value"] == pytest.approx(0.5)
    assert t4_summary["overhead"]["recovery_s"]["value"] == pytest.approx(0.25)
    assert t4_summary["overhead"]["install_s"]["availability"] == "unavailable"
    assert len(t4_summary["hardware_history"]) == 2
    assert t4_summary["billing_reconciled"] is True

    report = engine.evaluate(
        "text_adapter_training", "1", manifest=manifest, created_at="2026-12-30T00:12:00Z"
    )
    assert report["verdict"] == "measured_ranking"
    assert report["recommended_host"] == "colab_l4"
    assert report["qualified_hosts"] == ["colab_l4", "colab_t4"]
    assert report["evidence"]["metering_ids"] == [
        "meter.l4.ok",
        "meter.t4.failed",
        "meter.t4.ok",
    ]
    assert report["invalidation_conditions"]

    # A single feasible candidate is not evidence of price superiority.
    single = engine.evaluate(
        "text_adapter_training",
        "1",
        manifest=manifest,
        candidates=["colab_t4"],
    )
    assert single["verdict"] == "single_feasible_candidate"
    assert single["recommended_host"] is None

    # Policy constraints are classified before measurement ranking.
    privacy = engine.evaluate(
        "text_adapter_training",
        "1",
        manifest=manifest,
        policy=PlacementPolicy(privacy_class="secret"),
    )
    assert {
        entry["classification"]
        for entry in privacy["candidates"]
        if entry["host_id"] in {"colab_t4", "colab_l4"}
    } == {"infeasible"}
    assert any(
        "privacy_unsupported" in entry["reasons"]
        for entry in privacy["candidates"]
        if entry["host_id"] == "colab_t4"
    )
    ceiling = engine.evaluate(
        "text_adapter_training",
        "1",
        manifest=manifest,
        policy=PlacementPolicy(max_cost_per_accepted_result=2.0),
    )
    ceiling_by_host = {entry["host_id"]: entry for entry in ceiling["candidates"]}
    assert ceiling_by_host["colab_l4"]["classification"] == "qualified"
    assert ceiling_by_host["colab_t4"]["classification"] == "infeasible"
    assert "cost_exceeds_ceiling" in ceiling_by_host["colab_t4"]["reasons"]
    assert ceiling["verdict"] == "single_feasible_candidate"

    # Reports are stored and become stale when measurements change.
    stored_report = engine.record_report("report.training.v1", report)
    assert engine.report_is_current(stored_report)["current"] is True
    _record_economics(
        meter,
        "meter.l4.extra",
        host_id="colab_l4",
        attempt_id="attempt.l4.extra",
        fields=_economics_metering(status="succeeded", accepted=1, cost=1.0),
    )
    staleness = engine.report_is_current(stored_report)
    assert staleness["current"] is False
    assert "measurements_changed:colab_l4" in staleness["reasons"]

    # Unreconciled billing cannot support a monetary ranking.
    _record_economics(
        meter,
        "meter.l4.unreconciled",
        host_id="colab_l4",
        attempt_id="attempt.l4.unreconciled",
        fields=_economics_metering(status="succeeded", accepted=1, cost=1.0, reconciled=False),
    )
    l4_summary = ledger.summarize("text_adapter_training", "1", host_id="colab_l4")
    assert l4_summary["billing_reconciled"] is False
    assert "billing_not_reconciled" in l4_summary["unranked_reasons"]
    after_billing = engine.evaluate("text_adapter_training", "1", manifest=manifest)
    after_hosts = {entry["host_id"]: entry for entry in after_billing["candidates"]}
    assert after_hosts["colab_l4"]["classification"] == "unranked"
    assert after_billing["verdict"] == "single_feasible_candidate"
    assert after_billing["recommended_host"] is None

    # Mixed pricing revisions invalidate monetary comparability.
    _record_economics(
        meter,
        "meter.t4.newprice",
        host_id="colab_t4",
        attempt_id="attempt.t4.newprice",
        fields=_economics_metering(
            status="succeeded", accepted=1, cost=1.0, pricing_revision="price_v2"
        ),
    )
    t4_new = ledger.summarize("text_adapter_training", "1", host_id="colab_t4")
    assert "pricing_revisions_mixed" in t4_new["unranked_reasons"]

    # Observable zero cost is distinct from unavailable cost.
    assert t4_new["overhead"]["queue_s"]["value"] == 0.0
    zero_cost = _economics_metering(status="succeeded", accepted=1, cost=0.0)
    assert zero_cost["cost"]["availability"] == "observed"
    assert zero_cost["cost"]["value"] == 0.0
    assert _economics_metering(status="succeeded", accepted=1, cost=0.0)["cost"]["value"] == 0.0
