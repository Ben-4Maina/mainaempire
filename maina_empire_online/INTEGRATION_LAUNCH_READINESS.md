# Integration and commercial launch readiness

This release adds an administrator-only integration configuration report at
`/admin/integrations/status`. It reports configuration presence and basic format
checks only. It does not call Google, Gmail, or Safaricom, and it does not prove
that credentials are authorised, quotas are available, messages are delivered,
or payments can settle. Secret values are never returned.

## Gemini AI (OpenAI-compatible Gemini endpoint)

Configure these Render environment variables:

- `AI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`
- `AI_API_KEY`: private API key created in Google AI Studio
- `AI_MODEL=gemini-2.5-flash`

The prospect-analysis route now requires an HTTPS endpoint and gives specific,
non-secret guidance for HTTP 401, 403, 404, and 429 responses. A 401 normally
means the key is invalid, revoked, or belongs to a project without access.
Never place the key in source control, screenshots, support messages, or logs.

## Native Gemini automatic-delivery worker

The separate automatic-delivery worker calls Google's native Gemini
`generateContent` API. Configure these variables on the Render Background
Worker:

- `GEMINI_API_KEY`: Google Gemini API key
- `GEMINI_MODEL`: enabled model identifier for that key/project
- `AI_MODEL`: optional compatibility alias for the model name when
  `GEMINI_MODEL` is not set

The worker requires `GEMINI_API_KEY`; the older `AI_API_KEY` variable used
by the prospect-analysis integration does not configure the delivery worker.
The administrator integration report checks the worker's Gemini key and model
presence, but it cannot prove that a Background Worker exists, is running, or
can reach Google's API. Confirm worker startup and run a controlled sandbox
delivery before enabling paid-order enqueueing.

## Gmail OAuth

Configure:

- `GMAIL_OAUTH_CLIENT_JSON`: Google OAuth web-client JSON
- `GMAIL_OAUTH_REDIRECT_URI=https://mainaempire.onrender.com/sales-intelligence/gmail/callback`
- `GMAIL_TOKEN_ENCRYPTION_KEY`: a valid Fernet key

An administrator must complete the Google consent flow. The readiness report
checks JSON shape, HTTPS redirect and Fernet-key validity, not actual OAuth
authorisation or inbox delivery. A successful Gmail API send means accepted by
Google, not guaranteed inbox delivery.

## Safaricom M-Pesa

Configure `MPESA_ENV` as `sandbox` or `production`, plus
`MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, and
`MPESA_PASSKEY`. Sandbox shortcode and credentials are not production
credentials. Complete a sandbox STK Push and verify its resulting status before
production onboarding. Production requires Safaricom merchant approval and
production credentials.

## Required post-deployment checks

1. Sign in as an administrator and open `/admin/integrations/status`.
2. Confirm all configuration indicators match the intended environment.
3. Run one Gemini prospect analysis and confirm the result is saved.
4. Complete Gmail OAuth and send a permitted test message to an address you control.
5. Complete an M-Pesa sandbox payment and confirm the receipt and paid state.
6. Exercise customer registration, verification, login, request submission,
   admin assignment, customer notification, logout and password recovery.
7. Review Render logs and confirm no secrets or customer data are exposed.

The report is a configuration aid, not a substitute for live provider tests,
security review, backups, monitoring, or legal/privacy compliance review.


## Gemini request timeout

The prospect-analysis request timeout defaults to 45 seconds. Operators may set
`AI_REQUEST_TIMEOUT_SECONDS` in Render to an integer from 10 to 60 seconds;
values outside that range are clamped. The limit remains below the Gunicorn
worker timeout. This setting cannot fix provider-side outages, exhausted quota,
invalid credentials, or network connectivity problems.
