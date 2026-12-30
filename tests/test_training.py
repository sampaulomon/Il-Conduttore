from __future__ import annotations

import ast
from pathlib import Path

import pytest

from il_conduttore import training
from il_conduttore.core import (
    Conflict,
    NotFound,
    Store,
    ValidationError,
    digest_object,
)

ROOT = Path(__file__).resolve().parents[1]
TRAINING = ROOT / "src" / "il_conduttore" / "training.py"
DOC = ROOT / "docs" / "VERTICAL_SLICE.md"


def _recipe_kwargs(**overrides):
    kwargs = {
        "strategy": "parameter_efficient",
        "objective": "Improve hierarchy recognition",
        "foundation_revision": "foundation/rev1",
        "tokenizer_revision": "tokenizer/rev1",
        "trainable_targets": ["q_proj", "v_proj"],
        "masking": {"policy": "assistant_turns_only", "loss_on_prompt": False},
        "supervision_accounting": {
            "supervised_tokens": 1000,
            "supervision_examples": 50,
            "sources": ["ds-a"],
        },
        "optimizer": {"name": "adamw", "learning_rate": 0.001, "weight_decay": 0.01},
        "schedule": {"name": "cosine", "warmup_steps": 10, "total_steps": 100},
        "seeds": [11, 23],
        "precision": "bf16",
        "effective_data_mix": {"ds-a": 0.5, "ds-b": 0.5},
        "environment": {
            "python": "3.12",
            "hardware": "fixture",
            "dependencies_digest": "sha256:" + "a" * 64,
        },
        "held_out_safeguards": {
            "evaluation_splits": ["split-a"],
            "leakage_checked": True,
        },
        "adapter": {"kind": "lora", "rank": 8, "target_modules": ["q_proj"]},
        "qualification_evidence": ["evidence-1"],
        "qualified": True,
    }
    kwargs.update(overrides)
    return kwargs


def _experiment_kwargs(**overrides):
    kwargs = {
        "stage": "exploratory",
        "decision_question": "Does retrieval improve score?",
        "baseline": {
            "arm_id": "baseline",
            "intervention": "unmodified",
            "description": "unmodified baseline",
            "budget_units": 10.0,
        },
        "variants": [
            {
                "arm_id": "variant",
                "intervention": "retrieval",
                "description": "retrieval policy",
                "budget_units": 10.0,
                "changed_variables": ["retrieval_policy"],
            }
        ],
        "declared_variables": ["retrieval_policy"],
        "controls": {"decoding": "greedy", "split": "held_out"},
        "budget": {"max_trials": 30, "equal_arm_budgets": True},
        "evaluation": {
            "metric": "score",
            "evaluation_units": ["u1", "u2", "u3"],
            "split": "held_out",
        },
        "primary_metric": "score",
        "min_effect": 0.05,
        "seeds": [1, 2, 3],
        "stopping_rule": "fixed trials; no early stopping",
        "escalation_rule": "none",
        "eligible_alternatives": ["unmodified", "retrieval"],
        "selection_history": [],
        "final_confirmation_procedure": "locked confirmatory procedure",
    }
    kwargs.update(overrides)
    return kwargs


def _decision_kwargs(**overrides):
    kwargs = {
        "outcome": "adapt",
        "chosen_intervention": "parameter_efficient",
        "gap_id": None,
        "non_training_alternatives": ["retrieval", "few_shot"],
        "excluded_alternatives": [{"intervention": "few_shot", "reason": "plateau below target"}],
        "effect_thresholds": {"min_effect": 0.05},
        "protected_behaviors": ["accessibility_semantics"],
        "lifecycle_workload": {"scope": "fixture", "requests_per_month": 100},
        "uncertainty": {"confidence": 0.95},
        "reconsideration_conditions": ["retrieval falls below target"],
        "cost_tradeoffs": {"fixed_units": 10.0},
        "retained_behaviour": {"protected_behaviors_retained": True},
        "supervision_source": "curated corpus",
        "baseline": None,
        "comparison_experiment_id": None,
        "authorization": {"authorized": True, "authorized_by": "reviewer"},
        "significant_spend": False,
        "spend_units": 0.0,
        "metadata": {"fixture": True},
    }
    kwargs.update(overrides)
    return kwargs


def test_recipe_registration_requires_qualified_contract(store: Store):
    record = training.register_recipe(store, "alpha", "recipe-1", **_recipe_kwargs())
    assert record["schema_version"] == "1.0"
    assert record["qualified"] is True
    assert record["recipe_digest"].startswith("sha256:")
    assert store.has_record("alpha", "recipes", "recipe-1")
    events = store.read_events("alpha", "recipe_registered")
    assert events and events[0]["data"]["recipe_id"] == "recipe-1"

    with pytest.raises(ValidationError):
        training.register_recipe(
            store, "alpha", "bad-strategy", **_recipe_kwargs(strategy="unknown")
        )
    with pytest.raises(ValidationError):
        training.register_recipe(
            store, "alpha", "bad-mix", **_recipe_kwargs(effective_data_mix={"ds-a": 0.2})
        )
    with pytest.raises(ValidationError):
        training.register_recipe(store, "alpha", "bad-adapter", **_recipe_kwargs(adapter=None))
    with pytest.raises(ValidationError):
        training.register_recipe(
            store, "alpha", "bad-qualified", **_recipe_kwargs(qualification_evidence=[])
        )
    with pytest.raises(ValidationError):
        training.register_recipe(
            store,
            "alpha",
            "bad-safeguards",
            **_recipe_kwargs(
                held_out_safeguards={"evaluation_splits": ["s"], "leakage_checked": False}
            ),
        )
    with pytest.raises(ValidationError):
        training.register_recipe(
            store,
            "alpha",
            "bad-schedule",
            **_recipe_kwargs(schedule={"name": "cosine", "warmup_steps": 200, "total_steps": 100}),
        )

    # SFT/preference/distillation recipes are accepted without an adapter.
    for strategy in ("sft", "preference", "distillation"):
        training.register_recipe(
            store,
            "alpha",
            f"recipe-{strategy}",
            **_recipe_kwargs(strategy=strategy, adapter=None),
        )

    training.register_recipe(
        store,
        "alpha",
        "unqualified",
        **_recipe_kwargs(
            strategy="sft",
            qualified=False,
            qualification_evidence=[],
            adapter=None,
        ),
    )
    with pytest.raises(ValidationError):
        training.simulate_training_run(
            store, "alpha", "run-unqualified", recipe_id="unqualified", seed=11, steps=10
        )


def test_checkpoint_ancestry_and_deployment_chain(store: Store):
    training.register_recipe(store, "alpha", "recipe-1", **_recipe_kwargs())
    first = training.simulate_training_run(
        store, "alpha", "run-1", recipe_id="recipe-1", seed=11, steps=100
    )
    same = training.simulate_training_run(
        store, "alpha", "run-2", recipe_id="recipe-1", seed=11, steps=100
    )
    other_seed = training.simulate_training_run(
        store, "alpha", "run-3", recipe_id="recipe-1", seed=23, steps=100
    )
    assert first["simulated"] is True
    assert first["checkpoint"]["state_digest"] == same["checkpoint"]["state_digest"]
    assert first["checkpoint"]["state_digest"] != other_seed["checkpoint"]["state_digest"]

    parent_id = first["checkpoint"]["checkpoint_id"]
    child = training.simulate_training_run(
        store,
        "alpha",
        "run-4",
        recipe_id="recipe-1",
        seed=11,
        steps=50,
        parent_checkpoint_id=parent_id,
    )
    chain = training.checkpoint_ancestry(store, "alpha", child["checkpoint"]["checkpoint_id"])
    assert [item["checkpoint_id"] for item in chain] == [parent_id, "run-4.ckpt"]
    assert chain[0]["step"] == 100 and chain[1]["step"] == 150

    deployment = training.register_deployment(
        store,
        "alpha",
        "release-1",
        checkpoint_id="run-4.ckpt",
        target="staging",
    )
    ancestry = training.deployment_ancestry(store, "alpha", "release-1")
    assert deployment["foundation_revision"] == "foundation/rev1"
    assert ancestry["checkpoint_ids"] == [parent_id, "run-4.ckpt"]
    assert ancestry["foundation_revision"] == "foundation/rev1"

    with pytest.raises(ValidationError):
        training.register_checkpoint(
            store,
            "alpha",
            "bad-root",
            recipe_id="recipe-1",
            foundation_revision="foundation/other",
            step=10,
            state_components=["weights"],
            state_digest="sha256:" + "b" * 64,
        )
    with pytest.raises(ValidationError):
        training.register_checkpoint(
            store,
            "alpha",
            "bad-step",
            recipe_id="recipe-1",
            parent_checkpoint_id=parent_id,
            step=100,
            state_components=["weights"],
            state_digest="sha256:" + "b" * 64,
        )
    with pytest.raises(NotFound):
        training.register_deployment(
            store, "alpha", "release-missing", checkpoint_id="missing", target="staging"
        )
    with pytest.raises(ValidationError):
        training.register_checkpoint(
            store,
            "alpha",
            "bad-components",
            recipe_id="recipe-1",
            step=10,
            state_components=["unknown"],
            state_digest="sha256:" + "b" * 64,
        )


def test_resume_claims_and_compatibility_rules(store: Store):
    training.register_recipe(store, "alpha", "recipe-1", **_recipe_kwargs())
    run = training.simulate_training_run(
        store, "alpha", "run-1", recipe_id="recipe-1", seed=11, steps=100
    )
    checkpoint_id = run["checkpoint"]["checkpoint_id"]

    for index, claim in enumerate(
        ("checkpoint_reload", "weights_only_continuation", "full_state_resume")
    ):
        evidence = training.simulated_resume_evidence(
            store, "alpha", checkpoint_id, claim=claim, seed=11
        )
        result = training.verify_resume(
            store,
            "alpha",
            f"resume-{index}",
            claim=claim,
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence=evidence,
        )
        assert result["verified"] is True
        assert result["claim"] == claim
        assert all(result["compatibility_checks"].values())
    assert store.read_events("alpha", "resume_verified")

    reload_evidence = training.simulated_resume_evidence(
        store, "alpha", checkpoint_id, claim="checkpoint_reload", seed=11
    )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-reload",
            claim="checkpoint_reload",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={**reload_evidence, "reload_verified": False},
        )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-digest",
            claim="checkpoint_reload",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={**reload_evidence, "checkpoint_digest": "sha256:" + "c" * 64},
        )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-supervision",
            claim="checkpoint_reload",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={**reload_evidence, "effective_supervision": {}},
        )
    tampered = dict(run["checkpoint"])
    tampered["checkpoint_id"] = "tampered-tokenizer"
    tampered["tokenizer_revision"] = "tokenizer/other"
    store.put_record("alpha", "checkpoints", "tampered-tokenizer", tampered)
    tampered_evidence = training.simulated_resume_evidence(
        store, "alpha", "tampered-tokenizer", claim="checkpoint_reload", seed=11
    )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-tokenizer",
            claim="checkpoint_reload",
            checkpoint_id="tampered-tokenizer",
            recipe_id="recipe-1",
            evidence=tampered_evidence,
        )

    weights_evidence = training.simulated_resume_evidence(
        store, "alpha", checkpoint_id, claim="weights_only_continuation", seed=11
    )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-weights-order",
            claim="weights_only_continuation",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={key: value for key, value in weights_evidence.items() if key != "data_order"},
        )
    bad_state = dict(weights_evidence["training_state"])
    bad_state["optimizer_state_restored"] = True
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-weights-state",
            claim="weights_only_continuation",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={**weights_evidence, "training_state": bad_state},
        )

    full_evidence = training.simulated_resume_evidence(
        store, "alpha", checkpoint_id, claim="full_state_resume", seed=11
    )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-full-flags",
            claim="full_state_resume",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence={
                **full_evidence,
                "training_state": {
                    "resumed_step": 100,
                    "optimizer_state_restored": False,
                    "scheduler_state_restored": True,
                    "rng_state_restored": True,
                },
            },
        )

    training.register_checkpoint(
        store,
        "alpha",
        "weights-only",
        recipe_id="recipe-1",
        foundation_revision="foundation/rev1",
        step=50,
        state_components=["weights"],
        state_digest="sha256:" + "d" * 64,
    )
    partial = training.simulated_resume_evidence(
        store, "alpha", "weights-only", claim="full_state_resume", seed=11
    )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-full-components",
            claim="full_state_resume",
            checkpoint_id="weights-only",
            recipe_id="recipe-1",
            evidence=partial,
        )
    with pytest.raises(ValidationError):
        training.verify_resume(
            store,
            "alpha",
            "bad-claim",
            claim="magic_restore",
            checkpoint_id=checkpoint_id,
            recipe_id="recipe-1",
            evidence=reload_evidence,
        )


def test_deterministic_scorer_classifies_all_outcomes():
    beneficial = training.classify_paired_outcome([0.10, 0.11, 0.09, 0.10], min_effect=0.05)
    assert beneficial["outcome"] == "beneficial"
    assert beneficial["uncertainty_interval"][0] > 0.05
    detrimental = training.classify_paired_outcome([-0.10, -0.11, -0.09, -0.10], min_effect=0.05)
    assert detrimental["outcome"] == "detrimental"
    assert detrimental["uncertainty_interval"][1] < -0.05
    inconclusive = training.classify_paired_outcome([0.10, -0.08, 0.02, -0.03], min_effect=0.05)
    assert inconclusive["outcome"] == "inconclusive"
    assert (
        training.classify_paired_outcome([0.10, -0.08, 0.02, -0.03], min_effect=0.05)
        == inconclusive
    )
    single = training.classify_paired_outcome([0.5], min_effect=0.05)
    assert single["outcome"] == "inconclusive" and single["uncertainty_interval"] is None
    empty = training.classify_paired_outcome([], min_effect=0.05)
    assert empty["outcome"] == "inconclusive" and empty["mean_difference"] is None
    with pytest.raises(ValidationError):
        training.classify_paired_outcome([0.1, 0.2], min_effect=-1)
    with pytest.raises(ValidationError):
        training.classify_paired_outcome([0.1, 0.2], min_effect=0.05, confidence=0.5)
    with pytest.raises(ValidationError):
        training.classify_paired_outcome(["x"], min_effect=0.05)


def test_controlled_experiment_pipeline_and_seed_rules(store: Store):
    training.register_experiment(store, "alpha", "exp-1", **_experiment_kwargs())
    for seed in (1, 2, 3):
        for unit in ("u1", "u2", "u3"):
            training.record_trial(
                store,
                "alpha",
                f"b-{seed}-{unit}",
                experiment_id="exp-1",
                arm_id="baseline",
                seed=seed,
                evaluation_unit=unit,
                score=0.5,
            )
            training.record_trial(
                store,
                "alpha",
                f"v-{seed}-{unit}",
                experiment_id="exp-1",
                arm_id="variant",
                seed=seed,
                evaluation_unit=unit,
                score=0.62 + (seed % 2) * 0.01,
            )
    result = training.evaluate_experiment(
        store, "alpha", "eval-1", experiment_id="exp-1", variant_id="variant"
    )
    assert result["outcome"] == "beneficial"
    assert result["paired_units"] == 9
    assert result["uncertainty"]["interval"][0] > 0.05
    assert store.read_events("alpha", "experiment_evaluated")

    with pytest.raises(ValidationError):
        training.register_experiment(
            store,
            "alpha",
            "bad-variable",
            **_experiment_kwargs(
                declared_variables=["other"],
            ),
        )
    with pytest.raises(ValidationError):
        training.register_experiment(
            store,
            "alpha",
            "bad-budget",
            **_experiment_kwargs(
                variants=[
                    {
                        "arm_id": "variant",
                        "intervention": "retrieval",
                        "description": "retrieval",
                        "budget_units": 5.0,
                        "changed_variables": ["retrieval_policy"],
                    }
                ]
            ),
        )
    with pytest.raises(ValidationError):
        training.register_experiment(
            store,
            "alpha",
            "bad-confirmatory",
            **_experiment_kwargs(
                stage="confirmatory",
                final_confirmation_procedure=None,
            ),
        )
    with pytest.raises(ValidationError):
        training.register_experiment(
            store,
            "alpha",
            "bad-seed",
            **_experiment_kwargs(seeds=[1, 1]),
        )
    with pytest.raises(ValidationError):
        training.record_trial(
            store,
            "alpha",
            "bad-seed-trial",
            experiment_id="exp-1",
            arm_id="baseline",
            seed=99,
            evaluation_unit="u1",
            score=0.5,
        )
    with pytest.raises(ValidationError):
        training.record_trial(
            store,
            "alpha",
            "bad-unit-trial",
            experiment_id="exp-1",
            arm_id="baseline",
            seed=1,
            evaluation_unit="u99",
            score=0.5,
        )
    with pytest.raises(Conflict):
        training.record_trial(
            store,
            "alpha",
            "dup-trial",
            experiment_id="exp-1",
            arm_id="baseline",
            seed=1,
            evaluation_unit="u1",
            score=0.5,
        )
    with pytest.raises(ValidationError):
        training.record_trial(
            store,
            "alpha",
            "bad-score",
            experiment_id="exp-1",
            arm_id="baseline",
            seed=1,
            evaluation_unit="u2",
            score=float("nan"),
        )

    limited = _experiment_kwargs(
        budget={"max_trials": 1, "equal_arm_budgets": True},
    )
    training.register_experiment(store, "alpha", "exp-budget", **limited)
    training.record_trial(
        store,
        "alpha",
        "limit-1",
        experiment_id="exp-budget",
        arm_id="baseline",
        seed=1,
        evaluation_unit="u1",
        score=0.5,
    )
    with pytest.raises(ValidationError):
        training.record_trial(
            store,
            "alpha",
            "limit-2",
            experiment_id="exp-budget",
            arm_id="variant",
            seed=1,
            evaluation_unit="u1",
            score=0.6,
        )

    training.register_experiment(
        store,
        "alpha",
        "exp-confirm",
        **_experiment_kwargs(
            stage="confirmatory",
            evaluation={
                "metric": "score",
                "evaluation_units": ["u1", "u2", "u3"],
                "split": "held_out",
                "primary_comparison": "variant",
            },
        ),
    )
    lock = store.get_record("alpha", "experiment_locks", "exp-confirm")
    experiment = store.get_record("alpha", "experiments", "exp-confirm")
    assert lock["experiment_digest"] == digest_object(experiment)
    for seed in (1, 2, 3):
        for unit in ("u1", "u2", "u3"):
            training.record_trial(
                store,
                "alpha",
                f"cb-{seed}-{unit}",
                experiment_id="exp-confirm",
                arm_id="baseline",
                seed=seed,
                evaluation_unit=unit,
                score=0.5,
            )
            training.record_trial(
                store,
                "alpha",
                f"cv-{seed}-{unit}",
                experiment_id="exp-confirm",
                arm_id="variant",
                seed=seed,
                evaluation_unit=unit,
                score=0.6,
            )
    confirmed = training.evaluate_experiment(
        store, "alpha", "eval-confirm", experiment_id="exp-confirm", variant_id="variant"
    )
    assert confirmed["stage"] == "confirmatory" and confirmed["outcome"] == "beneficial"


def test_protected_behaviour_and_unpaired_trials(store: Store):
    training.register_experiment(
        store,
        "alpha",
        "exp-protected",
        **_experiment_kwargs(
            evaluation={
                "metric": "score",
                "evaluation_units": ["u1", "u2"],
                "split": "held_out",
                "protected_behaviors": ["accessibility_semantics"],
            }
        ),
    )
    for seed in (1, 2):
        for unit in ("u1", "u2"):
            training.record_trial(
                store,
                "alpha",
                f"pb-{seed}-{unit}",
                experiment_id="exp-protected",
                arm_id="baseline",
                seed=seed,
                evaluation_unit=unit,
                score=0.5,
            )
            training.record_trial(
                store,
                "alpha",
                f"pv-{seed}-{unit}",
                experiment_id="exp-protected",
                arm_id="variant",
                seed=seed,
                evaluation_unit=unit,
                score=0.7,
            )
    with pytest.raises(ValidationError):
        training.evaluate_experiment(
            store,
            "alpha",
            "eval-protected-missing",
            experiment_id="exp-protected",
            variant_id="variant",
        )
    lost = training.evaluate_experiment(
        store,
        "alpha",
        "eval-protected",
        experiment_id="exp-protected",
        variant_id="variant",
        protected_behavior_results={"accessibility_semantics": {"retained": False}},
    )
    assert lost["outcome"] == "detrimental"
    assert lost["protected_behavior_retained"] is False

    training.register_experiment(
        store,
        "alpha",
        "exp-unpaired",
        **_experiment_kwargs(
            evaluation={
                "metric": "score",
                "evaluation_units": ["u1", "u2"],
                "split": "held_out",
            }
        ),
    )
    training.record_trial(
        store,
        "alpha",
        "up-v",
        experiment_id="exp-unpaired",
        arm_id="variant",
        seed=1,
        evaluation_unit="u1",
        score=0.7,
    )
    unpaired = training.evaluate_experiment(
        store, "alpha", "eval-unpaired", experiment_id="exp-unpaired", variant_id="variant"
    )
    assert unpaired["outcome"] == "inconclusive" and unpaired["paired_units"] == 0


def test_non_training_alternatives_and_ablation_studies(store: Store):
    assert {
        "retrieval",
        "structured_context",
        "deterministic_tools",
        "few_shot",
    } <= training.NON_TRAINING_ALTERNATIVES
    training.register_experiment(
        store,
        "alpha",
        "exp-nontrain",
        **_experiment_kwargs(
            baseline={
                "arm_id": "retrieval",
                "intervention": "retrieval",
                "description": "qualified retrieval baseline",
                "budget_units": 10.0,
            },
            variants=[
                {
                    "arm_id": "fewshot",
                    "intervention": "few_shot",
                    "description": "few-shot demonstration variant",
                    "budget_units": 10.0,
                    "changed_variables": ["demonstrations"],
                }
            ],
            declared_variables=["demonstrations"],
            eligible_alternatives=["retrieval", "few_shot"],
        ),
    )
    study = training.register_ablation(
        store,
        "alpha",
        "study-ablation",
        experiment_id="exp-nontrain",
        variable="demonstrations",
        kind="ablation",
        variant_ids=["fewshot"],
    )
    assert study["study_kind"] == "ablation"
    sensitivity = training.register_ablation(
        store,
        "alpha",
        "study-sensitivity",
        experiment_id="exp-nontrain",
        variable="demonstrations",
        kind="sensitivity",
        expected_direction="ordering may change outcome",
    )
    assert sensitivity["study_kind"] == "sensitivity"
    with pytest.raises(ValidationError):
        training.register_ablation(
            store,
            "alpha",
            "study-bad-var",
            experiment_id="exp-nontrain",
            variable="undeclared",
        )
    with pytest.raises(ValidationError):
        training.register_ablation(
            store,
            "alpha",
            "study-bad-kind",
            experiment_id="exp-nontrain",
            variable="demonstrations",
            kind="magic",
        )
    with pytest.raises(ValidationError):
        training.register_ablation(
            store,
            "alpha",
            "study-bad-variant",
            experiment_id="exp-nontrain",
            variable="demonstrations",
            variant_ids=["missing"],
        )


def test_adaptation_decision_spend_guard_and_non_training_outcome(store: Store):
    for gap in training.CAPABILITY_GAP_ROUTING:
        routing = training.classify_capability_gap(gap)
        assert routing["non_training_first"] is True
        assert set(routing["first_interventions"]) <= training.NON_TRAINING_ALTERNATIVES
    with pytest.raises(ValidationError):
        training.classify_capability_gap("unknown_gap")

    with pytest.raises(ValidationError):
        training.register_capability_gap(
            store,
            "alpha",
            "gap-bad",
            category="unknown",
            observation="obs",
            evidence_ids=["e1"],
        )
    with pytest.raises(ValidationError):
        training.register_capability_gap(
            store,
            "alpha",
            "gap-no-evidence",
            category="missing_information",
            observation="obs",
            evidence_ids=[],
        )
    gap = training.register_capability_gap(
        store,
        "alpha",
        "gap-1",
        category="persistent_behavioural_error",
        observation="Persistent hierarchy error survives non-training interventions",
        evidence_ids=["evidence-1"],
    )
    assert gap["named"] is True

    training.register_experiment(
        store,
        "alpha",
        "exp-compare",
        **_experiment_kwargs(
            baseline={
                "arm_id": "retrieval",
                "intervention": "retrieval",
                "description": "qualified retrieval baseline",
                "budget_units": 10.0,
            },
            variants=[
                {
                    "arm_id": "adaptation",
                    "intervention": "parameter_efficient",
                    "description": "adapter variant",
                    "budget_units": 10.0,
                    "changed_variables": ["adapter_rank"],
                }
            ],
            declared_variables=["adapter_rank"],
            eligible_alternatives=["retrieval", "parameter_efficient"],
        ),
    )
    base_kwargs = _decision_kwargs(
        gap_id="gap-1",
        baseline={
            "intervention": "retrieval",
            "qualified": True,
            "evidence": ["evidence-1"],
            "experiment_id": "exp-compare",
            "arm_id": "retrieval",
        },
        comparison_experiment_id="exp-compare",
        spend_units=150.0,
    )
    decision = training.record_adaptation_decision(store, "alpha", "decision-1", **base_kwargs)
    assert decision["outcome"] == "adapt"
    assert decision["significant_spend"] is True
    assert store.read_events("alpha", "adaptation_decision_recorded")

    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-no-gap",
            **_decision_kwargs(
                gap_id=None,
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                spend_units=150.0,
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-flag-no-gap",
            **_decision_kwargs(
                gap_id=None,
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                significant_spend=True,
                spend_units=0.0,
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-significant-stop-no-gap",
            **_decision_kwargs(
                outcome="stop",
                chosen_intervention=None,
                gap_id=None,
                baseline=None,
                comparison_experiment_id=None,
                significant_spend=True,
                spend_units=0.0,
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-no-baseline",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=None,
                comparison_experiment_id="exp-compare",
                spend_units=150.0,
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-unqualified-baseline",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline={
                    "intervention": "retrieval",
                    "qualified": False,
                    "evidence": ["evidence-1"],
                },
                comparison_experiment_id="exp-compare",
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-adapt-baseline",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline={
                    "intervention": "parameter_efficient",
                    "qualified": True,
                    "evidence": ["evidence-1"],
                },
                comparison_experiment_id="exp-compare",
            ),
        )
    with pytest.raises(NotFound):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-missing-gap-record",
            **_decision_kwargs(
                gap_id="gap-missing",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-no-comparison",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id=None,
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-unauthorized",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                authorization={"authorized": False, "authorized_by": "reviewer"},
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-no-threshold",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                effect_thresholds={"note": "none"},
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-bad-alternatives",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                non_training_alternatives=["retrieval", "sft"],
            ),
        )
    with pytest.raises(ValidationError):
        training.record_adaptation_decision(
            store,
            "alpha",
            "decision-no-protected",
            **_decision_kwargs(
                gap_id="gap-1",
                baseline=base_kwargs["baseline"],
                comparison_experiment_id="exp-compare",
                protected_behaviors=[],
            ),
        )

    non_training = training.record_adaptation_decision(
        store,
        "alpha",
        "decision-non-training",
        outcome="non_training",
        chosen_intervention="retrieval",
        gap_id=None,
        non_training_alternatives=["retrieval", "structured_context"],
        excluded_alternatives=[
            {"intervention": "parameter_efficient", "reason": "retrieval satisfies target"}
        ],
        effect_thresholds={"min_effect": 0.05},
        protected_behaviors=[],
        lifecycle_workload={"scope": "fixture", "requests_per_month": 10},
        uncertainty={"stage": "exploratory"},
        reconsideration_conditions=["retrieval drops below target"],
        cost_tradeoffs={"retrieval_fixed_cost_units": 1.0},
        retained_behaviour={"assessment": "no behaviour change"},
        supervision_source=None,
        baseline=None,
        comparison_experiment_id=None,
        authorization=None,
        spend_units=0.0,
    )
    assert non_training["outcome"] == "non_training"
    assert non_training["chosen_intervention"] == "retrieval"
    assert non_training["significant_spend"] is False
    assert non_training["baseline"] is None


def test_visual_hierarchy_vertical_slice_end_to_end_negative_result(store: Store):
    result = training.run_visual_hierarchy_slice(store)
    assert result["fixture"] is True and result["simulated"] is True
    assert result["training_executed"] is False
    assert result["negative_result_retained"] is True
    assert result["evaluations"] == {
        "retrieval_vs_unmodified": "beneficial",
        "adaptation_vs_unmodified": "inconclusive",
        "adaptation_vs_retrieval": "detrimental",
    }
    assert result["finding_disposition"] == "negative"
    assert result["decision_outcome"] == "non_training"
    assert result["chosen_intervention"] == "retrieval"

    for evidence_id in result["evidence_ids"]:
        record = store.get_record("il_divino", "evidence", evidence_id)
        annotation = record["annotation"]
        assert annotation["intent"]
        assert annotation["constraints"]
        assert annotation["provenance"]
        assert annotation["expert_observations"]
    benchmark = store.get_record("il_divino", "benchmarks", result["benchmark_id"])
    assert benchmark["protected"] is True and benchmark["held_out"] is True
    assert benchmark["legitimate_disagreement"] is True
    assert benchmark["controlled_variations"]
    recipe = store.get_record("il_divino", "recipes", result["recipe_id"])
    assert recipe["strategy"] == "parameter_efficient" and recipe["qualified"] is True
    checkpoint = store.get_record("il_divino", "checkpoints", result["checkpoint_id"])
    assert checkpoint["simulated"] is True
    finding = store.get_record("il_divino", "findings", result["finding_id"])
    assert finding["retained"] is True and finding["disposition"] == "negative"
    assert finding["limitations"]
    decision = store.get_record("il_divino", "decisions", result["decision_id"])
    assert decision["outcome"] == "non_training"
    assert decision["gap_id"] == "vh-gap-1"
    assert store.verify_ledger("il_divino")

    # Negative result is immutable and cannot be silently replaced by a positive one.
    with pytest.raises(Conflict):
        store.put_record(
            "il_divino",
            "evaluations",
            "vh-eval-adaptation",
            {
                **store.get_record("il_divino", "evaluations", "vh-eval-adaptation"),
                "outcome": "beneficial",
            },
        )
    assert (
        store.get_record("il_divino", "evaluations", "vh-eval-adaptation")["outcome"]
        == "inconclusive"
    )

    # The same generic contracts work for another principal with no core change.
    other = training.run_visual_hierarchy_slice(store, pid="demo_principal")
    assert other["evaluations"] == result["evaluations"]
    assert other["principal"] == "demo_principal"

    # training.py depends only on the core contract module (and stdlib).
    tree = ast.parse(TRAINING.read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    package_imports = {name for name in imports if name.startswith("il_conduttore")}
    assert package_imports == {"il_conduttore.core"}


def test_vertical_slice_document_records_negative_result_and_limits():
    text = DOC.read_text(encoding="utf-8")
    for needle in (
        "H29",
        "negative",
        "fixture",
        "no principal-specific core change",
        "uv run pytest tests/test_training.py -q",
    ):
        assert needle.lower() in text.lower()
