# PR #80 — Customer communications and delivery outbox

## Purpose
Specify a provider-neutral, consent-aware messaging layer. This PR does not send messages and does not claim Gmail, WhatsApp or SMS is connected.

## Proposed architecture
- Persist an OutboundMessage with tenant/customer reference, channel, template key, idempotency key, consent snapshot, scheduled time, status, attempts and provider message ID.
- Queue messages for a worker; web requests only enqueue.
- Use provider adapters for Gmail API, an authorised WhatsApp Business provider and an SMS gateway.
- Record delivery, bounce, rejection and provider failure events.
- Retry transient failures with bounded exponential backoff; do not retry permanent failures.
- Keep manual approval enabled for outbound marketing until consent, templates and quality are verified.

## Mandatory controls
- Check consent and suppression immediately before sending.
- Support STOP/unsubscribe and channel-specific opt-outs.
- Separate transactional notices from marketing messages.
- Enforce per-tenant rate limits and per-customer frequency caps.
- Never send support replies or reminders merely because an internal note exists.
- Do not expose provider tokens in logs or admin pages.

## Acceptance tests
Opted-out contact is never sent; duplicate jobs send once; provider timeout retries safely; permanent failure is not retried; cross-tenant message access is denied; provider outage does not break request submission.

## External dependencies
Gmail OAuth consent and credentials, WhatsApp Business provider approval/templates, and SMS provider credentials are supplied by the account owner.