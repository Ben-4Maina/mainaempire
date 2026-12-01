# Activating Vanman automatic delivery

Automatic paid-order processing is deliberately disabled by default.

## Required deployment order

1. Merge and deploy PR #66 (service catalogue).
2. Merge and deploy PR #67 (durable Gemini worker).
3. Merge and deploy PR #68 (secure customer downloads).
4. Merge and deploy PR #69 (payment trigger and admin monitor).
5. In Render, create a **Background Worker** from the same repository, root directory `maina_empire_online`, build command `pip install -r requirements.txt`, start command `python automatic_delivery_worker.py`.
6. Give the worker the same `DATABASE_URL`, `SECRET_KEY`, `AI_API_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` values as the web service.
7. Verify Gemini generation and customer-only download using a test order.
8. Only after those checks pass, set `VANMAN_AUTOMATIC_DELIVERY_ENABLED=1` on the web service and redeploy.

## Payment triggers

Safaricom STK push jobs are queued only after the callback path performs its provider-side STK query and confirms the receipt, amount and phone. Manual Send Money submissions are queued only after an administrator independently verifies and approves the transaction. A submitted receipt or screenshot is never payment proof.

## Monitoring

Administrators can use **Automatic delivery monitor** in the admin navigation or visit `/admin/automatic-deliveries`. States include QUEUED, PROCESSING, RETRY, GENERATED, FAILED and BLOCKED.

## Operational boundary

The first automatic catalogue is limited to the five Maina-AI text/document services. It does not automatically publish marketing campaigns, dispatch cargo, make legal/financial decisions, or execute changes in a customer's external systems. Business research outputs must not invent sources or present unverified claims as facts. Review the first real paid orders and monitor provider usage/costs.
