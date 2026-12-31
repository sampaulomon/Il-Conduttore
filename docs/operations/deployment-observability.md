# Deployment observability (#102)

Config: `deploy/observability.json`, validated by `deployment.validate_observability_config`.
Covers task failures, latency, cost, and security events; JSON logs with
`include_secrets: false`; alert on error-rate and p95 latency; 30-day retention.
Collector/alert wiring to a live backend is part of the blocked staging/provisioning work.
