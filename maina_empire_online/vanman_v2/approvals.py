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


def decide_status(current_status, decision, expires_at, now=None, authorized=False, requested_by=None, reviewer_id=None):
    """Pure state transition guard; authorization must be supplied by route code."""
    if not authorized:
        raise ApprovalError("Only an authorized workspace owner or administrator may decide.")
    if requested_by is not None and reviewer_id is not None and str(requested_by) == str(reviewer_id):
        raise ApprovalError("The requester cannot approve their own request.")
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


def validate_idempotent_replay(existing, action, payload, actor):
    """Reject reuse of an idempotency key for a different request."""
    stored_payload = existing["payload"]
    if isinstance(stored_payload, str):
        stored_payload = json.loads(stored_payload)
    if (existing["action_type"] != action
            or existing["requested_by"] != actor
            or stored_payload != payload):
        raise ApprovalError(
            "This idempotency key is already associated with a different request."
        )
    return dict(existing)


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
        select id::text, status, action_type, payload, requested_by, created_at, expires_at
        from public.v2_approval_requests
        where workspace_id=cast(:workspace_id as uuid) and idempotency_key=:key
    """), {"workspace_id": workspace_id, "key": key}).mappings().first()
    if not existing:
        raise ApprovalError("Could not create or retrieve the approval request.")
    return validate_idempotent_replay(existing, action, payload, actor)


def decide_approval(conn, workspace_id, approval_id, decision, reviewer_id, authorized):
    """Record a human decision; never run the approved business action."""
    reviewer = str(reviewer_id or "").strip()
    if not reviewer or len(reviewer) > 160:
        raise ApprovalError("A valid reviewing actor is required.")
    with conn.begin_nested():
        row = conn.execute(text("""
            select id::text, status, expires_at, requested_by
            from public.v2_approval_requests
            where id=cast(:id as uuid) and workspace_id=cast(:workspace_id as uuid)
            for update
        """), {"id": approval_id, "workspace_id": workspace_id}).mappings().first()
        if not row:
            raise ApprovalError("Approval request was not found in this workspace.")
        new_status = decide_status(
            row["status"], decision, row["expires_at"], authorized=bool(authorized),
            requested_by=row["requested_by"], reviewer_id=reviewer,
        )
        updated = conn.execute(text("""
            update public.v2_approval_requests
            set status=:status, reviewed_by=:reviewer, reviewed_at=now()
            where id=cast(:id as uuid)
            returning id::text, status, action_type, reviewed_at
        """), {"status": new_status, "reviewer": reviewer, "id": approval_id}).mappings().one()
        return dict(updated)


def register(app, helpers):
    """Register a small platform-admin review queue; decisions never execute actions."""
    from flask import abort, flash, redirect, request, url_for

    require_admin = helpers["require_admin"]
    current_user = helpers["current_user"]
    workspace = helpers["workspace"]
    engine = helpers["engine"]
    page = helpers["page"]

    @app.get("/admin/approvals")
    @require_admin
    def vanman_approval_queue():
        user = current_user()
        w = workspace(user)
        with engine().connect() as conn:
            rows = [dict(row) for row in conn.execute(text("""
                select id::text, action_type, payload, requested_by, status,
                       created_at, expires_at, reviewed_by, reviewed_at
                from public.v2_approval_requests
                where workspace_id=cast(:workspace_id as uuid)
                order by case when status='pending' then 0 else 1 end, created_at desc
                limit 100
            """), {"workspace_id": w["id"]}).mappings()]
        return page("Automation approvals", """
        <div class=heading><div><div class=eyebrow>HUMAN-IN-THE-LOOP CONTROL</div>
        <h1>Automation approvals</h1><p class=muted>Review sensitive actions before a separate executor is allowed to perform them. Approving here records a decision only; it does not send messages, move money, delete data or deploy code.</p></div></div>
        <section class=panel><h2>Request approval</h2>
        <form method=post action="{{ url_for('vanman_create_approval') }}">
        <input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Action type<select name=action_type required>{% for a in actions %}<option value="{{ a }}">{{ a.replace('_',' ')|title }}</option>{% endfor %}</select></label>
        <label class=field>Request details (JSON object)<textarea name=payload rows=5 required placeholder='{"reference":"...","reason":"..."}'></textarea></label>
        <label class=field>Unique request key<input name=idempotency_key required maxlength=180 placeholder="e.g. refund:order-123"></label>
        <label class=field>Expiry in hours<input name=expires_in_hours type=number min=1 max=168 value=24 required></label>
        <button class=button>Submit for human approval</button></form></section>
        <section class=panel><h2>Approval queue</h2>
        {% for item in rows %}<div class=row style="align-items:flex-start"><div style="min-width:0;flex:1"><strong>{{ item.action_type.replace('_',' ')|title }}</strong><small>{{ item.status }} · Requested by {{ item.requested_by }} · {{ item.created_at }}</small><pre style="white-space:pre-wrap;overflow-wrap:anywhere">{{ item.payload|tojson(indent=2) }}</pre><small>Expires: {{ item.expires_at }}{% if item.reviewed_by %} · Reviewed by {{ item.reviewed_by }}{% endif %}</small></div>
        {% if item.status=='pending' %}<div><form method=post action="{{ url_for('vanman_decide_approval',approval_id=item.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=decision value=approved><button class="button small">Approve</button></form><form method=post action="{{ url_for('vanman_decide_approval',approval_id=item.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=decision value=rejected><button class="button small secondary">Reject</button></form></div>{% endif %}</div>{% else %}<p class=muted>No approval requests yet.</p>{% endfor %}
        </section>""", rows=rows, actions=sorted(ALLOWED_ACTIONS))

    @app.post("/admin/approvals")
    @require_admin
    def vanman_create_approval():
        import json
        user = current_user()
        w = workspace(user)
        try:
            payload = json.loads(request.form.get("payload", ""))
            actor = str(user.get("id") or user.get("email") or "")
            with engine().begin() as conn:
                item = request_approval(
                    conn, w["id"], request.form.get("action_type"), payload, actor,
                    request.form.get("idempotency_key"),
                    request.form.get("expires_in_hours", 24),
                )
            flash("Approval request recorded as " + str(item["status"]) + ".", "success")
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            flash("Approval request not created: " + str(exc)[:220], "error")
        except Exception:
            app.logger.exception("Could not create approval request")
            flash("Approval request could not be saved. Check the approval migration and database.", "error")
        return redirect(url_for("vanman_approval_queue"))

    @app.post("/admin/approvals/<approval_id>")
    @require_admin
    def vanman_decide_approval(approval_id):
        user = current_user()
        w = workspace(user)
        decision = request.form.get("decision", "")
        reviewer = str(user.get("id") or user.get("email") or "")
        try:
            with engine().begin() as conn:
                result = decide_approval(
                    conn, w["id"], approval_id, decision, reviewer, authorized=True
                )
            flash("Decision recorded: " + result["status"] + ". No business action was executed.", "success")
        except ApprovalError as exc:
            flash("Decision not recorded: " + str(exc), "error")
        except Exception:
            app.logger.exception("Could not record approval decision")
            flash("Decision could not be recorded. Check the approval migration and database.", "error")
        return redirect(url_for("vanman_approval_queue"))
