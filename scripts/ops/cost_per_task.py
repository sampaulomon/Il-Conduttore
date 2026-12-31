#!/usr/bin/env python3
"""Cost per successful task (INT-625).

Formula::

    cost_per_successful_task = total_cost_all_attempts / successful_tasks

where ``total_cost_all_attempts`` sums, over *every* attempted task
(including failures, retries and abandoned work), the four mandatory cost
components: ``inference``, ``rendering``, ``storage`` and ``retry``.
Failed work therefore raises the denominator-adjusted cost instead of
being hidden. A task is successful when ``accepted`` is true.

Input JSONL, one record per attempted task::

    {"task_id": "t-1", "accepted": true,
     "cost": {"inference": 0.12, "rendering": 0.02, "storage": 0.01, "retry": 0.03}}

``retry`` is the extra inference/rendering spend caused by retries, so it
must not be folded into ``inference``. All components must be present and
non-negative. With zero successful tasks the headline metric is null
(not infinity) and the run exits 1, so an empty/failed cohort can never
masquerade as a zero cost.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

COMPONENTS = ("inference", "rendering", "storage", "retry")


def load_records(path: Path) -> list[dict]:
    records = []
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
    if "accepted" not in record or "cost" not in record:
        raise ValueError(f"record {lineno}: missing 'accepted' or 'cost'")
    cost = record["cost"]
    if not isinstance(cost, dict):
        raise TypeError(f"record {lineno}: 'cost' must be an object")
    for component in COMPONENTS:
        if component not in cost:
            raise ValueError(f"record {lineno}: missing cost component {component!r}")
        if float(cost[component]) < 0:
            raise ValueError(f"record {lineno}: {component} cost must be >= 0")


def _total(record: dict) -> float:
    return sum(float(record["cost"][c]) for c in COMPONENTS)


def cost_per_successful_task(records: list[dict]) -> dict:
    if not records:
        raise ValueError("no cost records")
    successful = [r for r in records if r["accepted"]]
    totals = [_total(r) for r in records]
    by_component = {c: sum(float(r["cost"][c]) for r in records) for c in COMPONENTS}
    successful_totals = [_total(r) for r in successful]
    return {
        "attempted_tasks": len(records),
        "successful_tasks": len(successful),
        "success_rate": len(successful) / len(records),
        "total_cost": sum(totals),
        "by_component": by_component,
        "cost_per_successful_task": (sum(totals) / len(successful) if successful else None),
        "mean_cost_per_successful_task": (
            statistics.fmean(successful_totals) if successful_totals else None
        ),
        "retry_cost_share": (by_component["retry"] / sum(totals) if sum(totals) else 0.0),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSONL cost records")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    try:
        report = cost_per_successful_task(load_records(args.input))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"cost per successful task: {report['cost_per_successful_task']}")
        print(f"attempted={report['attempted_tasks']} successful={report['successful_tasks']}")
        print(f"total cost: {report['total_cost']} by component: {report['by_component']}")
    return 1 if report["cost_per_successful_task"] is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
