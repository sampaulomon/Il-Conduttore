# Controlled production rollout checklist (#146)

Go/no-go requires **all** of: H20 go decision, H12 deployment credentials, an approved
release manifest (`deploy/releases/`), passing serving-template check (#81), capacity
ceilings (#83), failure handling (#84), observability (#102), and a completed backup/
restore drill (#103). Steps: validate manifest → dry-run `deploy.sh` → `--apply` →
smoke checks → staged traffic → monitor error rate / p95 latency / cost → rollback
(`rollback.sh`) if thresholds breach. No step is executed from this repository until
those approvals exist; #146 stays Blocked.
