# Vanman V2 same-domain migration

## Goal
Make `https://mainaempire.onrender.com` the canonical public site while preserving the existing legacy application and its database. The V2 workspace is mounted at `/workspace` on the same Render service when explicitly enabled. The separate V2 Render service and Supabase database remain available as rollback sources during migration.

## What this change does
- Adds an opt-in WSGI mount for the existing V2 Flask application at `/workspace`.
- Keeps V2's Supabase Auth session in a separate, path-scoped cookie named `vanman_workspace_session`; it does not overwrite the legacy `session` cookie.
- Leaves legacy routes, `DATABASE_URL`, tables, customer records, orders, service requests and payment history untouched.
- Leaves V2's `SUPABASE_DB_URL` and tables untouched.
- Does not start the V2 workspace unless `VANMAN_ENABLE_V2_WORKSPACE=1` is configured on the main Render service.

## Important limitations before public launch
This is a safe same-domain integration step, not a completed identity or database consolidation.

1. **Separate sign-in remains:** legacy accounts use Flask-Login while V2 accounts use Supabase Auth. A customer may still need a separate V2 workspace account until an explicit, verified identity-linking migration is implemented. Do not claim single sign-on yet.
2. **Separate data stores remain:** legacy records stay in `DATABASE_URL`; workspace/product data stays in `SUPABASE_DB_URL`. No records are copied or deleted by this change.
3. **Billing remains separate:** V2 workspace subscriptions and legacy service/order payments are different ledgers. Do not infer that one payment unlocks the other system.
4. **Webhook endpoint changes when V2 is served on the main domain:** the V2 endpoint becomes `https://mainaempire.onrender.com/workspace/webhooks/paystack`. Keep the existing V2 webhook destination active until the new endpoint has passed signed test-event verification and a real, low-value payment verification.
5. **Worker safety:** V2's inline delivery worker is opt-in separately. Do not enable `VANMAN_INLINE_DELIVERY_WORKER=1` on the main service until duplicate-worker behaviour, Gemini credentials, Supabase connectivity and idempotent delivery have been checked.

## Main Render service configuration
On Render service `mainaempire`, preserve all existing variables and add/confirm the following before setting the mount flag:
- `VANMAN_ENABLE_V2_WORKSPACE=1`
- `SUPABASE_URL` — existing V2 Supabase project URL
- `SUPABASE_ANON_KEY` — Supabase anon/public key (never a service-role key)
- `SUPABASE_DB_URL` — V2 database connection URL
- `VANMAN_ADMIN_EMAIL=vanmanltd052@gmail.com`
- `GEMINI_API_KEY` — Gemini key used by V2 AI features
- `PAYSTACK_SECRET_KEY` — keep the existing live/test mode consistent with Paystack
- `PAYSTACK_WEBHOOK_SECRET` — Paystack signing secret, if configured for the selected webhook format
- `BREVO_API_KEY` — only if V2 email notifications are to be enabled

Do not paste secret values into GitHub, source files, issue comments or chat.

## Verification sequence
1. Deploy with the mount flag off first; verify `/healthz`, `/readyz`, homepage, legacy login and customer portal.
2. Add the V2 Supabase and integration environment variables to the main Render service. Keep the mount flag off while checking that the values are present and that the Supabase database can be reached from the main service.
3. Set `VANMAN_ENABLE_V2_WORKSPACE=1` and deploy.
4. Verify `/workspace/healthz` and `/workspace/readyz`, then open `/workspace/signup` and `/workspace/login`. Verify legacy `/login` still works and that its session cookie remains separate.
5. Verify paid and unpaid workspace access, role permissions, product entitlements, CRM, Desk, Analytics, Developer, suite workflows, approvals, notifications and AI using dedicated test accounts and test data.
6. Verify the new Paystack webhook endpoint using a signed test event. Confirm failed, pending and forged events never grant access; only verified successful events update the billing ledger.
7. Verify the delivery worker in a controlled test environment and prove idempotency before enabling it on the production web service.
8. Only after backups, restore testing and feature parity are proven should database consolidation, identity linking, old webhook removal or V2 service retirement be considered.

## Rollback
Set `VANMAN_ENABLE_V2_WORKSPACE=0` (or remove it) and redeploy the main service. The legacy site remains the root application. The separate V2 Render service and Supabase data are not deleted by this integration.
