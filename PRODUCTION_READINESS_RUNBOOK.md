# Vanman final production-readiness runbook

This runbook accompanies the final readiness regression tests. It separates checks that can run in CI from checks that require the live Render, Google, or Safaricom accounts.

## Automated checks in this change

The integration-readiness tests cover:
- Admin-only access to integration diagnostics.
- Secret-safe integration status responses.
- Gemini, Gmail, and M-Pesa configuration validation.
- Production-mode M-Pesa configuration reporting.
- Rejection of a non-canonical Gmail callback URL.
- Public process health and database readiness endpoints.

Run the repository's normal Python test command from the application directory before merging. A green test suite does not prove that external providers accepted credentials or that a real customer transaction completed.

## 1. Production database backup and restore

The application must not claim that a database backup exists merely because a database query succeeds. Use the Render PostgreSQL service's native backup and recovery-point controls.

1. Open the Render dashboard and select the PostgreSQL database used by Vanman.
2. Open its backup or recovery-point section and confirm a recent successful recovery point is listed.
3. Record the timestamp and retention details in the operations log.
4. For a restore test, restore to a separate temporary database or recovery target. Never restore over the live production database as a test.
5. Point a temporary, non-public test service at the restored database and verify that the expected tables and a small sample of records are present.
6. Remove the temporary service/database only after verification and evidence retention.

**Pass condition:** a recent recovery point is visible and a restore to an isolated target has been successfully inspected. A backup configured but never restored is not a verified restore test.

## 2. Gmail OAuth

The live callback URL must be exactly:

`https://mainaepire.onrender.com/sales-intelligence/gmail/callback`

1. In Render, inspect `GMAIL_OAUTH_CLIENT_JSON` and note only its `client_id`. Do not copy or share the client secret or full JSON.
2. In the Google Cloud project used by that client ID, open the matching OAuth client and confirm the same callback URL is listed under authorized redirect URIs.
3. Confirm the OAuth consent screen is configured for the intended users and that the Gmail API is enabled.
4. In Render, confirm `GMAIL_OAUTH_REDIRECT_URI` and `VANMAN_PUBLIC_URL` match the canonical URL and origin.
5. Confirm `GMAIL_TOKEN_ENCRYPTION_KEY` is a valid Fernet key. Never paste it into GitHub issues, chat, or logs.
6. Start the Gmail connection from the live Vanman admin account and complete Google's consent flow.
7. Confirm the connected account is the intended business mailbox, then send a controlled message only to an address you own and verify it appears in Gmail Sent.

**Pass condition:** OAuth callback succeeds, the intended mailbox is stored as connected, and a controlled test message is accepted by Gmail. Configuration status alone is not a successful OAuth test.

## 3. M-Pesa production transaction

1. Confirm the live service is configured for `MPESA_ENV=production` and production Daraja credentials are set in Render.
2. Confirm the callback URL is publicly reachable over HTTPS.
3. Use a low-value, authorised test purchase and complete the STK prompt on the payer's phone.
4. Verify the callback/query result, amount, payer phone, and receipt number match the quote.
5. Confirm the quote changes to PAID exactly once and the customer receives an in-app payment notification.
6. Confirm a repeated callback does not create a second payment or delivery.

Never use a sandbox transaction as evidence of production payment readiness. Never expose Daraja secrets in logs or test output.

## 4. Payment-to-delivery end-to-end test

Use a dedicated test customer and a low-risk test service.

1. Create a customer request and have an administrator accept it with an agreed price.
2. Complete the payment and verify the quote is PAID from the provider confirmation, not a browser form.
3. Queue the paid request through the delivery centre.
4. Confirm only paid, eligible requests are queued and duplicate queue actions do not create duplicate delivery records.
5. Complete the delivery with genuine test evidence and verify the customer can see the completion event.
6. Confirm the audit log records the actions.

**Important:** creating a delivery queue record or marking a request complete is workflow tracking; it does not automatically perform external fulfilment, dispatch cargo, publish a campaign, or configure a customer's AI workflow. Those activities still require the responsible team, required approvals, and evidence.

## 5. Security and operational checks

- Confirm customer sessions cannot access admin-only routes.
- Confirm one customer cannot read another customer's service requests, chat, or notifications.
- Confirm admin integration diagnostics never return secret values and are not cached.
- Confirm production HTTPS, secure session cookies, CSRF protection, and rate limits are active.
- Review recent Render logs for repeated worker restarts, out-of-memory kills, provider timeouts, or database connection errors.
- Confirm the production database is not shared with automated tests that call `drop_all` or `create_all`.

## Release gate

Do not label Vanman fully production-ready until all external checks above have evidence. The automated test suite validates application behaviour under test conditions; it cannot independently prove a live database restore, Google OAuth consent, Safaricom settlement, or real service fulfilment.
