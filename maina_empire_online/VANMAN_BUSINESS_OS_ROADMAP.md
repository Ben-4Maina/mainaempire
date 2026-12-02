# Vanman Business OS — Product and delivery roadmap

**Status: initial SaaS foundation proposed in this PR; not production-ready.**

Vanman Business OS is the B2B SaaS product for the Vanman group. It is intended to give Kenyan SMEs one workspace for customer relationships, finance records, orders, inventory, workforce tasks, workflow automation, communications and analytics.

## Product promise

One secure workspace for the daily operations of a business. Every subscribing organisation's data must remain isolated from every other organisation and from Vanman's internal group records.

## Product modules

| Module | Intended capabilities |
| --- | --- |
| CRM | Contacts, leads, customer history, sales pipeline and follow-up reminders |
| Finance | Quotations, invoices, payment records, expenses, statements and exports |
| Orders & delivery | Order intake, assignment, status tracking, delivery evidence and customer approvals |
| Inventory & suppliers | Products, stock movements, low-stock alerts, suppliers and purchase orders |
| Team & tasks | Staff accounts, roles, assignments, deadlines and activity |
| Automation | Trigger/action rules, reminders, approval gates, retries and execution history |
| Communication centre | Email integrations, message history, notifications, templates and opt-outs |
| Analytics | Sales, revenue, expenses, overdue invoices, stock and fulfilment reporting |

## Initial implementation in this PR

- Adds a separately accessed /business-os/ workspace.
- Adds self-service business registration and sign-in using existing secure password hashing.
- Adds workspace and membership tables.
- Adds tenant-scoped records for all eight modules.
- Adds an overview dashboard, module workspaces and a basic recorded-activity analytics view.
- Adds proposed Starter, Business, Professional and Enterprise subscription price presentation.
- Adds an optional read-only AI assistant endpoint using the already configured Gemini-compatible endpoint settings.
- Adds tests for registration, module record creation, automation disabled-by-default behaviour, tenant isolation, billing display and sign-out.

The initial module screens provide a general record-entry foundation. They are not yet full specialised CRM, accounting, inventory, communications or project-management products.

## Proposed launch pricing

These prices are product hypotheses for customer validation, not verified market rates and not live billing:

| Plan | Proposed price | Indicative user limit |
| --- | ---: | ---: |
| Starter | KSh 999/month | 2 |
| Business | KSh 2,499/month | 5 |
| Professional | KSh 4,999/month | 15 |
| Enterprise | Custom | Agreed |

The current code only displays these plans. It does not charge customers, activate paid subscriptions, process renewals or suspend accounts for non-payment. Do not advertise checkout as available until payment integration, webhook verification, idempotency, invoices and cancellation handling are implemented and tested.

## Customer journey target

1. Discover the product and compare plans.
2. Register a business workspace and verify the account email.
3. Configure business profile, currency, users and permissions.
4. Import existing customers and products.
5. Select a subscription and complete payment.
6. Use CRM, quotations, invoices, orders and the other modules.
7. Receive onboarding and support.
8. Review usage, billing and data export options.

Email verification, staff invitations, import tooling, support ticketing and paid checkout are future work unless separately implemented and verified.

## Security and data architecture requirements

- Every workspace-owned record must carry a workspace/tenant ID.
- Every query and mutation must scope records to the authenticated user's active membership.
- Enforce authorisation on the server; never rely on hidden UI elements.
- Use least-privilege membership roles and protect owner-only settings.
- Use CSRF protection, secure sessions, password hashing, rate limits and audit logs.
- Keep provider credentials in deployment secrets, never source control.
- Do not expose one tenant's records to another tenant, Vanman staff or AI prompts without explicit, authorised support access.
- Implement export, retention, deletion and backup/restore processes.
- Validate payment-provider callbacks server-side and make payment processing idempotent.
- Keep automation rules disabled until an execution engine, permissions, retry policy and audit trail are verified.

## AI assistant boundaries

The initial assistant is read-only and receives only workspace module counts, not full customer or financial records. It must not send communications, change records, mark invoices paid or execute automations. Expand data access only with tenant-scoped queries, permission checks, minimisation and user approval.

## Delivery phases

### Phase 1 — SaaS foundation
- Workspace registration and access.
- Tenant isolation.
- Membership and role management.
- Audit logging, account recovery and email verification.
- Subscription and usage data model.

### Phase 2 — Core business operations
- Full CRM contacts and lead pipeline.
- Quotations, invoices, receipts and payment ledger.
- Order management and service-delivery workflow.
- PDF generation, CSV import/export and customer portal.

### Phase 3 — Business management
- Inventory, suppliers, purchase orders and stock movements.
- Team invitations, roles, tasks and deadlines.
- Multi-branch support and reporting.

### Phase 4 — Automation and AI
- Safe trigger/action engine with disabled-by-default rules.
- Approval gates, retries, duplicate protection and execution logs.
- Gemini assistant with permission-aware retrieval and usage limits.

### Phase 5 — Commercial launch
- M-Pesa and other authorised payment integrations.
- Subscription checkout, renewals, cancellation and failed-payment handling.
- Customer support, onboarding, privacy controls and billing documents.
- Independent security review, load tests and backup restoration tests.
- Pilot with 5–10 real businesses before general availability.

### Phase 6 — Enterprise expansion
- Advanced workflow builder.
- API keys and documented APIs.
- WhatsApp integration through an approved provider.
- Enterprise SSO, audit exports, advanced permissions and custom integrations.

## Release gates

Do not call Business OS production-ready until:
- Tenant-isolation tests pass, including attempts to guess another tenant's IDs.
- All module workflows have CRUD, validation, pagination and audit coverage.
- Subscription billing and payment callbacks pass sandbox and production verification.
- Email verification, password reset and account deletion are implemented.
- Backup and restoration are demonstrated.
- Performance and security testing pass.
- A real pilot business completes onboarding and pays successfully.

## Current non-goals

This PR does not remove or replace the existing Vanman group control centre, Maina-AI customer service portal, Vanguard Logistics records, sales-intelligence tools or automatic service-delivery system. It does not activate payments, external email, WhatsApp, live workflow execution or automatic fulfilment for Business OS.

**Important:** This pull request is an initial working foundation and phased product scaffold. It must be reviewed, tested and deployed separately. A merged PR is not evidence that external integrations or production readiness have been achieved.
