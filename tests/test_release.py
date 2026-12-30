"""Tests for workflow migration (H27), release policy (H31), capabilities (H33)
and the continuous improvement registry (H44)."""

from __future__ import annotations

import copy

import pytest

from il_conduttore import capability, migration, release
from il_conduttore.core import NotFound, Store, ValidationError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _principal_components(harness: str = "1.0.0") -> dict:
    return {
        "harness": harness,
        "schemas": {"design_sample": "1.0.0"},
        "adapters": {"collect": "1.0.0"},
    }


def _register_default_principals(store: Store) -> None:
    release.register_principal(
        store,
        "il_divino",
        version="1.0.0",
        components=_principal_components(),
        environment={"platform": "darwin-arm64"},
    )
    release.register_principal(
        store,
        "studio",
        version="1.0.0",
        components=_principal_components(),
        environment={"platform": "darwin-arm64"},
    )
    release.register_principal(
        store,
        "linux_home",
        version="1.0.0",
        components=_principal_components(),
        environment={"platform": "linux-x86_64"},
    )


def _build_base_releases(store: Store) -> None:
    band = {"platform": "darwin-arm64"}
    release.build_release(
        store,
        "r1",
        harness="1.0.0",
        schemas={"design_sample": "1.0.0"},
        adapters={"collect": "1.0.0"},
        conditions=band,
    )
    release.build_release(
        store,
        "r2",
        harness="1.0.0",
        schemas={"design_sample": "1.0.0"},
        adapters={"collect": "1.0.0"},
        supersedes="r1",
        conditions=band,
    )


def _adopt_latest(store: Store, principal_id: str = "il_divino") -> dict:
    verification = release.record_verification(
        store, "r2", verifier="release-bot", evidence_refs=["evid-verify"]
    )
    return release.adopt_release(
        store,
        principal_id,
        "r2",
        verification_id=verification["verification_id"],
        approved_by="lead",
        evidence_refs=["evid-adopt"],
        deployment_id="deploy-2",
        monitoring={"metric": "latency", "window": "24h"},
        rollback_to="r1",
    )


# ---------------------------------------------------------------------------
# H27 (#134) workflow migration
# ---------------------------------------------------------------------------
def test_workflow_migration_specs_cover_supported_stages():
    stages = migration.list_stages()
    assert stages == (
        "collect",
        "render",
        "signals",
        "annotate",
        "build",
        "bench",
        "train",
        "pipeline",
        "ledger",
    )
    for stage in stages:
        spec = migration.stage_spec(stage)
        assert migration.validate_stage_spec(spec) == spec
        assert spec["stage"] == stage
        assert spec["module"] == f"ildivino.{stage}"
        assert spec["command"] == ["uv", "run", "ildivino", stage]
        assert spec["adapter"]["name"] == migration.ADAPTER_NAME
        assert spec["research_records"]
        assert list(migration.preserved_research_records(stage)) == spec["research_records"]
        assert migration.stage_command(stage, ["--limit", "2"]) == [
            "uv",
            "run",
            "ildivino",
            stage,
            "--limit",
            "2",
        ]
    with pytest.raises(ValidationError):
        migration.stage_spec("unknown")
    bad_module = copy.deepcopy(migration.stage_spec("build"))
    bad_module["module"] = "ildivino.other"
    with pytest.raises(ValidationError):
        migration.validate_stage_spec(bad_module)
    bad_records = copy.deepcopy(migration.stage_spec("build"))
    bad_records["research_records"] = []
    with pytest.raises(ValidationError):
        migration.validate_stage_spec(bad_records)


def test_stage_adapter_runs_with_stub_and_preserves_records(store: Store):
    commands: list[list[str]] = []

    def stub(argv: list[str]) -> int:
        commands.append(argv)
        return 0

    run = migration.run_stage(
        store, "il_divino", "collect", runner=stub, args=("--limit", "2"), runner_name="stub"
    )
    assert run["command"] == ["uv", "run", "ildivino", "collect", "--limit", "2"]
    assert run["exit_code"] == 0
    assert run["status"] == "succeeded"
    assert run["research_records"] == migration.stage_spec("collect")["research_records"]
    assert commands == [run["command"]]
    assert store.get_record("il_divino", "workflow_runs", run["run_id"]) == run
    assert store.verify_ledger("il_divino")

    failing = migration.run_stage(
        store,
        "il_divino",
        "build",
        runner=lambda argv: {"exit_code": 2, "output_digest": "sha256:deadbeef"},
        runner_name="stub",
    )
    assert failing["status"] == "failed"
    assert failing["extra"] == {"output_digest": "sha256:deadbeef"}
    events = store.read_events("il_divino", "workflow_stage_run")
    assert [event["data"]["exit_code"] for event in events] == [0, 2]
    with pytest.raises(ValidationError):
        migration.run_stage(store, "il_divino", "build", runner=lambda argv: "not-an-int")


def test_baseline_verification_requires_approval_for_regression(store: Store):
    baseline = migration.register_baseline(store, "il_divino", "build", source="H03")
    result = migration.verify_stage(store, "il_divino", "build")
    assert result["ok"] and not result["approved"]
    assert result["baseline_digest"] == baseline["contract_digest"]
    assert result["changed_fields"] == []

    regressed = copy.deepcopy(migration.contract_of(migration.stage_spec("build")))
    regressed["outputs"] = regressed["outputs"] + ["data/processed/extra/"]
    with pytest.raises(ValidationError, match="unapproved functional regression"):
        migration.verify_stage(store, "il_divino", "build", observed_contract=regressed)
    with pytest.raises(ValidationError):
        migration.approve_regression(
            store,
            "il_divino",
            "build",
            baseline_id=baseline["baseline_id"],
            observed_digest="sha256:" + "0" * 64,
            approved_by="",
            reason="no approver",
        )
    observed_digest = migration.digest_object(regressed)
    decision = migration.approve_regression(
        store,
        "il_divino",
        "build",
        baseline_id=baseline["baseline_id"],
        observed_digest=observed_digest,
        approved_by="lead",
        reason="intentional output addition",
        evidence_refs=["evid-1"],
    )
    approved = migration.verify_stage(store, "il_divino", "build", observed_contract=regressed)
    assert approved["ok"] and approved["approved"]
    assert approved["decision_id"] == decision["decision_id"]
    assert approved["changed_fields"] == ["outputs"]
    with pytest.raises(NotFound):
        migration.verify_stage(store, "il_divino", "render")


def test_retirement_requires_consumer_migration_and_records_mapping(store: Store):
    migration.register_stage(store, "il_divino", "collect")
    with pytest.raises(ValidationError, match="cannot retire"):
        migration.retire_stage(
            store,
            "il_divino",
            "collect",
            replacement="harness.collect",
            consumers=["pipeline"],
            retired_by="lead",
            reason="superseded by harness adapter",
        )
    migration.record_consumer_migration(
        store, "il_divino", "collect", "pipeline", target="harness.collect", status="pending"
    )
    with pytest.raises(ValidationError, match="cannot retire"):
        migration.retire_stage(
            store,
            "il_divino",
            "collect",
            replacement="harness.collect",
            consumers=["pipeline"],
            retired_by="lead",
            reason="superseded by harness adapter",
        )
    migration.record_consumer_migration(
        store,
        "il_divino",
        "collect",
        "pipeline",
        target="harness.collect",
        status="migrated",
        evidence_refs=["migration-pr-1"],
    )
    assert (
        migration.consumer_migration_status(store, "il_divino", "collect", "pipeline")["status"]
        == "migrated"
    )
    retired = migration.retire_stage(
        store,
        "il_divino",
        "collect",
        replacement="harness.collect",
        consumers=["pipeline"],
        retired_by="lead",
        reason="superseded by harness adapter",
    )
    assert retired["status"] == "retired" and retired["replacement"] == "harness.collect"
    assert migration.current_stage(store, "il_divino", "collect")["status"] == "retired"
    mapping = {entry["stage"]: entry for entry in migration.migration_mapping(store, "il_divino")}
    assert mapping["collect"]["status"] == "retired"
    assert mapping["collect"]["replacement"] == "harness.collect"
    assert mapping["collect"]["research_records"]
    assert mapping["build"]["status"] == "supported"
    with pytest.raises(ValidationError):
        migration.run_stage(store, "il_divino", "collect", runner=lambda argv: 0)
    with pytest.raises(ValidationError):
        migration.retire_stage(
            store,
            "il_divino",
            "collect",
            replacement="harness.collect",
            consumers=["pipeline"],
            retired_by="lead",
            reason="again",
        )
    assert migration.stage_spec("collect")["module"] == "ildivino.collect"


# ---------------------------------------------------------------------------
# H31 (#137) release policy
# ---------------------------------------------------------------------------
def test_release_verification_and_controlled_adoption(store: Store):
    _register_default_principals(store)
    _build_base_releases(store)
    release.build_release(
        store,
        "r3",
        harness="1.1.0",
        schemas={"design_sample": "1.1.0"},
        adapters={"collect": "1.0.0"},
        supersedes="r2",
        conditions={"platform": "darwin-arm64"},
    )
    report = release.verify_release(store, "r3")
    assert report["ok"]
    assert report["breaking_changes"] == []
    changes = {entry["component"]: entry for entry in report["changes"]}
    assert changes["harness"]["change"] == "minor"
    assert changes["schemas.design_sample"]["change"] == "minor"
    assert report["principals"]["il_divino"]["adoptable"] is True
    assert report["principals"]["studio"]["adoptable"] is True
    assert report["principals"]["linux_home"]["adoptable"] is False
    assert "environment_mismatch:platform" in report["principals"]["linux_home"]["issues"]

    verification = release.record_verification(
        store, "r3", verifier="release-bot", evidence_refs=["evid-verify"]
    )
    assert verification["verification_id"].startswith("r3.verify.")
    assert release.get_verification(store, verification["verification_id"]) == verification
    with pytest.raises(ValidationError):
        release.adopt_release(
            store,
            "linux_home",
            "r3",
            verification_id=verification["verification_id"],
            approved_by="lead",
            evidence_refs=["evid-adopt"],
            deployment_id="deploy-linux",
            monitoring={"metric": "latency"},
            rollback_to="r2",
        )
    adopted = release.adopt_release(
        store,
        "il_divino",
        "r3",
        verification_id=verification["verification_id"],
        approved_by="lead",
        evidence_refs=["evid-adopt"],
        deployment_id="deploy-3",
        monitoring={"metric": "latency", "window": "24h"},
        rollback_to="r2",
        environment={"platform": "darwin-arm64"},
    )
    assert adopted["release_id"] == "r3"
    assert adopted["rollback_to"] == "r2"
    assert adopted["approved_by"] == "lead"
    assert adopted["deployment_id"] == "deploy-3"
    assert adopted["monitoring"]["window"] == "24h"
    assert adopted["rollback_to"] == "r2"
    deployment = release.current_deployment(store, "il_divino")
    assert deployment["status"] == "active" and deployment["release_id"] == "r3"
    eligibility = release.recompute_eligibility(store, "il_divino")
    assert eligibility["eligible"] is True and eligibility["reasons"] == []
    assert store.verify_ledger("il_divino")
    with pytest.raises(ValidationError):
        release.adopt_release(
            store,
            "il_divino",
            "r3",
            verification_id="missing-verification",
            approved_by="lead",
            evidence_refs=["evid"],
            deployment_id="deploy-x",
            monitoring={"metric": "x"},
            rollback_to="r2",
        )
    with pytest.raises(ValidationError):
        release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id=verification["verification_id"],
            approved_by="lead",
            evidence_refs=["evid"],
            deployment_id="deploy-y",
            monitoring={"metric": "x"},
            rollback_to="r1",
        )


def test_breaking_change_requires_migration_before_adoption(store: Store):
    _register_default_principals(store)
    _build_base_releases(store)
    release.build_release(
        store,
        "r3",
        harness="2.0.0",
        schemas={"design_sample": "2.0.0"},
        adapters={"collect": "1.0.0"},
        supersedes="r2",
        conditions={"platform": "darwin-arm64"},
    )
    report = release.verify_release(store, "r3")
    assert {c["component"] for c in report["breaking_changes"]} == {
        "harness",
        "schemas.design_sample",
    }
    entry = report["principals"]["il_divino"]
    assert entry["adoptable"] is False
    assert set(entry["breaking_unmigrated"]) == {"harness", "schemas.design_sample"}
    verification = release.record_verification(
        store, "r3", verifier="release-bot", evidence_refs=["evid-verify"]
    )
    with pytest.raises(ValidationError):
        release.adopt_release(
            store,
            "il_divino",
            "r3",
            verification_id=verification["verification_id"],
            approved_by="lead",
            evidence_refs=["evid-adopt"],
            deployment_id="deploy-3",
            monitoring={"metric": "latency"},
            rollback_to="r2",
        )
    release.record_migration(
        store,
        "mig-harness",
        from_release="r2",
        to_release="r3",
        component="harness",
        steps=["reinstall harness"],
        approved_by="lead",
        evidence_refs=["evid-mig"],
    )
    report = release.verify_release(store, "r3")
    assert report["principals"]["il_divino"]["adoptable"] is False
    release.record_migration(
        store,
        "mig-schema",
        from_release="r2",
        to_release="r3",
        component="schemas.design_sample",
        steps=["convert sample records"],
        approved_by="lead",
        evidence_refs=["evid-mig"],
    )
    report = release.verify_release(store, "r3")
    entry = report["principals"]["il_divino"]
    assert entry["adoptable"] is True
    assert report["migrations"] == ["mig-harness", "mig-schema"]
    verification = release.record_verification(
        store, "r3", verifier="release-bot", evidence_refs=["evid-verify"]
    )
    adopted = release.adopt_release(
        store,
        "il_divino",
        "r3",
        verification_id=verification["verification_id"],
        approved_by="lead",
        evidence_refs=["evid-adopt"],
        deployment_id="deploy-3",
        monitoring={"metric": "latency"},
        rollback_to="r2",
    )
    assert adopted["rollback_to"] == "r2"


def test_contradictory_finding_suspends_and_rolls_back_preserving_history(store: Store):
    _register_default_principals(store)
    _build_base_releases(store)
    adoption = _adopt_latest(store)
    assert release.current_deployment(store, "il_divino")["release_id"] == "r2"
    release.record_finding(
        store,
        "f-contra",
        discovered_by="reviewer",
        summary="replication contradicts r2 improvement",
        status="contradicted",
        affects=["r2"],
        evidence_refs=["evid-contra"],
    )
    eligibility = release.recompute_eligibility(store, "il_divino")
    assert eligibility["eligible"] is False
    assert "contradictory_finding:f-contra" in eligibility["reasons"]
    suspended = release.suspend_adoption(
        store,
        "il_divino",
        reason="contradictory finding",
        trigger="contradictory_finding",
        approved_by="lead",
        evidence_refs=["f-contra"],
    )
    assert suspended["status"] == "suspended"
    state = release.current_deployment(store, "il_divino")
    assert state["status"] == "suspended" and state["release_id"] == "r2"
    assert "adoption_suspended" in release.recompute_eligibility(store, "il_divino")["reasons"]
    rolled = release.rollback_adoption(
        store,
        "il_divino",
        reason="contradictory finding",
        trigger="contradictory_finding",
        approved_by="lead",
        evidence_refs=["f-contra"],
    )
    assert rolled["status"] == "rolled_back" and rolled["restored_release"] == "r1"
    state = release.current_deployment(store, "il_divino")
    assert state["status"] == "rolled_back" and state["release_id"] == "r1"
    eligibility = release.recompute_eligibility(store, "il_divino")
    assert eligibility["eligible"] is True and eligibility["reasons"] == []
    # Historical decisions remain searchable after reversal.
    adoptions = store.list_records("il_divino", "adoptions")
    assert [record["adoption_id"] for record in adoptions] == [adoption["adoption_id"]]
    assert len(store.list_records("il_divino", "reversals")) == 2
    with pytest.raises(ValidationError):
        release.rollback_adoption(
            store,
            "il_divino",
            reason="duplicate",
            trigger="manual",
            approved_by="lead",
            evidence_refs=["evid"],
        )
    assert store.verify_ledger("il_divino")


def test_authorization_withdrawal_and_environment_change_recompute_eligibility(store: Store):
    _register_default_principals(store)
    _build_base_releases(store)
    _adopt_latest(store)
    release.record_environment_change(
        store,
        "il_divino",
        changed_by="ops",
        environment={"platform": "linux-x86_64"},
        reason="host replaced",
    )
    eligibility = release.recompute_eligibility(store, "il_divino")
    assert eligibility["eligible"] is False
    assert "environment_changed:platform" in eligibility["reasons"]
    release.record_dependency_change(
        store,
        "il_divino",
        changed_by="ops",
        component="adapters.collect",
        version="2.0.0",
        reason="adapter removed",
    )
    assert (
        "dependency_change:adapters.collect"
        in release.recompute_eligibility(store, "il_divino")["reasons"]
    )
    release.withdraw_authorization(
        store,
        "il_divino",
        withdrawn_by="governance",
        reason="authorization lapsed",
        evidence_refs=["evid-withdraw"],
    )
    assert release.current_authorization(store, "il_divino")["status"] == "withdrawn"
    eligibility = release.recompute_eligibility(store, "il_divino")
    assert "authorization_withdrawn" in eligibility["reasons"]
    with pytest.raises(ValidationError):
        release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id=release.record_verification(store, "r2", verifier="bot")[
                "verification_id"
            ],
            approved_by="lead",
            evidence_refs=["evid"],
            deployment_id="deploy-new",
            monitoring={"metric": "x"},
            rollback_to="r1",
        )
    rolled = release.rollback_adoption(
        store,
        "il_divino",
        reason="authorization withdrawn",
        trigger="authorization_withdrawal",
        approved_by="governance",
        evidence_refs=["evid-withdraw"],
    )
    assert rolled["restored_release"] == "r1"
    assert release.recompute_eligibility(store, "il_divino")["eligible"] is False


# ---------------------------------------------------------------------------
# H33 (#139) capabilities
# ---------------------------------------------------------------------------
def test_capability_traces_objective_to_independent_evaluation(store: Store):
    capability.define_capability(
        store,
        "il_divino",
        "visual_hierarchy",
        version="1.0",
        name="Visual hierarchy",
        description="clear reading order and focal priority",
    )
    capability.define_capability(
        store,
        "il_divino",
        "design_sense",
        version="1.0",
        name="Design sense",
        description="overall design quality",
        relationships=[{"type": "requires", "capability_id": "visual_hierarchy", "version": "1.0"}],
    )
    links = [
        ("objective", "obj-001"),
        ("question", "q-001"),
        ("evidence", "evid-001"),
        ("example", "example-001"),
        ("model_role", "designer"),
        ("benchmark", "design_v1"),
        ("release", "rel-1"),
    ]
    for kind, target in links:
        capability.link_capability(
            store,
            "il_divino",
            "design_sense",
            "1.0",
            kind,
            target,
            evidence_refs=["evid-001"],
        )
    capability.record_capability_evaluation(
        store,
        "il_divino",
        "eval-001",
        capability_id="design_sense",
        version="1.0",
        benchmark_id="design_v1",
        model_role="designer",
        release_id="rel-2",
        metrics={"score": 0.72},
        independent=True,
        evidence_refs=["evid-001"],
    )
    change = capability.record_capability_change(
        store,
        "il_divino",
        "chg-1",
        capability_id="design_sense",
        version="1.0",
        from_release="rel-1",
        to_release="rel-2",
        metric="score",
        before=0.64,
        after=0.72,
        evidence_refs=["eval-001"],
    )
    assert change["delta"] == pytest.approx(0.08)
    assert change["direction"] == "increase"
    trace = capability.trace_capability(store, "il_divino", "design_sense", "1.0")
    assert trace["traceable"] is True
    assert [[node["kind"] for node in trace["chain"]]] == [
        ["objective", "capability", "benchmark", "model_role", "evaluation", "release"]
    ]
    assert trace["chain"][0]["id"] == "obj-001"
    assert trace["chain"][3]["id"] == "designer"
    assert trace["chain"][4]["id"] == "eval-001"
    assert [record["evaluation_id"] for record in trace["independent_results"]] == ["eval-001"]
    assert trace["changes"][0]["change_id"] == "chg-1"
    assert trace["links"]["question"] == ["q-001"]
    assert trace["links"]["example"] == ["example-001"]
    assert trace["links"]["evidence"] == ["evid-001"]
    assert trace["related_capabilities"][0]["capability"]["capability_id"] == "visual_hierarchy"
    assert capability.trace_capability(store, "il_divino", "design_sense")["version"] == "1.0"
    with pytest.raises(NotFound):
        capability.link_capability(store, "il_divino", "missing", "1.0", "objective", "obj")
    with pytest.raises(ValidationError):
        capability.link_capability(store, "il_divino", "design_sense", "1.0", "unknown-kind", "obj")
    with pytest.raises(NotFound):
        capability.define_capability(
            store,
            "il_divino",
            "derived",
            version="1.0",
            name="Derived",
            description="missing parent",
            relationships=[{"type": "part_of", "capability_id": "missing", "version": "1.0"}],
        )


def test_capability_non_independent_evaluation_and_deprecation_chain(store: Store):
    capability.define_capability(
        store,
        "il_divino",
        "legacy_style",
        version="1.0",
        name="Legacy style",
        description="old capability",
    )
    for kind, target in (
        ("objective", "obj-2"),
        ("benchmark", "bench-2"),
        ("model_role", "role-2"),
    ):
        capability.link_capability(store, "il_divino", "legacy_style", "1.0", kind, target)
    capability.record_capability_evaluation(
        store,
        "il_divino",
        "eval-non-independent",
        capability_id="legacy_style",
        version="1.0",
        benchmark_id="bench-2",
        model_role="role-2",
        release_id="rel-2",
        metrics={"score": 0.5},
        independent=False,
    )
    trace = capability.trace_capability(store, "il_divino", "legacy_style", "1.0")
    assert trace["traceable"] is False
    assert trace["independent_results"] == []
    assert trace["chain"] == []
    with pytest.raises(ValidationError):
        capability.record_capability_evaluation(
            store,
            "il_divino",
            "eval-bad-flag",
            capability_id="legacy_style",
            version="1.0",
            benchmark_id="bench-2",
            model_role="role-2",
            release_id="rel-2",
            metrics={"score": 0.5},
            independent="yes",
        )
    capability.define_capability(
        store,
        "il_divino",
        "legacy_style",
        version="2.0",
        name="Legacy style",
        description="replacement capability",
    )
    with pytest.raises(NotFound):
        capability.deprecate_capability(
            store,
            "il_divino",
            "legacy_style",
            "1.0",
            deprecated_by="lead",
            reason="replace",
            replacement={"capability_id": "missing", "version": "1.0"},
        )
    deprecation = capability.deprecate_capability(
        store,
        "il_divino",
        "legacy_style",
        "1.0",
        deprecated_by="lead",
        reason="replaced by v2",
        replacement={"capability_id": "legacy_style", "version": "2.0"},
        evidence_refs=["evid-deprecate"],
    )
    assert deprecation["replacement"] == {
        "capability_id": "legacy_style",
        "version": "2.0",
    }
    status = capability.capability_status(store, "il_divino", "legacy_style", "1.0")
    assert status["status"] == "deprecated"
    resolved = capability.resolve_capability(store, "il_divino", "legacy_style", "1.0")
    assert resolved["version"] == "2.0"
    capability.deprecate_capability(
        store,
        "il_divino",
        "legacy_style",
        "2.0",
        deprecated_by="lead",
        reason="cyclic replacement",
        replacement={"capability_id": "legacy_style", "version": "1.0"},
    )
    with pytest.raises(ValidationError, match="cycle"):
        capability.resolve_capability(store, "il_divino", "legacy_style", "1.0")
    with pytest.raises(ValidationError):
        capability.record_capability_change(
            store,
            "il_divino",
            "chg-bad",
            capability_id="legacy_style",
            version="1.0",
            from_release="rel-1",
            to_release="rel-1",
            metric="score",
            before=0.5,
            after=0.6,
        )


# ---------------------------------------------------------------------------
# H44 (#165) continuous improvement registry
# ---------------------------------------------------------------------------
def test_improvement_discovery_to_cross_principal_adoption_regression_and_withdrawal(store: Store):
    _register_default_principals(store)
    _build_base_releases(store)
    release.record_finding(
        store,
        "f-001",
        discovered_by="il_divino",
        summary="structure-aware prompts reduce invalid markup",
        status="validated",
        evidence_refs=["evid-discovery"],
        category="methodological",
    )
    improvement = release.propose_improvement(
        store,
        "imp-1",
        title="Structure-aware prompt template",
        summary="template with explicit heading and spacing constraints",
        discovered_by="il_divino",
        category="methodological",
        originating_findings=["f-001"],
        compatibility={
            "components": {
                "harness": ">=1.0.0",
                "schemas.design_sample": "1.0.0",
                "adapters.collect": "1.0.0",
            },
            "environments": {"platform": "darwin-arm64"},
        },
        transferable_object="prompt template and validation predicate",
    )
    assert improvement["status"] == "proposed"
    with pytest.raises(NotFound):
        release.propose_improvement(
            store,
            "imp-missing-finding",
            title="x",
            summary="y",
            discovered_by="il_divino",
            category="engineering",
            originating_findings=["f-does-not-exist"],
        )
    with pytest.raises(ValidationError):
        release.propose_improvement(
            store,
            "imp-bad-category",
            title="x",
            summary="y",
            discovered_by="il_divino",
            category="unknown",
            originating_findings=["f-001"],
        )
    with pytest.raises(ValidationError):
        release.release_improvement(
            store,
            "imp-1",
            "1.0.0",
            release_id="r2",
            released_by="release-lead",
            evidence_refs=["evid-release"],
        )
    release.record_qualification(
        store,
        "imp-1",
        "qual-1",
        qualified_by="il_divino",
        evidence_refs=["evid-qual"],
        baseline={"invalid_markup_rate": 0.18},
        result={"invalid_markup_rate": 0.07},
        target_principal="il_divino",
    )
    improvement_release = release.release_improvement(
        store,
        "imp-1",
        "1.0.0",
        release_id="r2",
        released_by="release-lead",
        evidence_refs=["qual-1"],
        notes="included in r2",
    )
    assert improvement_release["improvement_release_id"] == "imp-1.v1.0.0"
    compatibility = release.check_improvement_compatibility(store, "imp-1", "studio")
    assert compatibility["compatible"] is True
    assert compatibility["issues"] == []
    linux_compatibility = release.check_improvement_compatibility(store, "imp-1", "linux_home")
    assert linux_compatibility["compatible"] is False
    assert "environment_mismatch:platform" in linux_compatibility["issues"]
    with pytest.raises(ValidationError):
        release.adopt_improvement(
            store,
            "linux_home",
            "imp-1",
            "imp-1.v1.0.0",
            approved_by="lead",
            evidence_refs=["evid-target"],
            deployment_id="deploy-linux",
            monitoring={"metric": "invalid_markup_rate"},
            rollback_to="r1",
            target_local_result={"result": 0.09},
        )
    adoption = release.adopt_improvement(
        store,
        "studio",
        "imp-1",
        "imp-1.v1.0.0",
        approved_by="studio-lead",
        evidence_refs=["evid-target"],
        deployment_id="deploy-studio-1",
        monitoring={"metric": "invalid_markup_rate", "window": "7d"},
        rollback_to="r1",
        target_local_result={"baseline": 0.18, "result": 0.09},
    )
    assert adoption["adoption_id"] == "imp-1.studio.a001"
    trace = release.trace_improvement(store, "imp-1")
    assert trace["status"] == "released"
    assert trace["discovered_by"] == "il_divino"
    assert trace["adopted_by"] == ["studio"]
    assert trace["cross_principal_adopted"] is True
    assert [node["kind"] for node in trace["chain"]] == [
        "finding",
        "improvement",
        "qualification",
        "improvement_release",
        "adoption",
    ]
    assert trace["chain"][0]["id"] == "f-001"
    assert trace["chain"][-1]["principal"] == "studio"
    assert trace["adoptions"][0]["eligible"] is True
    assert trace["adoptions"][0]["reasons"] == []

    release.record_improvement_regression(
        store,
        "imp-1",
        "reg-1",
        principal_id="studio",
        reported_by="studio-lead",
        description="target-local evaluation regressed on long pages",
        evidence_refs=["evid-regression"],
    )
    eligibility = release.improvement_eligibility(store, adoption["adoption_id"])
    assert eligibility["eligible"] is False
    assert "regression:reg-1" in eligibility["reasons"]
    assert release.trace_improvement(store, "imp-1")["status"] == "regressed"
    with pytest.raises(ValidationError):
        release.adopt_improvement(
            store,
            "studio",
            "imp-1",
            "imp-1.v1.0.0",
            approved_by="studio-lead",
            evidence_refs=["evid-target-2"],
            deployment_id="deploy-studio-2",
            monitoring={"metric": "invalid_markup_rate"},
            rollback_to="r1",
            target_local_result={"result": 0.08},
        )
    release.record_finding(
        store,
        "f-contra",
        discovered_by="reviewer",
        summary="independent replication contradicts f-001",
        status="contradicted",
        contradicts="f-001",
        affects=["imp-1"],
        evidence_refs=["evid-contra"],
    )
    eligibility = release.improvement_eligibility(store, adoption["adoption_id"])
    assert "contradictory_finding:f-contra" in eligibility["reasons"]
    reversal = release.rollback_improvement_adoption(
        store,
        adoption["adoption_id"],
        reason="contradictory finding and regression",
        trigger="contradictory_finding",
        approved_by="studio-lead",
        evidence_refs=["f-contra", "reg-1"],
    )
    assert reversal["status"] == "rolled_back"
    assert reversal["restored_release"] == "r1"
    eligibility = release.improvement_eligibility(store, adoption["adoption_id"])
    assert eligibility["status"] == "rolled_back"
    assert "adoption_rolled_back" in eligibility["reasons"]
    trace = release.trace_improvement(store, "imp-1")
    assert trace["adoptions"][0]["status"] == "rolled_back"
    assert len(trace["adoptions"]) == 1
    assert len(trace["reversals"]) == 1
    assert len(trace["regressions"]) == 1
    with pytest.raises(ValidationError):
        release.rollback_improvement_adoption(
            store,
            adoption["adoption_id"],
            reason="duplicate",
            trigger="manual",
            approved_by="studio-lead",
            evidence_refs=["evid"],
        )
    release.withdraw_improvement(
        store,
        "imp-1",
        withdrawn_by="governance",
        reason="withdrawn after contradictory finding",
        evidence_refs=["f-contra"],
    )
    trace = release.trace_improvement(store, "imp-1")
    assert trace["status"] == "withdrawn"
    assert len(trace["withdrawals"]) == 1
    assert (
        "improvement_withdrawn"
        in release.improvement_eligibility(store, adoption["adoption_id"])["reasons"]
    )
    with pytest.raises(ValidationError, match="withdrawn"):
        release.adopt_improvement(
            store,
            "studio",
            "imp-1",
            "imp-1.v1.0.0",
            approved_by="studio-lead",
            evidence_refs=["evid-target-3"],
            deployment_id="deploy-studio-3",
            monitoring={"metric": "invalid_markup_rate"},
            rollback_to="r1",
            target_local_result={"result": 0.07},
        )
    assert store.verify_ledger("studio")
