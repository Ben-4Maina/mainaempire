# Vanman Business OS — revised customer-value roadmap

**Commercial positioning:** daily business workspace for Kenyan SMEs. The core promise is to help an owner win customers, convert enquiries, organise service delivery, keep customers, and see business activity.

## Subscription prices
- Starter: KSh 1,000/month
- Growth: KSh 2,500/month
- Professional: KSh 5,000/month
- Enterprise: custom quotation

These are proposed product prices. This release displays them; it does not activate recurring billing, M-Pesa collections, paid-plan entitlements, renewals or failed-payment suspension.

## Core product groups
1. **Sell:** customer records, lead tracking, quotations, invoices, a shareable storefront, appointment requests, customer follow-up reminders and repeat-customer loyalty ledger.
2. **Serve:** service/order tracking, booking management, customer support inbox, printable finance-record receipts.
3. **Understand:** workspace-scoped operational analytics, sales and finance summaries with clear distinction between recorded amounts and settled funds.
4. **Assist:** Gemini-compatible read-only business assistant. It must not invent data, expose other tenants, send messages or change records.

## Simplified / deferred
- Keep inventory as basic product and low-stock tracking; defer warehouse locations, batch/serial tracking and procurement optimisation.
- Keep team tasks lightweight; defer payroll, leave management and complex HR.
- Keep automation to reminders and approval-gated templates until a durable execution engine, duplicate protection and audit logs exist.
- Defer advanced API management, enterprise SSO and custom workflow builder to Enterprise phase.
- Replace a generic communications module with concrete customer support tickets and owner-managed follow-up tasks.
- Keep accounting lightweight: quotations, invoices, expenses and payment records; do not claim statutory accounting, tax filing or audited financial statements.

## Implemented in this development slice
- Public storefront settings and publication control.
- Public service booking request form; owner booking inbox and status updates.
- Public support request form; private workspace support inbox and status updates.
- Customer follow-up task creation and completion.
- Loyalty points ledger with auditable manual adjustments.
- Printable receipt for a workspace finance record, explicitly not proof of settlement.
- Growth analytics for bookings, tickets, reminders and loyalty entries.
- Subscription display prices updated to the requested KSh 1,000 / 2,500 / 5,000 tiers.

## Still not implemented / not to advertise as live
- M-Pesa subscription checkout, recurring charges, webhook settlement, automatic renewals and paid-plan gating.
- Automated WhatsApp/SMS/email sending; follow-ups are reminders only.
- Loyalty redemption at checkout or monetary conversion.
- Customer self-service booking changes, availability calendar and conflict prevention.
- PDF invoice/receipt signing, tax compliance, or external payment verification.
- Gemini full-record retrieval; AI remains limited to the separately implemented safe assistant boundary.
- Advanced inventory, payroll and enterprise workflows.

## Release safety
All public records must be linked to the storefront workspace ID. Owner actions must use active membership and workspace-scoped lookups. Do not merge or deploy until the tests, migration strategy, tenant-isolation review, rate limits, CSRF handling and production database checks pass.
