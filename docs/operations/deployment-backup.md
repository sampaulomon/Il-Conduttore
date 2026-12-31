# Backup and restore procedure (#103)

Backup: daily, encrypted, off-host copies of durable task/artifact stores
(`deploy/storage/storage.json`), 30-day retention. Restore (drill, then incident):

1. Freeze deploys; record current release manifest digest.
2. Restore the latest verified backup into an isolated staging namespace.
3. Restore the previous approved release via `scripts/deploy/rollback.sh` (digest-pinned;
   no retraining, no rebuild).
4. Smoke-check, verify data integrity counts, then promote.

Evidence: a restore drill with timestamps and checksums is required before #103 can
close; none has run (blocked on H21 incident procedures and H12 credentials).
