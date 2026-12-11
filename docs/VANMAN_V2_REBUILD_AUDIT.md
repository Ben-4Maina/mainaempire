# Vanman V2 rebuild — repository audit and safe starting point

**Audit date:** 11 December 2026  
**Repository:** `Ben-4Maina/mainaempire`  
**Baseline branch:** `main`  
**Baseline commit:** `e73e5c9999826bd517960ed1704347799e61e378`  
**Working branch:** `vanman-v2-foundation`

## 1. What is present

The repository contains an existing Flask application under `maina_empire_online/`, not a blank Next.js project. The application entry point is `app.py` and the deployment configuration is `render.yaml`.

The current application includes:
- Flask, Flask-SQLAlchemy, Flask-Login, CSRF protection and rate limiting.
- A SQL database configuration that supports SQLite locally and PostgreSQL when configured.
- Customer and administrator interfaces, business operations records, customer support and order-related workflows.
- Separate research-store configuration.
- A set of service modules for sales, SaaS workspace, business operations and automatic delivery.
- Existing HTML templates and static CSS/JavaScript.
- Supabase migration material for a CyberShield AI feature.
- Python tests covering identity, customer journeys, workspace isolation, delivery, integration readiness and database safety.

## 2. Important deployment and product facts

The checked-in launch-status document describes the public site as an enquiry-led soft launch. It explicitly says that full production readiness has not been established for Gmail OAuth, production M-Pesa, automatic fulfilment, database restore, monitoring and customer account verification.

The product roadmap describes a Vanman Business OS slice with storefront, booking requests, support inbox, follow-up tasks, loyalty ledger and analytics. It also lists important items as deferred, including recurring M-Pesa billing, automated outbound messaging, advanced inventory and payroll. These are documented implementation claims, not independently verified live tests.

The current stack is Flask + server-rendered templates + SQLAlchemy. The current Render blueprint provisions a Python web service and PostgreSQL database. Do not assume a Next.js/Supabase replacement can be dropped into this deployment without an explicit migration.

## 3. Safety rules for the rebuild

1. Keep `main` unchanged while discovery and implementation proceed on `vanman-v2-foundation`.
2. Do not delete, overwrite or migrate the live application or production database as part of the initial rebuild.
3. Do not run destructive tests against a configured production database. Existing tests include destructive table recreation guarded by a test-database check; preserve and strengthen that protection.
4. Never commit credentials, OAuth tokens, payment secrets, customer exports or database dumps.
5. Require human approval for production migrations, payment/refund/payout actions, customer-wide messaging, account suspension and destructive operations.
6. Treat a feature as complete only after automated tests and deployed end-to-end verification. A route, UI control or readiness document alone is not proof.

## 4. Recommended target architecture

Use a modular monolith first, with clear boundaries and one shared identity, tenancy, audit and billing foundation. The target can evolve without prematurely creating ten independently deployed services.

Shared platform modules:
- Identity, sessions, owner/staff roles and tenant/workspace membership.
- Tenant-scoped data access and permission checks.
- Product catalogue, plans, subscriptions, orders, invoices and payment records.
- Audit events and a human approval queue.
- Notifications and integration/webhook registry.
- AI provider gateway with server-side secret handling.
- Workflow execution with idempotency, retries, observability and approval gates.
- Feature flags and per-division entitlements.

Division modules should use shared platform capabilities rather than duplicate users, billing, customer records or automation logic.

## 5. First implementation sequence

### Stage A — finish discovery
- Inventory all routes, models, templates, background workers, migrations and tests.
- Map each existing feature to the ten Vanman divisions and the planned product catalogue.
- Identify duplicate or overlapping modules and define a canonical owner for each capability.
- Review database schema, tenant boundaries, role checks, secrets handling and migration history.
- Record the live deployment's actual service configuration separately from repository assumptions.

### Stage B — establish a safe foundation
- Add a tested tenant/workspace authorization boundary where gaps exist.
- Standardize audit events for privileged actions.
- Add approval records and explicit states for actions awaiting owner review.
- Add a provider abstraction for payments, email and AI without claiming providers are connected.
- Add feature flags so incomplete divisions remain unavailable to customers.

### Stage C — build and verify commercial modules
Prioritize the smallest revenue-capable modules first: customer CRM, quotations/invoicing, booking, business websites and AI automation services. Expand the remaining product groups after shared identity, billing, security and support foundations are stable.

### Stage D — release safely
- Run the full test suite on an isolated test database.
- Review tenant-isolation and authorization tests.
- Test backup and restore against an isolated database.
- Test provider callbacks, duplicate events, failures and retries in sandbox.
- Deploy to a separate preview/staging service first.
- Promote to production only after owner approval and a documented rollback plan.

## 6. Current status

- [x] GitHub repository connection verified.
- [x] Existing repository and application entry point located.
- [x] Baseline branch and commit recorded.
- [x] Isolated rebuild branch created.
- [ ] Full route/model/template/migration inventory completed.
- [ ] Security and tenant-isolation review completed.
- [ ] Target platform foundation implemented.
- [ ] Automated tests executed in an isolated environment.
- [ ] Preview deployment verified.
- [ ] Production migration approved and completed.

**This audit is a repository-based starting point, not a production security certification or a claim that the planned products are complete.**
