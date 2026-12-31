#!/usr/bin/env bash
# Immutable release deploy: only digest-pinned manifests/images, never tags.
# Usage: deploy.sh <manifest.json>  (dry-run unless --apply and DEPLOY_APPROVED=1)
set -euo pipefail
manifest="${1:?usage: deploy.sh <manifest.json> [--apply]}"
python3 "$(dirname "$0")/validate_templates.py" "$manifest"
python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); assert m.get("immutable") is True, "manifest not immutable"; assert m["image_digest"].startswith("sha256:"), "image must be digest-pinned"' "$manifest"
if [[ "${2:-}" != "--apply" || "${DEPLOY_APPROVED:-}" != "1" ]]; then
  echo "DRY RUN only: pass --apply with DEPLOY_APPROVED=1 (set after go/no-go approval) to deploy."
  exit 0
fi
echo "ERROR: no deployment target is provisioned in this repository; provisioning is blocked on H12/H20. See docs/operations/deployment.md"
exit 1
