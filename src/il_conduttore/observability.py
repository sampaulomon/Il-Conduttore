"""Runtime observability, audits, resource usage and authoritative context."""

from __future__ import annotations

import json
import math
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from types import TracebackType
from typing import Any

from .core import (
    Conflict,
    HarnessError,
    NotFound,
    Store,
    ValidationError,
    canonical_json,
    check_id,
    digest_object,
    utc_now,
)
from .execution import (
    DURABLE_EXECUTION_KIND,
    LIFECYCLE_STATES,
    LIFECYCLE_TRANSITIONS,
    OPERATION_KIND,
    PARTIAL_ARTIFACT_KIND,
    RETRY_SAFETIES,
    SESSION_RECORD_KIND,
    TERMINAL_LIFECYCLE_STATES,
    DurableExecutionLog,
    ExecutionSession,
    OperationJournal,
    PartialArtifactStore,
    observed,
    unavailable,
)

OBSERVABILITY_SCHEMA_VERSION = "1.0"
TRACE_EVENT_KIND = "execution_trace_events"
TRACE_EVENT_TYPE = "execution.trace"
RESOURCE_USAGE_KIND = "resource_usage"
RESOURCE_USAGE_EVENT_TYPE = "resource.usage"
AUDIT_KIND = "execution_audits"
AUDIT_EVENT_TYPE = "execution.audit"
CONTEXT_KIND = "authoritative_context"
CONTEXT_EVENT_TYPE = "context.item"
TRACE_KINDS = ("task", "model", "tool", "verification", "lifecycle", "budget")
REQUIRED_TRACE_KINDS = ("task", "model", "tool", "verification")
USAGE_METRICS = ("tokens", "latency_ms", "tool_calls", "cost")
CONTEXT_CATEGORIES = ("objective", "approval", "restriction")
CONTEXT_STATUSES = ("active", "resolved", "revoked", "expired")
BUDGET_CLASSIFICATIONS = frozenset(
    {
        "token_budget_exceeded",
        "cost_budget_exceeded",
        "token_usage_unknown",
        "cost_unavailable",
    }
)


class ContextCompressionError(HarnessError):
    """Raised when a compressed summary drops authoritative context."""


def _require_text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _clone(value: Any) -> Any:
    if value is None:
        return None
    return json.loads(canonical_json(value))


def _non_negative(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{what} must be a number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValidationError(f"{what} must be finite and non-negative")
    return number


def _require_store_pair(store: Store | None, pid: str | None) -> None:
    if (store is None) != (pid is None):
        raise ValidationError("store and pid must be provided together")
    if store is not None and pid is not None:
        check_id(pid, "principal id")


# ---------------------------------------------------------------------------
# Structured execution tracing (CON-442)
# ---------------------------------------------------------------------------


def correlate_events(events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Correlate task, model, tool and verification trace events."""
    span_ids = {str(event.get("span_id")) for event in events}
    counts: dict[str, int] = {}
    task_ids: set[str] = set()
    models: set[str] = set()
    tools: set[str] = set()
    outcomes: set[str] = set()
    roots: list[str] = []
    orphans: list[str] = []
    sequence: list[dict[str, Any]] = []
    for event in events:
        kind = event.get("kind")
        if isinstance(kind, str):
            counts[kind] = counts.get(kind, 0) + 1
        task_id = event.get("task_id")
        if isinstance(task_id, str) and task_id:
            task_ids.add(task_id)
        attributes = event.get("attributes") or {}
        if not isinstance(attributes, Mapping):
            attributes = {}
        model = attributes.get("model")
        if model is None and kind == "model":
            model = event.get("name")
        if isinstance(model, str) and model:
            models.add(model)
        tool = attributes.get("tool")
        if tool is None and kind == "tool":
            tool = event.get("name")
        if isinstance(tool, str) and tool:
            tools.add(tool)
        if kind == "verification":
            outcome = attributes.get("outcome", event.get("status"))
            if isinstance(outcome, str) and outcome:
                outcomes.add(outcome)
        span_id = event.get("span_id")
        parent_id = event.get("parent_span_id")
        if parent_id is None:
            if isinstance(span_id, str):
                roots.append(span_id)
        elif parent_id not in span_ids and isinstance(span_id, str):
            orphans.append(span_id)
        sequence.append(
            {
                "span_id": span_id,
                "parent_span_id": parent_id,
                "kind": kind,
                "name": event.get("name"),
                "task_id": task_id,
                "status": event.get("status"),
            }
        )
    kinds_present = sorted(counts)
    return {
        "event_count": len(events),
        "counts_by_kind": {kind: counts[kind] for kind in sorted(counts)},
        "kinds_present": kinds_present,
        "required_kinds_present": {kind: kind in counts for kind in REQUIRED_TRACE_KINDS},
        "correlated_kinds_complete": all(kind in counts for kind in REQUIRED_TRACE_KINDS),
        "task_ids": sorted(task_ids),
        "models": sorted(models),
        "tools": sorted(tools),
        "verification_outcomes": sorted(outcomes),
        "root_spans": roots,
        "orphan_spans": sorted(orphans),
        "correlated": not orphans,
        "sequence": sequence,
    }


class ExecutionTracer:
    """Emit structured, optionally persisted trace events and correlate them."""

    def __init__(
        self,
        store: Store | None = None,
        pid: str | None = None,
        trace_id: str | None = None,
        *,
        actor: str | None = None,
    ) -> None:
        _require_store_pair(store, pid)
        self.store = store
        self.pid = pid
        self.actor = actor
        self.trace_id = (
            check_id(trace_id, "trace id")
            if trace_id is not None
            else f"trace.{uuid.uuid4().hex[:12]}"
        )
        self._lock = threading.RLock()
        self._events: list[dict[str, Any]] = []
        self._counter = 0

    def emit(
        self,
        *,
        kind: str,
        name: str,
        task_id: str | None = None,
        parent_span_id: str | None = None,
        session_id: str | None = None,
        attributes: Mapping[str, Any] | None = None,
        trace_id: str | None = None,
        timestamp: str | None = None,
        duration_ms: float | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        if kind not in TRACE_KINDS:
            raise ValidationError(f"unknown trace kind: {kind!r}")
        _require_text(name, "trace event name")
        if task_id is not None:
            _require_text(task_id, "task id")
        if session_id is not None:
            _require_text(session_id, "session id")
        if parent_span_id is not None:
            _require_text(parent_span_id, "parent span id")
        if attributes is not None and not isinstance(attributes, Mapping):
            raise ValidationError("trace attributes must be a mapping")
        attrs = _clone(dict(attributes)) if attributes else {}
        if duration_ms is not None:
            duration_ms = _non_negative(duration_ms, "duration_ms")
        trace = check_id(trace_id, "trace id") if trace_id is not None else self.trace_id
        with self._lock:
            self._counter += 1
            span_id = f"{trace}.s{uuid.uuid4().hex[:12]}"
            event: dict[str, Any] = {
                "schema_version": OBSERVABILITY_SCHEMA_VERSION,
                "event_id": span_id,
                "trace_id": trace,
                "span_id": span_id,
                "parent_span_id": parent_span_id,
                "kind": kind,
                "name": name,
                "task_id": task_id,
                "session_id": session_id,
                "attributes": attrs,
                "timestamp": timestamp or utc_now(),
            }
            if status is not None:
                event["status"] = status
            if duration_ms is not None:
                event["duration_ms"] = duration_ms
            if self.store is not None and self.pid is not None:
                ledger = self.store.append_event(
                    self.pid,
                    TRACE_EVENT_TYPE,
                    {
                        "span_id": span_id,
                        "trace_id": trace,
                        "kind": kind,
                        "name": name,
                        "task_id": task_id,
                        "parent_span_id": parent_span_id,
                        "session_id": session_id,
                        "timestamp": event["timestamp"],
                        "status": status,
                    },
                    actor=self.actor,
                )
                event["ledger_seq"] = ledger["seq"]
                record = dict(event)
                record["record_digest"] = digest_object(record)
                self.store.put_record(self.pid, TRACE_EVENT_KIND, span_id, record)
            else:
                event["ledger_seq"] = self._counter
            self._events.append(dict(event))
            return dict(event)

    def span(
        self,
        *,
        kind: str,
        name: str,
        task_id: str | None = None,
        parent_span_id: str | None = None,
        session_id: str | None = None,
        attributes: Mapping[str, Any] | None = None,
        status: str = "ok",
    ) -> _TraceSpan:
        """Context manager emitting a completed span with measured duration."""
        return _TraceSpan(
            self,
            kind=kind,
            name=name,
            task_id=task_id,
            parent_span_id=parent_span_id,
            session_id=session_id,
            attributes=attributes,
            status=status,
        )

    def events(
        self,
        *,
        trace_id: str | None = None,
        task_id: str | None = None,
        kind: str | None = None,
    ) -> list[dict[str, Any]]:
        if kind is not None and kind not in TRACE_KINDS:
            raise ValidationError(f"unknown trace kind: {kind!r}")
        target = trace_id if trace_id is not None else self.trace_id
        if self.store is not None and self.pid is not None:
            raw = self.store.list_records(self.pid, TRACE_EVENT_KIND)
            raw.sort(key=lambda item: int(item.get("ledger_seq") or 0))
            events = [{k: v for k, v in item.items() if k != "record_digest"} for item in raw]
        else:
            events = [dict(item) for item in self._events]
        selected = [
            event
            for event in events
            if event.get("trace_id") == target
            and (task_id is None or event.get("task_id") == task_id)
            and (kind is None or event.get("kind") == kind)
        ]
        return selected

    def task_events(self, task_id: str, *, trace_id: str | None = None) -> list[dict[str, Any]]:
        return self.events(trace_id=trace_id, task_id=task_id)

    def correlate(
        self, *, task_id: str | None = None, trace_id: str | None = None
    ) -> dict[str, Any]:
        target = trace_id if trace_id is not None else self.trace_id
        events = self.events(trace_id=target, task_id=task_id)
        result = correlate_events(events)
        result["trace_id"] = target
        result["events"] = events
        return result


class _TraceSpan:
    def __init__(
        self,
        tracer: ExecutionTracer,
        *,
        kind: str,
        name: str,
        task_id: str | None,
        parent_span_id: str | None,
        session_id: str | None,
        attributes: Mapping[str, Any] | None,
        status: str,
    ) -> None:
        self._tracer = tracer
        self._kind = kind
        self._name = name
        self._task_id = task_id
        self._parent_span_id = parent_span_id
        self._session_id = session_id
        self._attributes = dict(attributes or {})
        self._status = status
        self._started = 0.0
        self._event: dict[str, Any] | None = None

    def __enter__(self) -> dict[str, Any]:
        self._started = time.monotonic()
        self._event = self._tracer.emit(
            kind=self._kind,
            name=self._name,
            task_id=self._task_id,
            parent_span_id=self._parent_span_id,
            session_id=self._session_id,
            attributes=self._attributes,
        )
        return self._event

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        duration_ms = (time.monotonic() - self._started) * 1000.0
        status = "error" if exc is not None else self._status
        self._tracer.emit(
            kind=self._kind,
            name=self._name,
            task_id=self._task_id,
            parent_span_id=self._parent_span_id,
            session_id=self._session_id,
            attributes=self._attributes,
            duration_ms=duration_ms,
            status=status,
        )
        return False


def list_trace_events(
    store: Store,
    pid: str,
    *,
    trace_id: str | None = None,
    task_id: str | None = None,
    kind: str | None = None,
) -> list[dict[str, Any]]:
    """Read persisted trace events across every trace for a principal."""
    check_id(pid, "principal id")
    if kind is not None and kind not in TRACE_KINDS:
        raise ValidationError(f"unknown trace kind: {kind!r}")
    raw = store.list_records(pid, TRACE_EVENT_KIND)
    raw.sort(key=lambda item: int(item.get("ledger_seq") or 0))
    events = [{k: v for k, v in item.items() if k != "record_digest"} for item in raw]
    return [
        event
        for event in events
        if (trace_id is None or event.get("trace_id") == trace_id)
        and (task_id is None or event.get("task_id") == task_id)
        and (kind is None or event.get("kind") == kind)
    ]


# ---------------------------------------------------------------------------
# Resource usage measurement (CON-444)
# ---------------------------------------------------------------------------


class ResourceUsageMeter:
    """Measure token, latency, tool and cost metrics per task."""

    def __init__(
        self,
        store: Store | None = None,
        pid: str | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        _require_store_pair(store, pid)
        self.store = store
        self.pid = pid
        self._clock = clock or time.monotonic
        self._observations: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    def _append(
        self,
        *,
        task_id: str,
        metric: str,
        measurement: Mapping[str, Any],
        operation: str | None = None,
        model: str | None = None,
        tool: str | None = None,
        timestamp: str | None = None,
        attributes: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        _require_text(task_id, "task id")
        if metric not in USAGE_METRICS:
            raise ValidationError(f"unknown usage metric: {metric!r}")
        if not isinstance(measurement, Mapping):
            raise ValidationError("usage measurement must be a mapping")
        if operation is not None:
            _require_text(operation, "operation")
        if timestamp is not None:
            _require_text(timestamp, "timestamp")
        usage_id = f"usage.{uuid.uuid4().hex[:12]}"
        record: dict[str, Any] = {
            "schema_version": OBSERVABILITY_SCHEMA_VERSION,
            "usage_id": usage_id,
            "task_id": task_id,
            "metric": metric,
            "measurement": _clone(dict(measurement)),
            "operation": operation,
            "model": model,
            "tool": tool,
            "attributes": _clone(dict(attributes or {})),
            "timestamp": timestamp or utc_now(),
        }
        with self._lock:
            if self.store is not None and self.pid is not None:
                ledger = self.store.append_event(
                    self.pid,
                    RESOURCE_USAGE_EVENT_TYPE,
                    {
                        "usage_id": usage_id,
                        "task_id": task_id,
                        "metric": metric,
                        "measurement": record["measurement"],
                        "operation": operation,
                        "model": model,
                        "tool": tool,
                        "timestamp": record["timestamp"],
                    },
                )
                record["ledger_seq"] = ledger["seq"]
                stored = dict(record)
                stored["record_digest"] = digest_object(stored)
                self.store.put_record(self.pid, RESOURCE_USAGE_KIND, usage_id, stored)
            else:
                record["ledger_seq"] = len(self._observations) + 1
            self._observations.append(dict(record))
            return dict(record)

    def record_tokens(
        self,
        task_id: str,
        *,
        prompt_tokens: float = 0,
        completion_tokens: float = 0,
        total_tokens: float | None = None,
        model: str | None = None,
        operation: str | None = None,
        availability: str = "observed",
        reason: str | None = None,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        if availability == "unavailable":
            measurement = unavailable(
                _require_text(reason or "token_usage_unavailable", "reason"),
                "tokens",
                model=model,
            )
        elif availability == "observed":
            prompt = _non_negative(prompt_tokens, "prompt_tokens")
            completion = _non_negative(completion_tokens, "completion_tokens")
            total = prompt + completion
            if total_tokens is not None:
                total = _non_negative(total_tokens, "total_tokens")
            measurement = observed(
                {"prompt": prompt, "completion": completion, "total": total},
                "tokens",
            )
        else:
            raise ValidationError(f"unknown availability: {availability!r}")
        return self._append(
            task_id=task_id,
            metric="tokens",
            measurement=measurement,
            operation=operation,
            model=model,
            timestamp=timestamp,
        )

    def record_latency(
        self,
        task_id: str,
        duration_ms: float,
        *,
        operation: str | None = None,
        model: str | None = None,
        tool: str | None = None,
        phase: str | None = None,
        status: str = "ok",
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        duration = _non_negative(duration_ms, "duration_ms")
        measurement = observed(
            duration,
            "ms",
            phase=phase,
            status=_require_text(status, "status"),
        )
        return self._append(
            task_id=task_id,
            metric="latency_ms",
            measurement=measurement,
            operation=operation,
            model=model,
            tool=tool,
            timestamp=timestamp,
        )

    def record_tool(
        self,
        task_id: str,
        tool: str,
        *,
        duration_ms: float = 0.0,
        status: str = "ok",
        calls: int = 1,
        error: str | None = None,
        operation: str | None = None,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        _require_text(tool, "tool name")
        duration = _non_negative(duration_ms, "duration_ms")
        if isinstance(calls, bool) or not isinstance(calls, int) or calls < 1:
            raise ValidationError("calls must be an integer >= 1")
        measurement = observed(
            {
                "calls": calls,
                "duration_ms": duration,
                "status": _require_text(status, "status"),
                "error": error,
            },
            "calls",
        )
        return self._append(
            task_id=task_id,
            metric="tool_calls",
            measurement=measurement,
            operation=operation,
            tool=tool,
            timestamp=timestamp,
        )

    def record_cost(
        self,
        task_id: str,
        amount: float,
        *,
        currency: str = "USD",
        model: str | None = None,
        operation: str | None = None,
        availability: str = "observed",
        reason: str | None = None,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        code = _require_text(currency, "currency").upper()
        if availability == "unavailable":
            measurement = unavailable(
                _require_text(reason or "cost_usage_unavailable", "reason"),
                code,
                currency=code,
            )
        elif availability == "observed":
            value = _non_negative(amount, "amount")
            measurement = observed({"amount": value, "currency": code}, code)
        else:
            raise ValidationError(f"unknown availability: {availability!r}")
        return self._append(
            task_id=task_id,
            metric="cost",
            measurement=measurement,
            operation=operation,
            model=model,
            timestamp=timestamp,
        )

    def observations(self, task_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if self.store is not None and self.pid is not None:
                raw = self.store.list_records(self.pid, RESOURCE_USAGE_KIND)
                raw.sort(key=lambda item: int(item.get("ledger_seq") or 0))
                stored = [{k: v for k, v in item.items() if k != "record_digest"} for item in raw]
            else:
                stored = [dict(item) for item in self._observations]
        if task_id is None:
            return stored
        return [item for item in stored if item.get("task_id") == task_id]

    @staticmethod
    def _aggregate(metric: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        if not items:
            return {
                "availability": "unavailable",
                "value": None,
                "reason": "not_measured",
            }
        observed_items = [
            item for item in items if item["measurement"].get("availability") == "observed"
        ]
        unavailable_items = [
            item for item in items if item["measurement"].get("availability") == "unavailable"
        ]
        if not observed_items:
            first = unavailable_items[0]["measurement"]
            return {
                "availability": "unavailable",
                "value": None,
                "reason": first.get("reason", "usage_unavailable"),
                "observations": len(items),
            }
        values = [item["measurement"]["value"] for item in observed_items]
        result: dict[str, Any] = {
            "availability": "observed",
            "observations": len(items),
            "unavailable_observations": len(unavailable_items),
        }
        if metric == "tokens":
            prompt = sum(float(value.get("prompt", 0)) for value in values)
            completion = sum(float(value.get("completion", 0)) for value in values)
            total = sum(float(value.get("total", 0)) for value in values)
            result["value"] = {
                "prompt": prompt,
                "completion": completion,
                "total": total,
            }
            result["unit"] = "tokens"
        elif metric == "latency_ms":
            numbers = [float(value) for value in values]
            result["value"] = {
                "total_ms": sum(numbers),
                "max_ms": max(numbers),
                "mean_ms": sum(numbers) / len(numbers),
                "count": len(numbers),
            }
            result["unit"] = "ms"
        elif metric == "tool_calls":
            calls = sum(int(value.get("calls", 0)) for value in values)
            durations = sum(float(value.get("duration_ms", 0)) for value in values)
            errors = sum(1 for value in values if value.get("status") not in ("ok", None))
            result["value"] = {
                "calls": calls,
                "duration_ms": durations,
                "errors": errors,
            }
            result["unit"] = "calls"
        elif metric == "cost":
            by_currency: dict[str, float] = {}
            for value in values:
                currency = str(value.get("currency") or "USD")
                by_currency[currency] = by_currency.get(currency, 0.0) + float(
                    value.get("amount", 0)
                )
            result["value"] = {"by_currency": by_currency}
            if len(by_currency) == 1:
                currency, amount = next(iter(by_currency.items()))
                result["value"]["amount"] = amount
                result["value"]["currency"] = currency
            result["unit"] = "currency"
        return result

    def task_usage(self, task_id: str) -> dict[str, Any]:
        _require_text(task_id, "task id")
        observations = self.observations(task_id=task_id)
        metrics: dict[str, dict[str, Any]] = {}
        for metric in USAGE_METRICS:
            selected = [item for item in observations if item["metric"] == metric]
            metrics[metric] = self._aggregate(metric, selected)
        return {
            "task_id": task_id,
            "metrics": metrics,
            "observations": observations,
            "available_metrics": [
                metric
                for metric, summary in metrics.items()
                if summary["availability"] == "observed"
            ],
            "complete": all(
                summary["availability"] in ("observed", "unavailable")
                for summary in metrics.values()
            ),
        }

    def summary(self, task_id: str | None = None) -> dict[str, Any]:
        if task_id is not None:
            return self.task_usage(task_id)
        observations = self.observations()
        task_ids = sorted({item["task_id"] for item in observations})
        return {
            "tasks": {tid: self.task_usage(tid) for tid in task_ids},
            "task_ids": task_ids,
            "observation_count": len(observations),
        }


# ---------------------------------------------------------------------------
# Audits (CON-106 / CON-107 / CON-108)
# ---------------------------------------------------------------------------


def lifecycle_audit_documentation() -> dict[str, Any]:
    """Document execution state transitions, cancellation and recovery."""
    return {
        "issue": 20,
        "schema_version": OBSERVABILITY_SCHEMA_VERSION,
        "states": list(LIFECYCLE_STATES),
        "terminal_states": sorted(TERMINAL_LIFECYCLE_STATES),
        "transitions": {
            state: sorted(LIFECYCLE_TRANSITIONS.get(state, frozenset()))
            for state in LIFECYCLE_STATES
        },
        "terminal_invariants": {
            "Completed": "verification.outcome == 'passed'",
            "Rejected": "failure_classification is set",
            "Failed": "failure_classification is set",
            "Cancelled": "cancellation.cancelled is true",
            "TimedOut": "failure_classification == 'time_budget_exceeded'",
            "BudgetExhausted": ("failure_classification is a token/cost budget violation"),
        },
        "cancellation": {
            "entrypoint": "CancellationScope.cancel",
            "propagation": "parent scope cancels children and pending operations",
            "idempotent": True,
            "checks": "check_cancellation / propagate_cancellation",
            "terminal_cancellation": (
                "cancel on a terminal ExecutionSession returns an unchanged snapshot"
            ),
            "race_guard": ("scope operations and terminal transitions are lock-protected"),
        },
        "recovery": {
            "checkpoints": "CheckpointStore",
            "durable_execution": "DurableExecutionLog + run_durable_execution",
            "partial_artifacts": "PartialArtifactStore",
            "provider_failures": (
                "RetryPolicy / execute_provider_call classify transient and non-transient failures"
            ),
            "ambiguous_operations": "OperationJournal.reconcile",
            "resume_from": "Interrupted -> Running via ExecutionSession.resume",
        },
    }


def persistence_audit_documentation() -> dict[str, Any]:
    """Record durability, isolation and replay characteristics."""
    return {
        "issue": 22,
        "schema_version": OBSERVABILITY_SCHEMA_VERSION,
        "durability": {
            "records": "atomic writes with canonical JSON and digest checks",
            "event_ledger": "hash-chained, fsynced append-only ledger",
            "blobs": "content-addressed sha256 storage",
            "checkpoints": "digest-verified immutable checkpoint records",
            "partial_artifacts": "chunk digests verified before finalization",
        },
        "isolation": {
            "principal_scoped": True,
            "store_locking": "per-store reentrant lock",
            "record_kinds": [
                SESSION_RECORD_KIND,
                DURABLE_EXECUTION_KIND,
                PARTIAL_ARTIFACT_KIND,
                OPERATION_KIND,
            ],
            "shared_records": "explicitly separate shared record namespace",
        },
        "replay": {
            "operation_journal": (
                "OperationJournal replays committed results and flags in-flight "
                "or ambiguous outcomes"
            ),
            "ambiguous_outcomes": "reconcile marks committed or safe-to-retry",
            "ledger_verification": "Store.verify_ledger",
            "durable_resume": "DurableExecutionLog.resume continues at next unit",
            "checkpoint_verification": "CheckpointStore.verify",
        },
    }


def diagnostic_capabilities() -> dict[str, Any]:
    """Catalogue diagnostic capabilities available to operators."""
    return {
        "verification_commands": [
            "uv run pytest -q",
            "uv run ruff check src tests",
        ],
        "ledger_verification": "Store.verify_ledger",
        "failure_classifications": [
            "disconnect",
            "rate_limit",
            "malformed_output",
            "non_transient",
            "validation_rejected",
            "verification_failed",
            "loop_detected",
            "time_budget_exceeded",
            *sorted(BUDGET_CLASSIFICATIONS),
        ],
        "retry_safeties": list(RETRY_SAFETIES),
        "measurement_availability": ["observed", "unavailable"],
        "trace_kinds": list(TRACE_KINDS),
        "audit_entrypoints": [
            "audit_lifecycle",
            "audit_persistence",
            "audit_observability",
        ],
    }


def observability_audit_documentation() -> dict[str, Any]:
    """Catalogue existing events, metrics and diagnostic capabilities."""
    return {
        "issue": 23,
        "schema_version": OBSERVABILITY_SCHEMA_VERSION,
        "catalogued": {
            "events": {
                "ledger": ["execution.*", "artifact.*", "operation.*"],
                "tracing": [TRACE_EVENT_TYPE],
                "usage": [RESOURCE_USAGE_EVENT_TYPE],
                "audits": [AUDIT_EVENT_TYPE],
                "context": [CONTEXT_EVENT_TYPE],
            },
            "metrics": {
                "usage": list(USAGE_METRICS),
                "trace_events": list(TRACE_KINDS),
                "budgets": ["wall_time", "tokens", "cost"],
            },
            "diagnostics": diagnostic_capabilities(),
        },
        "capabilities": {
            "ledger_inspection": "Store.read_events + Store.verify_ledger",
            "trace_correlation": "ExecutionTracer.correlate",
            "usage_measurement": "ResourceUsageMeter.task_usage",
            "execution_diagnostics": [
                "CheckpointStore.verify",
                "DurableExecutionLog.verify",
                "PartialArtifactStore.recover",
                "OperationJournal.get",
                "ExecutionStateMachine.history",
            ],
        },
    }


def audit_catalog() -> list[dict[str, Any]]:
    """Return the catalogue of execution lifecycle, persistence and observability audits."""
    return [
        {
            "issue": 20,
            "name": "execution_lifecycle",
            "title": "Audit execution lifecycle",
            "acceptance": ("State transitions, cancellation and recovery behavior documented"),
            "entrypoint": "audit_lifecycle",
            "documentation": lifecycle_audit_documentation(),
            "checks": [
                "transition_history_legal",
                "terminal_state_invariants",
                "cancellation_recorded",
                "recovery_paths_documented",
            ],
        },
        {
            "issue": 22,
            "name": "persistence_integrity",
            "title": "Audit persistence and event handling",
            "acceptance": ("Durability, isolation and replay characteristics recorded"),
            "entrypoint": "audit_persistence",
            "documentation": persistence_audit_documentation(),
            "checks": [
                "ledger_valid",
                "record_digests_valid",
                "checkpoint_chain_valid",
                "partial_artifacts_valid",
            ],
        },
        {
            "issue": 23,
            "name": "runtime_observability",
            "title": "Audit runtime observability",
            "acceptance": ("Existing events, metrics and diagnostic capabilities catalogued"),
            "entrypoint": "audit_observability",
            "documentation": observability_audit_documentation(),
            "checks": [
                "events_catalogued",
                "metrics_catalogued",
                "trace_correlation_valid",
                "diagnostic_capabilities_catalogued",
            ],
        },
    ]


def audit_lifecycle(
    record: ExecutionSession | Mapping[str, Any],
) -> dict[str, Any]:
    """Audit an execution session record for legal transitions and terminal invariants."""
    if isinstance(record, ExecutionSession):
        record = record.snapshot()
    if not isinstance(record, Mapping):
        raise ValidationError("lifecycle audit record must be a mapping")
    problems: list[str] = []
    state = record.get("state")
    if state not in LIFECYCLE_STATES:
        problems.append("unknown_state")
        state = None
    history = record.get("history")
    if not isinstance(history, list):
        problems.append("history_not_list")
        history = []
    expected = "Created"
    transitions_audited = 0
    terminal_seen = False
    for index, entry in enumerate(history):
        if not isinstance(entry, Mapping):
            problems.append("history_entry_not_mapping")
            continue
        previous = entry.get("from")
        target = entry.get("to")
        if index == 0 and previous is None and target == "Created":
            expected = "Created"
            continue
        if previous != expected:
            problems.append(f"history_chain_mismatch:{previous}->{target}")
        if previous not in LIFECYCLE_STATES or target not in LIFECYCLE_STATES:
            problems.append(f"unknown_transition_state:{previous}->{target}")
        elif target not in LIFECYCLE_TRANSITIONS.get(previous, frozenset()):
            problems.append(f"invalid_transition:{previous}->{target}")
        if terminal_seen:
            problems.append(f"transition_after_terminal:{previous}->{target}")
        expected = target if isinstance(target, str) else expected
        terminal_seen = expected in TERMINAL_LIFECYCLE_STATES
        transitions_audited += 1
    if state is not None and expected != state:
        problems.append(f"history_state_mismatch:{expected}!={state}")
    if not history and state not in (None, "Created"):
        problems.append("history_missing")

    terminal = state in TERMINAL_LIFECYCLE_STATES if state is not None else False
    if bool(record.get("terminal")) != terminal:
        problems.append("terminal_flag_mismatch")
    failure_classification = record.get("failure_classification")
    verification = record.get("verification")
    cancellation = record.get("cancellation")
    if state == "Completed":
        outcome = verification.get("outcome") if isinstance(verification, Mapping) else None
        if outcome != "passed":
            problems.append("completed_without_verified_outcome")
    elif state == "Rejected":
        if not failure_classification:
            problems.append("rejected_without_classification")
    elif state == "Failed":
        if not failure_classification:
            problems.append("failed_without_classification")
    elif state == "Cancelled":
        cancelled = cancellation.get("cancelled") if isinstance(cancellation, Mapping) else False
        if cancelled is not True:
            problems.append("cancelled_without_cancellation_record")
    elif state == "TimedOut":
        if failure_classification != "time_budget_exceeded":
            problems.append("timed_out_without_time_budget_classification")
    elif state == "BudgetExhausted" and failure_classification not in BUDGET_CLASSIFICATIONS:
        problems.append("budget_exhausted_without_budget_classification")
    if record.get("task_id") is not None:
        try:
            _require_text(record.get("task_id"), "task id")
        except ValidationError:
            problems.append("invalid_task_id")
    return {
        "issue": 20,
        "kind": "lifecycle",
        "valid": not problems,
        "problems": problems,
        "state": state,
        "terminal": terminal,
        "transitions_audited": transitions_audited,
        "cancellation_recorded": (
            isinstance(cancellation, Mapping) and cancellation.get("cancelled") is True
        ),
        "recovery": lifecycle_audit_documentation()["recovery"],
    }


def _verify_record_digest(record: Mapping[str, Any]) -> bool:
    stored = record.get("record_digest")
    if not isinstance(stored, str):
        return False
    payload = {k: v for k, v in record.items() if k != "record_digest"}
    return stored == digest_object(payload)


def audit_persistence(
    store: Store,
    pid: str,
    *,
    execution_id: str | None = None,
    partial_id: str | None = None,
    session_id: str | None = None,
    operation_key: str | None = None,
) -> dict[str, Any]:
    """Audit durability, isolation and replay characteristics of stored execution state."""
    check_id(pid, "principal id")
    problems: list[str] = []
    ledger_valid = True
    ledger_events = 0
    try:
        ledger_valid = bool(store.verify_ledger(pid))
    except HarnessError:
        ledger_valid = False
    if not ledger_valid:
        problems.append("ledger_invalid")
    else:
        ledger_events = len(store.read_events(pid))

    executions: dict[str, Any] = {}
    execution_ids: list[str] = []
    if execution_id is not None:
        execution_ids = [check_id(execution_id, "execution id")]
    else:
        execution_ids = sorted(
            {
                item.get("execution_id")
                for item in store.list_records(pid, DURABLE_EXECUTION_KIND)
                if isinstance(item.get("execution_id"), str)
            }
        )
    log = DurableExecutionLog(store, pid)
    for eid in execution_ids:
        verification = log.verify(eid)
        executions[eid] = verification
        if not verification["valid"]:
            problems.extend(f"execution:{eid}:{problem}" for problem in verification["problems"])

    artifacts: dict[str, Any] = {}
    artifact_ids: list[str] = []
    if partial_id is not None:
        artifact_ids = [check_id(partial_id, "partial id")]
    else:
        artifact_ids = sorted(
            {
                item.get("partial_id")
                for item in store.list_records(pid, PARTIAL_ARTIFACT_KIND)
                if isinstance(item.get("partial_id"), str)
            }
        )
    partials = PartialArtifactStore(store, pid)
    for aid in artifact_ids:
        verification = partials.verify(aid)
        artifacts[aid] = verification
        if not verification["valid"]:
            problems.extend(
                f"partial_artifact:{aid}:{problem}" for problem in verification["problems"]
            )

    sessions: dict[str, Any] = {}
    session_ids: list[str] = []
    if session_id is not None:
        session_ids = [check_id(session_id, "session id")]
    else:
        session_ids = sorted(
            {
                item.get("session_id")
                for item in store.list_records(pid, SESSION_RECORD_KIND)
                if isinstance(item.get("session_id"), str)
            }
        )
    for sid in session_ids:
        try:
            record = store.get_record(pid, SESSION_RECORD_KIND, sid)
        except NotFound:
            sessions[sid] = {"valid": False, "problems": ["missing"]}
            problems.append(f"session:{sid}:missing")
            continue
        digest_ok = _verify_record_digest(record)
        checks = audit_lifecycle(record)
        valid = digest_ok and checks["valid"]
        sessions[sid] = {
            "valid": valid,
            "digest_valid": digest_ok,
            "lifecycle": checks,
        }
        if not digest_ok:
            problems.append(f"session:{sid}:digest_mismatch")
        if not checks["valid"]:
            problems.extend(f"session:{sid}:{problem}" for problem in checks["problems"])

    operations: dict[str, Any] = {}
    operation_keys: list[str] = []
    if operation_key is not None:
        operation_keys = [check_id(operation_key, "operation key")]
    else:
        operation_keys = sorted(
            {
                item.get("operation_key")
                for item in store.list_records(pid, OPERATION_KIND)
                if isinstance(item.get("operation_key"), str)
            }
        )
    journal = OperationJournal(store, pid)
    for key in operation_keys:
        try:
            record = journal.get(key)
        except NotFound:
            operations[key] = {"valid": False, "problems": ["missing"]}
            problems.append(f"operation:{key}:missing")
            continue
        ok = _verify_record_digest(record)
        operations[key] = {
            "valid": ok,
            "status": record.get("status"),
            "requires_reconciliation": record.get("requires_reconciliation"),
            "digest_valid": ok,
        }
        if not ok:
            problems.append(f"operation:{key}:digest_mismatch")

    documentation = persistence_audit_documentation()
    return {
        "issue": 22,
        "kind": "persistence",
        "valid": not problems,
        "problems": problems,
        "ledger": {"valid": ledger_valid, "event_count": ledger_events},
        "checks": {
            "executions": executions,
            "partial_artifacts": artifacts,
            "sessions": sessions,
            "operations": operations,
        },
        "durability": documentation["durability"],
        "isolation": documentation["isolation"],
        "replay": documentation["replay"],
    }


def audit_observability(
    store: Store,
    pid: str,
    *,
    trace_id: str | None = None,
    task_id: str | None = None,
) -> dict[str, Any]:
    """Audit events, metrics and diagnostic capabilities available at runtime."""
    check_id(pid, "principal id")
    problems: list[str] = []
    try:
        ledger_ok = bool(store.verify_ledger(pid))
    except HarnessError:
        ledger_ok = False
    if not ledger_ok:
        problems.append("ledger_invalid")
    ledger_events = store.read_events(pid) if ledger_ok else []
    counts_by_type: dict[str, int] = {}
    for event in ledger_events:
        event_type = event.get("type")
        if isinstance(event_type, str):
            counts_by_type[event_type] = counts_by_type.get(event_type, 0) + 1

    trace_records = list_trace_events(store, pid, trace_id=trace_id, task_id=task_id)
    for record in trace_records:
        missing = [
            field
            for field in ("event_id", "trace_id", "span_id", "kind", "name", "timestamp")
            if not record.get(field)
        ]
        if missing:
            problems.append(f"trace_record_invalid:{record.get('span_id')}:{','.join(missing)}")
    correlation = correlate_events(trace_records)
    for orphan in correlation["orphan_spans"]:
        problems.append(f"trace_orphan:{orphan}")

    meter = ResourceUsageMeter(store, pid)
    usage_records = meter.observations()
    if task_id is not None:
        usage_records = [item for item in usage_records if item.get("task_id") == task_id]
    usage_by_metric: dict[str, int] = {}
    per_task: dict[str, list[str]] = {}
    for record in usage_records:
        metric = record.get("metric")
        measurement = record.get("measurement")
        if metric not in USAGE_METRICS or not isinstance(measurement, Mapping):
            problems.append(f"usage_record_invalid:{record.get('usage_id')}")
            continue
        availability = measurement.get("availability")
        if availability not in ("observed", "unavailable"):
            problems.append(f"usage_record_invalid:{record.get('usage_id')}")
            continue
        if availability == "unavailable" and not measurement.get("reason"):
            problems.append(f"usage_record_missing_reason:{record.get('usage_id')}")
            continue
        usage_by_metric[metric] = usage_by_metric.get(metric, 0) + 1
        tid = record.get("task_id")
        if isinstance(tid, str):
            per_task.setdefault(tid, [])
            if metric not in per_task[tid]:
                per_task[tid].append(metric)

    documentation = observability_audit_documentation()
    events_catalogued = bool(documentation["catalogued"]["events"])
    metrics_catalogued = bool(documentation["catalogued"]["metrics"])
    capabilities = diagnostic_capabilities()
    diagnostics_catalogued = bool(capabilities)
    if not events_catalogued:
        problems.append("events_not_catalogued")
    if not metrics_catalogued:
        problems.append("metrics_not_catalogued")
    if not diagnostics_catalogued:
        problems.append("diagnostics_not_catalogued")
    return {
        "issue": 23,
        "kind": "observability",
        "valid": not problems,
        "problems": problems,
        "ledger": {"valid": ledger_ok, "event_count": len(ledger_events)},
        "events": {
            "counts_by_type": {key: counts_by_type[key] for key in sorted(counts_by_type)},
            "total": len(ledger_events),
            "trace_events": len(trace_records),
        },
        "metrics": {
            "usage_records": len(usage_records),
            "usage_by_metric": {key: usage_by_metric[key] for key in sorted(usage_by_metric)},
            "tasks": {key: sorted(per_task[key]) for key in sorted(per_task)},
        },
        "trace_correlation": correlation,
        "capabilities": capabilities,
        "documentation": documentation,
    }


def render_lifecycle_audit() -> str:
    documentation = lifecycle_audit_documentation()
    lines = ["# Execution lifecycle audit", "", "## Transitions"]
    for state, targets in documentation["transitions"].items():
        lines.append(f"- {state} -> {', '.join(targets) if targets else '(terminal)'}")
    lines.extend(
        [
            "",
            "## Cancellation",
            f"- {documentation['cancellation']['propagation']}",
            "",
            "## Recovery",
            f"- {documentation['recovery']['durable_execution']}",
        ]
    )
    return "\n".join(lines) + "\n"


def render_persistence_audit() -> str:
    documentation = persistence_audit_documentation()
    lines = ["# Persistence and event handling audit"]
    for section in ("durability", "isolation", "replay"):
        lines.append(f"\n## {section.title()}")
        for key, value in documentation[section].items():
            lines.append(f"- {key}: {value}")
    return "\n".join(lines) + "\n"


def render_observability_audit() -> str:
    documentation = observability_audit_documentation()
    lines = ["# Runtime observability audit"]
    catalogued = documentation["catalogued"]
    for section in ("events", "metrics", "diagnostics"):
        lines.append(f"\n## {section.title()}")
        lines.append(canonical_json(catalogued[section]))
    return "\n".join(lines) + "\n"


class ExecutionAudit:
    """Run and persist lifecycle, persistence and observability audits."""

    def __init__(self, store: Store, pid: str) -> None:
        self.store = store
        self.pid = check_id(pid, "principal id")
        self._lock = threading.RLock()

    def catalog(self) -> list[dict[str, Any]]:
        return audit_catalog()

    def run(
        self,
        *,
        session: ExecutionSession | Mapping[str, Any] | None = None,
        session_id: str | None = None,
        execution_id: str | None = None,
        partial_id: str | None = None,
        operation_key: str | None = None,
        trace_id: str | None = None,
        task_id: str | None = None,
        record: bool = False,
    ) -> dict[str, Any]:
        checks: dict[str, Any] = {}
        if session is None and session_id is not None:
            session = self.store.get_record(
                self.pid, SESSION_RECORD_KIND, check_id(session_id, "session id")
            )
        if session is not None:
            checks["lifecycle"] = audit_lifecycle(session)
        checks["persistence"] = audit_persistence(
            self.store,
            self.pid,
            execution_id=execution_id,
            partial_id=partial_id,
            session_id=session_id,
            operation_key=operation_key,
        )
        checks["observability"] = audit_observability(
            self.store, self.pid, trace_id=trace_id, task_id=task_id
        )
        report: dict[str, Any] = {
            "schema_version": OBSERVABILITY_SCHEMA_VERSION,
            "generated_at": utc_now(),
            "pid": self.pid,
            "issues": [20, 22, 23],
            "checks": checks,
            "valid": all(check["valid"] for check in checks.values()),
            "catalog": audit_catalog(),
        }
        report["report_digest"] = digest_object(report)
        if record:
            report["stored"] = self.record(report)
        return report

    def record(self, report: Mapping[str, Any]) -> dict[str, Any]:
        audit_id = f"audit.{uuid.uuid4().hex[:12]}"
        stored = dict(report)
        stored["audit_id"] = audit_id
        stored["recorded_at"] = utc_now()
        stored.pop("stored", None)
        stored["record_digest"] = digest_object(
            {k: v for k, v in stored.items() if k != "record_digest"}
        )
        with self._lock:
            self.store.put_record(self.pid, AUDIT_KIND, audit_id, stored)
            self.store.append_event(
                self.pid,
                AUDIT_EVENT_TYPE,
                {
                    "audit_id": audit_id,
                    "issues": stored.get("issues"),
                    "valid": stored.get("valid"),
                    "report_digest": stored.get("report_digest"),
                },
            )
        return stored

    def records(self) -> list[dict[str, Any]]:
        return self.store.list_records(self.pid, AUDIT_KIND)


def record_lifecycle_audit(
    store: Store,
    pid: str,
    record: ExecutionSession | Mapping[str, Any] | None = None,
    *,
    audit_id: str = "execution_lifecycle",
) -> dict[str, Any]:
    check_id(pid, "principal id")
    check_id(audit_id, "audit id")
    report: dict[str, Any] = {
        "issue": 20,
        "audit_id": audit_id,
        "recorded_at": utc_now(),
        "documentation": lifecycle_audit_documentation(),
        "rendered": render_lifecycle_audit(),
    }
    if record is not None:
        report["check"] = audit_lifecycle(record)
    report["record_digest"] = digest_object(report)
    store.put_record(pid, AUDIT_KIND, audit_id, report, immutable=False)
    store.append_event(
        pid,
        AUDIT_EVENT_TYPE,
        {
            "audit_id": audit_id,
            "issue": 20,
            "valid": report.get("check", {}).get("valid"),
        },
    )
    return report


def record_persistence_audit(
    store: Store,
    pid: str,
    *,
    execution_id: str | None = None,
    partial_id: str | None = None,
    session_id: str | None = None,
    operation_key: str | None = None,
    audit_id: str = "persistence_integrity",
) -> dict[str, Any]:
    check_id(pid, "principal id")
    check_id(audit_id, "audit id")
    report: dict[str, Any] = {
        "issue": 22,
        "audit_id": audit_id,
        "recorded_at": utc_now(),
        "check": audit_persistence(
            store,
            pid,
            execution_id=execution_id,
            partial_id=partial_id,
            session_id=session_id,
            operation_key=operation_key,
        ),
        "documentation": persistence_audit_documentation(),
        "rendered": render_persistence_audit(),
    }
    report["record_digest"] = digest_object(report)
    store.put_record(pid, AUDIT_KIND, audit_id, report, immutable=False)
    store.append_event(
        pid,
        AUDIT_EVENT_TYPE,
        {
            "audit_id": audit_id,
            "issue": 22,
            "valid": report["check"]["valid"],
        },
    )
    return report


def record_observability_audit(
    store: Store,
    pid: str,
    *,
    trace_id: str | None = None,
    task_id: str | None = None,
    audit_id: str = "runtime_observability",
) -> dict[str, Any]:
    check_id(pid, "principal id")
    check_id(audit_id, "audit id")
    report: dict[str, Any] = {
        "issue": 23,
        "audit_id": audit_id,
        "recorded_at": utc_now(),
        "check": audit_observability(store, pid, trace_id=trace_id, task_id=task_id),
        "documentation": observability_audit_documentation(),
        "rendered": render_observability_audit(),
    }
    report["record_digest"] = digest_object(report)
    store.put_record(pid, AUDIT_KIND, audit_id, report, immutable=False)
    store.append_event(
        pid,
        AUDIT_EVENT_TYPE,
        {
            "audit_id": audit_id,
            "issue": 23,
            "valid": report["check"]["valid"],
        },
    )
    return report


# ---------------------------------------------------------------------------
# Authoritative context retention and compression integrity (CON-439/440)
# ---------------------------------------------------------------------------


class AuthoritativeContext:
    """Retain active objectives, approvals and restrictions across compression."""

    def __init__(
        self,
        context_id: str = "context.default",
        *,
        store: Store | None = None,
        pid: str | None = None,
    ) -> None:
        _require_store_pair(store, pid)
        self.context_id = check_id(context_id, "context id")
        self.store = store
        self.pid = pid
        self.created_at = utc_now()
        self.updated_at = self.created_at
        self._items: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._lock = threading.RLock()
        if (
            self.store is not None
            and self.pid is not None
            and self.store.has_record(self.pid, CONTEXT_KIND, self.context_id)
        ):
            record = self.store.get_record(self.pid, CONTEXT_KIND, self.context_id)
            if not _verify_record_digest(record):
                raise ValidationError("authoritative context record digest mismatch")
            self.created_at = record.get("created_at", self.created_at)
            self.updated_at = record.get("updated_at", self.updated_at)
            for item in record.get("items") or []:
                self._items[item["item_id"]] = _clone(item)
                self._order.append(item["item_id"])

    def _ordered_items(self) -> list[dict[str, Any]]:
        return [_clone(self._items[item_id]) for item_id in self._order]

    def _persist(self, *, event: str, item: dict[str, Any]) -> None:
        self.updated_at = utc_now()
        if self.store is None or self.pid is None:
            return
        payload = {
            "schema_version": OBSERVABILITY_SCHEMA_VERSION,
            "context_id": self.context_id,
            "items": self._ordered_items(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        payload["record_digest"] = digest_object(payload)
        self.store.put_record(self.pid, CONTEXT_KIND, self.context_id, payload, immutable=False)
        self.store.append_event(
            self.pid,
            CONTEXT_EVENT_TYPE,
            {
                "context_id": self.context_id,
                "event": event,
                "item_id": item["item_id"],
                "category": item["category"],
                "status": item["status"],
            },
        )

    def add(
        self,
        item_id: str,
        content: str,
        *,
        category: str,
        status: str = "active",
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        check_id(item_id, "context item id")
        _require_text(content, "authoritative content")
        if category not in CONTEXT_CATEGORIES:
            raise ValidationError(f"unknown context category: {category!r}")
        if status not in CONTEXT_STATUSES:
            raise ValidationError(f"unknown context status: {status!r}")
        if metadata is not None and not isinstance(metadata, Mapping):
            raise ValidationError("context metadata must be a mapping")
        with self._lock:
            if item_id in self._items:
                raise Conflict(f"authoritative context item already exists: {item_id}")
            item = {
                "item_id": item_id,
                "content": content,
                "category": category,
                "status": status,
                "metadata": _clone(dict(metadata or {})),
                "created_at": utc_now(),
            }
            self._items[item_id] = item
            self._order.append(item_id)
            self._persist(event="context.item.added", item=item)
            return _clone(item)

    def add_objective(self, item_id: str, content: str, **extra: Any) -> dict[str, Any]:
        return self.add(item_id, content, category="objective", **extra)

    def add_approval(self, item_id: str, content: str, **extra: Any) -> dict[str, Any]:
        return self.add(item_id, content, category="approval", **extra)

    def add_restriction(self, item_id: str, content: str, **extra: Any) -> dict[str, Any]:
        return self.add(item_id, content, category="restriction", **extra)

    def get(self, item_id: str) -> dict[str, Any]:
        check_id(item_id, "context item id")
        with self._lock:
            try:
                return _clone(self._items[item_id])
            except KeyError as error:
                raise NotFound(f"authoritative context item not found: {item_id}") from error

    def update(
        self,
        item_id: str,
        *,
        status: str | None = None,
        content: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        check_id(item_id, "context item id")
        if status is not None and status not in CONTEXT_STATUSES:
            raise ValidationError(f"unknown context status: {status!r}")
        if content is not None:
            _require_text(content, "authoritative content")
        if metadata is not None and not isinstance(metadata, Mapping):
            raise ValidationError("context metadata must be a mapping")
        with self._lock:
            if item_id not in self._items:
                raise NotFound(f"authoritative context item not found: {item_id}")
            item = self._items[item_id]
            if status is not None:
                item["status"] = status
                item["status_updated_at"] = utc_now()
            if content is not None:
                item["content"] = content
            if metadata is not None:
                item["metadata"] = _clone(dict(metadata))
            if reason is not None:
                item["reason"] = _require_text(reason, "reason")
            self._persist(event="context.item.updated", item=item)
            return _clone(item)

    def resolve(self, item_id: str, *, resolution: str | None = None) -> dict[str, Any]:
        return self.update(
            item_id,
            status="resolved",
            metadata={"resolution": resolution} if resolution is not None else None,
        )

    def revoke(self, item_id: str, *, reason: str | None = None) -> dict[str, Any]:
        return self.update(item_id, status="revoked", reason=reason)

    def expire(self, item_id: str, *, reason: str | None = None) -> dict[str, Any]:
        return self.update(item_id, status="expired", reason=reason)

    def items(
        self, *, category: str | None = None, status: str | None = None
    ) -> list[dict[str, Any]]:
        if category is not None and category not in CONTEXT_CATEGORIES:
            raise ValidationError(f"unknown context category: {category!r}")
        if status is not None and status not in CONTEXT_STATUSES:
            raise ValidationError(f"unknown context status: {status!r}")
        with self._lock:
            result = []
            for item_id in self._order:
                item = self._items[item_id]
                if category is not None and item["category"] != category:
                    continue
                if status is not None and item["status"] != status:
                    continue
                result.append(_clone(item))
            return result

    def digest(self) -> str:
        with self._lock:
            return digest_object({"context_id": self.context_id, "items": self._ordered_items()})

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "schema_version": OBSERVABILITY_SCHEMA_VERSION,
                "context_id": self.context_id,
                "items": self._ordered_items(),
                "created_at": self.created_at,
                "updated_at": self.updated_at,
                "digest": self.digest(),
            }

    def verify(self) -> dict[str, Any]:
        problems: list[str] = []
        if self.store is not None and self.pid is not None:
            if not self.store.has_record(self.pid, CONTEXT_KIND, self.context_id):
                problems.append("record_missing")
            else:
                record = self.store.get_record(self.pid, CONTEXT_KIND, self.context_id)
                if not _verify_record_digest(record):
                    problems.append("record_digest_mismatch")
                if record.get("context_id") != self.context_id:
                    problems.append("context_id_mismatch")
        with self._lock:
            for item_id in self._order:
                item = self._items[item_id]
                if item.get("category") not in CONTEXT_CATEGORIES:
                    problems.append(f"item:{item_id}:invalid_category")
                if item.get("status") not in CONTEXT_STATUSES:
                    problems.append(f"item:{item_id}:invalid_status")
        return {
            "valid": not problems,
            "problems": problems,
            "digest": self.digest(),
            "item_count": len(self._order),
        }

    def identify(self) -> dict[str, Any]:
        """Identify active objectives, approvals and restrictions."""
        objectives = self.items(category="objective", status="active")
        approvals_all = self.items(category="approval")
        restrictions_all = self.items(category="restriction")
        active_approvals = [item for item in approvals_all if item["status"] == "active"]
        active_restrictions = [item for item in restrictions_all if item["status"] == "active"]
        return {
            "context_id": self.context_id,
            "active_objectives": _clone(objectives),
            "unresolved_objectives": _clone(objectives),
            "primary_objectives": _clone(
                [item for item in objectives if not item.get("metadata", {}).get("secondary")]
            ),
            "approvals": _clone(approvals_all),
            "active_approvals": _clone(active_approvals),
            "restrictions": _clone(restrictions_all),
            "active_restrictions": _clone(active_restrictions),
            "authorization_boundaries": _clone(active_approvals + active_restrictions),
            "digest": self.digest(),
        }

    def retention_section(self) -> str:
        """Render the authoritative context block that summaries must preserve."""
        identified = self.identify()
        lines = [
            "## Authoritative context (must be preserved)",
        ]
        for label, key in (
            ("Objective", "active_objectives"),
            ("Approval", "active_approvals"),
            ("Restriction", "active_restrictions"),
        ):
            for item in identified[key]:
                lines.append(f"- {label} [{item['item_id']}]: {item['content']}")
        return "\n".join(lines)

    def validate_summary(
        self,
        summary: str,
        *,
        required_categories: Sequence[str] = CONTEXT_CATEGORIES,
    ) -> dict[str, Any]:
        """Check that a compressed summary preserves unresolved work and boundaries."""
        if not isinstance(summary, str) or not summary.strip():
            raise ValidationError("summary must be a non-empty string")
        for category in required_categories:
            if category not in CONTEXT_CATEGORIES:
                raise ValidationError(f"unknown context category: {category!r}")
        identified = self.identify()
        required_items: list[dict[str, Any]] = []
        for category in required_categories:
            if category == "objective":
                required_items.extend(identified["active_objectives"])
            elif category == "approval":
                required_items.extend(identified["active_approvals"])
            else:
                required_items.extend(identified["active_restrictions"])
        missing: list[str] = []
        preserved: list[str] = []
        for item in required_items:
            if item["item_id"] in summary or item["content"] in summary:
                preserved.append(item["item_id"])
            else:
                missing.append(item["item_id"])
        missing_categories = sorted(
            {item["category"] for item in required_items if item["item_id"] in missing}
        )
        problems = [f"missing_authoritative_item:{item_id}" for item_id in missing]
        return {
            "issue": 64,
            "valid": not missing,
            "problems": problems,
            "missing_items": missing,
            "missing_categories": missing_categories,
            "preserved_items": preserved,
            "required_items": [item["item_id"] for item in required_items],
            "unresolved_work": [item["item_id"] for item in identified["active_objectives"]],
            "authorization_boundaries": [
                item["item_id"] for item in identified["authorization_boundaries"]
            ],
            "checked_categories": list(required_categories),
        }

    def require_summary(
        self,
        summary: str,
        *,
        required_categories: Sequence[str] = CONTEXT_CATEGORIES,
    ) -> dict[str, Any]:
        report = self.validate_summary(summary, required_categories=required_categories)
        if not report["valid"]:
            raise ContextCompressionError(
                "summary drops authoritative context: " + ", ".join(report["missing_items"])
            )
        return report


def verify_context_compression(
    context: AuthoritativeContext,
    summary: str,
    *,
    required_categories: Sequence[str] = CONTEXT_CATEGORIES,
) -> dict[str, Any]:
    """Run a compression-integrity check for an authoritative context summary."""
    if not isinstance(context, AuthoritativeContext):
        raise ValidationError("context must be an AuthoritativeContext")
    return context.validate_summary(summary, required_categories=required_categories)
