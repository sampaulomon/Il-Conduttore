"""Acceptance tests for data engineering contracts (H13-H16, H35-H37)."""

from __future__ import annotations

import pytest

from il_conduttore.core import AccessDenied, Conflict, NotFound, ValidationError
from il_conduttore.data import (
    DETECTION_LIMITS,
    ablation_table,
    analyze_dataset_change,
    assert_disjoint_families,
    assert_no_contamination,
    check_partition_use,
    compare_datasets,
    compare_representations,
    dataset_health,
    define_dataset,
    derive_partition,
    detect_prohibited_ancestry,
    detect_recursive_derivation,
    detection_limits,
    discover_matches,
    evaluate_eligibility,
    exclude_matches,
    extract_material,
    find_near_duplicates,
    learning_curve,
    measure_modulation_contribution,
    measured_characteristics,
    partition_source_families,
    protect_partition,
    record_acquisition,
    record_calibration_population,
    record_eligibility,
    record_extraction_failure,
    record_modulation_recipe,
    record_representation,
    record_representation_result,
    record_threshold,
    register_original,
    register_synthetic,
    require_eligible,
    require_extraction_evidence,
    synthetic_report,
    validate_synthetic_use,
)

ALPHA = "il_divino"
BETA = "other_principal"
NEUTRAL_HTML = (
    "<main><section><h1>Fixture heading</h1>"
    "<p>First paragraph with <a href='https://example.org/ref'>a link</a>.</p>"
    "<figure><img src='fixture.png' alt='Neutral diagram'/>"
    "<figcaption>Diagram caption</figcaption></figure>"
    "</section></main>"
)
QA_AXES = {
    "capability": {"reasoning": 0.6, "formatting": 0.4},
    "difficulty": {"hard": 1.0},
    "type": {"instruction": 0.5, "correction": 0.5},
}
SAMPLING = {"strategy": "weighted", "seed": "fixture"}
CURRICULUM = {"stages": ["warmup", "core"]}


def _recipe(store, pid: str, recipe_id: str = "recipe", version: int = 1):
    return record_modulation_recipe(
        store,
        pid,
        recipe_id,
        version=version,
        formats=["instruction", "critique"],
        composition=QA_AXES,
        sampling=SAMPLING,
        curriculum=CURRICULUM,
        transformation=["clean", "projective"],
        negative_examples=["unsupported-claim"],
    )


# -- H13: extraction contract ---------------------------------------------
def test_extraction_preserves_html_structure_regions_captions_layout_and_order(store):
    record = extract_material(
        store,
        ALPHA,
        "extract-html",
        source_id="src-html",
        modality="html",
        content=NEUTRAL_HTML,
        confidence=0.92,
        linked_evidence=["evidence-a", "evidence-b"],
    )
    assert record["status"] == "completed"
    assert record["confidence"] == 0.92
    payload = require_extraction_evidence(store, ALPHA, "extract-html")
    tags = [node["tag"] for node in payload["structure"]]
    assert tags == ["h1", "p", "a", "img", "figcaption"]
    assert [node["order"] for node in payload["structure"]] == [0, 1, 2, 3, 4]
    assert payload["order"] == [0, 1, 2, 3, 4]
    assert [item["tag"] for item in payload["regions"]] == ["main", "section", "figure"]
    assert {item["text"] for item in payload["captions"]} == {
        "Neutral diagram",
        "Diagram caption",
    }
    assert payload["layout"][0]["path"] == "/main/section/h1"
    assert {link["target"] for link in payload["links"]} == {
        "https://example.org/ref",
        "fixture.png",
    }
    assert payload["linked_evidence"] == ["evidence-a", "evidence-b"]
    assert "First paragraph" in payload["structure"][1]["text"]


@pytest.mark.parametrize(
    ("modality", "content"),
    [
        ("text", "Neutral prose for extraction."),
        ("image", {"pixels": [float(index) for index in range(64)]}),
        ("structured", '{"b": 2, "a": [1, 2]}'),
    ],
)
def test_extraction_supports_each_identified_modality(store, modality, content):
    record = extract_material(
        store,
        ALPHA,
        f"extract-{modality}",
        source_id=f"src-{modality}",
        modality=modality,
        content=content,
        confidence=0.8,
        regions=[{"path": "/given", "order": 9}],
        captions=[{"order": 9, "text": "given caption"}],
    )
    assert record["modality"] == modality
    assert record["non_empty"] is True
    payload = require_extraction_evidence(store, ALPHA, f"extract-{modality}")
    assert payload["modality"] == modality
    assert any(region.get("path") == "/given" for region in payload["regions"])
    assert any(caption.get("text") == "given caption" for caption in payload["captions"])


def test_extraction_rejects_unknown_modality_and_invalid_confidence(store):
    with pytest.raises(ValidationError):
        extract_material(
            store, ALPHA, "bad-modality", source_id="s", modality="audio", content=b"x"
        )
    with pytest.raises(ValidationError):
        extract_material(
            store,
            ALPHA,
            "bad-confidence",
            source_id="s",
            modality="text",
            content="ok",
            confidence=1.5,
        )


def test_failed_extraction_and_empty_output_are_never_evidence(store):
    record_extraction_failure(
        store,
        ALPHA,
        "failed-extraction",
        source_id="src-x",
        modality="html",
        error="parse error",
    )
    failed = store.get_record(ALPHA, "extractions", "failed-extraction")
    assert failed["status"] == "failed"
    assert failed["confidence"] == 0.0
    assert failed["output_digest"] is None
    with pytest.raises(ValidationError, match="missing output is never evidence"):
        require_extraction_evidence(store, ALPHA, "failed-extraction")

    extract_material(
        store, ALPHA, "empty-html", source_id="src-empty", modality="html", content="   "
    )
    with pytest.raises(ValidationError, match="missing output is never evidence"):
        require_extraction_evidence(store, ALPHA, "empty-html")
    with pytest.raises(NotFound):
        require_extraction_evidence(store, ALPHA, "never-extracted")


def test_extraction_is_isolated_per_principal(store):
    extract_material(
        store,
        ALPHA,
        "shared-id",
        source_id="src-alpha",
        modality="text",
        content="alpha evidence",
    )
    extract_material(
        store,
        BETA,
        "shared-id",
        source_id="src-beta",
        modality="text",
        content="beta evidence",
    )
    alpha_payload = require_extraction_evidence(store, ALPHA, "shared-id")
    beta_payload = require_extraction_evidence(store, BETA, "shared-id")
    assert alpha_payload["text"] == "alpha evidence"
    assert beta_payload["text"] == "beta evidence"
    with pytest.raises(NotFound):
        require_extraction_evidence(store, BETA, "alpha-only")
    extract_material(
        store, ALPHA, "alpha-only", source_id="src", modality="text", content="only alpha"
    )
    with pytest.raises(NotFound):
        require_extraction_evidence(store, BETA, "alpha-only")
    assert store.list_records(BETA, "extractions")
    assert all(
        record["source_id"].startswith("src-beta")
        for record in store.list_records(BETA, "extractions")
    )


# -- H14: five governed domains and eligibility ---------------------------
def test_five_governed_domains_are_distinct_and_immutable(store):
    domains = ("research", "knowledge", "retrieval", "training", "evaluation")
    for domain in domains:
        define_dataset(
            store,
            ALPHA,
            f"dataset-{domain}",
            domain=domain,
            members=[f"m-{domain}"],
            sources=[f"s-{domain}"],
        )
    assert all(store.has_record(ALPHA, "datasets", f"dataset-{domain}") for domain in domains)
    with pytest.raises(ValidationError):
        define_dataset(store, ALPHA, "bad-domain", domain="scratch", members=["m"])
    with pytest.raises(Conflict):
        define_dataset(store, ALPHA, "dataset-training", domain="research", members=["m"])


def test_eligibility_gates_are_explicit_and_purpose_specific(store):
    define_dataset(
        store,
        ALPHA,
        "train-ds",
        domain="training",
        members=["m1"],
        sources=["s1"],
        composition={"quality": 0.8},
    )
    with pytest.raises(AccessDenied):
        require_eligible(store, ALPHA, "train-ds", "training")
    gates = {
        "membership": True,
        "quality": True,
        "rights": True,
        "contamination": True,
        "protection": True,
    }
    report = evaluate_eligibility(
        store.get_record(ALPHA, "datasets", "train-ds"), "training", gates
    )
    assert report["eligible"] is True
    assert report["domain_allows_purpose"] is True
    missing = evaluate_eligibility(
        store.get_record(ALPHA, "datasets", "train-ds"),
        "training",
        {key: value for key, value in gates.items() if key != "rights"},
    )
    assert missing["eligible"] is False
    assert missing["missing_gates"] == ["rights"]
    blocked = record_eligibility(
        store,
        ALPHA,
        dataset_id="train-ds",
        purpose="training",
        gates={key: value for key, value in gates.items() if key != "contamination"},
        evidence=["audit-1"],
    )
    assert blocked["eligible"] is False
    with pytest.raises(AccessDenied):
        require_eligible(store, ALPHA, "train-ds", "training")
    wrong_domain = evaluate_eligibility(
        store.get_record(ALPHA, "datasets", "train-ds"), "evaluation", gates
    )
    assert wrong_domain["eligible"] is False
    assert wrong_domain["domain_allows_purpose"] is False


def test_acquisition_and_extraction_never_make_material_trainable(store):
    record_acquisition(store, ALPHA, "acq-1", source_id="src-1", modality="text")
    extract_material(
        store, ALPHA, "extract-1", source_id="src-1", modality="text", content="raw text"
    )
    define_dataset(store, ALPHA, "derived", domain="training", members=["src-1"], sources=["src-1"])
    with pytest.raises(AccessDenied):
        require_eligible(store, ALPHA, "derived", "training")
    record_eligibility(
        store,
        ALPHA,
        dataset_id="derived",
        purpose="training",
        gates={},
        evidence=["acq-1"],
    )
    with pytest.raises(AccessDenied):
        require_eligible(store, ALPHA, "derived", "training")


def test_dataset_comparison_covers_five_levels(store):
    define_dataset(
        store,
        ALPHA,
        "left",
        domain="research",
        members=["m1", "m2"],
        sources=["s1", "s2"],
        concepts=["c1"],
        transformations=["t1"],
        composition={"reasoning": 0.4},
        quality={"verified": 0.7},
    )
    define_dataset(
        store,
        ALPHA,
        "right",
        domain="training",
        members=["m2", "m3"],
        sources=["s2", "s3"],
        concepts=["c2"],
        transformations=["t2"],
        composition={"reasoning": 0.6},
        quality={"verified": 0.8},
    )
    comparison = compare_datasets(store, ALPHA, "left", "right")
    levels = comparison["levels"]
    assert set(levels) == {
        "record",
        "source",
        "concept",
        "distribution",
        "transformation",
    }
    assert levels["record"] == {"shared": ["m2"], "left_only": ["m1"], "right_only": ["m3"]}
    assert levels["source"]["right_only"] == ["s3"]
    assert levels["concept"]["left_only"] == ["c1"]
    assert levels["transformation"]["shared"] == []
    assert levels["distribution"]["delta"]["reasoning"] == pytest.approx(0.2)
    assert levels["distribution"]["delta"]["verified"] == pytest.approx(0.1)


# -- H15: modulation, curriculum and representations ----------------------
def test_modulation_recipe_versions_with_formats_axes_curriculum_and_negatives(store):
    recipe = _recipe(store, ALPHA, "curriculum-recipe", version=1)
    assert recipe["formats"] == ["instruction", "critique"]
    assert recipe["version"] == 1
    assert recipe["composition"]["capability"]["reasoning"] == 0.6
    assert recipe["sampling"] == SAMPLING
    assert recipe["curriculum"] == CURRICULUM
    assert recipe["negative_examples"] == ["unsupported-claim"]
    updated = _recipe(store, ALPHA, "curriculum-recipe-v2", version=2)
    assert updated["version"] == 2

    with pytest.raises(ValidationError):
        record_modulation_recipe(
            store,
            ALPHA,
            "bad-axis",
            version=1,
            formats=["instruction"],
            composition={"unknown_axis": {"x": 1.0}},
            sampling=SAMPLING,
            curriculum=CURRICULUM,
            transformation=["t"],
            negative_examples=["n"],
        )
    with pytest.raises(ValidationError):
        record_modulation_recipe(
            store,
            ALPHA,
            "no-negatives",
            version=1,
            formats=["instruction"],
            composition={"capability": {"x": 1.0}},
            sampling=SAMPLING,
            curriculum=CURRICULUM,
            transformation=["t"],
            negative_examples=[],
        )
    with pytest.raises(ValidationError):
        record_modulation_recipe(
            store,
            ALPHA,
            "bad-strategy",
            version=1,
            formats=["instruction"],
            composition={"capability": {"x": 1.0}},
            sampling={"strategy": "random"},
            curriculum=CURRICULUM,
            transformation=["t"],
            negative_examples=["n"],
        )
    with pytest.raises(ValidationError):
        record_modulation_recipe(
            store,
            ALPHA,
            "bad-format",
            version=1,
            formats=["poem"],
            composition={"capability": {"x": 1.0}},
            sampling=SAMPLING,
            curriculum=CURRICULUM,
            transformation=["t"],
            negative_examples=["n"],
        )


def test_representations_require_approved_evidence_and_equal_conditions(store):
    _recipe(store, ALPHA, "recipe")
    define_dataset(store, ALPHA, "base-ds", domain="training", members=["m1"])
    with pytest.raises(AccessDenied):
        record_representation(
            store,
            ALPHA,
            "rep-instruction",
            parent_dataset_id="base-ds",
            format="instruction",
            recipe_id="recipe",
            conditions={"population_id": "pop-1", "objective": "answer", "budget": 10.0},
        )
    record_eligibility(
        store,
        ALPHA,
        dataset_id="base-ds",
        purpose="derivation",
        gates={"provenance": True, "rights": True},
        evidence=["ev-1"],
    )
    conditions = {"population_id": "pop-1", "objective": "answer", "budget": 10.0}
    record_representation(
        store,
        ALPHA,
        "rep-instruction",
        parent_dataset_id="base-ds",
        format="instruction",
        recipe_id="recipe",
        conditions=conditions,
    )
    record_representation(
        store,
        ALPHA,
        "rep-critique",
        parent_dataset_id="base-ds",
        format="critique",
        recipe_id="recipe",
        conditions=conditions,
    )
    record_representation(
        store,
        ALPHA,
        "rep-other-budget",
        parent_dataset_id="base-ds",
        format="critique",
        recipe_id="recipe",
        conditions={**conditions, "budget": 20.0},
    )
    record_representation_result(
        store, ALPHA, "res-i", representation_id="rep-instruction", metric="accuracy", score=0.7
    )
    record_representation_result(
        store, ALPHA, "res-c", representation_id="rep-critique", metric="accuracy", score=0.8
    )
    comparison = compare_representations(store, ALPHA, "rep-instruction", "rep-critique")
    assert comparison["metrics"]["accuracy"]["delta"] == pytest.approx(0.1)
    assert comparison["metrics"]["accuracy"]["higher"] == "rep-critique"
    record_representation_result(
        store, ALPHA, "res-c2", representation_id="rep-other-budget", metric="accuracy", score=0.85
    )
    with pytest.raises(ValidationError, match="equal conditions"):
        compare_representations(store, ALPHA, "rep-instruction", "rep-other-budget")
    define_dataset(store, ALPHA, "other-ds", domain="training", members=["m9"])
    record_eligibility(
        store,
        ALPHA,
        dataset_id="other-ds",
        purpose="derivation",
        gates={"provenance": True, "rights": True},
        evidence=["ev-2"],
    )
    record_representation(
        store,
        ALPHA,
        "rep-other-evidence",
        parent_dataset_id="other-ds",
        format="critique",
        recipe_id="recipe",
        conditions=conditions,
    )
    record_representation_result(
        store,
        ALPHA,
        "res-other",
        representation_id="rep-other-evidence",
        metric="accuracy",
        score=0.9,
    )
    with pytest.raises(ValidationError, match="same approved evidence"):
        compare_representations(store, ALPHA, "rep-instruction", "rep-other-evidence")


# -- H16/H36: quality, contamination, protection, calibration -------------
def test_near_duplicate_detection_is_layered_and_inspectable(store):
    text_matches = find_near_duplicates(
        [
            {"id": "t1", "content": "Neutral Alpha Beta"},
            {"id": "t2", "content": "neutral   alpha beta"},
            {"id": "t3", "content": "completely different material"},
        ],
        modality="text",
        threshold=0.9,
    )
    exact = [match for match in text_matches if {match["left"], match["right"]} == {"t1", "t2"}]
    assert len(exact) == 1
    assert exact[0]["method"] == "exact"
    assert exact[0]["score"] == 1.0
    assert exact[0]["inspectable"]["left_exact"] == exact[0]["inspectable"]["right_exact"]
    assert all(match["right"] != "t3" for match in text_matches)

    grid = [float(index) for index in range(64)]
    altered = list(grid)
    altered[0] = grid[0] + 0.1
    image_matches = find_near_duplicates(
        [
            {"id": "i1", "content": grid},
            {"id": "i2", "content": altered},
        ],
        modality="image",
        threshold=0.9,
    )
    assert image_matches
    assert image_matches[0]["method"] == "perceptual"
    assert image_matches[0]["score"] == 1.0

    semantic_matches = find_near_duplicates(
        [
            {"id": "s1", "content": "calibration population neutral fixture evidence"},
            {"id": "s2", "content": "neutral fixture evidence calibration limits"},
        ],
        modality="text",
        threshold=0.5,
    )
    assert semantic_matches
    assert semantic_matches[0]["method"] in {"semantic", "perceptual"}
    assert semantic_matches[0]["score"] >= 0.5

    with pytest.raises(ValidationError):
        find_near_duplicates([{"id": "x", "content": "a"}], modality="audio", threshold=0.5)
    with pytest.raises(ValidationError):
        find_near_duplicates(
            [{"id": "x", "content": "a"}, {"id": "x", "content": "a"}],
            modality="text",
            threshold=2.0,
        )
    with pytest.raises(ValidationError):
        find_near_duplicates([{"id": "x"}], modality="text", threshold=0.5)


def test_source_families_are_partitioned_before_derivation(store):
    sources = ["source-a", "source-b", "source-c", "source-d"]
    families = partition_source_families(sources, families=2)
    assert families == partition_source_families(sources, families=2)
    assert set(families) == set(sources)
    assert set(families.values()) == {"family-0", "family-1"}
    split = derive_partition(families, eval_families=1)
    assert set(split["train"]) | set(split["eval"]) == set(sources)
    assert not set(split["train"]) & set(split["eval"])
    assert_disjoint_families(families, split["train"], split["eval"])
    with pytest.raises(ValidationError, match="share source families"):
        assert_disjoint_families(families, [split["train"][0]], [split["train"][0]])
    with pytest.raises(ValidationError):
        partition_source_families(sources, families=1)
    with pytest.raises(ValidationError):
        partition_source_families(["dup", "dup"], families=2)


def test_dataset_health_measures_coverage_imbalance_and_disagreement(store):
    report = dataset_health(
        [
            {"id": "r1", "concepts": ["c1"], "label": "yes", "annotations": ["yes", "no"]},
            {"id": "r2", "concepts": ["c2"], "label": "yes", "annotations": ["yes", "yes"]},
            {"id": "r3", "concepts": ["c2"], "label": "no", "annotations": ["no", "maybe"]},
        ],
        expected_concepts=["c1", "c2", "c3"],
    )
    assert report["record_count"] == 3
    assert report["coverage"] == pytest.approx(2 / 3)
    assert report["missing_concepts"] == ["c3"]
    assert report["label_counts"] == {"no": 1, "yes": 2}
    assert report["imbalance"] == pytest.approx(2 / 3)
    assert report["annotation_disagreement"]["mean"] == pytest.approx(1 / 3)
    assert report["annotation_disagreement"]["disputed_records"] == 2
    assert report["annotation_disagreement"]["measured_records"] == 3
    with pytest.raises(ValidationError):
        dataset_health([], expected_concepts=[])
    with pytest.raises(ValidationError):
        dataset_health(["not-an-object"], expected_concepts=["c1"])


def test_evaluation_protection_blocks_protected_uses_and_requires_exclusion_source(store):
    define_dataset(store, ALPHA, "eval-ds", domain="evaluation", members=["e1"])
    protect_partition(store, ALPHA, "eval-part", dataset_id="eval-ds")
    for use in ("generation", "retrieval", "annotation", "tuning", "selection"):
        with pytest.raises(AccessDenied):
            check_partition_use(store, ALPHA, "eval-part", use)
    assert check_partition_use(store, ALPHA, "eval-part", "evaluation")["allowed"] is True

    protect_partition(
        store,
        ALPHA,
        "guarded-part",
        dataset_id="eval-ds",
        exclusion_sources=["overlap-index"],
    )
    with pytest.raises(AccessDenied, match="exclusion source"):
        check_partition_use(store, ALPHA, "guarded-part", "generation")
    guarded = check_partition_use(
        store, ALPHA, "guarded-part", "generation", exclusion_source_available=True
    )
    assert guarded["allowed"] is True
    assert guarded["guarded"] is True
    assert guarded["exclusion_sources"] == ["overlap-index"]

    protect_partition(
        store,
        ALPHA,
        "open-part",
        dataset_id="eval-ds",
        protected=False,
        allowed_uses=["retrieval"],
    )
    assert check_partition_use(store, ALPHA, "open-part", "generation")["allowed"] is True
    protect_partition(
        store,
        ALPHA,
        "allowed-part",
        dataset_id="eval-ds",
        allowed_uses=["retrieval"],
    )
    assert check_partition_use(store, ALPHA, "allowed-part", "retrieval")["allowed"] is True
    with pytest.raises(AccessDenied):
        check_partition_use(store, ALPHA, "allowed-part", "tuning")
    with pytest.raises(ValidationError):
        check_partition_use(store, ALPHA, "eval-part", "unknown-use")
    with pytest.raises(NotFound):
        check_partition_use(store, ALPHA, "missing-part", "generation")


def test_known_prohibited_overlap_is_blocked_with_residual_limits(store):
    define_dataset(store, ALPHA, "train-ds", domain="training", members=["m1"], sources=["s1"])
    define_dataset(store, ALPHA, "eval-ds", domain="evaluation", members=["m2"], sources=["s1"])
    with pytest.raises(ValidationError, match="known prohibited overlap"):
        assert_no_contamination(store, ALPHA, "train-ds", "eval-ds")
    define_dataset(store, ALPHA, "eval-clean", domain="evaluation", members=["m3"], sources=["s3"])
    report = assert_no_contamination(store, ALPHA, "train-ds", "eval-clean")
    assert report["clean"] is True
    assert any(DETECTION_LIMITS["exact"] in item for item in report["residual_limits"])
    assert len(report["residual_limits"]) == len(DETECTION_LIMITS)
    image_limits = detection_limits("image")
    assert DETECTION_LIMITS["perceptual"] in image_limits
    with pytest.raises(ValidationError):
        detection_limits("audio")
    with pytest.raises(NotFound):
        assert_no_contamination(store, ALPHA, "train-ds", "missing-ds")


def test_thresholds_calibrated_on_labelled_population_and_versioned(store):
    samples = [
        {"id": "p1", "label": True, "score": 0.9, "transformation": "clean"},
        {"id": "p2", "label": True, "score": 0.8, "transformation": "clean"},
        {"id": "p3", "label": True, "score": 0.4, "transformation": "noisy"},
        {"id": "p4", "label": True, "score": 0.3, "transformation": "noisy"},
        {"id": "n1", "label": False, "score": 0.6, "transformation": "clean"},
        {"id": "n2", "label": False, "score": 0.2, "transformation": "clean"},
        {"id": "n3", "label": False, "score": 0.1, "transformation": "noisy"},
        {"id": "n4", "label": False, "score": 0.05, "transformation": "noisy"},
    ]
    population = record_calibration_population(
        store,
        ALPHA,
        "cal-pop",
        provider="provider-a",
        modality="text",
        samples=samples,
    )
    assert population["positive_count"] == 4
    assert population["negative_count"] == 4
    with pytest.raises(ValidationError):
        record_calibration_population(
            store,
            ALPHA,
            "no-negatives",
            provider="provider-a",
            modality="text",
            samples=[{"id": "p", "label": True, "score": 0.9}],
        )
    with pytest.raises(ValidationError):
        record_calibration_population(
            store,
            ALPHA,
            "bad-label",
            provider="provider-a",
            modality="text",
            samples=[
                {"id": "p", "label": "yes", "score": 0.9},
                {"id": "n", "label": False, "score": 0.1},
            ],
        )
    with pytest.raises(ValidationError):
        record_calibration_population(
            store,
            ALPHA,
            "bad-modality",
            provider="provider-a",
            modality="audio",
            samples=samples,
        )

    discovery = record_threshold(
        store,
        ALPHA,
        "disc-v1",
        population_id="cal-pop",
        role="discovery",
        version=1,
        threshold=0.3,
    )
    assert discovery["role"] == "discovery"
    assert discovery["provider"] == "provider-a"
    assert discovery["confusion"] == {"tp": 4, "fp": 1, "tn": 3, "fn": 0}
    assert discovery["recall"] == pytest.approx(1.0)
    assert discovery["precision"] == pytest.approx(0.8)
    assert discovery["specificity"] == pytest.approx(0.75)
    assert discovery["false_positive_rate"] == pytest.approx(0.25)
    assert discovery["recall_ci95"] is not None
    assert discovery["recall_ci95"][0] <= 1.0 <= discovery["recall_ci95"][1]
    assert set(discovery["by_transformation"]) == {"clean", "noisy"}
    assert discovery["limits"] == [
        DETECTION_LIMITS["calibration"],
        DETECTION_LIMITS["semantic"],
    ]

    exclusion = record_threshold(
        store,
        ALPHA,
        "excl-v1",
        population_id="cal-pop",
        role="exclusion",
        version=1,
        threshold=0.7,
    )
    assert exclusion["confusion"] == {"tp": 2, "fp": 0, "tn": 4, "fn": 2}
    assert exclusion["recall"] == pytest.approx(0.5)
    assert exclusion["precision"] == pytest.approx(1.0)
    with pytest.raises(ValidationError):
        record_threshold(
            store,
            ALPHA,
            "disc-v1-dup",
            population_id="cal-pop",
            role="discovery",
            version=1,
            threshold=0.4,
        )
    with pytest.raises(ValidationError):
        record_threshold(
            store,
            ALPHA,
            "disc-older",
            population_id="cal-pop",
            role="discovery",
            version=0,
            threshold=0.4,
        )
    record_threshold(
        store,
        ALPHA,
        "disc-v2",
        population_id="cal-pop",
        role="discovery",
        version=2,
        threshold=0.35,
    )
    with pytest.raises(ValidationError):
        record_threshold(
            store,
            ALPHA,
            "bad-role",
            population_id="cal-pop",
            role="production",
            version=1,
            threshold=0.5,
        )
    with pytest.raises(ValidationError):
        measured_characteristics(samples, 1.5)


def test_discovery_and_exclusion_keep_matches_separate_and_inspectable(store):
    samples = [
        {"id": "p1", "label": True, "score": 0.9},
        {"id": "p2", "label": True, "score": 0.4},
        {"id": "n1", "label": False, "score": 0.6},
        {"id": "n2", "label": False, "score": 0.1},
    ]
    record_calibration_population(
        store, ALPHA, "pop", provider="prov", modality="text", samples=samples
    )
    record_threshold(
        store,
        ALPHA,
        "disc",
        population_id="pop",
        role="discovery",
        version=1,
        threshold=0.3,
    )
    record_threshold(
        store,
        ALPHA,
        "excl",
        population_id="pop",
        role="exclusion",
        version=1,
        threshold=0.7,
    )
    candidates = [
        {"id": "match-1", "score": 0.5, "source": "s1"},
        {"id": "match-2", "score": 0.8, "source": "s2"},
    ]
    discovered = discover_matches(store, ALPHA, "disc", candidates)
    assert [item["matched"] for item in discovered] == [True, True]
    assert discovered[0]["inspectable"] == {
        "id": "match-1",
        "score": 0.5,
        "source": "s1",
    }
    excluded = exclude_matches(store, ALPHA, "excl", candidates)
    assert [item["matched"] for item in excluded] == [False, True]
    with pytest.raises(ValidationError):
        exclude_matches(store, ALPHA, "disc", candidates)
    with pytest.raises(ValidationError):
        discover_matches(store, ALPHA, "excl", candidates)
    with pytest.raises(NotFound):
        discover_matches(store, ALPHA, "missing", candidates)
    with pytest.raises(ValidationError):
        discover_matches(store, ALPHA, "disc", [{"id": "x", "score": 2.0}])


# -- H35: synthetic ancestry and governance -------------------------------
def test_synthetic_ancestry_depth_revision_instructions_and_permissions(store):
    original = register_original(
        store,
        ALPHA,
        "orig-1",
        source_id="src-1",
        content="original neutral evidence text",
        permissions=["training", "derivation", "redistribution", "evaluation"],
        partition="part-a",
    )
    assert original["generation_depth"] == 0
    assert original["origin"] == "observed"

    with pytest.raises(ValidationError):
        register_original(
            store,
            ALPHA,
            "orig-dup",
            source_id="src-1",
            content="original neutral evidence text",
            permissions=["derivation"],
            partition="part-a",
        )
    with pytest.raises(ValidationError):
        register_original(
            store,
            ALPHA,
            "orig-no-derive",
            source_id="src-1",
            content="different content",
            permissions=["training"],
            partition="part-a",
        )

    first = register_synthetic(
        store,
        ALPHA,
        "synth-1",
        origin="model_generated",
        parents=["orig-1"],
        instructions="summarise the neutral fixture",
        generator_revision="rev-1",
        permissions=["training", "evaluation", "derivation"],
        partition="part-a",
        content="distinct synthetic summary one",
    )
    assert first["generation_depth"] == 1
    assert first["ancestry"] == ["orig-1"]
    assert first["permissions"] == ["derivation", "evaluation", "training"]
    assert first["instructions"] == "summarise the neutral fixture"
    assert first["generator_revision"] == "rev-1"

    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-missing-instructions",
            origin="model_generated",
            parents=["orig-1"],
            permissions=["training"],
            partition="part-a",
            content="no instructions given",
        )
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-missing-revision",
            origin="model_generated",
            parents=["orig-1"],
            instructions="has instructions",
            permissions=["training"],
            partition="part-a",
            content="no revision given",
        )
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-observed",
            origin="observed",
            parents=["orig-1"],
            permissions=["training"],
            partition="part-a",
            content="observed is not synthetic",
        )
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-orphan",
            origin="model_generated",
            parents=["missing-parent"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="part-a",
            content="orphan content",
        )
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-duplicate-parent",
            origin="model_generated",
            parents=["orig-1"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="part-a",
            content="original neutral evidence text",
        )
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-self",
            origin="model_generated",
            parents=["synth-self"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="part-a",
            content="self cycle content",
        )

    second = register_synthetic(
        store,
        ALPHA,
        "synth-2",
        origin="model_generated",
        parents=["synth-1"],
        instructions="generate a follow-up example",
        generator_revision="rev-2",
        permissions=["training"],
        partition="part-a",
        content="second generation distinct example",
    )
    assert second["generation_depth"] == 2
    assert second["ancestry"] == ["orig-1", "synth-1"]

    converted = register_synthetic(
        store,
        ALPHA,
        "synth-converted",
        origin="deterministic_projection",
        parents=["synth-1"],
        permissions=["training"],
        partition="part-a",
        content="projected distinct synthetic form",
    )
    assert converted["generation_depth"] == 1
    assert converted["ancestry"] == ["orig-1", "synth-1"]

    projected = register_synthetic(
        store,
        ALPHA,
        "synth-projected-original",
        origin="deterministic_projection",
        parents=["orig-1"],
        permissions=["training", "derivation"],
        partition="part-a",
        content="projected distinct original form",
    )
    assert projected["generation_depth"] == 0

    imported = register_synthetic(
        store,
        ALPHA,
        "synth-imported",
        origin="imported_synthetic",
        parents=["orig-1"],
        permissions=["training"],
        partition="part-a",
        content="imported synthetic example",
    )
    assert imported["generation_depth"] is None
    imported_known = register_synthetic(
        store,
        ALPHA,
        "synth-imported-known",
        origin="imported_synthetic",
        parents=["orig-1"],
        permissions=["training"],
        partition="part-a",
        content="imported synthetic known depth",
        generation_depth=3,
    )
    assert imported_known["generation_depth"] == 3
    with pytest.raises(ValidationError):
        register_synthetic(
            store,
            ALPHA,
            "synth-bad-depth",
            origin="model_generated",
            parents=["orig-1"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="part-a",
            content="wrong declared depth",
            generation_depth=5,
        )


def test_synthetic_permission_inheritance_partition_and_protection(store):
    register_original(
        store,
        ALPHA,
        "orig-rich",
        source_id="s1",
        content="rich permission original",
        permissions=["training", "derivation", "redistribution"],
        partition="part-a",
    )
    register_original(
        store,
        ALPHA,
        "orig-narrow",
        source_id="s2",
        content="narrow permission original",
        permissions=["training", "derivation"],
        partition="part-a",
    )
    register_original(
        store,
        ALPHA,
        "orig-other-part",
        source_id="s3",
        content="other partition original",
        permissions=["training", "derivation"],
        partition="part-b",
    )
    with pytest.raises(ValidationError, match="cross-partition"):
        register_synthetic(
            store,
            ALPHA,
            "synth-cross-part",
            origin="model_generated",
            parents=["orig-other-part"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="part-a",
            content="cross partition synthetic",
        )
    with pytest.raises(ValidationError, match="exceed inherited"):
        register_synthetic(
            store,
            ALPHA,
            "synth-excess",
            origin="model_generated",
            parents=["orig-rich", "orig-narrow"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["redistribution"],
            partition="part-a",
            content="excess permission synthetic",
        )
    with pytest.raises(ValidationError, match="exceed inherited"):
        register_synthetic(
            store,
            ALPHA,
            "synth-not-granted",
            origin="model_generated",
            parents=["orig-narrow"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["evaluation"],
            partition="part-a",
            content="not granted synthetic",
        )
    narrowed = register_synthetic(
        store,
        ALPHA,
        "synth-narrowed",
        origin="model_generated",
        parents=["orig-rich", "orig-narrow"],
        instructions="x",
        generator_revision="rev-1",
        permissions=["training"],
        partition="part-a",
        content="narrowed synthetic",
    )
    assert narrowed["permissions"] == ["training"]

    register_original(
        store,
        ALPHA,
        "orig-protected",
        source_id="s4",
        content="protected partition original",
        permissions=["training", "derivation"],
        partition="protected-part",
    )
    define_dataset(store, ALPHA, "eval-ds", domain="evaluation", members=["e1"])
    protect_partition(store, ALPHA, "protected-part", dataset_id="eval-ds")
    with pytest.raises(ValidationError, match="protected partition"):
        register_synthetic(
            store,
            ALPHA,
            "synth-protected",
            origin="model_generated",
            parents=["orig-protected"],
            instructions="x",
            generator_revision="rev-1",
            permissions=["training"],
            partition="protected-part",
            content="protected partition synthetic",
        )


def test_recursive_derivation_and_prohibited_ancestry_are_detected(store):
    register_original(
        store,
        BETA,
        "beta-orig",
        source_id="b1",
        content="beta original content",
        permissions=["training", "derivation"],
        partition="beta-part",
    )
    parent = register_synthetic(
        store,
        BETA,
        "beta-synth",
        origin="model_generated",
        parents=["beta-orig"],
        instructions="x",
        generator_revision="rev-1",
        permissions=["training", "derivation"],
        partition="beta-part",
        content="beta synthetic content",
    )
    assert parent["generation_depth"] == 1
    assert detect_recursive_derivation(store, BETA) == []
    assert detect_prohibited_ancestry(store, BETA) == []

    store.put_record(
        BETA,
        "synthetics",
        "cycle-a",
        {
            "id": "cycle-a",
            "origin": "transformed",
            "parents": ["cycle-b"],
            "ancestry": ["cycle-b"],
            "generation_depth": None,
            "permissions": ["training"],
            "partition": "beta-part",
            "content_digest": "sha256:cycle-a",
            "content": "cycle a",
        },
    )
    store.put_record(
        BETA,
        "synthetics",
        "cycle-b",
        {
            "id": "cycle-b",
            "origin": "transformed",
            "parents": ["cycle-a"],
            "ancestry": ["cycle-a"],
            "generation_depth": None,
            "permissions": ["training"],
            "partition": "beta-part",
            "content_digest": "sha256:cycle-b",
            "content": "cycle b",
        },
    )
    cycles = detect_recursive_derivation(store, BETA)
    assert cycles
    assert any("cycle-a" in cycle and "cycle-b" in cycle for cycle in cycles)

    store.put_record(
        BETA,
        "synthetics",
        "broken-parent",
        {
            "id": "broken-parent",
            "origin": "transformed",
            "parents": ["does-not-exist"],
            "ancestry": ["does-not-exist"],
            "generation_depth": None,
            "permissions": ["training"],
            "partition": "beta-part",
            "content_digest": "sha256:broken",
            "content": "broken",
        },
    )
    issues = detect_prohibited_ancestry(store, BETA)
    assert {
        "synthetic_id": "broken-parent",
        "parent_id": "does-not-exist",
        "reason": "missing_parent",
    } in issues


def test_synthetic_validation_authorisation_diversity_and_report(store):
    register_original(
        store,
        ALPHA,
        "orig-a",
        source_id="s1",
        content="authorised original evidence for comparison",
        permissions=["training", "derivation", "evaluation"],
        partition="part-a",
    )
    register_synthetic(
        store,
        ALPHA,
        "synth-ok",
        origin="model_generated",
        parents=["orig-a"],
        instructions="produce an attributable neutral example",
        generator_revision="rev-1",
        permissions=["training"],
        partition="part-a",
        content="completely different neutral synthetic example",
    )
    validation = validate_synthetic_use(store, ALPHA, "synth-ok", "training")
    assert validation["valid"] is True
    assert validation["reasons"] == []
    with pytest.raises(ValidationError, match="permission_denied"):
        validate_synthetic_use(store, ALPHA, "synth-ok", "evaluation")
    rejected = [
        item
        for item in store.list_records(ALPHA, "synthetic_validations")
        if item["synthetic_id"] == "synth-ok"
    ]
    assert len(rejected) == 2
    assert any("permission_denied:evaluation" in item["reasons"] for item in rejected)

    imported_unknown = register_synthetic(
        store,
        ALPHA,
        "synth-imported-unknown",
        origin="imported_synthetic",
        parents=["orig-a"],
        permissions=["training"],
        partition="part-a",
        content="imported with unknown depth",
    )
    assert imported_unknown["generation_depth"] is None
    with pytest.raises(ValidationError, match="unknown_generation_depth"):
        validate_synthetic_use(store, ALPHA, "synth-imported-unknown", "training")

    store.put_record(
        ALPHA,
        "synthetics",
        "synth-copied",
        {
            "id": "synth-copied",
            "origin": "transformed",
            "parents": ["orig-a"],
            "ancestry": ["orig-a"],
            "generation_depth": 0,
            "permissions": ["training"],
            "partition": "part-a",
            "content": "authorised original evidence for comparison",
            "content_digest": store.get_record(ALPHA, "originals", "orig-a")["content_digest"],
        },
    )
    with pytest.raises(ValidationError, match="duplicate_of_original"):
        validate_synthetic_use(store, ALPHA, "synth-copied", "training")

    report = synthetic_report(store, ALPHA)
    assert report["original_count"] == 1
    assert report["synthetic_count"] == 3
    assert report["by_origin"]["model_generated"] == 1
    assert report["by_generation_depth"]["unknown"] == 1
    assert report["distinct_content_ratio"] == pytest.approx(1.0)
    assert report["accepted_validations"] == 1
    assert report["rejected_validations"] == 3
    assert report["recursive_cycles"] == []
    assert report["prohibited_ancestry"] == []


# -- H37: dataset contribution and ablations ------------------------------
def test_dataset_change_judges_measurable_improvement_with_paired_determinism(store):
    baseline = {"item-a": 0.5, "item-b": 0.6, "item-c": 0.7}
    candidate = {"item-a": 0.6, "item-b": 0.7, "item-c": 0.8}
    improved = analyze_dataset_change(
        store,
        ALPHA,
        "change-improved",
        baseline_id="ds-before",
        candidate_id="ds-after",
        population_id="eval-pop",
        metric="accuracy",
        baseline_results=baseline,
        candidate_results=candidate,
    )
    assert improved["delta"] == pytest.approx(0.1)
    assert improved["wins"] == 3
    assert improved["losses"] == 0
    assert improved["ci95"] == [pytest.approx(0.1), pytest.approx(0.1)]
    assert improved["verdict"] == "improved"
    assert store.has_record(ALPHA, "dataset_changes", "change-improved")

    degraded = analyze_dataset_change(
        store,
        ALPHA,
        "change-degraded",
        baseline_id="ds-before",
        candidate_id="ds-after",
        population_id="eval-pop",
        metric="accuracy",
        baseline_results=candidate,
        candidate_results=baseline,
    )
    assert degraded["verdict"] == "degraded"

    noisy = analyze_dataset_change(
        store,
        ALPHA,
        "change-noisy",
        baseline_id="ds-before",
        candidate_id="ds-after",
        population_id="eval-pop",
        metric="accuracy",
        baseline_results={"item-a": 0.5, "item-b": 0.7},
        candidate_results={"item-a": 0.6, "item-b": 0.6},
    )
    assert noisy["delta"] == pytest.approx(0.0)
    assert noisy["wins"] == 1
    assert noisy["losses"] == 1
    assert noisy["verdict"] == "no_measurable_change"

    small = analyze_dataset_change(
        store,
        ALPHA,
        "change-small",
        baseline_id="ds-before",
        candidate_id="ds-after",
        population_id="eval-pop",
        metric="accuracy",
        baseline_results=baseline,
        candidate_results=candidate,
        min_effect=0.2,
    )
    assert small["verdict"] == "no_measurable_change"

    with pytest.raises(ValidationError, match="same evaluation items"):
        analyze_dataset_change(
            store,
            ALPHA,
            "change-mismatch",
            baseline_id="ds-before",
            candidate_id="ds-after",
            population_id="eval-pop",
            metric="accuracy",
            baseline_results={"item-a": 0.5},
            candidate_results={"item-b": 0.5},
        )


def test_modulation_contribution_is_net_of_acquisition_and_training_cost(store):
    baseline = {"a": 0.5, "b": 0.5}
    treated = {"a": 0.7, "b": 0.7}
    positive = measure_modulation_contribution(
        store,
        ALPHA,
        "contrib-positive",
        baseline_id="base-rep",
        treated_id="treated-rep",
        population_id="fixed-pop",
        metric="accuracy",
        baseline_results=baseline,
        treated_results=treated,
        acquisition_cost=0.05,
        training_cost=0.05,
    )
    assert positive["gross_delta"] == pytest.approx(0.2)
    assert positive["total_cost"] == pytest.approx(0.1)
    assert positive["net_contribution"] == pytest.approx(0.1)
    assert positive["positive"] is True
    negative = measure_modulation_contribution(
        store,
        ALPHA,
        "contrib-negative",
        baseline_id="base-rep",
        treated_id="treated-rep",
        population_id="fixed-pop",
        metric="accuracy",
        baseline_results=baseline,
        treated_results=treated,
        acquisition_cost=0.3,
        training_cost=0.3,
    )
    assert negative["net_contribution"] == pytest.approx(-0.4)
    assert negative["positive"] is False
    with pytest.raises(ValidationError):
        measure_modulation_contribution(
            store,
            ALPHA,
            "contrib-bad-cost",
            baseline_id="base-rep",
            treated_id="treated-rep",
            population_id="fixed-pop",
            metric="accuracy",
            baseline_results=baseline,
            treated_results=treated,
            acquisition_cost=-0.1,
            training_cost=0.0,
        )
    with pytest.raises(ValidationError):
        measure_modulation_contribution(
            store,
            ALPHA,
            "contrib-mismatch",
            baseline_id="base-rep",
            treated_id="treated-rep",
            population_id="fixed-pop",
            metric="accuracy",
            baseline_results={"a": 0.5},
            treated_results=treated,
            acquisition_cost=0.0,
            training_cost=0.0,
        )


def test_subset_and_source_family_ablations_classify_harmful_and_redundant(store):
    base = {"a": 0.8, "b": 0.8}
    table = ablation_table(
        store,
        ALPHA,
        "ablation-1",
        population_id="fixed-pop",
        metric="accuracy",
        base_results=base,
        arms=[
            {
                "arm_id": "without-family-a",
                "description": "source-family ablation",
                "results": {"a": 0.7, "b": 0.7},
            },
            {
                "arm_id": "without-harmful-population",
                "description": "harmful population removal improves result",
                "results": {"a": 0.9, "b": 0.9},
            },
            {
                "arm_id": "without-redundant-population",
                "description": "redundant population removal",
                "results": {"a": 0.8, "b": 0.8},
            },
        ],
        epsilon=0.0,
    )
    assert table["contributing"] == ["without-family-a"]
    assert table["harmful"] == ["without-harmful-population"]
    assert table["redundant"] == ["without-redundant-population"]
    by_arm = {arm["arm_id"]: arm for arm in table["arms"]}
    assert by_arm["without-family-a"]["delta"] == pytest.approx(-0.1)
    assert by_arm["without-harmful-population"]["classification"] == "harmful"
    assert store.get_record(ALPHA, "ablation_studies", "ablation-1")["base_mean"] == pytest.approx(
        0.8
    )
    with pytest.raises(ValidationError):
        ablation_table(
            store,
            ALPHA,
            "ablation-mismatch",
            population_id="fixed-pop",
            metric="accuracy",
            base_results=base,
            arms=[{"arm_id": "bad", "results": {"a": 0.1}}],
        )
    with pytest.raises(ValidationError):
        ablation_table(
            store,
            ALPHA,
            "ablation-dup",
            population_id="fixed-pop",
            metric="accuracy",
            base_results=base,
            arms=[
                {"arm_id": "same", "results": base},
                {"arm_id": "same", "results": base},
            ],
        )
    with pytest.raises(ValidationError):
        ablation_table(
            store,
            ALPHA,
            "ablation-empty",
            population_id="fixed-pop",
            metric="accuracy",
            base_results=base,
            arms=[],
        )


def test_learning_curve_detects_saturation_and_time_to_target(store):
    curve = learning_curve(
        store,
        ALPHA,
        "curve-1",
        dataset_id="ds-v1",
        population_id="fixed-pop",
        metric="accuracy",
        points=[
            {"size": 1600, "score": 0.803},
            {"size": 100, "score": 0.5},
            {"size": 400, "score": 0.8},
            {"size": 200, "score": 0.7},
            {"size": 800, "score": 0.802},
        ],
        epsilon=0.005,
        target_score=0.8,
    )
    assert [point["size"] for point in curve["points"]] == [100, 200, 400, 800, 1600]
    assert curve["gains"] == [
        pytest.approx(0.2),
        pytest.approx(0.1),
        pytest.approx(0.002),
        pytest.approx(0.001),
    ]
    assert curve["saturating"] is True
    assert curve["saturation_size"] == 400
    assert curve["target_size"] == 400
    immature = learning_curve(
        store,
        ALPHA,
        "curve-2",
        dataset_id="ds-v2",
        population_id="fixed-pop",
        metric="accuracy",
        points=[{"size": 100, "score": 0.5}, {"size": 200, "score": 0.8}],
    )
    assert immature["saturating"] is False
    assert immature["saturation_size"] is None
    with pytest.raises(ValidationError):
        learning_curve(
            store,
            ALPHA,
            "curve-short",
            dataset_id="ds-v1",
            population_id="fixed-pop",
            metric="accuracy",
            points=[{"size": 100, "score": 0.5}],
        )
    with pytest.raises(ValidationError):
        learning_curve(
            store,
            ALPHA,
            "curve-dup",
            dataset_id="ds-v1",
            population_id="fixed-pop",
            metric="accuracy",
            points=[{"size": 100, "score": 0.5}, {"size": 100, "score": 0.6}],
        )
