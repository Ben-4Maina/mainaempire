# PR #82 — Admin monitoring, audit events and alerts

## Purpose
Define an admin-only operational view that shows useful activity without exposing customer secrets or tenant-private content to unauthorised staff.

## Implementation scope
- Add append-only audit events for authentication, permission changes, workspace membership, payment state, service status transitions, exports and admin actions.
- Capture actor ID, action, target type/ID, timestamp, request correlation ID and safe metadata.
- Never record passwords, API tokens, payment credentials or unnecessary message contents.
- Add dashboard filters by date, event type, actor and status.
- Add health summaries for database connectivity, worker heartbeat, provider configuration state and recent errors.
- Separate system health from business revenue metrics.
- Restrict access to designated administrators and audit access to the monitoring dashboard.

## Acceptance tests
Non-admin denied; tenant boundaries respected; secrets absent from audit payloads; ordinary application routes cannot edit audit rows; pagination and date filters work; health failures do not disclose secrets.

## Not included
No claim of continuous monitoring until production alert delivery and worker health checks are configured.