# Gmail OAuth and test-email acceptance checklist

This checklist completes the Gmail work that configuration checks cannot prove.
Do not place OAuth client secrets, access tokens, refresh tokens or encryption
keys in GitHub, tickets, screenshots or chat.

## Before authorisation

- [ ] In Google Cloud, select the project used by Maina Empire.
- [ ] Enable the Gmail API.
- [ ] Configure the OAuth consent screen and add the administrator as a test
      user if the application is still in testing mode.
- [ ] Use a Web application OAuth client.
- [ ] Add this exact authorised redirect URI:
      https://mainaempire.onrender.com/sales-intelligence/gmail/callback
- [ ] In Render, confirm GMAIL_OAUTH_CLIENT_JSON contains the client JSON,
      GMAIL_OAUTH_REDIRECT_URI matches the URI above, and
      GMAIL_TOKEN_ENCRYPTION_KEY is a valid Fernet key.
- [ ] Deploy the version containing the Gmail OAuth routes.

## Complete OAuth on the live website

1. Sign in using the Maina Empire administrator account.
2. Open Sales Intelligence.
3. Choose the Gmail connect action (route:
   /sales-intelligence/gmail/connect).
4. Review Google's consent screen and authorise the requested compose/send
   scopes only if they are appropriate.
5. Confirm the browser returns to Sales Intelligence with a success message.
6. Confirm /admin/integrations/status still returns no secret or token values.

## Send one controlled test

- [ ] Create a test prospect using an email address you control.
- [ ] Record explicit permission for the test recipient; do not use an
      unsuspecting third party.
- [ ] Create a draft with a clear subject such as "Maina Empire Gmail test".
- [ ] Trigger the existing explicit admin send action once.
- [ ] Confirm the application records a SENT event and Gmail returns a message
      identifier.
- [ ] Check the controlled recipient mailbox, including spam, for receipt.
- [ ] Confirm unsubscribe and suppression handling remain available.

A Gmail API success confirms Google accepted the submission; it does not
guarantee inbox placement or that the recipient read the message. Do not retry
a timed-out send blindly: inspect the event and Gmail Sent folder first.

## Evidence to record (never record credentials)

Date/time, Render deployment commit, connected Gmail address, test recipient
owned by the operator, Gmail API acceptance result, message ID, inbox receipt
result, and any redacted error status.

## Stop conditions

Stop and investigate if OAuth state validation fails, redirect URIs differ,
token encryption fails, the sender account is unexpected, the recipient has
not opted in, or the application reports a duplicate send.
