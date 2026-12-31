#!/usr/bin/env python3
"""#152 — Lifecycle regression checks.

Exercises the adoption lifecycle in a throwaway store: adoption, suspension
after a contradictory finding, rollback restoring the prior release, ledger
integrity throughout, and rejection of rollback with no active adoption.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from typing import Any

from _common import adopt, expect_blocked, run_checks, seed_store


def _fresh_store() -> tuple[Path, Any]:
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="lifecycle-"))
    store = Store(tmp / "harness")
    seed_store(store)
    return tmp, store


def _suspend_then_rollback_preserves_history() -> None:
    from il_conduttore import release

    _, store = _fresh_store()
    adopt(store, "r2")
    assert release.current_deployment(store, "il_divino")["release_id"] == "r2"
    release.record_finding(
        store,
        "finding-1",
        discovered_by="reviewer",
        summary="r2 regression",
        status="contradicted",
        affects=["il_divino"],
        evidence_refs=["evid-f"],
    )
    release.suspend_adoption(
        store,
        "il_divino",
        reason="contradictory finding",
        trigger="contradictory_finding",
        approved_by="lead",
        evidence_refs=["evid-f"],
    )
    assert release.current_deployment(store, "il_divino")["status"] == "suspended"
    release.rollback_adoption(
        store,
        "il_divino",
        reason="restore prior release",
        trigger="contradictory_finding",
        approved_by="lead",
        evidence_refs=["evid-r"],
    )
    assert release.current_deployment(store, "il_divino")["release_id"] == "r1"
    assert store.verify_ledger("il_divino")
    # History preserved: the original adoption record still exists.
    assert len(store.list_records("il_divino", "adoptions")) >= 1


def _rollback_without_active_adoption_blocked() -> None:
    from il_conduttore import release

    _, store = _fresh_store()
    expect_blocked(
        lambda: release.rollback_adoption(
            store,
            "il_divino",
            reason="nothing active",
            trigger="manual",
            approved_by="lead",
            evidence_refs=["e"],
        ),
        "rollback without adoption",
    )


def _suspend_without_active_adoption_blocked() -> None:
    from il_conduttore import release

    _, store = _fresh_store()
    expect_blocked(
        lambda: release.suspend_adoption(
            store,
            "il_divino",
            reason="nothing active",
            trigger="manual",
            approved_by="lead",
            evidence_refs=["e"],
        ),
        "suspend without adoption",
    )


def main() -> int:
    return run_checks(
        "lifecycle-regression",
        [
            ("suspend then rollback preserves history", _suspend_then_rollback_preserves_history),
            ("rollback without adoption blocked", _rollback_without_active_adoption_blocked),
            ("suspend without adoption blocked", _suspend_without_active_adoption_blocked),
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
