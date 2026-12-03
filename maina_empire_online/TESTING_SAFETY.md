# Vanman test safety and release acceptance

## Protect the live database

Some tests call SQLAlchemy `drop_all()` and `create_all()` to reset fixtures.
The repository-wide pytest hook checks the raw `DATABASE_URL` before it
imports the Flask application, because importing the app runs startup table
creation and schema checks.

Use only a disposable database whose name ends in `_test` or `_testing`,
such as `maina_empire_test`. SQLite `:memory:` and explicitly named test
files are also supported. Never copy the Render production database URL into
a test shell or CI environment. Do not weaken or bypass the guard.

The GitHub Actions workflow provisions a separate PostgreSQL database named
`maina_empire_test`.

## What automated tests prove

A passing CI run verifies code behaviour against the disposable CI database.
It does not certify live customer accounts, Google OAuth, Gmail delivery,
Safaricom settlement, production backup restoration, or actual service
fulfilment.

## Live acceptance checklist

Use designated test accounts and a low-risk service authorised for testing.
Record PASS, FAIL or BLOCKED with a redacted observation.

1. Confirm an administrator can sign in and anonymous users cannot access admin routes.
2. Register a separate customer account; sign in, sign out and sign back in.
3. Submit a test service request and confirm its unique reference.
4. Confirm the admin can review it, set the agreed scope/quote and post a customer-visible update.
5. Confirm the customer sees only their own requests, quotes, messages and notifications.
6. Accept payment only after provider-side confirmation; a browser redirect or edited status is not proof.
7. Queue an eligible paid request once and confirm duplicate actions do not create duplicate jobs.
8. Have an authorised operator perform the agreed service; a queue record is not proof of fulfilment.
9. Record verifiable handover evidence and complete the delivery.
10. Confirm the customer can see the completion update and appropriate receipt/evidence.
11. Confirm audit events exist and inspect Render logs for related errors.
12. Complete a production backup restore into an isolated database and inspect the restored data.
13. Complete Gmail OAuth and a controlled mailbox test before enabling email delivery.
14. Complete Safaricom production approval and a verified production callback before accepting live M-Pesa payments.

Never use real customer data in tests or place passwords, OAuth tokens, M-Pesa credentials,
payment phone numbers or database URLs in logs, GitHub comments or screenshots.
