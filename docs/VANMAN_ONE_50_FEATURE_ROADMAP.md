# Vanman One: 50-feature roadmap and subscription access model

## Product direction

Vanman One is one customer-facing business operating system with one sign-in, one organisation workspace, and role-scoped access. The previous five specialist modules remain as underlying capabilities and existing routes/data are preserved; they are no longer presented as five separately purchased public products in the customer navigation.

Customer-facing AI branding is **Vanman Intelligence**. The implementation provider remains a private infrastructure detail and is not shown in customer-facing pages. The client workspace must not expose owner administration routes or controls. Owner-only administration remains separately authenticated and authorised.

## Subscription stages

- **Starter — KSh 1,000/month:** essential CRM, finance and operations records, basic support and workspace overview.
- **Growth — KSh 2,500/month:** collaboration, deal rooms, workflow approvals, activity tools, inbound analytics and broader Intelligence assistance.
- **Scale — KSh 5,000/month:** advanced sales intelligence, finance guardrails, workflow automation, forecasting and integration capabilities.
- **Enterprise — custom:** custom objects, interface/schema builders, local-first deployment options and organisation-specific governance.

Tier assignments in the feature registry are minimum tiers, cumulative upward. The registry is the single catalogue source for upcoming route/API enforcement. A feature marked planned is not yet available simply because its tier includes it. Existing individual product subscriptions and historical records remain valid and are not silently migrated.

## 50 capability register

| # | Capability | Minimum tier | State |
|---:|---|---|---|
| 1 | Customer and company records | Starter | Existing |
| 2 | Lead and deal pipeline | Starter | Existing |
| 3 | Income and expense ledger | Starter | Existing |
| 4 | Product and stock movement ledger | Starter | Existing |
| 5 | Support tickets and knowledge records | Starter | Existing |
| 6 | Project and task records | Starter | Planned |
| 7 | Unified contact and deal timeline | Growth | Planned |
| 8 | Opt-in email and calendar sync | Growth | Planned |
| 9 | Consent-based browser click-to-call | Growth | Planned |
| 10 | WhatsApp, SMS and voice-note threads | Growth | Planned |
| 11 | Mutual client deal rooms | Growth | Planned |
| 12 | Interactive buyer-side ROI proposals | Growth | Planned |
| 13 | Next-step prompts and stale-deal alerts | Growth | Planned |
| 14 | Mandatory stage-gate checklists | Growth | Planned |
| 15 | Quotes and proposal builder | Growth | Planned |
| 16 | Live margin and discount guardrails | Scale | Planned |
| 17 | Split commissions and partner ledger | Scale | Planned |
| 18 | Evidence-backed buying committee maps | Scale | Planned |
| 19 | Public-source competitor change alerts | Scale | Planned |
| 20 | Consent-based B2B lead enrichment | Scale | Planned |
| 21 | Contact change detection and review queue | Scale | Planned |
| 22 | Deal-room document and approval tracking | Scale | Planned |
| 23 | Deal preparation and objection negotiation copilot | Scale | Available (coaching; not live-call listening) |
| 24 | Post-call recap and action suggestions | Growth | Planned |
| 25 | Executive account briefings | Scale | Planned |
| 26 | AI sales roleplay and objection practice | Growth | Available |
| 27 | Relationship warmth and decay indicators | Scale | Planned |
| 28 | Customer health and churn early warning | Scale | Planned |
| 29 | Feature request to revenue impact links | Scale | Planned |
| 30 | Custom business objects and relationships | Enterprise | Planned |
| 31 | Prompt-assisted schema and process builder | Enterprise | Planned |
| 32 | Visual low-code workflow builder | Scale | Planned |
| 33 | Multi-stage approval chains | Growth | Planned |
| 34 | Role-specific no-code screen layouts | Enterprise | Planned |
| 35 | Natural-language business querying | Growth | Planned |
| 36 | Permissioned multi-step AI agents | Enterprise | Planned |
| 37 | Opt-in email, calendar and call activity capture | Scale | Planned |
| 38 | Observable objection and response-pattern signals | Scale | Planned |
| 39 | Consent-based first-party inbound analytics | Growth | Planned |
| 40 | Finance growth charts and management dashboards | Growth | Existing foundation |
| 41 | Cash-flow scenarios and forecast ranges | Growth | Planned |
| 42 | Multi-warehouse stock and transfer control | Scale | Planned |
| 43 | Purchase orders and supplier management | Growth | Planned |
| 44 | Demand and reorder planning | Growth | Planned |
| 45 | Project resource and capacity planning | Scale | Planned |
| 46 | Shared CRM, finance, inventory and project ERP | Scale | Planned |
| 47 | Approved deal-to-quote, invoice and fulfilment flow | Scale | Planned |
| 48 | Scoped headless API and MCP agent access | Scale | Planned |
| 49 | Encrypted local-first offline workspace sync | Enterprise | Planned |
| 50 | Documented self-hosted deployment option | Enterprise | Planned |

## Safety and data rules

1. Passive CRM capture is opt-in per connected mailbox/calendar and per workspace. Users can disconnect, review captured records, correct them, and configure retention.
2. Call recording/transcription and real-time co-pilot require explicit notice and consent from participants, a visible recording state, secure access and retention controls. Do not silently record.
3. Do not infer hidden emotional states, micro-hesitations, vocal stress, personality or psychological traits. Provide observable, evidence-linked signals such as an explicit competitor mention, stated budget objection, unanswered question or agreed next action.
4. Buying-committee roles must be evidence-backed suggestions for a human to confirm, not automated claims about a person's authority.
5. Competitor monitoring uses permitted public sources and labels source, observation date and confidence. Never invent contract renewal dates or scrape restricted social networks.
6. Contact enrichment uses approved providers and source attribution. No scraping of restricted professional networks or guessed personal data.
7. AI agents are Gemini-backed through the existing server-side provider configuration, but branded only as Vanman Intelligence in customer UI. Agent actions require scoped permissions, audit logs, idempotency and confirmation; autonomous actions remain disabled until separately tested and enabled.
8. Financial and commission calculations show formulas, assumptions, currency and source records. They are not tax/accounting advice.
9. Offline storage must be encrypted, device-protected and conflict-aware. Revocation and remote wipe behavior must be designed before release.
10. MCP/API access requires OAuth/scoped keys, per-workspace permissions, rate limits, audit records and revocation. External agents cannot bypass application permissions.
11. Self-hosting is a separate deployment target with documented backups, upgrades, secret management and support boundaries. It is not represented as available in the current hosted product.

## Subscription payment and record retention

A successful Paystack webhook is the source of truth for paid status. Record the provider reference, plan, amount, currency, paid timestamp and paid-through period. The current workspace subscription period is one calendar month from confirmed payment and renewals update the paid-through date. At expiry, paid feature routes are locked until renewal; workspace records, payment history and audit records remain retained. Failed or unverified payments never unlock features. Members cannot change billing plans unless their workspace role is owner/admin.

## Delivery waves

- **Wave 1 — Customer experience and entitlements:** Vanman Intelligence branding, responsive client shell, clear payment timestamps/history, subscription tier registry, server-side tier gates and regression tests.
- **Wave 2 — Sales foundation:** unified timeline, next-step enforcement, deal stage gates, deal rooms, quotes and proposal tracking.
- **Wave 3 — Connected communication:** opt-in email/calendar integration, consent-based calling, WhatsApp provider, post-call recaps and role-controlled activity capture.
- **Wave 4 — Intelligence and revenue:** lead enrichment, buying committee suggestions, public competitor signals, roleplay, relationship health, churn and feature-to-revenue analytics.
- **Wave 5 — ERP and automation:** shared record model, transactional quote-to-cash events, inventory fulfilment, low-code workflows, custom objects and role-specific layouts.
- **Wave 6 — Advanced platform:** headless APIs/MCP, encrypted offline sync and documented self-hosting.
- **Every wave:** automated tests, tenant-isolation checks, tier-access checks, privacy review, responsive UI checks, migration review, backup/restore rehearsal and live smoke verification.

## Current implementation boundaries

This release adds the tier registry and tier-aware Vanman Intelligence access foundation, customer-visible payment history and expiry information, and workspace-scoped sales strategy, objection coaching and roleplay. The copilot is read-only and does not perform live call listening or autonomous sales actions. It does not make all 50 features operational. Each planned capability must be delivered in a separate implementation PR with tests and its provider/consent prerequisites before being enabled for customers.
