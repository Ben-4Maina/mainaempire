# Vanman automatic delivery worker

The web application and the automatic fulfilment worker are separate processes. The web app records durable jobs in PostgreSQL; the worker claims one job at a time, checks that the linked quote is marked PAID, calls the configured Gemini-compatible endpoint, and saves generated text against the job.

## Render Background Worker setup

Create a **Background Worker** for the same repository and branch as the web service:
- Root directory: `maina_empire_online`
- Build command: `pip install -r requirements.txt`
- Start command: `python automatic_delivery_worker.py`

Copy the web service's existing `SECRET_KEY`, `DATABASE_URL`, `AI_API_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` environment values into the worker. Never paste secrets into GitHub or chat. The worker and web service must use the same PostgreSQL database and AI project.

Optional: `VANMAN_DELIVERY_POLL_SECONDS=10`.

## Job states

`QUEUED → PROCESSING → GENERATED`, with bounded retry states `RETRY` and `FAILED`. Jobs are unique per service request. The worker refuses to generate unless the linked quote is independently marked `PAID`. It never trusts a customer screenshot or a submitted receipt as payment proof.

## Current scope

This worker generates and persists text output. A dependent delivery-artifact change must add customer-authorised secure downloads and only then mark the service delivery complete. Payment callbacks must enqueue jobs in a separate change. No email is sent by this worker.
