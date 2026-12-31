#!/usr/bin/env python3
"""#158 — Immutable release manifest validation.

Validates release manifests (JSON, as published by ``release.build_release``):
required fields, ``schema_version == "1.0"``, a recomputed
``components_digest`` matching the manifest, parseable component versions,
and ``supersedes`` referring to a release present in the set.  Missing or
inconsistent artifact identities are rejected.  Use ``--dir`` to validate a
directory of ``*.json`` manifests, or ``--input`` for one file.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

EXPECTED_SCHEMA_VERSION = "1.0"


def validate_release_manifest(data: Any, known_ids: set[str] | None = None) -> list[str]:
    """Return validation errors for one release manifest."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest is not a JSON object"]
    if data.get("schema_version") != EXPECTED_SCHEMA_VERSION:
        errors.append(f"unsupported schema_version: {data.get('schema_version')!r}")
    if not data.get("release_id"):
        errors.append("release_id is required")
    components = data.get("components")
    if not isinstance(components, dict) or not components:
        errors.append("components must be a non-empty object")
    else:
        from il_conduttore.core import digest_object
        from il_conduttore.release import validate_components

        try:
            validate_components(components, require_harness=True)
        except Exception as exc:  # noqa: BLE001 - any failure means invalid components
            errors.append(f"invalid components: {exc}")
        if data.get("components_digest") != digest_object(components):
            errors.append("components_digest does not match components (inconsistent identity)")
    supersedes = data.get("supersedes")
    if supersedes is not None:
        if known_ids is not None and supersedes not in known_ids:
            errors.append(f"supersedes unknown release: {supersedes!r}")
        if supersedes == data.get("release_id"):
            errors.append("release cannot supersede itself")
    return errors


def validate_set(manifests: list[dict[str, Any]]) -> list[str]:
    """Validate a set of manifests together (duplicate ids rejected)."""
    errors: list[str] = []
    ids = [m.get("release_id") for m in manifests if isinstance(m, dict)]
    for rid in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"duplicate release_id: {rid}")
    known = {i for i in ids if i}
    for manifest in manifests:
        for error in validate_release_manifest(manifest, known_ids=known):
            errors.append(f"{manifest.get('release_id', '<missing>')}: {error}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--dir", type=Path, default=None)
    parser.add_argument("--input", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    manifests: list[dict[str, Any]] = []
    sources = list(args.input)
    if args.dir:
        sources.extend(sorted(args.dir.glob("*.json")))
    if not sources:
        print("release-manifest-validate: no input manifests given (--input/--dir)")
        return 2
    for source in sources:
        manifests.append(json.loads(source.read_text(encoding="utf-8")))
    errors = validate_set(manifests)
    if errors:
        print("release-manifest-validate: FAIL")
        for error in errors:
            print(f"  {error}")
        return 1
    print(f"release-manifest-validate: {len(manifests)} manifest(s) OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
