#!/usr/bin/env python3
"""#154 — Context integrity checks.

"Compression" here means the canonical-JSON round-trip the harness uses for
digests and on-disk storage.  A record carrying active restrictions,
permissions and conditions must survive that round-trip byte-for-byte in
digest terms, and re-loading it from the store must preserve them.  A
descriptor missing restrictions must be rejected.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import run_checks

DESCRIPTOR = {
    "source_type": "web",
    "identity": "example-source",
    "revision": "rev-1",
    "date": "2027-01-01",
    "permissions": ["read"],
    "restrictions": ["no-redistribution", "attribution-required"],
    "reference": "https://example.invalid/source",
}


class _WebAdapter:
    """Minimal AcquisitionAdapter-shaped normalizer for the round-trip probe."""

    source_type = "web"
    type_fields: tuple[str, ...] = ()

    def normalize(self, descriptor: dict) -> dict:
        if descriptor.get("source_type") != self.source_type:
            raise ValueError("source_type must be 'web'")
        if "restrictions" not in descriptor:
            raise ValueError("source restrictions are required")
        return {
            "source_type": descriptor["source_type"],
            "identity": descriptor["identity"],
            "revision": descriptor["revision"],
            "date": descriptor["date"],
            "permissions": list(descriptor["permissions"]),
            "restrictions": list(descriptor["restrictions"]),
            "reference": descriptor.get("reference", ""),
        }


def _restrictions_survive_canonical_round_trip() -> None:
    from il_conduttore.core import canonical_json, digest_object

    normalized = _WebAdapter().normalize(DESCRIPTOR)
    restored = _WebAdapter().normalize(json.loads(canonical_json(normalized)))
    assert restored == normalized
    assert digest_object(restored) == digest_object(normalized)
    assert restored["restrictions"] == ["no-redistribution", "attribution-required"]
    assert restored["permissions"] == ["read"]


def _missing_restrictions_rejected() -> None:
    descriptor = {k: v for k, v in DESCRIPTOR.items() if k != "restrictions"}
    try:
        _WebAdapter().normalize(descriptor)
    except ValueError:
        return
    raise AssertionError("descriptor without restrictions was accepted")


def _stored_record_round_trip() -> None:
    from il_conduttore.core import Store

    tmp = Path(tempfile.mkdtemp(prefix="context-"))
    store = Store(tmp / "harness")
    record = store.put_record(
        "il_divino",
        "contexts",
        "ctx-1",
        {"restrictions": ["no-redistribution"], "permissions": ["read"], "state": "active"},
    )
    reopened = Store(tmp / "harness")
    loaded = reopened.get_record("il_divino", "contexts", "ctx-1")
    assert loaded == record
    assert loaded["restrictions"] == ["no-redistribution"]


def main() -> int:
    return run_checks(
        "context-integrity",
        [
            (
                "restrictions survive canonical round-trip",
                _restrictions_survive_canonical_round_trip,
            ),
            ("missing restrictions rejected", _missing_restrictions_rejected),
            ("stored record round-trip preserves restrictions", _stored_record_round_trip),
        ],
    )


if __name__ == "__main__":
    raise SystemExit(main())
