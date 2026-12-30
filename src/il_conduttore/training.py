"""Training, controlled-experiment, adaptation-decision and vertical-slice contracts.

Implements H22 (#129), H23 (#130), H40 (#163) and the H29 (#136) visual-hierarchy
vertical-slice pipeline.  The module is principal-independent: it uses only the
core :class:`~il_conduttore.core.Store` primitives and generic record kinds.
No real model training or benchmark execution occurs here; deterministic fixture
executors are clearly labelled as simulated.
"""

from __future__ import annotations

import math
import statistics
from typing import Any

from il_conduttore.core import (
    Conflict,
    Store,
    ValidationError,
    check_digest,
    check_id,
    digest_object,
)

SCHEMA_VERSION = "1.0"

# -- H22 adaptation recipes -------------------------------------------------
RECIPE_STRATEGIES = frozenset({"sft", "parameter_efficient", "preference", "distillation"})
PRECISIONS = frozenset({"fp32", "tf32", "fp16", "bf16", "int8"})
CHECKPOINT_COMPONENTS = frozenset(
    {"weights", "optimizer", "scheduler", "rng", "data_order", "trainer_state"}
)
FULL_STATE_COMPONENTS = (
    "weights",
    "optimizer",
    "scheduler",
    "rng",
    "data_order",
    "trainer_state",
)
RESUME_CLAIMS = frozenset({"checkpoint_reload", "weights_only_continuation", "full_state_resume"})

# -- H23 controlled experimentation ----------------------------------------
ADAPTATION_STRATEGIES = RECIPE_STRATEGIES
NON_TRAINING_ALTERNATIVES = frozenset(
    {
        "unmodified",
        "retrieval",
        "structured_context",
        "deterministic_tools",
        "few_shot",
        "task_respecification",
    }
)
INTERVENTIONS = NON_TRAINING_ALTERNATIVES | ADAPTATION_STRATEGIES | {"hybrid"}
EXPERIMENT_STAGES = frozenset({"exploratory", "confirmatory"})
OUTCOMES = frozenset({"beneficial", "detrimental", "inconclusive"})
CONCLUSION_DISPOSITIONS = frozenset({"beneficial", "detrimental", "inconclusive", "negative"})
Z_BY_CONFIDENCE = {
    0.90: 1.6448536269514722,
    0.95: 1.959963984540054,
    0.99: 2.5758293035489004,
}

# -- H40 adaptation decision framework -------------------------------------
CAPABILITY_GAP_ROUTING: dict[str, dict[str, Any]] = {
    "ambiguous_instructions": {
        "first_interventions": ("task_respecification", "structured_context"),
        "adaptation_candidate_when": (
            "A stable, correctly specified requirement remains systematically unmet on "
            "unseen examples."
        ),
    },
    "unfamiliar_convention": {
        "first_interventions": ("few_shot",),
        "adaptation_candidate_when": (
            "Quality plateaus below target, varies excessively with exemplars, or recurring "
            "context costs violate the serving budget."
        ),
    },
    "missing_information": {
        "first_interventions": ("retrieval", "structured_context"),
        "adaptation_candidate_when": (
            "Information is available but repeatedly misused, or a stable supervised mapping "
            "provides an independently measured advantage."
        ),
    },
    "exact_computation": {
        "first_interventions": ("deterministic_tools",),
        "adaptation_candidate_when": (
            "Remaining error is deciding which valid action to take, not executing the check."
        ),
    },
    "missing_input_signal": {
        "first_interventions": ("structured_context", "retrieval"),
        "adaptation_candidate_when": (
            "The needed signal is demonstrably present and the residual error is learnable."
        ),
    },
    "stable_transformation": {
        "first_interventions": ("structured_context", "few_shot"),
        "adaptation_candidate_when": (
            "Representative input-target pairs exist and SFT improves held-out behaviour or "
            "materially reduces lifecycle cost without unacceptable regression."
        ),
    },
    "inconsistent_quality_judgement": {
        "first_interventions": ("structured_context", "few_shot"),
        "adaptation_candidate_when": (
            "Reliable preferences remain unmet by the strongest eligible baseline; compare "
            "preference optimisation against matched SFT continuation."
        ),
    },
    "retrieved_context_misused": {
        "first_interventions": ("retrieval", "structured_context"),
        "adaptation_candidate_when": (
            "A retrieval-conditioned training arm improves over both frozen retrieval and "
            "adaptation without retrieval."
        ),
    },
    "throughput_or_cost": {
        "first_interventions": ("structured_context", "deterministic_tools"),
        "adaptation_candidate_when": (
            "Adaptation meets a preregistered quality-retention margin and reduces measured "
            "total cost under a realistic workload."
        ),
    },
    "unreliable_evaluation": {
        "first_interventions": ("structured_context", "deterministic_tools"),
        "adaptation_candidate_when": (
            "No adaptation spend is justified until repair of data, splits or evaluation makes "
            "the comparison interpretable."
        ),
    },
    "persistent_behavioural_error": {
        "first_interventions": ("few_shot", "retrieval", "structured_context"),
        "adaptation_candidate_when": (
            "A persistent behavioural error survives qualified non-training interventions on "
            "unseen examples."
        ),
    },
}
DECISION_OUTCOMES = frozenset({"adapt", "non_training", "stop", "inconclusive"})
SIGNIFICANT_SPEND_UNITS = 100.0


# -- validation helpers -----------------------------------------------------
def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _mapping(value: Any, what: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not value:
        raise ValidationError(f"{what} must be a non-empty object")
    return value


def _optional_mapping(value: Any, what: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError(f"{what} must be an object")
    return dict(value)


def _mapping_list(value: Any, what: str) -> list[dict[str, Any]]:
    items = _list(value, what)
    return [dict(_mapping(item, what)) for item in items]


def _list(value: Any, what: str, *, allow_empty: bool = False) -> list[Any]:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{what} must be a list")
    items = list(value)
    if not allow_empty and not items:
        raise ValidationError(f"{what} must not be empty")
    return items


def _number(value: Any, what: str, *, positive: bool = False, nonnegative: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValidationError(f"{what} must be a finite number")
    if positive and number <= 0:
        raise ValidationError(f"{what} must be positive")
    if nonnegative and number < 0:
        raise ValidationError(f"{what} must be non-negative")
    return number


def _integer(value: Any, what: str, *, positive: bool = False, nonnegative: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{what} must be an integer")
    if positive and value <= 0:
        raise ValidationError(f"{what} must be positive")
    if nonnegative and value < 0:
        raise ValidationError(f"{what} must be non-negative")
    return value


def _digest(value: Any, what: str) -> str:
    try:
        return check_digest(value)
    except ValidationError as exc:
        raise ValidationError(f"{what}: {exc}") from exc


def _put_once(
    store: Store,
    pid: str,
    kind: str,
    rid: str,
    record: dict[str, Any],
    event_type: str,
    event_data: dict[str, Any],
) -> dict[str, Any]:
    existed = store.has_record(pid, kind, rid)
    stored = store.put_record(pid, kind, rid, record)
    if not existed:
        store.append_event(pid, event_type, event_data)
    return stored


def _recipe_content_digest(recipe: dict[str, Any]) -> str:
    return digest_object({key: value for key, value in recipe.items() if key != "recipe_digest"})


# -- H22: adaptation recipes and checkpoints ---------------------------------
def register_recipe(
    store: Store,
    pid: str,
    recipe_id: str,
    *,
    strategy: str,
    objective: str,
    foundation_revision: str,
    tokenizer_revision: str,
    trainable_targets: list[str],
    masking: Any,
    supervision_accounting: dict[str, Any],
    optimizer: dict[str, Any],
    schedule: dict[str, Any],
    seeds: list[int],
    precision: str,
    effective_data_mix: dict[str, float],
    environment: dict[str, Any],
    held_out_safeguards: dict[str, Any],
    adapter: dict[str, Any] | None = None,
    qualified: bool = True,
    qualification_evidence: list[str] | None = None,
) -> dict[str, Any]:
    """Register an immutable, principal-independent adaptation recipe."""
    check_id(recipe_id, "recipe id")
    if strategy not in RECIPE_STRATEGIES:
        raise ValidationError(f"unsupported recipe strategy: {strategy!r}")
    _text(objective, "objective")
    _text(foundation_revision, "foundation_revision")
    _text(tokenizer_revision, "tokenizer_revision")
    targets = [
        _text(target, "trainable_targets entry")
        for target in _list(trainable_targets, "trainable_targets")
    ]
    if isinstance(masking, str):
        _text(masking, "masking")
    else:
        _mapping(masking, "masking")

    accounting = _mapping(supervision_accounting, "supervision_accounting")
    _integer(
        accounting.get("supervised_tokens"),
        "supervision_accounting.supervised_tokens",
        positive=True,
    )
    _integer(
        accounting.get("supervision_examples"),
        "supervision_accounting.supervision_examples",
        positive=True,
    )
    for source in _list(accounting.get("sources"), "supervision_accounting.sources"):
        _text(source, "supervision source")

    opt = _mapping(optimizer, "optimizer")
    _text(opt.get("name"), "optimizer.name")
    _number(opt.get("learning_rate"), "optimizer.learning_rate", positive=True)
    if "weight_decay" in opt:
        _number(opt["weight_decay"], "optimizer.weight_decay", nonnegative=True)

    sched = _mapping(schedule, "schedule")
    _text(sched.get("name"), "schedule.name")
    total_steps = _integer(sched.get("total_steps"), "schedule.total_steps", positive=True)
    warmup_steps = _integer(sched.get("warmup_steps"), "schedule.warmup_steps", nonnegative=True)
    if warmup_steps > total_steps:
        raise ValidationError("schedule.warmup_steps must not exceed schedule.total_steps")

    seed_list = _list(seeds, "seeds")
    clean_seeds: list[int] = []
    for seed in seed_list:
        clean_seeds.append(_integer(seed, "seed"))
    if len(set(clean_seeds)) != len(clean_seeds):
        raise ValidationError("seeds must be unique")

    if precision not in PRECISIONS:
        raise ValidationError(f"unsupported precision: {precision!r}")

    data_mix = _mapping(effective_data_mix, "effective_data_mix")
    data_mix_total = 0.0
    for dataset_id, weight in data_mix.items():
        _text(dataset_id, "effective_data_mix dataset id")
        data_mix_total += _number(weight, "effective_data_mix weight", positive=True)
    if abs(data_mix_total - 1.0) > 1e-6:
        raise ValidationError("effective_data_mix weights must sum to 1")

    env = _mapping(environment, "environment")
    _text(env.get("python"), "environment.python")
    _text(env.get("hardware"), "environment.hardware")
    _digest(env.get("dependencies_digest"), "environment.dependencies_digest")

    safeguards = _mapping(held_out_safeguards, "held_out_safeguards")
    for split in _list(
        safeguards.get("evaluation_splits"), "held_out_safeguards.evaluation_splits"
    ):
        _text(split, "held-out split")
    if safeguards.get("leakage_checked") is not True:
        raise ValidationError("held_out_safeguards.leakage_checked must be true")

    if strategy == "parameter_efficient":
        adapter_config = _mapping(adapter, "adapter")
        _text(adapter_config.get("kind"), "adapter.kind")
        _integer(adapter_config.get("rank"), "adapter.rank", positive=True)
        for module in _list(adapter_config.get("target_modules"), "adapter.target_modules"):
            _text(module, "adapter target module")
    elif adapter is not None:
        adapter_config = _mapping(adapter, "adapter")
    else:
        adapter_config = None

    if not isinstance(qualified, bool):
        raise ValidationError("qualified must be boolean")
    evidence = qualification_evidence or []
    evidence_list = [
        _text(item, "qualification_evidence entry")
        for item in _list(evidence, "qualification_evidence", allow_empty=not qualified)
    ]
    if qualified and not evidence_list:
        raise ValidationError("qualified recipes require qualification_evidence")

    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "recipe_id": recipe_id,
        "strategy": strategy,
        "objective": objective,
        "foundation_revision": foundation_revision,
        "tokenizer_revision": tokenizer_revision,
        "trainable_targets": targets,
        "masking": masking,
        "supervision_accounting": dict(accounting),
        "optimizer": dict(opt),
        "schedule": dict(sched),
        "seeds": clean_seeds,
        "precision": precision,
        "effective_data_mix": dict(data_mix),
        "environment": dict(env),
        "held_out_safeguards": dict(safeguards),
        "adapter": dict(adapter_config) if adapter_config is not None else None,
        "qualified": qualified,
        "qualification_evidence": evidence_list,
    }
    record["recipe_digest"] = digest_object(record)
    return _put_once(
        store,
        pid,
        "recipes",
        recipe_id,
        record,
        "recipe_registered",
        {
            "recipe_id": recipe_id,
            "strategy": strategy,
            "qualified": qualified,
            "recipe_digest": record["recipe_digest"],
        },
    )


def register_checkpoint(
    store: Store,
    pid: str,
    checkpoint_id: str,
    *,
    recipe_id: str,
    step: int,
    state_components: list[str],
    state_digest: str,
    foundation_revision: str | None = None,
    parent_checkpoint_id: str | None = None,
    precision: str | None = None,
    tokenizer_revision: str | None = None,
    simulated: bool = False,
) -> dict[str, Any]:
    """Register a checkpoint with explicit ancestry and compatibility metadata."""
    check_id(checkpoint_id, "checkpoint id")
    check_id(recipe_id, "recipe id")
    recipe = store.get_record(pid, "recipes", recipe_id)
    if not recipe.get("qualified"):
        raise ValidationError("recipe must be qualified before checkpoint registration")
    recipe_digest = _recipe_content_digest(recipe)
    if recipe.get("recipe_digest") != recipe_digest:
        raise ValidationError("recipe digest mismatch")

    components = [
        _text(item, "state component") for item in _list(state_components, "state_components")
    ]
    if len(set(components)) != len(components):
        raise ValidationError("state_components must be unique")
    if not set(components) <= CHECKPOINT_COMPONENTS:
        raise ValidationError("unknown checkpoint state component")
    if "weights" not in components:
        raise ValidationError("checkpoint must include weights")

    digest = _digest(state_digest, "state_digest")
    _integer(step, "step", nonnegative=True)
    precision_value = precision or recipe["precision"]
    if precision_value != recipe["precision"]:
        raise ValidationError("checkpoint precision does not match recipe")
    tokenizer_value = tokenizer_revision or recipe["tokenizer_revision"]
    if tokenizer_value != recipe["tokenizer_revision"]:
        raise ValidationError("checkpoint tokenizer does not match recipe")

    if parent_checkpoint_id is not None:
        check_id(parent_checkpoint_id, "parent checkpoint id")
        parent = store.get_record(pid, "checkpoints", parent_checkpoint_id)
        if parent["recipe_id"] != recipe_id or parent["recipe_digest"] != recipe_digest:
            raise ValidationError("parent checkpoint belongs to a different recipe")
        if foundation_revision is not None and foundation_revision != parent["foundation_revision"]:
            raise ValidationError("parent checkpoint foundation revision mismatch")
        foundation = parent["foundation_revision"]
        if step <= parent["step"]:
            raise ValidationError("checkpoint step must advance parent step")
        parent_state_digest = parent["state_digest"]
    else:
        if foundation_revision is None:
            raise ValidationError("foundation_revision is required for a root checkpoint")
        if foundation_revision != recipe["foundation_revision"]:
            raise ValidationError("foundation_revision does not match recipe")
        foundation = foundation_revision
        parent_state_digest = None

    if not isinstance(simulated, bool):
        raise ValidationError("simulated must be boolean")

    record = {
        "schema_version": SCHEMA_VERSION,
        "checkpoint_id": checkpoint_id,
        "recipe_id": recipe_id,
        "recipe_digest": recipe_digest,
        "foundation_revision": foundation,
        "parent_checkpoint_id": parent_checkpoint_id,
        "parent_state_digest": parent_state_digest,
        "step": step,
        "state_components": components,
        "state_digest": digest,
        "precision": precision_value,
        "tokenizer_revision": tokenizer_value,
        "simulated": simulated,
    }
    return _put_once(
        store,
        pid,
        "checkpoints",
        checkpoint_id,
        record,
        "checkpoint_registered",
        {
            "checkpoint_id": checkpoint_id,
            "recipe_id": recipe_id,
            "step": step,
            "state_digest": digest,
            "simulated": simulated,
        },
    )


def checkpoint_ancestry(store: Store, pid: str, checkpoint_id: str) -> list[dict[str, Any]]:
    """Return the verified checkpoint chain from root checkpoint to ``checkpoint_id``."""
    check_id(checkpoint_id, "checkpoint id")
    chain: list[dict[str, Any]] = []
    seen: set[str] = set()
    current: str | None = checkpoint_id
    while current is not None:
        if current in seen:
            raise ValidationError("checkpoint ancestry contains a cycle")
        seen.add(current)
        record = store.get_record(pid, "checkpoints", current)
        chain.append(record)
        current = record.get("parent_checkpoint_id")
    chain.reverse()
    for child, parent in zip(chain[1:], chain[:-1], strict=True):
        if child["parent_checkpoint_id"] != parent["checkpoint_id"]:
            raise ValidationError("checkpoint ancestry link mismatch")
        if child["recipe_id"] != parent["recipe_id"]:
            raise ValidationError("checkpoint ancestry recipe mismatch")
        if child["recipe_digest"] != parent["recipe_digest"]:
            raise ValidationError("checkpoint ancestry recipe digest mismatch")
        if child["foundation_revision"] != parent["foundation_revision"]:
            raise ValidationError("checkpoint ancestry foundation mismatch")
        if child["step"] <= parent["step"]:
            raise ValidationError("checkpoint ancestry step does not advance")
        if child.get("parent_state_digest") != parent["state_digest"]:
            raise ValidationError("checkpoint ancestry digest chain broken")
    return chain


def register_deployment(
    store: Store,
    pid: str,
    release_id: str,
    *,
    checkpoint_id: str,
    target: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a deployment release tied to a verified checkpoint ancestry."""
    check_id(release_id, "release id")
    check_id(checkpoint_id, "checkpoint id")
    _text(target, "target")
    meta = _optional_mapping(metadata, "metadata")
    chain = checkpoint_ancestry(store, pid, checkpoint_id)
    foundation = chain[0]["foundation_revision"]
    for record in chain:
        if record["foundation_revision"] != foundation:
            raise ValidationError("checkpoint chain foundation revision mismatch")
    record = {
        "schema_version": SCHEMA_VERSION,
        "release_id": release_id,
        "record_type": "deployment",
        "checkpoint_id": checkpoint_id,
        "foundation_revision": foundation,
        "checkpoint_ancestry": [item["checkpoint_id"] for item in chain],
        "target": target,
        "metadata": dict(meta),
    }
    return _put_once(
        store,
        pid,
        "releases",
        release_id,
        record,
        "deployment_registered",
        {
            "release_id": release_id,
            "checkpoint_id": checkpoint_id,
            "foundation_revision": foundation,
        },
    )


def deployment_ancestry(store: Store, pid: str, release_id: str) -> dict[str, Any]:
    """Verify and return the foundation-to-deployment ancestry of a release."""
    check_id(release_id, "release id")
    release = store.get_record(pid, "releases", release_id)
    if release.get("record_type") != "deployment":
        raise ValidationError("release is not a deployment record")
    chain = checkpoint_ancestry(store, pid, release["checkpoint_id"])
    ids = [item["checkpoint_id"] for item in chain]
    if ids != release["checkpoint_ancestry"]:
        raise ValidationError("deployment checkpoint ancestry does not match release record")
    return {
        "release": release,
        "foundation_revision": release["foundation_revision"],
        "checkpoint_ids": ids,
        "checkpoints": chain,
    }


def _valid_data_order(data_order: Any, recipe: dict[str, Any]) -> bool:
    if not isinstance(data_order, dict):
        return False
    seed = data_order.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed not in recipe["seeds"]:
        return False
    index = data_order.get("next_sample_index")
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        return False
    datasets = data_order.get("dataset_ids")
    if not isinstance(datasets, list) or not datasets:
        return False
    return all(
        isinstance(dataset, str) and dataset in recipe["effective_data_mix"] for dataset in datasets
    )


def verify_resume(
    store: Store,
    pid: str,
    resume_id: str,
    *,
    claim: str,
    checkpoint_id: str,
    recipe_id: str,
    evidence: dict[str, Any],
) -> dict[str, Any]:
    """Verify recovery compatibility for reload, weights-only or full-state resume."""
    check_id(resume_id, "resume id")
    check_id(checkpoint_id, "checkpoint id")
    check_id(recipe_id, "recipe id")
    if claim not in RESUME_CLAIMS:
        raise ValidationError(f"unsupported resume claim: {claim!r}")
    ev = _mapping(evidence, "evidence")
    recipe = store.get_record(pid, "recipes", recipe_id)
    if not recipe.get("qualified"):
        raise ValidationError("resume requires a qualified recipe")
    checkpoint = store.get_record(pid, "checkpoints", checkpoint_id)
    if checkpoint["recipe_id"] != recipe_id:
        raise ValidationError("checkpoint belongs to a different recipe")
    if checkpoint["recipe_digest"] != _recipe_content_digest(recipe):
        raise ValidationError("checkpoint recipe digest mismatch")
    chain = checkpoint_ancestry(store, pid, checkpoint_id)
    if chain[0]["foundation_revision"] != recipe["foundation_revision"]:
        raise ValidationError("checkpoint chain foundation mismatch")

    checks: dict[str, bool] = {
        "foundation_revision_match": checkpoint["foundation_revision"]
        == recipe["foundation_revision"],
        "tokenizer_revision_match": checkpoint["tokenizer_revision"]
        == recipe["tokenizer_revision"],
        "precision_match": checkpoint["precision"] == recipe["precision"],
        "checkpoint_digest_match": ev.get("checkpoint_digest") == checkpoint["state_digest"],
        "environment_match": ev.get("environment_digest") == digest_object(recipe["environment"]),
        "effective_supervision_match": ev.get("effective_supervision")
        == recipe["supervision_accounting"],
    }
    if claim == "checkpoint_reload":
        checks["reload_verified"] = ev.get("reload_verified") is True
    elif claim == "weights_only_continuation":
        checks["data_order_evidence"] = _valid_data_order(ev.get("data_order"), recipe)
        state = ev.get("training_state")
        checks["training_state_evidence"] = (
            isinstance(state, dict)
            and state.get("resumed_step") == checkpoint["step"]
            and state.get("optimizer_state_restored") is False
            and state.get("scheduler_state_restored") is False
            and state.get("rng_state_restored") is False
        )
    else:
        checks["full_state_components"] = set(FULL_STATE_COMPONENTS) <= set(
            checkpoint["state_components"]
        )
        checks["restored_state_digest_match"] = (
            ev.get("restored_state_digest") == checkpoint["state_digest"]
        )
        checks["data_order_evidence"] = _valid_data_order(ev.get("data_order"), recipe)
        state = ev.get("training_state")
        checks["training_state_evidence"] = (
            isinstance(state, dict)
            and state.get("resumed_step") == checkpoint["step"]
            and state.get("optimizer_state_restored") is True
            and state.get("scheduler_state_restored") is True
            and state.get("rng_state_restored") is True
        )

    failed = sorted(name for name, ok in checks.items() if not ok)
    if failed:
        raise ValidationError("resume compatibility failed: " + ", ".join(failed))
    record = {
        "schema_version": SCHEMA_VERSION,
        "resume_id": resume_id,
        "claim": claim,
        "checkpoint_id": checkpoint_id,
        "recipe_id": recipe_id,
        "verified": True,
        "compatibility_checks": checks,
    }
    return _put_once(
        store,
        pid,
        "resumes",
        resume_id,
        record,
        "resume_verified",
        {"resume_id": resume_id, "claim": claim, "checkpoint_id": checkpoint_id},
    )


def simulated_resume_evidence(
    store: Store,
    pid: str,
    checkpoint_id: str,
    *,
    claim: str,
    seed: int,
) -> dict[str, Any]:
    """Build deterministic evidence for a simulated recipe checkpoint."""
    checkpoint = store.get_record(pid, "checkpoints", checkpoint_id)
    recipe = store.get_record(pid, "recipes", checkpoint["recipe_id"])
    evidence: dict[str, Any] = {
        "checkpoint_digest": checkpoint["state_digest"],
        "environment_digest": digest_object(recipe["environment"]),
        "effective_supervision": recipe["supervision_accounting"],
    }
    if claim == "checkpoint_reload":
        evidence["reload_verified"] = True
    elif claim == "weights_only_continuation":
        evidence["data_order"] = {
            "seed": seed,
            "next_sample_index": 0,
            "dataset_ids": sorted(recipe["effective_data_mix"]),
        }
        evidence["training_state"] = {
            "resumed_step": checkpoint["step"],
            "optimizer_state_restored": False,
            "scheduler_state_restored": False,
            "rng_state_restored": False,
        }
    elif claim == "full_state_resume":
        evidence["restored_state_digest"] = checkpoint["state_digest"]
        evidence["data_order"] = {
            "seed": seed,
            "next_sample_index": 0,
            "dataset_ids": sorted(recipe["effective_data_mix"]),
        }
        evidence["training_state"] = {
            "resumed_step": checkpoint["step"],
            "optimizer_state_restored": True,
            "scheduler_state_restored": True,
            "rng_state_restored": True,
        }
    return evidence


def simulate_training_run(
    store: Store,
    pid: str,
    run_id: str,
    *,
    recipe_id: str,
    seed: int,
    steps: int,
    parent_checkpoint_id: str | None = None,
) -> dict[str, Any]:
    """Deterministic fixture executor for recipe reproduction and continuation."""
    check_id(run_id, "run id")
    check_id(recipe_id, "recipe id")
    recipe = store.get_record(pid, "recipes", recipe_id)
    if not recipe.get("qualified"):
        raise ValidationError("cannot execute an unqualified recipe")
    _integer(seed, "seed")
    if seed not in recipe["seeds"]:
        raise ValidationError("seed is not registered in the recipe")
    _integer(steps, "steps", positive=True)

    if parent_checkpoint_id is not None:
        check_id(parent_checkpoint_id, "parent checkpoint id")
        parent = store.get_record(pid, "checkpoints", parent_checkpoint_id)
        if parent["recipe_id"] != recipe_id:
            raise ValidationError("parent checkpoint belongs to a different recipe")
        base_step = parent["step"]
        parent_digest = parent["state_digest"]
        foundation: str | None = None
    else:
        base_step = 0
        parent_digest = None
        foundation = recipe["foundation_revision"]

    step = base_step + steps
    state_digest = digest_object(
        {
            "recipe_digest": _recipe_content_digest(recipe),
            "seed": seed,
            "steps": steps,
            "step": step,
            "parent_state_digest": parent_digest,
            "effective_data_mix": recipe["effective_data_mix"],
            "precision": recipe["precision"],
        }
    )
    checkpoint_id = f"{run_id}.ckpt"
    checkpoint = register_checkpoint(
        store,
        pid,
        checkpoint_id,
        recipe_id=recipe_id,
        step=step,
        state_components=list(FULL_STATE_COMPONENTS),
        state_digest=state_digest,
        foundation_revision=foundation,
        parent_checkpoint_id=parent_checkpoint_id,
        precision=recipe["precision"],
        tokenizer_revision=recipe["tokenizer_revision"],
        simulated=True,
    )
    run_record = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "recipe_id": recipe_id,
        "recipe_digest": _recipe_content_digest(recipe),
        "seed": seed,
        "steps": steps,
        "step": step,
        "parent_checkpoint_id": parent_checkpoint_id,
        "checkpoint_id": checkpoint_id,
        "state_digest": state_digest,
        "status": "completed",
        "simulated": True,
        "executor": "deterministic_fixture",
    }
    stored_run = _put_once(
        store,
        pid,
        "runs",
        run_id,
        run_record,
        "simulated_run_recorded",
        {"run_id": run_id, "checkpoint_id": checkpoint_id, "simulated": True},
    )
    return {"run": stored_run, "checkpoint": checkpoint, "simulated": True}


# -- H23: controlled experimentation ----------------------------------------
def _validate_arm(arm: Any, *, label: str) -> dict[str, Any]:
    data = _mapping(arm, label)
    check_id(data.get("arm_id"), f"{label} arm_id")
    if data.get("intervention") not in INTERVENTIONS:
        raise ValidationError(f"{label} has unsupported intervention: {data.get('intervention')!r}")
    _text(data.get("description"), f"{label} description")
    _number(data.get("budget_units"), f"{label} budget_units", positive=True)
    changed = data.get("changed_variables", [])
    changed_list = _list(changed, f"{label} changed_variables", allow_empty=True)
    for variable in changed_list:
        _text(variable, f"{label} changed variable")
    normalized = dict(data)
    normalized["changed_variables"] = changed_list
    return normalized


def register_experiment(
    store: Store,
    pid: str,
    experiment_id: str,
    *,
    stage: str,
    decision_question: str,
    baseline: dict[str, Any],
    variants: list[dict[str, Any]],
    declared_variables: list[str],
    controls: dict[str, Any],
    budget: dict[str, Any],
    evaluation: dict[str, Any],
    primary_metric: str,
    min_effect: float,
    seeds: list[int],
    stopping_rule: Any,
    escalation_rule: Any,
    eligible_alternatives: list[str],
    selection_history: list[Any],
    final_confirmation_procedure: str | None = None,
) -> dict[str, Any]:
    """Register a controlled comparison with declared variables, controls and budget."""
    check_id(experiment_id, "experiment id")
    if stage not in EXPERIMENT_STAGES:
        raise ValidationError(f"unsupported experiment stage: {stage!r}")
    _text(decision_question, "decision_question")
    base = _validate_arm(baseline, label="baseline")
    if base["changed_variables"]:
        raise ValidationError("baseline must not declare changed_variables")
    variant_list = _list(variants, "variants")
    normalized_variants: list[dict[str, Any]] = []
    for index, variant in enumerate(variant_list):
        item = _validate_arm(variant, label=f"variant[{index}]")
        if not item["changed_variables"]:
            raise ValidationError("variants must declare changed_variables")
        normalized_variants.append(item)

    arm_ids = [base["arm_id"]] + [item["arm_id"] for item in normalized_variants]
    if len(set(arm_ids)) != len(arm_ids):
        raise ValidationError("arm ids must be unique")

    declared = [
        _text(item, "declared variable") for item in _list(declared_variables, "declared_variables")
    ]
    if len(set(declared)) != len(declared):
        raise ValidationError("declared_variables must be unique")
    for variant in normalized_variants:
        if not set(variant["changed_variables"]) <= set(declared):
            raise ValidationError("variant changes an undeclared variable")
    _mapping(controls, "controls")

    budget_data = _mapping(budget, "budget")
    max_trials = _integer(budget_data.get("max_trials"), "budget.max_trials", positive=True)
    if budget_data.get("equal_arm_budgets") is True:
        units = {item["arm_id"]: item["budget_units"] for item in [base, *normalized_variants]}
        if len(set(units.values())) != 1:
            raise ValidationError("equal_arm_budgets requires identical arm budget_units")

    evaluation_data = _mapping(evaluation, "evaluation")
    _text(evaluation_data.get("metric"), "evaluation.metric")
    if evaluation_data["metric"] != primary_metric:
        raise ValidationError("primary_metric must match evaluation.metric")
    _text(primary_metric, "primary_metric")
    units = [
        _text(unit, "evaluation unit")
        for unit in _list(evaluation_data.get("evaluation_units"), "evaluation.evaluation_units")
    ]
    if len(set(units)) != len(units):
        raise ValidationError("evaluation_units must be unique")
    _text(evaluation_data.get("split"), "evaluation.split")
    if "protected_behaviors" in evaluation_data:
        protected = _list(
            evaluation_data["protected_behaviors"],
            "evaluation.protected_behaviors",
            allow_empty=True,
        )
        for item in protected:
            _text(item, "protected behavior")
    _number(min_effect, "min_effect", positive=True)
    seed_list = [_integer(seed, "seed") for seed in _list(seeds, "seeds")]
    if len(set(seed_list)) != len(seed_list):
        raise ValidationError("seeds must be unique")
    if isinstance(stopping_rule, str):
        _text(stopping_rule, "stopping_rule")
    else:
        _mapping(stopping_rule, "stopping_rule")
    if isinstance(escalation_rule, str):
        _text(escalation_rule, "escalation_rule")
    else:
        _mapping(escalation_rule, "escalation_rule")
    eligible = [
        _text(item, "eligible alternative")
        for item in _list(eligible_alternatives, "eligible_alternatives")
    ]
    if not set(eligible) <= INTERVENTIONS:
        raise ValidationError("eligible_alternatives must be known interventions")
    for arm in [base, *normalized_variants]:
        if arm["intervention"] not in eligible:
            raise ValidationError("arm intervention must be listed in eligible_alternatives")
    history = _list(selection_history, "selection_history", allow_empty=True)
    if stage == "confirmatory":
        _text(final_confirmation_procedure, "final_confirmation_procedure")
        primary_comparison = evaluation_data.get("primary_comparison")
        if primary_comparison not in [item["arm_id"] for item in normalized_variants]:
            raise ValidationError(
                "confirmatory evaluation requires a registered primary_comparison variant"
            )
    elif final_confirmation_procedure is not None:
        _text(final_confirmation_procedure, "final_confirmation_procedure")

    record = {
        "schema_version": SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "stage": stage,
        "decision_question": decision_question,
        "baseline": base,
        "variants": normalized_variants,
        "declared_variables": declared,
        "controls": dict(controls),
        "budget": dict(budget_data),
        "evaluation": dict(evaluation_data),
        "primary_metric": primary_metric,
        "min_effect": float(min_effect),
        "seeds": seed_list,
        "stopping_rule": stopping_rule,
        "escalation_rule": escalation_rule,
        "eligible_alternatives": eligible,
        "selection_history": history,
        "final_confirmation_procedure": final_confirmation_procedure,
        "max_trials": max_trials,
        "locked": stage == "confirmatory",
    }
    stored = _put_once(
        store,
        pid,
        "experiments",
        experiment_id,
        record,
        "experiment_registered",
        {"experiment_id": experiment_id, "stage": stage, "primary_metric": primary_metric},
    )
    if stage == "confirmatory":
        lock_experiment(store, pid, experiment_id)
    return stored


def lock_experiment(store: Store, pid: str, experiment_id: str) -> dict[str, Any]:
    """Lock an experiment's registered arms and analysis plan for confirmation."""
    check_id(experiment_id, "experiment id")
    experiment = store.get_record(pid, "experiments", experiment_id)
    experiment_digest = digest_object(experiment)
    if store.has_record(pid, "experiment_locks", experiment_id):
        existing = store.get_record(pid, "experiment_locks", experiment_id)
        if existing.get("experiment_digest") != experiment_digest:
            raise Conflict("experiment changed after lock")
        return existing
    record = {
        "schema_version": SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "experiment_digest": experiment_digest,
        "stage": experiment["stage"],
        "locked": True,
    }
    store.put_record(pid, "experiment_locks", experiment_id, record)
    store.append_event(
        pid,
        "experiment_locked",
        {"experiment_id": experiment_id, "experiment_digest": experiment_digest},
    )
    return record


def register_ablation(
    store: Store,
    pid: str,
    study_id: str,
    *,
    experiment_id: str,
    variable: str,
    kind: str = "ablation",
    variant_ids: list[str] | None = None,
    expected_direction: str | None = None,
) -> dict[str, Any]:
    """Register an ablation or sensitivity study over a declared experiment variable."""
    check_id(study_id, "study id")
    check_id(experiment_id, "experiment id")
    if kind not in {"ablation", "sensitivity"}:
        raise ValidationError(f"unsupported study kind: {kind!r}")
    experiment = store.get_record(pid, "experiments", experiment_id)
    _text(variable, "variable")
    if variable not in experiment["declared_variables"]:
        raise ValidationError("study variable is not declared in the experiment")
    available = [item["arm_id"] for item in experiment["variants"]]
    selected = _list(variant_ids if variant_ids is not None else available, "variant_ids")
    for item in selected:
        if item not in available:
            raise ValidationError(f"unknown variant id: {item!r}")
    if expected_direction is not None:
        _text(expected_direction, "expected_direction")
    record = {
        "schema_version": SCHEMA_VERSION,
        "study_id": study_id,
        "study_kind": kind,
        "experiment_id": experiment_id,
        "variable": variable,
        "variant_ids": selected,
        "expected_direction": expected_direction,
    }
    return _put_once(
        store,
        pid,
        "studies",
        study_id,
        record,
        "study_registered",
        {"study_id": study_id, "study_kind": kind, "variable": variable},
    )


def record_trial(
    store: Store,
    pid: str,
    trial_id: str,
    *,
    experiment_id: str,
    arm_id: str,
    seed: int,
    evaluation_unit: str,
    score: float,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record one deterministic trial on an independent evaluation unit."""
    check_id(trial_id, "trial id")
    check_id(experiment_id, "experiment id")
    check_id(arm_id, "arm id")
    experiment = store.get_record(pid, "experiments", experiment_id)
    arms = [experiment["baseline"], *experiment["variants"]]
    arm = next((item for item in arms if item["arm_id"] == arm_id), None)
    if arm is None:
        raise ValidationError(f"unknown arm id: {arm_id!r}")
    _integer(seed, "seed")
    if seed not in experiment["seeds"]:
        raise ValidationError("seed is not registered in the experiment")
    _text(evaluation_unit, "evaluation_unit")
    if evaluation_unit not in experiment["evaluation"]["evaluation_units"]:
        raise ValidationError("evaluation unit is not registered in the experiment")
    _number(score, "score")
    meta = _optional_mapping(metadata, "metadata")

    record = {
        "schema_version": SCHEMA_VERSION,
        "trial_id": trial_id,
        "experiment_id": experiment_id,
        "arm_id": arm_id,
        "intervention": arm["intervention"],
        "seed": seed,
        "evaluation_unit": evaluation_unit,
        "score": float(score),
        "metadata": meta,
    }
    if store.has_record(pid, "trials", trial_id):
        existing = store.get_record(pid, "trials", trial_id)
        if existing != record:
            raise Conflict(f"immutable record trials/{trial_id} already exists")
        return existing

    existing_trials = [
        item
        for item in store.list_records(pid, "trials")
        if item.get("experiment_id") == experiment_id
    ]
    for item in existing_trials:
        if (
            item.get("arm_id") == arm_id
            and item.get("seed") == seed
            and item.get("evaluation_unit") == evaluation_unit
        ):
            raise Conflict("duplicate trial for arm, seed and evaluation unit")
    if len(existing_trials) >= experiment["max_trials"]:
        raise ValidationError("experiment trial budget is exhausted")
    store.put_record(pid, "trials", trial_id, record)
    store.append_event(
        pid,
        "trial_recorded",
        {"trial_id": trial_id, "experiment_id": experiment_id, "arm_id": arm_id},
    )
    return record


def classify_paired_outcome(
    differences: list[float],
    *,
    min_effect: float,
    confidence: float = 0.95,
) -> dict[str, Any]:
    """Deterministically classify paired differences as beneficial/detrimental/inconclusive."""
    if isinstance(differences, (str, bytes)) or not isinstance(differences, (list, tuple)):
        raise ValidationError("differences must be a list of numbers")
    clean = [_number(item, "difference") for item in differences]
    effect = _number(min_effect, "min_effect", nonnegative=True)
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise ValidationError("confidence must be a number")
    if float(confidence) not in Z_BY_CONFIDENCE:
        raise ValidationError("confidence must be one of 0.90, 0.95, 0.99")
    z_value = Z_BY_CONFIDENCE[float(confidence)]
    n = len(clean)
    result: dict[str, Any] = {
        "method": "paired_normal_approx",
        "n": n,
        "min_effect": effect,
        "confidence": float(confidence),
        "mean_difference": None,
        "uncertainty_interval": None,
        "standard_error": None,
    }
    if n == 0:
        result["outcome"] = "inconclusive"
        return result
    mean = sum(clean) / n
    result["mean_difference"] = mean
    if n < 2:
        result["outcome"] = "inconclusive"
        return result
    stdev = statistics.stdev(clean)
    standard_error = stdev / math.sqrt(n)
    lower = mean - z_value * standard_error
    upper = mean + z_value * standard_error
    result["standard_error"] = standard_error
    result["uncertainty_interval"] = [lower, upper]
    if lower > effect:
        result["outcome"] = "beneficial"
    elif upper < -effect:
        result["outcome"] = "detrimental"
    else:
        result["outcome"] = "inconclusive"
    return result


def evaluate_experiment(
    store: Store,
    pid: str,
    evaluation_id: str,
    *,
    experiment_id: str,
    variant_id: str,
    confidence: float = 0.95,
    protected_behavior_results: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a variant against the experiment baseline and store the conclusion."""
    check_id(evaluation_id, "evaluation id")
    check_id(experiment_id, "experiment id")
    check_id(variant_id, "variant id")
    experiment = store.get_record(pid, "experiments", experiment_id)
    if experiment["stage"] == "confirmatory":
        if not store.has_record(pid, "experiment_locks", experiment_id):
            raise ValidationError("confirmatory experiment is not locked")
        lock = store.get_record(pid, "experiment_locks", experiment_id)
        if lock.get("experiment_digest") != digest_object(experiment):
            raise ValidationError("confirmatory experiment lock digest mismatch")
    variant_ids = [item["arm_id"] for item in experiment["variants"]]
    if variant_id not in variant_ids:
        raise ValidationError(f"unknown variant id: {variant_id!r}")

    trials = [
        item
        for item in store.list_records(pid, "trials")
        if item.get("experiment_id") == experiment_id
    ]
    baseline_scores: dict[tuple[int, str], float] = {}
    variant_scores: dict[tuple[int, str], float] = {}
    baseline_arm_id = experiment["baseline"]["arm_id"]
    for item in trials:
        key = (item["seed"], item["evaluation_unit"])
        if item["arm_id"] == baseline_arm_id:
            baseline_scores[key] = item["score"]
        elif item["arm_id"] == variant_id:
            variant_scores[key] = item["score"]

    paired_keys = sorted(set(baseline_scores) & set(variant_scores))
    differences = [variant_scores[key] - baseline_scores[key] for key in paired_keys]
    scored = classify_paired_outcome(
        differences,
        min_effect=experiment["min_effect"],
        confidence=confidence,
    )
    outcome = scored["outcome"]

    protected = list(experiment["evaluation"].get("protected_behaviors", []))
    protected_retained = True
    normalized_protected: dict[str, bool] = {}
    if protected:
        if not isinstance(protected_behavior_results, dict):
            raise ValidationError("protected behavior results are required")
        for behavior in protected:
            if behavior not in protected_behavior_results:
                raise ValidationError(f"missing protected behavior result: {behavior!r}")
            raw = protected_behavior_results[behavior]
            if isinstance(raw, bool):
                retained = raw
            elif isinstance(raw, dict) and isinstance(raw.get("retained"), bool):
                retained = raw["retained"]
            else:
                raise ValidationError("protected behavior result must declare retained boolean")
            normalized_protected[behavior] = retained
            if not retained:
                protected_retained = False
        if not protected_retained:
            outcome = "detrimental"

    meta = _optional_mapping(metadata, "metadata")
    record = {
        "schema_version": SCHEMA_VERSION,
        "evaluation_id": evaluation_id,
        "experiment_id": experiment_id,
        "stage": experiment["stage"],
        "baseline_arm_id": baseline_arm_id,
        "variant_id": variant_id,
        "primary_metric": experiment["primary_metric"],
        "outcome": outcome,
        "conclusion": outcome,
        "metric_outcome": scored["outcome"],
        "mean_difference": scored["mean_difference"],
        "uncertainty": {
            "confidence": float(confidence),
            "interval": scored["uncertainty_interval"],
            "standard_error": scored["standard_error"],
            "method": scored["method"],
        },
        "paired_units": scored["n"],
        "seeds": sorted({key[0] for key in paired_keys}),
        "min_effect": float(experiment["min_effect"]),
        "protected_behavior_retained": protected_retained,
        "protected_behavior_results": normalized_protected,
        "metadata": meta,
    }
    return _put_once(
        store,
        pid,
        "evaluations",
        evaluation_id,
        record,
        "experiment_evaluated",
        {
            "evaluation_id": evaluation_id,
            "experiment_id": experiment_id,
            "variant_id": variant_id,
            "outcome": outcome,
        },
    )


def record_study_disposition(
    store: Store,
    pid: str,
    finding_id: str,
    *,
    experiment_id: str,
    evaluation_ids: list[str],
    disposition: str,
    summary: str,
    uncertainty: dict[str, Any],
    limitations: list[str],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a study conclusion, retaining negative and inconclusive dispositions."""
    check_id(finding_id, "finding id")
    check_id(experiment_id, "experiment id")
    if disposition not in CONCLUSION_DISPOSITIONS:
        raise ValidationError(f"unsupported disposition: {disposition!r}")
    store.get_record(pid, "experiments", experiment_id)
    evaluations = []
    for evaluation_id in _list(evaluation_ids, "evaluation_ids"):
        check_id(evaluation_id, "evaluation id")
        store.get_record(pid, "evaluations", evaluation_id)
        evaluations.append(evaluation_id)
    _text(summary, "summary")
    _mapping(uncertainty, "uncertainty")
    limitations_list = [_text(item, "limitation") for item in _list(limitations, "limitations")]
    meta = _optional_mapping(metadata, "metadata")
    record = {
        "schema_version": SCHEMA_VERSION,
        "finding_id": finding_id,
        "experiment_id": experiment_id,
        "evaluation_ids": evaluations,
        "disposition": disposition,
        "summary": summary,
        "uncertainty": dict(uncertainty),
        "limitations": limitations_list,
        "retained": True,
        "metadata": meta,
    }
    return _put_once(
        store,
        pid,
        "findings",
        finding_id,
        record,
        "study_conclusion_recorded",
        {"finding_id": finding_id, "disposition": disposition, "retained": True},
    )


# -- H40: adaptation decision framework --------------------------------------
def classify_capability_gap(gap: str) -> dict[str, Any]:
    """Return the R08 routing entry for a named capability gap."""
    if gap not in CAPABILITY_GAP_ROUTING:
        raise ValidationError(f"unknown capability gap: {gap!r}")
    routing = CAPABILITY_GAP_ROUTING[gap]
    return {
        "gap": gap,
        "first_interventions": list(routing["first_interventions"]),
        "adaptation_candidate_when": routing["adaptation_candidate_when"],
        "non_training_first": True,
    }


def register_capability_gap(
    store: Store,
    pid: str,
    gap_id: str,
    *,
    category: str,
    observation: str,
    evidence_ids: list[str],
) -> dict[str, Any]:
    """Record a named, observable capability gap with its routing classification."""
    check_id(gap_id, "gap id")
    routing = classify_capability_gap(category)
    _text(observation, "observation")
    evidence = [_text(item, "evidence id") for item in _list(evidence_ids, "evidence_ids")]
    record = {
        "schema_version": SCHEMA_VERSION,
        "gap_id": gap_id,
        "category": category,
        "observation": observation,
        "evidence_ids": evidence,
        "routing": routing,
        "named": True,
    }
    return _put_once(
        store,
        pid,
        "capabilities",
        gap_id,
        record,
        "capability_gap_registered",
        {"gap_id": gap_id, "category": category},
    )


def _validate_non_training_list(items: Any, what: str) -> list[str]:
    values = [_text(item, what) for item in _list(items, what)]
    if not set(values) <= NON_TRAINING_ALTERNATIVES:
        raise ValidationError(f"{what} must contain only non-training alternatives")
    return values


def record_adaptation_decision(
    store: Store,
    pid: str,
    decision_id: str,
    *,
    outcome: str,
    chosen_intervention: str | None,
    gap_id: str | None,
    non_training_alternatives: list[str],
    excluded_alternatives: list[dict[str, str]],
    effect_thresholds: dict[str, Any],
    protected_behaviors: list[str],
    lifecycle_workload: dict[str, Any],
    uncertainty: dict[str, Any],
    reconsideration_conditions: Any,
    cost_tradeoffs: dict[str, Any],
    retained_behaviour: dict[str, Any],
    supervision_source: str | None = None,
    baseline: dict[str, Any] | None = None,
    comparison_experiment_id: str | None = None,
    authorization: dict[str, Any] | None = None,
    significant_spend: bool = False,
    spend_units: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record an adaptation decision; significant adaptation spend needs gap and baseline."""
    check_id(decision_id, "decision id")
    if outcome not in DECISION_OUTCOMES:
        raise ValidationError(f"unsupported decision outcome: {outcome!r}")
    if chosen_intervention is not None and chosen_intervention not in INTERVENTIONS:
        raise ValidationError(f"unsupported chosen intervention: {chosen_intervention!r}")
    if outcome in {"adapt", "non_training"} and chosen_intervention is None:
        raise ValidationError("chosen_intervention is required for this outcome")
    if outcome == "non_training" and chosen_intervention not in NON_TRAINING_ALTERNATIVES:
        raise ValidationError("non_training outcome requires a non-training intervention")

    alternatives = _validate_non_training_list(
        non_training_alternatives, "non_training_alternatives"
    )
    excluded = _mapping_list(excluded_alternatives, "excluded_alternatives")
    for item in excluded:
        check_id(item.get("intervention"), "excluded intervention")
        if item["intervention"] not in INTERVENTIONS:
            raise ValidationError("excluded alternative must be a known intervention")
        _text(item.get("reason"), "excluded alternative reason")
    thresholds = _mapping(effect_thresholds, "effect_thresholds")
    if "min_effect" in thresholds:
        _number(thresholds["min_effect"], "effect_thresholds.min_effect", positive=True)
    protected = [
        _text(item, "protected behavior")
        for item in _list(
            protected_behaviors, "protected_behaviors", allow_empty=outcome != "adapt"
        )
    ]
    _mapping(lifecycle_workload, "lifecycle_workload")
    _mapping(uncertainty, "uncertainty")
    if isinstance(reconsideration_conditions, str):
        _text(reconsideration_conditions, "reconsideration_conditions")
    else:
        _list(reconsideration_conditions, "reconsideration_conditions")
    _mapping(cost_tradeoffs, "cost_tradeoffs")
    _mapping(retained_behaviour, "retained_behaviour")
    if not isinstance(significant_spend, bool):
        raise ValidationError("significant_spend must be boolean")
    spend = _number(spend_units, "spend_units", nonnegative=True)
    is_significant = significant_spend or spend >= SIGNIFICANT_SPEND_UNITS
    needs_gap_and_baseline = outcome == "adapt" or is_significant
    meta = _optional_mapping(metadata, "metadata")

    gap_record = None
    if gap_id is not None:
        check_id(gap_id, "gap id")
        gap_record = store.get_record(pid, "capabilities", gap_id)
        if gap_record.get("named") is not True:
            raise ValidationError("capability gap must be named")
    elif needs_gap_and_baseline:
        raise ValidationError("named capability gap is required for adaptation spend")

    validated_baseline = None
    if baseline is not None:
        validated_baseline = _mapping(baseline, "baseline")
        intervention = validated_baseline.get("intervention")
        if intervention not in NON_TRAINING_ALTERNATIVES:
            raise ValidationError("baseline must be a qualified non-training comparator")
        if validated_baseline.get("qualified") is not True:
            raise ValidationError("baseline must be qualified")
        _list(validated_baseline.get("evidence"), "baseline.evidence")
        if validated_baseline.get("experiment_id") is not None:
            experiment = store.get_record(pid, "experiments", validated_baseline["experiment_id"])
            if experiment["baseline"]["intervention"] != intervention:
                raise ValidationError("baseline intervention does not match experiment baseline")
            if (
                validated_baseline.get("arm_id") is not None
                and validated_baseline["arm_id"] != experiment["baseline"]["arm_id"]
            ):
                raise ValidationError("baseline arm id does not match experiment baseline")
        if intervention not in alternatives:
            raise ValidationError("baseline must be listed in non_training_alternatives")
    elif needs_gap_and_baseline:
        raise ValidationError("qualified non-training baseline is required for adaptation spend")

    if outcome == "adapt":
        _text(supervision_source, "supervision_source")
        if "min_effect" not in thresholds:
            raise ValidationError("effect_thresholds.min_effect is required for adaptation")
        if authorization is None:
            raise ValidationError("authorization is required for adaptation")
        auth = _mapping(authorization, "authorization")
        if auth.get("authorized") is not True:
            raise ValidationError("authorization.authorized must be true")
        _text(auth.get("authorized_by"), "authorization.authorized_by")
        if comparison_experiment_id is None:
            raise ValidationError("comparison_experiment_id is required for adaptation")
    elif authorization is not None:
        _mapping(authorization, "authorization")

    if comparison_experiment_id is not None:
        check_id(comparison_experiment_id, "comparison experiment id")
        experiment = store.get_record(pid, "experiments", comparison_experiment_id)
        if outcome == "adapt" and experiment["baseline"]["intervention"] not in (
            NON_TRAINING_ALTERNATIVES
        ):
            raise ValidationError("adaptation decision comparison must use a non-training baseline")

    record = {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision_id,
        "outcome": outcome,
        "chosen_intervention": chosen_intervention,
        "gap_id": gap_id,
        "baseline": validated_baseline,
        "comparison_experiment_id": comparison_experiment_id,
        "non_training_alternatives": alternatives,
        "excluded_alternatives": excluded,
        "supervision_source": supervision_source,
        "effect_thresholds": dict(thresholds),
        "protected_behaviors": protected,
        "lifecycle_workload": dict(lifecycle_workload),
        "authorization": dict(authorization) if authorization is not None else None,
        "uncertainty": dict(uncertainty),
        "reconsideration_conditions": reconsideration_conditions,
        "cost_tradeoffs": dict(cost_tradeoffs),
        "retained_behaviour": dict(retained_behaviour),
        "spend_units": spend,
        "significant_spend": is_significant,
        "metadata": meta,
    }
    return _put_once(
        store,
        pid,
        "decisions",
        decision_id,
        record,
        "adaptation_decision_recorded",
        {
            "decision_id": decision_id,
            "outcome": outcome,
            "significant_spend": is_significant,
            "gap_id": gap_id,
        },
    )


# -- H29: Il Divino visual hierarchy vertical slice --------------------------
_VH_SEEDS = (11, 23, 37)
_VH_UNITS = ("vh-u1", "vh-u2", "vh-u3")
_VH_BASE = (0.50, 0.55, 0.48, 0.52, 0.51, 0.49, 0.53, 0.47, 0.54)
_VH_RETRIEVAL_DELTAS = (0.10, 0.09, 0.11, 0.10, 0.12, 0.08, 0.09, 0.11, 0.10)
_VH_ADAPTATION_DELTAS = (0.01, -0.02, 0.00, 0.03, -0.01, 0.02, 0.00, -0.01, 0.01)
_VH_EVIDENCE = (
    (
        "Recognise inconsistent visual hierarchy in rendered layouts",
        ("preserve accessibility semantics", "no principal-specific core logic"),
        {"source": "fixture", "held_out": True},
        ("expert note: fixture observation only",),
    ),
    (
        "Explain and correct hierarchy defects without breaking semantics",
        ("retain protected behaviours", "record legitimate disagreement"),
        {"source": "fixture", "held_out": True},
        ("expert note: fixture observation only",),
    ),
)


def _vh_score(intervention: str, index: int) -> float:
    if intervention == "unmodified":
        return round(_VH_BASE[index], 6)
    if intervention == "retrieval":
        return round(_VH_BASE[index] + _VH_RETRIEVAL_DELTAS[index], 6)
    return round(_VH_BASE[index] + _VH_ADAPTATION_DELTAS[index], 6)


def run_visual_hierarchy_slice(store: Store, pid: str = "il_divino") -> dict[str, Any]:
    """Run the deterministic H29 visual-hierarchy investigation fixture end to end."""
    check_id(pid, "principal id")
    evidence_ids: list[str] = []
    for index, (intent, constraints, provenance, observations) in enumerate(_VH_EVIDENCE, 1):
        evidence_id = f"vh-evidence-{index}"
        record = {
            "schema_version": SCHEMA_VERSION,
            "evidence_id": evidence_id,
            "annotation": {
                "intent": intent,
                "constraints": list(constraints),
                "provenance": dict(provenance),
                "expert_observations": list(observations),
            },
            "fixture": True,
        }
        _put_once(
            store,
            pid,
            "evidence",
            evidence_id,
            record,
            "evidence_annotated",
            {"evidence_id": evidence_id},
        )
        evidence_ids.append(evidence_id)

    benchmark_id = "vh-protected-benchmark"
    benchmark = {
        "schema_version": SCHEMA_VERSION,
        "benchmark_id": benchmark_id,
        "title": "Il Divino visual hierarchy protected benchmark (deterministic fixture)",
        "protected": True,
        "held_out": True,
        "controlled_variations": ["density", "hierarchy_depth", "responsive_breakpoint"],
        "legitimate_disagreement": True,
        "evaluation_units": list(_VH_UNITS),
        "evidence_ids": evidence_ids,
        "fixture": True,
    }
    _put_once(
        store,
        pid,
        "benchmarks",
        benchmark_id,
        benchmark,
        "benchmark_registered",
        {"benchmark_id": benchmark_id, "protected": True},
    )

    foundation = "il-divino/foundation@fixture-rev1"
    recipe_id = "vh-lora-recipe"
    recipe = register_recipe(
        store,
        pid,
        recipe_id,
        strategy="parameter_efficient",
        objective="Improve visual hierarchy recognition, explanation and correction",
        foundation_revision=foundation,
        tokenizer_revision="il-divino/tokenizer@fixture-rev1",
        trainable_targets=["q_proj", "v_proj"],
        masking={"policy": "assistant_turns_only", "loss_on_prompt": False},
        supervision_accounting={
            "supervised_tokens": 120000,
            "supervision_examples": 640,
            "sources": ["vh-critique-fixture", "vh-correction-fixture"],
        },
        optimizer={"name": "adamw", "learning_rate": 0.0002, "weight_decay": 0.01},
        schedule={"name": "cosine", "warmup_steps": 50, "total_steps": 400},
        seeds=list(_VH_SEEDS),
        precision="bf16",
        effective_data_mix={"vh-critique-fixture": 0.5, "vh-correction-fixture": 0.5},
        environment={
            "python": "3.12",
            "hardware": "fixture-cpu",
            "dependencies_digest": "sha256:" + "0" * 64,
        },
        held_out_safeguards={"evaluation_splits": [benchmark_id], "leakage_checked": True},
        adapter={"kind": "lora", "rank": 16, "target_modules": ["q_proj", "v_proj"]},
        qualification_evidence=[benchmark_id],
        qualified=True,
    )
    simulated = simulate_training_run(
        store, pid, "vh-simulated-run", recipe_id=recipe_id, seed=_VH_SEEDS[0], steps=400
    )
    checkpoint_id = simulated["checkpoint"]["checkpoint_id"]

    common_evaluation = {
        "metric": "hierarchy_design_score",
        "evaluation_units": list(_VH_UNITS),
        "protected_behaviors": ["accessibility_semantics"],
        "split": "held_out",
        "benchmark_id": benchmark_id,
    }
    common_controls = {
        "foundation_revision": foundation,
        "decoding": "greedy",
        "benchmark_id": benchmark_id,
    }
    common_budget = {"max_trials": 27, "equal_arm_budgets": True}
    common_experiment = {
        "decision_question": (
            "Do retrieval or parameter-efficient adaptation improve visual hierarchy "
            "recognition/explanation/correction over the unadapted baseline under equal budgets?"
        ),
        "controls": common_controls,
        "budget": common_budget,
        "evaluation": common_evaluation,
        "primary_metric": "hierarchy_design_score",
        "min_effect": 0.05,
        "seeds": list(_VH_SEEDS),
        "stopping_rule": "fixed 3 seeds x 3 evaluation units per arm; no early stopping",
        "escalation_rule": "escalate only to a locked confirmatory human evaluation",
        "eligible_alternatives": ["unmodified", "retrieval", "parameter_efficient"],
        "selection_history": [],
    }
    register_experiment(
        store,
        pid,
        "vh-experiment-1",
        stage="exploratory",
        baseline={
            "arm_id": "unmodified",
            "intervention": "unmodified",
            "description": "unadapted multimodal candidate",
            "budget_units": 10.0,
        },
        variants=[
            {
                "arm_id": "retrieval",
                "intervention": "retrieval",
                "description": "frozen retrieval policy over design references",
                "budget_units": 10.0,
                "changed_variables": ["retrieval_policy"],
            },
            {
                "arm_id": "adaptation",
                "intervention": "parameter_efficient",
                "description": "registered adapter recipe, deterministic simulated executor",
                "budget_units": 10.0,
                "changed_variables": ["adapter_rank"],
            },
        ],
        declared_variables=["retrieval_policy", "adapter_rank"],
        final_confirmation_procedure=(
            "locked confirmatory evaluation with authorized held-out human judgements"
        ),
        **common_experiment,
    )
    for seed_index, seed in enumerate(_VH_SEEDS):
        for unit_index, unit in enumerate(_VH_UNITS):
            index = seed_index * len(_VH_UNITS) + unit_index
            for arm_id, intervention in (
                ("unmodified", "unmodified"),
                ("retrieval", "retrieval"),
                ("adaptation", "parameter_efficient"),
            ):
                record_trial(
                    store,
                    pid,
                    f"vh-exp1-{arm_id}-{seed}-{unit}",
                    experiment_id="vh-experiment-1",
                    arm_id=arm_id,
                    seed=seed,
                    evaluation_unit=unit,
                    score=_vh_score(intervention, index),
                    metadata={"fixture": True, "simulated": True},
                )
    protected_results = {"accessibility_semantics": {"retained": True, "fixture": True}}
    evaluation_retrieval = evaluate_experiment(
        store,
        pid,
        "vh-eval-retrieval",
        experiment_id="vh-experiment-1",
        variant_id="retrieval",
        protected_behavior_results=protected_results,
        metadata={"fixture": True, "simulated": True},
    )
    evaluation_adaptation = evaluate_experiment(
        store,
        pid,
        "vh-eval-adaptation",
        experiment_id="vh-experiment-1",
        variant_id="adaptation",
        protected_behavior_results=protected_results,
        metadata={"fixture": True, "simulated": True},
    )

    primary_common = dict(common_experiment)
    primary_common["eligible_alternatives"] = ["retrieval", "parameter_efficient"]
    primary_common["budget"] = {"max_trials": 18, "equal_arm_budgets": True}
    primary_common["decision_question"] = (
        "Does parameter-efficient adaptation improve visual hierarchy outcomes over the "
        "strongest eligible retrieval comparator under equal budgets?"
    )
    register_experiment(
        store,
        pid,
        "vh-experiment-primary",
        stage="exploratory",
        baseline={
            "arm_id": "retrieval",
            "intervention": "retrieval",
            "description": "strongest eligible non-training comparator",
            "budget_units": 10.0,
        },
        variants=[
            {
                "arm_id": "adaptation",
                "intervention": "parameter_efficient",
                "description": "registered adapter recipe, deterministic simulated executor",
                "budget_units": 10.0,
                "changed_variables": ["adapter_rank"],
            }
        ],
        declared_variables=["adapter_rank"],
        final_confirmation_procedure=(
            "locked confirmatory evaluation with authorized held-out human judgements"
        ),
        **primary_common,
    )
    for seed_index, seed in enumerate(_VH_SEEDS):
        for unit_index, unit in enumerate(_VH_UNITS):
            index = seed_index * len(_VH_UNITS) + unit_index
            for arm_id, intervention in (
                ("retrieval", "retrieval"),
                ("adaptation", "parameter_efficient"),
            ):
                record_trial(
                    store,
                    pid,
                    f"vh-primary-{arm_id}-{seed}-{unit}",
                    experiment_id="vh-experiment-primary",
                    arm_id=arm_id,
                    seed=seed,
                    evaluation_unit=unit,
                    score=_vh_score(intervention, index),
                    metadata={"fixture": True, "simulated": True},
                )
    evaluation_primary = evaluate_experiment(
        store,
        pid,
        "vh-eval-primary",
        experiment_id="vh-experiment-primary",
        variant_id="adaptation",
        protected_behavior_results=protected_results,
        metadata={"fixture": True, "simulated": True},
    )

    finding_id = "vh-finding-1"
    finding = record_study_disposition(
        store,
        pid,
        finding_id,
        experiment_id="vh-experiment-primary",
        evaluation_ids=[
            evaluation_retrieval["evaluation_id"],
            evaluation_adaptation["evaluation_id"],
            evaluation_primary["evaluation_id"],
        ],
        disposition="negative",
        summary=(
            "Fixture result: retrieval improves hierarchy_design_score over the unmodified "
            "baseline; adaptation is inconclusive versus unmodified and detrimental versus "
            "retrieval under equal budgets. Negative/inconclusive result retained."
        ),
        uncertainty={
            "stage": "exploratory_fixture",
            "confirmatory": False,
            "retrieval_vs_unmodified": evaluation_retrieval["uncertainty"],
            "adaptation_vs_unmodified": evaluation_adaptation["uncertainty"],
            "adaptation_vs_retrieval": evaluation_primary["uncertainty"],
        },
        limitations=[
            "Deterministic fixture scores; no real model training or benchmark executed.",
            "Exploratory investigation only; locked confirmatory human evaluation pending authorization.",
            "Fixture does not establish a real-world capability gap for Il Divino.",
        ],
        metadata={
            "fixture": True,
            "simulated": True,
            "training_executed": False,
            "negative_result_retained": True,
            "fingerprints": {
                "recipe_digest": recipe["recipe_digest"],
                "checkpoint_digest": simulated["checkpoint"]["state_digest"],
                "benchmark_id": benchmark_id,
            },
            "remaining_coupling": [
                "human designer calibration awaits authorization",
                "fixture outcomes are not empirical model measurements",
            ],
        },
    )

    gap_id = "vh-gap-1"
    register_capability_gap(
        store,
        pid,
        gap_id,
        category="missing_information",
        observation=(
            "Unadapted multimodal candidate lacks verified visual hierarchy references and "
            "fails recognition/explanation/correction on controlled held-out variations."
        ),
        evidence_ids=evidence_ids,
    )
    decision = record_adaptation_decision(
        store,
        pid,
        "vh-decision-1",
        outcome="non_training",
        chosen_intervention="retrieval",
        gap_id=gap_id,
        non_training_alternatives=["retrieval", "structured_context", "few_shot"],
        excluded_alternatives=[
            {
                "intervention": "parameter_efficient",
                "reason": (
                    "fixture adaptation did not exceed minimum useful gain over retrieval "
                    "under equal budgets"
                ),
            },
            {
                "intervention": "deterministic_tools",
                "reason": "hierarchy critique is not mechanically checkable in this slice",
            },
        ],
        effect_thresholds={"min_effect": 0.05},
        protected_behaviors=["accessibility_semantics"],
        lifecycle_workload={"scope": "fixture", "requests_per_month": 1000},
        uncertainty={
            "stage": "exploratory_fixture",
            "confirmatory": False,
            "adaptation_vs_retrieval": evaluation_primary["outcome"],
            "adaptation_vs_unmodified": evaluation_adaptation["outcome"],
        },
        reconsideration_conditions=[
            "retrieval remains below target on authorized held-out human evaluation",
            "a supervised mapping shows independent advantage under equal budgets",
        ],
        cost_tradeoffs={
            "retrieval_fixed_cost_units": 1.0,
            "adaptation_fixed_cost_units": 10.0,
            "note": "fixture accounting only; no real compute spent",
        },
        retained_behaviour={
            "protected_behaviors_retained": True,
            "assessment": "fixture: accessibility semantics check passed",
        },
        baseline={
            "intervention": "retrieval",
            "qualified": True,
            "evidence": [benchmark_id],
            "experiment_id": "vh-experiment-primary",
            "arm_id": "retrieval",
        },
        comparison_experiment_id="vh-experiment-primary",
        spend_units=0.0,
        significant_spend=False,
        metadata={"fixture": True, "simulated": True},
    )

    return {
        "principal": pid,
        "schema_version": SCHEMA_VERSION,
        "fixture": True,
        "simulated": True,
        "training_executed": False,
        "negative_result_retained": True,
        "evidence_ids": evidence_ids,
        "benchmark_id": benchmark_id,
        "recipe_id": recipe_id,
        "checkpoint_id": checkpoint_id,
        "experiment_ids": ["vh-experiment-1", "vh-experiment-primary"],
        "evaluations": {
            "retrieval_vs_unmodified": evaluation_retrieval["outcome"],
            "adaptation_vs_unmodified": evaluation_adaptation["outcome"],
            "adaptation_vs_retrieval": evaluation_primary["outcome"],
        },
        "finding_id": finding_id,
        "finding_disposition": finding["disposition"],
        "decision_id": decision["decision_id"],
        "decision_outcome": decision["outcome"],
        "chosen_intervention": decision["chosen_intervention"],
        "limitations": finding["limitations"],
    }
