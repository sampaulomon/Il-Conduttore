#!/usr/bin/env bash
# Rollback to a previous approved release: restores manifest/image/config digests only; never retrains.
# Usage: rollback.sh <current-manifest.json> <previous-manifest.json> [--apply]
set -euo pipefail
cur="${1:?current manifest}"; prev="${2:?previous manifest}"
python3 "$(dirname "$0")/validate_templates.py" "$cur" "$prev"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["release_id"] != json.load(open(sys.argv[2]))["release_id"], "rollback target must differ from current release"' "$cur" "$prev"
if [[ "${3:-}" != "--apply" ]]; then echo "DRY RUN: would restore $prev (no retraining, no rebuild)."; exit 0; fi
echo "ERROR: no deployment target is provisioned in this repository; rollback execution is blocked on H12/H20. Plan only."
exit 1
