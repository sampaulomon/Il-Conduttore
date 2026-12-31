# Deployment readiness audit (#24)

Date: 2027-01-01. Method: read `pyproject.toml`, `src/il_conduttore/`, `docs/`, and the
programme issues; checked for packaging, configuration, and infrastructure artefacts.
No deployment was performed.

## Findings

| Area | State | Gap / action |
|---|---|---|
| Packaging | `hatchling` wheel (`src/il_conduttore`), `uv run pytest -q` / `ruff` defined in `AGENTS.md` | No container image, lockfile, or versioned release artefact. → `deploy/staging/Dockerfile.template`, `deploy/releases/` (#104) |
| Configuration | No environment config, capacity, or serving-template files existed | → `deploy/capacity.json` (#83), `deploy/serving-template.example.json` (#81), `deploy/observability.json` (#102), validated by `src/il_conduttore/deployment.py` |
| Infrastructure | No staging/preview/production definitions, storage, workers, domain/TLS, secrets, backup | Templates/specs in `deploy/{staging,preview,domain-tls,secrets,storage,workers,backup}/`; provisioning blocked on H11/H12/H16 (see per-issue Blockers) |
| Failure handling | No inference failure policy | → `deployment.handle_inference_failure` / `CircuitBreaker` (#84) |
| Release / rollback | `release.py` manages harness releases, but no deploy/rollback automation | → `scripts/deploy/{deploy,rollback}.sh` + `plan_deployment` / `plan_rollback` (#104/#105) |

## What is genuinely done in-repo

#24 (this audit), #81 serving-template validator, #83 capacity enforcement, #84 failure
handling, #102 observability config, #104/#105 immutable release + rollback planning.

## Blocked (need a human / real infrastructure)

#76, #77, #79, #80, #82, #95, #96, #97, #98, #99, #100, #101, #103, #106, #146 — each
carries a `## Blocker` on the issue naming the exact prerequisite (H03/H09/H11/H12/H13/
H16/H20/H21/H22, or provider/budget approval). Templates shipped here do not provision
anything and must not be mistaken for a live deployment.
