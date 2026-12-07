# CyberShield AI in Vanman

CyberShield AI is a Vanman security division for small businesses, ecommerce operators, agencies and developers.

## Integrated MVP
- Workspace-scoped domain records and scan history in the existing Supabase project.
- DNS TXT ownership challenge before any scan is allowed.
- Passive public DNS resolution, MX, SPF and DMARC checks.
- HTTPS/TLS certificate validity check.
- Explainable findings and a preliminary 0–100 configuration score.
- Workspace isolation enforced by PostgreSQL RLS and composite workspace/domain foreign keys.

## User flow
1. Sign in to Vanman and open CyberShield AI from the workspace.
2. Add a public domain you own or are explicitly authorized to administer.
3. Publish the exact TXT record shown by the app.
4. Verify ownership after DNS propagation.
5. Run a defensive configuration scan and review score/history.

## Safety boundaries
No exploitation, brute force, port scanning, crawling or destructive tests. Domains resolving to non-public IP addresses are refused. This is a preliminary configuration assessment—not a penetration test, certification or guarantee of security.

## Deployment
Uses the existing Vanman Flask web service and Supabase project. No new paid Render service or separate Supabase project is created. Apply the migration in supabase/migrations before using the feature. The KSh 0 / 1,500 / 5,000 / 15,000 / Enterprise prices remain proposals; no price or paid entitlement is activated.

## Before public launch
Add per-workspace scan quotas/rate limits, audit events, abuse monitoring, MFA policy, privacy/retention controls, operational alerts and independent security review.
