# Vanman Business OS — Product Rebuild Specification

## Purpose

Vanman Business OS is a multi-tenant business operations platform. A customer creates an account, creates or joins an organisation workspace, selects an available subscription or product, and operates their business from role-aware dashboards.

This specification describes the target product experience and the acceptance gates for the staged rebrand. It does not claim that every described capability is already implemented.

## Brand and design system

- Product name: Vanman Business OS.
- Visual direction: dark charcoal/navy surfaces, bright emerald primary actions, high-contrast text, restrained borders and consistent spacing.
- Responsive from small mobile screens through desktop.
- Shared typography, navigation, buttons, forms, tables, cards, empty states, alerts and loading states.
- Keyboard-visible focus, semantic headings, accessible labels, reduced-motion support and readable contrast.
- Avoid fake metrics, sample customers or fabricated transaction history in production views.

## Application surfaces

### Public website
- Explain the platform and its product divisions.
- Show product capabilities, availability and scope accurately.
- Publish plan pricing and what each plan includes.
- Provide registration, sign-in, trust, privacy, support and documentation routes.
- Clearly distinguish product enquiries from paid subscriptions and active entitlements.

### Customer application
- Organisation/workspace switcher for users who belong to multiple workspaces.
- Overview with real workspace-scoped KPIs, recent activity and tasks.
- Product hub showing enabled, unavailable and requestable products.
- Dedicated product workspaces with contextual navigation.
- Subscription status, invoices/payment history, renewal date and upgrade/cancellation actions.
- Team, role, security, notifications, data export and account settings.
- Mobile-friendly tables and forms.

### Administrator application
- Separate, server-protected administrator routes.
- Customer and workspace lookup, subscription/payment oversight, product availability, support operations, system health, integration status and audit events.
- Never display raw credentials, access tokens or unrestricted webhook payloads.
- Administrative actions must be permission-checked and audit logged.

## Subscription and entitlement requirements

- Published plan tiers: Starter (KSh 1,000/month), Growth (KSh 2,500/month), Scale (KSh 5,000/month), and Enterprise (custom).
- Paystack is the payment provider. Do not introduce Stripe.
- Verify webhook signatures and payment status on the server before activating entitlements.
- Checkout return/redirect alone must never mark a subscription as paid.
- Process webhook events idempotently; repeated events must not duplicate subscriptions, receipts or deliveries.
- Enforce entitlements on the server for every protected page, API and background operation.
- Keep account, billing-management, support and data-export routes reachable when a subscription expires, with access restricted to the permitted recovery actions.
- Distinguish card recurring authorisation from M-Pesa renewal requests. Do not promise automatic M-Pesa charging where reusable authorisation is unavailable.
- Provide clear pending, active, past-due, cancelled and expired states.

## Core product capability specifications

### CRM & Sales
- Company and contact records, lead source, pipeline stages, ownership and notes.
- Follow-up tasks, reminders, appointments, quotations and proposal status.
- Customer interaction history and conversion reporting.
- Workspace-level ownership and permission checks on every operation.

### Finance
- Income, expenses, budgets, invoices, payment references and reconciliation.
- Approval trail and downloadable period reports.
- Clearly distinguish recorded cash movement from forecasts and unpaid invoices.
- Do not represent the product as regulated accounting or tax advice.

### Projects & Operations
- Projects, task assignments, due dates, priorities, dependencies and completion status.
- Inventory records and movement history where the subscribed product supports them.
- Procurement requests, operational approvals and audit history.

### Desk & Support
- Ticket intake, category, priority, assignment, status and escalation.
- Customer-visible conversation history and internal-only notes.
- Knowledge references and human handoff.
- Do not enable autonomous customer-facing AI responses without grounding and safety tests.

### Analytics
- Workspace-scoped metrics with date filters and CSV export.
- Source-aware reports that explain how each metric is calculated.
- Forecasts must label assumptions and must not be presented as realised revenue.

### AI & Automation
- Gemini as the only AI provider for this product.
- Workflow triggers, conditions, steps, approvals, retries and execution history.
- Human confirmation for sensitive external actions.
- Rate limits, usage controls, safe failure handling and audit records.
- Never claim a workflow ran unless execution evidence exists.

### CyberShield AI
- Explicitly authorised website security assessments only.
- Safe passive checks by default, scope confirmation and rate limiting.
- Findings with severity, evidence, remediation guidance and scan timestamps.
- No unauthorised exploitation or destructive testing.

### Connect & Developer
- API key creation, display-once handling, revocation and rotation.
- Scoped permissions, usage limits, webhook signing and delivery logs.
- Keep API key management reachable for revocation even when paid access expires.

## Workspace roles

Supported roles: Owner, Administrator, Manager, Accountant, Sales Representative, Support Agent, Employee and Read-only Viewer.

- Owner controls workspace ownership and role grants.
- Administrators manage permitted workspace operations but cannot take ownership.
- Accountants receive finance permissions without broad administrative access.
- Sales and support roles receive scoped operational access.
- Employees receive only assigned operational permissions.
- Read-only viewers cannot mutate records.
- Membership removal must not delete the underlying user or their memberships in other workspaces.

## Data protection and operations

- Preserve existing customer accounts, workspace memberships, payment/subscription records, uploaded files and audit history during the redesign.
- Tenant isolation enforced by server-side workspace scoping and database row-level security where applicable.
- Validate CSRF, authentication, authorization, input sizes and upload types.
- Apply rate limits to authentication, payment, AI and API endpoints.
- Keep secrets in environment variables; never commit them.
- Provide customer export and account closure workflows with retention/legal holds handled explicitly.
- Maintain encrypted backups and prove restoration in an isolated target before claiming backup readiness.
- Keep logs free of passwords, tokens, full payment credentials and sensitive personal data.

## Notifications

- Brevo for transactional email and in-app notifications for workspace events.
- Delivery status must distinguish queued, sent, delivered and failed where provider evidence is available.
- Idempotency keys prevent duplicate notifications.
- Failed notifications must be observable and safely retryable.

## Release acceptance gates

1. All required GitHub checks pass on every PR.
2. Public pages render on desktop and mobile without broken routes.
3. Registration, sign-in, sign-out and password recovery work without exposing administrator access.
4. Checkout is tested in Paystack test mode; no real customer is charged during release tests.
5. Verified webhook events activate entitlements once; invalid/replayed events do not.
6. Expired and unpaid workspaces retain account recovery, billing and data export access but cannot use paid features.
7. All eight roles are tested against positive and negative permission cases.
8. Cross-workspace data isolation tests pass for reads, writes, exports and background jobs.
9. Product workflows are tested with authenticated test workspaces and non-production data.
10. Backup restoration, security checks, performance checks and deployment health are independently verified.

## Rollout and destructive-change policy

- Replace old presentation and redundant routes incrementally through reviewable PRs.
- Do not delete production data, user accounts, payments, subscriptions, files, workspace memberships or audit records as part of a visual rebuild.
- Do not merge failing checks.
- Deploy only after the merged commit is verified and monitor health and application logs after deployment.
- Record unverified capabilities as pending; do not report a 100% launch state without evidence.
