# M-Pesa Daraja sandbox acceptance procedure

This is a manual provider test. Configuration presence is not proof of a
successful payment. Never add consumer secrets, passkeys or callback tokens to
GitHub or support messages.

## Sandbox configuration

In Render, confirm (without sharing values):

- MPESA_ENV is sandbox.
- MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET are the sandbox app credentials.
- MPESA_SHORTCODE is the Daraja sandbox test shortcode (commonly 174379).
- MPESA_PASSKEY is the matching sandbox passkey.
- The deployed callback URL is publicly reachable over HTTPS and matches the
  callback URL configured/used by the application.

Do not use a production phone number or real-money expectation for this test.

## Execute one sandbox payment

1. Deploy the code under test and confirm /readyz reports ready.
2. Sign in as a customer and open a service request with an approved quote.
3. Use a Daraja-supported sandbox test MSISDN and initiate the STK Push.
4. Record the CheckoutRequestID and MerchantRequestID from the application
   response (these identifiers are test evidence, not credentials).
5. Complete the sandbox prompt using the provider's documented test flow.
6. Inspect the callback result and server logs using redacted identifiers.
7. Confirm the application performs server-side STK Query verification before
   changing the payment state to paid/verified.
8. Confirm the customer and administrator views show the same verified state.

## Negative and resilience tests

- [ ] A browser-submitted "paid" value cannot mark an order paid.
- [ ] A callback with an unknown CheckoutRequestID is rejected or ignored.
- [ ] A callback reporting failure does not mark the request paid.
- [ ] A callback claiming success without successful server-side query does
      not mark the request paid.
- [ ] Replaying the same callback does not create duplicate payment records,
      notifications or fulfilment.
- [ ] A query timeout leaves the payment pending and safe to reconcile.
- [ ] Logs contain no consumer secret, passkey, access token or full phone number.

## Acceptance evidence

Record test date/time, deployed commit, sandbox environment, redacted request
IDs, STK Push response, callback receipt, STK Query result, final application
state and duplicate-callback result.

## Production is a separate milestone

Sandbox success does not enable real payments. Production requires Safaricom
merchant onboarding, production shortcode, production app credentials,
production passkey, approved callback configuration and a separately
controlled low-value production verification.
