# PR #85 — Production launch acceptance suite

## Purpose
Define a repeatable launch gate covering the live customer journey, not just HTTP 200 responses.

## Automated checks
- Compile application modules and smoke-test scripts.
- Run unit and integration tests against PostgreSQL.
- Verify public homepage service and plan content.
- Verify customer registration without email verification, login, password reset and logout.
- Verify Business OS registration, tenant isolation and workspace workflows.
- Verify customer request, quotation, payment-state and service-delivery transitions.
- Verify CSS and favicon response bodies and MIME types.
- Verify security headers and health endpoints.
- Verify migrations on a fresh and upgraded test schema.

## Staging-only checks
- Run M-Pesa sandbox STK Push and callback scenarios.
- Verify Gmail OAuth and a controlled test message.
- Verify WhatsApp/SMS delivery only after provider credentials and consent setup.
- Verify Gemini using the configured Google model.
- Verify backup restoration and worker restart recovery.
- Complete mobile browser acceptance tests.

## Release criteria
- All blocking CI jobs green.
- No unresolved critical/high security issue.
- Database backup and restore drill complete.
- Payment provider confirms successful sandbox transaction and callback.
- Customer-facing pricing and service terms match the approved menu.
- No feature described as active unless its live end-to-end test passed.

## Status semantics
Use NOT CONFIGURED, CODE READY, SANDBOX VERIFIED, STAGING VERIFIED and PRODUCTION VERIFIED. A merged PR, HTTP 200 or Render deployment badge alone is not proof of production readiness.