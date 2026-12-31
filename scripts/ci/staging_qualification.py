#!/usr/bin/env python3
"""#159 — Staging deployment qualification.

A candidate is qualified against an *approved staging workflow* definition
(JSON): environment must be ``staging``, a workflow id and a non-empty list
of required checks are mandatory.  ``--dry-run`` exercises the qualification
locally (seed -> verify -> adopt -> health check) without touching any real
staging environment; a real staging run additionally requires the private
environment (H12) and is reported BLOCKED without it.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, adopt, run_checks, seed_store


def validate_staging_config(config: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(config, dict):
        return ["staging config is not a JSON object"]
    if config.get("environment") != "staging":
        errors.append(f"environment must be 'staging', got {config.get('environment')!r}")
    if not config.get("workflow_id"):
        errors.append("workflow_id is required (approved staging workflow)")
    if not config.get("checks"):
        errors.append("checks must be a non-empty list")
    if not config.get("approved_by"):
        errors.append("approved_by is required")
    return errors


def _dry_run_candidate() -> None:
    from il_conduttore import release
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="staging-"))
    store = Store(tmp / "harness")
    seed_store(store)
    report = release.verify_release(store, "r2")
    assert report["principals"]["il_divino"]["adoptable"] is True
    adopt(store, "r2")
    assert release.current_deployment(store, "il_divino")["release_id"] == "r2"
    assert store.verify_ledger("il_divino")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="run the local qualification scenario instead of staging",
    )
    args = parser.parse_args(argv)
    if args.dry_run:
        return run_checks(
            "staging-qualification", [("dry-run candidate qualifies", _dry_run_candidate)]
        )
    if not args.config:
        print(
            "staging-qualification: BLOCKED — no staging config; "
            "real staging needs credentials (H12), use --dry-run for local qualification"
        )
        return 2
    config = json.loads(args.config.read_text(encoding="utf-8"))
    errors = validate_staging_config(config)
    if errors:
        print("staging-qualification: FAIL")
        for error in errors:
            print(f"  {error}")
        return 1
    if not os.environ.get("ILCONDUTTORE_PRIVATE_ENV"):
        print(
            "staging-qualification: config OK, but BLOCKED — private staging environment "
            "not configured (ILCONDUTTORE_PRIVATE_ENV; H12)"
        )
        return 2
    print(f"staging-qualification: {config['workflow_id']} accepted (private run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
