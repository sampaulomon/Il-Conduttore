#!/usr/bin/env python3
"""Service-level objective evaluation (INT-610).

Evaluates approved SLOs against production-like traffic events. The SLO
values themselves are supplied by the operator (see
``docs/operations/slo.md``); this script measures, it does not approve.

Event JSONL, one object per line::

    {"ts": "2027-01-01T00:00:00Z", "status": "ok", "latency_s": 12.0,
     "task_success": true}

``status`` is ``ok`` or ``error``. Availability counts ``error`` events
as unavailable. Latency uses all events with a ``latency_s`` value.
Task-success rate uses events carrying ``task_success``.

Config JSON (all keys optional; defaults below)::

    {"availability_target": 0.99, "latency_p95_s": 30.0,
     "task_success_target": 0.95, "min_events": 1}

Exits 1 when any objective is missed or there are too few events.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULTS = {
    "availability_target": 0.99,
    "latency_p95_s": 30.0,
    "task_success_target": 0.95,
    "min_events": 1,
}


def load_events(path: Path) -> list[dict]:
    events = []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        if event.get("status") not in ("ok", "error"):
            raise ValueError(f"record {lineno}: status must be 'ok' or 'error'")
        events.append(event)
    return events


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, min(len(ordered) - 1, math.ceil(pct / 100 * len(ordered)) - 1))
    return ordered[rank]


def evaluate(events: list[dict], config: dict) -> dict:
    cfg = {**DEFAULTS, **config}
    availability = sum(1 for e in events if e["status"] == "ok") / len(events) if events else None
    p95 = percentile([float(e["latency_s"]) for e in events if "latency_s" in e], 95)
    scored = [e for e in events if "task_success" in e]
    success = sum(1 for e in scored if e["task_success"]) / len(scored) if scored else None
    checks = {
        "availability": (availability is not None and availability >= cfg["availability_target"]),
        "latency_p95": (p95 is not None and p95 <= cfg["latency_p95_s"]),
        "task_success": (success is not None and success >= cfg["task_success_target"]),
    }
    if len(events) < cfg["min_events"]:
        checks = {name: False for name in checks}
    return {
        "events": len(events),
        "availability": availability,
        "availability_target": cfg["availability_target"],
        "latency_p95_s": p95,
        "latency_p95_target_s": cfg["latency_p95_s"],
        "task_success_rate": success,
        "task_success_target": cfg["task_success_target"],
        "checks": checks,
        "passed": all(checks.values()),
        "error_budget_remaining": (
            (availability - (1 - cfg["availability_target"])) / cfg["availability_target"]
            if availability is not None
            else None
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSONL SLO events")
    parser.add_argument("--config", type=Path, help="JSON SLO configuration")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    config: dict = {}
    if args.config:
        try:
            config = json.loads(args.config.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    try:
        report = evaluate(load_events(args.input), config)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"availability {report['availability']} (target {report['availability_target']})")
        print(f"latency p95 {report['latency_p95_s']}s (target {report['latency_p95_target_s']}s)")
        print(
            f"task success {report['task_success_rate']} (target {report['task_success_target']})"
        )
        print(f"passed: {report['passed']}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
