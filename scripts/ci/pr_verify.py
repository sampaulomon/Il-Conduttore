#!/usr/bin/env python3
"""#149 — Pull-request verification.

Runs the defined static and behavioral checks for a pull request: ruff
(lint + format), the pytest suite, manifest compatibility, secret
exposure, and the regression/qualification checks.  Fails on the first
failed stage, listing every stage result.  All checks are the same scripts
the tooling workflow invokes.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

CI_DIR = Path(__file__).resolve().parent

STAGES: list[tuple[str, list[str]]] = [
    ("ruff check", [sys.executable, "-m", "ruff", "check", "src", "tests"]),
    ("ruff format", [sys.executable, "-m", "ruff", "format", "--check", "src", "tests"]),
    ("pytest", [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
    ("manifest-compat", [sys.executable, str(CI_DIR / "manifest_compat.py")]),
    ("secret-scan", [sys.executable, str(CI_DIR / "secret_scan.py")]),
    ("authorization-regression", [sys.executable, str(CI_DIR / "authorization_regression.py")]),
    ("lifecycle-regression", [sys.executable, str(CI_DIR / "lifecycle_regression.py")]),
    ("persistence-compat", [sys.executable, str(CI_DIR / "persistence_compat.py")]),
    ("context-integrity", [sys.executable, str(CI_DIR / "context_integrity.py")]),
    ("contract-matrix", [sys.executable, str(CI_DIR / "contract_matrix.py")]),
    ("rollback-qualification", [sys.executable, str(CI_DIR / "rollback_qualification.py")]),
]


def run_pr_verify(root: Path = ROOT) -> int:
    failures: list[str] = []
    for name, cmd in STAGES:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            failures.append(name)
            print(f"FAIL {name}\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
        else:
            print(f"PASS {name}")
    if failures:
        print(f"pr-verify: failed stages: {', '.join(failures)}")
        return 1
    print(f"pr-verify: all {len(STAGES)} stages passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_pr_verify())
