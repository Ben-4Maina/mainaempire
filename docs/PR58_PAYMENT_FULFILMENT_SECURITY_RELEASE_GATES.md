# Vanman PR #58 — payment, fulfilment, security and final release gates

This change defines the final controlled production acceptance run. It separates application workflow status from actual money movement and real-world service fulfilment.

## Payment-to-delivery acceptance

Use an authorised, low-value test purchase and a dedicated test customer. Do not use a real customer's order as a test.

1. Create a test customer request and an agreed quote.
2. Confirm the quote is still unpaid before payment.
3. Complete an authorised production payment using the configured Safaricom flow.
4. Verify payment using the trusted provider callback/query or the receiving M-Pesa account statement. Do not trust a browser redirect, screenshot or customer-entered receipt alone.
5. Confirm the amount, receipt/reference and payer details match the quote.
6. Confirm the quote transitions to PAID exactly once.
7. Trigger the delivery workflow once. Repeat the same callback and delivery action in a controlled test and confirm they do not create duplicate payment or delivery records.
8. Complete the actual service work using the responsible operator/team. Attach only non-sensitive evidence appropriate for the service.
9. Confirm the customer can see the correct completion status and the admin audit trail records the payment and fulfilment actions.

### Payment and fulfilment acceptance evidence

- [ ] Production payment was verified against Safaricom/receiving account evidence.
- [ ] Quote was marked paid once and only once.
- [ ] Duplicate callback/retry did not duplicate payment or delivery.
- [ ] Delivery record is linked to the correct paid request.
- [ ] Actual service work was completed and evidenced.
- [ ] Customer-visible status and admin audit history agree.

A delivery queue entry or an administrator clicking “complete” is workflow tracking; it does not itself perform external fulfilment. Dispatch, campaign launch, AI configuration or other service work must actually be completed by the responsible person/system.

## Security acceptance

Run these checks with separate customer and administrator accounts:

- [ ] Anonymous users cannot access administrator routes.
- [ ] A customer cannot access admin pages or admin integration diagnostics.
- [ ] Customer A cannot read or alter Customer B's requests, quotes, messages, payment records or notifications.
- [ ] Customer-supplied identifiers cannot override the authenticated account identity.
- [ ] Integration status and logs never expose API keys, OAuth secrets, access/refresh tokens, M-Pesa credentials or database URLs.
- [ ] Authenticated pages are private/no-store; HTTPS and secure session-cookie settings are active.
- [ ] Rate limits and CSRF protection remain enabled for state-changing forms.

## Reliability and monitoring acceptance

Review the live Render service and application logs over a representative operating period:

- [ ] No repeated worker restarts, SIGKILL/OOM events or unexplained deployment crashes.
- [ ] No sustained database connection errors or migration failures.
- [ ] Gemini prospect analysis completes on the live configured provider; provider errors are surfaced safely and do not expose secrets.
- [ ] Gmail errors are visible as actionable diagnostics without falsely reporting the mailbox as connected.
- [ ] Payment callback failures and duplicate events are observable and safely retryable.
- [ ] Admin readiness view distinguishes configured, tested, failed and not-yet-verified states.
- [ ] Alerts or an operator review process exist for failed payments, stuck deliveries and provider outages.

## Final release scorecard

Record each gate as PASS, FAIL or NOT TESTED, with date and evidence reference. Do not convert NOT TESTED into PASS.

| Gate | Required evidence |
|---|---|
| Gmail | Successful live OAuth and controlled test email |
| Database recovery | Successful restore to isolated target |
| M-Pesa | Verified production transaction and callback |
| Fulfilment | Actual service work completed for paid test request |
| Security | Cross-account and role-boundary tests pass |
| Reliability | Live logs reviewed; no unresolved critical failures |
| Monitoring | Admin view accurately reports each gate's state |

## Completion rule

Vanman may be described as having completed the software release checklist only after automated CI and deployment checks pass. It may be described as fully production-verified only when every external gate above is PASS with evidence. This PR does not itself perform or certify live Gmail authorization, database restoration, Safaricom settlement, or external service fulfilment.
