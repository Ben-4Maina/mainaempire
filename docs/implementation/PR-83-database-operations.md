# PR #83 — Database migrations, backups and recovery

## Purpose
Establish a safe schema-change and recovery approach for the existing Render PostgreSQL database.

## Migration requirements
- Introduce a versioned migration tool and checked-in migration history.
- Generate and review migrations for every existing Business OS table and future schema change.
- Never assume db.create_all() alters existing production tables.
- Use expand / migrate / contract for potentially destructive changes.
- Keep data-preserving defaults and backfill in bounded batches.
- Take a verified backup before production migration.
- Run migrations against a disposable PostgreSQL database in CI.
- Fail deployment safely if a required migration has not been applied.

## Backup and recovery requirements
- Configure scheduled encrypted backups with retention.
- Restrict backup access to authorised operators.
- Document recovery point and recovery time objectives.
- Perform a restore drill into an isolated database.
- Record backup and restore outcomes without exposing connection strings.

## Acceptance tests
Upgrade from the current schema; migration rollback where supported; repeat migration idempotency; restore from backup; production URL rejected by destructive tests.

## External dependency
Render database backup features and credentials must be configured by the account owner. This document does not claim a production backup or restore has occurred.