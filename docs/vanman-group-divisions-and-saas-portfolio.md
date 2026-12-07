# Vanman Group Divisions and SaaS Portfolio

This directory is the group-level catalogue for Vanman V2. It records the divisions and the ten SaaS concepts supplied in the development pack.

## Group divisions

1. **Maina-AI** — AI products, business automation, subscriptions and API services.
2. **Vanguard Logistics** — shipment records, dispatch references and logistics operations.
3. **Marketing Division** — campaigns, lead generation, advertising activity and performance reporting.
4. **Subsidiary Portfolio** — group company registry, subsidiary oversight and launch waves.
5. **CyberShield AI** — defensive domain configuration checks for public DNS, MX, SPF, DMARC and HTTPS/TLS. Scans remain gated by DNS TXT proof that the workspace controls or is authorized to assess the domain.

## SaaS product briefs

The uploaded development pack contains planning briefs, not finished software. These products are shown as planned only:

| Product | Category | Portfolio division |
|---|---|---|
| AutoBiz AI | SME operations automation | Maina-AI |
| SupportBot AI | AI customer support | Maina-AI |
| LeadGenius AI | Lead generation | Marketing Division |
| ProfitPilot AI | Business finance insights | Maina-AI |
| HireFlow AI | Recruitment workflow | Maina-AI |
| EstateFlow AI | Property and rental management | Maina-AI |
| CommercePilot AI | E-commerce operations | Maina-AI |
| MarketFlow AI | Marketing campaign operations | Marketing Division |
| EduFlow AI | School administration | Maina-AI |
| WorkflowGenius AI | No-code workflow automation | Maina-AI |

The uploaded pack does not include a dedicated Vanguard Logistics product brief. The logistics division remains part of the group structure, without implying a product from this pack has been built for it.

## Shared group services

- Supabase authentication, workspaces and role-based access
- Workspace-level data isolation and Row Level Security
- Subscription and Paystack billing foundation
- File storage
- Developer API and API-key management
- On-demand delivery processing
- Admin diagnostics and monitoring

## Delivery and launch guardrails

- Keep all hosting on the existing free Render service; do not provision paid services.
- Use Gemini for AI integrations; do not add OpenAI.
- Use Paystack for payments; do not activate live billing until sandbox tests pass.
- Treat prices in the source pack as hypotheses only. Do not publish or activate them without customer validation and approval.
- Validate one product with prospective customers and a small pilot before building the rest.
- Apply tenant isolation, authorization, audit logging, rate limits, privacy controls and data export/deletion paths.
- For finance, hiring, education and tenant-related workflows, require meaningful human review; do not make consequential decisions solely through AI.
- Do not claim a division or product is production-ready until its critical workflows have been tested end to end.

## Current implementation status

- CyberShield AI has an integrated Flask module and Supabase tables, but its complete live production workflow still needs verification.
- This portfolio page records the group structure and planned products. It does not claim that the ten product briefs have been implemented.
