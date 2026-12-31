#!/usr/bin/env python3
"""#15 — Record the harness test baseline.

Runs the pytest suite once and writes a deterministic JSON record of the
outcome (passed/failed/skipped counts parsed from pytest's summary line) to
``--output`` (default ``artifacts/ci-baseline.json``).  Skips are recorded,
never hidden: a non-zero pytest exit still produces a record and exits 1.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

_COUNT_RE = re.compile(r"(\d+) (passed|failed|skipped|errors?)")


def parse_summary(output: str) -> dict[str, int]:
    """Parse pytest's final ``N passed, M failed, K skipped`` line."""
    lines = [line for line in output.splitlines() if " passed" in line or " failed" in line]
    if not lines:
        return {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for number, kind in _COUNT_RE.findall(lines[-1]):
        counts["errors" if kind.startswith("error") else kind] = int(number)
    return counts


def run_baseline(root: Path, output: Path, extra_args: list[str] | None = None) -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *(extra_args or [])],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    record = {
        "command": "python -m pytest -q -p no:cacheprovider",
        "returncode": proc.returncode,
        "counts": parse_summary(proc.stdout + proc.stderr),
        "tail": (proc.stdout + proc.stderr).splitlines()[-5:],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"baseline: {record['counts']} returncode={proc.returncode} -> {output}")
    return 0 if proc.returncode == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "ci-baseline.json")
    args = parser.parse_args(argv)
    return run_baseline(args.root, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
