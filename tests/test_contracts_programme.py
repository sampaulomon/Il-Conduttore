from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from il_conduttore.core import PURPOSES, Store, ValidationError
from il_conduttore.migration import (
    SUPPORTED_ADAPTER_VERSIONS,
    SUPPORTED_STAGE_SPEC_VERSIONS,
    UNSUPPORTED_LEGACY_PATHS,
    approve_migration_authority,
    audit_migration_adapters,
    authority_expansion,
    contract_of,
    historical_manifests,
    migration_compatibility_matrix,
    migration_mapping,
    register_baseline,
    register_stage,
    run_stage,
    stage_authority,
    stage_spec,
    validate_adapter_command,
    validate_stage_spec,
    verify_migration_authority,
    verify_stage,
)
from il_conduttore.models import (
    DomainVerificationAdapter,
    RemoteAdapter,
    build_model_artifact_adapter,
    record_domain_verification,
    register_model_artifact,
    validate_domain_evaluation,
    validate_model_artifact,
    validate_model_capabilities,
)
from il_conduttore.principals import (
    PrincipalBroker,
    inventory_principal_contracts,
    load_manifest_inventory,
    manifest_requirements,
    non_design_principal_manifest,
    onboard_principal,
    register_credential,
    register_principal,
    supported_contract_matrix,
    validate_manifest,
    web_interface_manifest_draft,
)

ROOT = Path(__file__).resolve().parents[1]
IL_MANIFEST = ROOT / "principals" / "il_divino" / "manifest.json"
T0 = "2026-12-30T00:00:00Z"
ALL_ACTIONS = (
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
)


def _artifact() -> dict:
    return {
        "contract_version": "1.0",
        "model_id": "org/model",
        "revision_id": "rev-1",
        "revision": "abc123",
        "publisher": "Example Lab",
        "architecture": "transformer",
        "artifact_digest": "sha256:" + "a" * 64,
        "tokenizer": "tokenizer.json",
        "chat_template": "{{ messages }}",
        "capabilities": {
            "modalities": ["text"],
            "features": ["structured_output"],
            "supported_output_formats": ["text", "json"],
            "max_input_tokens": 2048,
            "max_output_tokens": 512,
            "max_batch_size": 4,
            "default_sampling": {"temperature": 0.0},
        },
        "supported_tasks": ["text"],
        "runtime_compatibility": [
            {
                "engine": "mlx",
                "engine_version": "0.1",
                "precision": "fp16",
                "provider": "local",
                "provider_revision": "rev-1",
            }
        ],
        "evaluation_report": {
            "report_id": "report-1",
            "digest": "sha256:" + "b" * 64,
        },
        "licensing": {"license_id": "Apache-2.0", "rights_ref": "licence:apache"},
        "known_limitations": ["small context window"],
    }


def _evaluation(status: str = "completed", **extra) -> dict:
    data = {
        "contract_version": "1.0",
        "evaluation_id": "eval-1",
        "status": status,
        "subject": {
            "model_id": "org/model",
            "revision_id": "rev-1",
            "artifact_digest": "sha256:" + "a" * 64,
        },
        "provenance": {"producer": "eval-harness", "producer_version": "1.0"},
        "quality_findings": [],
    }
    data.update(extra)
    return data


def test_supported_contract_matrix_maps_manifest_requirements():
    matrix = supported_contract_matrix()
    assert matrix["manifest_schema_versions"] == [1]
    assert matrix["harness_contract_versions"] == ["1"]
    assert {
        "schema_version",
        "identity",
        "harness_compatibility",
        "capabilities",
        "policies",
    } <= set(matrix["required_fields"])
    assert "resources" in matrix["optional_fields"]
    assert "html" in matrix["modalities"]
    assert sorted(PURPOSES) == matrix["purposes"]

    manifest = non_design_principal_manifest()
    requirements = manifest_requirements(manifest)
    assert requirements["schema_version"] == 1
    assert requirements["supported_harness_contract_versions"] == ["1"]
    assert requirements["capability_ids"] == ["archive-ingestion", "archive-retrieval"]
    assert requirements["resource_ids"] == ["archive-records"]
    assert requirements["operation_ids"] == ["ingest-record", "read-record"]
    assert requirements["completion_condition_ids"] == ["record-persisted"]
    assert requirements["policy_versions"] == {
        "programmes": "1.0.0",
        "ontology": "1.0.0",
        "evaluation_policy": "1.0.0",
        "model_selection": "1.0.0",
    }


def test_manifest_inventory_reports_contract_fields_deterministically(tmp_path: Path):
    non_design = non_design_principal_manifest()
    web = web_interface_manifest_draft()
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(non_design), encoding="utf-8")
    assert load_manifest_inventory([path]) == inventory_principal_contracts([non_design])
    inventory = inventory_principal_contracts([web, non_design])
    by_principal = {entry["principal"]: entry for entry in inventory}
    assert set(by_principal) == {"web_interface", "independent_archive"}
    archive = by_principal["independent_archive"]
    assert archive["capability_ids"] == ["archive-ingestion", "archive-retrieval"]
    assert archive["operation_ids"] == ["ingest-record", "read-record"]
    assert archive["harness_contract_versions"] == ["1"]
    assert archive["manifest_digest"].startswith("sha256:")
    assert archive == inventory_principal_contracts([non_design])[0]

    repo_inventory = load_manifest_inventory([IL_MANIFEST])
    assert repo_inventory[0]["principal"] == "il_divino"
    assert repo_inventory[0]["policy_versions"]["model_selection"]


def test_unsupported_manifest_versions_rejected_before_execution(store: Store):
    manifest = non_design_principal_manifest()
    bad_schema = copy.deepcopy(manifest)
    bad_schema["schema_version"] = 99
    with pytest.raises(ValidationError, match="unsupported version 99"):
        validate_manifest(bad_schema)

    bad_contract = copy.deepcopy(manifest)
    bad_contract["harness_compatibility"] = {"contract_versions": ["99"]}
    with pytest.raises(ValidationError, match="unsupported harness contract"):
        validate_manifest(bad_contract)

    pid = manifest["identity"]["id"]
    with pytest.raises(ValidationError):
        register_principal(store, bad_contract)
    assert not store.has_record(pid, "principals", pid)


def test_non_design_principal_qualifies_through_generic_broker(store: Store):
    manifest = non_design_principal_manifest()
    assert validate_manifest(manifest)["identity"]["id"] == "independent_archive"
    onboarded = onboard_principal(store, manifest, now=T0)
    pid = "independent_archive"
    assert onboarded["principal"] == pid
    assert store.has_record(pid, "principals", pid)

    secret = "archive-secret-canary"
    register_credential(store, pid, "key-1", secret, created_at=T0)
    broker = PrincipalBroker(store)
    session = broker.authenticate(pid, "key-1", secret, now=T0)
    broker.grant_permission(
        session,
        pid,
        purposes=sorted(PURPOSES),
        actions=list(ALL_ACTIONS),
        resource_kinds=["all"],
        now=T0,
    )
    record = broker.write_record(
        session,
        "studies",
        "archive-study-1",
        {"question": "Which public records overlap?", "representation": "tabular"},
        purpose="research",
        now=T0,
    )
    assert (
        broker.read_record(session, pid, "studies", "archive-study-1", purpose="research", now=T0)
        == record
    )


def test_web_interface_principal_draft_defines_submission_and_retrieval_contract():
    draft = web_interface_manifest_draft()
    validated = validate_manifest(draft)
    assert validated["identity"]["id"] == "web_interface"
    assert validated["identity"]["version"] == "0.1.0"
    assert "html" in validated["modalities"]
    assert {capability["id"] for capability in validated["capabilities"]} == {
        "web-submission",
        "web-retrieval",
    }
    assert {resource["id"] for resource in validated["resources"]} == {
        "web-requests",
        "web-outputs",
    }
    requirements = manifest_requirements(validated)
    assert set(requirements["operation_ids"]) == {
        "list-requests",
        "read-request",
        "read-response",
        "submit-request",
    }
    assert set(requirements["completion_condition_ids"]) == {
        "completion-verified",
        "request-recorded",
        "response-available",
    }


def test_model_artifact_and_declared_capabilities_validate_before_adapter(store: Store):
    artifact = _artifact()
    validated = validate_model_artifact(artifact)
    assert validated["model_id"] == "org/model"
    assert validated["capabilities"]["features"] == ["structured_output"]
    record = register_model_artifact(store, "il_divino", "artifact-1", artifact)
    assert record["id"] == "artifact-1"
    assert record["model_id"] == "org/model"
    assert store.has_record("il_divino", "model_artifacts", "artifact-1")

    unsupported_modality = copy.deepcopy(artifact)
    unsupported_modality["capabilities"]["modalities"] = ["hologram"]
    with pytest.raises(ValidationError, match="unsupported model modality"):
        validate_model_artifact(unsupported_modality)

    unsupported_feature = copy.deepcopy(artifact)
    unsupported_feature["capabilities"]["features"] = ["telepathy"]
    with pytest.raises(ValidationError, match="unsupported model feature"):
        validate_model_artifact(unsupported_feature)

    missing_task_feature = copy.deepcopy(artifact)
    missing_task_feature["supported_tasks"] = ["embedding"]
    with pytest.raises(ValidationError):
        validate_model_artifact(missing_task_feature)

    with pytest.raises(ValidationError, match="cannot satisfy task"):
        validate_model_capabilities(
            {"modalities": ["text"], "features": [], "supported_output_formats": ["text"]},
            task="embedding",
        )


def test_model_artifact_adapter_requires_matching_declared_runtime(store: Store):
    artifact = _artifact()
    adapter = build_model_artifact_adapter(
        artifact,
        backend_id="backend-1",
        transport=lambda *args, **kwargs: None,
        provider="local",
        provider_revision="rev-1",
        precision="fp16",
    )
    assert isinstance(adapter, RemoteAdapter)
    assert adapter.backend_id == "backend-1"

    with pytest.raises(ValidationError):
        build_model_artifact_adapter(
            artifact,
            backend_id="backend-2",
            transport=lambda *args, **kwargs: None,
            provider="local",
            provider_revision="rev-1",
            precision="int4",
        )
    with pytest.raises(ValidationError):
        build_model_artifact_adapter(
            artifact,
            backend_id="backend-3",
            transport=lambda *args, **kwargs: None,
            provider="other",
            provider_revision="rev-1",
            precision="fp16",
        )


def test_domain_verification_adapter_accepts_structured_outcomes(store: Store):
    completed = _evaluation()
    assert validate_domain_evaluation(completed)["status"] == "completed"
    adapter = DomainVerificationAdapter()
    accepted = adapter.accept(completed)
    assert accepted["evaluation_id"] == "eval-1"
    record = record_domain_verification(store, "il_divino", completed, adapter=adapter)
    assert record["status"] == "completed"
    assert store.has_record("il_divino", "domain_verifications", "eval-1")

    blocked = _evaluation(
        "blocked",
        evaluation_id="eval-blocked",
        blocked={"reasons": ["human review required"], "human_required": True},
    )
    stored_blocked = record_domain_verification(store, "il_divino", blocked)
    assert stored_blocked["blocked"]["human_required"] is True

    failed = _evaluation(
        "failed",
        evaluation_id="eval-failed",
        failure={"code": "runtime_error", "message": "evaluation aborted", "retryable": True},
    )
    assert validate_domain_evaluation(failed)["failure"]["retryable"] is True

    with pytest.raises(ValidationError, match="requires failure"):
        validate_domain_evaluation(_evaluation("failed", evaluation_id="eval-bad"))
    with pytest.raises(ValidationError, match="unsupported domain evaluation"):
        adapter.accept({**completed, "contract_version": "2.0"})


def test_migration_stage_semantics_and_historical_manifests_are_preserved(store: Store):
    stage = "collect"
    record = register_stage(store, "il_divino", stage)
    assert record["version"] == 1
    baseline = register_baseline(store, "il_divino", stage)
    assert baseline["baseline_id"] == "collect.v1"
    canonical_contract = contract_of(stage_spec(stage))
    assert stage_authority(canonical_contract) == {
        "inputs": sorted(canonical_contract["inputs"]),
        "outputs": sorted(canonical_contract["outputs"]),
        "research_records": sorted(canonical_contract["research_records"]),
    }
    verified = verify_stage(store, "il_divino", stage, observed_contract=canonical_contract)
    assert verified["ok"] is True

    run = run_stage(store, "il_divino", stage, runner=lambda command: 0)
    assert run["status"] == "succeeded"
    assert run["command"] == ["uv", "run", "ildivino", stage]
    assert run["research_records"] == stage_spec(stage)["research_records"]

    manifests = historical_manifests(store, "il_divino", stage)
    assert len(manifests) == 1
    assert manifests[0]["version"] == 1
    assert manifests[0]["intended_behavior"] == canonical_contract
    mapping = migration_mapping(store, "il_divino")
    assert any(entry["stage"] == stage for entry in mapping)

    audit = audit_migration_adapters(store, "il_divino")
    assert audit["ok"] is True
    assert any(item["stage"] == stage for item in audit["matrix"]["stages"])
    assert len(audit["historical_manifests"]["items"]) == 1


def test_migration_authority_expansion_requires_attributable_approval(store: Store):
    stage = "collect"
    register_stage(store, "il_divino", stage)
    previous = contract_of(stage_spec(stage))
    expanded_spec = copy.deepcopy(stage_spec(stage))
    expanded_spec["outputs"].append("extra_output")
    next_contract = contract_of(expanded_spec)
    assert authority_expansion(previous, next_contract) == {"outputs": ["extra_output"]}

    with pytest.raises(ValidationError, match="cannot expand authority implicitly"):
        verify_migration_authority(
            store,
            "il_divino",
            stage,
            previous_contract=previous,
            next_contract=next_contract,
        )
    with pytest.raises(ValidationError, match="cannot expand authority implicitly"):
        register_stage(store, "il_divino", stage, spec=expanded_spec)

    approval = approve_migration_authority(
        store,
        "il_divino",
        stage,
        previous_contract=previous,
        next_contract=next_contract,
        approved_by="contract-owner",
        reason="explicit scope extension",
        evidence_refs=["issue:29"],
    )
    assert approval["decision_id"].startswith("migration-authority-collect-")
    verified = verify_migration_authority(
        store,
        "il_divino",
        stage,
        previous_contract=previous,
        next_contract=next_contract,
    )
    assert verified["expanded"] is True
    assert verified["decision_id"] == approval["decision_id"]
    registered = register_stage(store, "il_divino", stage, spec=expanded_spec)
    assert registered["version"] == 2
    assert audit_migration_adapters(store, "il_divino")["ok"] is True


def test_migration_adapter_audit_rejects_unsupported_versions_and_legacy_paths(store: Store):
    matrix = migration_compatibility_matrix(store, "il_divino")
    assert matrix["supported_stage_spec_versions"] == sorted(SUPPORTED_STAGE_SPEC_VERSIONS)
    assert matrix["supported_adapter_versions"] == {
        name: sorted(versions) for name, versions in SUPPORTED_ADAPTER_VERSIONS.items()
    }
    assert matrix["unsupported_legacy_paths"] == list(UNSUPPORTED_LEGACY_PATHS)
    assert validate_adapter_command(["uv", "run", "ildivino", "collect", "--fast"]) == [
        "uv",
        "run",
        "ildivino",
        "collect",
        "--fast",
    ]
    with pytest.raises(ValidationError, match="unsupported legacy migration path"):
        validate_adapter_command(["python", "-m", "ildivino"])
    with pytest.raises(ValidationError, match="unsupported migration adapter stage"):
        validate_adapter_command(["uv", "run", "ildivino", "unknown"])

    bad_schema = copy.deepcopy(stage_spec("collect"))
    bad_schema["schema_version"] = 99
    with pytest.raises(ValidationError, match="unsupported stage spec schema"):
        validate_stage_spec(bad_schema)

    bad_adapter = copy.deepcopy(stage_spec("collect"))
    bad_adapter["adapter"]["version"] = "2.0.0"
    with pytest.raises(ValidationError, match="unsupported migration adapter version"):
        validate_stage_spec(bad_adapter)


def test_architecture_and_compatibility_docs_cover_contract_inventory():
    architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    compatibility = (ROOT / "docs" / "COMPATIBILITY.md").read_text(encoding="utf-8")
    for module in (
        "core.py",
        "principals.py",
        "models.py",
        "execution.py",
        "capability.py",
        "pipeline.py",
        "release.py",
        "migration.py",
    ):
        assert module in architecture
        assert (ROOT / "src" / "il_conduttore" / module).exists()
    assert "Component and dependency inventory" in architecture
    assert "manifest_requirements" in architecture
    assert "independent_archive" in architecture
    assert "web_interface" in architecture
    assert "DomainVerificationAdapter" in architecture
    assert "Supported contract matrix" in compatibility
    assert "ildivino-cli" in compatibility
    assert "Model artifact contract" in compatibility
    assert "Domain evaluation contract" in compatibility
    assert "Migration adapter audit and authority policy" in compatibility
    assert "approve_migration_authority" in compatibility
