# Maina-AI Sales Suite setup

This upgrade adds the application workflows for public business discovery, AI-assisted prospect analysis, Gmail OAuth, controlled sending, unsubscribe suppression, sales activities and tests. External services remain disabled until the administrator configures them.

## 1. Public business discovery

- Source: OpenStreetMap data through the Overpass API.
- The discovery form searches by town/area and selected Empire division.
- It imports business/place names and public map references only; it does not harvest personal emails.
- Every discovered record is marked `UNKNOWN` permission. Verify the business and source before use.
- OpenStreetMap data is provided under the ODbL. Respect the service's usage policy; do not run high-volume automated queries.

## 2. AI prospect analysis

Configure these Render environment variables using an OpenAI-compatible chat-completions provider:

- `AI_API_BASE_URL`: provider API base, for example the provider's versioned API base (the application appends `/chat/completions`).
- `AI_API_KEY`: provider key. Add it only in Render, never in GitHub or chat.
- `AI_MODEL`: exact model identifier supported by the provider.
- `AI_FALLBACK_MODEL` (optional): a second model identifier supported by the same provider/API key. Configure a Gemini model with access enabled in the same Google AI project. If the primary model returns a transient 500/502/503/504 twice, or has a socket/connection timeout twice, Vanman tries this fallback once. The primary request is retried once; each attempt is capped at five seconds to limit Gunicorn worker usage. Do not set it to the same value as `AI_MODEL`. This is best-effort failover, not a guarantee against provider-wide outages or quota/authentication errors.

Analysis is advisory. It stores the model response in the prospect's research notes. Verify facts and do not treat model output as evidence of consent.

## 3. Gmail OAuth

Create a Google Cloud OAuth client of type Web application. Add this exact authorised redirect URI:

`https://mainaempire.onrender.com/sales-intelligence/gmail/callback`

Enable the Gmail API and configure the OAuth consent screen. Add the following Render environment variables:

- `GMAIL_OAUTH_CLIENT_JSON`: the complete OAuth client JSON, stored as a secret environment variable.
- `GMAIL_OAUTH_REDIRECT_URI`: `https://mainaempire.onrender.com/sales-intelligence/gmail/callback`.
- `GMAIL_TOKEN_ENCRYPTION_KEY`: a Fernet key generated with Python: `from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())`.

The application requests Gmail `gmail.compose` and `gmail.send` scopes. Tokens are encrypted at rest. Keep the encryption key stable and backed up securely; losing it requires reconnecting Gmail. OAuth verification/testing-mode restrictions are controlled by Google.

## 4. Controlled email sending and suppression

- Sending is an explicit admin action on an individual draft; no bulk sender or scheduled campaign is enabled.
- The contact must have `OPTED_IN` status and recorded permission evidence.
- Suppressed addresses and opt-outs are blocked.
- Each message includes a signed unsubscribe link; using it records suppression and marks matching prospect records opted out.
- Gmail API acceptance is recorded as `SENT`; this is not proof of inbox delivery. Delivery/bounce webhooks are not available through this basic Gmail API workflow.
- Review each message and recipient before clicking Send. Comply with Kenya's Data Protection Act and applicable direct-marketing requirements.

## 5. Sales pipeline

The pipeline stages are NEW, RESEARCHED, QUALIFIED, CONTACTED, REPLIED, MEETING, PROPOSAL, WON and LOST. Admins can log notes, contact attempts, replies, meetings, proposals and outcomes manually. Automatic reply classification/synchronisation is not included.

## 6. Additional environment setting

Set `SALES_UNSUBSCRIBE_SECRET` to a long random secret in Render. If unset, the application falls back to Flask's `SECRET_KEY`. Changing this secret invalidates previously issued unsubscribe links.

## 7. Deployment and verification

1. Review and merge the pull request only after GitHub Actions pass.
2. Wait for Render deployment to finish.
3. Configure the environment variables above in Render; never commit secrets.
4. Test public discovery with a small town query.
5. Configure AI and test one prospect; review the output for accuracy.
6. Complete Gmail OAuth and send one test message only to an address you control that has explicitly opted in.
7. Test unsubscribe, then confirm a second send to that address is blocked.
8. Test each sales stage and review the audit trail.

The service integrations are not considered live merely because this code is deployed. Each provider must be configured and the end-to-end test completed.
