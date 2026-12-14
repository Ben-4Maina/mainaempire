# Subscription, Paystack and entitlement lifecycle — acceptance contract

## Customer subscription experience
- Show the actual workspace subscription plan, billing interval, amount/currency, payment status, next renewal date and entitlement status from authoritative server-side records.
- Distinguish a service quotation/order from a workspace SaaS subscription.
- If no subscription exists, show “No active subscription” and a safe plan-selection action.
- Never infer payment success from a browser redirect or client-side state.

## Billing lifecycle
- Plan selection and checkout use Paystack only.
- Verify webhook signatures against the exact raw request body using the configured signing secret.
- Handle successful, pending, failed, cancelled, duplicate, malformed, unknown-reference and out-of-order events.
- Enforce idempotency so webhook retries cannot create duplicate charges, subscriptions or deliveries.
- Define renewal failure/grace/suspension rules and cancellation effective dates.
- Enforce entitlements on the server for every protected product/API action.

## Test requirements
- Use Paystack test mode and isolated test workspaces only.
- Cover initial payment, successful renewal, failed renewal, cancellation, duplicate webhook, invalid signature and wrong amount/currency.
- Assert subscription record, payment record, audit event and effective entitlements remain consistent.
- Verify a customer cannot grant themselves a paid entitlement by editing browser state or calling an endpoint directly.
- Never charge a real customer or expose secret values in logs, fixtures or PR output.

## Operational safety
- Preserve production payment and subscription history.
- Do not migrate or rewrite production billing records as part of a test.
- Document how to configure webhook secrets in Render without copying them into source control.
- A passing unit test is not proof of a live Paystack renewal.

## Out of scope
This contract does not claim recurring billing is live or that Paystack credentials/webhooks have been independently verified.