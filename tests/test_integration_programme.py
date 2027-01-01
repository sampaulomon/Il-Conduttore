"""Tests for the web-interface integration programme (area Integration).

Covers task intake/status/cancellation, generated source, isolated previews,
verification adapters, bounded correction, final delivery, provider audit
support, cross-repo compatibility, integrated release manifests, acceptance
scenarios, the four-configuration comparison harness, rollback drills and the
G5/private-beta readiness checklist.
"""

from __future__ import annotations

import pytest

from il_conduttore import integration as ig
from il_conduttore import release
from il_conduttore.artifacts import ArtifactRegistry
from il_conduttore.core import (
    AccessDenied,
    Conflict,
    NotFound,
    Store,
    ValidationError,
)
from il_conduttore.principals import web_interface_manifest_draft

PID = "demo"
ALICE = "alice"
BOB = "bob"
ORIGIN = "https://preview.example.test"
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _brief(**overrides):
    brief = {
        "title": "Landing page",
        "objective": "Present the product and collect signup interest.",
        "audience": "Prospective customers.",
        "required_interactions": [
            {
                "id": "signup",
                "description": "Primary CTA opens the signup form.",
                "criteria": "A labelled form is revealed when the CTA is activated.",
            },
            {
                "id": "pricing",
                "description": "Billing toggle updates displayed prices.",
                "criteria": "Every price label updates when annual billing is chosen.",
            },
        ],
        "viewports": [
            {"id": "mobile", "width": 375, "height": 812},
            {"id": "desktop", "width": 1440, "height": 900},
        ],
        "accessibility": {
            "standard": "WCAG 2.2 AA",
            "requirements": [
                {"id": "contrast", "description": "AA contrast ratios are met."},
                {"id": "keyboard", "description": "Controls are keyboard reachable."},
            ],
        },
        "budget": {"max_attempts": 2, "max_cost": 1.0},
    }
    brief.update(overrides)
    return brief


def _files(label="App"):
    return {
        "index.html": f"<!doctype html><title>{label}</title><main><h1>{label}</h1></main>",
        "styles.css": "body { font-family: sans-serif; }",
    }


def _boundary(**overrides):
    boundary = {
        "control_plane_identity": "control-plane",
        "execution_identity": "preview-sandbox",
        "control_plane_origin": "https://control.example.test",
        "preview_origin": ORIGIN,
        "credentials": [],
        "sandboxed": True,
        "read_only": True,
        "network_egress": "denied",
    }
    boundary.update(overrides)
    return boundary


def _participants(store: Store):
    if not store.has_record(PID, ig.PARTICIPANT_KIND, ALICE):
        ig.register_participant(
            store,
            PID,
            ALICE,
            display_name="Alice",
            scopes=["task:submit", "task:cancel", "task:view"],
            approved_by="ops",
        )
    if not store.has_record(PID, ig.PARTICIPANT_KIND, BOB):
        ig.register_participant(
            store,
            PID,
            BOB,
            display_name="Bob",
            scopes=["task:view"],
            approved_by="ops",
        )


def _adapters(state=None):
    state = state if state is not None else {}

    def preview(request):
        status = state.get("preview_status", "passed")
        return {
            "status": status,
            "url": f"{request['origin']}/{request['task_id']}/{request['revision']}",
            "evidence": (
                {"rendered_files": len(request["files"])}
                if status == "passed"
                else {"error": "preview render failed"}
            ),
        }

    def functional(request):
        results = []
        fail_remaining = state.get("pending_functional_failures", 0)
        failed_this_call = False
        for index, interaction in enumerate(request["interactions"]):
            passed = True
            evidence = {"steps": ["activate", "assert"]}
            if index == 0 and fail_remaining > 0:
                passed = False
                evidence = {"error": "signup form not revealed"}
                failed_this_call = True
            results.append(
                {
                    "interaction_id": interaction["id"],
                    "passed": passed,
                    "evidence": evidence,
                }
            )
        if failed_this_call:
            state["pending_functional_failures"] = fail_remaining - 1
        return {"results": results}

    def responsive(request):
        results = []
        for index, viewport in enumerate(request["viewports"]):
            failed = bool(state.get("fail_responsive")) and index == 0
            results.append(
                {
                    "viewport_id": viewport["id"],
                    "width": viewport["width"],
                    "height": viewport["height"],
                    "status": "failed" if failed else "passed",
                    "evidence": {"screenshot": f"{viewport['id']}.png"},
                    "findings": (
                        [{"rule": "overflow", "message": "Content overflows viewport"}]
                        if failed
                        else []
                    ),
                }
            )
        return {"viewports": results}

    def accessibility(request):
        results = []
        for index, requirement in enumerate(request["requirements"]):
            failed = bool(state.get("fail_accessibility")) and index == 0
            results.append(
                {
                    "requirement_id": requirement["id"],
                    "status": "failed" if failed else "passed",
                    "findings": (
                        [
                            {
                                "severity": "error",
                                "rule": "color-contrast",
                                "message": "Insufficient contrast",
                                "evidence": {"ratio": 2.1},
                            }
                        ]
                        if failed
                        else [{"severity": "info", "rule": "checked", "message": "No issues"}]
                    ),
                }
            )
        return {"results": results}

    return ig.ApplicationAdapters(
        preview_boundary=_boundary(),
        preview=preview,
        functional=functional,
        responsive=responsive,
        accessibility=accessibility,
    )


def _prepared(store: Store, *, task_id="task-1", revision="r1"):
    _participants(store)
    ig.submit_design_brief(store, PID, task_id=task_id, user_id=ALICE, brief=_brief())
    ig.collect_generated_source(store, PID, task_id=task_id, revision=revision, files=_files())
    adapters = _adapters()
    ig.integrate_browser_preview(
        store,
        PID,
        preview_id=f"pv-{task_id}-{revision}",
        task_id=task_id,
        revision=revision,
        origin=ORIGIN,
        boundary=_boundary(),
        adapter=adapters.preview,
    )
    return adapters


def _run_workflow(store: Store, task_id: str, *, state=None, refine=None, auth=None):
    _participants(store)
    return ig.run_application_workflow(
        store,
        PID,
        task_id=task_id,
        user_id=ALICE,
        brief=_brief(),
        files=_files(),
        revision="r1",
        adapters=_adapters(state),
        refine_adapter=refine,
        refine_authorization=auth,
    )


def _release_fixture(store: Store):
    components = {
        "harness": "1.0.0",
        "schemas": {"design_sample": "1.0.0"},
        "adapters": {"collect": "1.0.0"},
    }
    band = {"platform": "darwin-arm64"}
    release.register_principal(
        store, "web", version="1.0.0", components=components, environment=band
    )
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
    verification = release.record_verification(
        store, "r2", verifier="release-bot", evidence_refs=["evid-verify"]
    )
    release.adopt_release(
        store,
        "web",
        "r2",
        verification_id=verification["verification_id"],
        approved_by="lead",
        evidence_refs=["evid-adopt"],
        deployment_id="deploy-2",
        monitoring={"metric": "latency", "window": "24h"},
        rollback_to="r1",
    )


def _outcome(
    store: Store,
    *,
    outcome_id: str,
    configuration: str,
    task_id: str,
    passed: int,
    total: int = 10,
    cost: float,
    delivery_id: str | None = None,
):
    direct = configuration.startswith("direct_")
    return ig.record_workflow_outcome(
        store,
        PID,
        outcome_id=outcome_id,
        configuration=configuration,
        task_id=task_id,
        source={"reference": f"source-{task_id}", "digest": DIGEST_A},
        verification={"passed": passed, "total": total},
        resources={"cost": cost, "tokens": 0, "latency_s": 0.0},
        evidence_refs=[f"ev-{outcome_id}"],
        harness=None if direct else {"reference": "harness-1", "digest": DIGEST_B},
        independent_of_harness=direct,
        delivery_id=delivery_id,
    )


# ---------------------------------------------------------------------------
# Intake, status and cancellation
# ---------------------------------------------------------------------------
def test_design_brief_validation_and_authorized_submission(store):
    _participants(store)
    submitted = ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=_brief())
    assert submitted["user_id"] == ALICE
    assert submitted["brief"]["required_interactions"][0]["id"] == "signup"
    assert ig.get_task_status(store, PID, "task-1")["status"] == "queued"

    again = ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=_brief())
    assert again == submitted
    changed = _brief(title="Different title")
    with pytest.raises(Conflict):
        ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=changed)

    with pytest.raises(AccessDenied):
        ig.submit_design_brief(store, PID, task_id="task-bob", user_id=BOB, brief=_brief())
    with pytest.raises(AccessDenied):
        ig.submit_design_brief(store, PID, task_id="task-ghost", user_id="ghost", brief=_brief())
    ig.register_participant(
        store,
        PID,
        "inactive",
        display_name="Inactive",
        scopes=["task:submit"],
        approved_by="ops",
        active=False,
    )
    with pytest.raises(AccessDenied):
        ig.submit_design_brief(
            store, PID, task_id="task-inactive", user_id="inactive", brief=_brief()
        )

    bad_briefs = [
        _brief(extra="field"),
        _brief(title=" "),
        _brief(required_interactions=[]),
        _brief(required_interactions=[{"id": "signup"}]),
        _brief(
            required_interactions=[
                {"id": "dup", "description": "a", "criteria": "b"},
                {"id": "dup", "description": "c", "criteria": "d"},
            ]
        ),
        _brief(viewports=[{"id": "phone", "width": 0, "height": 800}]),
        _brief(accessibility={"requirements": []}),
        _brief(budget={"max_attempts": -1, "max_cost": 1.0}),
    ]
    for bad in bad_briefs:
        with pytest.raises(ValidationError):
            ig.submit_design_brief(store, PID, task_id="task-bad", user_id=ALICE, brief=bad)


def test_task_state_machine_cancellation_and_failure_reporting(store):
    _participants(store)
    ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=_brief())
    state = ig.transition_task_status(
        store, PID, "task-1", "running", detail="started", actor="harness"
    )
    assert [entry["status"] for entry in state["history"]] == ["queued", "running"]
    with pytest.raises(AccessDenied):
        ig.cancel_task(store, PID, task_id="task-1", user_id="stranger")
    with pytest.raises(AccessDenied):
        ig.cancel_task(store, PID, task_id="task-1", user_id=BOB)
    cancelled = ig.cancel_task(
        store, PID, task_id="task-1", user_id=ALICE, reason="user changed mind"
    )
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancellation"]["cancelled_by"] == ALICE
    assert ig.cancel_task(store, PID, task_id="task-1", user_id=ALICE)["status"] == "cancelled"
    report = ig.task_outcome_report(store, PID, "task-1")
    assert report["status"] == "cancelled"
    assert report["outcome"]["kind"] == "cancelled"
    assert report["outcome"]["reason"] == "user changed mind"
    with pytest.raises(Conflict):
        ig.record_task_failure(
            store,
            PID,
            task_id="task-1",
            classification="internal_error",
            detail="too late",
        )

    ig.submit_design_brief(store, PID, task_id="task-2", user_id=ALICE, brief=_brief())
    with pytest.raises(ValidationError):
        ig.transition_task_status(store, PID, "task-2", "completed")
    failed = ig.record_task_failure(
        store,
        PID,
        task_id="task-2",
        classification="preview_failed",
        detail="preview returned 500",
        retryable=True,
    )
    assert failed["failure"]["guidance"].startswith("Fix preview rendering")
    report2 = ig.task_outcome_report(store, PID, "task-2")
    assert report2["outcome"]["kind"] == "failure"
    assert report2["outcome"]["classification"] == "preview_failed"
    assert report2["outcome"]["retryable"] is True
    with pytest.raises(ValidationError):
        ig.record_task_failure(
            store,
            PID,
            task_id="task-3",
            classification="made_up",
            detail="x",
        )

    ig.submit_design_brief(store, PID, task_id="task-3", user_id=ALICE, brief=_brief())
    queued_report = ig.task_outcome_report(store, PID, "task-3")
    assert queued_report["outcome"]["kind"] == "queued"
    assert "cancel" in queued_report["allowed_actions"]
    ig.cancel_task(store, PID, task_id="task-3", user_id=ALICE)
    with pytest.raises(Conflict):
        ig.record_task_failure(
            store,
            PID,
            task_id="task-3",
            classification="internal_error",
            detail="too late",
        )


# ---------------------------------------------------------------------------
# Generated source and isolated previews
# ---------------------------------------------------------------------------
def test_generated_source_is_immutable_and_readable(store):
    _participants(store)
    ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=_brief())
    source = ig.collect_generated_source(
        store,
        PID,
        task_id="task-1",
        revision="r1",
        files={"z.txt": "last", "index.html": "<h1>Hello</h1>"},
    )
    assert [entry["path"] for entry in source["files"]] == ["index.html", "z.txt"]
    assert len(source["artifact_ids"]) == 2
    assert ig.read_generated_file(store, PID, "task-1", "r1", "index.html") == b"<h1>Hello</h1>"
    again = ig.collect_generated_source(
        store,
        PID,
        task_id="task-1",
        revision="r1",
        files={"index.html": "<h1>Hello</h1>", "z.txt": "last"},
    )
    assert again["content_digest"] == source["content_digest"]
    with pytest.raises(Conflict):
        ig.collect_generated_source(
            store,
            PID,
            task_id="task-1",
            revision="r1",
            files={"index.html": "<h1>Changed</h1>"},
        )
    registry = ArtifactRegistry(store, PID)
    manifest = registry.get(source["files"][0]["artifact_id"])
    assert manifest["byte_digest"] == source["files"][0]["byte_digest"]
    assert registry.verify(manifest["artifact_id"])["valid"] is True
    binary = ig.collect_generated_source(
        store,
        PID,
        task_id="task-1",
        revision="r2",
        files={"image.png": b"\x89PNG\r\n", "app.js": "console.log('ok');"},
    )
    assert ig.read_generated_file(store, PID, "task-1", "r2", "image.png") == b"\x89PNG\r\n"
    media_by_path = {entry["path"]: entry["media_type"] for entry in binary["files"]}
    assert media_by_path == {
        "app.js": "text/javascript",
        "image.png": "image/png",
    }

    with pytest.raises(ValidationError):
        ig.collect_generated_source(store, PID, task_id="task-1", revision="r3", files={})
    for unsafe in ("/etc/passwd", "../secret", "a//b", "a/./b"):
        with pytest.raises(ValidationError):
            ig.collect_generated_source(
                store, PID, task_id="task-1", revision="r4", files={unsafe: "x"}
            )
    with pytest.raises(NotFound):
        ig.read_generated_file(store, PID, "task-1", "r1", "missing.txt")
    with pytest.raises(NotFound):
        ig.get_generated_source(store, PID, "task-1", "r9")


def test_preview_isolation_checks_and_integration(store):
    isolated = ig.evaluate_preview_isolation(_boundary())
    assert isolated["isolated"] is True
    assert isolated["violations"] == []
    bad = ig.evaluate_preview_isolation(
        _boundary(
            execution_identity="control-plane",
            preview_origin="https://control.example.test",
            credentials=["control-token"],
            sandboxed=False,
            read_only=False,
            network_egress="allowed",
        )
    )
    assert bad["isolated"] is False
    assert set(bad["violations"]) == {
        "distinct_identity",
        "distinct_origin",
        "no_control_plane_credentials",
        "sandboxed",
        "read_only",
        "network_restricted",
    }
    with pytest.raises(ValidationError):
        ig.evaluate_preview_isolation(_boundary(network_egress="maybe"))
    with pytest.raises(ValidationError):
        ig.evaluate_preview_isolation(_boundary(sandboxed="yes"))

    _participants(store)
    ig.submit_design_brief(store, PID, task_id="task-1", user_id=ALICE, brief=_brief())
    ig.collect_generated_source(store, PID, task_id="task-1", revision="r1", files=_files())
    adapters = _adapters()
    preview = ig.integrate_browser_preview(
        store,
        PID,
        preview_id="pv-1",
        task_id="task-1",
        revision="r1",
        origin=ORIGIN,
        boundary=_boundary(),
        adapter=adapters.preview,
    )
    assert preview["status"] == "passed"
    assert preview["isolation"]["isolated"] is True
    assert preview["evidence"] == {"rendered_files": 2}
    assert ig.get_preview(store, PID, "pv-1") == preview

    with pytest.raises(ValidationError):
        ig.integrate_browser_preview(
            store,
            PID,
            preview_id="pv-2",
            task_id="task-1",
            revision="r1",
            origin="https://wrong.example.test",
            boundary=_boundary(),
            adapter=adapters.preview,
        )
    with pytest.raises(ValidationError):
        ig.integrate_browser_preview(
            store,
            PID,
            preview_id="pv-3",
            task_id="task-1",
            revision="r1",
            origin=ORIGIN,
            boundary=_boundary(sandboxed=False),
            adapter=adapters.preview,
        )

    def failing_preview(request):
        return {
            "status": "failed",
            "url": "https://preview.example.test/failed",
            "evidence": {"error": "boom"},
        }

    failed = ig.integrate_browser_preview(
        store,
        PID,
        preview_id="pv-failed",
        task_id="task-1",
        revision="r1",
        origin=ORIGIN,
        boundary=_boundary(),
        adapter=failing_preview,
    )
    assert failed["status"] == "failed"


# ---------------------------------------------------------------------------
# Verification adapters
# ---------------------------------------------------------------------------
def test_functional_verification_checks_coverage_and_failures(store):
    _prepared(store)
    request_payload = {}

    def capturing_adapter(request):
        request_payload.update(request)
        return {
            "results": [
                {
                    "interaction_id": interaction["id"],
                    "passed": True,
                    "evidence": {"interaction": interaction["id"]},
                }
                for interaction in request["interactions"]
            ]
        }

    verified = ig.run_functional_verification(
        store,
        PID,
        verification_id="fv-1",
        task_id="task-1",
        revision="r1",
        adapter=capturing_adapter,
    )
    assert verified["status"] == "passed"
    assert request_payload["preview"]["origin"] == ORIGIN
    assert [item["interaction_id"] for item in verified["results"]] == ["signup", "pricing"]

    def missing_one(request):
        return {
            "results": [
                {
                    "interaction_id": "signup",
                    "passed": True,
                    "evidence": {"ok": True},
                }
            ]
        }

    partial = ig.run_functional_verification(
        store,
        PID,
        verification_id="fv-2",
        task_id="task-1",
        revision="r1",
        adapter=missing_one,
    )
    assert partial["status"] == "failed"
    assert partial["missing_interactions"] == ["pricing"]
    assert len(partial["failures"]) == 1
    assert partial["failures"][0]["reason"] == "interaction_not_checked"
    assert partial["failures"][0]["interaction_id"] == "pricing"

    def failing_one(request):
        return {
            "results": [
                {
                    "interaction_id": "signup",
                    "passed": False,
                    "evidence": {"error": "CTA hidden"},
                },
                {
                    "interaction_id": "pricing",
                    "passed": True,
                    "evidence": {"ok": True},
                },
            ]
        }

    failed = ig.run_functional_verification(
        store,
        PID,
        verification_id="fv-3",
        task_id="task-1",
        revision="r1",
        adapter=failing_one,
    )
    assert failed["status"] == "failed"
    assert failed["failures"][0]["interaction_id"] == "signup"

    with pytest.raises(ValidationError):
        ig.run_functional_verification(
            store,
            PID,
            verification_id="fv-4",
            task_id="task-1",
            revision="r1",
            adapter=lambda request: {
                "results": [{"interaction_id": "unknown", "passed": True, "evidence": {"x": 1}}]
            },
        )
    with pytest.raises(ValidationError):
        ig.run_functional_verification(
            store,
            PID,
            verification_id="fv-5",
            task_id="task-1",
            revision="r1",
            adapter=lambda request: {
                "results": [
                    {"interaction_id": "signup", "passed": True, "evidence": {"x": 1}},
                    {"interaction_id": "signup", "passed": True, "evidence": {"x": 2}},
                ]
            },
        )
    assert ig.get_functional_verification(store, PID, "fv-1")["status"] == "passed"


def test_responsive_verification_requires_viewport_evidence(store):
    prepared = _prepared(store)

    def wrong_size(request):
        return {
            "viewports": [
                {
                    "viewport_id": "mobile",
                    "width": 390,
                    "height": 844,
                    "status": "passed",
                    "evidence": {"shot": "m.png"},
                }
            ]
        }

    with pytest.raises(ValidationError):
        ig.run_responsive_verification(
            store,
            PID,
            verification_id="rv-bad",
            task_id="task-1",
            revision="r1",
            adapter=wrong_size,
        )

    def pass_only_mobile(request):
        return {
            "viewports": [
                {
                    "viewport_id": "mobile",
                    "width": 375,
                    "height": 812,
                    "status": "passed",
                    "evidence": {"shot": "m.png"},
                }
            ]
        }

    partial = ig.run_responsive_verification(
        store,
        PID,
        verification_id="rv-partial",
        task_id="task-1",
        revision="r1",
        adapter=pass_only_mobile,
    )
    assert partial["status"] == "failed"
    assert partial["missing_viewports"] == ["desktop"]
    assert partial["failures"][0]["reason"] == "viewport_evidence_missing"

    failing_state = {"fail_responsive": True}
    failing = ig.run_responsive_verification(
        store,
        PID,
        verification_id="rv-fail",
        task_id="task-1",
        revision="r1",
        adapter=_adapters(failing_state).responsive,
    )
    assert failing["status"] == "failed"
    assert failing["results"][0]["findings"][0]["rule"] == "overflow"

    def no_finding(request):
        return {
            "viewports": [
                {
                    "viewport_id": viewport["id"],
                    "width": viewport["width"],
                    "height": viewport["height"],
                    "status": "failed",
                    "evidence": {"shot": "x.png"},
                    "findings": [],
                }
                for viewport in request["viewports"]
            ]
        }

    with pytest.raises(ValidationError):
        ig.run_responsive_verification(
            store,
            PID,
            verification_id="rv-empty",
            task_id="task-1",
            revision="r1",
            adapter=no_finding,
        )

    passing = ig.run_responsive_verification(
        store,
        PID,
        verification_id="rv-pass",
        task_id="task-1",
        revision="r1",
        adapter=prepared.responsive,
    )
    assert passing["status"] == "passed"
    assert ig.get_responsive_verification(store, PID, "rv-pass")["status"] == "passed"


def test_accessibility_verification_findings_and_requirement_coverage(store):
    prepared = _prepared(store)

    def pass_with_error(request):
        return {
            "results": [
                {
                    "requirement_id": requirement["id"],
                    "status": "passed",
                    "findings": [{"severity": "error", "rule": "r", "message": "bad"}],
                }
                for requirement in request["requirements"]
            ]
        }

    with pytest.raises(ValidationError):
        ig.run_accessibility_verification(
            store,
            PID,
            verification_id="av-contradiction",
            task_id="task-1",
            revision="r1",
            adapter=pass_with_error,
        )

    failing_state = {"fail_accessibility": True}
    failed = ig.run_accessibility_verification(
        store,
        PID,
        verification_id="av-fail",
        task_id="task-1",
        revision="r1",
        adapter=_adapters(failing_state).accessibility,
    )
    assert failed["status"] == "failed"
    error_findings = [finding for finding in failed["findings"] if finding["severity"] == "error"]
    assert error_findings[0]["requirement_id"] == "contrast"
    assert failed["failures"][0]["requirement_id"] == "contrast"

    def only_contrast(request):
        return {
            "results": [
                {
                    "requirement_id": "contrast",
                    "status": "passed",
                    "findings": [],
                }
            ]
        }

    missing = ig.run_accessibility_verification(
        store,
        PID,
        verification_id="av-missing",
        task_id="task-1",
        revision="r1",
        adapter=only_contrast,
    )
    assert missing["status"] == "failed"
    assert missing["missing_requirements"] == ["keyboard"]
    assert missing["findings"][0]["rule"] == "requirement_not_checked"

    passing = ig.run_accessibility_verification(
        store,
        PID,
        verification_id="av-pass",
        task_id="task-1",
        revision="r1",
        adapter=prepared.accessibility,
    )
    assert passing["status"] == "passed"
    assert ig.get_accessibility_verification(store, PID, "av-pass")["status"] == "passed"


# ---------------------------------------------------------------------------
# End-to-end workflow, refinement and delivery
# ---------------------------------------------------------------------------
def test_application_workflow_end_to_end_delivery(store):
    result = _run_workflow(store, "task-1")
    assert result["status"] == "completed"
    delivery = result["delivery"]
    assert delivery["status"] == "delivered"
    assert delivery["verification"]["explicit_status"] == {
        "functional": "passed",
        "responsive": "passed",
        "accessibility": "passed",
    }
    assert delivery["verification"]["overall_status"] == "passed"
    assert delivery["preview"]["isolated"] is True
    assert delivery["preview"]["status"] == "passed"
    assert [entry["path"] for entry in delivery["source"]["files"]] == [
        "index.html",
        "styles.css",
    ]
    assert delivery["refinement"] is None
    status = ig.get_task_status(store, PID, "task-1")
    assert status["status"] == "completed"
    assert status["delivery_id"] == delivery["delivery_id"]
    report = ig.task_outcome_report(store, PID, "task-1")
    assert report["outcome"]["kind"] == "completed"
    assert report["outcome"]["verification_status"]["functional"] == "passed"
    evidence = ArtifactRegistry(store, PID).get(delivery["evidence"]["artifact_id"])
    assert evidence["byte_digest"] == delivery["evidence"]["byte_digest"]
    assert ig.get_delivery(store, PID, delivery["delivery_id"]) == delivery
    with pytest.raises(Conflict):
        ig.deliver_final_source_and_evidence(
            store,
            PID,
            delivery_id="delivery-again",
            task_id="task-1",
            revision="r1",
        )


def test_failed_verification_reports_failure_and_blocks_delivery(store):
    state = {"fail_responsive": True}
    result = _run_workflow(store, "task-fail", state=state)
    assert result["status"] == "failed"
    assert result["delivery"] is None
    assert result["report"]["status"] == "failed"
    outcome = result["report"]["outcome"]
    assert outcome["kind"] == "failure"
    assert outcome["classification"] == "verification_failed"
    assert "responsive:mobile:viewport_failed" in outcome["detail"]
    assert outcome["retryable"] is True
    assert outcome["guidance"].startswith("Address the reported")

    state_preview = {"preview_status": "failed"}
    preview_fail = _run_workflow(store, "task-preview", state=state_preview)
    assert preview_fail["status"] == "failed"
    assert preview_fail["report"]["outcome"]["classification"] == "preview_failed"

    with pytest.raises(Conflict):
        ig.deliver_final_source_and_evidence(
            store,
            PID,
            delivery_id="dlv-fail",
            task_id="task-fail",
            revision="r1",
        )

    _participants(store)
    ig.submit_design_brief(store, PID, task_id="task-undelivered", user_id=ALICE, brief=_brief())
    ig.collect_generated_source(
        store, PID, task_id="task-undelivered", revision="r1", files=_files()
    )
    ig.transition_task_status(store, PID, "task-undelivered", "running")
    with pytest.raises(ValidationError):
        ig.deliver_final_source_and_evidence(
            store,
            PID,
            delivery_id="dlv-undelivered",
            task_id="task-undelivered",
            revision="r1",
        )


def test_bounded_corrective_refinement_resolves_failures(store):
    _participants(store)
    state = {"pending_functional_failures": 1}
    refined = {}

    def refine_adapter(request):
        refined["request"] = request
        return {
            "files": {"index.html": "<h1>Corrected signup form</h1>"},
            "cost": 0.25,
            "summary": "revealed signup form",
        }

    auth = {
        "authorized_by": "design-lead",
        "task_id": "task-refine",
        "allowed_attempts": 2,
        "max_cost": 1.0,
    }
    result = _run_workflow(
        store,
        "task-refine",
        state=state,
        refine=refine_adapter,
        auth=auth,
    )
    assert result["status"] == "completed"
    refinement = result["refinement"]
    assert refinement["status"] == "resolved"
    assert refinement["attempts_used"] == 1
    assert refinement["cost_used"] == 0.25
    assert refinement["remaining_budget"] == pytest.approx(0.75)
    assert refinement["initial_revision"] == "r1"
    assert refinement["final_revision"] == "r1.c1"
    assert refinement["initial_verification_status"] == "failed"
    assert refinement["final_verification_status"] == "passed"
    assert refinement["attempts"][0]["status"] == "applied"
    assert refined["request"]["failures"][0]["kind"] == "functional"
    assert refined["request"]["remaining_budget"] == pytest.approx(1.0)
    delivery = result["delivery"]
    assert delivery["revision"] == "r1.c1"
    assert delivery["refinement"]["attempts_used"] == 1
    assert (
        ig.read_generated_file(store, PID, "task-refine", "r1.c1", "index.html")
        == b"<h1>Corrected signup form</h1>"
    )
    assert ig.get_refinement(store, PID, refinement["refinement_id"]) == refinement


def test_corrective_refinement_enforces_attempts_budget_and_authorization(store):
    _prepared(store)
    adapters = _adapters({"pending_functional_failures": 5})

    def over_budget(request):
        return {
            "files": {"index.html": "<h1>Costly</h1>"},
            "cost": 5.0,
            "summary": "too expensive",
        }

    auth = {
        "authorized_by": "design-lead",
        "task_id": "task-1",
        "allowed_attempts": 2,
        "max_cost": 1.0,
    }
    budget_limited = ig.run_bounded_corrective_refinement(
        store,
        PID,
        refinement_id="ref-budget",
        task_id="task-1",
        revision="r1",
        authorization=auth,
        adapters=adapters,
        refine_adapter=over_budget,
    )
    assert budget_limited["status"] == "unresolved"
    assert budget_limited["stop_reason"] == "budget_limit"
    assert budget_limited["attempts_used"] == 0
    assert budget_limited["attempts"][0]["status"] == "rejected_budget"
    assert budget_limited["cost_used"] == 0.0
    assert budget_limited["remaining_budget"] == pytest.approx(1.0)
    assert budget_limited["final_verification_status"] == "failed"

    with pytest.raises(AccessDenied):
        ig.run_bounded_corrective_refinement(
            store,
            PID,
            refinement_id="ref-noauth",
            task_id="task-1",
            revision="r1",
            authorization=None,
            adapters=adapters,
            refine_adapter=over_budget,
        )
    with pytest.raises(AccessDenied):
        ig.run_bounded_corrective_refinement(
            store,
            PID,
            refinement_id="ref-revoked",
            task_id="task-1",
            revision="r1",
            authorization={**auth, "revoked": True},
            adapters=adapters,
            refine_adapter=over_budget,
        )
    with pytest.raises(AccessDenied):
        ig.run_bounded_corrective_refinement(
            store,
            PID,
            refinement_id="ref-wrong-task",
            task_id="task-1",
            revision="r1",
            authorization={**auth, "task_id": "other-task"},
            adapters=adapters,
            refine_adapter=over_budget,
        )

    _participants(store)
    ig.submit_design_brief(
        store,
        PID,
        task_id="task-noattempts",
        user_id=ALICE,
        brief=_brief(budget={"max_attempts": 0, "max_cost": 1.0}),
    )
    ig.collect_generated_source(
        store, PID, task_id="task-noattempts", revision="r1", files=_files()
    )
    ig.integrate_browser_preview(
        store,
        PID,
        preview_id="pv-noattempts",
        task_id="task-noattempts",
        revision="r1",
        origin=ORIGIN,
        boundary=_boundary(),
        adapter=adapters.preview,
    )
    limit_auth = {
        "authorized_by": "design-lead",
        "task_id": "task-noattempts",
        "allowed_attempts": 2,
        "max_cost": 1.0,
    }
    attempt_limited = ig.run_bounded_corrective_refinement(
        store,
        PID,
        refinement_id="ref-attempts",
        task_id="task-noattempts",
        revision="r1",
        authorization=limit_auth,
        adapters=adapters,
        refine_adapter=lambda request: {
            "files": {"index.html": "<h1>Never called</h1>"},
            "cost": 0.1,
        },
    )
    assert attempt_limited["status"] == "unresolved"
    assert attempt_limited["stop_reason"] == "attempt_limit"
    assert attempt_limited["attempts"] == []
    assert attempt_limited["limits"] == {"max_attempts": 0, "max_cost": 1.0}


def test_workflow_reports_exhausted_refinement_as_failure(store):
    _participants(store)

    def refine_adapter(request):
        return {"files": {"index.html": "<h1>Still broken</h1>"}, "cost": 0.2}

    auth = {
        "authorized_by": "design-lead",
        "task_id": "task-exhausted",
        "allowed_attempts": 1,
        "max_cost": 1.0,
    }
    state = {"pending_functional_failures": 5}
    result = _run_workflow(
        store,
        "task-exhausted",
        state=state,
        refine=refine_adapter,
        auth=auth,
    )
    assert result["status"] == "failed"
    assert result["delivery"] is None
    assert result["refinement"]["status"] == "unresolved"
    assert result["refinement"]["stop_reason"] == "attempt_limit"
    assert result["report"]["outcome"]["classification"] == "refinement_exhausted"


# ---------------------------------------------------------------------------
# Model-provider audit and qualification
# ---------------------------------------------------------------------------
def _provider(**overrides):
    provider = {
        "provider_id": "cohere",
        "name": "Cohere",
        "interface": "remote_transport",
        "capabilities": {
            "structured_output": {"format": "json"},
            "tool_use": "v1",
        },
        "auth": {
            "mode": "env_api_key",
            "client_visible": False,
            "credential_source": "env:COHERE_API_KEY",
            "scopes": ["generation"],
        },
        "endpoint": "https://api.example.test/v1",
        "authorization_status": "approved",
        "qualification_id": "q-cohere",
    }
    provider.update(overrides)
    return provider


def test_model_provider_audit_and_credential_boundaries(store):
    registered = ig.register_model_provider(
        store, PID, _provider(authorization_status="unapproved", qualification_id=None)
    )
    assert registered["provider_id"] == "cohere"
    audit = ig.audit_model_provider_integration(store, PID, audit_id="audit-1")
    assert audit["supported_providers"] == ["cohere"]
    assert audit["supported_capabilities"] == ["structured_output", "tool_use"]
    assert audit["capability_matrix"]["cohere"] == ["structured_output", "tool_use"]
    assert audit["authentication_boundaries"]["cohere"]["client_visible"] is False
    assert "provider_unapproved:cohere" in audit["gaps"]
    assert "provider_unqualified:cohere" in audit["gaps"]

    good_audit = ig.audit_model_provider_integration(
        store,
        PID,
        audit_id="audit-2",
        providers=[
            _provider(),
            _provider(
                provider_id="local",
                interface="local_contract",
                capabilities={"generation": "v1"},
                auth={"mode": "none", "client_visible": False},
                qualification_id="q-local",
            ),
        ],
    )
    assert good_audit["supported_providers"] == ["cohere", "local"]
    assert good_audit["gaps"] == []

    visible = ig.audit_model_provider_integration(
        store,
        PID,
        audit_id="audit-visible",
        providers=[
            _provider(
                auth={
                    "mode": "env_api_key",
                    "client_visible": True,
                    "credential_source": "env:COHERE_API_KEY",
                }
            )
        ],
    )
    assert "client_visible_credentials:cohere" in visible["gaps"]
    assert ig.get_provider_audit(store, PID, "audit-1") == audit

    with pytest.raises(ValidationError, match="embedded credential"):
        ig.register_model_provider(
            store,
            PID,
            _provider(auth={"mode": "env_api_key", "client_visible": False, "api_key": "sk-live"}),
        )
    with pytest.raises(ValidationError):
        ig.register_model_provider(store, PID, _provider(interface="unknown"))
    with pytest.raises(ValidationError):
        ig.register_model_provider(
            store,
            PID,
            _provider(
                auth={"mode": "env_api_key", "client_visible": False, "credential_source": "sk-123"}
            ),
        )
    with pytest.raises(ValidationError):
        ig.audit_model_provider_integration(store, PID, audit_id="audit-empty", providers=[])


def test_model_provider_live_qualification_requires_authorized_env_and_tasks(store, monkeypatch):
    monkeypatch.setenv("IL_CONDUTTORE_TEST_PROVIDER_TOKEN", "test-value")
    tasks = [{"task_id": "prov-task-1", "prompt": "return ok"}]
    auth = {
        "approved_by": "ml-lead",
        "credential_env": "env:IL_CONDUTTORE_TEST_PROVIDER_TOKEN",
        "max_calls": 2,
        "approved_tasks": ["prov-task-1"],
    }
    calls = []

    def adapter(request):
        calls.append(request["task_id"])
        return {"status": "completed", "output": "ok", "latency_s": 0.4, "tokens": 12}

    qualified = ig.qualify_model_provider_adapter(
        store,
        PID,
        qualification_id="qual-1",
        provider=_provider(),
        adapter=adapter,
        tasks=tasks,
        authorization=auth,
    )
    assert calls == ["prov-task-1"]
    assert qualified["status"] == "passed"
    assert qualified["authorization"]["credential_env"] == "env:IL_CONDUTTORE_TEST_PROVIDER_TOKEN"
    assert qualified["results"][0]["latency_s"] == pytest.approx(0.4)
    assert "IL_CONDUTTORE_TEST_PROVIDER_TOKEN" in qualified["authorization"]["credential_env"]
    assert "test-value" not in str(qualified)
    assert ig.get_provider_qualification(store, PID, "qual-1") == qualified

    with pytest.raises(AccessDenied):
        ig.qualify_model_provider_adapter(
            store,
            PID,
            qualification_id="qual-unapproved",
            provider=_provider(authorization_status="unapproved"),
            adapter=adapter,
            tasks=tasks,
            authorization=auth,
        )
    with pytest.raises(AccessDenied):
        ig.qualify_model_provider_adapter(
            store,
            PID,
            qualification_id="qual-unauthorized-task",
            provider=_provider(),
            adapter=adapter,
            tasks=tasks,
            authorization={**auth, "approved_tasks": ["other-task"]},
        )
    with pytest.raises(ValidationError):
        ig.qualify_model_provider_adapter(
            store,
            PID,
            qualification_id="qual-too-many",
            provider=_provider(),
            adapter=adapter,
            tasks=tasks,
            authorization={**auth, "max_calls": 0},
        )
    with pytest.raises(ValidationError):
        ig.qualify_model_provider_adapter(
            store,
            PID,
            qualification_id="qual-bad-env",
            provider=_provider(),
            adapter=adapter,
            tasks=tasks,
            authorization={**auth, "credential_env": "not a var"},
        )
    monkeypatch.delenv("IL_CONDUTTORE_TEST_PROVIDER_TOKEN")
    with pytest.raises(ValidationError, match="not configured"):
        ig.qualify_model_provider_adapter(
            store,
            PID,
            qualification_id="qual-no-env",
            provider=_provider(),
            adapter=adapter,
            tasks=tasks,
            authorization=auth,
        )

    monkeypatch.setenv("IL_CONDUTTORE_TEST_PROVIDER_TOKEN", "test-value")

    def failing_adapter(request):
        return {"status": "failed", "output": "ignored", "latency_s": 0.1, "tokens": 1}

    failed = ig.qualify_model_provider_adapter(
        store,
        PID,
        qualification_id="qual-failed",
        provider=_provider(),
        adapter=failing_adapter,
        tasks=tasks,
        authorization=auth,
    )
    assert failed["status"] == "failed"
    assert failed["results"][0]["output"] is None


# ---------------------------------------------------------------------------
# Cross-repository compatibility and integrated release manifest
# ---------------------------------------------------------------------------
def _contracts(**overrides):
    contracts = {
        "harness": {"version": "1.2.0", "implementation": "il-conduttore"},
        "model_artifact_adapter": {"version": "1.1.0", "implementation": "il-divino"},
        "web_interface_principal": {"version": "1.0.0", "implementation": "il-conduttore"},
        "domain_verification_adapter": {"version": "1.0.0", "implementation": "domain"},
    }
    contracts.update(overrides)
    return contracts


def test_cross_repository_compatibility_qualifies_supported_combinations(store):
    qualified = ig.qualify_contract_combination(
        store, PID, qualification_id="compat-1", contracts=_contracts()
    )
    assert qualified["qualified"] is True
    assert qualified["issues"] == []
    assert all(item["satisfied"] for item in qualified["requirements"])
    assert qualified["missing_contracts"] == []

    incompatible = ig.qualify_contract_combination(
        store,
        PID,
        qualification_id="compat-bad",
        contracts=_contracts(web_interface_principal={"version": "2.0.0"}),
    )
    assert incompatible["qualified"] is False
    assert (
        "incompatible:domain_verification_adapter->web_interface_principal"
        in incompatible["issues"]
    )

    missing = ig.qualify_contract_combination(
        store,
        PID,
        qualification_id="compat-missing",
        contracts={
            "harness": {"version": "1.2.0"},
            "model_artifact_adapter": {"version": "1.1.0"},
            "web_interface_principal": {"version": "1.0.0"},
        },
    )
    assert missing["qualified"] is False
    assert missing["missing_contracts"] == ["domain_verification_adapter"]
    assert "missing_contract:domain_verification_adapter" in missing["issues"]

    custom = ig.qualify_contract_combination(
        store,
        PID,
        qualification_id="compat-custom",
        contracts=_contracts(),
        required_contracts=["harness"],
        requirements=[{"consumer": "renderer", "contract": "harness", "requirement": ">=1.0,<2.0"}],
    )
    assert custom["qualified"] is True
    with pytest.raises(ValidationError):
        ig.qualify_contract_combination(
            store,
            PID,
            qualification_id="compat-syntax",
            contracts=_contracts(),
            requirements=[{"consumer": "renderer", "contract": "harness", "requirement": "~=1.0"}],
        )
    with pytest.raises(ValidationError):
        ig.qualify_contract_combination(store, PID, qualification_id="compat-empty", contracts={})
    assert ig.get_compatibility_check(store, PID, "compat-1") == qualified


def test_integrated_release_manifest_requires_qualified_compatibility(store):
    registry = ArtifactRegistry(store, PID)
    model = registry.create(
        "model-blob",
        owner=ALICE,
        artifact_type="model",
        data=b"weights",
        media_type="application/octet-stream",
        creation={"tool": "test"},
        purposes=("research",),
    )
    ig.qualify_contract_combination(store, PID, qualification_id="compat-1", contracts=_contracts())
    manifest = ig.publish_integrated_release_manifest(
        store,
        PID,
        manifest_id="manifest-1",
        model={
            "reference": "model:v1",
            "artifact_id": "model-blob",
            "digest": model["byte_digest"],
        },
        harness={"reference": "il-conduttore:v1", "digest": DIGEST_A},
        policy={"reference": "release-policy:v1", "digest": DIGEST_B},
        renderer={"reference": "renderer:v1", "digest": DIGEST_A},
        compatibility_id="compat-1",
    )
    assert manifest["manifest_id"] == "manifest-1"
    assert manifest["references"]["model"]["digest"] == model["byte_digest"]
    assert manifest["compatibility"]["qualified"] is True
    assert "manifest_digest" in manifest
    verified = ig.verify_integrated_release_manifest(store, PID, "manifest-1")
    assert verified["valid"] is True
    assert verified["problems"] == []
    assert ig.get_integrated_release_manifest(store, PID, "manifest-1") == manifest

    with pytest.raises(ValidationError):
        ig.publish_integrated_release_manifest(
            store,
            PID,
            manifest_id="manifest-mismatch",
            model={
                "reference": "model:v1",
                "artifact_id": "model-blob",
                "digest": DIGEST_B,
            },
            harness={"reference": "h", "digest": DIGEST_A},
            policy={"reference": "p", "digest": DIGEST_A},
            renderer={"reference": "r", "digest": DIGEST_A},
            compatibility_id="compat-1",
        )
    with pytest.raises(ValidationError):
        ig.publish_integrated_release_manifest(
            store,
            PID,
            manifest_id="manifest-no-digest",
            model={"reference": "model:v1"},
            harness={"reference": "h", "digest": DIGEST_A},
            policy={"reference": "p", "digest": DIGEST_A},
            renderer={"reference": "r", "digest": DIGEST_A},
            compatibility_id="compat-1",
        )

    ig.qualify_contract_combination(
        store,
        PID,
        qualification_id="compat-bad",
        contracts=_contracts(web_interface_principal={"version": "2.0.0"}),
    )
    with pytest.raises(ValidationError):
        ig.publish_integrated_release_manifest(
            store,
            PID,
            manifest_id="manifest-unqualified",
            model={"reference": "model:v1", "digest": DIGEST_A},
            harness={"reference": "h", "digest": DIGEST_A},
            policy={"reference": "p", "digest": DIGEST_A},
            renderer={"reference": "r", "digest": DIGEST_A},
            compatibility_id="compat-bad",
        )


# ---------------------------------------------------------------------------
# Acceptance scenarios
# ---------------------------------------------------------------------------
def test_representative_acceptance_scenarios_are_delivered_satisfied(store):
    scenarios = ig.register_acceptance_scenarios(store, PID)
    scenario_ids = [scenario["scenario_id"] for scenario in scenarios]
    assert scenario_ids == ["landing_page", "status_dashboard"]
    assert ig.list_acceptance_scenarios(store, PID) == scenarios
    _participants(store)
    for scenario in scenarios:
        task_id = f"task-{scenario['scenario_id']}"
        result = ig.run_application_workflow(
            store,
            PID,
            task_id=task_id,
            user_id=ALICE,
            brief=scenario["brief"],
            files=_files(scenario["title"]),
            revision="r1",
            adapters=_adapters(),
        )
        assert result["status"] == "completed"
        evaluation = ig.evaluate_acceptance_scenario(
            store,
            PID,
            scenario_id=scenario["scenario_id"],
            delivery_id=result["delivery"]["delivery_id"],
        )
        assert evaluation["satisfied"] is True
        assert all(evaluation["checks"].values())
        assert ig.get_acceptance_scenario(store, PID, scenario["scenario_id"]) == scenario

    mismatched = {
        "scenario_id": "landing_expect_failure",
        "title": "Landing page negative expectation",
        "description": "Uses the landing scenario while expecting verification failure.",
        "brief": scenarios[0]["brief"],
        "expected": {
            **scenarios[0]["expected"],
            "responsive": {
                **scenarios[0]["expected"]["responsive"],
                "status": "failed",
            },
        },
    }
    ig.register_acceptance_scenarios(store, PID, scenarios=[mismatched])
    delivery = ig.get_delivery(
        store, PID, ig.get_task_status(store, PID, "task-landing_page")["delivery_id"]
    )
    evaluation = ig.evaluate_acceptance_scenario(
        store,
        PID,
        scenario_id="landing_expect_failure",
        delivery_id=delivery["delivery_id"],
    )
    assert evaluation["satisfied"] is False
    assert evaluation["checks"]["responsive_status"] is False

    bad_spec = {
        **mismatched,
        "scenario_id": "bad_ids",
        "expected": {
            **scenarios[0]["expected"],
            "functional": {
                "interaction_ids": ["only-one"],
                "status": "passed",
            },
        },
    }
    with pytest.raises(ValidationError):
        ig.register_acceptance_scenarios(store, PID, scenarios=[bad_spec])
    with pytest.raises(ValidationError):
        ig.register_acceptance_scenarios(store, PID, scenarios=[])


# ---------------------------------------------------------------------------
# Four-configuration comparison harness
# ---------------------------------------------------------------------------
def test_four_configuration_comparison_quantifies_model_and_orchestration(store):
    delivered_a = _run_workflow(store, "task-a")["delivery"]["delivery_id"]
    delivered_b = _run_workflow(store, "task-b")["delivery"]["delivery_id"]
    cells = {
        "task-a": {
            "direct_original": (5, 1.0),
            "direct_trained": (7, 2.0),
            "harness_original": (6, 3.0),
            "harness_trained": (9, 4.0),
        },
        "task-b": {
            "direct_original": (2, 10.0),
            "direct_trained": (4, 20.0),
            "harness_original": (5, 30.0),
            "harness_trained": (8, 40.0),
        },
    }
    outcome_ids: dict[str, list[str]] = {config: [] for config in ig.FOUR_CONFIGURATIONS}
    for task_id, configurations in cells.items():
        for config, (passed, cost) in configurations.items():
            outcome_id = f"{task_id}-{config}"
            _outcome(
                store,
                outcome_id=outcome_id,
                configuration=config,
                task_id=task_id,
                passed=passed,
                cost=cost,
                delivery_id=(
                    delivered_a
                    if task_id == "task-a" and config == "harness_trained"
                    else delivered_b
                    if task_id == "task-b" and config == "harness_trained"
                    else None
                ),
            )
            outcome_ids[config].append(outcome_id)

    comparison = ig.compare_four_execution_configurations(
        store, PID, comparison_id="cmp-1", outcome_ids=outcome_ids
    )
    assert comparison["tasks"] == ["task-a", "task-b"]
    assert comparison["configurations"] == list(ig.FOUR_CONFIGURATIONS)
    assert comparison["score_summary"]["direct_original"] == pytest.approx(0.35)
    assert comparison["score_summary"]["direct_trained"] == pytest.approx(0.55)
    assert comparison["score_summary"]["harness_original"] == pytest.approx(0.55)
    assert comparison["score_summary"]["harness_trained"] == pytest.approx(0.85)
    assert comparison["model_contribution"]["main_effect"] == pytest.approx(0.25)
    assert comparison["orchestration_contribution"]["main_effect"] == pytest.approx(0.25)
    assert comparison["interaction"]["mean"] == pytest.approx(0.1)
    assert comparison["combined_gain"]["mean"] == pytest.approx(0.5)
    first_task = comparison["per_task"][0]
    assert first_task["task_id"] == "task-a"
    assert first_task["model_effect_direct"] == pytest.approx(0.2)
    assert first_task["model_effect_harness"] == pytest.approx(0.3)
    assert first_task["orchestration_effect_original"] == pytest.approx(0.1)
    assert first_task["orchestration_effect_trained"] == pytest.approx(0.2)
    assert first_task["interaction"] == pytest.approx(0.1)
    assert first_task["combined_gain"] == pytest.approx(0.4)
    assert comparison["resource_effects"]["cost"]["model_main_effect"] == pytest.approx(5.5)
    assert comparison["resource_effects"]["cost"]["orchestration_main_effect"] == pytest.approx(
        11.0
    )
    assert comparison["resource_effects"]["cost"]["combined_gain"] == pytest.approx(16.5)
    assert ig.get_configuration_comparison(store, PID, "cmp-1") == comparison

    incomplete = dict(outcome_ids)
    del incomplete["harness_trained"]
    with pytest.raises(ValidationError):
        ig.compare_four_execution_configurations(
            store, PID, comparison_id="cmp-missing", outcome_ids=incomplete
        )
    wrong_cell = {**outcome_ids, "harness_trained": outcome_ids["direct_original"]}
    with pytest.raises(ValidationError):
        ig.compare_four_execution_configurations(
            store, PID, comparison_id="cmp-wrong-cell", outcome_ids=wrong_cell
        )
    uneven = {
        **outcome_ids,
        "direct_original": outcome_ids["direct_original"][:1],
    }
    with pytest.raises(ValidationError):
        ig.compare_four_execution_configurations(
            store, PID, comparison_id="cmp-uneven", outcome_ids=uneven
        )


def test_workflow_outcome_configuration_guards(store):
    delivered = _run_workflow(store, "task-1")["delivery"]["delivery_id"]
    with pytest.raises(ValidationError):
        ig.record_workflow_outcome(
            store,
            PID,
            outcome_id="bad-config",
            configuration="hybrid",
            task_id="task-1",
            source={"reference": "s", "digest": DIGEST_A},
            verification={"passed": 1, "total": 2},
            resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
            evidence_refs=["ev"],
        )
    with pytest.raises(ValidationError):
        ig.record_workflow_outcome(
            store,
            PID,
            outcome_id="direct-with-harness",
            configuration="direct_original",
            task_id="task-1",
            source={"reference": "s", "digest": DIGEST_A},
            verification={"passed": 1, "total": 2},
            resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
            evidence_refs=["ev"],
            harness={"reference": "h", "digest": DIGEST_B},
            independent_of_harness=True,
        )
    with pytest.raises(ValidationError):
        ig.record_workflow_outcome(
            store,
            PID,
            outcome_id="direct-not-independent",
            configuration="direct_original",
            task_id="task-1",
            source={"reference": "s", "digest": DIGEST_A},
            verification={"passed": 1, "total": 2},
            resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
            evidence_refs=["ev"],
            independent_of_harness=False,
        )
    with pytest.raises(ValidationError):
        ig.record_workflow_outcome(
            store,
            PID,
            outcome_id="harness-claims-independent",
            configuration="harness_original",
            task_id="task-1",
            source={"reference": "s", "digest": DIGEST_A},
            verification={"passed": 1, "total": 2},
            resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
            evidence_refs=["ev"],
            harness={"reference": "h", "digest": DIGEST_B},
            independent_of_harness=True,
        )
    with pytest.raises(ValidationError):
        ig.record_workflow_outcome(
            store,
            PID,
            outcome_id="harness-no-delivery",
            configuration="harness_trained",
            task_id="task-1",
            source={"reference": "s", "digest": DIGEST_A},
            verification={"passed": 1, "total": 2},
            resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
            evidence_refs=["ev"],
            harness={"reference": "h", "digest": DIGEST_B},
        )
    outcome = ig.record_workflow_outcome(
        store,
        PID,
        outcome_id="harness-ok",
        configuration="harness_trained",
        task_id="task-1",
        source={"reference": "s", "digest": DIGEST_A},
        verification={"passed": 2, "total": 2},
        resources={"cost": 0.0, "tokens": 0, "latency_s": 0.0},
        evidence_refs=["ev"],
        harness={"reference": "h", "digest": DIGEST_B},
        delivery_id=delivered,
    )
    assert outcome["verification"]["score"] == pytest.approx(1.0)
    assert ig.get_workflow_outcome(store, PID, "harness-ok") == outcome


# ---------------------------------------------------------------------------
# Rollback drill and G5/private-beta readiness support
# ---------------------------------------------------------------------------
def test_rollback_drill_restores_known_good_release(store):
    _release_fixture(store)
    drill = ig.execute_rollback_drill(
        store,
        PID,
        drill_id="drill-1",
        principal_id="web",
        known_good_release_id="r1",
        approved_by="lead",
        incident_procedure_ref="runbook-rollback-1",
        executed_by="sre-oncall",
        reason="scheduled rollback drill",
        evidence_refs=["evid-drill"],
    )
    assert drill["status"] == "restored"
    assert drill["previous_release"] == "r2"
    assert drill["restored_release"] == "r1"
    assert all(drill["checks"].values())
    assert drill["incident_procedure_ref"] == "runbook-rollback-1"
    deployment = release.current_deployment(store, "web")
    assert deployment["status"] == "rolled_back"
    assert deployment["release_id"] == "r1"
    assert ig.get_rollback_drill(store, PID, "drill-1") == drill

    with pytest.raises(ValidationError, match="active deployment"):
        ig.execute_rollback_drill(
            store,
            PID,
            drill_id="drill-2",
            principal_id="web",
            known_good_release_id="r1",
            approved_by="lead",
            incident_procedure_ref="runbook-rollback-1",
            executed_by="sre-oncall",
            reason="second drill",
            evidence_refs=["evid-drill"],
        )


def test_rollback_drill_rejects_non_rollback_target(store):
    _release_fixture(store)
    with pytest.raises(ValidationError, match="rollback target"):
        ig.execute_rollback_drill(
            store,
            PID,
            drill_id="drill-wrong",
            principal_id="web",
            known_good_release_id="r2",
            approved_by="lead",
            incident_procedure_ref="runbook-rollback-1",
            executed_by="sre-oncall",
            reason="wrong target",
            evidence_refs=["evid-drill"],
        )
    with pytest.raises(NotFound):
        ig.execute_rollback_drill(
            store,
            PID,
            drill_id="drill-unknown",
            principal_id="web",
            known_good_release_id="missing-release",
            approved_by="lead",
            incident_procedure_ref="runbook-rollback-1",
            executed_by="sre-oncall",
            reason="unknown target",
            evidence_refs=["evid-drill"],
        )


def test_g5_private_beta_readiness_never_self_certifies(store):
    delivery = _run_workflow(store, "task-g5")["delivery"]
    ig.qualify_contract_combination(
        store, PID, qualification_id="compat-g5", contracts=_contracts()
    )
    cells = {
        "direct_original": (5, "direct_original", None),
        "direct_trained": (7, "direct_trained", None),
        "harness_original": (6, "harness_original", None),
        "harness_trained": (9, "harness_trained", delivery["delivery_id"]),
    }
    outcome_ids = {}
    for config, (passed, _, delivery_id) in cells.items():
        outcome_id = f"g5-{config}"
        _outcome(
            store,
            outcome_id=outcome_id,
            configuration=config,
            task_id="task-g5",
            passed=passed,
            cost=1.0,
            delivery_id=delivery_id,
        )
        outcome_ids[config] = [outcome_id]
    ig.compare_four_execution_configurations(
        store, PID, comparison_id="cmp-g5", outcome_ids=outcome_ids
    )
    _release_fixture(store)
    ig.execute_rollback_drill(
        store,
        PID,
        drill_id="drill-g5",
        principal_id="web",
        known_good_release_id="r1",
        approved_by="lead",
        incident_procedure_ref="runbook-rollback-1",
        executed_by="sre-oncall",
        reason="g5 rehearsal",
        evidence_refs=["evid-drill"],
    )
    verification = delivery["verification"]
    evidence_refs = {
        "g3_and_g4_passed": ["g3-pass", "g4-pass"],
        "model_harness_contracts_compatible": ["compat-g5"],
        "inference_endpoint_operational": ["inference-smoke-1"],
        "served_model_evaluated": ["served-model-eval-1"],
        "generated_applications_isolated": [delivery["preview"]["preview_id"]],
        "authentication_verified": ["task-g5"],
        "source_delivery_and_preview_verified": [delivery["delivery_id"]],
        "functional_responsive_verification_operational": [
            verification["functional"]["verification_id"],
            verification["responsive"]["verification_id"],
            verification["accessibility"]["verification_id"],
        ],
        "four_way_comparison_completed": ["cmp-g5"],
        "observability_operational": ["observability-1"],
        "rollback_drill_successful": ["drill-g5"],
        "private_beta_participants_approved": ["participants-approval-1"],
    }
    approval_ids = []
    for index, dependency in enumerate(ig.G5_REQUIRED_APPROVALS):
        approval = ig.record_human_approval(
            store,
            PID,
            approval_id=f"approval-{index}",
            dependency_id=dependency,
            approver="programme-owner",
            role="accountable-owner",
            scope="G5 private beta readiness",
            evidence_refs=[f"approval-evidence-{index}"],
        )
        approval_ids.append(approval["approval_id"])

    evaluation = ig.evaluate_g5_readiness(
        store,
        PID,
        evaluation_id="g5-1",
        evidence_refs=evidence_refs,
        approval_ids=approval_ids,
    )
    assert evaluation["ready_for_human_decision"] is True
    assert evaluation["problems"] == []
    assert evaluation["passed"] is False
    assert evaluation["gate"] == "G5"
    assert evaluation["missing_approvals"] == []
    assert len(evaluation["approvals"]) == len(ig.G5_REQUIRED_APPROVALS)
    assert ig.get_g5_readiness(store, PID, "g5-1") == evaluation

    missing_approval = ig.evaluate_g5_readiness(
        store,
        PID,
        evaluation_id="g5-2",
        evidence_refs=evidence_refs,
        approval_ids=approval_ids[:-1],
    )
    assert missing_approval["ready_for_human_decision"] is False
    assert missing_approval["passed"] is False
    assert missing_approval["missing_approvals"] == ["H22"]

    unapproved = ig.record_human_approval(
        store,
        PID,
        approval_id="approval-rejected",
        dependency_id="H22",
        approver="programme-owner",
        role="accountable-owner",
        scope="G5 private beta readiness",
        evidence_refs=["rejection-evidence"],
        approved=False,
    )
    assert unapproved["approved"] is False
    rejected = ig.evaluate_g5_readiness(
        store,
        PID,
        evaluation_id="g5-3",
        evidence_refs=evidence_refs,
        approval_ids=[*approval_ids[:-1], "approval-rejected"],
    )
    assert rejected["ready_for_human_decision"] is False
    assert any(
        problem.startswith("approval_not_approved:approval-rejected")
        for problem in rejected["problems"]
    )

    ig.qualify_contract_combination(
        store,
        PID,
        qualification_id="compat-bad",
        contracts=_contracts(web_interface_principal={"version": "2.0.0"}),
    )
    bad_evidence = {
        **evidence_refs,
        "model_harness_contracts_compatible": ["compat-bad"],
    }
    bad_compat = ig.evaluate_g5_readiness(
        store,
        PID,
        evaluation_id="g5-4",
        evidence_refs=bad_evidence,
        approval_ids=approval_ids,
    )
    assert bad_compat["ready_for_human_decision"] is False
    assert bad_compat["criteria"]["model_harness_contracts_compatible"]["satisfied"] is False

    missing_evidence = dict(evidence_refs)
    del missing_evidence["rollback_drill_successful"]
    with pytest.raises(ValidationError):
        ig.evaluate_g5_readiness(
            store,
            PID,
            evaluation_id="g5-incomplete",
            evidence_refs=missing_evidence,
            approval_ids=approval_ids,
        )


def test_g4_readiness_never_self_certifies(store, monkeypatch):
    monkeypatch.setenv("IL_CONDUTTORE_TEST_PROVIDER_TOKEN", "test-value")
    tasks = [{"task_id": "prov-task-1", "prompt": "return ok"}]
    auth = {
        "approved_by": "ml-lead",
        "credential_env": "env:IL_CONDUTTORE_TEST_PROVIDER_TOKEN",
        "max_calls": 2,
        "approved_tasks": ["prov-task-1"],
    }

    def passed_adapter(request):
        return {"status": "completed", "output": "ok", "latency_s": 0.4, "tokens": 12}

    def failed_adapter(request):
        return {"status": "failed", "output": "ignored", "latency_s": 0.1, "tokens": 1}

    passed_qualification = ig.qualify_model_provider_adapter(
        store,
        PID,
        qualification_id="g4-qual-passed",
        provider=_provider(),
        adapter=passed_adapter,
        tasks=tasks,
        authorization=auth,
    )
    failed_qualification = ig.qualify_model_provider_adapter(
        store,
        PID,
        qualification_id="g4-qual-failed",
        provider=_provider(),
        adapter=failed_adapter,
        tasks=tasks,
        authorization=auth,
    )
    evidence_refs = {criterion: [f"g4-evidence-{criterion}"] for criterion in ig.G4_CRITERIA}
    evidence_refs["real_provider_integration_qualified"] = [
        passed_qualification["qualification_id"]
    ]
    approval_ids = []
    for index, dependency in enumerate(ig.G4_REQUIRED_APPROVALS):
        approval = ig.record_human_approval(
            store,
            PID,
            approval_id=f"g4-approval-{index}",
            dependency_id=dependency,
            approver="programme-owner",
            role="accountable-owner",
            scope="G4 harness qualification",
            evidence_refs=[f"g4-approval-evidence-{index}"],
        )
        approval_ids.append(approval["approval_id"])

    evaluation = ig.evaluate_g4_readiness(
        store,
        PID,
        evaluation_id="g4-1",
        evidence_refs=evidence_refs,
        approval_ids=approval_ids,
    )
    assert evaluation["ready_for_human_decision"] is True
    assert evaluation["passed"] is False
    assert evaluation["gate"] == "G4"
    assert evaluation["problems"] == []
    assert evaluation["missing_approvals"] == []
    assert evaluation["criteria"]["real_provider_integration_qualified"]["satisfied"] is True
    assert ig.get_g4_readiness(store, PID, "g4-1") == evaluation

    missing_approval = ig.evaluate_g4_readiness(
        store,
        PID,
        evaluation_id="g4-2",
        evidence_refs=evidence_refs,
        approval_ids=approval_ids[:-1],
    )
    assert missing_approval["ready_for_human_decision"] is False
    assert missing_approval["missing_approvals"] == ["H22"]
    assert "missing_human_approval:H22" in missing_approval["problems"]

    rejected_approval = ig.record_human_approval(
        store,
        PID,
        approval_id="g4-approval-rejected",
        dependency_id="H22",
        approver="programme-owner",
        role="accountable-owner",
        scope="G4 harness qualification",
        evidence_refs=["g4-rejection-evidence"],
        approved=False,
    )
    rejected = ig.evaluate_g4_readiness(
        store,
        PID,
        evaluation_id="g4-3",
        evidence_refs=evidence_refs,
        approval_ids=[*approval_ids[:-1], rejected_approval["approval_id"]],
    )
    assert rejected["ready_for_human_decision"] is False
    assert "approval_not_approved:g4-approval-rejected" in rejected["problems"]

    failed_evidence = {
        **evidence_refs,
        "real_provider_integration_qualified": [failed_qualification["qualification_id"]],
    }
    failed = ig.evaluate_g4_readiness(
        store,
        PID,
        evaluation_id="g4-4",
        evidence_refs=failed_evidence,
        approval_ids=approval_ids,
    )
    assert failed["ready_for_human_decision"] is False
    assert failed["criteria"]["real_provider_integration_qualified"]["satisfied"] is False
    assert (
        "real_provider_integration_qualified:g4-qual-failed:not_passed"
        in failed["criteria"]["real_provider_integration_qualified"]["problems"]
    )

    missing_evidence = dict(evidence_refs)
    del missing_evidence["security_review_completed"]
    with pytest.raises(ValidationError):
        ig.evaluate_g4_readiness(
            store,
            PID,
            evaluation_id="g4-incomplete",
            evidence_refs=missing_evidence,
            approval_ids=approval_ids,
        )


def test_workflow_qualification_readiness_requires_comparison_and_h09(store):
    delivery = _run_workflow(store, "task-wq")["delivery"]
    cells = {
        "direct_original": (5, None),
        "direct_trained": (7, None),
        "harness_original": (6, None),
        "harness_trained": (9, delivery["delivery_id"]),
    }
    outcome_ids = {}
    for configuration, (passed, delivery_id) in cells.items():
        outcome_id = f"wq-{configuration}"
        _outcome(
            store,
            outcome_id=outcome_id,
            configuration=configuration,
            task_id="task-wq",
            passed=passed,
            cost=1.0,
            delivery_id=delivery_id,
        )
        outcome_ids[configuration] = [outcome_id]
    comparison = ig.compare_four_execution_configurations(
        store, PID, comparison_id="cmp-wq", outcome_ids=outcome_ids
    )
    approval = ig.record_human_approval(
        store,
        PID,
        approval_id="wq-h09",
        dependency_id="H09",
        approver="programme-owner",
        role="accountable-owner",
        scope="workflow qualification",
        evidence_refs=["wq-evidence"],
    )
    rejected_approval = ig.record_human_approval(
        store,
        PID,
        approval_id="wq-h09-rejected",
        dependency_id="H09",
        approver="programme-owner",
        role="accountable-owner",
        scope="workflow qualification",
        evidence_refs=["wq-rejection-evidence"],
        approved=False,
    )

    evaluation = ig.evaluate_workflow_qualification_readiness(
        store,
        PID,
        evaluation_id="wq-1",
        comparison_id="cmp-wq",
        approval_ids=[approval["approval_id"]],
    )
    assert evaluation["ready_for_human_decision"] is True
    assert evaluation["passed"] is False
    assert evaluation["gate"] == "G5"
    assert evaluation["programme_items"] == ["INT-534", "INT-535", "INT-536", "INT-537"]
    assert evaluation["comparison_id"] == "cmp-wq"
    assert evaluation["score_summary"] == comparison["score_summary"]
    assert evaluation["resources_by_configuration"] == comparison["resources_by_configuration"]
    assert set(evaluation["criteria"]) == set(ig.WORKFLOW_QUALIFICATION_CRITERIA)
    for criterion in ig.WORKFLOW_QUALIFICATION_CRITERIA:
        assert evaluation["criteria"][criterion]["satisfied"] is True
        assert evaluation["criteria"][criterion]["problems"] == []
    assert evaluation["criteria"]["direct_original_baseline_recorded"]["outcome_ids"] == [
        "wq-direct_original"
    ]
    assert evaluation["criteria"]["direct_original_baseline_recorded"]["evidence_refs"] == [
        "ev-wq-direct_original"
    ]
    assert ig.get_workflow_qualification_readiness(store, PID, "wq-1") == evaluation

    missing_h09 = ig.evaluate_workflow_qualification_readiness(
        store,
        PID,
        evaluation_id="wq-2",
        comparison_id="cmp-wq",
        approval_ids=[],
    )
    assert missing_h09["ready_for_human_decision"] is False
    assert missing_h09["missing_approvals"] == ["H09"]
    assert "missing_human_approval:H09" in missing_h09["problems"]

    rejected = ig.evaluate_workflow_qualification_readiness(
        store,
        PID,
        evaluation_id="wq-3",
        comparison_id="cmp-wq",
        approval_ids=[rejected_approval["approval_id"]],
    )
    assert rejected["ready_for_human_decision"] is False
    assert "approval_not_approved:wq-h09-rejected" in rejected["problems"]

    with pytest.raises(NotFound):
        ig.evaluate_workflow_qualification_readiness(
            store,
            PID,
            evaluation_id="wq-missing",
            comparison_id="cmp-absent",
            approval_ids=[],
        )


def test_web_interface_principal_readiness_requires_manifest_and_h02(store):
    evaluation = ig.evaluate_web_interface_principal_readiness(
        store, PID, evaluation_id="web-1", approval_ids=[]
    )
    assert evaluation["ready_for_human_decision"] is False
    assert evaluation["passed"] is False
    assert evaluation["gate"] == "G5"
    assert evaluation["principal_id"] == "web_interface"
    assert evaluation["programme_items"] == ["CON-502"]
    assert evaluation["missing_approvals"] == ["H02"]
    assert "missing_human_approval:H02" in evaluation["problems"]
    assert evaluation["manifest_version"] == "0.1.0"
    assert evaluation["manifest_digest"].startswith("sha256:")
    for criterion in ig.WEB_INTERFACE_CRITERIA:
        assert evaluation["criteria"][criterion]["satisfied"] is True
    assert ig.get_web_interface_principal_readiness(store, PID, "web-1") == evaluation

    approval = ig.record_human_approval(
        store,
        PID,
        approval_id="web-h02",
        dependency_id="H02",
        approver="programme-owner",
        role="accountable-owner",
        scope="web-interface principal",
        evidence_refs=["web-h02-evidence"],
    )
    ready = ig.evaluate_web_interface_principal_readiness(
        store, PID, evaluation_id="web-2", approval_ids=[approval["approval_id"]]
    )
    assert ready["ready_for_human_decision"] is True
    assert ready["passed"] is False
    assert ready["missing_approvals"] == []

    invalid_manifest = web_interface_manifest_draft()
    del invalid_manifest["capabilities"]
    with pytest.raises(ValidationError):
        ig.evaluate_web_interface_principal_readiness(
            store,
            PID,
            evaluation_id="web-invalid",
            approval_ids=[approval["approval_id"]],
            manifest=invalid_manifest,
        )

    budget_removed = web_interface_manifest_draft()
    budget_removed["operations"][0]["budget"] = {"max_bytes": 1024}
    budget_evaluation = ig.evaluate_web_interface_principal_readiness(
        store,
        PID,
        evaluation_id="web-3",
        approval_ids=[approval["approval_id"]],
        manifest=budget_removed,
    )
    assert budget_evaluation["criteria"]["operation_budgets_declared"]["satisfied"] is False
    assert budget_evaluation["ready_for_human_decision"] is False
