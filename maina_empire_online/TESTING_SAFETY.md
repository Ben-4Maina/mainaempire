# Vanman test safety and end-to-end release checks

## Why this guard exists

Some application tests call SQLAlchemy `drop_all()` and `create_all()` to reset
their fixtures. Those tests must never use the live Render database. The
repository-wide `conftest.py` gate now checks the application's actual
`SQLALCHEMY_DATABASE_URI` before pytest collects or runs tests.

## Required test database

Use a disposable database whose name ends in `_test` or `_testing`, for
example `maina_empire_test`. SQLite is also supported with `:memory:` or a
file ending in `_test.db` / `_testing.db`.

The GitHub Actions workflow already provisions a separate PostgreSQL database
named `maina_empire_test`. Do not copy the Render production `DATABASE_URL`
into a local shell, CI secret, or test environment.

Run from this directory after setting a dedicated test-only `DATABASE_URL`:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
pytest -q
```

If the guard refuses to run, stop. Do not weaken or bypass it to make tests
pass; configure a disposable test database instead.

## What a green automated run proves

A green run proves the checked application behaviour passed against the
isolated test database. It does not prove that the live Render deployment,
Google OAuth consent, Gmail sending, Safaricom settlement, production backup
restore, or actual off-platform service fulfilment succeeded.

## Full live acceptance sequence

Use designated test accounts and a low-risk service that the business is
authorised to fulfil. Record PASS / FAIL / BLOCKED and a redacted observation:

1. Admin signs in; anonymous visitors cannot access admin routes.
2. A separate customer registers, signs in, signs out, and signs back in.
3. Customer submits a request and receives a unique reference.
4. Admin sees that request, sets the agreed scope and price, and posts a
   customer-facing update. Internal notes must remain private.
5. Customer sees only their own request, quote, messages and notifications.
6. A payment is accepted only after provider-side confirmation. A browser
   redirect or manually edited status is not payment evidence.
7. Admin queues the paid request once; repeated actions must not duplicate it.
8. A responsible operator performs the agreed service. A queue record or
   status change alone is not fulfilment.
9. Admin records verifiable handover evidence and completes the delivery.
10. Customer signs in and can see the completion update and evidence/receipt
    appropriate to the service.
11. Confirm audit events exist, other customers cannot access this record,
    and the Render logs show no related critical errors.

Never use real customer data in tests. Never put passwords, OAuth tokens,
M-Pesa credentials, payment phone numbers, or database URLs in test logs,
GitHub comments, or screenshots.
