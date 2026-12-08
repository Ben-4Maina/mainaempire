# Vanman Global & Enterprise Expansion Programme

**Status:** Approved strategic direction; implementation is staged and subject to funding, customer demand, legal review and release gates.
**Owner platform:** Vanman V2
**Group divisions:** Maina-AI, Vanguard Logistics, Vanman Business OS, Marketing, CyberShield AI, Subsidiary Portfolio.

This programme integrates the international expansion initiatives into the Vanman group operating strategy. It does not represent a claim that proposed infrastructure, integrations, certifications, partnerships, funding or legal entities already exist.

## 1. Product and technical programme

### 1.1 Multi-region billing
- Keep Paystack as the first African payment integration, including supported M-Pesa/card flows.
- Evaluate one international billing provider (Stripe, Paddle or Lemon Squeezy) after eligibility, merchant-of-record, tax, fees and supported-country review.
- Implement a provider-neutral billing abstraction, signed webhook verification, idempotent event processing, subscription lifecycle state and auditable workspace provisioning.
- Never provision paid entitlements from a browser redirect alone; require verified server-side payment/subscription events.
- Gate live payments behind sandbox acceptance tests, refund/cancellation handling and reconciliation.

### 1.2 Custom domains and cloud infrastructure
- Establish a Vanman-owned .com or .ai domain and business email after domain selection and ownership verification.
- Plan custom domains for products and partner tenants with automated DNS/TLS lifecycle management.
- Retain the current low-cost deployment while validating demand. Evaluate AWS/GCP only with an approved budget, migration plan, recovery objectives and rollback plan.
- Define automated backups, restore drills, monitoring, alerting, secrets management and deployment rollback before migration.

### 1.3 Enterprise security and compliance
- Enforce least-privilege Supabase RLS and tenant-isolation tests for every customer-owned table.
- Maintain immutable or tamper-evident audit records for privileged and sensitive actions.
- Establish SOC 2 Type I readiness controls and evidence collection; do not claim certification until an independent audit is completed.
- Complete GDPR applicability assessment, privacy notices, data-subject request workflows, retention/deletion controls and DPAs where required.
- Establish incident response, vulnerability management, access reviews, vendor risk review and disaster recovery procedures.

### 1.4 Proprietary data and deep integrations
Prioritise secure, consent-based integrations by customer value:
1. WhatsApp Business Platform for approved customer communications.
2. M-Pesa and payment reconciliation.
3. CRM and ERP connectors.
4. Email/calendar providers.
5. DNS/security providers for explicitly authorised domain remediation.

Use scoped OAuth/API credentials, tenant-bound connection records, encrypted secret storage, webhook signature validation, rate limits, audit trails and revocation. Security remediation must require verified domain ownership, explicit authorisation, previews and approval before changes.

### 1.5 White-label multi-tenancy
- Extend tenant model with partner/agency accounts, tenant branding, verified custom domains and client workspaces.
- Enforce partner-to-client boundaries in database policies and server-side authorization.
- Add wholesale plans, reseller entitlements, usage reporting, partner onboarding and support delegation.
- Initial candidates: SupportBot AI, CyberShield AI and EstateFlow AI.
- Do not launch reseller billing until tenant isolation, custom-domain verification, support boundaries and subscription lifecycle tests pass.

## 2. Corporate, legal and financial programme

### 2.1 International holding structure
Evaluate Delaware C-Corp, UK and UAE structures with qualified Kenyan and destination-jurisdiction legal and tax advisers. Compare ownership of Vanman Kenya, IP assignment/licensing, transfer pricing, tax residence, reporting obligations, investor preferences and operating costs before incorporation. No entity is assumed to exist until legally registered.

### 2.2 Institutional fundraising
Aspirational fundraising range: USD 15M–25M+ (illustrative KSh equivalent varies with FX). This is a target for evaluation, not committed capital or a forecast. Prepare only after demonstrating:
- Repeatable acquisition and retention.
- Meaningful recurring revenue and month-over-month growth.
- Product-market fit and customer references.
- Gross margin, CAC, payback and churn evidence.
- Auditable financials, cap table, IP ownership and legal diligence.
- A credible hiring and capital deployment plan.

### 2.3 M&A / roll-up facility
Evaluate profitable agencies, logistics firms and IT service providers only after establishing acquisition criteria, valuation discipline, quality-of-earnings review, legal/tax diligence, customer concentration review, integration costs and post-close accountability. Any debt/equity financing requires board/investor approval and downside modelling.

## 3. Team and distribution programme

### 3.1 Leadership hires
Priority roles when revenue or financing supports them:
- Head of Global Sales / Go-to-Market with demonstrated US/UK/UAE B2B distribution experience.
- Lead Security & Infrastructure Engineer with production cloud, application security and compliance experience.

Recruitment gates must include role scorecards, references, measurable outcomes, compensation affordability and clear decision rights.

### 3.2 Agency reseller network
Aspirational target: 100+ international agency partners.
Indicative wholesale licence range: USD 500–2,000 per agency per month, subject to validated product value, support costs, margins and signed agreements. Treat this as a pricing hypothesis, not current revenue or contracted demand.
Build partner enablement, demo environments, onboarding, tiered permissions, billing, usage metering and support escalation before scaling recruitment.

### 3.3 Tier-1 and sovereign channel partners
Develop qualified partnership opportunities with banks, telecoms and regional IT integrators. Require security due diligence, procurement readiness, service-level commitments, data residency review, integration scope and commercial approval before making delivery commitments.

## 4. Division-level ownership

| Division | Expansion responsibility |
|---|---|
| Maina-AI | AI integrations, enterprise automation and approved business connectors |
| Vanguard Logistics | Logistics/ERP integrations, shipment data and partner workflows |
| Vanman Business OS | Tenant identity, billing abstraction, workspace provisioning and system of record |
| Marketing | Agency partner acquisition, reseller enablement and go-to-market |
| CyberShield AI | Defensive security checks, authorised remediation and security evidence |
| Subsidiary Portfolio | Holding-company evaluation, governance, acquisitions and group reporting |

## 5. Delivery phases and release gates

### Phase 0 — Stabilise current platform
Complete Paystack sandbox and webhook acceptance, account journeys, workspace isolation, backups/restore evidence, delivery workflow tests and product MVP boundaries.

### Phase 1 — Commercial foundation
Approve pricing, customer terms, privacy notices, domain ownership, business email and first international billing-provider feasibility assessment.

### Phase 2 — Enterprise foundations
Implement billing abstraction, audit evidence, RLS coverage, partner tenant model, integration credential vault and operational monitoring.

### Phase 3 — Distribution
Pilot white-label with a small number of agencies; measure activation, support burden, retention, margins and partner-sourced revenue before pursuing 100+.

### Phase 4 — Institutional readiness
Complete security/compliance readiness work, legal structure evaluation, financial reporting and enterprise procurement documentation.

### Phase 5 — Capital and inorganic growth
Pursue institutional fundraising and selective acquisitions only when traction, governance, valuation and integration capacity justify them.

## 6. Non-negotiable controls
- No paid infrastructure, cloud migration, domain purchase, hiring, acquisition or legal incorporation without explicit budget approval.
- No live payment launch before verified sandbox payments, signed webhooks, idempotency, refunds and reconciliation tests.
- No SOC 2 or GDPR compliance claims without appropriate evidence and legal review.
- No partner access to client data without tenant isolation and delegated-permission tests.
- No DNS/email/security changes without domain ownership verification and explicit customer authorisation.
- No revenue, partner, customer, funding or acquisition claims without documentary evidence.
- Preserve the current production system and use reviewed pull requests, automated tests, migration plans and rollback procedures.

## 7. Measures of progress
Track each initiative as **Planned → In development → Implemented → Tested → Production verified**. A merged PR or deployed page is not proof of a complete commercial capability. Each milestone must have an owner, acceptance criteria, evidence, cost and rollback plan.

---
**Vanman — Building Businesses. Creating Technology. Powering Global Growth.**
