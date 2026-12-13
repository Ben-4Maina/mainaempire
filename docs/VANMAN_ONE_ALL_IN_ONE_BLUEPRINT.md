# Vanman One — all-in-one platform implementation blueprint

Vanman One is the single customer-facing business operating system. The five former product names are removed from the workspace navigation and landing-page product catalogue. Existing code, routes, database records, subscription history and access grants are retained as implementation components during migration.

## Unified navigation
Overview; CRM & Sales; Finance & Accounting; Inventory & Fulfilment; Projects & Workflows; Support & Communications; Analytics & Growth; Forecasts; Maina AI Agents; People & Permissions; Orders & Invoices; Files & Documents; Connect & Developer; Business Settings; Plan & Access; owner-only administration and launch status.

## Twelve capability tracks
1. Native ERP convergence: shared organisation-scoped CRM, finance, inventory, invoicing and project records. Won deals can create quote/invoice and fulfilment drafts through idempotent orchestration and configured approvals; no automatic dispatch without policy.
2. B2B lead mining/enrichment: provider-backed prospect discovery by industry, company size and geography; source-attributed editable enrichment. Never fabricate firmographic data.
3. Unified timeline/click-to-call: notes, email, reminders, calls and deal events. Calling requires a telephony provider, explicit user action and consent.
4. AI agents: Gemini-only advisory/action proposals initially. Writes and external actions require permissions, audit events, idempotency and human approval until specifically enabled and tested.
5. Custom objects/low-code flows: schema-governed custom objects, field validation, tenant isolation, versioned flows, cycle checks, retries and execution logs.
6. Behavioural inbound tracking: consent-based first-party tracking with privacy notice, retention controls and role boundaries. No fingerprinting or cross-site tracking without lawful provider support and consent.
7. Activity-driven selling: next-action requirements for active deals, configurable inactivity alerts, owner notifications and audited escalation.
8. Document/proposal tracking: versioned quotes/proposals linked to deals; open/signature events only through supported providers with tracking disclosure.
9. No-code interface builders: role-specific saved views and configurable layouts with preview, validation and rollback; layouts cannot bypass permissions.
10. Mandatory stage gates: server-side required fields, checklists and manager approvals enforced transactionally.
11. Natural-language querying: Gemini answers from authorised workspace data and proposes updates; queries enforce role access and mutations require confirmation and audit.
12. Open-source/local-first deployment: document source availability, topology, backups, secrets, updates and offline limitations. Self-hosting is a separate deployment target, not a current capability claim.

## Dashboard and reporting requirements
Show verified paid revenue separately from manually recorded income; expenses and net recorded result; pipeline value excluding won/lost deals; won deal count; six-month verified revenue trend; finance income/expense donut; conversion; average order value; support volume; and recent activity. Forecasts must distinguish historical records from assumptions. Never use synthetic business values or fabricated customers.

## Delivery phases
1. Unified navigation, landing page and executive dashboard.
2. Shared record model and ERP event orchestration.
3. Lead intelligence, timelines, documents and sales governance.
4. Low-code workflows and controlled Gemini agents.
5. Consent-based behavioural analytics and communication providers.
6. API, deployment, security, privacy, performance and restore verification.

## Release safety
No production data deletion, subscription cancellation, payment initiation, stock dispatch or customer communication is performed by this blueprint. Existing subscriptions and order history remain preserved until a separately tested billing migration is approved. Provider-dependent features remain unavailable until credentials, consent, integration tests and production verification exist.
