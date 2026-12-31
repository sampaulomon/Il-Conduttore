# Runbook: backup restoration (INT-614, #128)

Status: runbook ready; exercise blocked on **H21** (Operations
owner: named responders/escalation). Do not restore over live data
without H21 authorisation.

## Steps

1. Choose a restore point; record backup id, timestamp and checksum.
2. Restore into an isolated environment, never production.
3. Verify integrity: checksums of restored artifacts match the
   backup manifest; metadata counts match (records per principal).
4. Smoke-check: read back a sample of restored records and confirm
   tenant isolation (no cross-principal reads).
5. Record restore duration (RTO observed) and any missing artifacts.
6. Destroy the isolated restore when verification completes, per
   the approved retention handling.

## Pass criteria

Stored metadata and artifacts restored successfully: manifest
checksums pass, record counts match, isolation holds. Record
evidence on #128 after the H21-authorised exercise.
