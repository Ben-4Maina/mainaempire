# Vanman production smoke test (PR #33)

This is a safe first-pass check to run after a Render deployment. It sends
only public GET requests and does not need an account, password, API key or
other secret.

## Run it

From the `maina_empire_online` directory:

```bash
python scripts/vanman_live_smoke.py https://your-live-vanman-host
```

Use the exact HTTPS address of the deployed service. Do not add credentials,
tokens or query-string secrets to the URL.

## What it checks

- `/healthz` responds successfully and reports the process is alive.
- `/readyz` responds successfully and confirms the database is reachable.
- The public homepage and privacy notice load.
- The anonymous dashboard request is redirected to sign-in.
- The homepage includes the Vanman brand and expected browser security headers,
  including production HSTS.

The script does not follow the dashboard redirect, sign in, create or change
records, send email, call Gemini, or initiate M-Pesa. It is safe to run more
than once.

## Interpreting results

- **PASS** means these public-route and basic deployment checks passed.
- **FAIL** means at least one expected response, database readiness check, or
  security header was missing. Review the route and Render logs; do not paste
  secrets or customer information into a support message.
- A successful smoke test does not prove customer/admin journeys, Gmail OAuth,
  Gemini analysis, M-Pesa payment processing, backups, restore capability, or
  legal/privacy compliance.

## Required manual acceptance after smoke test

Continue with the existing checklists:
- `CUSTOMER_ADMIN_E2E_CHECKLIST.md`
- `INTEGRATION_LAUNCH_READINESS.md`
- `MPESA_SANDBOX_ACCEPTANCE.md`
- `PRODUCTION_LAUNCH_GATE.md`

Use test accounts and sandbox payment credentials for acceptance. Never use
this smoke test as evidence that a payment was received or an email delivered.
