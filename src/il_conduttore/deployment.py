"""Deployment contracts: serving templates, capacity, failure handling,
immutable releases and observability (deployment programme, Phase 5).

Pure stdlib + ``core`` primitives.  Nothing here provisions infrastructure,
contacts a provider, or reads credentials; it validates the artefacts that a
human-approved deployment uses, so misconfiguration fails locally instead of
in production.  Environment-specific values live in ``deploy/`` and are
checked by ``tests/test_deployment_programme.py``.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .core import ValidationError, check_digest, digest_object

SCHEMA_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _require_mapping(value: Any, what: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValidationError(f"{what} must be a mapping, got {type(value).__name__}")
    return value


def _require_text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{what} must be a non-empty string")
    return value


def _require_positive_int(value: Any, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError(f"{what} must be a positive integer, got {value!r}")
    return value


def _require_positive_number(value: Any, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValidationError(f"{what} must be a positive number, got {value!r}")
    return float(value)


def _require_non_negative_int(value: Any, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"{what} must be a non-negative integer, got {value!r}")
    return value


def load_json_config(path: str | Path) -> dict[str, Any]:
    """Load a JSON deployment config file, raising ValidationError on bad JSON."""
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValidationError(f"cannot read config {p}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationError(f"invalid JSON in config {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError(f"config {p} must be a JSON object")
    return data


# ---------------------------------------------------------------------------
# #81 — serving-template compatibility
# ---------------------------------------------------------------------------

_SERVING_TEMPLATE_REQUIRED = frozenset(
    {"schema_version", "model_id", "model_revision", "tokenizer", "prompt_template", "sampling"}
)


def validate_serving_template(
    template: Any,
    *,
    expected_tokenizer_digest: str | None = None,
    expected_prompt_digest: str | None = None,
    expected_model_revision: str | None = None,
) -> dict[str, Any]:
    """Validate a serving template against qualification conditions.

    Tokenizer identity (kind/revision/digest), prompt-template identity and
    sampling parameters must match the conditions under which the model was
    qualified.  When an expected digest/revision is supplied, a mismatch is
    a hard error — silently serving with a different tokenizer or prompt
    formatting invalidates qualification evidence.
    """
    t = _require_mapping(template, "serving template")
    missing = _SERVING_TEMPLATE_REQUIRED - set(t)
    if missing:
        raise ValidationError(f"serving template missing fields: {sorted(missing)}")
    if t["schema_version"] != SCHEMA_VERSION:
        raise ValidationError(f"serving template schema_version must be {SCHEMA_VERSION!r}")
    _require_text(t["model_id"], "model_id")
    _require_text(t["model_revision"], "model_revision")
    if expected_model_revision is not None and t["model_revision"] != expected_model_revision:
        raise ValidationError(
            f"model_revision {t['model_revision']!r} != qualified {expected_model_revision!r}"
        )

    tok = _require_mapping(t["tokenizer"], "tokenizer")
    for k in ("kind", "revision", "digest"):
        _require_text(tok.get(k), f"tokenizer.{k}")
    check_digest(tok["digest"])
    if expected_tokenizer_digest is not None and tok["digest"] != expected_tokenizer_digest:
        raise ValidationError("tokenizer digest does not match qualification conditions")

    prompt = _require_mapping(t["prompt_template"], "prompt_template")
    for k in ("name", "version", "digest"):
        _require_text(prompt.get(k), f"prompt_template.{k}")
    check_digest(prompt["digest"])
    if expected_prompt_digest is not None and prompt["digest"] != expected_prompt_digest:
        raise ValidationError("prompt_template digest does not match qualification conditions")

    sampling = _require_mapping(t["sampling"], "sampling")
    for k in ("temperature", "top_p", "max_tokens"):
        if k not in sampling:
            raise ValidationError(f"sampling missing {k!r}")
    if not isinstance(sampling["temperature"], (int, float)) or isinstance(
        sampling["temperature"], bool
    ):
        raise ValidationError("sampling.temperature must be a number")
    if not 0.0 <= float(sampling["temperature"]) <= 2.0:
        raise ValidationError("sampling.temperature must be in [0, 2]")
    if not isinstance(sampling["top_p"], (int, float)) or isinstance(sampling["top_p"], bool):
        raise ValidationError("sampling.top_p must be a number")
    if not 0.0 < float(sampling["top_p"]) <= 1.0:
        raise ValidationError("sampling.top_p must be in (0, 1]")
    _require_positive_int(sampling["max_tokens"], "sampling.max_tokens")

    if "timeout_seconds" in t:
        timeout = t["timeout_seconds"]
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValidationError("timeout_seconds must be a positive number")
    return dict(t)


# ---------------------------------------------------------------------------
# #83 — capacity and concurrency limits
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapacityLimits:
    max_concurrent_requests: int = 16
    max_requests_per_minute: int = 120
    max_tokens_per_request: int = 4096
    queue_depth: int = 32
    request_timeout_seconds: float = 120.0
    # Approval is recorded, not asserted: production use requires H22/H03.
    approval: str = "provisional-defaults"  # not a secret

    def __post_init__(self) -> None:
        _require_positive_int(self.max_concurrent_requests, "max_concurrent_requests")
        _require_positive_int(self.max_requests_per_minute, "max_requests_per_minute")
        _require_positive_int(self.max_tokens_per_request, "max_tokens_per_request")
        _require_non_negative_int(self.queue_depth, "queue_depth")
        if self.request_timeout_seconds <= 0:
            raise ValidationError("request_timeout_seconds must be positive")

    @classmethod
    def from_dict(cls, data: Any) -> CapacityLimits:
        d = _require_mapping(data, "capacity limits")
        if set(d) - {
            "max_concurrent_requests",
            "max_requests_per_minute",
            "max_tokens_per_request",
            "queue_depth",
            "request_timeout_seconds",
            "approval",
        }:
            raise ValidationError(
                f"capacity limits has unknown fields: {sorted(set(d) - set(cls.__dataclass_fields__))}"
            )
        return cls(
            max_concurrent_requests=_require_positive_int(
                d.get("max_concurrent_requests", 16), "max_concurrent_requests"
            ),
            max_requests_per_minute=_require_positive_int(
                d.get("max_requests_per_minute", 120), "max_requests_per_minute"
            ),
            max_tokens_per_request=_require_positive_int(
                d.get("max_tokens_per_request", 4096), "max_tokens_per_request"
            ),
            queue_depth=_require_non_negative_int(d.get("queue_depth", 32), "queue_depth"),
            request_timeout_seconds=_require_positive_number(
                d.get("request_timeout_seconds", 120.0), "request_timeout_seconds"
            ),
            approval=str(d.get("approval", "provisional-defaults")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_concurrent_requests": self.max_concurrent_requests,
            "max_requests_per_minute": self.max_requests_per_minute,
            "max_tokens_per_request": self.max_tokens_per_request,
            "queue_depth": self.queue_depth,
            "request_timeout_seconds": self.request_timeout_seconds,
            "approval": self.approval,
        }


@dataclass(frozen=True)
class CapacityDecision:
    allowed: bool
    reason: str
    retry_after_seconds: float | None = None


def check_capacity(
    limits: CapacityLimits,
    *,
    current_concurrent: int,
    queued: int = 0,
    requests_this_minute: int = 0,
    tokens_requested: int = 0,
) -> CapacityDecision:
    """Enforce concurrency/rate/queue/token ceilings before admitting work."""
    if tokens_requested > limits.max_tokens_per_request:
        return CapacityDecision(False, "token_budget_exceeded")
    if current_concurrent >= limits.max_concurrent_requests:
        if queued < limits.queue_depth:
            return CapacityDecision(False, "queue_available", retry_after_seconds=5.0)
        return CapacityDecision(False, "at_concurrency_limit")
    if requests_this_minute >= limits.max_requests_per_minute:
        return CapacityDecision(False, "rate_limit_exceeded", retry_after_seconds=30.0)
    return CapacityDecision(True, "admitted")


# ---------------------------------------------------------------------------
# #84 — inference failure handling
# ---------------------------------------------------------------------------

# Provider-side / transient: retry with backoff, then fail closed.
_RETRYABLE = frozenset({408, 429, 500, 502, 503, 504})
# Client-side: never retry; report to caller without leaking provider detail.
_CLIENT = frozenset({400, 401, 403, 404, 422})


def classify_inference_failure(status: int | None, error: str | None = None) -> str:
    """Return ``retryable`` | ``client`` | ``fail_closed`` for a failure."""
    if status is not None:
        if status in _RETRYABLE:
            return "retryable"
        if status in _CLIENT:
            return "client"
    return "fail_closed"


def backoff_delay(attempt: int, *, base_seconds: float = 1.0, cap_seconds: float = 30.0) -> float:
    """Deterministic exponential backoff (no jitter: tests and operators)."""
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    return min(cap_seconds, base_seconds * (2 ** (attempt - 1)))


@dataclass
class CircuitBreaker:
    """Opens after ``threshold`` consecutive failures; half-opens after cooldown."""

    failure_threshold: int = 5
    cooldown_seconds: float = 60.0
    _consecutive_failures: int = field(default=0, init=False)
    _opened_at: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        _require_positive_int(self.failure_threshold, "failure_threshold")
        if self.cooldown_seconds <= 0:
            raise ValidationError("cooldown_seconds must be positive")

    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None

    def record_failure(self, now: float | None = None) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self.failure_threshold and self._opened_at is None:
            self._opened_at = now if now is not None else time.monotonic()

    def is_open(self, now: float | None = None) -> bool:
        if self._opened_at is None:
            return False
        return (
            now if now is not None else time.monotonic()
        ) - self._opened_at < self.cooldown_seconds


def handle_inference_failure(
    status: int | None,
    *,
    attempt: int = 1,
    max_attempts: int = 3,
    breaker: CircuitBreaker | None = None,
    error: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Controlled failure: never raise, never leak provider internals.

    Returns a JSON-safe decision: retry (with backoff), reject as client
    error, or fail closed with a generic message.  Provider ``error`` text is
    deliberately dropped from the result.
    """
    _require_positive_int(max_attempts, "max_attempts")
    if breaker is not None and breaker.is_open(now=now):
        return {
            "action": "fail_closed",
            "retryable": False,
            "retry_after_seconds": breaker.cooldown_seconds,
            "error_code": "provider_unavailable",
            "message": "Inference provider is temporarily unavailable.",
        }
    kind = classify_inference_failure(status, error)
    if breaker is not None:
        breaker.record_failure(now=now)
    if kind == "client":
        return {
            "action": "reject",
            "retryable": False,
            "retry_after_seconds": None,
            "error_code": "invalid_request",
            "message": "The request could not be processed.",
        }
    if kind == "retryable" and attempt < max_attempts:
        return {
            "action": "retry",
            "retryable": True,
            "retry_after_seconds": backoff_delay(attempt),
            "error_code": "provider_unavailable",
            "message": "Inference provider is temporarily unavailable.",
        }
    return {
        "action": "fail_closed",
        "retryable": False,
        "retry_after_seconds": None,
        "error_code": "provider_unavailable",
        "message": "Inference provider is temporarily unavailable.",
    }


# ---------------------------------------------------------------------------
# #104 / #105 — immutable releases and rollback
# ---------------------------------------------------------------------------

_RELEASE_REQUIRED = frozenset(
    {
        "schema_version",
        "release_id",
        "approved_by",
        "approval_ref",
        "harness_version",
        "model_id",
        "model_revision",
        "tokenizer_digest",
        "prompt_template_digest",
        "image_digest",
        "config_digest",
    }
)


def validate_release_manifest(manifest: Any) -> dict[str, Any]:
    """A manifest selects *exact* approved components — digests, not tags."""
    m = _require_mapping(manifest, "release manifest")
    missing = _RELEASE_REQUIRED - set(m)
    if missing:
        raise ValidationError(f"release manifest missing fields: {sorted(missing)}")
    if m["schema_version"] != SCHEMA_VERSION:
        raise ValidationError(f"release manifest schema_version must be {SCHEMA_VERSION!r}")
    for k in (
        "release_id",
        "approved_by",
        "approval_ref",
        "harness_version",
        "model_id",
        "model_revision",
    ):
        _require_text(m[k], k)
    for k in ("tokenizer_digest", "prompt_template_digest", "image_digest", "config_digest"):
        check_digest(m[k])
    if "immutable" in m and m["immutable"] is not True:
        raise ValidationError("release manifest must be immutable")
    return dict(m)


def build_deployment_record(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Digest-stamped deployment record for a validated manifest."""
    clean = validate_release_manifest(manifest)
    clean["immutable"] = True
    return {**clean, "manifest_digest": digest_object(clean), "schema_version": SCHEMA_VERSION}


def plan_deployment(
    manifest: Any, *, previous_manifest: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Ordered deploy steps for a manifest.  No step trains or mutates images."""
    clean = validate_release_manifest(manifest)
    steps = [
        {"step": "verify_manifest_digest", "release_id": clean["release_id"]},
        {"step": "verify_image_digest", "digest": clean["image_digest"]},
        {"step": "verify_tokenizer_and_prompt_digests"},
        {"step": "deploy_immutable_image", "digest": clean["image_digest"]},
        {"step": "smoke_check", "release_id": clean["release_id"]},
    ]
    if previous_manifest is not None:
        validate_release_manifest(previous_manifest)
        steps.append(
            {"step": "retain_previous_release", "release_id": previous_manifest["release_id"]}
        )
    return steps


def plan_rollback(current: Any, previous: Any) -> list[dict[str, Any]]:
    """Restore a previous approved release.  No training, no rebuild."""
    cur = validate_release_manifest(current)
    prev = validate_release_manifest(previous)
    if cur["release_id"] == prev["release_id"]:
        raise ValidationError("rollback target must differ from current release")
    return [
        {"step": "verify_manifest_digest", "release_id": prev["release_id"]},
        {"step": "restore_immutable_image", "digest": prev["image_digest"]},
        {"step": "restore_config", "digest": prev["config_digest"]},
        {"step": "smoke_check", "release_id": prev["release_id"]},
        {"step": "record_rollback", "from": cur["release_id"], "to": prev["release_id"]},
    ]


def validate_rollback_eligible(current: Any, previous: Any) -> bool:
    """Both manifests must be valid approved releases, distinct ids."""
    plan_rollback(current, previous)
    return True


# ---------------------------------------------------------------------------
# #102 — deployment observability config
# ---------------------------------------------------------------------------


def validate_observability_config(config: Any) -> dict[str, Any]:
    c = _require_mapping(config, "observability config")
    for k in ("metrics", "alerts", "logs", "retention_days"):
        if k not in c:
            raise ValidationError(f"observability config missing {k!r}")
    metrics = _require_mapping(c["metrics"], "metrics")
    for k in ("task_failures", "latency", "cost", "security_events"):
        if k not in metrics:
            raise ValidationError(f"observability metrics missing {k!r} (issue #102 acceptance)")
    alerts = _require_mapping(c["alerts"], "alerts")
    if not isinstance(alerts.get("error_rate_threshold"), (int, float)) or isinstance(
        alerts.get("error_rate_threshold"), bool
    ):
        raise ValidationError("alerts.error_rate_threshold must be a number")
    if not 0.0 < float(alerts["error_rate_threshold"]) <= 1.0:
        raise ValidationError("alerts.error_rate_threshold must be in (0, 1]")
    _require_positive_int(alerts.get("p95_latency_seconds"), "alerts.p95_latency_seconds")
    _require_text(alerts.get("page_recipients"), "alerts.page_recipients")
    logs = _require_mapping(c["logs"], "logs")
    if logs.get("format") != "json":
        raise ValidationError("logs.format must be 'json'")
    if logs.get("include_secrets") is not False:
        raise ValidationError("logs.include_secrets must be false")
    _require_positive_int(c["retention_days"], "retention_days")
    return dict(c)


__all__ = [
    "SCHEMA_VERSION",
    "CapacityDecision",
    "CapacityLimits",
    "CircuitBreaker",
    "backoff_delay",
    "build_deployment_record",
    "check_capacity",
    "classify_inference_failure",
    "handle_inference_failure",
    "load_json_config",
    "plan_deployment",
    "plan_rollback",
    "validate_observability_config",
    "validate_release_manifest",
    "validate_rollback_eligible",
    "validate_serving_template",
]
