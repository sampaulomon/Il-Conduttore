# Environment secret management (#101)

Design (no secrets in this repo): one approved secret manager per environment,
short-lived scoped credentials, rotation ≤ 90 days, production and staging secrets
in separate scopes, no secrets in git, env files, logs, or manifests. Values are
referenced by name (e.g. `SECRET_PLACEHOLDER` in `.env.example`), never inlined.
Template: `deploy/secrets/secrets.example.json`. Blocked on H12/H13: the manager
and its permissions must be approved before any credential exists.
