# Vanman V2

Vanman V2 is a workspace-based business platform. The active product catalogue is deliberately limited to five products:

1. **Vanman CRM** — customer contacts, leads and sales pipeline.
2. **WorkflowGenius** — workflow templates, runs and human approvals.
3. **CommercePilot** — product records, stock movements and order records.
4. **SupportBot** — support knowledge, tickets and human handoffs.
5. **ProfitPilot** — income, expenses and cash-flow assumptions.

The public catalogue and signed-in dashboard expose only these five products. Retired division portals and legacy product URLs return HTTP 404.

## Platform

- Flask application with Supabase authentication and PostgreSQL-backed workspace data.
- Workspace-level access controls and role-aware write permissions.
- Paystack payment integration; payment confirmation is required before paid fulfilment.
- Gemini AI integration for approved generation workflows.
- Brevo notification integration.
- Render deployment using the existing service configuration.

## Run locally

1. Install Python 3.12 or newer.
2. Install dependencies: \`python -m pip install -r requirements.txt\`.
3. Configure the required environment variables using \`.env.example\` as a reference.
4. Start the application with \`python -m vanman_v2.app\` or the repository's configured Gunicorn command.

Do not commit secrets or production customer data.

## Tests

Run the V2 test suite:

\`\`\`bash
python -m unittest discover -s tests -p "test_*.py" -v
\`\`\`

The tests cover the five-product catalogue, public routes, product workflows, workspace permissions, and platform readiness. Passing tests do not replace live payment, email, backup-restore, or authenticated multi-customer production verification.

## Production safety

- Do not delete or reset production workspace, customer, order, payment, or audit records as part of catalogue cleanup.
- Keep database migrations append-only; do not remove migrations that may already have been applied.
- Keep paid-provider actions behind explicit configuration and verified callbacks.
- Complete and periodically test database exports and restoration procedures.
