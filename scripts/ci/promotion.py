#!/usr/bin/env python3
"""#161 — Promotion approval controls.

Production promotion requires *explicit* authorization: a signed approval
record (decision ``go``, named approver, evidence refs, production target)
plus a passing qualification bundle.  Without an approval record the gate
fails closed and changes no state.  The human go/no-go decision (H20) is
the only part that cannot be automated; this script enforces its shape.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT
from release_qualification import check_qualification


def check_promotion(approval: Any, bundle: Any) -> list[str]:
    """Return promotion-gate errors; empty means promotion may proceed."""
    errors: list[str] = []
    if not isinstance(approval, dict):
        return ["approval record is not a JSON object"]
    if approval.get("decision") != "go":
        errors.append(f"decision must be 'go', got {approval.get('decision')!r}")
    if not (approval.get("approved_by") or "").strip():
        errors.append("approved_by is required (explicit authorization)")
    if approval.get("target_environment") != "production":
        errors.append("target_environment must be 'production'")
    if not approval.get("evidence_refs"):
        errors.append("approval evidence_refs is required")
    if isinstance(bundle, dict) and bundle.get("release_id") != approval.get("release_id"):
        errors.append("approval release_id does not match qualification bundle")
    errors.extend(check_qualification(bundle))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--approval", type=Path, default=None)
    parser.add_argument("--bundle", type=Path, default=None)
    args = parser.parse_args(argv)
    if not args.approval:
        print(
            "promotion: BLOCKED — production deployment requires explicit authorization "
            "(approval record, H20); no state changed"
        )
        return 2
    approval = json.loads(args.approval.read_text(encoding="utf-8"))
    bundle = json.loads(args.bundle.read_text(encoding="utf-8")) if args.bundle else None
    errors = check_promotion(approval, bundle)
    if errors:
        print("promotion: FAIL")
        for error in errors:
            print(f"  {error}")
        return 1
    print(f"promotion: {approval['release_id']} approved by {approval['approved_by']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
