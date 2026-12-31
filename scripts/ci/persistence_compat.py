#!/usr/bin/env python3
"""#153 — Persistence compatibility checks.

Writes a store, reopens it from disk, and confirms records, blobs and the
ledger survive; then exercises a breaking schema change: adoption is blocked
until an approved migration is recorded, after which it is allowed and the
pre-existing state is retained.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import adopt, run_checks, seed_store


def _breaking_change_requires_migration() -> None:
    from il_conduttore import release
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="persistence-"))
    store = Store(tmp / "harness")
    seed_store(store)
    release.build_release(
        store,
        "r3",
        harness="2.0.0",
        schemas={"design_sample": "2.0.0"},
        adapters={"collect": "1.0.0"},
        supersedes="r2",
        conditions={"platform": "darwin-arm64"},
    )
    assert release.verify_release(store, "r3")["principals"]["il_divino"]["adoptable"] is False
    release.record_migration(
        store,
        "mig-harness",
        from_release="r2",
        to_release="r3",
        component="harness",
        steps=["reinstall harness"],
        approved_by="lead",
        evidence_refs=["evid-mig"],
    )
    release.record_migration(
        store,
        "mig-schema",
        from_release="r2",
        to_release="r3",
        component="schemas.design_sample",
        steps=["convert sample records"],
        approved_by="lead",
        evidence_refs=["evid-mig"],
    )
    assert release.verify_release(store, "r3")["principals"]["il_divino"]["adoptable"] is True
    adoption = adopt(store, "r3", rollback_to="r2")
    assert adoption["release_id"] == "r3"


def _state_survives_reopen() -> None:
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="persistence-"))
    store = Store(tmp / "harness")
    seed_store(store)
    adoption = adopt(store, "r2")
    blob_digest = store.put_blob("il_divino", b"state-payload")
    reopened = Store(tmp / "harness")
    assert reopened.get_record("il_divino", "adoptions", adoption["adoption_id"]) == adoption
    assert reopened.get_blob("il_divino", blob_digest) == b"state-payload"
    assert reopened.verify_ledger("il_divino")


def main() -> int:
    return run_checks(
        "persistence-compat",
        [
            ("breaking change requires migration", _breaking_change_requires_migration),
            ("state survives reopen", _state_survives_reopen),
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
