# Vanman comprehensive verification runbook

This runbook distinguishes automated evidence from checks that require a real authenticated account or an external provider. A green GitHub workflow is not, by itself, proof that production payments, inbox delivery, access control, or backups work.

## Automated checks

Run the **Vanman comprehensive verification** GitHub Actions workflow. Pull requests and pushes to `main` run:

- Python compilation for the Vanman V2 application and live smoke script.
- Existing Vanman V2 unit tests.
- Disposable PostgreSQL customer-journey tests for CRM and the four suite products, including create/read/update and committed persistence.
- Customer portal regression tests.
- A JUnit test report artifact.

The database is created inside the GitHub Actions job. The workflow does not receive the production Supabase URL, Paystack secret, Gemini key, Brevo key, or customer data.

For live public checks, manually dispatch the workflow with **run_live_smoke** enabled. The smoke script is GET-only and checks health/readiness, the public homepage/catalogue, the five approved product pages, retired routes, sitemap/robots metadata, and basic security headers. It does not sign in, submit forms, send email, create orders, or charge a payment method.

## Authenticated and provider checks still requiring an operator

Record each item as PASS only after observing the actual result. Use Paystack Test Mode and test identities where supported. Never use a real customer card or production payment to create test evidence.

| Area | Verification | Pass evidence |
|---|---|---|
| Workspace access | Owner can open owner-only plan management; member receives 403/denial | Capture role and observed result for both accounts |
| Workspace isolation | Member in workspace B cannot read workspace A CRM contacts, tickets, files, or suite records; can read own records | Two test workspaces and cross-workspace denial evidence |
| Five products | Authenticated user creates, reads, updates and reopens records in CRM, WorkflowGenius, CommercePilot, SupportBot and ProfitPilot | Each journey succeeds and records persist after a fresh request |
| Paystack one-time | Test card payment is verified only after signed webhook; invalid signature is rejected | Test reference, paid order state and successful webhook event |
| Paystack recurring | Starter, Growth and Scale test-mode checkout; subscription creation; invoice/charge success; failed invoice/grace; non-renewal/cancellation | Checkout reference plus matching billing row and lifecycle events |
| M-Pesa | One-time test-mode STK flow completes or provider returns a documented test result | Test reference and final provider/order status; M-Pesa is not recurring |
| Tier entitlements | Confirm tier change grants only the explicitly approved capabilities and downgrade/grace expiry removes access correctly | Authenticated route/API checks for each tier and status |
| Gemini delivery | Paid test order produces an output, delivery record and customer-visible artifact exactly once | Order, delivery-job and generated-artifact evidence |
| Brevo | Trigger an allowed test notification and verify it arrives in the intended inbox | Provider accepted status plus actual inbox receipt |
| Backups | Export a fresh database backup, restore it into a separate disposable database, compare schema and selected row counts | Backup timestamp, restore log and comparison; never restore over production |
| Security | Confirm no secret appears in logs or responses; RLS remains enabled; server-only tables remain inaccessible to anon/authenticated roles | Read-only security review and policy/privilege evidence |
| Performance | Exercise public pages and representative authenticated pages under a documented small load | Response-time/error summary and Render resource observations |

## Important boundaries and known limitations

- Existing isolated PostgreSQL tests are not a substitute for live authenticated browser journeys.
- The live smoke test is read-only and cannot verify authenticated user flows.
- Paystack recurring subscriptions are card-based. Kenya M-Pesa is a one-time payment/manual-renewal path, not recurring billing.
- A successful checkout page load is not a successful subscription. The signed webhook and resulting active subscription row must agree.
- Workspace tier billing and product entitlements are separate until explicit entitlement mapping and enforcement are implemented and verified. Do not infer that all five products are unlocked merely because a workspace billing row is active.
- Brevo provider acceptance is not proof of inbox delivery.
- A database dump is not a verified backup until it has been restored and checked in a separate disposable database.
- Do not place production secrets in workflow files, test fixtures, artifacts, or logs.

## Completion rule

Call the verification complete only when all automated jobs are green **and** every applicable operator/provider row above has evidence. Mark unavailable provider or production checks as BLOCKED/NOT RUN, never PASS by assumption.


## Disposable backup/restore rehearsal

The comprehensive CI workflow also creates a small marker table in its disposable PostgreSQL source database, exports a custom-format dump, restores it into a separately named disposable target database, and verifies the marker row. The helper script refuses source/target database names that do not identify test, CI, integration, or restore databases, requires both database hosts to be loopback addresses, and refuses to use the same database for both sides.

This validates the dump/restore procedure in CI; it does **not** create or verify a backup of the live Supabase production project. Production backup retention and an actual restore into a separate managed test project remain launch-operator tasks. Never point the restore target at production.
