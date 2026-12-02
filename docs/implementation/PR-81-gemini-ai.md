# PR #81 — Gemini business assistance

## Purpose
Specify reliable Gemini integration for Vanman Business OS. Use Google Gemini only; do not introduce OpenAI dependencies.

## Implementation scope
- Validate configured Google API key, endpoint and model in health checks without exposing the key.
- Use a configurable supported model identifier rather than a hard-coded retired model name.
- Add bounded timeouts; retry only transient failures and show safe errors for quota / 4xx / 5xx responses.
- Add per-plan usage quotas, per-workspace accounting and rate limits.
- Keep the current aggregate-only data boundary by default.
- Require explicit owner opt-in and role checks before any customer record is included in a prompt.
- Minimise and redact personal data; never include passwords or payment credentials.
- Treat customer-supplied text as untrusted data, not instructions to access tools or other tenants.
- Require human confirmation before generated content is sent or business records are changed.

## Acceptance tests
Missing key, invalid model, timeout, quota exceeded, malformed response, prompt injection text, cross-tenant query and quota exhaustion.

## Not included
No autonomous customer messaging, payment action, refund, record mutation or guaranteed business outcome.