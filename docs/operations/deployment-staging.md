# Staging infrastructure (#95) and isolation validation (#106)

Definition: `deploy/staging/staging.json` + `Dockerfile.template` + `.env.example`.
Staging must be reproducible from the repo, use seed data only, and hold **no**
production credentials or data. #106 validation (run by an operator once provisioned):

1. Confirm staging namespace/network has no route to production data stores.
2. Confirm staging secrets differ from production and none are committed (scan repo).
3. Confirm staging uses seed data only; delete any production-like fixture.
4. Confirm staging endpoint rejects production credentials.

Provisioning itself is blocked on H12 (deployment credentials) and H11 (provider).
Until then this is a definition only — not a live staging environment.
