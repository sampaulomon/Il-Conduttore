from __future__ import annotations

import pytest

from il_conduttore.core import Conflict, NotFound, Store, ValidationError, canonical_json
from il_conduttore.research import (
    DECISION_TYPES,
    DISCOVERY_CLASSES,
    MATURITY_LEVELS,
    METHODS,
    AcquisitionAdapter,
    DocumentAdapter,
    ImageAdapter,
    PublicationAdapter,
    ResearchOffice,
    StructuredDataAdapter,
    WebsiteAdapter,
)


def _doc_descriptor(
    source_type: str = "document",
    *,
    identity: str = "doc-1",
    revision: str = "r1",
    date: str = "2026-01-02",
    permissions: list[str] | None = None,
    restrictions: list[str] | None = None,
) -> dict:
    descriptor = {
        "source_type": source_type,
        "identity": identity,
        "revision": revision,
        "date": date,
        "permissions": ["research"] if permissions is None else permissions,
        "restrictions": [] if restrictions is None else restrictions,
    }
    if source_type == "document":
        descriptor["title"] = "Document"
        descriptor["content"] = "sample document text"
    elif source_type == "image":
        descriptor["dimensions"] = [100, 50]
    elif source_type == "publication":
        descriptor["title"] = "Paper"
        descriptor["venue"] = "Journal"
    elif source_type == "website":
        descriptor["url"] = "https://example.test/page"
    elif source_type == "structured_data":
        descriptor["schema"] = "table-v1"
        descriptor["row_count"] = 10
    return descriptor


def _make_source_and_evidence(office: ResearchOffice, pid: str, suffix: str = "1"):
    source_id = f"src-{suffix}"
    evidence_id = f"ev-{suffix}"
    office.acquire_source(pid, source_id, _doc_descriptor(identity=source_id))
    office.register_evidence(
        pid,
        evidence_id,
        source=source_id,
        statement="Observed effect",
        origin="original",
        independence="independent",
        quality="high",
    )
    return source_id, evidence_id


def _make_decision(
    office: ResearchOffice,
    pid: str,
    decision_id: str,
    decision_type: str,
    evidence_ref: str = "ev-1",
    chosen: dict | None = None,
):
    return office.record_decision(
        pid,
        decision_id,
        decision_type=decision_type,
        question=f"Which {decision_type}?",
        chosen=chosen or {"option": f"{decision_type}-a"},
        alternatives=[{"option": f"{decision_type}-b", "reason_rejected": "higher cost"}],
        supporting_evidence=[evidence_ref],
        contradicting_evidence=[],
        confidence=0.7,
        assumptions=["source is valid"],
        scope={"task": "research"},
        reconsideration_conditions=["new evidence"],
        decided_by="lead-researcher",
    )


def _make_investigation(
    office: ResearchOffice,
    pid: str = "alpha",
    *,
    finding_id: str = "finding-1",
    outcome: str = "positive",
    decision_links: dict | None = None,
):
    office.create_programme(
        pid,
        "prog-1",
        title="Corpus aesthetics",
        objectives=["no trained model needed"],
        questions=["what is measured"],
        methods=list(METHODS),
        capabilities=["research"],
    )
    office.create_study(
        pid,
        "study-1",
        programme="prog-1",
        title="Observation study",
        objectives=["observe corpus"],
        questions=["is the effect present"],
        methods=["literature_review", "observation", "corpus_analysis", "comparison"],
        capabilities=["research"],
    )
    office.define_hypothesis(
        pid,
        "hyp-1",
        study="study-1",
        statement="Effect is present",
        controls=["baseline"],
        measures=["frequency"],
        decision_criteria=["frequency above baseline"],
    )
    office.define_protocol(
        pid,
        "proto-1",
        study="study-1",
        hypothesis="hyp-1",
        method="corpus_analysis",
        controls=["baseline"],
        measures=["frequency"],
        decision_criteria=["frequency above baseline"],
        procedure="Count annotated passages",
    )
    source_id, evidence_id = _make_source_and_evidence(office, pid)
    finding = office.record_finding(
        pid,
        finding_id,
        statement="Effect observed in corpus",
        outcome=outcome,
        limits=["small corpus"],
        uncertainty="moderate interval",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        supporting_evidence=[evidence_id],
        contradicting_evidence=[],
        decision_links=decision_links,
        study="study-1",
        method="corpus_analysis",
    )
    return source_id, evidence_id, finding


# -- H09: research programmes and studies --------------------------------


def test_h09_complete_investigation_without_trained_model(store: Store):
    office = ResearchOffice(store)
    source_id, evidence_id, finding = _make_investigation(office)
    assert finding["outcome"] == "positive"
    assert source_id == "src-1" and evidence_id == "ev-1"
    review = office.record_review(
        "alpha",
        "rev-1",
        study="study-1",
        reviewer="reviewer-a",
        verdict="approved",
        notes="protocol and evidence checked",
    )
    assert review["verdict"] == "approved"
    report = office.study_report("alpha", "study-1")
    assert report["complete"] is True
    assert report["reviewed"] is True
    assert report["trained_model_required"] is False
    assert report["outcomes"] == {"positive": 1, "negative": 0, "inconclusive": 0}
    assert [item["id"] for item in report["findings"]] == ["finding-1"]


def test_h09_negative_and_inconclusive_results_are_retained(store: Store):
    office = ResearchOffice(store)
    _source_id, _evidence_id, _finding = _make_investigation(office)
    office.record_finding(
        "alpha",
        "finding-neg",
        statement="Effect not observed",
        outcome="negative",
        limits=["same corpus"],
        uncertainty="low",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        supporting_evidence=["ev-1"],
        study="study-1",
    )
    office.record_finding(
        "alpha",
        "finding-inc",
        statement="Effect inconclusive",
        outcome="inconclusive",
        limits=["small sample"],
        uncertainty="high",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        supporting_evidence=["ev-1"],
        study="study-1",
    )
    office.record_review(
        "alpha",
        "rev-1",
        study="study-1",
        reviewer="reviewer-a",
        verdict="approved",
        notes="retains all outcomes",
    )
    report = office.study_report("alpha", "study-1")
    assert report["outcomes"] == {"positive": 1, "negative": 1, "inconclusive": 1}
    outcomes = {item["id"]: item["outcome"] for item in report["findings"]}
    assert outcomes == {
        "finding-1": "positive",
        "finding-neg": "negative",
        "finding-inc": "inconclusive",
    }


def test_h09_rejects_invalid_methods_and_mismatched_protocols(store: Store):
    office = ResearchOffice(store)
    with pytest.raises(ValidationError):
        office.create_programme(
            "alpha",
            "prog-bad",
            title="Bad",
            objectives=["x"],
            questions=["y"],
            methods=["uncontrolled_magic"],
        )
    _make_investigation(office)
    with pytest.raises(ValidationError):
        office.define_protocol(
            "alpha",
            "proto-bad",
            study="study-1",
            hypothesis="hyp-1",
            method="survey",
            controls=["baseline"],
            measures=["frequency"],
            decision_criteria=["threshold"],
        )
    office.define_hypothesis(
        "alpha",
        "hyp-2",
        study="study-1",
        statement="Second hypothesis",
        controls=["baseline"],
        measures=["frequency"],
        decision_criteria=["threshold"],
    )
    office.create_study(
        "alpha",
        "study-2",
        programme="prog-1",
        title="Second study",
        objectives=["x"],
        questions=["y"],
        methods=["literature_review"],
    )
    with pytest.raises(ValidationError):
        office.define_protocol(
            "alpha",
            "proto-mismatch",
            study="study-2",
            hypothesis="hyp-2",
            method="observation",
            controls=["baseline"],
            measures=["frequency"],
            decision_criteria=["threshold"],
        )
    with pytest.raises(ValidationError):
        office.define_hypothesis(
            "alpha",
            "hyp-no-criteria",
            study="study-1",
            statement="Missing criteria",
            controls=["baseline"],
            measures=["frequency"],
            decision_criteria=[],
        )
    with pytest.raises(NotFound):
        office.create_study(
            "alpha",
            "study-missing",
            programme="prog-unknown",
            title="Missing programme",
            objectives=["x"],
            questions=["y"],
            methods=["literature_review"],
        )
    with pytest.raises(ValidationError):
        office.record_review(
            "alpha",
            "rev-bad",
            study="study-1",
            reviewer="reviewer-a",
            verdict="maybe",
            notes="bad verdict",
        )


# -- H10: source acquisition, citations and evidence ---------------------


def test_h10_acquisition_adapters_cover_all_source_types(store: Store):
    office = ResearchOffice(store)
    adapters = [
        DocumentAdapter(),
        ImageAdapter(),
        PublicationAdapter(),
        WebsiteAdapter(),
        StructuredDataAdapter(),
    ]
    assert {adapter.source_type for adapter in adapters} == {
        "document",
        "image",
        "publication",
        "website",
        "structured_data",
    }
    for index, adapter in enumerate(adapters):
        source_id = f"src-type-{index}"
        record = office.acquire_source(
            "alpha", source_id, _doc_descriptor(adapter.source_type, identity=source_id)
        )
        assert record["source_type"] == adapter.source_type
        assert record["provenance"]["identity"] == source_id
        assert record["provenance"]["revision"] == "r1"
        assert record["provenance"]["date"] == "2026-01-02"
        assert record["provenance"]["permissions"] == ["research"]
        assert record["provenance"]["restrictions"] == []
        assert record["provenance"]["adapter"] == adapter.source_type
    document = office.acquire_source(
        "alpha", "src-content", _doc_descriptor("document", identity="src-content")
    )
    assert document["content_digest"].startswith("sha256:")
    with pytest.raises(ValidationError):
        office.acquire_source("alpha", "src-bad-type", _doc_descriptor("audio"))
    with pytest.raises(ValidationError):
        office.acquire_source(
            "alpha",
            "src-missing-permission",
            {
                key: value
                for key, value in _doc_descriptor(identity="src-missing").items()
                if key != "permissions"
            },
        )
    with pytest.raises(ValidationError):
        office.acquire_source(
            "alpha", "src-bad-permission", _doc_descriptor(permissions=["unlicensed"])
        )
    with pytest.raises(ValidationError):
        office.acquire_source(
            "alpha",
            "src-no-restrictions",
            {
                key: value
                for key, value in _doc_descriptor(identity="src-no-rest").items()
                if key != "restrictions"
            },
        )
    with pytest.raises(ValidationError):
        office.acquire_source(
            "alpha",
            "src-adapter-mismatch",
            _doc_descriptor("image", identity="src-mismatch"),
            adapter=DocumentAdapter(),
        )
    assert isinstance(DocumentAdapter(), AcquisitionAdapter)


def test_h10_citations_address_pages_regions_passages_figures_and_records(store: Store):
    office = ResearchOffice(store)
    office.acquire_source("alpha", "src-1", _doc_descriptor())
    store.put_record("alpha", "datasets", "ds-1", {"id": "ds-1", "kind": "datasets"})
    locators = {
        "cite-page": {"type": "page", "page": 2},
        "cite-region": {"type": "region", "page": 1, "bbox": [0, 0, 10, 10]},
        "cite-passage": {"type": "passage", "passage": "quoted passage"},
        "cite-figure": {"type": "figure", "figure": "fig-2", "page": 3},
        "cite-record": {"type": "record", "kind": "datasets", "id": "ds-1"},
    }
    for citation_id, locator in locators.items():
        record = office.cite_source(
            "alpha", citation_id, source="src-1", locator=locator, quote="evidence"
        )
        assert record["locator"]["type"] == locator["type"]
    with pytest.raises(ValidationError):
        office.cite_source(
            "alpha", "cite-bad-page", source="src-1", locator={"type": "page", "page": 0}
        )
    with pytest.raises(ValidationError):
        office.cite_source("alpha", "cite-bad-region", source="src-1", locator={"type": "region"})
    with pytest.raises(ValidationError):
        office.cite_source("alpha", "cite-bad-type", source="src-1", locator={"type": "paragraph"})
    with pytest.raises(NotFound):
        office.cite_source(
            "alpha", "cite-missing", source="src-missing", locator={"type": "page", "page": 1}
        )
    with pytest.raises(NotFound):
        office.cite_source(
            "alpha",
            "cite-missing-record",
            source="src-1",
            locator={"type": "record", "kind": "datasets", "id": "ds-unknown"},
        )


def test_h10_evidence_separates_original_from_derivative_claims(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    original = store.get_record("alpha", "evidence", "ev-1")
    assert original["origin"] == "original"
    assert original["independence"] == "independent"
    office.register_evidence(
        "alpha",
        "ev-deriv",
        source="src-1",
        statement="Repeated claim in commentary",
        origin="derivative",
        independence="derived",
        quality="low",
        derivative_of="ev-1",
    )
    derivative = store.get_record("alpha", "evidence", "ev-deriv")
    assert derivative["derivative_of"] == "ev-1"
    with pytest.raises(ValidationError):
        office.register_evidence(
            "alpha",
            "ev-bad-deriv",
            source="src-1",
            statement="Derivative claiming independence",
            origin="derivative",
            independence="independent",
            quality="moderate",
            derivative_of="ev-1",
        )
    with pytest.raises(ValidationError):
        office.register_evidence(
            "alpha",
            "ev-no-parent",
            source="src-1",
            statement="Derivative without parent",
            origin="derivative",
            independence="derived",
            quality="moderate",
        )
    with pytest.raises(ValidationError):
        office.register_evidence(
            "alpha",
            "ev-original-parent",
            source="src-1",
            statement="Original with parent",
            origin="original",
            independence="independent",
            quality="high",
            derivative_of="ev-1",
        )
    with pytest.raises(ValidationError):
        office.register_evidence(
            "alpha",
            "ev-bad-quality",
            source="src-1",
            statement="Unknown quality",
            origin="original",
            independence="independent",
            quality="perfect",
        )
    with pytest.raises(NotFound):
        office.register_evidence(
            "alpha",
            "ev-unknown-source",
            source="src-missing",
            statement="Missing source",
            origin="original",
            independence="independent",
            quality="high",
        )


def test_h10_conclusion_traces_supporting_and_contradicting_evidence(store: Store):
    office = ResearchOffice(store)
    _make_investigation(office)
    office.register_evidence(
        "alpha",
        "ev-contra",
        source="src-1",
        statement="Contrary observation",
        origin="original",
        independence="independent",
        quality="moderate",
    )
    office.register_evidence(
        "alpha",
        "ev-deriv",
        source="src-1",
        statement="Derived restatement",
        origin="derivative",
        independence="derived",
        quality="low",
        derivative_of="ev-1",
    )
    office.record_finding(
        "alpha",
        "finding-contested",
        statement="Effect is contested",
        outcome="inconclusive",
        limits=["mixed evidence"],
        uncertainty="high",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        supporting_evidence=["ev-1", "ev-deriv"],
        contradicting_evidence=["ev-contra"],
        study="study-1",
    )
    trace = office.trace_conclusion("alpha", "finding-contested")
    assert trace["status"] == "contested"
    assert trace["contradicted"] is True
    assert trace["supporting_count"] == 2
    assert trace["contradicting_count"] == 1
    assert trace["independent_supporting"] == ["ev-1"]
    assert trace["derivative_supporting"] == ["ev-deriv"]
    assert trace["contradicting_evidence"][0]["id"] == "ev-contra"
    office.record_finding(
        "alpha",
        "finding-supported",
        statement="Effect supported",
        outcome="positive",
        limits=["corpus"],
        uncertainty="moderate",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        supporting_evidence=["ev-1"],
        study="study-1",
    )
    assert office.trace_conclusion("alpha", "finding-supported")["status"] == "supported"
    office.record_finding(
        "alpha",
        "finding-refuted",
        statement="Effect refuted",
        outcome="negative",
        limits=["corpus"],
        uncertainty="moderate",
        populations=["adult"],
        origin_hypotheses=["hyp-1"],
        contradicting_evidence=["ev-contra"],
        study="study-1",
    )
    refuted = office.trace_conclusion("alpha", "finding-refuted")
    assert refuted["status"] == "refuted"
    assert refuted["contradicted"] is True


# -- H11: principal-defined ontologies, claims and contradictions --------


def test_h11_principal_ontology_claims_and_contradictions(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    ontology = office.publish_ontology(
        "alpha",
        "aesthetic",
        "1",
        name="Aesthetic v1",
        concepts=[
            {"id": "tone", "term": "tone", "definition": "emotional colour"},
            {"id": "texture", "term": "texture", "definition": "surface detail"},
        ],
        relationships=[{"source": "tone", "predicate": "modulates", "target": "texture"}],
        terminology=[{"term": "affect", "concept": "tone"}],
    )
    assert ontology["concepts"][0]["definition"] == "emotional colour"
    resolved = office.resolve_term("alpha", "aesthetic", "1", "affect")
    assert resolved["concept"]["id"] == "tone"
    claim = office.record_claim(
        "alpha",
        "claim-1",
        statement="Tone dominates texture",
        ontology="aesthetic",
        ontology_version="1",
        scope={"corpus": "visual"},
        confidence=0.7,
        references=["ev-1"],
        concepts=["tone"],
    )
    assert claim["ontology"] == "aesthetic"
    assert claim["ontology_version"] == "1"
    office.record_claim(
        "alpha",
        "claim-2",
        statement="Texture dominates tone",
        ontology="aesthetic",
        ontology_version="1",
        scope={"corpus": "visual"},
        confidence=0.4,
        references=["ev-1"],
        concepts=["texture"],
        contradicts="claim-1",
    )
    pairs = office.contradictions("alpha")
    assert pairs == [{"claim": "claim-2", "contradicts": "claim-1"}]
    interpreted = office.interpret_claim("alpha", "claim-1")
    assert interpreted["concepts"][0]["definition"] == "emotional colour"
    with pytest.raises(ValidationError):
        office.record_claim(
            "alpha",
            "claim-bad-confidence",
            statement="Bad",
            ontology="aesthetic",
            ontology_version="1",
            scope="visual",
            confidence=1.5,
        )
    with pytest.raises(ValidationError):
        office.record_claim(
            "alpha",
            "claim-bad-concept",
            statement="Bad",
            ontology="aesthetic",
            ontology_version="1",
            scope="visual",
            confidence=0.5,
            concepts=["missing-concept"],
        )
    with pytest.raises(NotFound):
        office.record_claim(
            "alpha",
            "claim-bad-contradiction",
            statement="Bad",
            ontology="aesthetic",
            ontology_version="1",
            scope="visual",
            confidence=0.5,
            contradicts="claim-missing",
        )


def test_h11_ontology_versioning_preserves_historical_interpretation(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    office.publish_ontology(
        "alpha",
        "aesthetic",
        "1",
        concepts=[{"id": "tone", "term": "tone", "definition": "emotional colour"}],
    )
    office.record_claim(
        "alpha",
        "claim-1",
        statement="Tone is primary",
        ontology="aesthetic",
        ontology_version="1",
        scope="visual",
        confidence=0.6,
        references=["ev-1"],
        concepts=["tone"],
    )
    office.publish_ontology(
        "alpha",
        "aesthetic",
        "2",
        supersedes="1",
        concepts=[{"id": "tone", "term": "tone", "definition": "revised brightness relation"}],
    )
    assert (
        office.resolve_term("alpha", "aesthetic", "1", "tone")["concept"]["definition"]
        == "emotional colour"
    )
    assert (
        office.resolve_term("alpha", "aesthetic", "2", "tone")["concept"]["definition"]
        == "revised brightness relation"
    )
    history = office.interpret_claim("alpha", "claim-1")
    assert history["ontology"]["version"] == "1"
    assert history["concepts"][0]["definition"] == "emotional colour"
    versions = office.ontology_versions("alpha", "aesthetic")
    assert [item["version"] for item in versions] == ["1", "2"]
    with pytest.raises(Conflict):
        office.publish_ontology(
            "alpha",
            "aesthetic",
            "1",
            concepts=[{"id": "tone", "term": "tone", "definition": "different"}],
        )
    with pytest.raises(NotFound):
        office.get_ontology("alpha", "aesthetic", "9")
    with pytest.raises(ValidationError):
        office.publish_ontology(
            "alpha",
            "aesthetic",
            "3",
            concepts=[{"id": "tone", "term": "tone", "definition": "x"}],
            relationships=[{"source": "tone", "predicate": "links", "target": "missing"}],
        )
        with pytest.raises(NotFound):
            office.publish_ontology(
                "alpha",
                "aesthetic",
                "3",
                supersedes="missing",
                concepts=[{"id": "tone", "term": "tone", "definition": "x"}],
            )


def test_h11_two_principals_express_different_structures_with_same_contracts(store: Store):
    office = ResearchOffice(store)
    office.publish_ontology(
        "alpha",
        "aesthetic",
        "1",
        concepts=[
            {"id": "tone", "term": "tone", "definition": "emotional colour"},
            {"id": "texture", "term": "texture", "definition": "surface detail"},
        ],
        relationships=[{"source": "tone", "predicate": "modulates", "target": "texture"}],
    )
    office.publish_ontology(
        "beta",
        "aesthetic",
        "1",
        concepts=[
            {"id": "pacing", "term": "pacing", "definition": "rhythm of events"},
            {"id": "novelty", "term": "novelty", "definition": "distance from genre"},
        ],
        relationships=[{"source": "pacing", "predicate": "shapes", "target": "novelty"}],
        terminology=[{"term": "tempo", "concept": "pacing"}],
    )
    alpha_ontology = office.get_ontology("alpha", "aesthetic", "1")
    beta_ontology = office.get_ontology("beta", "aesthetic", "1")
    assert [item["id"] for item in alpha_ontology["concepts"]] == ["tone", "texture"]
    assert [item["id"] for item in beta_ontology["concepts"]] == ["pacing", "novelty"]
    assert alpha_ontology["relationships"] != beta_ontology["relationships"]
    office.record_claim(
        "alpha",
        "claim-alpha",
        statement="Tone leads",
        ontology="aesthetic",
        ontology_version="1",
        scope="visual",
        confidence=0.8,
        concepts=["tone"],
    )
    office.record_claim(
        "beta",
        "claim-beta",
        statement="Pacing leads",
        ontology="aesthetic",
        ontology_version="1",
        scope="narrative",
        confidence=0.6,
        concepts=["pacing"],
    )
    assert office.interpret_claim("alpha", "claim-alpha")["concepts"][0]["id"] == "tone"
    assert office.interpret_claim("beta", "claim-beta")["concepts"][0]["id"] == "pacing"
    with pytest.raises(NotFound):
        office.get_ontology("alpha", "beta-only", "1")


# -- H12: findings, corrections, withdrawal and impact -------------------


def test_h12_finding_fields_and_decision_links(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    decisions = {}
    for decision_type in ("extraction", "dataset", "model", "training", "evaluation"):
        decision_id = f"dec-{decision_type}"
        decisions[decision_type] = decision_id
        _make_decision(office, "alpha", decision_id, decision_type)
    links = {category: [decision_id] for category, decision_id in decisions.items()}
    source_id, evidence_id, finding = _make_investigation(office, decision_links=links)
    assert source_id == "src-1" and evidence_id == "ev-1"
    assert finding["limits"] == ["small corpus"]
    assert finding["uncertainty"] == "moderate interval"
    assert finding["populations"] == ["adult"]
    assert finding["origin_hypotheses"] == ["hyp-1"]
    assert finding["decision_links"] == links
    for decision_id in decisions.values():
        assert office.reconstruct_decision("alpha", decision_id)["chosen"]
    with pytest.raises(ValidationError):
        office.record_finding(
            "alpha",
            "finding-bad-links",
            statement="Bad links",
            outcome="positive",
            limits=["x"],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-1"],
            supporting_evidence=["ev-1"],
            decision_links={"other": ["dec-model"]},
        )
    with pytest.raises(ValidationError):
        office.record_finding(
            "alpha",
            "finding-mismatch-link",
            statement="Wrong decision type",
            outcome="positive",
            limits=["x"],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-1"],
            supporting_evidence=["ev-1"],
            decision_links={"model": ["dec-dataset"]},
        )
    with pytest.raises(ValidationError):
        office.record_finding(
            "alpha",
            "finding-no-limits",
            statement="No limits",
            outcome="positive",
            limits=[],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-1"],
            supporting_evidence=["ev-1"],
        )
    with pytest.raises(ValidationError):
        office.record_finding(
            "alpha",
            "finding-no-evidence",
            statement="No evidence",
            outcome="positive",
            limits=["x"],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-1"],
        )
    with pytest.raises(ValidationError):
        office.record_finding(
            "alpha",
            "finding-bad-outcome",
            statement="Bad outcome",
            outcome="mixed",
            limits=["x"],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-1"],
            supporting_evidence=["ev-1"],
        )
    with pytest.raises(NotFound):
        office.record_finding(
            "alpha",
            "finding-missing-hypothesis",
            statement="Missing hypothesis",
            outcome="positive",
            limits=["x"],
            uncertainty="y",
            populations=["adult"],
            origin_hypotheses=["hyp-missing"],
            supporting_evidence=["ev-1"],
        )


def test_h12_correction_and_supersession_preserve_audit_history(store: Store):
    office = ResearchOffice(store)
    _make_investigation(office)
    corrected = office.correct_finding(
        "alpha",
        "finding-1",
        "finding-2",
        changes={"limits": ["larger corpus"]},
        reason="sample size corrected",
        actor="editor-a",
    )
    assert corrected["supersedes"] == "finding-1"
    assert corrected["correction_of"] == "finding-1"
    assert corrected["limits"] == ["larger corpus"]
    original = store.get_record("alpha", "findings", "finding-1")
    assert original["limits"] == ["small corpus"]
    superseded = office.supersede_finding(
        "alpha",
        "finding-2",
        "finding-3",
        changes={"outcome": "negative", "statement": "Effect not replicated"},
        reason="new contrary evidence",
        actor="editor-b",
    )
    assert superseded["supersedes"] == "finding-2"
    assert superseded["outcome"] == "negative"
    assert store.get_record("alpha", "findings", "finding-2")["outcome"] == "positive"
    history_one = office.audit_history("alpha", "findings", "finding-1")
    assert any(event["type"] == "finding.correction" for event in history_one["events"])
    assert [item["id"] for item in history_one["revisions"]] == ["finding-2"]
    history_two = office.audit_history("alpha", "findings", "finding-2")
    assert any(event["type"] == "finding.supersession" for event in history_two["events"])
    assert [item["id"] for item in history_two["revisions"]] == ["finding-3"]
    assert store.verify_ledger("alpha") is True
    with pytest.raises(ValidationError):
        office.correct_finding(
            "alpha",
            "finding-1",
            "finding-1",
            changes={"limits": ["x"]},
            reason="same id",
        )
    with pytest.raises(NotFound):
        office.supersede_finding(
            "alpha",
            "finding-missing",
            "finding-9",
            changes={"limits": ["x"]},
            reason="missing",
        )


def test_h12_withdrawing_source_impacts_all_dependents(store: Store):
    office = ResearchOffice(store)
    _make_investigation(office)
    store.put_record(
        "alpha",
        "datasets",
        "ds-1",
        {"id": "ds-1", "kind": "datasets", "derived_from": ["finding-1"]},
    )
    store.put_record(
        "alpha", "models", "model-1", {"id": "model-1", "kind": "models", "dataset": "ds-1"}
    )
    store.put_record(
        "alpha",
        "experiments",
        "exp-1",
        {"id": "exp-1", "kind": "experiments", "model": "model-1"},
    )
    store.put_record(
        "alpha",
        "capabilities",
        "cap-1",
        {"id": "cap-1", "kind": "capabilities", "experiment": "exp-1"},
    )
    store.put_record(
        "alpha",
        "artifacts",
        "art-1",
        {"id": "art-1", "kind": "artifacts", "capability": "cap-1"},
    )
    store.put_record(
        "alpha",
        "artifacts",
        "art-direct",
        {"id": "art-direct", "kind": "artifacts", "source": "src-1"},
    )
    withdrawal = office.withdraw_source("alpha", "src-1", reason="licence revoked", actor="steward")
    impact = withdrawal["impact"]
    dependents = {(item["kind"], item["id"]) for item in impact["dependents"]}
    assert {
        ("evidence", "ev-1"),
        ("findings", "finding-1"),
        ("datasets", "ds-1"),
        ("models", "model-1"),
        ("experiments", "exp-1"),
        ("capabilities", "cap-1"),
        ("artifacts", "art-1"),
        ("artifacts", "art-direct"),
    } <= dependents
    assert {
        "evidence",
        "findings",
        "datasets",
        "models",
        "experiments",
        "capabilities",
        "artifacts",
    } <= set(impact["affected_kinds"])
    assert office.is_withdrawn("alpha", "sources", "src-1") is True
    assert store.get_record("alpha", "sources", "src-1")["identity"] == "src-1"
    audit = office.audit_history("alpha", "sources", "src-1")
    assert any(event["type"] == "source.withdrawn" for event in audit["events"])
    assert [item["id"] for item in audit["withdrawals"]] == [withdrawal["id"]]
    assert store.verify_ledger("alpha") is True
    with pytest.raises(Conflict):
        office.withdraw_source("alpha", "src-1", reason="again")
    with pytest.raises(NotFound):
        office.withdraw_source("alpha", "src-missing", reason="missing")
    office.withdraw_finding("alpha", "finding-1", reason="conclusion withdrawn")
    assert office.is_withdrawn("alpha", "findings", "finding-1") is True
    assert store.get_record("alpha", "findings", "finding-1")["outcome"] == "positive"
    assert (
        office.assess_impact("src-1", kind="sources", principal="alpha")["total"] >= impact["total"]
    )


# -- H30: controlled cross-principal learning ---------------------------


def _publish_discovery(office: ResearchOffice, publication_id: str = "pub-1"):
    office.register_discovery(
        "alpha",
        "disc-pub",
        title="Stable checklist",
        summary="A small operational improvement",
        classification="engineering",
        provenance={"study": "study-1", "operator": "alpha"},
        protected={
            "examples": ["secret-example-123"],
            "research_notes": "private-notes-xyz",
        },
    )
    return office.publish_improvement(
        "alpha",
        publication_id,
        discovery="disc-pub",
        title="Shared checklist improvement",
        summary="Transferable checking sequence",
        classification="engineering",
        transferable_object={"kind": "checklist", "steps": ["verify", "record"]},
        scope={"principals": ["beta", "gamma"]},
        permissions=["publication", "research"],
        review={
            "reviewer": "review-board",
            "verdict": "approved",
            "notes": "provenance and scope checked",
        },
    )


def test_h30_discovery_classification_and_publication_contract(store: Store):
    office = ResearchOffice(store)
    for index, classification in enumerate(sorted(DISCOVERY_CLASSES)):
        record = office.register_discovery(
            "alpha",
            f"disc-{index}",
            title=f"{classification} discovery",
            summary="Bounded discovery",
            classification=classification,
            provenance={"study": f"study-{index}"},
        )
        assert record["classification"] == classification
    with pytest.raises(ValidationError):
        office.register_discovery(
            "alpha",
            "disc-bad",
            title="Bad",
            summary="Bad",
            classification="marketing",
            provenance={"study": "x"},
        )
    publication = _publish_discovery(office)
    assert publication["origin_principal"] == "alpha"
    assert publication["permissions"] == ["publication", "research"]
    assert publication["review"]["verdict"] == "approved"
    assert publication["transferable_object"] == {
        "kind": "checklist",
        "steps": ["verify", "record"],
    }
    assert "secret-example-123" not in canonical_json(publication)
    assert store.get_shared_record("publications", "pub-1") == publication
    with pytest.raises(ValidationError):
        office.publish_improvement(
            "alpha",
            "pub-rejected-review",
            discovery="disc-pub",
            title="Rejected",
            summary="Rejected review",
            classification="engineering",
            transferable_object={"kind": "checklist"},
            scope="beta",
            permissions=["publication"],
            review={"reviewer": "review-board", "verdict": "rejected", "notes": "no"},
        )
    with pytest.raises(ValidationError):
        office.publish_improvement(
            "alpha",
            "pub-protected",
            discovery="disc-pub",
            title="Leaks examples",
            summary="Invalid transfer",
            classification="engineering",
            transferable_object={"kind": "checklist", "examples": ["secret-example-123"]},
            scope="beta",
            permissions=["publication"],
            review={"reviewer": "review-board", "verdict": "approved", "notes": "ok"},
        )
    with pytest.raises(ValidationError):
        office.publish_improvement(
            "alpha",
            "pub-no-permission",
            discovery="disc-pub",
            title="No publication permission",
            summary="Invalid permissions",
            classification="engineering",
            transferable_object={"kind": "checklist"},
            scope="beta",
            permissions=["research"],
            review={"reviewer": "review-board", "verdict": "approved", "notes": "ok"},
        )
    with pytest.raises(ValidationError):
        office.publish_improvement(
            "alpha",
            "pub-wrong-class",
            discovery="disc-pub",
            title="Wrong class",
            summary="Classification mismatch",
            classification="domain",
            transferable_object={"kind": "checklist"},
            scope="beta",
            permissions=["publication"],
            review={"reviewer": "review-board", "verdict": "approved", "notes": "ok"},
        )


def test_h30_independent_validation_gate_and_regression_coverage(store: Store):
    office = ResearchOffice(store)
    _publish_discovery(office)
    with pytest.raises(ValidationError):
        office.generalise_improvement("beta", "pub-1")
    with pytest.raises(ValidationError):
        office.record_independent_validation(
            "alpha",
            "val-origin",
            publication="pub-1",
            outcome="improved",
            baseline={"score": 0.4},
            result={"score": 0.7},
            metrics={"delta": 0.3},
            safeguards={"rollback": True},
            isolation_evidence={"no_origin_data": True},
            rollback={"restore": "previous"},
            regression_coverage=["test-beta-benefit"],
        )
    with pytest.raises(ValidationError):
        office.record_independent_validation(
            "beta",
            "val-no-coverage",
            publication="pub-1",
            outcome="improved",
            baseline={"score": 0.4},
            result={"score": 0.7},
            metrics={"delta": 0.3},
            safeguards={"rollback": True},
            isolation_evidence={"no_origin_data": True},
            rollback={"restore": "previous"},
        )
    with pytest.raises(ValidationError):
        office.record_independent_validation(
            "beta",
            "val-no-rollback",
            publication="pub-1",
            outcome="improved",
            baseline={"score": 0.4},
            result={"score": 0.7},
            metrics={"delta": 0.3},
            safeguards={"rollback": True},
            isolation_evidence={"no_origin_data": True},
            rollback="",
            regression_coverage=["test-beta-benefit"],
        )
    validation = office.record_independent_validation(
        "beta",
        "val-1",
        publication="pub-1",
        outcome="improved",
        baseline={"score": 0.4},
        result={"score": 0.7},
        metrics={"delta": 0.3},
        safeguards={"rollback": True},
        isolation_evidence={"no_origin_data": True},
        rollback={"restore": "previous"},
        regression_coverage=["test-beta-benefit"],
    )
    assert validation["principal"] == "beta"
    generalised = office.generalise_improvement("beta", "pub-1")
    assert generalised["publication"] == "pub-1"
    assert generalised["beneficiaries"] == ["beta"]
    assert generalised["regression_coverage"] == ["test-beta-benefit"]
    assert generalised["validations"] == ["val-1"]
    office.record_independent_validation(
        "gamma",
        "val-regressed",
        publication="pub-1",
        outcome="regressed",
        baseline={"score": 0.4},
        result={"score": 0.2},
        metrics={"delta": -0.2},
        safeguards={"rollback": True},
        isolation_evidence={"no_origin_data": True},
        rollback={"restore": "previous"},
    )
    with pytest.raises(ValidationError):
        office.generalise_improvement("beta", "pub-1", generalization_id="gen-2")


def test_h30_improvement_benefits_another_principal_without_protected_transfer(store: Store):
    office = ResearchOffice(store)
    _publish_discovery(office)
    publication = store.get_shared_record("publications", "pub-1")
    assert "secret-example-123" not in canonical_json(publication)
    assert "private-notes-xyz" not in canonical_json(publication)
    adoption = office.adopt_improvement(
        "beta",
        "adopt-1",
        publication="pub-1",
        baseline={"baseline_score": 0.4},
        local_result={"baseline_score": 0.7},
        metrics={"delta": 0.3},
        regression_coverage=["test-beta-benefit"],
    )
    assert adoption["principal"] == "beta"
    assert adoption["origin_principal"] == "alpha"
    assert adoption["local_result"]["baseline_score"] > adoption["baseline"]["baseline_score"]
    assert "secret-example-123" not in canonical_json(adoption)
    assert "private-notes-xyz" not in canonical_json(adoption)
    beta_records = store.list_records("beta", "adoptions")
    assert all("secret-example-123" not in canonical_json(item) for item in beta_records)
    office.record_independent_validation(
        "beta",
        "val-1",
        publication="pub-1",
        outcome="improved",
        baseline={"baseline_score": 0.4},
        result={"baseline_score": 0.7},
        metrics={"delta": 0.3},
        safeguards={"rollback": True},
        isolation_evidence={"no_origin_data": True},
        rollback={"restore": "previous"},
        regression_coverage=["test-beta-benefit"],
    )
    generalised = office.generalise_improvement("beta", "pub-1")
    assert generalised["beneficiaries"] == ["beta"]
    assert generalised["regression_coverage"] == ["test-beta-benefit"]
    with pytest.raises(ValidationError):
        office.adopt_improvement(
            "alpha",
            "adopt-origin",
            publication="pub-1",
            baseline={"baseline_score": 0.4},
            local_result={"baseline_score": 0.5},
        )


# -- H34: attributable research decision ledger --------------------------


def test_h34_decision_reconstructable_for_model_dataset_and_method(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    assert DECISION_TYPES >= {"model", "dataset", "method"}
    for decision_type in ("model", "dataset", "method"):
        decision_id = f"dec-{decision_type}"
        _make_decision(
            office,
            "alpha",
            decision_id,
            decision_type,
            chosen={decision_type: f"{decision_type}-choice"},
        )
        reconstructed = office.reconstruct_decision("alpha", decision_id)
        assert reconstructed["current_id"] == decision_id
        assert reconstructed["status"] == "active"
        assert reconstructed["chosen"] == {decision_type: f"{decision_type}-choice"}
        assert reconstructed["alternatives"][0]["reason_rejected"] == "higher cost"
        assert reconstructed["supporting_evidence"][0]["id"] == "ev-1"
        assert reconstructed["contradicting_evidence"] == []
        assert reconstructed["confidence"] == 0.7
        assert reconstructed["assumptions"] == ["source is valid"]
        assert reconstructed["scope"] == {"task": "research"}
        assert reconstructed["reconsideration_conditions"] == ["new evidence"]
        assert reconstructed["attribution"] == "lead-researcher"

    with pytest.raises(ValidationError):
        office.record_decision(
            "alpha",
            "dec-no-rejection-reason",
            decision_type="model",
            question="Which model?",
            chosen="m1",
            alternatives=[{"option": "m2", "reason_rejected": ""}],
            supporting_evidence=["ev-1"],
            contradicting_evidence=[],
            confidence=0.5,
            assumptions=["a"],
            scope="s",
            reconsideration_conditions=["c"],
            decided_by="lead",
        )
    with pytest.raises(ValidationError):
        office.record_decision(
            "alpha",
            "dec-bad-confidence",
            decision_type="dataset",
            question="Which dataset?",
            chosen="d1",
            alternatives=[{"option": "d2", "reason_rejected": "small"}],
            supporting_evidence=["ev-1"],
            contradicting_evidence=[],
            confidence=2.0,
            assumptions=["a"],
            scope="s",
            reconsideration_conditions=["c"],
            decided_by="lead",
        )
    with pytest.raises(ValidationError):
        office.record_decision(
            "alpha",
            "dec-no-assumptions",
            decision_type="method",
            question="Which method?",
            chosen="m1",
            alternatives=[{"option": "m2", "reason_rejected": "slow"}],
            supporting_evidence=["ev-1"],
            contradicting_evidence=[],
            confidence=0.5,
            assumptions=[],
            scope="s",
            reconsideration_conditions=["c"],
            decided_by="lead",
        )
    with pytest.raises(NotFound):
        office.record_decision(
            "alpha",
            "dec-missing-evidence",
            decision_type="method",
            question="Which method?",
            chosen="m1",
            alternatives=[{"option": "m2", "reason_rejected": "slow"}],
            supporting_evidence=["ev-missing"],
            contradicting_evidence=[],
            confidence=0.5,
            assumptions=["a"],
            scope="s",
            reconsideration_conditions=["c"],
            decided_by="lead",
        )
    with pytest.raises(ValidationError):
        office.record_decision(
            "alpha",
            "dec-no-attribution",
            decision_type="method",
            question="Which method?",
            chosen="m1",
            alternatives=[{"option": "m2", "reason_rejected": "slow"}],
            supporting_evidence=["ev-1"],
            contradicting_evidence=[],
            confidence=0.5,
            assumptions=["a"],
            scope="s",
            reconsideration_conditions=["c"],
            decided_by="",
        )


def test_h34_non_destructive_supersession_keeps_decision_history(store: Store):
    office = ResearchOffice(store)
    _make_source_and_evidence(office, "alpha")
    _make_decision(office, "alpha", "dec-model", "model", chosen={"model": "model-a"})
    superseded = office.supersede_decision(
        "alpha",
        "dec-model",
        "dec-model-2",
        changes={"chosen": {"model": "model-b"}, "decided_by": "lead-2"},
        reason="newer evaluation evidence",
        actor="lead-2",
    )
    assert superseded["supersedes"] == "dec-model"
    assert superseded["chosen"] == {"model": "model-b"}
    old = store.get_record("alpha", "decisions", "dec-model")
    assert old["chosen"] == {"model": "model-a"}
    reconstructed_old = office.reconstruct_decision("alpha", "dec-model")
    assert reconstructed_old["status"] == "superseded"
    assert reconstructed_old["current_id"] == "dec-model-2"
    assert [item["id"] for item in reconstructed_old["chain"]] == [
        "dec-model",
        "dec-model-2",
    ]
    assert reconstructed_old["chosen"] == {"model": "model-b"}
    reconstructed_new = office.reconstruct_decision("alpha", "dec-model-2")
    assert reconstructed_new["status"] == "active"
    audit = office.audit_history("alpha", "decisions", "dec-model")
    assert any(event["type"] == "decision.superseded" for event in audit["events"])
    assert [item["id"] for item in audit["revisions"]] == ["dec-model-2"]
    assert store.verify_ledger("alpha") is True
    with pytest.raises(ValidationError):
        office.supersede_decision(
            "alpha",
            "dec-model",
            "dec-model-3",
            changes={"id": "dec-model-3"},
            reason="identity change",
        )
    with pytest.raises(NotFound):
        office.supersede_decision(
            "alpha",
            "dec-missing",
            "dec-missing-2",
            changes={"chosen": "x"},
            reason="missing",
        )


# -- H43: replication maturity and shared default approval ---------------


def _replication_setup(office: ResearchOffice):
    _make_investigation(office)
    target = {"principal": "alpha", "kind": "findings", "id": "finding-1"}
    requirement = {"principal": "alpha", "kind": "replication_requirements", "id": "req-1"}
    office.define_replication_requirement(
        "alpha",
        "req-1",
        target=target,
        populations=["adult"],
        conditions={"dataset": "corpus-a"},
        criteria=["same protocol and measures"],
        origin_sources=["src-1"],
        origin_run_ids=["run-a-0"],
        origin_identity="alpha",
    )
    return target, requirement


def _replicate(
    office: ResearchOffice,
    pid: str,
    replication_id: str,
    target: dict,
    requirement: dict,
    *,
    outcome: str = "positive",
    scope: str = "original",
    populations: list[str] | None = None,
    conditions: dict | None = None,
    sources: list[str] | None = None,
    run_id: str | None = None,
    identity: str | None = None,
    supersedes: str | None = None,
):
    return office.record_replication(
        pid,
        replication_id,
        target=target,
        requirement=requirement,
        outcome=outcome,
        populations=["adult"] if populations is None else populations,
        conditions={"dataset": "corpus-a"} if conditions is None else conditions,
        scope=scope,
        sources=[f"src-{replication_id}"] if sources is None else sources,
        run_id=f"run-{replication_id}" if run_id is None else run_id,
        identity=identity,
        supersedes=supersedes,
    )


def test_h43_maturity_ladder_and_reviewed_shared_default(store: Store):
    office = ResearchOffice(store)
    target, requirement = _replication_setup(office)
    assert set(MATURITY_LEVELS) == {"E0", "E1", "E2", "E3", "E4", "E5"}
    report = office.replication_report(target)
    assert report["level"] == "E1"
    _replicate(
        office,
        "alpha",
        "rep-a1",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-1",
    )
    assert office.replication_report(target)["level"] == "E2"
    _replicate(
        office,
        "beta",
        "rep-b1",
        target,
        requirement,
        sources=["src-b"],
        run_id="run-b-1",
        identity="beta",
    )
    assert office.replication_report(target)["level"] == "E3"
    _replicate(
        office,
        "beta",
        "rep-b2",
        target,
        requirement,
        scope="extended",
        populations=["older adults"],
        conditions={"dataset": "corpus-b"},
        sources=["src-c"],
        run_id="run-b-2",
        identity="beta",
    )
    assert office.replication_report(target)["level"] == "E4"
    with pytest.raises(ValidationError):
        _replicate(
            office,
            "beta",
            "rep-bad-original",
            target,
            requirement,
            populations=["children"],
            sources=["src-x"],
            run_id="run-b-x",
            identity="beta",
        )
    with pytest.raises(ValidationError):
        _replicate(
            office,
            "beta",
            "rep-bad-extension",
            target,
            requirement,
            scope="extended",
            sources=["src-x"],
            run_id="run-b-y",
            identity="beta",
        )
    with pytest.raises(ValidationError):
        _replicate(
            office,
            "beta",
            "rep-bad-outcome",
            target,
            requirement,
            outcome="ambiguous",
            sources=["src-x"],
            run_id="run-b-z",
            identity="beta",
        )
    approval = office.record_approval(
        "beta",
        "approval-1",
        target=target,
        reviewer="external-reviewer",
        applicability={"populations": ["adult", "older adults"]},
        contrary_outcomes=[],
        permissions=["publication", "research"],
        costs={"review_hours": 2},
        safeguards=["rollback plan"],
        reversal="withdraw shared default",
    )
    assert approval["reviewer"] == "external-reviewer"
    assert office.replication_report(target)["level"] == "E5"
    default = office.approve_shared_default(
        "beta",
        "default-1",
        target=target,
        approval="approval-1",
        scope={"populations": ["adult"]},
    )
    assert default["maturity"] == "E5"
    assert default["origin_principal"] == "alpha"
    assert default["approved_by"] == "beta"
    assert default["approval"] == "approval-1"
    assert [item["id"] for item in office.shared_defaults()] == ["default-1"]


def test_h43_single_principal_success_cannot_create_default(store: Store):
    office = ResearchOffice(store)
    target, requirement = _replication_setup(office)
    _replicate(
        office,
        "alpha",
        "rep-a1",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-1",
    )
    report = office.replication_report(target)
    assert report["level"] == "E2"
    assert report["independent_principals"] == []
    with pytest.raises(ValidationError):
        office.record_approval(
            "beta",
            "approval-1",
            target=target,
            reviewer="external-reviewer",
            applicability="adult",
            contrary_outcomes=[],
            permissions=["publication"],
            costs="bounded",
            safeguards=["rollback"],
            reversal="withdraw",
        )
    with pytest.raises(NotFound):
        office.approve_shared_default(
            "beta", "default-1", target=target, approval="approval-missing"
        )
    assert office.shared_defaults() == []


def test_h43_duplicate_source_renamed_principal_and_repeated_run_are_not_independent(
    store: Store,
):
    office = ResearchOffice(store)
    target, requirement = _replication_setup(office)
    _replicate(
        office,
        "alpha",
        "rep-a1",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-1",
    )
    _replicate(
        office,
        "beta",
        "rep-dup-source",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-b-dup",
        identity="beta",
    )
    _replicate(
        office,
        "beta",
        "rep-renamed",
        target,
        requirement,
        sources=["src-2"],
        run_id="run-b-renamed",
        identity="alpha",
    )
    _replicate(
        office,
        "beta",
        "rep-repeated-run",
        target,
        requirement,
        sources=["src-3"],
        run_id="run-a-0",
        identity="beta",
    )
    report = office.replication_report(target)
    assert report["level"] == "E2"
    assert report["independent_principals"] == []
    reasons = {
        item["id"]: (item["independent"], item["independence_reason"])
        for item in report["outcomes"]
    }
    assert reasons["rep-dup-source"] == (False, "duplicated_source")
    assert reasons["rep-renamed"] == (False, "renamed_principal")
    assert reasons["rep-repeated-run"] == (False, "repeated_run")
    _replicate(
        office,
        "beta",
        "rep-valid",
        target,
        requirement,
        sources=["src-4"],
        run_id="run-b-valid",
        identity="beta",
    )
    assert office.replication_report(target)["level"] == "E3"
    assert office.replication_report(target)["independent_principals"] == ["beta"]


def test_h43_retains_contradictory_inconclusive_invalid_and_superseded_outcomes(
    store: Store,
):
    office = ResearchOffice(store)
    target, requirement = _replication_setup(office)
    _replicate(
        office,
        "alpha",
        "rep-a1",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-1",
    )
    _replicate(
        office,
        "alpha",
        "rep-a-old",
        target,
        requirement,
        outcome="inconclusive",
        sources=["src-1"],
        run_id="run-a-old",
    )
    _replicate(
        office,
        "alpha",
        "rep-a-new",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-new",
        supersedes="rep-a-old",
    )
    _replicate(
        office,
        "beta",
        "rep-b-negative",
        target,
        requirement,
        outcome="negative",
        sources=["src-b-neg"],
        run_id="run-b-neg",
        identity="beta",
    )
    _replicate(
        office,
        "beta",
        "rep-b-invalid",
        target,
        requirement,
        outcome="invalid",
        sources=["src-b-inv"],
        run_id="run-b-inv",
        identity="beta",
    )
    report = office.replication_report(target)
    outcomes = {item["id"]: item for item in report["outcomes"]}
    assert outcomes["rep-a-old"]["outcome"] == "inconclusive"
    assert outcomes["rep-a-old"]["superseded"] is True
    assert outcomes["rep-a-new"]["outcome"] == "positive"
    assert outcomes["rep-a-new"]["superseded"] is False
    assert outcomes["rep-b-negative"]["outcome"] == "negative"
    assert outcomes["rep-b-invalid"]["outcome"] == "invalid"
    assert report["contradictory_outcomes"] == ["rep-b-negative"]
    assert report["level"] == "E2"
    assert store.get_record("alpha", "replications", "rep-a-old")["outcome"] == "inconclusive"
    assert store.get_record("beta", "replications", "rep-b-negative")["outcome"] == "negative"


def test_h43_unapproved_e4_result_cannot_become_shared_default(store: Store):
    office = ResearchOffice(store)
    target, requirement = _replication_setup(office)
    _replicate(
        office,
        "alpha",
        "rep-a1",
        target,
        requirement,
        sources=["src-1"],
        run_id="run-a-1",
    )
    _replicate(
        office,
        "beta",
        "rep-b1",
        target,
        requirement,
        sources=["src-b"],
        run_id="run-b-1",
        identity="beta",
    )
    _replicate(
        office,
        "beta",
        "rep-b2",
        target,
        requirement,
        scope="extended",
        populations=["older adults"],
        conditions={"dataset": "corpus-b"},
        sources=["src-c"],
        run_id="run-b-2",
        identity="beta",
    )
    report = office.replication_report(target)
    assert report["level"] == "E4"
    assert report["approval"] is None
    assert office.shared_defaults() == []
    with pytest.raises(NotFound):
        office.approve_shared_default(
            "beta", "default-1", target=target, approval="approval-missing"
        )
    with pytest.raises(ValidationError):
        office.record_approval(
            "alpha",
            "approval-origin",
            target=target,
            reviewer="external-reviewer",
            applicability="adult",
            contrary_outcomes=[],
            permissions=["publication"],
            costs="bounded",
            safeguards=["rollback"],
            reversal="withdraw",
        )
    with pytest.raises(ValidationError):
        office.record_approval(
            "beta",
            "approval-origin-reviewer",
            target=target,
            reviewer="alpha",
            applicability="adult",
            contrary_outcomes=[],
            permissions=["publication"],
            costs="bounded",
            safeguards=["rollback"],
            reversal="withdraw",
        )
    with pytest.raises(ValidationError):
        office.record_approval(
            "beta",
            "approval-no-safeguards",
            target=target,
            reviewer="external-reviewer",
            applicability="adult",
            contrary_outcomes=[],
            permissions=["publication"],
            costs="bounded",
            safeguards=[],
            reversal="withdraw",
        )
    office.record_approval(
        "beta",
        "approval-1",
        target=target,
        reviewer="external-reviewer",
        applicability="adult",
        contrary_outcomes=[],
        permissions=["publication"],
        costs="bounded",
        safeguards=["rollback"],
        reversal="withdraw",
    )
    assert office.replication_report(target)["level"] == "E5"
    with pytest.raises(ValidationError):
        office.approve_shared_default("alpha", "default-1", target=target, approval="approval-1")
    default = office.approve_shared_default(
        "beta", "default-1", target=target, approval="approval-1"
    )
    assert default["approval"] == "approval-1"
    assert [item["id"] for item in office.shared_defaults()] == ["default-1"]
