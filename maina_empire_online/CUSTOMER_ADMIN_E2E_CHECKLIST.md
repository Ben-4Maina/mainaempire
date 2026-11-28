# Customer and administrator end-to-end acceptance matrix

Run this matrix against the deployed Render site after the relevant PRs have
been merged and deployed. Use test accounts and test data only.

## Customer account lifecycle

- [ ] Register a new test customer with a controlled email address.
- [ ] Confirm the verification email arrives and the verification link works.
- [ ] Confirm an unverified account cannot sign in where verification is required.
- [ ] Sign in, sign out, and sign back in.
- [ ] Request a password reset and confirm the link expires and cannot be reused.
- [ ] Update the customer profile and confirm changes persist.
- [ ] Confirm authenticated pages are not publicly cached.

## Service request lifecycle

- [ ] Submit a request with division, service, description and budget.
- [ ] Record the generated request reference.
- [ ] Confirm the customer sees only their own request and progress history.
- [ ] Confirm a second customer cannot view or pay the first customer's request.
- [ ] Confirm customer follow-up messages appear in the correct request thread.

## Administrator lifecycle

- [ ] Sign in with an administrator account.
- [ ] Find the new request in the operations dashboard.
- [ ] Assign it to the appropriate staff member (if assignment is enabled).
- [ ] Add an internal note and confirm it is not visible to the customer.
- [ ] Update the status and add a customer-facing update.
- [ ] Confirm the customer sees the permitted update and reference history.
- [ ] Export the operations CSV and verify it contains only authorised fields.

## Payments and notifications

- [ ] Confirm new requests begin unpaid/pending.
- [ ] Confirm no browser form field can mark a payment as verified.
- [ ] Complete the M-Pesa sandbox procedure in MPESA_SANDBOX_ACCEPTANCE.md.
- [ ] Confirm payment notification occurs only after server-side verification.
- [ ] Confirm failed or pending transactions do not trigger paid notifications.

## Access-control checks

- [ ] Anonymous visitors cannot access customer or administrator dashboards.
- [ ] A customer cannot access administrator routes.
- [ ] One customer cannot read another customer's requests, messages or quotes.
- [ ] A non-admin staff account cannot access owner-only functions.
- [ ] Logout invalidates access to protected pages.

## Record the result

For each test record PASS, FAIL or BLOCKED, the date/time, test account role,
deployment commit, route tested and a redacted observation. Never record
passwords, verification tokens, OAuth tokens, payment secrets or full payment
card/phone details.

A CI pass validates automated tests in GitHub Actions. It does not replace
this deployed-site acceptance run.
