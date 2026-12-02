# Homepage service menu, pricing and customer access

## Changes
- Replaces the broad, unpriced homepage catalogue with the five approved Vanman services and their defined deliverables/prices.
- Publishes the proposed Vanman Business OS subscription tiers: Starter KSh 1,000/month, Growth KSh 2,500/month, Professional KSh 5,000/month and Enterprise custom.
- Displays service payment terms: 50% deposit, 50% before final delivery, one reasonable revision, standard 2–3 working-day delivery target after payment and receipt of required information, and separate quotations for automation implementation/extra work.
- Removes customer email verification as an account activation requirement. Registration creates an active account that can sign in using its password.
- Removes verification and resend-verification endpoints and their dedicated page.

## Payment truthfulness
The Business OS plan prices are proposed display prices. This change does not implement recurring billing, M-Pesa subscription checkout or automatic paid-plan activation. The homepage states this clearly. Service deposits and balances are handled under separately agreed payment instructions; no online checkout is implied.

## Database compatibility
The legacy email_verified and email_verified_at columns are no longer mapped, read, or written. Existing installations may retain those unused columns; this PR intentionally does not drop them to avoid a destructive production migration.

## Validation
The customer portal test suite is updated to cover registration and sign-in without email verification, removed verification endpoints, and homepage service and plan content. CI results must be checked on this PR before merge.
