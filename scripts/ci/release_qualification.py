#!/usr/bin/env python3
"""#156 — Private release qualification gate.

Promotion to a private environment requires an evidence bundle (JSON) proving
every required check passed *and* an explicit authorized approver.  The gate
is pure validation: ``check_qualification(bundle)`` returns errors; the CLI
exits non-zero (blocked) when no bundle or an incomplete one is supplied.
Real private-environment execution needs infrastructure credentials (H12) —
this script enforces that such evidence cannot be faked by omission.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

REQUIRED_CHECKS = (
    "pr_verify",
    "manifest_compat",
    "authorization_regression",
    "lifecycle_regression",
    "persistence_compat",
    "context_integrity",
    "secret_scan",
    "release_manifest_validate",
    "contract_matrix",
    "rollback_qualification",
)


def check_qualification(bundle: Any) -> list[str]:
    """Return gate errors for a qualification evidence bundle."""
    errors: list[str] = []
    if not isinstance(bundle, dict):
        return ["qualification bundle is not a JSON object"]
    if not bundle.get("release_id"):
        errors.append("release_id is required")
    checks = bundle.get("checks") or {}
    if not isinstance(checks, dict):
        errors.append("checks must be an object of name -> result")
    else:
        for name in REQUIRED_CHECKS:
            if checks.get(name) != "pass":
                errors.append(f"required check not passed: {name} ({checks.get(name)!r})")
    if not (bundle.get("authorized_by") or "").strip():
        errors.append("authorized_by is required (explicit authorization)")
    if not bundle.get("evidence_refs"):
        errors.append("evidence_refs is required")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--bundle", type=Path, default=None)
    parser.add_argument(
        "--require-private",
        action="store_true",
        help="fail when the private environment is not configured",
    )
    args = parser.parse_args(argv)
    if args.require_private and not os.environ.get("ILCONDUTTORE_PRIVATE_ENV"):
        print(
            "release-qualification: BLOCKED — private environment not configured "
            "(set ILCONDUTTORE_PRIVATE_ENV; infrastructure credentials H12 required)"
        )
        return 2
    if not args.bundle:
        print("release-qualification: BLOCKED — no evidence bundle supplied")
        return 2
    errors = check_qualification(json.loads(args.bundle.read_text(encoding="utf-8")))
    if errors:
        print("release-qualification: FAIL")
        for error in errors:
            print(f"  {error}")
        return 1
    print(
        f"release-qualification: release {json.loads(args.bundle.read_text())['release_id']} qualified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
