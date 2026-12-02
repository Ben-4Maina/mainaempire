# Vanman automatic delivery worker — Render setup

The worker is a separate Render **Background Worker** using the same repository and PostgreSQL database as the web service.

## Create the service

In the Render dashboard choose **New + → Background Worker** and use:

- Repository: `Ben-4Maina/mainaempire`
- Branch: `main` after this change is merged
- Root directory: `maina_empire_online`
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `python automatic_delivery_worker.py`

Do not create a second database. The worker must use the existing web service's PostgreSQL `DATABASE_URL`.

## Required environment

Copy the existing web service's required shared settings into the worker using Render's Environment page. In particular:

- `DATABASE_URL`: the same PostgreSQL connection string used by the web service
- `SECRET_KEY`: the same application secret used by the web service
- `GEMINI_API_KEY`: a valid Google Gemini API key
- `GEMINI_MODEL`: a model identifier enabled for that key/project, for example the currently supported Flash model selected in Google AI Studio
- `VANMAN_AUTOMATIC_DELIVERY_ENABLED=1`: enable enqueueing only after the worker and Gemini configuration are verified

Never commit or paste secret values into GitHub issues, PRs, source files, or ordinary chat. Set them directly in Render.

Optional:

- `VANMAN_DELIVERY_POLL_SECONDS=10`: polling interval, clamped to 3–60 seconds.

The worker now prefers Gemini's native `generateContent` API when `GEMINI_API_KEY` is present. It retains the explicit OpenAI-compatible `AI_API_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` fallback only when Gemini credentials are absent.

## Safe rollout

1. Merge the code change and let the web service deploy.
2. Create the Background Worker with automatic delivery still disabled.
3. Copy shared database and application secrets to the worker environment.
4. Set Gemini key and model directly in Render.
5. Deploy the worker and confirm its startup log says `Vanman automatic delivery worker started`.
6. Run isolated CI tests and a controlled test order. Do not test by writing fake payments into the live customer database.
7. Only after successful generation and download verification, set `VANMAN_AUTOMATIC_DELIVERY_ENABLED=1` on the web service.
8. Monitor worker logs, failed jobs, AI usage and customer delivery statuses.

## Important limitations

- The consultation service is human-led and is deliberately excluded from automatic generation.
- Current customer download route serves Markdown, not PDF. Do not advertise PDF delivery until a separate PDF export implementation has been merged and tested.
- This worker only processes jobs whose associated quote status is `PAID`. A manually entered receipt is not proof of a Safaricom callback.
- Do not use real customer orders for destructive or synthetic payment tests.
