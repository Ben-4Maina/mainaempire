"""Human approval gate for high-impact Vanman automation actions.

This module records approvals only. It deliberately does not execute actions.
Callers must enforce authenticated workspace membership and owner/admin role
before invoking decide_approval, then execute approved actions separately with
an idempotency key and an audit event.
"""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

ALLOWED_ACTIONS = {
    "payment_refund",
    "payout",
    "production_migration",
    "customer_bulk_message",
    "account_suspend",
    "data_export",
    "destructive_delete",
    "publish_campaign",
    "marketplace_listing_publish",
}
MAX_PAYLOAD_BYTES = 16_384
MAX_EXPIRY_HOURS = 168


class ApprovalError(ValueError):
    """Raised when an approval request or decision is invalid."""


def validate_request(action_type, payload, requested_by, idempotency_key, expires_in_hours=24):
    action = str(action_type or "").strip()
    actor = str(requested_by or "").strip()
    key = str(idempotency_key or "").strip()
    if action not in ALLOWED_ACTIONS:
        raise ApprovalError("This action type is not eligible for approval.")
    if not actor or len(actor) > 160:
        raise ApprovalError("A valid requesting actor is required.")
    if not key or len(key) > 180:
        raise ApprovalError("A valid idempotency key is required.")
    if not isinstance(payload, dict):
        raise ApprovalError("Approval payload must be a JSON object.")
    try:
        encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ApprovalError("Approval payload must contain valid JSON values.") from exc
    if len(encoded.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise ApprovalError("Approval payload is too large.")
    try:
        hours = int(expires_in_hours)
    except (TypeError, ValueError) as exc:
        raise ApprovalError("Approval expiry must be a whole number of hours.") from exc
    if hours < 1 or hours > MAX_EXPIRY_HOURS:
        raise ApprovalError("Approval expiry must be between 1 and 168 hours.")
    return action, actor, key, encoded, hours


def decide_status(current_status, decision, expires_at, now=None, authorized=False):
    """Pure state transition guard; authorization must be supplied by route code."""
    if not authorized:
        raise ApprovalError("Only an authorized workspace owner or administrator may decide.")
    if current_status != "pending":
        raise ApprovalError("Only pending approval requests can be decided.")
    if decision not in ("approved", "rejected"):
        raise ApprovalError("Decision must be approved or rejected.")
    now = now or datetime.now(timezone.utc)
    if expires_at is not None:
        expiry = expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= now:
            raise ApprovalError("This approval request has expired.")
    return decision


def request_approval(conn, workspace_id, action_type, payload, requested_by,
                     idempotency_key, expires_in_hours=24):
    """Insert an approval request. Duplicate keys return the existing request."""
    action, actor, key, encoded, hours = validate_request(
        action_type, payload, requested_by, idempotency_key, expires_in_hours
    )
    row = conn.execute(text("""
        insert into public.v2_approval_requests
          (workspace_id, action_type, payload, requested_by, idempotency_key, expires_at)
        values (cast(:workspace_id as uuid), :action_type, cast(:payload as jsonb),
                :requested_by, :idempotency_key, now() + (:hours * interval '1 hour'))
        on conflict (workspace_id, idempotency_key) do nothing
        returning id::text, status, action_type, created_at, expires_at
    """), {
        "workspace_id": workspace_id, "action_type": action, "payload": encoded,
        "requested_by": actor, "idempotency_key": key, "hours": hours,
    }).mappings().first()
    if row:
        return dict(row)
    existing = conn.execute(text("""
        select id::text, status, action_type, created_at, expires_at
        from public.v2_approval_requests
        where workspace_id=cast(:workspace_id as uuid) and idempotency_key=:key
    """), {"workspace_id": workspace_id, "key": key}).mappings().first()
    if not existing:
        raise ApprovalError("Could not create or retrieve the approval request.")
    return dict(existing)


def decide_approval(conn, workspace_id, approval_id, decision, reviewer_id, authorized):
    """Record a human decision; never run the approved business action."""
    reviewer = str(reviewer_id or "").strip()
    if not reviewer or len(reviewer) > 160:
        raise ApprovalError("A valid reviewing actor is required.")
    with conn.begin_nested():
        row = conn.execute(text("""
            select id::text, status, expires_at
            from public.v2_approval_requests
            where id=cast(:id as uuid) and workspace_id=cast(:workspace_id as uuid)
            for update
        """), {"id": approval_id, "workspace_id": workspace_id}).mappings().first()
        if not row:
            raise ApprovalError("Approval request was not found in this workspace.")
        new_status = decide_status(
            row["status"], decision, row["expires_at"], authorized=bool(authorized)
        )
        updated = conn.execute(text("""
            update public.v2_approval_requests
            set status=:status, reviewed_by=:reviewer, reviewed_at=now()
            where id=cast(:id as uuid)
            returning id::text, status, action_type, reviewed_at
        """), {"status": new_status, "reviewer": reviewer, "id": approval_id}).mappings().one()
        return dict(updated)
