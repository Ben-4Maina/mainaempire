# Vanman Business OS — 25-page client portal implementation plan

**Status:** Implementation specification (not an implementation or deployment claim)  
**Repository:** Ben-4Maina/mainaempire  
**Application entry point inspected:** maina_empire_online/vanman_v2/app.py  
**Product suite inspected:** maina_empire_online/vanman_v2/suite.py and entitlements.py

## 1. Objective

Deliver one authenticated, organisation-scoped Vanman customer workspace containing 25 logical client pages across business management, five products, and account management. The pages must share one navigation system, design system, authentication context, organisation/branch model, notifications, and permission enforcement.

This document is a build plan. It does not assert that all 25 pages currently exist, that every integration is live, or that deployment has occurred.

## 2. Current implementation notes and constraints

- The current Vanman V2 application is a Flask application with server-rendered templates and shared styling in the BASE template.
- The current application already contains a dark workspace theme and shared page/navigation patterns. Extend these rather than introducing a second frontend framework without a separate migration proposal.
- The current suite.py contains four product record modules: WorkflowGenius, CommercePilot, SupportBot, and ProfitPilot. CRM must be included as the fifth product workspace and integrated with the existing CRM routes/data model rather than silently treated as complete.
- entitlements.py already defines product route entitlement mapping and billing access-state helpers. Reuse and test the central entitlement policy; do not duplicate plan checks in templates.
- Preserve the recent navigation requirement: public navigation stays minimal; authenticated navigation is in the left sidebar.
- Keep the configured providers and infrastructure choices already established by the project. Do not introduce Stripe, Zoho, a second AI provider, or paid infrastructure as part of this work. Gemini remains the AI provider; Paystack remains the payment provider.
- Never place credentials, API keys, private customer data, or payment secrets in source control, HTML, or logs.

## 3. Page and route inventory

All routes below are proposed canonical authenticated routes. Existing route names should be inspected and reused where they already provide equivalent behaviour; avoid creating duplicate pages or breaking established URLs.

### A. Business management — 5 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 1 | Business Dashboard | /app/dashboard | Organisation KPIs, revenue/expense/profit summaries, sales trend, tasks, orders, alerts, recent activity, quick actions. |
| 2 | Company Profile | /app/business/profile | Legal/trading name, logo, industry, registration and contact details, website, business description, editable profile. |
| 3 | Branches & Locations | /app/business/branches | Branch directory, address/location, branch manager, status, branch-level metrics and scoped access. |
| 4 | Business Documents | /app/business/documents | Secure document list, categories, upload/download, metadata, access rules and audit history. |
| 5 | Business Settings | /app/business/settings | Currency, timezone, locale, tax configuration, organisation preferences and notification defaults. |

### B. Vanman CRM — 4 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 6 | Contacts | /app/crm/contacts | Searchable contacts, company association, tags, owner, consent/source, create/edit/archive. |
| 7 | Leads & Prospects | /app/crm/leads | Lead source, qualification, owner, value, next action, follow-up date and conversion. |
| 8 | Sales Pipeline | /app/crm/pipeline | Configurable stages, deal value, owner, probability, expected close, won/lost outcomes. |
| 9 | Customer Relationships | /app/crm/relationships | Customer 360 profile, interaction timeline, related deals/orders/tickets, relationship notes and health signals. |

### C. WorkflowGenius — 3 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 10 | Automation Dashboard | /app/workflows | Active/draft/paused workflows, execution counts, failures, last run and time-saved estimates. |
| 11 | Workflow Builder | /app/workflows/builder | Trigger, condition, action and approval configuration; validate, test, publish, pause and version. |
| 12 | Tasks & Approvals | /app/tasks | Assigned tasks, due dates, priority, approver queues, comments and completion history. |

### D. CommercePilot — 4 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 13 | Products & Services | /app/commerce/products | Product/service catalogue, SKU, category, price, description, status and images. |
| 14 | Inventory | /app/commerce/inventory | Stock on hand, movements, low-stock thresholds, supplier references and inventory valuation. |
| 15 | Orders & Transactions | /app/commerce/orders | Orders, line items, payment state, fulfilment state, refunds and transaction references. |
| 16 | Online Store Management | /app/commerce/store | Store identity, storefront settings, catalogue publishing, delivery options and order settings. |

### E. SupportBot — 3 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 17 | Support Dashboard | /app/support | Open/resolved tickets, response-time metrics, workload, customer satisfaction where measured. |
| 18 | Support Tickets | /app/support/tickets | Ticket queue, priority, assignment, status, messages, internal notes and resolution. |
| 19 | Knowledge Base | /app/support/knowledge | Searchable articles, categories, drafts, publication state and revision history. |

### F. ProfitPilot — 3 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 20 | Financial Dashboard | /app/finance | Revenue, expenses, gross/net result, cash-flow view, receivables and period comparisons. |
| 21 | Income & Expenses | /app/finance/transactions | Categorised income/expense records, recurring items, attachments and reconciliation state. |
| 22 | Financial Reports & Forecasts | /app/finance/reports | Profit-and-loss and cash-flow reports, assumptions-based forecasts and CSV/PDF exports. |

### G. Account management — 3 pages

| # | Page | Proposed route | Main content and actions |
|---|---|---|---|
| 23 | Subscription & Billing | /app/account/billing | Current plan, entitlements, usage, invoices, payment history, renewal and upgrade/downgrade. |
| 24 | Team & Permissions | /app/account/team | Invitations, members, roles, branch scope, product access, custom permissions and revocation. |
| 25 | API Keys & Integrations | /app/account/integrations | Create/revoke keys, webhook endpoints, integration health, API usage and developer documentation. |

## 4. Shared application shell and visual system

### Global layout

- Authenticated desktop: fixed/collapsible left sidebar, top utility bar, central page content.
- Public pages: no authenticated product sidebar; keep the public header concise.
- Mobile: sidebar becomes an accessible drawer; tables become responsive cards or horizontally scrollable regions.
- Top bar: organisation switcher, global search, notifications, help and user menu.
- Sidebar groups: Overview; Business; CRM; WorkflowGenius; CommercePilot; SupportBot; ProfitPilot; Reports (where authorised); Account.
- Current organisation and active branch must remain visible in the shell.
- Preserve the black/charcoal background, white primary text, muted secondary text, subtle borders, and restrained emerald/blue action accents. Use consistent spacing, typography, card radii, focus states and responsive breakpoints.

### Shared page anatomy

Every page should provide:
1. Breadcrumb and clear page title.
2. One-sentence explanation of the page's business purpose.
3. Primary action only where the user's role permits it.
4. KPI cards only when backed by real, correctly scoped records.
5. Search/filter/sort/pagination for record-heavy pages.
6. Useful empty states with a safe next action.
7. Loading, validation, permission-denied and recoverable-error states.
8. Accessible labels, keyboard focus and semantic headings.
9. Audit events for sensitive create/update/delete/export/access changes.
10. No fabricated metrics, sample customers, payment activity, testimonials or success states in production.

## 5. Role and permission model

Use server-side authorisation on every route and mutation. Hiding a button is not access control.

| Capability | Owner | Admin | Manager | Finance | Sales | Support | Member / custom |
|---|---:|---:|---:|---:|---:|---:|---:|
| View organisation dashboard | Yes | Yes | Scoped | Scoped | Scoped | Scoped | Configurable |
| Edit company settings | Yes | Yes | Limited | No | No | No | Configurable |
| Manage branches | Yes | Yes | Assigned | No | No | No | Configurable |
| Manage team and roles | Yes | Yes | No | No | No | No | No by default |
| CRM contacts/deals | Yes | Yes | Scoped | Read if granted | Yes | Read if granted | Configurable |
| Workflow create/publish | Yes | Yes | Yes if granted | No by default | No by default | No by default | Configurable |
| Commerce products/inventory/orders | Yes | Yes | Scoped | Financial view | Sales view | No by default | Configurable |
| Support tickets/knowledge | Yes | Yes | Scoped | No | Read if granted | Yes | Configurable |
| Finance records/reports | Yes | Yes | Read if granted | Yes | No by default | No | Configurable |
| Billing and payment methods | Yes | Limited | No | Read invoices if granted | No | No | No by default |
| API keys/integrations | Yes | Yes if granted | No by default | No | No | No | Explicit grant only |
| View audit logs | Yes | Yes | Scoped if granted | Finance events if granted | No by default | No by default | Explicit grant only |

Rules:
- Every business record must be scoped to the authenticated workspace/organisation and, where relevant, branch.
- A user may belong to multiple organisations, but switching organisation must change the server-side data scope.
- Roles are organisation-specific; never infer permissions from a user-supplied role field.
- Default-deny unknown roles and unknown permissions.
- The Owner cannot accidentally remove the final owner without a verified ownership-transfer flow.
- API keys inherit workspace scope and explicit scopes; keys must be revocable and hashed at rest.

## 6. Subscription and entitlement rules

- Keep plan definitions and product feature limits in one central catalogue.
- Resolve entitlements server-side for every page, API endpoint, export and background job.
- Starter, Growth, Scale and Enterprise can share page layouts, but unavailable capabilities must be visibly marked with a clear upgrade path.
- Never trust a client-side plan name, query parameter, hidden form field or cached UI state as proof of payment.
- Grant paid access only from verified Paystack server-side events and the authoritative subscription record.
- Handle duplicate/out-of-order webhook delivery idempotently; preserve event references and audit history.
- Define grace-period and past-due behaviour centrally; revoke access when the authoritative policy says it has expired.
- Do not expose or log Paystack secret keys, webhook signing secrets or full payment credentials.

## 7. Data and integration design

Reuse the current Supabase/Postgres and workspace-scoping approach. Before adding tables, inspect existing migrations and current models to avoid duplicate stores.

Suggested logical entities (map to existing schema where possible):
- organisations, organisation_memberships, branches, role_permissions
- business_profiles, business_documents
- crm_contacts, crm_leads, crm_deals, crm_interactions
- workflow_definitions, workflow_runs, workflow_steps, tasks, approvals
- commerce_products, inventory_movements, orders, order_items
- support_tickets, support_messages, knowledge_articles
- financial_transactions, financial_categories, financial_report_snapshots
- subscriptions, subscription_events, usage_counters
- api_keys, webhook_endpoints, integration_connections
- audit_events, notifications

Data rules:
- Use UUID identifiers, foreign keys, timestamps and explicit status enums/check constraints.
- Apply Supabase RLS and server-side workspace predicates; test both layers.
- Use decimal/numeric types for money, never binary floating-point for persisted monetary values.
- Store currency code with monetary values; default display can be KES without assuming every customer operates in KES.
- Store timestamps in UTC and display in the organisation's configured timezone.
- Record provenance for imported or AI-suggested data.
- Forecasts must be labelled as estimates and must never be mixed with actuals.
- Financial pages are management reporting, not a claim of certified accounting/tax compliance.

Integrations:
- Gemini: only where a product feature needs AI; AI outputs must be labelled, attributable and reviewable.
- Paystack: billing/payment state only from verified server-side callbacks and reconciliation.
- Brevo: transactional notifications only where configured and verified; respect consent and opt-out.
- Do not silently send bulk marketing email or access mailbox/calendar/call recordings without explicit, documented customer consent.

## 8. Delivery phases

### Phase 0 — Audit and route map
- Inventory all existing Flask routes, templates, blueprints, migrations, tests and sidebar links.
- Map existing features to the 25-page inventory.
- Mark each page as reuse, extend, create or defer.
- Confirm the actual five product keys and their current entitlements before coding.

### Phase 1 — Shared workspace foundation
- Standardise the authenticated shell, responsive sidebar, top bar, breadcrumbs and page components.
- Add shared permission decorators/helpers and organisation/branch context resolution.
- Add consistent empty/loading/error/forbidden states.
- Add route registration and navigation tests.

### Phase 2 — Business and account pages
- Implement pages 1–5 and 23–25.
- Verify organisation profile, team invitation, role assignment, billing display and integration key lifecycle.

### Phase 3 — Product workspaces
- Implement CRM pages 6–9.
- Implement WorkflowGenius pages 10–12.
- Implement CommercePilot pages 13–16.
- Implement SupportBot pages 17–19.
- Implement ProfitPilot pages 20–22.
- Reuse existing suite record infrastructure only where it is appropriate; do not present record-only prototypes as full workflow execution.

### Phase 4 — Data, entitlements and integrations
- Complete schema/RLS migrations.
- Wire real CRUD and derived metrics.
- Enforce subscription entitlements at the server boundary.
- Verify Paystack, Gemini and Brevo integration paths independently.
- Add audit events and operational error handling.

### Phase 5 — Verification and release
- Run unit, route, integration, RLS, accessibility, responsive and browser end-to-end tests.
- Deploy to a preview/staging environment first.
- Run authenticated customer tests with disposable test organisations and test data.
- Promote only after required checks pass and a production smoke test succeeds.

## 9. Acceptance test checklist

### Route and navigation coverage
- [ ] All 25 routes resolve for an authenticated authorised user.
- [ ] Public users cannot access authenticated routes.
- [ ] Public navigation does not expose the authenticated sidebar.
- [ ] Sidebar links point to the canonical route and active page state is correct.
- [ ] Unknown routes return a safe 404; forbidden routes return a safe 403 or redirect.

### Authentication, organisation and data isolation
- [ ] A user belonging to two organisations sees only the selected organisation's records.
- [ ] Changing organisation changes the server-side data scope.
- [ ] A user cannot read, update, delete, export or infer another organisation's records by changing an ID.
- [ ] Branch-scoped users cannot access unassigned branch records.
- [ ] RLS and application-level checks both reject cross-tenant access.

### Permissions
- [ ] Each role has the expected read/write permissions on every product.
- [ ] Direct POST/API requests are denied even when the UI action is hidden.
- [ ] Custom roles default to deny for unassigned permissions.
- [ ] The last Owner cannot be removed without ownership transfer.
- [ ] Revoked members and API keys lose access promptly.

### Subscription and payments
- [ ] Starter/Growth/Scale/Enterprise entitlements are tested from server-side plan records.
- [ ] Expired, unpaid or revoked subscriptions cannot use paid endpoints.
- [ ] Verified Paystack success activates the correct entitlement exactly once.
- [ ] Failed, pending, duplicate and out-of-order payment events do not grant access.
- [ ] Customer-visible invoices and payment history match authoritative records.

### Product correctness
- [ ] CRM contact, lead, deal and interaction CRUD persists and scopes correctly.
- [ ] Workflow definitions validate before publication; failed runs are visible and recoverable.
- [ ] Inventory movements produce correct SKU balances; invalid or negative stock is handled by an explicit policy.
- [ ] Order status and payment status remain distinct and consistent.
- [ ] Support ticket assignment, messages, resolution and knowledge article publication work.
- [ ] Finance totals reconcile to underlying transactions and forecast assumptions are visible.

### UX, security and reliability
- [ ] All 25 pages are usable on common mobile and desktop widths.
- [ ] Keyboard-only navigation and visible focus states work.
- [ ] Forms show server-side validation errors without losing safe user input.
- [ ] Empty states never fabricate customers, revenue, transactions or activity.
- [ ] Sensitive actions produce audit events.
- [ ] Secrets and personal data do not appear in browser source or logs.
- [ ] Exports enforce the same organisation, branch, role and entitlement rules as page views.
- [ ] No critical/high security or data-isolation test failures remain.

## 10. Definition of done

The client portal is complete only when all 25 pages are implemented against real data, every mutation is authorised server-side, tenant/branch isolation passes, subscription limits are enforced, the five product workspaces have their promised working capabilities, and the authenticated end-to-end journey passes in the deployed environment.

A page existing, a mock chart rendering, a merged PR, or a successful homepage health check is not by itself evidence of completion. Report completion by verified acceptance criteria, not by an estimated percentage.
