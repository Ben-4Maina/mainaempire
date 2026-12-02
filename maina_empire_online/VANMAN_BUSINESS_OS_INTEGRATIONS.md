# Vanman Business OS — integrations and launch checklist

## Implemented customer-facing workflows
- Published public storefront, service booking requests, support tickets, product/service catalogue and product enquiries.
- Owner-managed product catalogue, booking status, support status and internal support replies.
- Customer follow-up reminders (no automatic messages).
- Loyalty points ledger and owner-approved redemption ledger.
- Printable finance-record receipts and operational growth analytics.
- Fixed 30-minute appointment conflict guard for requested/confirmed appointments.
- Subscription price display: Starter KSh 1,000, Growth KSh 2,500, Professional KSh 5,000 per month, Enterprise custom.

## Provider integrations intentionally not activated
No provider credentials were supplied for this code change. Therefore it does not initiate live payments or send external communications.

### M-Pesa Daraja subscription billing — required before activation
1. Create and approve a Daraja application for the intended environment.
2. Configure server-side consumer key/secret, shortcode, passkey, callback URL and environment.
3. Implement authenticated STK push initiation, callback validation, idempotency keys, transaction reconciliation and audit records.
4. Test successful, failed, pending, duplicate and delayed callbacks in sandbox.
5. Do not activate paid-plan entitlements based on a browser redirect; only verified provider callbacks can change subscription state.
6. Obtain production approval and run a controlled low-value production test before enabling customer collection.

### WhatsApp, SMS and email
1. Choose an authorised provider and complete its business/account verification.
2. Store provider credentials as deployment secrets, never in source control.
3. Require customer consent and respect opt-outs and suppression lists.
4. Use an outbound queue with retries, idempotency, rate limits, delivery status and audit logs.
5. Keep human approval enabled until message quality and opt-out handling have been verified.
6. Current reminders and support replies are internal records only; they do not send messages.

### Gemini AI
- Existing assistant remains read-only and only receives aggregate workspace module counts.
- Do not send customer contact details, invoice contents or sensitive records to an external AI provider by default.
- Full-record AI retrieval requires explicit tenant consent, data minimisation, role checks, retention policy and prompt-injection protections.

## Release gates
- Run all existing tests and new Business OS tests against a disposable SQLite memory database or dedicated test database.
- Confirm tenant isolation for every new list, create, update and public form.
- Add a migration strategy before production rollout; db.create_all() alone does not add columns to existing tables.
- Confirm CSRF protection, rate limits, request-size limits and backup/restore.
- Run staging integration tests. This PR does not deploy or activate paid billing.
