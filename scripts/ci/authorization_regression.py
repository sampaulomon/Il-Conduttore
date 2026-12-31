#!/usr/bin/env python3
"""#151 — Authorization regression checks.

Probes the release/adoption authorization boundary in a throwaway store:
adoption without a verification, with a verification for another release,
after authorization withdrawal, and with a blank approver must all be
rejected; a verified, approved adoption must succeed.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from typing import Any

from _common import adopt, expect_blocked, run_checks, seed_store


def _scenario() -> tuple[Any, Any]:
    from il_conduttore.core import Store

    tmp = tempfile.mkdtemp(prefix="authz-")
    store = Store(Path(tmp) / "harness")
    seed_store(store)
    return tmp, store


def _unknown_verification_blocked() -> None:
    from il_conduttore import release

    _, store = _scenario()
    expect_blocked(
        lambda: release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id="missing",
            approved_by="lead",
            evidence_refs=["e"],
            deployment_id="d1",
            monitoring={},
            rollback_to="r1",
        ),
        "unknown verification",
    )


def _mismatched_verification_blocked() -> None:
    from il_conduttore import release

    _, store = _scenario()
    verification = release.record_verification(store, "r1", verifier="ci-bot")
    expect_blocked(
        lambda: release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id=verification["verification_id"],
            approved_by="lead",
            evidence_refs=["e"],
            deployment_id="d1",
            monitoring={},
            rollback_to="r1",
        ),
        "verification for another release",
    )


def _withdrawn_authorization_blocked() -> None:
    from il_conduttore import release

    _, store = _scenario()
    release.withdraw_authorization(
        store, "il_divino", withdrawn_by="owner", reason="revoked", evidence_refs=["e"]
    )
    verification = release.record_verification(store, "r2", verifier="ci-bot")
    expect_blocked(
        lambda: release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id=verification["verification_id"],
            approved_by="lead",
            evidence_refs=["e"],
            deployment_id="d1",
            monitoring={},
            rollback_to="r1",
        ),
        "withdrawn authorization",
    )


def _blank_approver_blocked() -> None:
    from il_conduttore import release

    _, store = _scenario()
    verification = release.record_verification(store, "r2", verifier="ci-bot")
    expect_blocked(
        lambda: release.adopt_release(
            store,
            "il_divino",
            "r2",
            verification_id=verification["verification_id"],
            approved_by="  ",
            evidence_refs=["e"],
            deployment_id="d1",
            monitoring={},
            rollback_to="r1",
        ),
        "blank approver",
    )


def _valid_adoption_succeeds() -> None:
    from il_conduttore import release

    _, store = _scenario()
    adoption = adopt(store, "r2")
    assert adoption["release_id"] == "r2"
    assert release.current_deployment(store, "il_divino")["release_id"] == "r2"


def main() -> int:
    return run_checks(
        "authorization-regression",
        [
            ("unknown verification blocked", _unknown_verification_blocked),
            ("mismatched verification blocked", _mismatched_verification_blocked),
            ("withdrawn authorization blocked", _withdrawn_authorization_blocked),
            ("blank approver blocked", _blank_approver_blocked),
            ("valid adoption succeeds", _valid_adoption_succeeds),
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
