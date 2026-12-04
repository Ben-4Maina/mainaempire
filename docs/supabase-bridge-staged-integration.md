# Vanman Supabase bridge — staged integration

## Current design

Vanman's production application currently uses Flask-Login and Flask-SQLAlchemy with integer IDs. Do **not** point `DATABASE_URL` at Supabase or migrate login to Supabase Auth as part of this bridge. The optional `supabase_bridge.py` uses a separate server-side SQLAlchemy engine, enabled only by `SUPABASE_DB_URL`.

The Supabase schema is an additional workspace/order/payment/delivery store. The additive migration `vanman_legacy_flask_identity_bridge` adds nullable legacy ID columns while retaining the UUID columns for a future, separately planned Auth migration.

## Environment

Set `SUPABASE_DB_URL` on the Render web service using Supabase's PostgreSQL connection URI. Keep the value private. Do not put it in GitHub, browser JavaScript, logs, or chat. Keep the existing `DATABASE_URL` unchanged.

## Important safety boundaries

- The bridge is not imported by the live Flask app and does not alter current request handling.
- Payment attempts start as `initiated`; this module never marks a payment successful.
- Delivery queue insertion requires a payment row with `status='success'` and a non-null `verified_at`.
- A verified provider webhook handler, signature validation, amount/currency/reference reconciliation, idempotency and a controlled sandbox test must be implemented before calling payment-to-delivery production-ready.
- Supabase RLS is enabled on the tables. This trusted server-side bridge must use a server-only PostgreSQL connection; never expose its credentials to customers.
- No existing customer, order or payment records have been copied. No legacy data is deleted or modified.
- The bridge module is groundwork only: it is not wired into the production Flask routes or background worker yet.

## Next release gates

1. Add a health diagnostic that reports configured/connected without returning secrets.
2. Add unit/integration tests against a disposable Supabase project or isolated schema.
3. Map customer and service records with stable idempotency keys.
4. Implement Paystack webhook verification and reconciliation.
5. Connect the verified-payment transition to the existing durable delivery worker.
6. Run an end-to-end sandbox order and inspect the customer-visible delivery result.
7. Only then consider enabling the integration for production.
