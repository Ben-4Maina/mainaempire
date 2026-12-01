# Vanman PR #57 — Gmail and database recovery acceptance

This change documents the remaining external release gates for Gmail OAuth and production database recovery. It deliberately does not report either integration as complete until the live checks below have evidence.

## Gmail OAuth — exact production configuration

Canonical callback:

`https://mainaepire.onrender.com/sales-intelligence/gmail/callback`

1. In Render, open the Vanman web service environment and inspect `GMAIL_OAUTH_CLIENT_JSON`. Reveal it only locally. Record only the `client_id`; never copy the JSON, client secret, access token or refresh token into chat, GitHub, logs or screenshots.
2. In Google Cloud, open the OAuth client in the project that owns that exact client ID. Confirm the client ID matches Render character-for-character.
3. Add the canonical callback above to that same OAuth client under Authorized redirect URIs. Save the client.
4. Confirm Gmail API is enabled and the OAuth consent screen is configured for the account that will authorize the app. If the app is in Testing mode, add the intended mailbox as a test user or complete the applicable Google verification requirements.
5. In Render, confirm `VANMAN_PUBLIC_URL=https://mainaepire.onrender.com` and `GMAIL_OAUTH_REDIRECT_URI=https://mainaepire.onrender.com/sales-intelligence/gmail/callback`.
6. Confirm the Gmail token encryption key is valid. Do not rotate it after tokens have been stored unless a controlled reauthorization/migration is planned.
7. From the live admin account, complete OAuth consent with the intended business mailbox.
8. Confirm the app reports the expected connected mailbox. Send one controlled test email only to an address owned by the operator and verify delivery and the Sent copy.
9. Disconnect/revoke the test authorization if the account should not remain connected.

### Gmail acceptance evidence

- [ ] Render client ID matches the Google Cloud OAuth client ID.
- [ ] Canonical redirect URI is saved on that exact client.
- [ ] Consent completes without a Google policy or redirect error.
- [ ] Vanman shows the intended mailbox as connected.
- [ ] A controlled test email is accepted and visible in Sent.
- [ ] No credential or token value appears in logs or diagnostics.

A configured environment variable or a passing mocked OAuth test is not proof of a live OAuth connection.

## Production database backup and restore

Use Render's PostgreSQL backup/recovery controls. Do not implement an application route that dumps the production database or exposes backup files.

1. Confirm the production database and its plan in Render.
2. Confirm a recent successful backup/recovery point and understand its retention window.
3. Create an isolated temporary recovery target. Never restore over the live database to test recovery.
4. Restore the selected backup to that isolated target using the provider-supported procedure.
5. Verify expected schema tables and representative record counts without exporting personal customer data.
6. Record timestamp, recovery point, target identifier, start/end time, outcome and operator. Keep connection strings and credentials out of the evidence.
7. Confirm the live service still points to the original production database, then securely remove the temporary target when no longer needed.

### Database acceptance evidence

- [ ] Recent production backup/recovery point exists.
- [ ] Restore completed to a separate non-production target.
- [ ] Required tables and plausible data were verified.
- [ ] Production database was not overwritten or modified by the test.
- [ ] Recovery evidence is recorded without secrets or personal data.

## Release gate

Do not mark Gmail or database recovery complete until the corresponding acceptance evidence is recorded. This document is an operator checklist, not a claim that the live external actions have already happened.
