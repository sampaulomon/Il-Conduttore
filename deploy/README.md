# deploy/

Machine-checked configs and templates for the deployment programme. Validate with `python3 scripts/deploy/validate_templates.py`. Human/infra-gated items (provider selection, credentials, domain, budgets) are templates only — see `docs/operations/deployment.md` and the Blockers on their issues.

- `capacity.json` — #83 capacity ceilings (provisional defaults)
- `serving-template.example.json` — #81 serving-template example
- `observability.json` — #102 observability config
- `releases/` — #104/#105 immutable release manifest example
- `staging/`, `preview/`, `domain-tls/`, `secrets/`, `storage/`, `workers/`, `backup/`, `providers/` — specifications/templates for blocked items
