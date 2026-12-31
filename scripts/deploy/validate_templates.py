#!/usr/bin/env python3
"""Validate deployment configs (serving template, capacity, observability, release manifests).

Usage: python3 scripts/deploy/validate_templates.py [path ...]
Defaults to the shipped examples under deploy/. Exits non-zero on any failure.
"""

from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from il_conduttore import deployment  # noqa: E402

def main(argv):
    paths = [Path(p) for p in argv[1:]] or [
        Path("deploy/serving-template.example.json"),
        Path("deploy/capacity.json"),
        Path("deploy/observability.json"),
        Path("deploy/releases/release-manifest.example.json"),
    ]
    errors = []
    for p in paths:
        try:
            data = json.loads(p.read_text())
            if "sampling" in data:
                deployment.validate_serving_template(data)
            elif "max_concurrent_requests" in data:
                deployment.CapacityLimits.from_dict(data)
            elif "metrics" in data:
                deployment.validate_observability_config(data)
            elif "release_id" in data:
                deployment.validate_release_manifest(data)
            else:
                errors.append(f"{p}: unrecognised config shape")
            print(f"OK {p}")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            errors.append(f"{p}: {exc}")
            print(f"FAIL {p}: {exc}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
