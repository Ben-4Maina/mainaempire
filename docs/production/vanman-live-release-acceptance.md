# Vanman production verification and release gates

This checklist is the operational acceptance plan for the live Vanman deployment. A successful Render deployment or HTTP 200 response confirms only that a route responded; it does not prove that a customer journey, payment, or fulfilment completed correctly.

## 1. Deployment and static assets

- [ ] Confirm the latest deployment completed and the service remains healthy after restart.
- [ ] Confirm the homepage returns HTTP 200.
- [ ] Confirm the CSS and JavaScript assets return non-empty content with the correct content types.
- [ ] Confirm the browser favicon exists and returns HTTP 200 (or remove the broken reference).
- [ ] Check browser console and network requests for missing assets and uncaught errors.
- [ ] Confirm the application binds to the Render-provided port and uses one configured production worker appropriate to the instance size.
- [ ] Review logs for repeated worker exits, out-of-memory kills, tracebacks, and restart loops.

## 2. Authentication and access control

- [ ] Verify the administrator can sign in using the configured production credentials.
- [ ] Verify invalid admin credentials are rejected and protected admin routes redirect unauthenticated visitors.
- [ ] Verify an authenticated admin can access operations, delivery, and monitoring pages.
- [ ] Verify customer registration, login, logout, and session persistence.
- [ ] Verify customers cannot access admin routes or another customer's records.
- [ ] Verify session cookies use secure production settings and state-changing forms have CSRF protection.

## 3. Customer-to-service acceptance journey

Use dedicated test accounts and a clearly identified test request. Do not use a real customer's personal data.

- [ ] Register a test customer.
- [ ] Sign in and submit a service request.
- [ ] Confirm the request appears in the admin operations queue.
- [ ] Admin reviews the request, confirms scope and price, and records the correct status.
- [ ] Confirm the customer sees accurate status updates in their own portal.
- [ ] Confirm the request is not marked paid merely because a browser form or client request says it is paid.

## 4. Payment safety

- [ ] Keep paid delivery disabled until a trusted payment-provider confirmation is verified.
- [ ] Verify M-Pesa callbacks using the provider's documented verification mechanism and configured credentials.
- [ ] Reject invalid, duplicated, replayed, or mismatched payment callbacks.
- [ ] Match the provider transaction reference, amount, currency, and order/request identifier.
- [ ] Record payment state changes in an auditable transaction record.
- [ ] Test pending, failed, cancelled, duplicated, and successful payment scenarios in sandbox.
- [ ] Do not claim production M-Pesa readiness until Safaricom production credentials and a controlled live transaction are verified.

## 5. Automatic delivery and customer receipt

- [ ] Confirm only eligible, verified-paid requests can enter the automatic delivery queue.
- [ ] Ensure repeated clicks, retries, and worker restarts cannot create duplicate deliveries.
- [ ] Confirm each delivery has a durable status and an auditable event history.
- [ ] Confirm the worker retries transient failures safely and exposes permanent failures for admin action.
- [ ] Confirm the customer can see delivery progress without seeing another customer's information.
- [ ] Confirm completion requires the expected deliverable or handover evidence.
- [ ] Confirm the customer receives a receipt/notification only after delivery is actually completed.
- [ ] Test a failed delivery and verify it is visible to the admin and does not falsely show as completed.

Automatic fulfilment is service-specific. Digital deliverables may be generated and made available by the application when the relevant integration is implemented. Physical logistics, third-party work, advertising publication, and other external actions require their own authorised provider/operator integration and must not be represented as automatically completed without evidence.

## 6. Gmail and external integrations

- [ ] Complete Google OAuth using the exact live redirect URI registered in Google Cloud.
- [ ] Verify OAuth consent and token storage using the configured encryption key.
- [ ] Send one controlled test message to an authorised test mailbox.
- [ ] Verify unknown, unsubscribed, and opted-out contacts remain blocked from marketing sends.
- [ ] Keep Gmail integration marked unconfigured until the controlled test succeeds.
- [ ] Keep Gemini and other external AI integrations separately health-checked; report provider errors honestly.

## 7. Database and recovery

- [ ] Confirm the production database URL points to the intended persistent database.
- [ ] Confirm schema migrations complete without destructive recreation of production tables.
- [ ] Confirm backups are configured and the latest backup is available.
- [ ] Restore a backup into an isolated test database and verify key records.
- [ ] Ensure automated tests refuse to run destructive fixtures against production databases.
- [ ] Verify customer and payment records survive an application restart and redeployment.

## 8. Monitoring and release decision

- [ ] Admin monitoring shows service health, failed jobs, pending deliveries, payment exceptions, and integration status.
- [ ] Errors are logged without exposing passwords, access tokens, payment secrets, or customer-sensitive data.
- [ ] Verify the health endpoint reports dependency status accurately and does not expose secrets.
- [ ] Run the automated test suite against a disposable test database.
- [ ] Complete the live acceptance journey above and retain evidence of each result.

## Release status rules

- **Deployed:** Render reports the service live and the homepage responds.
- **Application smoke-tested:** key routes and static assets respond correctly.
- **Customer journey verified:** a dedicated test customer completes the request workflow.
- **Payment verified:** provider-confirmed sandbox/live payment is matched to the correct request.
- **Delivery verified:** the correct deliverable is made available and customer receipt is confirmed.
- **Production-ready:** all required gates for the services being sold have evidence, monitoring, recovery, and support procedures.

Never mark a gate complete based solely on a page loading or a route returning HTTP 200. Record blockers and evidence separately.
