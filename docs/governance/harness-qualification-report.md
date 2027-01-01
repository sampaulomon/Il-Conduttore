# Harness qualification report — interim status

Programme ID `CON-446` (issue #73; gate G4, issue #6). Dependencies: CON-408, CON-418,
CON-430, CON-434, CON-436–CON-445. Status: **interim — not qualified**.

## Evidence retained so far

- Full suite and lint recorded on 2027-01-01 only (not a qualification claim):
  `uv run pytest -q` → 252 passed; `uv run ruff check src tests scripts` → all
  checks passed.
- Contracts and architecture: `src/il_conduttore/principals.py`
  (`manifest_requirements`, `validate_manifest`, `inventory_principal_contracts`,
  `qualify_non_design_principal`), `migration.py` (migration compatibility
  matrix, authority bounds, `register_stage` approval enforcement), `models.py`
  (model artifact contract, capability validation, `DomainVerificationAdapter`);
  `tests/test_contracts_programme.py`; docs `docs/ARCHITECTURE.md`,
  `docs/COMPATIBILITY.md`.
- Execution, persistence, and observability: `src/il_conduttore/execution.py`
  (lifecycle state machine, terminal immutability, cancellation, budgets,
  retry safety/idempotence, durable records/partial artifacts, resume/recovery,
  context integrity, trace correlation); `src/il_conduttore/observability.py`;
  `tests/test_execution_programme.py`.
- Security controls: `src/il_conduttore/security.py` (tool-permission controls,
  approvals, gateway, lifecycle); `tests/test_security_programme.py`;
  `docs/THREAT_MODEL.md`.
- Integration: `src/il_conduttore/integration.py` (providers, combined
  manifests, brief submission/status, artifact revisions, preview isolation,
  interaction/responsive/accessibility verification, bounded refinement,
  delivery/failure reporting, acceptance scenarios, outcome comparison);
  `tests/test_integration_programme.py`; `docs/VERTICAL_SLICE.md`.
- Deployment and operations support: `src/il_conduttore/deployment.py`,
  `deploy/**`, `scripts/deploy/**`, `scripts/ops/**`, `scripts/ci/**`,
  `docs/operations/**`; `tests/test_deployment_programme.py`,
  `tests/test_operations_programme.py`, `tests/test_tooling_programme.py`.
- Gate and workflow readiness: `evaluate_g4_readiness` assembles G4 readiness
  from evidence and approvals without self-certifying; the G4 criteria checklist
  is in [gate-g4-checklist.md](gate-g4-checklist.md). Workflow qualification
  readiness for #110–#113 is tracked in
  [workflow-qualification-report.md](workflow-qualification-report.md) via
  `evaluate_workflow_qualification_readiness`.

## Evidence not yet retained

Qualification still cannot be granted from code and offline tests alone. The
following gaps remain open and require human/external evidence:

- Real model-provider adapter qualification (#72) — blocked on H05 credentials
  and an authorised live provider.
- Independent security review (#57) and production access/deployment security
  assessment (#138, #140) — human security review required.
- Human approvals H05, H13, H17, H19 and H22 are pending.
- Live deployment, staging/domain/TLS, backup/restore and rollback drills
  (#76–#106, #131–#148) — blocked on H11/H12/H16/H21 credentials and drills.
- Human gate decision for G4 (#6 — see
  [gate-g4-checklist.md](gate-g4-checklist.md)), production readiness report
  (#144) and production release approval (#145–#147). No gate pass decision is
  recorded.

This report therefore remains **interim — not qualified**.

## Next steps

Complete the named human/external dependencies, retain their evidence with
links here, and only then reassess gate G4. No qualification decision may be
inferred from the offline test run alone; the workflow configurations
(#110–#113) likewise have no recorded real outcomes.
