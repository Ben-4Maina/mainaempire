# PR #84 — Production security and tenant isolation

## Purpose
Define a verifiable security-hardening pass for the Flask application and Business OS.

## Scope
- Inventory every route and classify public, customer, tenant-member and admin access.
- Add negative authorization tests for every tenant-owned read/write route.
- Review CSRF on state-changing browser forms and JSON endpoints.
- Review authentication throttling and production rate-limit storage; use shared storage rather than process-local memory when running multiple workers.
- Enforce request-size limits and safe upload handling.
- Review cookie, session, password-reset and login security.
- Keep secrets environment-only and redact them from logs.
- Apply least-privilege access to admin functions.
- Review security headers and HTTPS configuration.
- Document privacy notices, retention, deletion and incident response in line with applicable Kenyan requirements.
- Add dependency vulnerability scanning and secret scanning to CI.

## Acceptance tests
Anonymous, wrong-tenant, inactive-member and non-admin access attempts; CSRF rejection; rate-limit persistence across workers; request-size rejection; security-header checks; secret-scan clean result.

## Release gate
No production-readiness claim until tests pass and a staging security review is recorded.