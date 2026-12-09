# Vanman V2 inline automatic-delivery worker

This option runs the existing PostgreSQL-backed V2 delivery queue consumer in a daemon thread inside the existing Render web service. It does not create or bill a separate Render Background Worker.

## Enable only after acceptance checks

On the existing Render web service, add:

- `VANMAN_INLINE_DELIVERY_WORKER=1`

The worker uses the existing service's:
- `SUPABASE_DB_URL`
- `GEMINI_API_KEY`
- `GEMINI_MODEL` (optional; the worker has a default model)

The application starts the worker on the first web request in each Gunicorn process. The database queue uses transactional row locking with `SKIP LOCKED` to prevent two consumers claiming the same job.

## Important safety gate

- The worker is disabled by default.
- This setting starts queue processing; it is separate from enabling payment-triggered fulfilment.
- Do not enable it until a controlled test order, Gemini generation, delivery status update, and customer-authorised download have all passed.
- Do not insert fake payments or test jobs into the live customer database.
- The worker shares CPU and memory with the web application. On a Free instance, long Gemini calls can reduce site responsiveness or be interrupted by sleep/restarts.
- Gemini API usage may incur provider charges even though no additional Render service is created.
- A dedicated background worker is more reliable but would require a separate Render service and may incur charges.

## Verify

1. Deploy the code with the flag unset or set to `0`.
2. Confirm ordinary web requests do not start the worker.
3. In a controlled maintenance/test window, set the flag to `1` and redeploy.
4. Confirm logs show `Vanman V2 inline automatic delivery worker started`.
5. Use an isolated test database to verify queue claim, Gemini output, order/job status transitions, and customer download authorisation.
6. Only then consider enabling automatic payment-triggered fulfilment for eligible products.
