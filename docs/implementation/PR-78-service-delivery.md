# PR #78 — Service request, quotation and delivery workflows

## Purpose
Define the next implementation increment for Vanman's existing customer service-request and admin delivery routes. This PR is a design and acceptance-test checkpoint; it does not claim that the new workflows are already implemented.

## Existing system to preserve
- Customer requests are created in the existing customer portal.
- Admins can review, accept, quote and update service request status.
- Quotes and payment attempts already exist in the application.
- Existing customer notifications are persisted in-app; external delivery is best-effort and must not block service operations.

## Implementation scope for the follow-up code change
1. A single service-request state machine: RECEIVED → IN_REVIEW → QUOTED/ACCEPTED → IN_PROGRESS → COMPLETED, with DECLINED as a terminal alternative.
2. Validate allowed transitions server-side; reject skipped or reversed transitions unless an authorised override is recorded.
3. Ensure quote amount, deposit and balance are immutable after a payment attempt starts.
4. Record each transition in ServiceRequestEvent with actor, timestamp, visibility and old/new state.
5. Add a customer-visible timeline and admin delivery checklist.
6. Require completion evidence / delivery note before COMPLETED.
7. Make actions idempotent to avoid duplicate delivery and duplicate notifications.

## Acceptance tests
- Customer A cannot read or update Customer B's request.
- Only an authorised administrator can quote, accept or mark delivery complete.
- A request cannot be marked completed while required delivery evidence is missing.
- A payment attempt prevents silent quote-price changes.
- Repeated submission of the same action does not create duplicate events or notifications.
- Customer timeline omits internal-only notes.

## Not included
No claim of automatic fulfilment, third-party dispatch, M-Pesa settlement or outbound email/WhatsApp until separately integrated and tested.