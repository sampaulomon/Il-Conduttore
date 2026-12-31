# Isolated preview delivery

Preview builds run in a separate namespace, use seed data only, have no production credentials, and are reachable only via the staging identity. Provisioning blocked on H12 (deployment credentials) and H11 (provider). Config shape: `deploy/preview/preview.json`.
