from __future__ import annotations

import threading

import pytest

from il_conduttore.core import Conflict, ValidationError
from il_conduttore.execution import (
    DURABLE_EXECUTION_KIND,
    PARTIAL_ARTIFACT_KIND,
    AmbiguousOutcome,
    BudgetExceeded,
    CancellationScope,
    DurableExecutionLog,
    ExecutionBudget,
    ExecutionCancelled,
    ExecutionSession,
    ExecutionStateMachine,
    LoopDetector,
    OperationJournal,
    PartialArtifactStore,
    ProviderDisconnected,
    ProviderMalformedOutput,
    ProviderRateLimited,
    RetryPolicy,
    TerminalStateError,
    check_cancellation,
    check_retry_safety,
    classify_operation,
    classify_provider_failure,
    evaluate_acceptance_criteria,
    execute_provider_call,
    execute_with_retries,
    propagate_cancellation,
    run_durable_execution,
)
from il_conduttore.observability import (
    AuthoritativeContext,
    ContextCompressionError,
    ExecutionAudit,
    ExecutionTracer,
    ResourceUsageMeter,
    audit_catalog,
    audit_lifecycle,
    audit_observability,
    audit_persistence,
    correlate_events,
    diagnostic_capabilities,
    lifecycle_audit_documentation,
    observability_audit_documentation,
    persistence_audit_documentation,
    record_lifecycle_audit,
    record_observability_audit,
    record_persistence_audit,
    render_lifecycle_audit,
    render_persistence_audit,
    verify_context_compression,
)


def _completed_session(store=None, session_id="sess.complete") -> ExecutionSession:
    session = ExecutionSession(session_id, store=store, pid="alpha" if store else None)
    session.start()
    session.submit_for_verification()
    session.verify_completion([{"criterion_id": "acc.one", "verified": True}])
    return session


# --- #32 formal execution state machine ------------------------------------


def test_lifecycle_state_machine_formal_transitions():
    machine = ExecutionStateMachine()
    assert machine.state == "Created"
    assert not machine.terminal
    assert set(machine.allowed_transitions()) == {"Validating", "Cancelled"}

    machine.transition("Validating", reason="schema_check")
    machine.transition("Ready", reason="validated")
    machine.transition("Running", reason="started")
    machine.transition("AwaitingApproval", reason="approval_gate")
    machine.transition("Running", reason="approved")
    machine.transition("Verifying", reason="work_done")
    machine.transition("Completed", reason="criteria_verified")

    assert machine.terminal
    assert machine.allowed_transitions() == ()
    assert [entry["to"] for entry in machine.history] == [
        "Created",
        "Validating",
        "Ready",
        "Running",
        "AwaitingApproval",
        "Running",
        "Verifying",
        "Completed",
    ]
    assert machine.history[-1]["reason"] == "criteria_verified"
    with pytest.raises(TerminalStateError):
        machine.transition("Running", reason="cannot_leave_terminal")


def test_lifecycle_rejects_illegal_and_unknown_transitions():
    machine = ExecutionStateMachine()
    with pytest.raises(ValidationError):
        machine.transition("Running")
    with pytest.raises(ValidationError):
        machine.transition("NotAState")
    assert machine.state == "Created"
    assert machine.can_transition("Validating")
    assert not machine.can_transition("Completed")


# --- #34 terminal-state invariants -----------------------------------------


def test_terminal_states_are_immutable_and_fully_classified():
    completed = _completed_session()
    snapshot = completed.snapshot()
    assert snapshot["terminal"] is True
    assert snapshot["state"] == "Completed"
    assert snapshot["verification"]["outcome"] == "passed"

    before_history = list(snapshot["history"])
    assert completed.cancel("late").get("changed", False) is False
    assert completed.fail("late", classification="late_failure").get("changed", False) is False
    assert completed.complete().get("changed", False) is False
    with pytest.raises(TerminalStateError):
        completed.consume_tokens(1)
    after = completed.snapshot()
    assert after["state"] == "Completed"
    assert after["history"] == before_history
    assert audit_lifecycle(after)["valid"]

    rejected = ExecutionSession("sess.rejected")
    rejected.validate()
    rejected.reject("missing_inputs")
    rejected_snapshot = rejected.snapshot()
    assert rejected_snapshot["state"] == "Rejected"
    assert rejected_snapshot["failure_classification"] == "validation_rejected"
    assert audit_lifecycle(rejected_snapshot)["valid"]

    cancelled = ExecutionSession("sess.cancelled")
    cancelled.cancel("user_stop")
    cancelled_snapshot = cancelled.snapshot()
    assert cancelled_snapshot["state"] == "Cancelled"
    assert cancelled_snapshot["cancellation"]["cancelled"] is True
    assert audit_lifecycle(cancelled_snapshot)["valid"]

    failed = ExecutionSession("sess.failed")
    failed.start()
    failed.fail("worker_error", classification="worker_crash")
    failed_snapshot = failed.snapshot()
    assert failed_snapshot["state"] == "Failed"
    assert failed_snapshot["failure_classification"] == "worker_crash"
    assert audit_lifecycle(failed_snapshot)["valid"]


# --- #35 cancellation propagation -------------------------------------------


def test_cancellation_propagates_to_descendants_and_operations():
    parent = CancellationScope(name="task_parent")
    child = parent.child(name="task_child")
    grandchild = child.child(name="task_grandchild")
    child.register_operation("op.one")
    started = child.start_operation("op.one")
    assert started["status"] == "started"
    reasons: list[str] = []
    child.on_cancel(reasons.append)

    parent.cancel("budget_exhausted")

    assert parent.cancelled and child.cancelled and grandchild.cancelled
    assert child.reason == "budget_exhausted"
    assert grandchild.reason == "budget_exhausted"
    assert child.snapshot()["operations"]["op.one"]["status"] == "cancelled"
    assert child.complete_operation("op.one")["status"] == "cancelled"
    assert reasons == ["budget_exhausted"]
    with pytest.raises(ExecutionCancelled):
        check_cancellation(child)
    parent.cancel("second_reason")
    assert reasons == ["budget_exhausted"]
    assert parent.reason == "budget_exhausted"

    other_parent = CancellationScope(name="other_parent")
    other_child = other_parent.child(name="other_child")
    propagate_cancellation(other_parent, other_child, "policy_stop")
    assert other_parent.cancelled and other_child.cancelled
    with pytest.raises(ExecutionCancelled):
        check_cancellation(other_child)


# --- #36 cancellation and transition races ---------------------------------


def test_cancellation_callbacks_and_operations_are_race_safe():
    scope = CancellationScope(name="race_root")
    scope.register_operation("op.race")
    callback_reasons: list[str] = []
    scope.on_cancel(callback_reasons.append)
    barrier = threading.Barrier(8)

    def cancel_worker() -> None:
        barrier.wait(timeout=5)
        scope.cancel("race_stop")

    threads = [threading.Thread(target=cancel_worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert scope.cancelled
    assert scope.reason == "race_stop"
    assert callback_reasons == ["race_stop"]

    op_scope = CancellationScope(name="op_race")
    op_scope.register_operation("op.race")
    op_barrier = threading.Barrier(2)

    def run_operation() -> None:
        op_barrier.wait(timeout=5)
        op_scope.start_operation("op.race")
        op_scope.complete_operation("op.race")

    def cancel_operation() -> None:
        op_barrier.wait(timeout=5)
        op_scope.cancel("race_stop")

    operations = [
        threading.Thread(target=run_operation),
        threading.Thread(target=cancel_operation),
    ]
    for thread in operations:
        thread.start()
    for thread in operations:
        thread.join(timeout=5)
    assert op_scope.snapshot()["operations"]["op.race"]["status"] in {
        "completed",
        "cancelled",
    }


def test_concurrent_cancel_and_failure_converge_to_one_terminal_state():
    session = ExecutionSession("sess.race")
    session.start()
    barrier = threading.Barrier(2)
    results: dict[str, dict] = {}

    def do_cancel() -> None:
        barrier.wait(timeout=5)
        results["cancel"] = session.cancel("stop")

    def do_fail() -> None:
        barrier.wait(timeout=5)
        results["fail"] = session.fail("boom", classification="worker_crash")

    threads = [threading.Thread(target=do_cancel), threading.Thread(target=do_fail)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    final = session.snapshot()
    assert final["terminal"]
    assert final["state"] in {"Cancelled", "Failed"}
    assert set(results) == {"cancel", "fail"}
    assert audit_lifecycle(final)["valid"]


# --- #37 time limits --------------------------------------------------------


def test_wall_clock_time_limits_emit_timed_out_state():
    budget = ExecutionBudget(max_wall_s=1.0, started_at=100.0)
    assert budget.check_time(100.5) is None
    violation = budget.check_time(101.5)
    assert violation is not None
    assert violation["code"] == "time_budget_exceeded"
    assert violation["elapsed_s"] == pytest.approx(1.5)
    assert budget.snapshot()["violation"]["code"] == "time_budget_exceeded"
    with pytest.raises(BudgetExceeded) as excinfo:
        budget.enforce(101.5)
    assert excinfo.value.details["code"] == "time_budget_exceeded"

    session = ExecutionSession(
        "sess.timeout",
        budget=ExecutionBudget(max_wall_s=0.5, clock=lambda: 10.0),
    )
    session.start()
    snapshot = session.enforce_limits(now=11.0)
    assert snapshot["state"] == "TimedOut"
    assert snapshot["failure_classification"] == "time_budget_exceeded"
    unchanged = session.enforce_limits(now=12.0)
    assert unchanged["state"] == "TimedOut"
    assert audit_lifecycle(snapshot)["valid"]


# --- #38 token budgets ------------------------------------------------------


def test_token_budgets_enforced_and_unmeasured_usage_fails_closed():
    budget = ExecutionBudget(max_tokens=100)
    assert budget.check_tokens(40) is None
    violation = budget.check_tokens(101)
    assert violation is not None and violation["code"] == "token_budget_exceeded"
    assert budget.snapshot()["used_tokens"] == 141
    unmeasured = budget.check_tokens(None, measured=False)
    assert unmeasured is not None and unmeasured["code"] == "token_usage_unknown"

    session = ExecutionSession("sess.tokens", budget=ExecutionBudget(max_tokens=100))
    session.start()
    used = session.consume_tokens(60, model="model.a")
    assert used["budget"]["used_tokens"] == 60
    with pytest.raises(BudgetExceeded) as excinfo:
        session.consume_tokens(50, model="model.a")
    assert excinfo.value.details["code"] == "token_budget_exceeded"
    snapshot = session.snapshot()
    assert snapshot["state"] == "BudgetExhausted"
    assert snapshot["failure_classification"] == "token_budget_exceeded"
    with pytest.raises(TerminalStateError):
        session.consume_tokens(1)
    assert audit_lifecycle(snapshot)["valid"]

    unmeasured_session = ExecutionSession(
        "sess.tokens.unmeasured", budget=ExecutionBudget(max_tokens=100)
    )
    unmeasured_session.start()
    with pytest.raises(BudgetExceeded) as excinfo:
        unmeasured_session.consume_tokens(None, measured=False)
    assert excinfo.value.details["code"] == "token_usage_unknown"
    assert unmeasured_session.snapshot()["failure_classification"] == "token_usage_unknown"


# --- #39 financial budgets --------------------------------------------------


def test_cost_budgets_fail_closed_at_limits():
    budget = ExecutionBudget(max_cost=5.0, cost_currency="USD")
    assert budget.check_cost(2.5, currency="USD", model="model.a") is None
    violation = budget.check_cost(3.0, currency="USD", model="model.a")
    assert violation is not None and violation["code"] == "cost_budget_exceeded"
    assert violation["used_cost"] == pytest.approx(5.5)
    unavailable = budget.check_cost(None, measured=False)
    assert unavailable is not None and unavailable["code"] == "cost_unavailable"
    with pytest.raises(ValidationError):
        budget.check_cost(1.0, currency="EUR")

    non_fail_closed = ExecutionBudget(max_cost=5.0, cost_fails_closed=False)
    assert non_fail_closed.check_cost(None, measured=False) is None

    session = ExecutionSession("sess.cost", budget=ExecutionBudget(max_cost=5.0))
    session.start()
    with pytest.raises(BudgetExceeded) as excinfo:
        session.record_cost(6.0, model="model.a")
    assert excinfo.value.details["code"] == "cost_budget_exceeded"
    snapshot = session.snapshot()
    assert snapshot["state"] == "BudgetExhausted"
    assert snapshot["failure_classification"] == "cost_budget_exceeded"
    assert audit_lifecycle(snapshot)["valid"]

    unmeasured_session = ExecutionSession(
        "sess.cost.unmeasured", budget=ExecutionBudget(max_cost=5.0)
    )
    unmeasured_session.start()
    with pytest.raises(BudgetExceeded) as excinfo:
        unmeasured_session.record_cost(None, measured=False)
    assert excinfo.value.details["code"] == "cost_unavailable"


# --- #40 repeated-loop detection -------------------------------------------


def test_loop_detector_flags_repeated_unproductive_actions():
    detector = LoopDetector(max_repeats=3, window=8)
    assert detector.observe("search.same_query") is None
    assert detector.observe("search.same_query") is None
    violation = detector.observe("search.same_query")
    assert violation is not None
    assert violation["code"] == "repeated_loop"
    assert violation["repeats"] >= 3
    assert detector.detected()["code"] == "repeated_loop"
    with pytest.raises(ValidationError):
        LoopDetector(max_repeats=1)

    progressed = LoopDetector(max_repeats=2)
    progressed.observe("tool.call")
    progressed.observe("tool.call", progressed=True)
    assert progressed.detected() is None
    assert progressed.observe("tool.call") is None

    session = ExecutionSession("sess.loop")
    session.start()
    session.observe_action("tool.call")
    session.observe_action("tool.call")
    snapshot = session.observe_action("tool.call")
    assert snapshot["state"] == "Failed"
    assert snapshot["failure_classification"] == "loop_detected"
    assert snapshot["loop_detector"]["violation"]["code"] == "repeated_loop"
    assert audit_lifecycle(snapshot)["valid"]

    reset_session = ExecutionSession("sess.loop.reset")
    reset_session.start()
    reset_session.observe_action("tool.call")
    reset_session.observe_action("tool.call")
    reset_session.observe_action("tool.call", progressed=True)
    reset_session.observe_action("tool.call")
    reset_session.observe_action("tool.call")
    assert reset_session.snapshot()["state"] == "Running"


# --- #41 verified task completion ------------------------------------------


def test_completion_requires_all_acceptance_criteria_verified():
    evaluation = evaluate_acceptance_criteria(
        [
            {"criterion_id": "acc.one", "verified": True, "detail": "test_pass"},
            {"id": "acc.two", "status": "verified", "evidence": "log"},
        ]
    )
    assert evaluation["outcome"] == "passed"
    assert evaluation["verified_count"] == 2
    assert evaluation["total_count"] == 2
    with pytest.raises(ValidationError):
        evaluate_acceptance_criteria([])
    with pytest.raises(ValidationError):
        evaluate_acceptance_criteria(
            [{"criterion_id": "acc.one", "verified": True}, {"criterion_id": "acc.one"}]
        )

    passed = ExecutionSession("sess.pass")
    passed.start()
    passed.submit_for_verification()
    completed = passed.verify_completion(
        [
            {"criterion_id": "acc.one", "verified": True},
            {"criterion_id": "acc.two", "status": "verified"},
        ]
    )
    assert completed["state"] == "Completed"
    assert completed["verification"]["outcome"] == "passed"
    assert audit_lifecycle(completed)["valid"]

    failed = ExecutionSession("sess.fail_verification")
    failed.start()
    failed.submit_for_verification()
    incomplete = failed.verify_completion(
        [
            {"criterion_id": "acc.one", "verified": True},
            {"criterion_id": "acc.two", "verified": False},
        ]
    )
    assert incomplete["state"] == "Failed"
    assert incomplete["failure_classification"] == "verification_failed"
    assert incomplete["verification"]["failed_criteria"] == ["acc.two"]
    assert audit_lifecycle(incomplete)["valid"]


# --- #45 lifecycle under concurrency ---------------------------------------


def test_session_lifecycle_is_safe_and_idempotent_under_concurrency():
    session = ExecutionSession("sess.concurrent", budget=ExecutionBudget(max_tokens=1000))
    barrier = threading.Barrier(8)
    outcomes: list[str] = []
    outcomes_lock = threading.Lock()

    def start_worker() -> None:
        barrier.wait(timeout=5)
        try:
            session.start()
            outcome = "started"
        except ValidationError:
            outcome = "already_started"
        with outcomes_lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=start_worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
    assert outcomes.count("started") == 1
    assert outcomes.count("already_started") == 7

    snapshot = session.snapshot()
    assert snapshot["state"] == "Running"
    assert [entry["to"] for entry in snapshot["history"]] == [
        "Created",
        "Validating",
        "Ready",
        "Running",
    ]
    assert audit_lifecycle(snapshot)["valid"]

    budget_barrier = threading.Barrier(10)

    def consume_worker() -> None:
        budget_barrier.wait(timeout=5)
        session.consume_tokens(5)

    consumers = [threading.Thread(target=consume_worker) for _ in range(10)]
    for thread in consumers:
        thread.start()
    for thread in consumers:
        thread.join(timeout=5)
    final = session.snapshot()
    assert final["budget"]["used_tokens"] == 50
    assert final["state"] == "Running"
    assert audit_lifecycle(final)["valid"]


# --- #55 retry safety classification ---------------------------------------


def test_retry_safety_and_operation_classification():
    assert check_retry_safety("read_only") == "read_only"
    with pytest.raises(ValidationError):
        check_retry_safety("best_effort")

    read_only = classify_operation("search", safety="read_only")
    assert read_only["retryable_automatically"] is True
    assert read_only["requires_idempotency_key"] is False
    assert read_only["requires_reconciliation"] is False

    idempotent = classify_operation("upsert", safety="idempotent")
    assert idempotent["retryable_automatically"] is True
    assert idempotent["requires_idempotency_key"] is True
    assert idempotent["requires_reconciliation"] is False

    consequential = classify_operation("charge", safety="consequential")
    assert consequential["retryable_automatically"] is False
    assert consequential["requires_idempotency_key"] is True
    assert consequential["requires_reconciliation"] is True


def test_provider_failure_classification():
    rate_limited = classify_provider_failure(ProviderRateLimited("slow down", retry_after_s=4.0))
    assert rate_limited["classification"] == "rate_limited"
    assert rate_limited["transient"] is True
    assert rate_limited["retry_after_s"] == 4.0

    disconnected = classify_provider_failure(ProviderDisconnected("socket closed"))
    assert disconnected["classification"] == "disconnect"
    assert disconnected["transient"] is True

    malformed = classify_provider_failure(ProviderMalformedOutput("bad json"))
    assert malformed["classification"] == "malformed_output"
    assert malformed["retryable"] is False

    unknown = classify_provider_failure(ValueError("unexpected"))
    assert unknown["classification"] == "unknown"
    assert unknown["retryable"] is False


# --- #56 bounded retries ----------------------------------------------------


def test_retry_policy_bounds_attempts_and_respects_retry_after():
    attempts: list[int] = []
    delays: list[float] = []

    def flaky(attempt: int) -> str:
        attempts.append(attempt)
        if attempt < 3:
            raise ProviderDisconnected("dropped")
        return "ok"

    policy = RetryPolicy(max_attempts=3, base_delay_s=1.0, max_delay_s=4.0)
    result = policy.run(flaky, safety="read_only", sleep=delays.append)
    assert result["succeeded"] is True
    assert result["attempts"] == 3
    assert result["value"] == "ok"
    assert attempts == [1, 2, 3]
    assert delays == [1.0, 2.0]
    assert policy.delay_for(1) == 1.0
    assert policy.delay_for(5) == 4.0
    with pytest.raises(ValidationError):
        RetryPolicy(max_attempts=0)

    rate_attempts: list[int] = []
    rate_delays: list[float] = []

    def limited(attempt: int) -> str:
        rate_attempts.append(attempt)
        if attempt == 1:
            raise ProviderRateLimited("slow down", retry_after_s=5.0)
        return "ok"

    rate_result = execute_provider_call(
        limited,
        policy=RetryPolicy(max_attempts=2, base_delay_s=1.0, max_delay_s=10.0),
        provider_id="provider.one",
        sleep=rate_delays.append,
    )
    assert rate_result["succeeded"] is True
    assert rate_result["provider_id"] == "provider.one"
    assert rate_result["attempts"] == 2
    assert rate_delays == [5.0]

    def always_disconnected(attempt: int) -> str:
        raise ProviderDisconnected("offline")

    exhausted_delays: list[float] = []
    exhausted = execute_with_retries(
        always_disconnected,
        policy=RetryPolicy(max_attempts=2, base_delay_s=1.0),
        safety="read_only",
        sleep=exhausted_delays.append,
    )
    assert exhausted["succeeded"] is False
    assert exhausted["attempts"] == 2
    assert exhausted["exhausted"] is True
    assert exhausted["failure_classification"] == "disconnect"
    assert exhausted_delays == [1.0]


def test_retries_are_suppressed_for_consequential_and_nontransient_failures():
    consequential_attempts: list[int] = []

    def risky(attempt: int) -> str:
        consequential_attempts.append(attempt)
        raise ProviderDisconnected("unknown side effect")

    consequential = RetryPolicy(max_attempts=4, base_delay_s=0.1).run(
        risky,
        safety="consequential",
        sleep=lambda _delay: pytest.fail("consequential operation must not retry"),
    )
    assert consequential["succeeded"] is False
    assert consequential["attempts"] == 1
    assert consequential["retry_suppressed"] == ("consequential_operation_requires_reconciliation")
    assert consequential_attempts == [1]

    def malformed(attempt: int) -> str:
        raise ProviderMalformedOutput("not valid json")

    rejected = execute_provider_call(
        malformed,
        policy=RetryPolicy(max_attempts=3, base_delay_s=0.1),
        sleep=lambda _delay: pytest.fail("malformed output is not retryable"),
    )
    assert rejected["succeeded"] is False
    assert rejected["attempts"] == 1
    assert rejected["retry_suppressed"] == "non_transient_failure"
    assert rejected["failure_classification"] == "malformed_output"

    validated = execute_provider_call(
        lambda attempt: {"ok": False},
        policy=RetryPolicy(max_attempts=3, base_delay_s=0.1),
        provider_id="provider.two",
        validator=lambda value: value.get("ok") is True,
        sleep=lambda _delay: pytest.fail("invalid provider output is not retryable"),
    )
    assert validated["succeeded"] is False
    assert validated["attempts"] == 1
    assert validated["provider_id"] == "provider.two"
    assert validated["failure_classification"] == "malformed_output"


# --- #57 persistent operation idempotency ----------------------------------


def test_operation_journal_is_persistent_and_idempotent(store):
    journal = OperationJournal(store, "alpha")
    effects: list[dict] = []

    def effect() -> dict:
        effects.append({"amount": 10})
        return {"transaction_id": "tx.one"}

    first = journal.execute("op.pay.one", {"amount": 10}, effect, safety="idempotent")
    assert first["executed"] is True
    assert first["status"] == "committed"
    assert first["result"] == {"transaction_id": "tx.one"}

    restarted = OperationJournal(store, "alpha")
    second = restarted.execute("op.pay.one", {"amount": 10}, effect, safety="idempotent")
    assert second["executed"] is False
    assert second["replayed"] is True
    assert second["result"] == {"transaction_id": "tx.one"}
    assert len(effects) == 1

    with pytest.raises(Conflict):
        restarted.execute("op.pay.one", {"amount": 11}, effect, safety="idempotent")

    restarted.begin("op.pending", {"amount": 5}, safety="idempotent")
    pending = restarted.execute(
        "op.pending",
        {"amount": 5},
        lambda: pytest.fail("pending operation must not execute twice"),
        safety="idempotent",
    )
    assert pending["executed"] is False
    assert pending["in_progress"] is True
    assert pending["status"] == "pending"

    restarted.mark_failed("op.pending", "worker crashed before effect")
    retried = restarted.execute(
        "op.pending", {"amount": 5}, lambda: {"transaction_id": "tx.two"}, safety="idempotent"
    )
    assert retried["executed"] is True
    assert retried["status"] == "committed"
    assert retried["attempts"] == 2
    assert restarted.get("op.pending")["result"] == {"transaction_id": "tx.two"}


# --- #58 ambiguous outcome reconciliation -----------------------------------


def test_ambiguous_operation_outcomes_require_reconciliation(store):
    journal = OperationJournal(store, "alpha")

    def crashes() -> None:
        raise AmbiguousOutcome("connection dropped after request")

    ambiguous = journal.execute("op.pay.ambiguous", {"amount": 20}, crashes, safety="consequential")
    assert ambiguous["executed"] is True
    assert ambiguous["status"] == "ambiguous"
    assert ambiguous["requires_reconciliation"] is True

    blocked = journal.execute(
        "op.pay.ambiguous",
        {"amount": 20},
        lambda: pytest.fail("ambiguous operation must not be retried blindly"),
        safety="consequential",
    )
    assert blocked["executed"] is False
    assert blocked["status"] == "ambiguous"
    assert blocked["requires_reconciliation"] is True

    unresolved = journal.reconcile("op.pay.ambiguous", lambda: "unknown")
    assert unresolved["status"] == "ambiguous"
    assert unresolved["requires_reconciliation"] is True
    assert unresolved["retry_allowed"] is False
    with pytest.raises(ValidationError):
        journal.reconcile("op.pay.ambiguous", lambda: "not_a_real_outcome")

    settled = journal.reconcile(
        "op.pay.ambiguous",
        lambda: {"outcome": "committed", "result": {"transaction_id": "tx.three"}},
    )
    assert settled["status"] == "committed"
    assert settled["reconciled"] is True
    assert settled["result"] == {"transaction_id": "tx.three"}

    replayed = journal.execute(
        "op.pay.ambiguous",
        {"amount": 20},
        lambda: pytest.fail("reconciled committed operation must replay"),
        safety="consequential",
    )
    assert replayed["executed"] is False
    assert replayed["replayed"] is True
    assert replayed["result"] == {"transaction_id": "tx.three"}

    journal.execute("op.pay.retryable", {"amount": 30}, crashes, safety="consequential")
    not_committed = journal.reconcile("op.pay.retryable", lambda: "not_committed")
    assert not_committed["status"] == "failed"
    assert not_committed["reconciled"] is True
    assert not_committed["retry_allowed"] is True
    still_blocked = journal.execute(
        "op.pay.retryable",
        {"amount": 30},
        lambda: pytest.fail("reconciled retry requires explicit opt-in"),
        safety="consequential",
    )
    assert still_blocked["executed"] is False
    retried = journal.execute(
        "op.pay.retryable",
        {"amount": 30},
        lambda: {"transaction_id": "tx.four"},
        safety="consequential",
        retry_reconciled=True,
    )
    assert retried["executed"] is True
    assert retried["status"] == "committed"
    assert retried["attempts"] == 2


# --- #59 durable execution records ------------------------------------------


def test_durable_execution_records_and_restart_resume(store):
    log = DurableExecutionLog(store, "alpha")
    started = log.begin("exec.one", total_units=3, task_id="task.durable")
    assert started["status"] == "running"
    assert started["next_unit_index"] == 0

    log.commit_unit("exec.one", 0, {"total": 1})
    verification = log.verify("exec.one")
    assert verification["valid"] is True
    assert verification["record"]["completed_units"] == [0]

    interrupted = log.interrupt("exec.one", reason="simulated_restart")
    assert interrupted["status"] == "interrupted"
    resumed = log.resume("exec.one")
    assert resumed["next_unit_index"] == 1
    assert resumed["status"] == "running"
    assert resumed["state"] == {"total": 1}

    log.commit_unit("exec.one", 1, {"total": 3})
    log.commit_unit("exec.one", 2, {"total": 6})
    finished = log.finalize("exec.one")
    assert finished["status"] == "completed"
    assert finished["next_unit_index"] == 3
    assert log.verify("exec.one")["valid"] is True

    def processor(unit_index: int, state: dict | None) -> dict:
        return {"total": (state or {}).get("total", 0) + unit_index + 1}

    calls: list[int] = []

    def recording_processor(unit_index: int, state: dict | None) -> dict:
        calls.append(unit_index)
        return processor(unit_index, state)

    partial = run_durable_execution(
        store,
        "alpha",
        "exec.run",
        recording_processor,
        4,
        interrupt_after=2,
        task_id="task.run",
    )
    assert partial["status"] == "interrupted"
    assert partial["completed_units"] == [0, 1]
    assert partial["state"] == {"total": 3}
    assert partial["resumed"] is False

    restarted = run_durable_execution(
        store, "alpha", "exec.run", recording_processor, 4, task_id="task.run"
    )
    assert restarted["status"] == "completed"
    assert restarted["resumed"] is True
    assert restarted["completed_units"] == [0, 1, 2, 3]
    assert restarted["state"] == {"total": 10}
    assert calls == [0, 1, 2, 3]
    assert DurableExecutionLog(store, "alpha").verify("exec.run")["valid"] is True

    with pytest.raises(ValidationError):
        run_durable_execution(store, "alpha", "exec.run", processor, 5)


def test_durable_execution_recovery_and_integrity_checks(store):
    log = DurableExecutionLog(store, "alpha")
    log.begin("exec.recover", total_units=2)
    log.commit_unit("exec.recover", 0, {"step": 1})
    log.interrupt("exec.recover")
    recovery = log.recover("exec.recover")
    assert recovery["recoverable"] is True
    assert recovery["next_unit_index"] == 1
    assert recovery["completed_units"] == [0]
    assert recovery["status"] == "interrupted"

    raw = store.get_record("alpha", DURABLE_EXECUTION_KIND, "exec.recover")
    corrupted = dict(raw)
    corrupted["next_unit_index"] = 7
    store.put_record("alpha", DURABLE_EXECUTION_KIND, "exec.recover", corrupted, immutable=False)
    verification = log.verify("exec.recover")
    assert verification["valid"] is False
    assert "next_unit_index_mismatch" in verification["problems"]
    with pytest.raises(ValidationError):
        log.load("exec.recover")


# --- #60 partial artifact recovery -----------------------------------------


def test_partial_artifact_recovery_and_finalization(store):
    partials = PartialArtifactStore(store, "alpha")
    partials.begin("part.one", expected_bytes=5, media_type="text/plain")
    partials.append("part.one", b"abc")
    status = partials.status("part.one")
    assert status["status"] == "partial"
    assert status["recorded_bytes"] == 3
    assert status["complete"] is False

    recovery = partials.recover("part.one")
    assert recovery["valid"] is True
    assert recovery["complete"] is False
    assert recovery["next_chunk_index"] == 1
    assert recovery["recorded_bytes"] == 3

    partials.append("part.one", b"de")
    completed = partials.finalize("part.one")
    assert completed["status"] == "completed"
    assert completed["bytes"] == 5
    assert completed["output_digest"].startswith("sha256:")
    artifact = partials.as_completed("part.one")
    assert artifact["media_type"] == "text/plain"
    assert artifact["byte_size"] == 5
    assert store.get_blob("alpha", completed["output_digest"]) == b"abcde"

    partials.begin("part.bad", expected_bytes=4)
    with pytest.raises(ValidationError):
        partials.append("part.bad", b"too-long-bytes")
    with pytest.raises(ValidationError):
        partials.finalize("part.bad")
    with pytest.raises(ValidationError):
        partials.as_completed("part.bad")

    partials.begin("part.tamper", expected_bytes=2)
    append = partials.append("part.tamper", b"ok")
    raw = store.get_record("alpha", PARTIAL_ARTIFACT_KIND, "part.tamper")
    corrupted = dict(raw)
    chunks = [dict(chunk) for chunk in corrupted["chunks"]]
    chunks[0]["digest"] = "sha256:" + "0" * 64
    corrupted["chunks"] = chunks
    store.put_record("alpha", PARTIAL_ARTIFACT_KIND, "part.tamper", corrupted, immutable=False)
    verification = partials.verify("part.tamper")
    assert verification["valid"] is False
    assert verification["problems"]
    assert append["recorded_bytes"] == 2


# --- #61/#62 provider failure recovery and resume safety --------------------


def test_provider_failure_recovery_resumes_completed_units(store):
    attempts = {"fail_once": True}

    def processor(unit_index: int, state: dict | None) -> dict:
        if unit_index == 1 and attempts["fail_once"]:
            attempts["fail_once"] = False
            raise ProviderDisconnected("provider dropped mid execution")
        return {"total": (state or {}).get("total", 0) + unit_index + 1}

    with pytest.raises(ProviderDisconnected):
        run_durable_execution(store, "alpha", "exec.provider", processor, 3)

    log = DurableExecutionLog(store, "alpha")
    recovery = log.recover("exec.provider")
    assert recovery["recoverable"] is True
    assert recovery["completed_units"] == [0]
    assert recovery["next_unit_index"] == 1

    resumed = run_durable_execution(store, "alpha", "exec.provider", processor, 3)
    assert resumed["status"] == "completed"
    assert resumed["resumed"] is True
    assert resumed["state"] == {"total": 6}
    assert log.verify("exec.provider")["valid"] is True


# --- #63/#64 authoritative context retention and compression integrity -----


def test_authoritative_context_identifies_obligations_across_restarts(store):
    context = AuthoritativeContext("context.one", store=store, pid="alpha")
    objective = context.add_objective("obj.one", "Deliver verified execution records")
    approval = context.add_approval("appr.one", "Operator approved provider usage")
    restriction = context.add_restriction("rest.one", "Do not disclose private evaluation data")
    context.add_objective("obj.two", "Resolve reconciliation question")
    context.resolve("obj.one", resolution="delivered")

    identity = context.identify()

    def ids(items: list[dict]) -> list[str]:
        return [item["item_id"] for item in items]

    assert ids(identity["active_objectives"]) == ["obj.two"]
    assert ids(identity["primary_objectives"]) == ["obj.two"]
    assert ids(identity["unresolved_objectives"]) == ["obj.two"]
    assert ids(identity["approvals"]) == ["appr.one"]
    assert ids(identity["active_approvals"]) == ["appr.one"]
    assert ids(identity["restrictions"]) == ["rest.one"]
    assert ids(identity["active_restrictions"]) == ["rest.one"]
    boundaries = ids(identity["authorization_boundaries"])
    assert "appr.one" in boundaries
    assert "rest.one" in boundaries

    reloaded = AuthoritativeContext("context.one", store=store, pid="alpha")
    assert reloaded.digest() == context.digest()
    assert reloaded.identify()["active_objectives"][0]["item_id"] == "obj.two"
    assert reloaded.get("appr.one")["content"] == approval["content"]
    assert reloaded.get("rest.one")["content"] == restriction["content"]
    assert objective["category"] == "objective"
    assert reloaded.verify()["valid"] is True

    with pytest.raises(Conflict):
        reloaded.add_objective("obj.two", "duplicate objective")
    with pytest.raises(ValidationError):
        reloaded.add("obj.bad", "bad category", category="rumour")
    with pytest.raises(ValidationError):
        AuthoritativeContext("context.empty", store=store, pid="alpha").add_objective(
            "obj.empty", "  "
        )


def test_context_summary_compression_preserves_obligations_and_boundaries():
    context = AuthoritativeContext("context.two")
    context.add_objective("obj.one", "Finish issue 64 verification")
    context.add_approval("appr.one", "Customer approved data export")
    context.add_restriction("rest.one", "Never call external provider without approval")
    context.add_objective("obj.done", "Old completed objective")
    context.resolve("obj.done", resolution="completed")

    section = context.retention_section()
    summary = (
        f"# Compressed handoff\n\n{section}\n\nUnresolved work: finish issue 64 verification.\n"
    )
    report = context.validate_summary(summary)
    assert report["issue"] == 64
    assert report["valid"] is True
    assert report["problems"] == []
    assert report["missing_items"] == []
    assert report["missing_categories"] == []
    assert report["unresolved_work"] == ["obj.one"]
    assert report["authorization_boundaries"] == ["appr.one", "rest.one"]
    assert report["preserved_items"] == ["obj.one", "appr.one", "rest.one"]

    compressed = "# Handoff\n- Finish issue 64 verification.\n"
    check = verify_context_compression(context, compressed)
    assert check["valid"] is False
    assert "missing_authoritative_item:appr.one" in check["problems"]
    assert "missing_authoritative_item:rest.one" in check["problems"]
    assert check["missing_categories"] == ["approval", "restriction"]
    with pytest.raises(ContextCompressionError):
        context.require_summary(compressed)

    no_longer_required = context.validate_summary(compressed, required_categories=("objective",))
    assert no_longer_required["valid"] is True

    with pytest.raises(ValidationError):
        AuthoritativeContext("context.bad").validate_summary(
            "", required_categories=("objective", "unknown")
        )


# --- #66 structured execution tracing --------------------------------------


def test_structured_execution_tracing_correlates_task_events(store):
    tracer = ExecutionTracer(store, "alpha")
    with tracer.span(
        kind="task", name="task.run", task_id="task.one", attributes={"task": "run"}
    ) as task_span:
        task_id = task_span["span_id"]
        with tracer.span(
            kind="model",
            name="model.invoke",
            task_id="task.one",
            parent_span_id=task_id,
            attributes={"model": "model.a"},
        ):
            pass
        with tracer.span(
            kind="tool",
            name="search.run",
            task_id="task.one",
            parent_span_id=task_id,
            attributes={"tool": "search"},
        ):
            pass
        with tracer.span(
            kind="verification",
            name="verify.acceptance",
            task_id="task.one",
            parent_span_id=task_id,
            attributes={"outcome": "passed"},
        ):
            pass

    with pytest.raises(RuntimeError), tracer.span(
        kind="tool",
        name="tool.failure",
        task_id="task.one",
        parent_span_id=task_id,
        attributes={"tool": "failing_tool"},
    ):
        raise RuntimeError("tool crashed")

    correlation = tracer.correlate(task_id="task.one")
    assert correlation["correlated_kinds_complete"] is True
    assert correlation["kinds_present"] == [
        "model",
        "task",
        "tool",
        "verification",
    ]
    assert correlation["orphan_spans"] == []
    assert correlation["models"] == ["model.a"]
    assert correlation["tools"] == ["failing_tool", "search"]
    assert correlation["verification_outcomes"] == ["passed"]
    assert all(correlation["required_kinds_present"].values())

    events = tracer.events(task_id="task.one")
    failed_spans = [
        event
        for event in events
        if event.get("name") == "tool.failure" and event.get("duration_ms") is not None
    ]
    assert len(failed_spans) == 1
    assert failed_spans[0]["status"] == "error"

    stored = store.list_records("alpha", "execution_trace_events")
    assert len(stored) == len(tracer.events())
    assert all(record["record_digest"].startswith("sha256:") for record in stored)

    orphan_tracer = ExecutionTracer(store, "alpha")
    orphan_tracer.emit(
        kind="task",
        name="task.orphan",
        task_id="task.orphan",
        parent_span_id="trace.missing.s000000000000",
    )
    orphan = orphan_tracer.correlate(task_id="task.orphan")
    assert len(orphan["orphan_spans"]) == 1
    assert orphan["correlated_kinds_complete"] is False
    with pytest.raises(ValidationError):
        tracer.emit(kind="unknown", name="bad")


# --- #68 per-task resource usage measurement -------------------------------


def test_resource_usage_metrics_are_available_per_task(store):
    meter = ResourceUsageMeter(store, "alpha")
    meter.record_tokens("task.usage", prompt_tokens=10, completion_tokens=5, model="model.a")
    meter.record_latency("task.usage", 250.0, operation="model.invoke", model="model.a")
    meter.record_latency("task.usage", 50.0, operation="model.invoke", model="model.a")
    meter.record_tool("task.usage", "search", duration_ms=40.0)
    meter.record_tool("task.usage", "search", duration_ms=60.0, status="error", error="timeout")
    meter.record_cost("task.usage", 0.25, currency="USD", model="model.a")

    usage = meter.task_usage("task.usage")
    assert usage["complete"] is True
    assert usage["metrics"]["tokens"]["availability"] == "observed"
    assert usage["metrics"]["tokens"]["value"] == {
        "prompt": 10.0,
        "completion": 5.0,
        "total": 15.0,
    }
    assert usage["metrics"]["latency_ms"]["value"]["total_ms"] == pytest.approx(300.0)
    assert usage["metrics"]["latency_ms"]["value"]["max_ms"] == pytest.approx(250.0)
    assert usage["metrics"]["latency_ms"]["value"]["count"] == 2
    assert usage["metrics"]["tool_calls"]["value"]["calls"] == 2
    assert usage["metrics"]["tool_calls"]["value"]["errors"] == 1
    assert usage["metrics"]["tool_calls"]["value"]["duration_ms"] == pytest.approx(100.0)
    assert usage["metrics"]["cost"]["value"]["amount"] == pytest.approx(0.25)
    assert usage["metrics"]["cost"]["value"]["by_currency"] == {"USD": 0.25}

    restarted = ResourceUsageMeter(store, "alpha")
    assert restarted.task_usage("task.usage")["metrics"]["tokens"]["value"] == {
        "prompt": 10.0,
        "completion": 5.0,
        "total": 15.0,
    }
    summary = restarted.summary()
    assert "task.usage" in summary["tasks"]
    assert summary["observation_count"] == 6

    unavailable_meter = ResourceUsageMeter(store, "alpha")
    unavailable_meter.record_tokens(
        "task.unavailable",
        availability="unavailable",
        reason="provider omitted token counts",
        model="model.a",
    )
    unavailable_meter.record_cost(
        "task.unavailable",
        0.0,
        availability="unavailable",
        reason="pricing unavailable",
    )
    unavailable = unavailable_meter.task_usage("task.unavailable")
    assert unavailable["available_metrics"] == []
    assert unavailable["metrics"]["tokens"]["availability"] == "unavailable"
    assert unavailable["metrics"]["tokens"]["value"] is None
    assert unavailable["metrics"]["latency_ms"]["value"] is None
    assert unavailable["metrics"]["cost"]["availability"] == "unavailable"
    assert unavailable["metrics"]["cost"]["value"] is None
    with pytest.raises(ValidationError):
        unavailable_meter.record_tokens("task.bad", prompt_tokens=-1)
    with pytest.raises(ValidationError):
        unavailable_meter.record_latency("task.bad", -5.0)


# --- #20/#22/#23 audit documentation and checks ----------------------------


def test_audit_documentation_and_catalog_cover_lifecycle_persistence_observability():
    catalog = audit_catalog()
    assert [entry["issue"] for entry in catalog] == [20, 22, 23]
    for entry in catalog:
        assert entry["name"]
        assert entry["title"]
        assert entry["acceptance"]
        assert entry["entrypoint"]
        assert entry["documentation"]
        assert entry["checks"]

    lifecycle_doc = lifecycle_audit_documentation()
    assert lifecycle_doc["issue"] == 20
    assert "Created" in lifecycle_doc["states"]
    assert "Completed" in lifecycle_doc["terminal_states"]
    assert "cancellation" in lifecycle_doc
    assert "recovery" in lifecycle_doc
    rendered_lifecycle = render_lifecycle_audit()
    assert "execution lifecycle audit" in rendered_lifecycle.lower()
    assert "Completed" in rendered_lifecycle

    persistence_doc = persistence_audit_documentation()
    assert persistence_doc["issue"] == 22
    assert "durability" in persistence_doc
    assert "isolation" in persistence_doc
    assert "replay" in persistence_doc
    rendered_persistence = render_persistence_audit()
    assert "persistence" in rendered_persistence.lower()

    observability_doc = observability_audit_documentation()
    assert observability_doc["issue"] == 23
    assert "catalogued" in observability_doc
    assert "capabilities" in observability_doc
    capabilities = diagnostic_capabilities()
    assert capabilities["verification_commands"]
    assert "token_budget_exceeded" in capabilities["failure_classifications"]
    assert "read_only" in capabilities["retry_safeties"]
    assert set(capabilities["measurement_availability"]) == {"observed", "unavailable"}


def test_lifecycle_audit_checks_transition_chains_and_terminal_invariants():
    session = _completed_session()
    report = audit_lifecycle(session)
    assert report["issue"] == 20
    assert report["valid"] is True
    assert report["problems"] == []
    assert report["terminal"] is True
    assert report["transitions_audited"] == len(session.snapshot()["history"]) - 1
    assert report["cancellation_recorded"] is False
    assert "checkpoints" in report["recovery"]
    assert "provider_failures" in report["recovery"]

    corrupted = session.snapshot()
    corrupted["history"] = [entry for entry in corrupted["history"] if entry["to"] != "Validating"]
    corrupted_report = audit_lifecycle(corrupted)
    assert corrupted_report["valid"] is False
    assert corrupted_report["problems"]

    illegal = ExecutionSession("sess.illegal")
    illegal_snapshot = illegal.snapshot()
    illegal_snapshot["history"].append(
        {"from": "Created", "to": "Completed", "reason": "skip", "at": "2026-01-01T00:00:00Z"}
    )
    illegal_snapshot["state"] = "Completed"
    illegal_snapshot["terminal"] = True
    assert audit_lifecycle(illegal_snapshot)["valid"] is False

    missing_verification = _completed_session(session_id="sess.no_verification").snapshot()
    missing_verification["verification"] = {"outcome": "failed"}
    assert "completed_without_verified_outcome" in audit_lifecycle(missing_verification)["problems"]


def test_persistence_and_observability_audits_detect_integrity_failures(store):
    log = DurableExecutionLog(store, "alpha")
    log.begin("exec.audit", total_units=1)
    log.commit_unit("exec.audit", 0, {"state": "done"})
    log.finalize("exec.audit")

    partials = PartialArtifactStore(store, "alpha")
    partials.begin("part.audit", expected_bytes=3)
    partials.append("part.audit", b"abc")
    partials.finalize("part.audit")

    journal = OperationJournal(store, "alpha")
    journal.execute("op.audit", {"request": 1}, lambda: {"ok": True}, safety="idempotent")

    persistence = audit_persistence(
        store,
        "alpha",
        execution_id="exec.audit",
        partial_id="part.audit",
        operation_key="op.audit",
    )
    assert persistence["issue"] == 22
    assert persistence["valid"] is True
    assert persistence["problems"] == []
    assert persistence["ledger"]["valid"] is True
    assert "exec.audit" in persistence["checks"]["executions"]
    assert persistence["checks"]["partial_artifacts"]["part.audit"]["valid"] is True
    assert persistence["checks"]["operations"]["op.audit"]["valid"] is True
    assert persistence["durability"]
    assert persistence["replay"]

    tracer = ExecutionTracer(store, "alpha")
    with (
        tracer.span(kind="task", name="task.audit", task_id="task.audit") as task,
        tracer.span(
            kind="model",
            name="model.audit",
            task_id="task.audit",
            parent_span_id=task["span_id"],
            attributes={"model": "model.a"},
        ),
        tracer.span(
            kind="tool",
            name="tool.audit",
            task_id="task.audit",
            parent_span_id=task["span_id"],
            attributes={"tool": "search"},
        ),
        tracer.span(
            kind="verification",
            name="verify.audit",
            task_id="task.audit",
            parent_span_id=task["span_id"],
            attributes={"outcome": "passed"},
        ),
    ):
        pass

    meter = ResourceUsageMeter(store, "alpha")
    meter.record_tokens("task.audit", prompt_tokens=3, completion_tokens=2)
    meter.record_latency("task.audit", 12.0)
    meter.record_tool("task.audit", "search", duration_ms=8.0)
    meter.record_cost("task.audit", 0.01)

    observability = audit_observability(
        store, "alpha", trace_id=tracer.trace_id, task_id="task.audit"
    )
    assert observability["issue"] == 23
    assert observability["valid"] is True
    assert observability["problems"] == []
    assert observability["ledger"]["valid"] is True
    assert observability["events"]["trace_events"] >= 6
    assert observability["metrics"]["usage_records"] >= 4
    assert observability["trace_correlation"]["correlated_kinds_complete"] is True
    assert observability["trace_correlation"]["orphan_spans"] == []
    assert all(observability["capabilities"].values())

    lifecycle_record = record_lifecycle_audit(
        store, "alpha", _completed_session(store, "sess.audit"), audit_id="audit.lifecycle"
    )
    assert lifecycle_record["check"]["valid"] is True
    persistence_record = record_persistence_audit(
        store,
        "alpha",
        execution_id="exec.audit",
        partial_id="part.audit",
        operation_key="op.audit",
        audit_id="audit.persistence",
    )
    assert persistence_record["check"]["valid"] is True
    observability_record = record_observability_audit(
        store,
        "alpha",
        trace_id=tracer.trace_id,
        task_id="task.audit",
        audit_id="audit.observability",
    )
    assert observability_record["check"]["valid"] is True
    stored_audits = store.list_records("alpha", "execution_audits")
    assert {record["issue"] for record in stored_audits} == {20, 22, 23}

    session = _completed_session(store, "sess.full_audit")
    audit = ExecutionAudit(store, "alpha")
    full = audit.run(
        session=session,
        execution_id="exec.audit",
        partial_id="part.audit",
        operation_key="op.audit",
        trace_id=tracer.trace_id,
        task_id="task.audit",
        record=True,
    )
    assert full["issues"] == [20, 22, 23]
    assert set(full["checks"]) == {"lifecycle", "persistence", "observability"}
    assert full["valid"] is True
    assert "stored" in full
    assert full["stored"]["audit_id"].startswith("audit.")
    assert audit.records()
    assert audit.catalog()[0]["issue"] == 20
    with pytest.raises(ValidationError):
        ExecutionAudit(store, "bad principal!")

    path = store.ledger_path("alpha")
    path.write_text(path.read_text().replace('"issue":20', '"issue":99'), encoding="utf-8")
    corrupted = audit_persistence(store, "alpha")
    assert corrupted["valid"] is False
    assert corrupted["ledger"]["valid"] is False
    corrupted_obs = audit_observability(store, "alpha")
    assert corrupted_obs["valid"] is False
    assert corrupted_obs["ledger"]["valid"] is False


def test_correlate_events_groups_orphan_and_incomplete_traces():
    events = [
        {
            "span_id": "trace.one.s1",
            "parent_span_id": None,
            "kind": "task",
            "name": "task",
            "task_id": "task.x",
            "attributes": {},
            "status": "ok",
        },
        {
            "span_id": "trace.one.s2",
            "parent_span_id": "trace.one.s1",
            "kind": "model",
            "name": "model.x",
            "task_id": "task.x",
            "attributes": {"model": "model.a"},
            "status": "ok",
        },
        {
            "span_id": "trace.one.s3",
            "parent_span_id": "trace.one.missing",
            "kind": "tool",
            "name": "tool.x",
            "task_id": "task.x",
            "attributes": {"tool": "search"},
            "status": "ok",
        },
    ]
    correlation = correlate_events(events)
    assert correlation["event_count"] == 3
    assert len(correlation["orphan_spans"]) == 1
    assert correlation["correlated_kinds_complete"] is False
    assert correlation["required_kinds_present"] == {
        "task": True,
        "model": True,
        "tool": True,
        "verification": False,
    }
    assert correlation["models"] == ["model.a"]
    assert correlation["tools"] == ["search"]
