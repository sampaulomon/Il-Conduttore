"""Workflow migration adapters for the existing Il Divino implementation (H27).

The existing ``src/ildivino/`` workflows remain importable and unchanged.  This
module wraps them as harness stage specifications so the execution plane can
address each workflow through a stable adapter contract:

* every supported workflow (``collect``, ``render``, ``signals``, ``annotate``,
  ``build``, ``bench``, ``train``, ``pipeline``, ``ledger``) has a versioned
  specification naming its module, CLI invocation, inputs, outputs, research
  records and expected failure classes;
* an adapter builds the exact command the existing CLI already accepts, and a
  caller-supplied runner executes it (tests use a stub instead of heavy work);
* baseline contracts record the observable behaviour from the H03 baselines so
  that a behavioural change is rejected as a regression unless an attributable
  approval decision exists;
* superseded workflow paths are retired only after every recorded consumer has
  been marked migrated, and the mapping stays inspectable.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from .core import (
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
)

SCHEMA_VERSION = "1.0"

#: Workflows supported by the migration adapter, in pipeline order.
STAGES: tuple[str, ...] = (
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

ADAPTER_NAME = "ildivino-cli"
ADAPTER_VERSION = "1.0.0"

#: Adapter versions whose invocation semantics are supported.  Historical
#: manifests are interpreted through the semantics registered for their
#: exact adapter version; unknown versions and legacy invocation paths fail.
SUPPORTED_ADAPTER_VERSIONS: dict[str, frozenset[str]] = {
    ADAPTER_NAME: frozenset({ADAPTER_VERSION}),
}
SUPPORTED_STAGE_SPEC_VERSIONS = frozenset({SCHEMA_VERSION})
UNSUPPORTED_LEGACY_PATHS: tuple[str, ...] = (
    "python -m ildivino",
    "python -m ildivino.<stage>",
    "ildivino <stage> (without uv run)",
    "src/ildivino/<stage>.py",
)
MIGRATION_AUTHORITY_FIELDS = ("inputs", "outputs", "research_records")
_STAGE_SPEC_FIELDS = frozenset(
    {
        "schema_version",
        "stage",
        "module",
        "command",
        "adapter",
        "summary",
        "inputs",
        "outputs",
        "research_records",
        "failure_classes",
    }
)

#: Observable behaviour contracts per workflow.  The command prefix is always
#: ``uv run ildivino <stage>`` because that is how the repository documents
#: invocation today; adapters append stage arguments without rewriting them.
_WORKFLOW_SPECS: dict[str, dict[str, Any]] = {
    "collect": {
        "summary": "fetch raw artifacts for registered sources",
        "inputs": ("data/sources.yaml",),
        "outputs": ("data/interim/raw_index.jsonl", "data/raw/"),
        "research_records": ("data/sources.yaml", "data/interim/raw_index.jsonl"),
        "failure_classes": ("network_error", "license_gate", "rate_limit"),
    },
    "render": {
        "summary": "screenshot collected HTML records under a trust-boundary policy",
        "inputs": ("data/interim/raw_index.jsonl", "data/raw/"),
        "outputs": ("data/interim/renders.jsonl",),
        "research_records": ("data/interim/renders.jsonl",),
        "failure_classes": ("timeout", "browser_error", "recorded_render_failure"),
    },
    "signals": {
        "summary": "extract design signals from collected HTML records",
        "inputs": ("data/interim/raw_index.jsonl", "data/raw/"),
        "outputs": ("data/interim/signals.jsonl",),
        "research_records": ("data/interim/signals.jsonl",),
        "failure_classes": ("parse_error", "recorded_signal_failure"),
    },
    "annotate": {
        "summary": "score rendered records against the rubric",
        "inputs": ("data/interim/renders.jsonl", "data/interim/signals.jsonl"),
        "outputs": (
            "data/interim/annotations.jsonl",
            "data/interim/annotations_audit.jsonl",
            "data/interim/annotations_audit_report.json",
        ),
        "research_records": (
            "data/interim/annotations.jsonl",
            "data/interim/annotations_audit_report.json",
        ),
        "failure_classes": ("judge_error", "invalid_annotation", "audit_failure"),
    },
    "build": {
        "summary": "assemble a versioned dataset from the interim indexes",
        "inputs": (
            "data/interim/raw_index.jsonl",
            "data/interim/renders.jsonl",
            "data/interim/signals.jsonl",
            "data/interim/annotations.jsonl",
        ),
        "outputs": ("data/processed/", "data/manifests/"),
        "research_records": (
            "data/manifests/",
            "ledger/events.jsonl",
            "docs/schemas/design_sample.json",
        ),
        "failure_classes": ("validation_error", "license_gate"),
    },
    "bench": {
        "summary": "evaluate generated HTML against a design suite",
        "inputs": ("data/processed/", "bench/suites/"),
        "outputs": ("bench/results/",),
        "research_records": ("bench/results/", "bench/preregistration/"),
        "failure_classes": ("suite_error", "evaluation_failure"),
    },
    "train": {
        "summary": "export processed datasets for training platforms",
        "inputs": ("data/processed/",),
        "outputs": ("runs/",),
        "research_records": ("runs/", "docs/experiments/"),
        "failure_classes": ("config_error", "export_failure"),
    },
    "pipeline": {
        "summary": "orchestrate research-complete dataset regeneration",
        "inputs": ("data/sources.yaml", "research/", "docs/rubrics/"),
        "outputs": ("data/processed/", "data/research_pipeline_state.json"),
        "research_records": ("data/research_pipeline_state.json", "ledger/events.jsonl"),
        "failure_classes": ("stage_failure", "state_mismatch"),
    },
    "ledger": {
        "summary": "inspect and verify the append-only research ledger",
        "inputs": ("ledger/events.jsonl",),
        "outputs": ("ledger/datasets.json", "ledger/runs.json"),
        "research_records": ("ledger/events.jsonl",),
        "failure_classes": ("ledger_chain_broken", "projection_mismatch"),
    },
}

_STATUSES = ("supported", "retired")
_CONSUMER_STATUSES = ("pending", "migrated")


def list_stages() -> tuple[str, ...]:
    """Return the supported workflow stage names in pipeline order."""
    return STAGES


def stage_spec(stage: str) -> dict[str, Any]:
    """Return a fresh, validated specification for *stage*."""
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    spec = {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "module": f"ildivino.{stage}",
        "command": ["uv", "run", "ildivino", stage],
        "adapter": {"name": ADAPTER_NAME, "version": ADAPTER_VERSION},
        "summary": _WORKFLOW_SPECS[stage]["summary"],
        "inputs": list(_WORKFLOW_SPECS[stage]["inputs"]),
        "outputs": list(_WORKFLOW_SPECS[stage]["outputs"]),
        "research_records": list(_WORKFLOW_SPECS[stage]["research_records"]),
        "failure_classes": list(_WORKFLOW_SPECS[stage]["failure_classes"]),
    }
    return validate_stage_spec(spec)


def validate_stage_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a stage specification and return a plain JSON-ready copy."""
    if not isinstance(spec, Mapping):
        raise ValidationError("stage spec must be an object")
    version = spec.get("schema_version")
    if version not in SUPPORTED_STAGE_SPEC_VERSIONS:
        raise ValidationError(f"unsupported stage spec schema: {spec.get('schema_version')!r}")
    extra = sorted(set(spec) - _STAGE_SPEC_FIELDS)
    if extra:
        raise ValidationError(f"stage spec contains unsupported fields: {', '.join(extra)}")
    stage = spec.get("stage")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    expected_module = f"ildivino.{stage}"
    if spec.get("module") != expected_module:
        raise ValidationError(f"stage {stage} must wrap {expected_module}")
    command = spec.get("command")
    expected_command = ["uv", "run", "ildivino", stage]
    if list(command or []) != expected_command:
        raise ValidationError(
            f"stage {stage} command must be {expected_command}; "
            "unsupported legacy paths are rejected"
        )
    adapter = spec.get("adapter")
    if not isinstance(adapter, Mapping):
        raise ValidationError("stage spec requires an adapter object")
    adapter_name = check_id(adapter.get("name"), "adapter name")
    adapter_version = _check_version(adapter.get("version"))
    supported_versions = SUPPORTED_ADAPTER_VERSIONS.get(adapter_name)
    if supported_versions is None:
        raise ValidationError(f"unsupported migration adapter path: {adapter_name!r}")
    if adapter_version not in supported_versions:
        raise ValidationError(
            f"unsupported migration adapter version: {adapter_name} {adapter_version}"
        )
    summary = spec.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValidationError("stage spec requires a non-empty summary")
    for field in ("inputs", "outputs", "research_records", "failure_classes"):
        values = spec.get(field)
        if not isinstance(values, (list, tuple)) or not values:
            raise ValidationError(f"stage {stage} requires non-empty {field}")
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValidationError(f"stage {stage} has invalid entries in {field}")
    # Ensure the spec is canonical JSON (no NaN/Inf, JSON-serialisable values).
    canonical_json(dict(spec))
    return {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "module": expected_module,
        "command": expected_command,
        "adapter": {"name": adapter["name"], "version": adapter["version"]},
        "summary": summary,
        "inputs": list(spec["inputs"]),
        "outputs": list(spec["outputs"]),
        "research_records": list(spec["research_records"]),
        "failure_classes": list(spec["failure_classes"]),
    }


def _check_version(version: Any) -> str:
    if not isinstance(version, str):
        raise ValidationError(f"invalid version: {version!r}")
    parts = version.split(".")
    if len(parts) not in (2, 3) or any(not part.isdigit() for part in parts):
        raise ValidationError(f"invalid version: {version!r}")
    return version


def contract_of(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Return the observable behaviour contract used for baseline comparison."""
    validated = validate_stage_spec(spec)
    return {
        "stage": validated["stage"],
        "module": validated["module"],
        "command": validated["command"],
        "inputs": validated["inputs"],
        "outputs": validated["outputs"],
        "research_records": validated["research_records"],
        "failure_classes": validated["failure_classes"],
    }


def validate_adapter_command(command: Sequence[str]) -> list[str]:
    """Validate a migration invocation command and reject legacy paths."""
    if not isinstance(command, (list, tuple)) or not command:
        raise ValidationError("migration adapter command must be a non-empty list")
    normalized = [str(part) for part in command]
    if normalized[:3] != ["uv", "run", "ildivino"]:
        raise ValidationError(f"unsupported legacy migration path: {' '.join(normalized)}")
    if len(normalized) < 4 or normalized[3] not in _WORKFLOW_SPECS:
        raise ValidationError(
            f"unsupported migration adapter stage in command: {' '.join(normalized)}"
        )
    return normalized


def stage_command(stage: str, args: Sequence[str] = ()) -> list[str]:
    """Return the CLI argv for *stage* with optional extra arguments."""
    spec = stage_spec(stage)
    return validate_adapter_command([*spec["command"], *(str(arg) for arg in args)])


def preserved_research_records(stage: str) -> tuple[str, ...]:
    """Return the research records a workflow must preserve across migration."""
    return tuple(stage_spec(stage)["research_records"])


def _stage_records(store: Store, principal: str, stage: str) -> list[dict[str, Any]]:
    records = [
        record
        for record in store.list_records(principal, "workflow_stages")
        if record.get("stage") == stage
    ]
    records.sort(key=lambda record: record.get("version", 0))
    return records


def register_stage(
    store: Store,
    principal: str,
    stage: str,
    *,
    status: str = "supported",
    replacement: str | None = None,
    supersedes: str | None = None,
    spec: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist a versioned stage record for *principal*.

    A supplied *spec* must remain inside the currently supported contract and
    cannot expand the previous stage's authority without a recorded approval.
    """
    check_id(principal, "principal id")
    if spec is None:
        resolved_spec = stage_spec(stage)
    else:
        resolved_spec = validate_stage_spec(spec)
        if resolved_spec["stage"] != stage:
            raise ValidationError(
                f"stage spec stage {resolved_spec['stage']!r} does not match {stage!r}"
            )
    if status not in _STATUSES:
        raise ValidationError(f"invalid stage status: {status!r}")
    if status == "retired" and not replacement:
        raise ValidationError("retired stages require a replacement")
    if replacement is not None:
        check_id(replacement, "replacement")
        if replacement == stage:
            raise ValidationError("a stage cannot replace itself")
    existing = _stage_records(store, principal, stage)
    previous_contract = (
        contract_of(existing[-1]["spec"]) if existing else contract_of(stage_spec(stage))
    )
    next_contract = contract_of(resolved_spec)
    if existing or resolved_spec != stage_spec(stage):
        verify_migration_authority(
            store,
            principal,
            stage,
            previous_contract=previous_contract,
            next_contract=next_contract,
        )
    version = len(existing) + 1
    record = {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "version": version,
        "status": status,
        "replacement": replacement,
        "supersedes": supersedes,
        "spec": resolved_spec,
        "contract_digest": digest_object(next_contract),
    }
    store.put_record(principal, "workflow_stages", f"{stage}.v{version}", record)
    return record


def current_stage(store: Store, principal: str, stage: str) -> dict[str, Any]:
    """Return the latest stage record for *stage*, defaulting to the canonical spec."""
    records = _stage_records(store, principal, stage)
    if not records:
        return {
            "schema_version": SCHEMA_VERSION,
            "stage": stage,
            "version": 0,
            "status": "supported",
            "replacement": None,
            "supersedes": None,
            "spec": stage_spec(stage),
            "contract_digest": digest_object(contract_of(stage_spec(stage))),
        }
    return records[-1]


def register_baseline(
    store: Store,
    principal: str,
    stage: str,
    *,
    baseline_id: str | None = None,
    source: str = "H03",
) -> dict[str, Any]:
    """Record the baseline contract for *stage* from the canonical spec."""
    check_id(principal, "principal id")
    contract = contract_of(stage_spec(stage))
    rid = baseline_id or f"{stage}.v1"
    check_id(rid, "baseline id")
    if not isinstance(source, str) or not source.strip():
        raise ValidationError("baseline source must be a non-empty string")
    record = {
        "schema_version": SCHEMA_VERSION,
        "baseline_id": rid,
        "stage": stage,
        "source": source,
        "contract": contract,
        "contract_digest": digest_object(contract),
    }
    store.put_record(principal, "workflow_baselines", rid, record)
    return record


def _baseline_records(store: Store, principal: str, stage: str) -> list[dict[str, Any]]:
    records = [
        record
        for record in store.list_records(principal, "workflow_baselines")
        if record.get("stage") == stage
    ]
    records.sort(key=lambda record: record.get("baseline_id", ""))
    return records


def approve_regression(
    store: Store,
    principal: str,
    stage: str,
    *,
    baseline_id: str,
    observed_digest: str,
    approved_by: str,
    reason: str,
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Record an attributable approval for an intentional contract deviation."""
    check_id(principal, "principal id")
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise ValidationError("regression approval requires approved_by")
    if not isinstance(reason, str) or not reason.strip():
        raise ValidationError("regression approval requires a reason")
    if not isinstance(observed_digest, str) or not observed_digest.startswith("sha256:"):
        raise ValidationError(f"invalid observed digest: {observed_digest!r}")
    baseline = store.get_record(principal, "workflow_baselines", baseline_id)
    if baseline.get("stage") != stage:
        raise ValidationError(f"baseline {baseline_id} is not for stage {stage}")
    refs = [str(ref) for ref in evidence_refs]
    decision_id = f"regression-{stage}-{observed_digest.split(':', 1)[1][:16]}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision_id,
        "kind": "regression_approval",
        "stage": stage,
        "baseline_id": baseline_id,
        "baseline_digest": baseline["contract_digest"],
        "observed_digest": observed_digest,
        "approved_by": approved_by,
        "reason": reason,
        "evidence_refs": refs,
    }
    store.put_record(principal, "decisions", decision_id, record)
    return record


def _contract_authority(contract: Mapping[str, Any]) -> dict[str, set[str]]:
    if not isinstance(contract, Mapping):
        raise ValidationError("migration contract must be an object")
    authority: dict[str, set[str]] = {}
    for field in MIGRATION_AUTHORITY_FIELDS:
        values = contract.get(field)
        if not isinstance(values, (list, tuple)):
            raise ValidationError(f"migration contract requires a {field} list")
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValidationError(f"migration contract has invalid entries in {field}")
        authority[field] = set(values)
    return authority


def stage_authority(contract: Mapping[str, Any]) -> dict[str, list[str]]:
    """Return the declared authority grant of a migration stage contract."""
    authority = _contract_authority(contract)
    return {field: sorted(authority[field]) for field in MIGRATION_AUTHORITY_FIELDS}


def authority_expansion(
    previous_contract: Mapping[str, Any], next_contract: Mapping[str, Any]
) -> dict[str, list[str]]:
    """Return authority grants added by *next_contract* over *previous_contract*."""
    previous = _contract_authority(previous_contract)
    following = _contract_authority(next_contract)
    expansion: dict[str, list[str]] = {}
    for field in MIGRATION_AUTHORITY_FIELDS:
        added = sorted(following[field] - previous[field])
        if added:
            expansion[field] = added
    return expansion


def approve_migration_authority(
    store: Store,
    principal: str,
    stage: str,
    *,
    previous_contract: Mapping[str, Any],
    next_contract: Mapping[str, Any],
    approved_by: str,
    reason: str,
    evidence_refs: Sequence[str],
) -> dict[str, Any]:
    """Record explicit, attributable approval for an authority expansion."""
    check_id(principal, "principal id")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise ValidationError("authority approval requires approved_by")
    if not isinstance(reason, str) or not reason.strip():
        raise ValidationError("authority approval requires a reason")
    refs = [str(ref) for ref in evidence_refs]
    if not refs or any(not ref.strip() for ref in refs):
        raise ValidationError("authority approval requires evidence_refs")
    expansion = authority_expansion(previous_contract, next_contract)
    if not expansion:
        raise ValidationError("contracts do not expand migration authority")
    previous_digest = digest_object(dict(previous_contract))
    next_digest = digest_object(dict(next_contract))
    decision_id = (
        f"migration-authority-{stage}-"
        f"{previous_digest.split(':', 1)[1][:8]}-"
        f"{next_digest.split(':', 1)[1][:8]}"
    )
    record = {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision_id,
        "kind": "migration_authority_approval",
        "stage": stage,
        "previous_digest": previous_digest,
        "next_digest": next_digest,
        "expansion": expansion,
        "approved_by": approved_by,
        "reason": reason,
        "evidence_refs": refs,
    }
    store.put_record(principal, "decisions", decision_id, record)
    return record


def verify_migration_authority(
    store: Store,
    principal: str,
    stage: str,
    *,
    previous_contract: Mapping[str, Any],
    next_contract: Mapping[str, Any],
) -> dict[str, Any]:
    """Reject implicit authority expansion across a migration boundary."""
    check_id(principal, "principal id")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    expansion = authority_expansion(previous_contract, next_contract)
    if not expansion:
        return {
            "schema_version": SCHEMA_VERSION,
            "ok": True,
            "stage": stage,
            "expanded": False,
            "expansion": {},
        }
    previous_digest = digest_object(dict(previous_contract))
    next_digest = digest_object(dict(next_contract))
    for decision in store.list_records(principal, "decisions"):
        if (
            decision.get("kind") == "migration_authority_approval"
            and decision.get("stage") == stage
            and decision.get("previous_digest") == previous_digest
            and decision.get("next_digest") == next_digest
            and isinstance(decision.get("approved_by"), str)
            and decision["approved_by"].strip()
            and isinstance(decision.get("reason"), str)
            and decision["reason"].strip()
            and decision.get("evidence_refs")
        ):
            return {
                "schema_version": SCHEMA_VERSION,
                "ok": True,
                "stage": stage,
                "expanded": True,
                "expansion": expansion,
                "decision_id": decision["decision_id"],
            }
    raise ValidationError(
        f"migration cannot expand authority implicitly for stage {stage}: {expansion}"
    )


def _changed_keys(baseline: Mapping[str, Any], observed: Mapping[str, Any]) -> list[str]:
    keys = sorted(set(baseline) | set(observed))
    return [key for key in keys if baseline.get(key) != observed.get(key)]


def verify_stage(
    store: Store,
    principal: str,
    stage: str,
    *,
    observed_contract: Mapping[str, Any] | None = None,
    baseline_id: str | None = None,
) -> dict[str, Any]:
    """Compare an observed stage contract against its recorded baseline.

    An unchanged contract passes.  A deviation is an unapproved regression and
    raises :class:`ValidationError` unless a matching approval decision was
    recorded with :func:`approve_regression`.
    """
    check_id(principal, "principal id")
    if baseline_id is not None:
        baseline = store.get_record(principal, "workflow_baselines", baseline_id)
        if baseline.get("stage") != stage:
            raise ValidationError(f"baseline {baseline_id} is not for stage {stage}")
    else:
        baselines = _baseline_records(store, principal, stage)
        if not baselines:
            raise NotFound(f"no workflow baseline for stage {stage}")
        baseline = baselines[-1]
    contract = (
        dict(observed_contract) if observed_contract is not None else contract_of(stage_spec(stage))
    )
    canonical_json(contract)
    observed_digest = digest_object(contract)
    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "baseline_id": baseline["baseline_id"],
        "baseline_digest": baseline["contract_digest"],
        "observed_digest": observed_digest,
        "ok": True,
        "approved": False,
        "changed_fields": [],
    }
    if observed_digest == baseline["contract_digest"]:
        return result
    changed = _changed_keys(baseline["contract"], contract)
    for decision in store.list_records(principal, "decisions"):
        if (
            decision.get("kind") == "regression_approval"
            and decision.get("stage") == stage
            and decision.get("baseline_id") == baseline["baseline_id"]
            and decision.get("observed_digest") == observed_digest
        ):
            result["approved"] = True
            result["decision_id"] = decision["decision_id"]
            result["changed_fields"] = changed
            return result
    raise ValidationError(f"unapproved functional regression for stage {stage}: changed {changed}")


def run_stage(
    store: Store,
    principal: str,
    stage: str,
    *,
    runner: Callable[[list[str]], Any],
    args: Sequence[str] = (),
    runner_name: str = "stub",
) -> dict[str, Any]:
    """Execute *stage* through its adapter using the supplied runner.

    The runner receives the exact CLI argv and returns either an exit code or a
    mapping with ``exit_code`` and optional ``output_digest``.  The run record
    and ledger event preserve the stage, argv and expected research records.
    """
    check_id(principal, "principal id")
    current = current_stage(store, principal, stage)
    if current["status"] == "retired":
        raise ValidationError(f"stage {stage} is retired")
    command = stage_command(stage, args)
    result = runner(command)
    if isinstance(result, Mapping):
        exit_code = result.get("exit_code")
        extra = {key: value for key, value in result.items() if key != "exit_code"}
    else:
        exit_code = result
        extra = {}
    if not isinstance(exit_code, int) or isinstance(exit_code, bool):
        raise ValidationError("runner must return an integer exit code or a mapping")
    canonical_json(extra)
    existing = store.list_records(principal, "workflow_runs")
    sequence = len(existing) + 1
    run_id = f"{stage}.run.{sequence:04d}"
    record = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "stage": stage,
        "command": command,
        "runner": runner_name,
        "exit_code": exit_code,
        "status": "succeeded" if exit_code == 0 else "failed",
        "research_records": stage_spec(stage)["research_records"],
        "extra": extra,
    }
    store.put_record(principal, "workflow_runs", run_id, record)
    store.append_event(
        principal,
        "workflow_stage_run",
        {"run_id": run_id, "stage": stage, "exit_code": exit_code},
        actor=runner_name,
    )
    return record


def _consumer_records(
    store: Store, principal: str, stage: str, consumer: str
) -> list[dict[str, Any]]:
    records = [
        record
        for record in store.list_records(principal, "consumer_migrations")
        if record.get("stage") == stage and record.get("consumer") == consumer
    ]
    records.sort(key=lambda record: record.get("version", 0))
    return records


def record_consumer_migration(
    store: Store,
    principal: str,
    stage: str,
    consumer: str,
    *,
    target: str,
    status: str = "migrated",
    evidence_refs: Sequence[str] = (),
) -> dict[str, Any]:
    """Record whether *consumer* has migrated away from *stage*."""
    check_id(principal, "principal id")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    check_id(consumer, "consumer")
    check_id(target, "migration target")
    if status not in _CONSUMER_STATUSES:
        raise ValidationError(f"invalid consumer migration status: {status!r}")
    existing = _consumer_records(store, principal, stage, consumer)
    version = len(existing) + 1
    record = {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "consumer": consumer,
        "version": version,
        "target": target,
        "status": status,
        "evidence_refs": [str(ref) for ref in evidence_refs],
    }
    rid = f"{stage}.{consumer}.v{version}"
    store.put_record(principal, "consumer_migrations", rid, record)
    return record


def consumer_migration_status(
    store: Store, principal: str, stage: str, consumer: str
) -> dict[str, Any] | None:
    """Return the latest migration record for a consumer, if any."""
    records = _consumer_records(store, principal, stage, consumer)
    return records[-1] if records else None


def retire_stage(
    store: Store,
    principal: str,
    stage: str,
    *,
    replacement: str,
    consumers: Sequence[str],
    retired_by: str,
    reason: str,
) -> dict[str, Any]:
    """Retire *stage* once every listed consumer has recorded migration."""
    check_id(principal, "principal id")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    check_id(replacement, "replacement")
    if replacement == stage:
        raise ValidationError("a stage cannot replace itself")
    if not isinstance(retired_by, str) or not retired_by.strip():
        raise ValidationError("retirement requires retired_by")
    if not isinstance(reason, str) or not reason.strip():
        raise ValidationError("retirement requires a reason")
    if not consumers:
        raise ValidationError("retirement requires the list of consumers")
    current = current_stage(store, principal, stage)
    if current["status"] == "retired":
        raise ValidationError(f"stage {stage} is already retired")
    unmigrated = []
    for consumer in consumers:
        check_id(consumer, "consumer")
        latest = consumer_migration_status(store, principal, stage, consumer)
        if latest is None or latest["status"] != "migrated" or latest["target"] != replacement:
            unmigrated.append(consumer)
    if unmigrated:
        raise ValidationError(
            f"cannot retire {stage}: consumers not migrated to {replacement}: "
            + ", ".join(unmigrated)
        )
    version = len(_stage_records(store, principal, stage)) + 1
    spec = stage_spec(stage)
    record = {
        "schema_version": SCHEMA_VERSION,
        "stage": stage,
        "version": version,
        "status": "retired",
        "replacement": replacement,
        "supersedes": f"{stage}.v{version - 1}" if version > 1 else None,
        "retired_by": retired_by,
        "reason": reason,
        "spec": spec,
        "contract_digest": digest_object(contract_of(spec)),
    }
    store.put_record(principal, "workflow_stages", f"{stage}.v{version}", record)
    store.append_event(
        principal,
        "workflow_stage_retired",
        {"stage": stage, "replacement": replacement},
        actor=retired_by,
    )
    return record


def migration_mapping(store: Store, principal: str) -> list[dict[str, Any]]:
    """Return the documented workflow mapping for *principal*."""
    mapping = []
    for stage in STAGES:
        current = current_stage(store, principal, stage)
        mapping.append(
            {
                "stage": stage,
                "module": current["spec"]["module"],
                "adapter": dict(current["spec"]["adapter"]),
                "status": current["status"],
                "replacement": current["replacement"],
                "version": current["version"],
                "research_records": list(current["spec"]["research_records"]),
                "contract_digest": current["contract_digest"],
            }
        )
    return mapping


def _validate_stage_record(record: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise ValidationError("historical stage manifest must be an object")
    record_version = record.get("schema_version")
    if record_version not in SUPPORTED_STAGE_SPEC_VERSIONS:
        raise ValidationError(f"unsupported historical manifest schema: {record_version!r}")
    spec = record.get("spec")
    validated_spec = validate_stage_spec(spec)
    stage = record.get("stage")
    if validated_spec["stage"] != stage:
        raise ValidationError(
            f"historical manifest stage mismatch: record={stage!r} spec={validated_spec['stage']!r}"
        )
    contract = contract_of(validated_spec)
    digest = digest_object(contract)
    if record.get("contract_digest") != digest:
        raise ValidationError(f"historical manifest contract digest mismatch for stage {stage}")
    version = record.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version <= 0:
        raise ValidationError("historical manifest version must be a positive integer")
    status = record.get("status")
    if status not in _STATUSES:
        raise ValidationError(f"invalid historical manifest status: {status!r}")
    if status == "retired" and not record.get("replacement"):
        raise ValidationError("retired historical manifest requires a replacement")
    return {
        "stage": stage,
        "version": version,
        "status": status,
        "replacement": record.get("replacement"),
        "adapter": dict(validated_spec["adapter"]),
        "module": validated_spec["module"],
        "command": list(validated_spec["command"]),
        "contract_digest": digest,
        "intended_behavior": contract,
    }


def historical_manifests(
    store: Store, principal: str, stage: str | None = None
) -> list[dict[str, Any]]:
    """Return validated historical stage manifests in version order."""
    check_id(principal, "principal id")
    if stage is not None and stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    stages = (stage,) if stage is not None else STAGES
    manifests: list[dict[str, Any]] = []
    for current in stages:
        records = _stage_records(store, principal, current)
        expected_version = 1
        for record in records:
            entry = _validate_stage_record(record)
            if entry["version"] != expected_version:
                raise ValidationError(
                    f"historical manifest version sequence broken for stage {current}"
                )
            expected_version += 1
            manifests.append(entry)
    return manifests


def historical_contract(store: Store, principal: str, stage: str, version: int) -> dict[str, Any]:
    """Return the intended behavior contract recorded for a historical version."""
    check_id(principal, "principal id")
    if stage not in _WORKFLOW_SPECS:
        raise ValidationError(f"unknown workflow stage: {stage!r}")
    if isinstance(version, bool) or not isinstance(version, int) or version <= 0:
        raise ValidationError("historical manifest version must be a positive integer")
    for entry in historical_manifests(store, principal, stage):
        if entry["version"] == version:
            return entry["intended_behavior"]
    raise NotFound(f"historical manifest {stage}.v{version}")


def migration_compatibility_matrix(store: Store, principal: str) -> dict[str, Any]:
    """Return the supported stage/adapter/version matrix for *principal*."""
    check_id(principal, "principal id")
    stages = []
    for stage in STAGES:
        current = current_stage(store, principal, stage)
        spec = validate_stage_spec(current["spec"])
        stages.append(
            {
                "stage": stage,
                "status": current["status"],
                "version": current["version"],
                "module": spec["module"],
                "command": list(spec["command"]),
                "adapter": dict(spec["adapter"]),
                "replacement": current["replacement"],
                "research_records": list(spec["research_records"]),
                "contract_digest": current["contract_digest"],
                "baseline_count": len(_baseline_records(store, principal, stage)),
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "principal": principal,
        "supported_stage_spec_versions": sorted(SUPPORTED_STAGE_SPEC_VERSIONS),
        "supported_adapter_versions": {
            name: sorted(versions) for name, versions in SUPPORTED_ADAPTER_VERSIONS.items()
        },
        "unsupported_legacy_paths": list(UNSUPPORTED_LEGACY_PATHS),
        "stages": stages,
    }


def audit_migration_adapters(store: Store, principal: str) -> dict[str, Any]:
    """Audit adapter compatibility, historical manifests and authority bounds."""
    check_id(principal, "principal id")
    matrix = migration_compatibility_matrix(store, principal)
    manifests = historical_manifests(store, principal)
    for stage in STAGES:
        canonical_contract = contract_of(stage_spec(stage))
        previous = canonical_contract
        for entry in (item for item in manifests if item["stage"] == stage):
            verify_migration_authority(
                store,
                principal,
                stage,
                previous_contract=canonical_contract,
                next_contract=entry["intended_behavior"],
            )
            verify_migration_authority(
                store,
                principal,
                stage,
                previous_contract=previous,
                next_contract=entry["intended_behavior"],
            )
            previous = entry["intended_behavior"]
    return {
        "schema_version": SCHEMA_VERSION,
        "principal": principal,
        "ok": True,
        "matrix": matrix,
        "historical_manifests": {
            "total": len(manifests),
            "verified": len(manifests),
            "items": manifests,
        },
    }
