#!/usr/bin/env python3
"""#157 — Contract compatibility matrix.

Exercised against a throwaway store: every stable contract combination must
be adoptable, every candidate (breaking) combination must be blocked until
its migrations are recorded, and then adoptable.  Writes a deterministic
JSON matrix (principal x harness/schema version x adoptable) to --output.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, run_checks


def build_matrix(store: Any) -> list[dict[str, Any]]:
    from il_conduttore import release

    rows: list[dict[str, Any]] = []
    for principal, harness, schema, release_id, supersedes in [
        ("il_divino", "1.0.0", "1.0.0", "stable-1", None),
        ("il_divino", "1.0.0", "1.0.0", "stable-2", "stable-1"),
        ("il_divino", "2.0.0", "2.0.0", "candidate", "stable-2"),
    ]:
        release.build_release(
            store,
            release_id,
            harness=harness,
            schemas={"design_sample": schema},
            adapters={"collect": "1.0.0"},
            supersedes=supersedes,
            conditions={"platform": "darwin-arm64"},
        )
        entry = release.verify_release(store, release_id)["principals"][principal]
        rows.append(
            {
                "principal": principal,
                "release": release_id,
                "harness": harness,
                "schema": schema,
                "adoptable": entry["adoptable"],
                "breaking_unmigrated": sorted(entry["breaking_unmigrated"]),
            }
        )
    return rows


def _matrix_rows() -> list[dict[str, Any]]:
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="matrix-"))
    store = Store(tmp / "harness")
    release = __import__("il_conduttore.release", fromlist=["release"])
    release.register_principal(
        store,
        "il_divino",
        version="1.0.0",
        components={
            "harness": "1.0.0",
            "schemas": {"design_sample": "1.0.0"},
            "adapters": {"collect": "1.0.0"},
        },
        environment={"platform": "darwin-arm64"},
    )
    return build_matrix(store)


def _stable_rows_adoptable() -> None:
    rows = _matrix_rows()
    assert all(r["adoptable"] for r in rows if r["release"].startswith("stable"))


def _candidate_blocked_until_migrated() -> None:
    from il_conduttore import release
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="matrix-"))
    store = Store(tmp / "harness")
    release.register_principal(
        store,
        "il_divino",
        version="1.0.0",
        components={
            "harness": "1.0.0",
            "schemas": {"design_sample": "1.0.0"},
            "adapters": {"collect": "1.0.0"},
        },
        environment={"platform": "darwin-arm64"},
    )
    build_matrix(store)
    assert (
        release.verify_release(store, "candidate")["principals"]["il_divino"]["adoptable"] is False
    )
    release.record_migration(
        store,
        "mig-h",
        from_release="stable-2",
        to_release="candidate",
        component="harness",
        steps=["reinstall"],
        approved_by="lead",
        evidence_refs=["e"],
    )
    release.record_migration(
        store,
        "mig-s",
        from_release="stable-2",
        to_release="candidate",
        component="schemas.design_sample",
        steps=["convert"],
        approved_by="lead",
        evidence_refs=["e"],
    )
    assert (
        release.verify_release(store, "candidate")["principals"]["il_divino"]["adoptable"] is True
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)
    ok = run_checks(
        "contract-matrix",
        [
            ("stable rows adoptable", _stable_rows_adoptable),
            ("candidate blocked until migrated", _candidate_blocked_until_migrated),
        ],
    )
    if ok == 0 and args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(_matrix_rows(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    return ok


if __name__ == "__main__":
    raise SystemExit(main())
