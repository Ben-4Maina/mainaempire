# Vanman Gmail sending readiness

## Intended sender

Vanman's authorised business mailbox is `vanmanltd052@gmail.com`. Outbound messages must be sent through the Gmail API using the mailbox owner’s Google OAuth authorisation. Do not use SMTP passwords, app passwords, hard-coded credentials, or a different account as a fallback.

## Application behaviour required

- Use the existing Gmail OAuth connection and encrypted token storage.
- Display the connected Google account address in the admin sales/email area.
- Refuse to send if the connected account is not `vanmanltd052@gmail.com`; show a safe reconnect instruction without exposing tokens or client secrets.
- Send only after an authenticated administrator explicitly confirms the message.
- Before each send, re-check documented recipient permission, suppression/opt-out status, recipient validity, and duplicate-send protection.
- Keep individual sends and any batch workflow behind administrator review. Do not send automatically during prospect discovery, analysis, or draft generation.
- Record recipient, subject, timestamp, provider message ID when available, and accepted/failed outcome. Never log message bodies containing sensitive customer information or OAuth tokens.
- Treat Gmail API acceptance as provider acceptance, not proof that the message reached the inbox.
- Respect Gmail quotas and applicable email/marketing rules. Do not enable unsolicited bulk email.

## Google and Render configuration

Configure these values in the deployed service's secret/environment settings, not in source control:

- `GMAIL_OAUTH_CLIENT_JSON`: OAuth client JSON from the intended Google Cloud project.
- `GMAIL_OAUTH_REDIRECT_URI`: exactly `https://mainaepire.onrender.com/sales-intelligence/gmail/callback`.
- `GMAIL_TOKEN_ENCRYPTION_KEY`: a valid Fernet key used to encrypt stored OAuth credentials.
- `VANMAN_PUBLIC_URL`: `https://mainaepire.onrender.com` if the application uses this canonical-origin setting.

The Google Cloud OAuth client must have the exact redirect URI above registered. The OAuth client ID used by Render must belong to that same Google Cloud project. The Google account `vanmanltd052@gmail.com` must complete the consent/authorisation flow. A source-code change cannot bypass Google's OAuth verification, testing-user restrictions, or account consent.

Request only the Gmail API scopes required by the implemented send flow. If the application requests a restricted or sensitive scope, complete Google's applicable verification requirements. Do not broaden scopes unnecessarily.

## Required acceptance tests

1. Admin-only access: unauthenticated users and customer accounts cannot access email-sending controls or endpoints.
2. Sender identity: connect `vanmanltd052@gmail.com`; confirm the admin UI shows this exact account.
3. Wrong account: connect another Google account and confirm sending is blocked with a reconnect message.
4. Controlled test: send one admin-approved test message to an address controlled by the Vanman owner.
5. Evidence: confirm the message appears in Gmail Sent and a send event is recorded in Vanman. Record Gmail API acceptance accurately; do not claim inbox delivery based only on the API response.
6. Permission: recipients without documented opt-in, with unknown permission, or opted out are blocked from marketing sends.
7. Duplicate protection: repeated submission of the same send action cannot create a duplicate message.
8. Failure handling: expired/revoked OAuth credentials and provider errors fail safely, do not expose secrets, and do not trigger blind automatic retries.
9. Regression: existing customer verification and transactional notification flows remain safe when Gmail is disconnected.

## Deployment boundary

This document does not change runtime code, Render environment variables, Google Cloud settings, OAuth consent, or the mailbox. It does not send an email. After the implementation PR is merged and deployed, the owner must complete the Google OAuth connection and the controlled-send acceptance test above before Vanman marks Gmail as connected and operational.
