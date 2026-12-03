# Vanman automatic delivery worker — Render setup

The worker is a separate Render **Background Worker** using the same repository and PostgreSQL database as the web service.

## Create the service

In the Render dashboard choose **New + → Background Worker** and use:

- Repository: `Ben-4Maina/mainaempire`
- Branch: `main`
- Root directory: `maina_empire_online`
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `python automatic_delivery_worker.py`

Do not create a second database. The worker must use the existing web service's PostgreSQL `DATABASE_URL`.

## Required worker environment

Copy the existing web service's required shared settings into the worker using Render's Environment page. In particular:

- `DATABASE_URL`: the same PostgreSQL connection string used by the web service
- `SECRET_KEY`: the same application secret used by the web service
- `GEMINI_API_KEY`: a valid Google Gemini API key
- `GEMINI_MODEL`: a model identifier enabled for that key/project (if omitted, the worker reads `AI_MODEL` as the Gemini model name)

Never commit or paste secret values into GitHub issues, PRs, source files, or ordinary chat. Set them directly in Render.

Optional:

- `VANMAN_DELIVERY_POLL_SECONDS=10`: polling interval, clamped to 3–60 seconds.

The worker uses Google's native Gemini `generateContent` API only. It will not silently switch to another AI provider. `GEMINI_API_KEY` is required; `GEMINI_MODEL` is preferred, with `AI_MODEL` accepted as a compatibility alias for the Gemini model identifier.

## Safe rollout

1. Create the Background Worker with automatic delivery still disabled.
2. Copy the shared database and application secrets to the worker environment, then set its Gemini key and model directly in Render.
3. Deploy the worker and confirm its startup log says `Vanman automatic delivery worker started`.
4. Run isolated CI tests and a controlled sandbox test order. Do not test by writing fake payments into the live customer database.
5. Verify payment confirmation, job processing, generated PDF content, customer download authorization, and matching customer/admin statuses.
6. Only after those checks pass, set `VANMAN_AUTOMATIC_DELIVERY_ENABLED=1` on the **web service** so paid eligible orders are enqueued.
7. Monitor worker logs, failed jobs, AI usage and customer delivery statuses.

## Current behaviour and limitations

- The customer delivery endpoint now exports generated deliverables as PDF. The PDF implementation and Markdown rendering fixes are merged; CI assertions validate the PDF MIME type, signature and extracted text. A successful CI test is not a substitute for an authenticated production download test.
- The consultation service is human-led and is deliberately excluded from automatic generation.
- The worker only processes jobs whose associated quote status is `PAID`. A manually entered receipt is not proof of a Safaricom callback.
- A separate Render Background Worker must be created and configured before automatic fulfilment can run continuously. Do not enable enqueueing until the worker, Gemini and verified payment flow have been tested.
- Do not use real customer orders for destructive or synthetic payment tests.
