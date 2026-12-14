# Five product dashboards — acceptance contract

Each product must open a dedicated dashboard with product-specific actions, workspace-scoped records, recent activity, clear empty states and relevant links.

## 1. CRM
- Contacts and companies; lead/deal pipeline; follow-ups; owner assignment; activity history.
- Validate required fields and prevent duplicate or malformed records where applicable.
- Customer/member permissions must be enforced for read and write operations.

## 2. Business Operations
- Tasks, projects, workflow definitions, approvals and operational status.
- Destructive or externally consequential actions require confirmation and appropriate permission.
- Automation previews and manual runs must distinguish simulated from executed actions.

## 3. Desk & Cloud
- Support tickets, categories, priorities, ownership, comments and status history.
- File access must be private to the workspace and enforce upload limits/type validation.
- Customer-facing ticket updates must not expose internal-only notes.

## 4. Analytics
- Reports derive from verified workspace records and display reporting period, currency and data freshness.
- Empty data produces an honest empty state; forecasts label assumptions and are not presented as actual results.
- Export permissions and row-level workspace scoping are enforced.

## 5. Connect & Developer
- Integrations, API documentation, scoped API credentials, webhook configuration and delivery logs.
- Secrets are shown only at creation where appropriate, stored securely and never logged.
- Webhook signatures, replay protection, rate limits and credential revocation are tested.

## Shared acceptance tests
- Each dashboard has create/read/update/archive flows appropriate to its records.
- Authenticated tests use separate disposable workspaces for Customer A and Customer B.
- Viewers cannot perform write actions; unauthorized direct API calls are rejected.
- Product entitlements are checked server-side.
- Audit events are emitted for security-sensitive changes.
- Tests do not call live external services or create real payments.

## Out of scope
A catalogue card or generic dashboard shell alone does not count as a complete product workflow.