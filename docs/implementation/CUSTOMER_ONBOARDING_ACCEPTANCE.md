# Customer registration and business onboarding — acceptance contract

## Customer journey
1. Public landing page explains Vanman and its five products.
2. Sign-up collects only necessary identity credentials and validates them server-side.
3. Sign-in offers a Remember me option; sessions use secure, HttpOnly, SameSite cookies and bounded expiry.
4. First sign-in guides the customer through business name, industry, country, currency, contact details and optional team invitations.
5. The customer lands in their own workspace dashboard and can return to setup without losing saved fields.

## Required behaviour
- Preserve existing accounts and workspace data; never silently recreate or reset an account.
- Enforce unique account identity and safe password handling.
- Validate redirect destinations as internal paths only.
- Workspace creation and membership changes are transactional and audited.
- Do not require payment to create an account or obtain a quote unless a specific paid feature requires it.
- Show clear validation, recovery and empty states.

## Acceptance tests
- New customer can register, sign in, complete setup and reach their workspace.
- Existing customer can sign in and recover their existing workspace.
- Remember-me session survives a browser restart within its configured lifetime; logout invalidates it.
- Expired, revoked and tampered sessions are rejected.
- Customer A cannot read or modify Customer B's workspace.
- Mobile, tablet and desktop onboarding remain usable.
- Tests use disposable fixtures only; no production customer records are created or modified.

## Out of scope
This specification does not itself implement registration, change session policy, create production workspaces, or verify a live deployment.