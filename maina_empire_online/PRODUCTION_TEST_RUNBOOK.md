# Vanman Production Testing Runbook

This runbook separates automated checks from actions that require a real operator, provider account or production approval. A passing test suite is not a production certification.

## 1. Automated test suite (safe test database)

Run from the application directory in CI or a local test environment:

```bash
python -m pytest -q
```

The suite should include the customer portal, operations workflow, payment/security tests and `test_production_readiness.py`. Tests must use a disposable test database; never point test fixtures at the live Render PostgreSQL database.

## 2. Read-only deployed HTTP smoke test

After the latest commit has deployed, run:

```bash
python production_smoke_check.py https://mainaempire.onrender.com
```

The script makes GET requests only to `/healthz`, `/readyz`, `/`, `/trust`, `/privacy`, `/robots.txt` and `/sitemap.xml`. It does not log in, create or change records, send email, or initiate a payment. A successful readiness response confirms the app can execute a simple database query; it does not prove every database operation works.

## 3. Authenticated end-to-end checks (manual, controlled accounts)

Use dedicated test customer and staff accounts, never real customer records.

- [ ] Register a test customer; verify email confirmation and login.
- [ ] Confirm a customer can see only their own requests, quotes, notifications and delivery updates.
- [ ] Confirm customer routes cannot access admin pages or another customer's records.
- [ ] Confirm admin login, role restrictions, logout and inactive-account rejection.
- [ ] Submit a test service request, review it, quote it, and verify status/timeline changes.
- [ ] Confirm unpaid requests cannot enter the paid delivery queue.
- [ ] Confirm a paid test request is queued once only; duplicate clicks do not create duplicate deliveries.
- [ ] Complete a test delivery with meaningful handover evidence and verify the customer notification.
- [ ] Confirm order revenue is counted only after independently verifying payment receipt.
- [ ] Confirm authenticated pages return private/no-store cache headers.

## 4. Integration acceptance checks (separate from smoke test)

Perform these only with authorised test accounts and provider sandbox credentials held in the deployment secret store.

- [ ] Gemini: run one harmless test analysis; confirm a useful result is saved and errors are logged without exposing credentials or customer data.
- [ ] Gmail: complete OAuth with the authorised mailbox; send one approved test message to an address controlled by the business. Do not send bulk outreach during acceptance testing.
- [ ] M-Pesa: use Daraja sandbox only; complete STK Push and server-side transaction query, verify success/failure/timeout handling and duplicate callback idempotency. Never use sandbox credentials for real payments.
- [ ] Confirm provider failures leave requests and payment records in a safe, retryable state.

A configuration/status page that reports settings present is not proof of a successful provider connection.

## 5. Production security, resilience and recovery

- [ ] Verify Render uses a strong secret key and HTTPS; do not print secrets in logs or support messages.
- [ ] Verify session cookies are Secure, HttpOnly and SameSite=Lax in production.
- [ ] Review CSRF protection, login rate limits, admin/customer authorisation and security headers.
- [ ] Verify database backup schedule and retention in the hosting dashboard.
- [ ] Perform a restore rehearsal into a separate, disposable database; never overwrite production during the rehearsal.
- [ ] Check Render memory/CPU, worker restarts, error logs and provider timeouts during a controlled test.
- [ ] Verify rollback instructions and identify the last known-good deployment.
- [ ] Review customer privacy notice, retention/deletion handling, consent records and support contact with a qualified adviser.

## 6. Release sign-off

Record each item as PASS, FAIL or NOT TESTED, with date, tester and evidence. Do not mark the platform fully production-ready while any critical item is FAIL or NOT TESTED. Do not use this checklist to claim legal compliance, provider approval or successful live payment processing.

**Safety:** No test should charge a real customer, send unsolicited email, expose credentials, dispatch cargo, or alter live customer data without explicit authorisation and a documented rollback/compensation plan.
