# Vanman Platform V2 — clean rebuild

## What this replaces

V2 is a clean Supabase-first platform, separate from the legacy Flask/SQLite/PostgreSQL application. It does not import the old Flask models or rely on the old integer customer IDs. The current production application is not modified by this branch.

## Architecture

- **Web application:** Flask, served with `gunicorn vanman_v2.app:app`.
- **Identity:** Supabase Auth email/password. The server validates sessions with Supabase Auth and refreshes expired access tokens.
- **Database:** Supabase PostgreSQL using a server-only connection URI. Normal workspace reads and writes run under the PostgreSQL `authenticated` role with JWT claims set so row-level security is enforced.
- **Tenant model:** one workspace per new account by default, with workspace invitations, member/manager roles, workspace switching and workspace-scoped CRM, tickets, files, orders, subscriptions and reporting.
- **File storage:** private Supabase Storage bucket with workspace-member-only object policies and a 10 MB allow-listed upload limit.
- **Developer API:** bearer API keys stored as SHA-256 hashes, revocation, workspace/contacts/orders endpoints, and a 120-request-per-minute per-key limit.
- **Subscription access:** CRM, Desk & Cloud, Analytics and Connect & Developer routes are gated by an active product entitlement. One-time purchases grant permanent entitlement; monthly purchases grant one month and require manual renewal. Automatic recurring Paystack billing is not implemented.
- **Payments:** Paystack Checkout for cards and Paystack Charge API for Kenyan M-PESA STK push. Amounts are sourced from server-side order quotes; the browser cannot set an amount.
- **Fulfilment:** a separate worker claims queued jobs using `FOR UPDATE SKIP LOCKED` and generates Maina-AI deliverables through the OpenAI Responses API. Missing AI configuration sends work to manual review; it is never marked delivered.
- **Platform owner:** the administrator console is enabled only for the email configured in `VANMAN_ADMIN_EMAIL`.

## Database

The V2 tables are prefixed with `v2_` to keep the new schema clearly separated. They include profiles, workspaces, workspace members/invitations, private file metadata, products, subscriptions, service orders, payment transactions, delivery jobs, CRM contacts/deals, Desk tickets/messages, analytics events, developer apps/API keys/request events, audit events and webhook events.

RLS is enabled across all V2 tables. Client access to API-key hashes and webhook event payloads is explicitly denied. Payment and fulfilment rows are read-only to customers. Trusted server routes and workers perform privileged writes after validating the authenticated user, order ownership, payment signature, amount and currency.

The schema was applied to the connected Supabase project. The earlier experimental bridge tables created during the initial investigation were empty and have been removed. No customer records were migrated.

## Render configuration

Set the web service root directory to `maina_empire_online` and use:

```sh
gunicorn vanman_v2.app:app
```

Create a separate background worker using the same repository, branch, root directory and build command, with start command:

```sh
python -m vanman_v2.worker
```

Do not deploy the worker until the web service is configured and the OpenAI model has been tested. Once the private Render environment variables are set, run `python -m vanman_v2.worker --self-test` from the app root to verify the OpenAI API key/model without claiming or processing a customer delivery.

## Environment variables

Set these as private Render environment variables (never in GitHub or browser code):

| Name | Purpose |
|---|---|
| `SECRET_KEY` | Flask session signing key; use a strong random value |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_ANON_KEY` | Supabase publishable/anon key used for Auth requests |
| `SUPABASE_DB_URL` | Supabase PostgreSQL connection URI |
| `VANMAN_ADMIN_EMAIL` | Email address of the platform owner account |
| `PAYSTACK_SECRET_KEY` | Paystack test key initially, live key only after acceptance |
| `PAYSTACK_WEBHOOK_SECRET` | Paystack webhook signing secret (`whsec_...`) |
| `OPENAI_API_KEY` | OpenAI API key; keep it private |
| `OPENAI_MODEL` | `gpt-6.2-sol` is the selected general-purpose Responses API model; verify access with the API key |

Do not change the legacy service's existing `DATABASE_URL` while it is still serving production traffic.

## Payment safety

- Paystack requests are server-to-server over HTTPS.
- M-PESA phone numbers are normalized and validated as Kenyan numbers.
- Payment attempts are persisted before calling Paystack to avoid a webhook arriving before its local reference exists.
- New `Paystack-Signature` webhooks are verified against the raw body, timestamp (300-second window), and webhook signing secret. The legacy `X-Paystack-Signature` is accepted only when the new header is absent.
- The webhook checks event type, payment status, reference, KES currency and exact amount before changing an order.
- Duplicate successful webhooks are idempotent.
- Orders are not fulfilled from a browser redirect or initial gateway response.

## Product catalogue and pricing

Four SaaS products and four Maina-AI service products are seeded. Prices intentionally remain unset: the platform owner must enter approved prices in the admin console before payment can be taken. Customers can still submit requests and receive a quote. Maina-AI products are configured for automatic OpenAI fulfilment after a verified payment; the worker returns a draft and identifies assumptions rather than inventing business facts.

## Current limitations / launch gates

- This PR is a first V2 foundation, not a completed enterprise SaaS suite.
- The live Render service has not been switched to V2.
- Supabase Auth email confirmation, the Auth redirect URL, and the V2 environment variables still need configuration.
- The web app and worker need a clean build, route tests and a sandbox signup/order/payment/webhook/delivery test.
- The owner must set approved product prices and the correct admin email.
- The developer API currently exposes workspace profile, contacts (list/create) and recent orders; additional CRUD resources, webhooks, richer analytics and full subscription renewal flows remain follow-on work.
- Team invitations generate secure, expiring links that an owner/manager must share with the invited person; outbound invitation email delivery is not configured.
- Private files are limited to PDF, PNG, JPG, TXT, CSV, DOCX and XLSX up to 10 MB each.
- No production payment can be processed until Paystack test webhooks pass end-to-end verification.
