# Render Background Worker — Vanman automatic delivery

The worker process already exists at `maina_empire_online/automatic_delivery_worker.py`.
Its executable entry point is `run_worker()`, invoked by running the file directly.

## Create the Render service

A Render Background Worker is a separate service. It cannot be created by a GitHub commit alone; create it in the Render dashboard using these settings:

- **Service type:** Background Worker
- **Repository:** `Ben-4Maina/mainaempire`
- **Branch:** `main`
- **Root Directory:** `maina_empire_online`
- **Runtime:** Python 3
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `python automatic_delivery_worker.py`

Do not create a second web service. This is an additional background worker that uses the same application code and database as the existing web service.

## Environment variables

Copy the exact production values from the existing Render web service into the worker service. At minimum:

- `DATABASE_URL` — must point to the same PostgreSQL database used by the web service.
- `SECRET_KEY` — same Flask secret key as the web service.
- `VANMAN_AUTOMATIC_DELIVERY_ENABLED` — set to `1` to enable paid-order queueing.
- `AI_API_BASE_URL` — HTTPS OpenAI-compatible API base URL for the configured AI provider.
- `AI_API_KEY` — provider API key, stored only in Render.
- `AI_MODEL` — exact model identifier supported by that endpoint.
- `VANMAN_DELIVERY_POLL_SECONDS` — optional; defaults to 10 seconds.

Also copy any other environment variables required by the application import or database configuration. Do not paste secrets into GitHub, this document, screenshots, or chat.

**Gemini compatibility warning:** The current worker calls an OpenAI-compatible `/chat/completions` endpoint. Do not assume a Gemini API key alone works. Configure an HTTPS Gemini endpoint that supports this request format, or update and test the worker's provider adapter before enabling live automatic delivery. The current app's other Gemini configuration does not automatically prove these worker variables are configured.

## Safe verification after creation

1. Deploy the worker.
2. Confirm the Render event log says `Vanman automatic delivery worker started`.
3. Confirm it remains running without import errors or repeated crash loops.
4. In an isolated test database, create a paid test quote for one eligible service and queue its automatic delivery job.
5. Confirm the job transitions from `QUEUED` to `PROCESSING`, then `GENERATED`.
6. Confirm the customer and admin see consistent status and the customer can download the output.
7. Confirm unpaid jobs are blocked and failed jobs are reported/retried as expected.

Do not use a real customer order or real payment for this verification.

## Important

The worker does not create its own database. It must share the web service's database. Do not start it until its environment is configured correctly. Do not claim production delivery is operational until the isolated end-to-end test succeeds.
