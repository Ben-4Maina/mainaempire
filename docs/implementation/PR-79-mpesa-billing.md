# PR #79 — M-Pesa and subscription billing

## Purpose
Specify safe Daraja subscription billing before implementation. No credentials are included and this PR does not activate payment collection.

## Required server-side configuration
- MPESA_ENVIRONMENT (sandbox or production)
- MPESA_CONSUMER_KEY
- MPESA_CONSUMER_SECRET
- MPESA_SHORTCODE
- MPESA_PASSKEY
- MPESA_CALLBACK_URL
- MPESA_TRANSACTION_TYPE (validated against the selected Daraja product)

All secrets must be deployment environment variables and must never be logged or committed.

## Required payment lifecycle
1. Create a pending payment attempt with a unique internal idempotency key.
2. Request an access token from the correct Daraja environment.
3. Initiate STK Push using the server-calculated amount and registered callback URL.
4. Store the provider checkout request identifiers and a pending status.
5. Verify callback authenticity as far as the provider contract allows; validate expected merchant identifiers, amount, phone and transaction reference.
6. Process callbacks idempotently. A duplicate callback must not create another payment or entitlement.
7. Reconcile delayed / missing callbacks with a status-query process.
8. Activate or renew subscription only after verified successful settlement.
9. Handle failures, expiries, refunds, charge reversals and manual reconciliation with an audit trail.

## Security and accounting rules
- Browser redirects and screenshots are never proof of payment.
- Never trust an amount or plan submitted by the browser.
- Never store full payment credentials or sensitive callback payloads in ordinary logs.
- Use decimal KES amounts and explicit rounding rules.
- Keep sandbox and production credentials and callback URLs separate.
- No automatic live collection before sandbox tests and Safaricom production approval.

## Acceptance tests
Successful, failed, pending, delayed, malformed and duplicate callback scenarios; wrong amount; wrong shortcode; plan downgrade; expired subscription; and idempotent retries.

## External dependency
Vanman owner must supply approved Daraja credentials and complete Safaricom production onboarding.