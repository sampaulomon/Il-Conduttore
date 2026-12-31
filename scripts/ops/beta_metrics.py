#!/usr/bin/env python3
"""Private-beta outcome metrics (INT-603..INT-607).

Reads a JSONL file of task-outcome records and reports first-pass success,
refinement effectiveness, intervention frequency and recurring failures.

Record schema (one JSON object per line; blank lines ignored)::

    {
      "task_id": "t-001", "workflow": "research-brief",
      "first_pass_accepted": true, "final_accepted": true,
      "first_pass_quality": 0.72, "refined_quality": 0.91,
      "first_attempt_cost": 0.12, "total_cost": 0.19,
      "latency_s": 42.0, "abandoned": false,
      "interventions": [{"type": "manual_correction", "count": 1},
                         {"type": "guidance", "count": 2}],
      "failure_category": null          # e.g. "model:hallucination",
                                        # "runtime:timeout"
    }

``first_pass_quality``/``refined_quality`` are scores in [0, 1]. Quality is
reported for uncorrected (first-pass) output separately from refined output,
never blended. Records failing validation abort the run.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

INTERVENTION_TYPES = {"manual_correction", "guidance", "rerun", "edit", "other"}
# Failure-category prefix -> owning backlog. Unknown prefixes are reported
# as unclassified rather than silently assigned.
CATEGORY_OWNERS = {
    "model": "model backlog",
    "runtime": "runtime backlog",
    "provider": "runtime backlog",
    "data": "runtime backlog",
    "usability": "model backlog",
}


def load_records(path: Path) -> list[dict]:
    records: list[dict] = []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        _validate(record, lineno)
        records.append(record)
    return records


def _validate(record: dict, lineno: int) -> None:
    for field in ("task_id", "first_pass_accepted", "final_accepted", "abandoned"):
        if field not in record:
            raise ValueError(f"record {lineno}: missing required field {field!r}")
    for field in ("first_pass_quality", "refined_quality"):
        if field in record and record[field] is not None and not 0.0 <= float(record[field]) <= 1.0:
            raise ValueError(f"record {lineno}: {field} must be in [0, 1]")
    for intervention in record.get("interventions", []):
        if intervention.get("type") not in INTERVENTION_TYPES:
            raise ValueError(
                f"record {lineno}: unknown intervention type {intervention.get('type')!r}"
            )
        if int(intervention.get("count", 1)) < 1:
            raise ValueError(f"record {lineno}: intervention count must be >= 1")
    if record.get("abandoned") and record["final_accepted"]:
        raise ValueError(f"record {lineno}: abandoned task cannot be accepted")


def _rate(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def first_pass_success(records: list[dict]) -> dict:
    """Uncorrected quality only: first-pass acceptance, all attempted tasks."""
    total = len(records)
    first = sum(1 for r in records if r["first_pass_accepted"])
    completed = [r for r in records if not r["abandoned"]]
    scores = [r["first_pass_quality"] for r in records if r.get("first_pass_quality") is not None]
    return {
        "attempted": total,
        "first_pass_accepted": first,
        "first_pass_success_rate": _rate(first, total),
        "first_pass_success_rate_completed_only": _rate(
            sum(1 for r in completed if r["first_pass_accepted"]), len(completed)
        ),
        "mean_first_pass_quality": statistics.fmean(scores) if scores else None,
        "scored_records": len(scores),
    }


def refinement_effectiveness(records: list[dict]) -> dict:
    """Quality gain and added cost for tasks that were refined."""
    refined = [
        r
        for r in records
        if r.get("refined_quality") is not None and r.get("first_pass_quality") is not None
    ]
    deltas = [r["refined_quality"] - r["first_pass_quality"] for r in refined]
    cost_deltas = [
        r["total_cost"] - r["first_attempt_cost"]
        for r in refined
        if r.get("total_cost") is not None and r.get("first_attempt_cost") is not None
    ]
    return {
        "refined_tasks": len(refined),
        "mean_quality_delta": statistics.fmean(deltas) if deltas else None,
        "tasks_improved": sum(1 for d in deltas if d > 0),
        "mean_additional_cost": statistics.fmean(cost_deltas) if cost_deltas else None,
        "total_additional_cost": sum(cost_deltas) if cost_deltas else None,
        "cost_deltas_reported": len(cost_deltas),
    }


def intervention_frequency(records: list[dict]) -> dict:
    per_task = []
    by_type: Counter[str] = Counter()
    for record in records:
        total = 0
        for intervention in record.get("interventions", []):
            count = int(intervention.get("count", 1))
            total += count
            by_type[intervention["type"]] += count
        per_task.append(total)
    manual = sum(
        c
        for r in records
        for i in r.get("interventions", [])
        if i["type"] == "manual_correction"
        for c in [int(i.get("count", 1))]
    )
    return {
        "tasks": len(records),
        "interventions_per_task": statistics.fmean(per_task) if per_task else None,
        "tasks_with_interventions": sum(1 for n in per_task if n > 0),
        "intervention_rate": _rate(sum(1 for n in per_task if n > 0), len(records)),
        "manual_corrections": manual,
        "manual_correction_rate": _rate(
            sum(
                1
                for r in records
                if any(i["type"] == "manual_correction" for i in r.get("interventions", []))
            ),
            len(records),
        ),
        "abandoned": sum(1 for r in records if r["abandoned"]),
        "abandoned_rate": _rate(sum(1 for r in records if r["abandoned"]), len(records)),
        "by_type": dict(sorted(by_type.items())),
    }


def recurring_failures(records: list[dict], threshold: int = 2) -> list[dict]:
    counts: Counter[str] = Counter(
        r["failure_category"] for r in records if r.get("failure_category")
    )
    recurring = []
    for category, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if count < threshold:
            continue
        owner = CATEGORY_OWNERS.get(category.split(":", 1)[0], "unclassified")
        recurring.append({"category": category, "count": count, "owner": owner})
    return recurring


def analyse(records: list[dict], threshold: int = 2) -> dict:
    return {
        "first_pass_success": first_pass_success(records),
        "refinement_effectiveness": refinement_effectiveness(records),
        "intervention_frequency": intervention_frequency(records),
        "recurring_failures": recurring_failures(records, threshold),
        "final_acceptance_rate": _rate(
            sum(1 for r in records if r["final_accepted"]), len(records)
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSONL task-outcome records")
    parser.add_argument("--recurring-threshold", type=int, default=2)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    try:
        records = load_records(args.input)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not records:
        print("error: no records", file=sys.stderr)
        return 2
    report = analyse(records, args.recurring_threshold)
    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"tasks: {report['first_pass_success']['attempted']}")
        print(f"first-pass success: {report['first_pass_success']['first_pass_success_rate']}")
        print(f"final acceptance: {report['final_acceptance_rate']}")
        print(f"interventions/task: {report['intervention_frequency']['interventions_per_task']}")
        print(f"abandoned: {report['intervention_frequency']['abandoned_rate']}")
        for failure in report["recurring_failures"]:
            print(
                f"recurring failure: {failure['category']} x{failure['count']} -> {failure['owner']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
