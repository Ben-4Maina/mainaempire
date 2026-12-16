# Vanman One — product quality and production acceptance programme

**Status:** implementation programme; gates are not presumed passed.  
**Scope:** accounting and reconciliation, inventory and POS, tenant security, premium UX, payment/email/delivery, customer support and integrations.

This document is the acceptance contract for improving Vanman One without replacing its existing Flask/PostgreSQL workspace architecture, Paystack payment processing, Gemini AI provider, or Brevo email provider. Changes must remain compatible with the existing free-tier deployment unless the owner explicitly approves a cost.

## Release rules

1. Never run destructive migrations or production write tests as part of CI.
2. Automated tests use disposable PostgreSQL and synthetic accounts only.
3. Every tenant-owned query and write must be scoped to the authenticated active workspace; do not trust a workspace ID supplied by a form.
4. Keep provider credentials server-side. Never collect or store raw card details; use Paystack-hosted checkout.
5. Distinguish **PASS**, **FAIL**, and **NOT TESTED**. A sandbox test is not proof of live settlement.
6. No release claim of production verification without dated evidence from the live provider/service.

## 1. Accounting and financial reconciliation

### Product acceptance
- Invoices have unique workspace-scoped numbers, customer, issue/due dates, line items, tax/discount, currency (KES by default), totals, status and immutable audit history.
- Payments are separate ledger entries; partial payments, overpayments, refunds and reversals are represented explicitly rather than overwriting invoice totals.
- Expenses capture vendor, category, payment method, date, reference and optional receipt attachment.
- Revenue, expenses, receivables, payables and cash/bank balances reconcile to underlying records; dashboard totals must not double-count invoices and income entries.
- M-Pesa and bank statement imports support safe CSV parsing, duplicate detection and a review/match workflow. Matching never silently marks an invoice paid.
- Period reports export CSV with spreadsheet-formula neutralisation; closed periods are read-only except audited adjustments.

### Required automated tests
- Decimal arithmetic, rounding, tax/discount and KES formatting.
- Invoice numbering uniqueness under concurrent requests.
- Partial payment, overpayment, refund, reversal and duplicate payment references.
- Reconciliation match/unmatch, duplicate import, malformed CSV and formula injection.
- Cross-workspace read/write denial and accountant/manager/viewer permissions.
- Dashboard totals reconcile exactly to ledger source rows.

### Release gate
Finance is not described as full accounting until a balanced double-entry journal, trial balance, general ledger, receivables/payables ageing, period close and audit trail are implemented and independently tested. Until then describe it as invoicing and cashflow tracking.

## 2. Inventory and POS reliability

### Product acceptance
- Product/SKU, variant, unit, cost, selling price, tax, reorder threshold and active status are workspace-scoped.
- Every stock change is an immutable movement with source, quantity, actor, timestamp and reference; current balance is derived from movements.
- Sales, returns, voids, transfers, receiving and adjustments update stock transactionally.
- POS checkout is idempotent and creates a sale, payment record and stock movements atomically; a failed transaction leaves no partial sale or stock decrement.
- Cash, M-Pesa and card tenders are distinct. Card data is never stored by Vanman.
- Low-stock alerts are threshold-based and deduplicated. Negative stock requires an explicit configured policy and audited permission.
- Offline or retry behaviour must not duplicate a sale.

### Required automated tests
- Concurrent checkout against the same SKU cannot oversell beyond policy.
- Duplicate submit/retry creates one sale and one set of movements.
- Return/void restores stock once and keeps original sale audit history.
- Multi-line checkout rollback, insufficient stock, unit/decimal precision and low-stock alert deduplication.
- Workspace isolation and POS role permissions.

### Release gate
Do not call POS production-ready until end-to-end checkout, tender confirmation, receipt, stock movement, refund/void and retry scenarios pass against a disposable database and a controlled live pilot.

## 3. Security and customer data isolation

- Build a route/resource permission matrix for owner, administrator, manager, accountant, sales, support, employee and read-only viewer.
- Test every workspace-owned resource (contacts, invoices, expenses, products, movements, POS sales, tickets, files, messages, approvals, integrations and audit events) with two unrelated tenants.
- Derive active workspace from authenticated membership; reject forged workspace IDs and membership changes by non-owners.
- Apply database RLS to every exposed tenant table and verify policies with non-owner database roles, not only service-role tests.
- Ensure storage object paths and signed URLs are tenant-bound and expire.
- Keep private responses no-store; enforce CSRF, secure cookies, rate limits and safe upload validation.
- Redact secrets, tokens, personal payment details and sensitive provider payloads from logs and diagnostics.
- Add dependency/security scanning and tests for IDOR, privilege escalation, session fixation and mass assignment.

### Required evidence
A passing automated cross-tenant test matrix, RLS policy inventory, role matrix, dependency scan and a manual authenticated production review. A schema-wide RLS flag alone is not proof of tenant isolation.

## 4. Premium interface across the entire platform

- Apply the merged premium design tokens consistently to public pages, onboarding, pricing, authentication, all module pages, forms, tables, empty states, errors, modals and admin screens.
- Remove leftover gradients, inconsistent component styles, placeholder metrics and AI-generated-looking decorative sections.
- Use real workspace data for dashboard values; label demo/sample data clearly.
- Provide consistent page titles, breadcrumbs, action hierarchy, loading/skeleton, empty, success and error states.
- Mobile acceptance at 360px, 390px, 768px and desktop widths: no horizontal overflow, clipped actions or inaccessible navigation.
- Keyboard navigation, visible focus, semantic labels, contrast and reduced-motion support.
- Visual regression snapshots for the landing page, workspace overview, finance, inventory/POS, support and settings.

### Release gate
Review screenshots at the target viewport sizes and complete a keyboard/accessibility pass. A CSS theme override alone is not proof every page is polished.

## 5. Payments, email and automatic delivery in production

### Paystack
- Checkout is hosted by Paystack; Vanman never receives raw card numbers or CVV.
- Verify webhook signature against the configured webhook signing secret, validate event/reference/amount/currency, and persist provider event IDs with a unique constraint.
- Verify transaction status server-to-server before activating a subscription or fulfilling an order.
- Handle duplicate, delayed, out-of-order and failed callbacks idempotently.
- Keep pending, paid, failed, refunded and disputed states distinct. Browser redirects never prove payment.
- Live acceptance requires a genuine authorised transaction and settlement/provider evidence. Do not charge the owner just to satisfy a test gate.

### Email (Brevo)
- Transactional messages use a durable outbox, bounded retries, idempotency keys and visible failure states.
- Confirmation emails are triggered only after the relevant state transition; resend is safe and does not duplicate the business action.
- Test delivered, bounced, rejected, rate-limited and provider-timeout outcomes.
- Enforce account sending quotas, consent, unsubscribe and sender-domain authentication for marketing mail. Do not assume the free plan can send bulk volumes beyond its current quota.

### Automatic delivery
- Claim jobs atomically; only verified paid orders may be delivered.
- Use one durable delivery idempotency key per order/service; duplicate workers and retries must not create duplicate delivery.
- Record attempts, provider response, completion evidence, retry schedule and manual-review state.
- Alert an operator to stuck jobs; never mark a job delivered merely because it was queued.

### Release gate
Automated CI proves logic against mocks/disposable systems. Production verification separately records webhook receipt, provider-side payment verification, one-time order activation, one-time delivery, and a controlled transactional email delivery. If no authorised live transaction occurs, mark live payment as NOT TESTED.

## 6. Customer support, documentation and integrations

- Customer support includes workspace-scoped tickets, status/priority, assignment, replies, attachments, SLA timestamps and audit history.
- Knowledge base articles have draft/review/published states, workspace visibility, search and helpful/not-helpful feedback. AI answers may cite only approved articles and must not treat article text as executable instructions.
- Customer-facing guides cover onboarding, invoicing, expenses, stock, POS, payments, account security, exports and support escalation.
- Integration settings show configured / connected / last checked / failed states without revealing secrets. Provide safe test-connection actions and actionable diagnostics.
- Keep Gemini as the AI provider, Paystack for payments and Brevo for email unless explicitly changed by the owner. Add integrations only with least-privilege scopes and documented data handling.
- Provide export and disconnect flows where supported; log integration changes in the audit trail.

### Required tests
- Ticket and article tenant isolation, role-based visibility, attachment access, state transitions and audit history.
- Search excludes drafts/unapproved content from customer-facing results.
- Integration health checks do not create payments, send real emails or expose credentials.
- Provider timeout, revoked credentials, quota exhaustion and reconnect behaviour.

## Delivery sequence

| Phase | Work | Exit criteria |
|---|---|---|
| A | Audit existing routes, models, migrations, RLS and test gaps | Baseline matrix with exact missing controls |
| B | Finance ledger and reconciliation | Finance tests and totals reconciliation pass |
| C | Inventory/POS transactional workflows | Atomicity, idempotency, stock and role tests pass |
| D | Security/tenant hardening | Cross-tenant matrix and RLS tests pass |
| E | Premium UX consistency | Responsive, accessibility and visual review pass |
| F | Payment/email/delivery production gates | Evidence-based provider checks; NOT TESTED retained where no live transaction |
| G | Support/docs/integrations | Customer journey, KB, integration and documentation tests pass |

## Definition of done

- All automated jobs on the PR pass.
- No unresolved critical/high security findings.
- All migrations are additive, reviewed, reversible where practical, and tested on disposable PostgreSQL before production.
- No production customer data is used in tests.
- Deployment health and public GET-only smoke checks pass.
- Live external gates are recorded separately with evidence; untested gates remain NOT TESTED.
- Rollback plan and operator runbook are updated before release.
