# Vanman database backup and restore acceptance

This procedure is manual because the Render database is private and a restore can overwrite data. Never experiment on the live production database.

## 1. Confirm backup protection in Render
1. Sign in to Render and select the PostgreSQL database attached to Vanman.
2. Confirm it is the production database used by the deployed web service.
3. Review the database plan's backup/PITR features, retention window and charges. Do not assume a backup exists merely because PostgreSQL is reachable.
4. Record the latest available backup timestamp. Never paste database URLs or credentials into GitHub, chat or screenshots.

## 2. Prepare a safe restore target
1. Create or identify a separate temporary PostgreSQL database in a protected environment. It must not be production.
2. Restrict access to the owner/operator only.
3. Use Render's documented restore or export/restore process for the selected plan. If using pg_dump/pg_restore, keep connection details in a local secret manager or protected environment; never put passwords in shell history or command-line arguments.
4. Restore the backup into the temporary database only.

## 3. Verify restored data
Check the temporary database for expected tables, including customer_account, service_request, service_quote, user, sales_prospect and payment-related tables; plausible row counts; representative request/status history; and successful database connectivity.
Do not export or share personal customer rows. Record only table names, counts, timestamps and pass/fail outcomes.

## 4. Record recovery evidence
Record the backup timestamp and method, restore start/end time, temporary target identifier (not its connection string), table-presence and row-count checks, errors, operator and review date. A backup is not accepted until a restore has been completed and checked.

## 5. Clean up safely
After recording evidence, securely delete the temporary restored database when no longer required. Confirm production still points to the original database. Never change production DATABASE_URL during this test.

## Acceptance result
- [ ] Latest production backup exists and retention is understood.
- [ ] Restore to a separate non-production database completed.
- [ ] Required tables and expected data were verified.
- [ ] Production database was not modified by the restore test.
- [ ] Recovery evidence was recorded without secrets or personal data.

This is a runbook, not proof that a backup or restore has already been performed. Render plan capabilities and pricing can change; confirm them in the live dashboard.