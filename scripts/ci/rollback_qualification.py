#!/usr/bin/env python3
"""#160 — Rollback qualification.

Proves, in a throwaway store, that the prior approved release can be
restored: adopt r2 over r1, roll back, and verify the current deployment is
r1, the ledger still verifies, and the adoption history is preserved.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import adopt, run_checks, seed_store


def _prior_release_restored() -> None:
    from il_conduttore import release
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="rollback-"))
    store = Store(tmp / "harness")
    seed_store(store)
    adopt(store, "r2")
    assert release.current_deployment(store, "il_divino")["release_id"] == "r2"
    release.rollback_adoption(
        store,
        "il_divino",
        reason="qualification probe",
        trigger="manual",
        approved_by="lead",
        evidence_refs=["evid-rb"],
    )
    assert release.current_deployment(store, "il_divino")["release_id"] == "r1"
    assert store.verify_ledger("il_divino")
    assert len(store.list_records("il_divino", "adoptions")) >= 1


def _rollback_without_adoption_blocked() -> None:
    from il_conduttore import release
    from il_conduttore.core import HarnessError, Store

    tmp = Path(tempfile.mkdtemp(prefix="rollback-"))
    store = Store(tmp / "harness")
    seed_store(store)
    try:
        release.rollback_adoption(
            store,
            "il_divino",
            reason="nothing to restore",
            trigger="manual",
            approved_by="lead",
            evidence_refs=["e"],
        )
    except HarnessError:
        return
    raise AssertionError("rollback without an adoption was accepted")


def main() -> int:
    return run_checks(
        "rollback-qualification",
        [
            ("prior approved release restored", _prior_release_restored),
            ("rollback without adoption blocked", _rollback_without_adoption_blocked),
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
