"""Shared helpers for scripts/ci check scripts.

Each check script is self-contained and runnable as
``uv run python scripts/ci/<name>.py`` (or plain ``python``).  The helpers
here keep the import path, the release-scenario seed, and the
pass/fail reporting identical across checks.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def load_module(name: str) -> Any:
    """Import a sibling script module by stem (used by tests)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        f"ci_{name}", Path(__file__).with_name(f"{name}.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_checks(title: str, checks: list[tuple[str, Callable[[], None]]]) -> int:
    """Run ``(label, callable)`` checks; print results; return 0/1."""
    failures: list[str] = []
    for label, check in checks:
        try:
            check()
        except Exception as exc:  # noqa: BLE001 - report, do not crash the gate
            failures.append(f"{label}: {exc}")
            print(f"FAIL {label}: {exc}")
        else:
            print(f"PASS {label}")
    if failures:
        print(f"{title}: {len(failures)} of {len(checks)} checks failed")
        return 1
    print(f"{title}: all {len(checks)} checks passed")
    return 0


def expect_blocked(fn: Callable[[], Any], label: str) -> Exception:
    """Assert ``fn`` raises (any exception); return it. Used for bypass probes."""
    try:
        result = fn()
    except Exception as exc:  # noqa: BLE001 - any failure counts as a blocked probe
        return exc
    raise AssertionError(f"{label}: expected failure, got {result!r}")


def seed_store(store: Any) -> None:
    """Register one principal and publish compatible releases r1 and r2."""
    from il_conduttore import release

    components = {
        "harness": "1.0.0",
        "schemas": {"design_sample": "1.0.0"},
        "adapters": {"collect": "1.0.0"},
    }
    release.register_principal(
        store,
        "il_divino",
        version="1.0.0",
        components=components,
        environment={"platform": "darwin-arm64"},
    )
    band = {"platform": "darwin-arm64"}
    release.build_release(
        store,
        "r1",
        harness="1.0.0",
        schemas={"design_sample": "1.0.0"},
        adapters={"collect": "1.0.0"},
        conditions=band,
    )
    release.build_release(
        store,
        "r2",
        harness="1.0.0",
        schemas={"design_sample": "1.0.0"},
        adapters={"collect": "1.0.0"},
        supersedes="r1",
        conditions=band,
    )


def adopt(store: Any, release_id: str, *, rollback_to: str | None = "r1") -> dict[str, Any]:
    """Verify and adopt ``release_id`` for il_divino; return the adoption."""
    from il_conduttore import release

    verification = release.record_verification(
        store, release_id, verifier="ci-bot", evidence_refs=["evid-ci"]
    )
    return release.adopt_release(
        store,
        "il_divino",
        release_id,
        verification_id=verification["verification_id"],
        approved_by="ci-lead",
        evidence_refs=["evid-adopt"],
        deployment_id=f"deploy-{release_id}",
        monitoring={"metric": "latency"},
        rollback_to=rollback_to,
    )
