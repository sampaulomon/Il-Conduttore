#!/usr/bin/env python3
"""#150 — Manifest compatibility checks.

Validates every ``principals/*/manifest.json`` against the supported schema
(``schema_version == 1``) and version rules, and — when ``--base-ref`` is
given — rejects unsupported schema bumps, version downgrades and capability
removals relative to that git revision.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

SUPPORTED_SCHEMA_VERSIONS = (1,)


def validate_manifest(data: Any) -> list[str]:
    """Return a list of compatibility errors for one parsed manifest."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest is not a JSON object"]
    if data.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
        errors.append(f"unsupported schema_version: {data.get('schema_version')!r}")
    identity = data.get("identity") or {}
    if not isinstance(identity, dict) or not identity.get("id"):
        errors.append("manifest identity.id is required")
    try:
        from il_conduttore.release import parse_version

        parse_version(identity.get("version"))
    except Exception as exc:  # noqa: BLE001 - any parse failure means invalid version
        errors.append(f"manifest identity.version is not a valid version: {exc}")
    compat = data.get("harness_compatibility") or {}
    if not isinstance(compat, dict) or not compat.get("contract_versions"):
        errors.append("harness_compatibility.contract_versions is required")
    caps = data.get("capabilities") or []
    if not isinstance(caps, list) or not caps:
        errors.append("manifest capabilities must be a non-empty list")
    else:
        ids = [c.get("id") for c in caps if isinstance(c, dict)]
        if len(ids) != len(set(ids)):
            errors.append("duplicate capability ids in manifest")
        if any(not i for i in ids):
            errors.append("capability entries require an id")
    for ext in data.get("extensions") or []:
        if isinstance(ext, dict) and "version" in ext:
            try:
                from il_conduttore.release import parse_version

                parse_version(ext["version"])
            except Exception as exc:  # noqa: BLE001 - any parse failure means invalid version
                errors.append(f"extension {ext.get('id')!r} has invalid version: {exc}")
    return errors


def _version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in str(value).split("."))


def check_manifest_pair(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Compatibility errors when ``new`` replaces ``old`` (schema/versions)."""
    errors = validate_manifest(new)
    if new.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
        return errors
    if old.get("schema_version") != new.get("schema_version"):
        errors.append(
            f"schema_version changed {old.get('schema_version')!r} -> "
            f"{new.get('schema_version')!r} (unsupported)"
        )
    old_id = (old.get("identity") or {}).get("version", "")
    new_id = (new.get("identity") or {}).get("version", "")
    try:
        if _version_tuple(new_id) < _version_tuple(old_id):
            errors.append(f"identity version downgrade: {old_id} -> {new_id}")
    except ValueError:
        pass
    old_caps = {c.get("id") for c in old.get("capabilities") or [] if isinstance(c, dict)}
    new_caps = {c.get("id") for c in new.get("capabilities") or [] if isinstance(c, dict)}
    for removed in sorted(old_caps - new_caps):
        errors.append(f"capability removed: {removed}")
    return errors


def _manifests_at(ref: str, root: Path) -> dict[str, dict[str, Any]]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "-r", "--name-only", ref, "principals"],
        capture_output=True,
        text=True,
        check=True,
    )
    result: dict[str, dict[str, Any]] = {}
    for path in out.stdout.splitlines():
        if path.endswith("manifest.json"):
            blob = subprocess.run(
                ["git", "-C", str(root), "show", f"{ref}:{path}"],
                capture_output=True,
                text=True,
                check=True,
            )
            result[path] = json.loads(blob.stdout)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--base-ref", default=None, help="git ref to diff manifests against")
    args = parser.parse_args(argv)
    manifests = sorted(args.root.glob("principals/*/manifest.json"))
    if not manifests:
        print("manifest-compat: no manifests found")
        return 1
    failures: list[str] = []
    for path in manifests:
        data = json.loads(path.read_text(encoding="utf-8"))
        for error in validate_manifest(data):
            failures.append(f"{path}: {error}")
    if args.base_ref:
        for path, old in _manifests_at(args.base_ref, args.root).items():
            current_path = args.root / path
            if current_path.exists():
                new = json.loads(current_path.read_text(encoding="utf-8"))
                for error in check_manifest_pair(old, new):
                    failures.append(f"{path} vs {args.base_ref}: {error}")
    if failures:
        print("manifest-compat: FAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(f"manifest-compat: {len(manifests)} manifest(s) OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
