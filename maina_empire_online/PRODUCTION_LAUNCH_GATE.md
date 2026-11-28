# Maina Empire production security, privacy and launch gate

Do not declare commercial production readiness until every mandatory item is
verified on the deployed production configuration. A checklist entry is not
complete merely because code or an environment variable exists.

## Secrets and deployment

- [ ] SECRET_KEY is unique, strong and configured only in Render secret settings.
- [ ] Database URL and provider credentials are stored only as protected
      environment variables.
- [ ] No secrets, access tokens, customer exports or database dumps are present
      in Git history, logs or public assets.
- [ ] Production dependencies are installed from the reviewed requirements file.
- [ ] The deployed commit is the intended reviewed main-branch commit.
- [ ] HTTPS works and HTTP redirects to HTTPS.
- [ ] HSTS and baseline security headers are present on live responses.

## Identity and access

- [ ] Admin accounts use unique strong passwords and least privilege.
- [ ] Email verification, password reset expiry and rate limits work.
- [ ] CSRF protection is active on state-changing browser forms.
- [ ] Session cookies are Secure, HttpOnly and appropriately SameSite.
- [ ] Admin-only and owner-only routes reject unauthorised users.
- [ ] No customer can access another customer's records.

## Data protection and privacy

- [ ] Public privacy notice accurately describes the data actually collected.
- [ ] Only necessary customer data is collected and access is restricted.
- [ ] Retention and deletion procedures are documented and operational.
- [ ] Marketing email is sent only with recorded permission and suppression is
      respected.
- [ ] OAuth tokens are encrypted at rest and never included in logs or responses.
- [ ] Data export and incident escalation responsibilities are assigned.
- [ ] Kenyan Data Protection Act obligations and any applicable registration,
      processor contracts and cross-border transfer requirements have been
      reviewed by a qualified privacy professional.

## Database resilience and operations

- [ ] Automated database backups are enabled and retention is understood.
- [ ] A restore has been tested against a separate non-production database.
- [ ] Migration procedure and rollback/recovery plan are documented.
- [ ] /healthz and /readyz return expected results.
- [ ] Error monitoring and alert ownership are defined.
- [ ] Render logs are reviewed for repeated errors and sensitive data leakage.
- [ ] A named person is responsible for customer support and incident response.

## Payment and external providers

- [ ] Gemini live prospect analysis has succeeded without exposing the API key.
- [ ] Gmail OAuth and a controlled test email have succeeded.
- [ ] M-Pesa sandbox STK Push, callback and server-side query tests have passed.
- [ ] Production M-Pesa onboarding and credentials are completed before real
      payments are accepted.
- [ ] Provider failures, timeouts, duplicate callbacks and retries are handled
      safely.

## Go / no-go decision

GO only when all mandatory checks have evidence, the owner approves the
deployment, and there are no unresolved critical/high-severity findings.

NO-GO if credentials are exposed, backups cannot be restored, customer data
isolation fails, payment state can be forged, critical security headers or
HTTPS are missing, provider authorisation is unverified, or an incident owner
has not been assigned.

## Rollback and incident response

Document the last known-good deployment commit, who can trigger rollback,
how database migrations are recovered, who contacts affected customers, and
how credentials are rotated. Preserve relevant logs securely while avoiding
unnecessary copies of personal data.

This checklist is an engineering launch gate, not legal advice or a
certification of compliance.
