#!/usr/bin/env python3
"""Cost circuit-breaker decision logic (INT-616, design support).

Pure decision function: given observed spend and approved limits it says
whether to keep operating, warn, throttle or halt. Enforcement (actually
stopping spend) is wired by the operator into the billing/worker control
plane; this module deliberately has no side effects, so the thresholds
can be exercised without touching production. Limits are inputs, never
hard-coded approvals — see ``docs/operations/cost-circuit-breakers.md``.

Levels, in spend fraction of the approved budget:
``< warn`` ok, ``< throttle`` warn, ``< halt`` throttle, otherwise halt.
Boundaries are inclusive upward (spend == warn threshold warns).
"""

from __future__ import annotations

import argparse
import json
import sys


def decide(
    spend: float, budget: float, warn: float = 0.8, throttle: float = 0.95, halt: float = 1.0
) -> str:
    """Return ``ok`` / ``warn`` / ``throttle`` / ``halt`` for ``spend``."""
    if budget <= 0:
        raise ValueError("budget must be > 0")
    if spend < 0:
        raise ValueError("spend must be >= 0")
    if not 0 < warn < throttle <= halt:
        raise ValueError("thresholds must satisfy 0 < warn < throttle <= halt")
    fraction = spend / budget
    if fraction >= halt:
        return "halt"
    if fraction >= throttle:
        return "throttle"
    if fraction >= warn:
        return "warn"
    return "ok"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spend", type=float, required=True)
    parser.add_argument("--budget", type=float, required=True)
    parser.add_argument("--warn", type=float, default=0.8)
    parser.add_argument("--throttle", type=float, default=0.95)
    parser.add_argument("--halt", type=float, default=1.0)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    try:
        level = decide(args.spend, args.budget, args.warn, args.throttle, args.halt)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(
            json.dumps(
                {
                    "spend": args.spend,
                    "budget": args.budget,
                    "fraction": args.spend / args.budget,
                    "level": level,
                }
            )
        )
    else:
        print(level)
    return {"ok": 0, "warn": 0, "throttle": 1, "halt": 1}[level]


if __name__ == "__main__":
    raise SystemExit(main())
