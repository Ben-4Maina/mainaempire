# Vanman MVP Rebuild — Implementation Contract

## Product decision
Make Vanman a simple, mobile-first operating system for small businesses. The primary user journey is: record a sale or invoice, record expenses, reconcile money received, understand profit, and fulfil orders. Do not expose the previous broad 30-app catalogue as the default navigation.

## Non-destructive migration rule
This is a presentation and workflow rebuild, not a data reset. Preserve existing users, workspaces, memberships, invoices/orders, payments, subscriptions, files, audit events and customer records. Keep legacy modules/routes available behind compatibility links until migrated and verified. Never drop or truncate production tables as part of the MVP rollout.

## Primary navigation
1. Overview
2. Invoices
3. Expenses
4. Customers
5. Products & Stock
6. Sales / POS
7. Orders & Delivery
8. Reports
9. AI Assistant
10. Settings

## MVP workflows and acceptance criteria

### Invoices and receipts
- Create, edit, issue and void invoices with line items, quantities, tax/discount fields and due dates.
- Generate branded printable/downloadable PDF invoices and receipts.
- Track draft, sent, partially paid, paid, overdue and void states.
- Email through configured Brevo transactional delivery; provide a WhatsApp share link/message payload where the WhatsApp API is not configured. Never claim a message was sent unless provider confirmation exists.
- Idempotent payment allocation; invoice balance cannot become negative.

### Expenses and receipt capture
- Record date, vendor, amount, currency, category, payment method, notes and optional receipt image.
- Gemini-only extraction proposes vendor, date, amount and category from an uploaded receipt; user must review and confirm before saving.
- Do not send receipt images or business data to an unconfigured external provider.
- Expense totals are derived from saved, non-void records.

### Payment matching
- Import payment statements as CSV; validate and preview rows before import.
- Match M-Pesa/bank references and amounts against open invoices using exact reference first and amount/date/customer as suggestions.
- Require user confirmation for ambiguous matches.
- Paystack webhook events must be signature-verified, idempotent and scoped to the correct workspace. A payment is not confirmed from a browser redirect or an unverified callback.
- Keep manual reconciliation distinct from provider-confirmed payments.

### Owner dashboard
- Show workspace-scoped total revenue, total expenses, net operating result and outstanding receivables.
- Define metric formulas and date range visibly. Exclude void/cancelled entries. Do not invent sample data or show fabricated figures.
- Include recent invoices, expenses, overdue balances and low-stock items with useful empty states.

### Retail and wholesale wedge
- Fast POS sale entry, payment method and shift/day closing totals.
- Deduct stock only when a sale is confirmed; reverse stock movements safely for voids/refunds.
- Configurable reorder threshold and low-stock alert in-app/email; WhatsApp notification only when a supported provider is configured and verified.
- Prevent negative stock unless an authorised setting explicitly permits it.

### Service-business wedge
- Lead pipeline: New inquiry → Quoted → Booked → Paid → Completed.
- Customer profile, contact preferences, visit notes and appointment reminders.
- Consent and opt-out rules for outbound messages.

### Distributor and field-team wedge
- Mobile order capture for reps.
- Warehouse packing checklist and delivery status: Pending → Picking → Packed → Out for delivery → Delivered → Paid.
- Record proof-of-delivery metadata without exposing it across workspaces.

### AI-first data entry
- Gemini-only natural-language parser converts text into a proposed draft transaction/order.
- Show a confirmation preview; never write or charge money from an unconfirmed AI interpretation.
- Keep a clear source/audit trail for AI-assisted entries.

### Spreadsheet import and WhatsApp-ready outputs
- One-click CSV/XLSX import with column mapping, validation, duplicate preview and rollback-safe commit.
- Generate PDF or secure share links for invoices/quotes. WhatsApp share links are a user-initiated share unless an approved WhatsApp Business integration is configured.
- Share links must be expiring/revocable and must not expose private workspace data.

## Cross-cutting requirements
- Mobile-first, full-width, accessible interface with one consistent visual system.
- Use existing Supabase workspace isolation and role permissions for every read/write/export/background job.
- Keep Paystack for payments, Gemini for AI, Brevo for transactional email.
- Keep free-tier infrastructure where technically feasible; do not add paid dependencies or hidden usage.
- Do not introduce Stripe, OpenAI, OpenRouter, Zoho or fabricated customer/test data.
- Keep existing subscription and plan enforcement; do not grant paid access until a verified Paystack event confirms payment.
- Log business mutations with workspace, actor, action, timestamp and safe metadata; never log secrets or full payment credentials.

## Delivery sequence
1. Inspect current routes, schema, service functions and tests; map existing capabilities to the workflows above.
2. Implement migrations additively and idempotently; preserve compatibility.
3. Build the simplified navigation, overview and mobile-first UI.
4. Implement invoices/receipts and expenses with isolated tests.
5. Implement CSV import and payment reconciliation with explicit confirmation.
6. Implement POS/stock and lead-to-booking/order fulfilment workflows.
7. Add Gemini draft parsing and receipt extraction with user confirmation.
8. Add Brevo email and WhatsApp share/provider integration only where credentials and provider support exist.
9. Run unit, PostgreSQL integration, security, permission, cross-workspace, import, webhook and responsive tests.
10. Deploy only after required checks pass; verify production with non-destructive test data and report any externally configured integrations still blocked.

## Release gates
- No destructive data migration.
- All workspace queries enforce workspace scope and roles.
- Payment and stock operations are idempotent.
- All dashboard metrics derive from real workspace records.
- AI suggestions require confirmation.
- Import is previewed and safe to retry.
- Provider delivery states are evidence-based.
- CI required checks pass and production health is verified.
