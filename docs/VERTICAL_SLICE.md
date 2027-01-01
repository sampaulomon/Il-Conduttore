# Il Divino visual hierarchy vertical slice (H29)

Status: contract and deterministic fixture pipeline complete; no real model training or
benchmark has been executed (`training_executed=false`). The training recipe is a
registered contract/spec executed by a deterministic simulated executor clearly labelled
`simulated: true`.

## End-to-end investigation

The slice is implemented in `src/il_conduttore/training.py` as
`run_visual_hierarchy_slice(store, pid="il_divino")`. It uses the same generic H22, H23 and
H40 contracts as any other principal and requires **no principal-specific core change**:
`core.py`, `__init__.py` and principal data are untouched, and the slice runs unchanged for
another principal id.

The deterministic fixture pipeline records:

1. **Evidence annotation** (`evidence`) — intent, constraints, provenance and expert
   observations for visual hierarchy recognition and correction.
2. **Protected benchmark** (`benchmarks`) — held-out, controlled variations with
   legitimate disagreement, accessibility semantics as a protected behaviour and linked
   evidence ids.
3. **Adaptation recipe and checkpoint ancestry** (`recipes`, `checkpoints`, `runs`) — a
   qualified parameter-efficient recipe (objective, model/tokenizer revisions, trainable
   targets, masking, supervision accounting, optimiser, schedule, seeds, precision,
   effective data mix, environment, held-out safeguards, adapter) and a deterministic
   simulated checkpoint rooted at the foundation revision.
4. **Controlled comparison under equal budgets** (`experiments`, `trials`,
   `evaluations`) — unadapted baseline, frozen retrieval and parameter-efficient adaptation
   with equal arm budgets, declared variables, controls, seeds and held-out evaluation
   units. A primary comparison evaluates adaptation against the retrieval comparator.
5. **Conclusion and negative result retained** (`findings`) — disposition `negative`:
   retrieval is beneficial over the unmodified baseline, adaptation vs unmodified is
   inconclusive, and adaptation vs retrieval is detrimental under equal fixture budgets.
   Uncertainty intervals, limitations, fingerprints and remaining coupling are stored; the
   finding is immutable and retained.
6. **Recorded decision** (`decisions`, `capabilities`) — named capability gap
   (`missing_information`), excluded alternatives, cost/tradeoffs, retained behaviour,
   uncertainty, reconsideration conditions and a fully satisfactory non-training-only
   outcome choosing retrieval with no adaptation spend.

## Negative / inconclusive result

The fixture retains a valid negative/inconclusive result rather than only a success: the
adaptation variant does not reach the minimum useful effect against the unmodified
baseline (`inconclusive`) and underperforms retrieval under equal budgets (`detrimental`).
The recorded decision therefore chooses the non-training alternative (`non_training`,
`chosen_intervention=retrieval`). No production or confirmatory claim is made.

## Limitations and remaining coupling

- Deterministic fixture scores are not empirical model measurements; no model training,
  GPU run or human benchmark has been executed on this Mac (AGENTS.md compute policy).
- This is an exploratory investigation; a locked confirmatory evaluation with authorized
  held-out human judgements remains pending designer calibration/authorization.
- The fixture does not establish a real capability gap or preference for Il Divino;
  real execution belongs to the authorized execution boundary (e.g. matching compute and
  cost accounting under H39).

## Verification

`uv run pytest tests/test_training.py -q`

The tests cover recipe ancestry and resume compatibility, controlled experiment outcome
classification, adaptation-decision spend guard, non-training alternatives and the
vertical-slice investigation with its retained negative result and import boundary.

# Web-interface integration programme (area Integration)

The integration programme is implemented in `src/il_conduttore/integration.py` and
composes the existing artifact, release and contract records into one user-facing
workflow:

1. **Intake and status** — approved participants with explicit task scopes submit a
   validated design brief (`submit_design_brief`); queued, running, completed, failed and
   cancelled states are recorded with history, structured failure classifications,
   user guidance and cancellation details (`transition_task_status`, `cancel_task`,
   `record_task_failure`, `task_outcome_report`).
2. **Generated source and preview** — generated source files are retained as immutable
   artifact-backed revisions (`collect_generated_source`), and browser previews are
   exposed only across an isolated boundary with a distinct identity/origin, no
   control-plane credentials, sandboxed read-only execution and restricted egress
   (`evaluate_preview_isolation`, `integrate_browser_preview`).
3. **Verification adapters** — injected functional, responsive and accessibility
   adapters must cover every brief interaction, viewport dimension and accessibility
   requirement and attach evidence; missing coverage is reported as an explicit failure
   (`run_functional_verification`, `run_responsive_verification`,
   `run_accessibility_verification`, `evaluate_revision`).
4. **Bounded correction** — refinement is permitted only under explicit, active
   authorization and stops at the lower of the brief and authorization attempt/cost
   limits, producing a new immutable revision per applied correction
   (`run_bounded_corrective_refinement`).
5. **Delivery** — successful runs deliver source, isolated preview, explicit
   per-verification status, refinement spend and an immutable delivery evidence artifact
   (`deliver_final_source_and_evidence`, `run_application_workflow`). Failed runs deliver
   nothing and report their failure or cancellation.
6. **Cross-repository contracts** — model/harness/policy/renderer compatibility is
   qualified against explicit version requirements, and an integrated release manifest
   records immutable digests only for a qualified combination
   (`qualify_contract_combination`, `publish_integrated_release_manifest`,
   `verify_integrated_release_manifest`).
7. **Audit, scenarios and comparison** — model-provider declarations are audited for
   capabilities and credential boundaries and live qualification requires an approved
   provider, authorized task list and an environment-variable credential
   (`audit_model_provider_integration`, `qualify_model_provider_adapter`); representative
   acceptance scenarios compare delivered evidence with declared expectations
   (`register_acceptance_scenarios`, `evaluate_acceptance_scenario`); the
   four-configuration harness independently quantifies model and orchestration main
   effects with their interaction and resource usage
   (`compare_four_execution_configurations`).
8. **Operational and qualification readiness support** — rollback drills restore the
   recorded known-good release through the release policy (`execute_rollback_drill`);
   the G5/private-beta readiness checklist records attributable human approvals and
   record-backed evidence while never self-certifying the gate (`record_human_approval`,
   `evaluate_g5_readiness`); and read-only readiness evaluators assemble G4 harness
   readiness, workflow qualification readiness (#110–#113) and web-interface principal
   readiness (#75) without self-certifying (`evaluate_g4_readiness`,
   `evaluate_workflow_qualification_readiness`,
   `evaluate_web_interface_principal_readiness`). Human gates H02 (product scope),
   H05 (provider credentials) and H09 (training budget) remain pending.

## Verification

`uv run pytest -q tests/test_integration_programme.py`

The tests exercise the complete workflow with deterministic injected adapters: no
network, model download, browser launch or local generation is performed. Live provider
qualification (#72), real preview browser runs, real workflow qualification runs
(#110–#113), the web-interface principal (#75), the deployment rollback drill, the G4
harness gate (#6), the private-beta readiness review and the human-gated G5 decision
require authorized infrastructure or human approval; real executions and approvals are
not recorded, and the repository support above stops short of claiming them.
