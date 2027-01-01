# G4 — Harness qualification: checklist evidence

Programme gate G4 (issue #6). Owner: Technical owner (harness technical owner).
Human dependencies: H05, H13, H17, H19, H22 — all pending. A gate passes only when
evidence is complete and required human approvals are recorded (programme §11).

| G4 criterion | Repository evidence | Status |
|---|---|---|
| Principal-independent execution demonstrated | `src/il_conduttore/principals.py` (principal contracts, manifest validation, non-design principal qualification); `src/il_conduttore/training.py` (`run_visual_hierarchy_slice` runs unchanged for another principal id); `docs/ARCHITECTURE.md`; `tests/test_contracts_programme.py` | Contracts and offline tests present; real execution evidence not retained |
| Unsupported contracts rejected | Manifest/model artifact validation and capability checks (`principals.py`, `models.py`); `tests/test_contracts_programme.py` | Offline rejection tests present |
| Migration preserves security semantics | `src/il_conduttore/migration.py` (compatibility matrix, authority bounds, `register_stage` approval enforcement); `tests/test_contracts_programme.py` | Migration controls and offline tests present; H13/H17 approvals pending |
| Tool permissions enforced externally | `src/il_conduttore/security.py` (tool-permission controls, approvals, gateway, lifecycle); `tests/test_security_programme.py`; `docs/THREAT_MODEL.md` | Controls and offline tests present; H13 approval pending |
| Cross-session isolation demonstrated | `src/il_conduttore/security.py` (isolation and stale-authorization controls); `tests/test_security_programme.py`; `docs/THREAT_MODEL.md` | Controls and offline tests present; H13 approval pending |
| Cancellation and timeout behavior tested | `src/il_conduttore/execution.py` (lifecycle state machine, cancellation, timeout handling); `tests/test_execution_programme.py` | Offline tests present |
| Resource budgets enforced | `src/il_conduttore/execution.py` (budgets, retry safety, spend limits); `tests/test_execution_programme.py` | Controls and offline tests present; H22 approval pending |
| Duplicate effects prevented | `src/il_conduttore/execution.py` (retry safety/idempotence); `tests/test_execution_programme.py` | Offline tests present |
| Restart recovery verified | `src/il_conduttore/execution.py` (terminal immutability, durable records/partial artifacts, resume/recovery); `tests/test_execution_programme.py` | Offline tests present |
| Context restrictions preserved | `src/il_conduttore/execution.py` (context integrity); `src/il_conduttore/security.py` (stale authorization context); `tests/test_execution_programme.py`, `tests/test_security_programme.py` | Controls and offline tests present |
| Security review completed | Independent security review (#57) pending; H13, H17, H19 approvals pending; deployment security assessment (#138) and production access review (#140) pending | Pending — human security review required |
| Real provider integration qualified | `src/il_conduttore/integration.py` (provider audit and live qualification require an approved provider, authorized tasks and credentials); deterministic tests in `tests/test_integration_programme.py` | Live model-provider adapter qualification (#72) pending; H05 credentials pending |

**Decision:** not made. Only the gate owner records pass/fail on #6 with evidence and
human approval references. The readiness evaluator `evaluate_g4_readiness` assembles
readiness from evidence and approvals and never self-certifies; no gate pass may be
inferred from offline tests.

Related: [harness-qualification-report.md](harness-qualification-report.md) and
[gate-g1-checklist.md](gate-g1-checklist.md).
