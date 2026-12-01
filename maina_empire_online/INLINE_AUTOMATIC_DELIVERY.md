# Vanman inline automatic-delivery worker (no separate Render service)

This is a budget-conscious alternative to a Render Background Worker. It runs the existing PostgreSQL-backed delivery queue consumer as a daemon thread inside the Flask web-service process.

## Enable it

On the existing Vanman **Web Service** in Render, add:

- `VANMAN_INLINE_DELIVERY_WORKER=1`

Keep the existing worker dependencies/configuration on that same web service:

- `DATABASE_URL`
- `SECRET_KEY`
- `AI_API_BASE_URL`
- `AI_API_KEY`
- `AI_MODEL`

Do not create a separate Background Worker. Deploy the web service after adding the variable.

The separate payment-trigger feature remains disabled unless:

- `VANMAN_AUTOMATIC_DELIVERY_ENABLED=1`

Only enable that payment trigger after checking that the web service starts, the worker thread starts in its logs, Gemini can generate a test deliverable, and the customer can download their own output.

## Behaviour and limits

- The consumer starts on the first web request in each web application process, not during build or database migration.
- Jobs remain stored in PostgreSQL, so queued work survives a web process restart and can be picked up after the next process starts.
- The existing database row-locking claim prevents two consumers from claiming the same queued job at the same time on PostgreSQL.
- The worker shares the web service's CPU and memory. Large Gemini responses or multiple web processes may affect site performance.
- It is not as isolated or reliable as a dedicated Background Worker. If Render stops or sleeps the web service, processing pauses until the service starts again and receives a request. An in-progress generation can be interrupted by a restart.
- This mode adds no Render service charge, but Gemini API usage may still incur provider costs.
- Do not promise instant delivery or turn on automatic payment fulfilment until a real end-to-end test passes.

For higher reliability and isolation, use the dedicated Background Worker deployment documented in `AUTOMATIC_DELIVERY_WORKER.md`.
