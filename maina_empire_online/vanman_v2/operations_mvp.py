"""Workspace-scoped internal collaboration and field service workflows for Vanman MVP.

Uses the existing RLS-protected suite record store and existing human approval
queue. No new paid services, external messaging providers, or destructive schema
changes are introduced.
"""
import json
import re
from decimal import Decimal, InvalidOperation
from datetime import date
from uuid import uuid4

from flask import Blueprint, abort, flash, redirect, request, url_for
from sqlalchemy import text

bp = Blueprint("vanman_ops_mvp", __name__)

APPROVER_ROLES = frozenset({"owner", "admin"})
MAX_MESSAGE = 4000
MAX_ARTICLE = 12000
MAX_REPORT = 5000


def clean_text(value, label, minimum=2, maximum=180):
    value = str(value or "").strip()
    if not minimum <= len(value) <= maximum:
        raise ValueError(f"Enter {label} using {minimum}–{maximum} characters.")
    return value


def valid_schedule(day, time_value):
    day = str(day or "").strip()
    time_value = str(time_value or "").strip()
    try:
        date.fromisoformat(day)
    except ValueError as exc:
        raise ValueError("Choose a valid service date.") from exc
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time_value):
        raise ValueError("Choose a valid appointment time.")
    return day, time_value


def nonnegative_decimal(value, label):
    try:
        amount = Decimal(str(value or "0"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Enter a valid {label}.")
    if not amount.is_finite() or amount < 0 or amount > Decimal("1000000000"):
        raise ValueError(f"{label.title()} must be between zero and 1,000,000,000.")
    return str(amount.quantize(Decimal("0.01")))


def calculate_job_cost(materials_cost, labour_hours, labour_rate):
    """Return a finite KSh job cost from saved materials and labour inputs."""
    materials = nonnegative_decimal(materials_cost, "materials cost")
    hours = nonnegative_decimal(labour_hours, "labour hours")
    rate = nonnegative_decimal(labour_rate, "labour rate")
    return (Decimal(materials) + Decimal(hours) * Decimal(rate)).quantize(Decimal("0.01"))


def valid_job_transition(current, target):
    allowed = {
        "open": {"in_progress", "cancelled"},
        "in_progress": {"completed", "cancelled"},
        "completed": set(),
        "cancelled": set(),
    }
    if target not in allowed.get(str(current or ""), set()):
        raise ValueError("Move a job from open to in progress, then completed, or cancel it.")
    return target


def can_write(workspace_context, permission):
    """Check a named capability instead of granting writes by broad role label."""
    from vanman_v2.role_permissions import role_has_permission
    return bool(workspace_context and role_has_permission(workspace_context.get("role"), permission))


def can_write_any(workspace_context, permissions):
    return any(can_write(workspace_context, permission) for permission in permissions)


def can_request_approval(workspace_context):
    """Members with a relevant operational capability may request review."""
    return can_write_any(workspace_context, (
        "finance.write", "automation.write", "support.write", "integrations.write"
    ))


def can_approve(workspace_context):
    return bool(workspace_context and workspace_context.get("role") in APPROVER_ROLES)


def write_audit_event(conn, workspace_id, actor_id, action, entity_type, entity_id, metadata=None):
    """Append a workspace-scoped audit event in the same transaction as the change."""
    conn.execute(text("""
        insert into public.v2_audit_events
          (workspace_id, actor_id, action, entity_type, entity_id, metadata)
        values (cast(:workspace_id as uuid), cast(:actor_id as uuid), :action,
                :entity_type, :entity_id, cast(:metadata as jsonb))
    """), {
        "workspace_id": workspace_id, "actor_id": actor_id, "action": action,
        "entity_type": entity_type, "entity_id": str(entity_id),
        "metadata": json.dumps(metadata or {}),
    })


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    engine = helpers["engine"]
    page = helpers["page"]

    def actor_id(user):
        return str(user.get("id") or user.get("email") or "")

    def read_records(user, w, record_type, limit=150):
        with user_db(user) as conn:
            rows = [dict(row) for row in conn.execute(text("""
                select id::text, title, details, status, due_at, metadata, created_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius' and record_type=:kind
                 order by created_at desc limit :limit
            """), {"w": w["id"], "kind": record_type, "limit": limit}).mappings()]
        for row in rows:
            row["metadata"] = row.get("metadata") or {}
        return rows

    @bp.route("/app/team/messages", methods=["GET", "POST"])
    @require_login
    def team_messages():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            if not can_write(w, "team.message"):
                abort(403)
            try:
                subject = clean_text(request.form.get("subject"), "subject", 2, 180)
                body = clean_text(request.form.get("body"), "message", 2, MAX_MESSAGE)
                metadata = json.dumps({
                    "author": str(user.get("email") or user.get("username") or actor_id(user))[:180],
                    "visibility": "workspace_internal",
                })
                with user_db(user) as conn:
                    message_id = str(uuid4())
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'workflowgenius','internal_message',:title,:details,'completed',
                          cast(:metadata as jsonb))
                    """), {"id": message_id, "w": w["id"], "u": user["id"],
                           "title": subject, "details": body, "metadata": metadata})
                    write_audit_event(conn, w["id"], user["id"], "team.message.created",
                                      "suite_record", message_id, {"subject": subject})
                flash("Internal message posted to this workspace.", "success")
                return redirect(url_for("vanman_ops_mvp.team_messages"))
            except ValueError as exc:
                flash(str(exc), "error")
        rows = read_records(user, w, "internal_message")
        return page("Internal messaging", """
        <div class=heading><div><div class=eyebrow>TEAM WORKSPACE</div><h1>Internal messaging</h1>
        <p class=muted>Workspace-only announcements and team conversations. These messages are not sent to customers.</p></div></div>
        <div class=split><section class=panel><h2>Post a message</h2>
        {% if can_write %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Subject<input name=subject required minlength=2 maxlength=180></label>
        <label class=field>Message<textarea name=body required minlength=2 maxlength=4000 rows=5></textarea></label>
        <button class=button>Post to team</button></form>{% else %}<p class=muted>Your role has read-only access.</p>{% endif %}</section>
        <section class=panel><h2>Team messages · {{ rows|length }}</h2>
        {% for r in rows %}<article class=row style="display:block"><strong>{{ r.title }}</strong>
        <small>{{ r.metadata.get('author','Team member') }} · {{ r.created_at.strftime('%d %b %Y, %H:%M') }}</small>
        <p style="white-space:pre-wrap;overflow-wrap:anywhere">{{ r.details }}</p></article>
        {% else %}<p class=muted>No internal messages yet.</p>{% endfor %}</section></div>
        """, rows=rows, can_write=can_write(w, "team.message"))

    @bp.route("/app/knowledge", methods=["GET", "POST"])
    @require_login
    def knowledge_base():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            if not can_write_any(w, ("support.write", "automation.write")):
                abort(403)
            try:
                title = clean_text(request.form.get("title"), "article title", 2, 180)
                category = clean_text(request.form.get("category"), "category", 2, 80)
                body = clean_text(request.form.get("body"), "article content", 2, MAX_ARTICLE)
                metadata = json.dumps({
                    "category": category,
                    "author": str(user.get("email") or user.get("username") or actor_id(user))[:180],
                    "visibility": "workspace_internal",
                })
                with user_db(user) as conn:
                    article_id = str(uuid4())
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'workflowgenius','knowledge_article',:title,:body,'completed',
                          cast(:metadata as jsonb))
                    """), {"id": article_id, "w": w["id"], "u": user["id"],
                           "title": title, "body": body, "metadata": metadata})
                    write_audit_event(conn, w["id"], user["id"], "knowledge.article.created",
                                      "suite_record", article_id, {"category": category})
                flash("Knowledge article saved in this workspace.", "success")
                return redirect(url_for("vanman_ops_mvp.knowledge_base"))
            except ValueError as exc:
                flash(str(exc), "error")
        query = str(request.args.get("q") or "").strip()[:100]
        rows = read_records(user, w, "knowledge_article", 300)
        if query:
            needle = query.casefold()
            rows = [r for r in rows if needle in r["title"].casefold()
                    or needle in r["details"].casefold()
                    or needle in str(r["metadata"].get("category", "")).casefold()]
        return page("Knowledge base", """
        <div class=heading><div><div class=eyebrow>TEAM KNOWLEDGE</div><h1>Knowledge base</h1>
        <p class=muted>Keep approved procedures, answers, onboarding notes and operating guides in one searchable workspace library.</p></div></div>
        <div class=split><section class=panel><h2>Add an article</h2>
        {% if can_write %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Article title<input name=title required maxlength=180></label>
        <label class=field>Category<input name=category required maxlength=80 placeholder="e.g. Customer support"></label>
        <label class=field>Content<textarea name=body required maxlength=12000 rows=8></textarea></label>
        <button class=button>Save article</button></form>{% else %}<p class=muted>Your role has read-only access.</p>{% endif %}</section>
        <section class=panel><h2>Search the library</h2><form method=get><label class=field>Search title, category or content<input name=q value="{{ query }}" maxlength=100 placeholder="Search procedures and answers"></label><button class="button secondary">Search</button></form>
        {% for r in rows %}<article class=row style="display:block"><strong>{{ r.title }}</strong><small>{{ r.metadata.get('category','General') }} · {{ r.created_at.strftime('%d %b %Y') }} · {{ r.metadata.get('author','Team member') }}</small><p style="white-space:pre-wrap;overflow-wrap:anywhere">{{ r.details }}</p></article>
        {% else %}<p class=muted>No matching articles. Add the first guide above.</p>{% endfor %}</section></div>
        """, rows=rows, query=query, can_write=can_write_any(w, ("support.write", "automation.write")))

    @bp.route("/app/field-service", methods=["GET", "POST"])
    @require_login
    def field_service():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            if not can_write_any(w, ("tasks.write", "sales.write", "support.write")):
                abort(403)
            try:
                customer = clean_text(request.form.get("customer"), "customer name", 2, 140)
                technician = clean_text(request.form.get("technician"), "technician name", 2, 140)
                service = clean_text(request.form.get("service"), "service description", 2, 180)
                address = clean_text(request.form.get("address"), "service address", 3, 240)
                day, time_value = valid_schedule(request.form.get("service_date"), request.form.get("service_time"))
                materials_cost = nonnegative_decimal(request.form.get("materials_cost_kes"), "materials cost")
                labour_hours = nonnegative_decimal(request.form.get("labour_hours"), "labour hours")
                labour_rate = nonnegative_decimal(request.form.get("labour_rate_kes"), "labour rate")
                job_cost = calculate_job_cost(materials_cost, labour_hours, labour_rate)
                metadata = json.dumps({
                    "customer": customer, "technician": technician, "service_address": address,
                    "job_total_cost_kes": str(job_cost),
                    "service_time": time_value, "materials": str(request.form.get("materials") or "").strip()[:1200],
                    "materials_cost_kes": materials_cost, "labour_hours": labour_hours,
                    "labour_rate_kes": labour_rate, "service_report": "",
                    "report_status": "not_submitted",
                })
                with user_db(user) as conn:
                    # Serialize the technician/day slot before checking for overlaps.
                    lock_key = "vanman-field-service:" + str(w["id"]) + ":" + technician.casefold() + ":" + day
                    conn.execute(text("select pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
                                 {"lock_key": lock_key})
                    conflict = conn.execute(text("""
                        select 1 from public.v2_suite_records
                         where workspace_id=cast(:w as uuid)
                           and product_key='workflowgenius' and record_type='field_service_job'
                           and status in ('open','in_progress')
                           and due_at=cast(:day as date)
                           and lower(metadata->>'technician')=lower(:technician)
                           and metadata->>'service_time'=:time
                         limit 1
                    """), {"w": w["id"], "day": day, "technician": technician, "time": time_value}).first()
                    if conflict:
                        raise ValueError("That technician already has an active job at this date and time.")
                    job_id = str(uuid4())
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,due_at,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'workflowgenius','field_service_job',:title,:details,
                          cast(:due as date),'open',cast(:metadata as jsonb))
                    """), {"id": job_id, "w": w["id"], "u": user["id"],
                           "title": service, "details": "Service for " + customer + " · " + address,
                           "due": day, "metadata": metadata})
                    write_audit_event(conn, w["id"], user["id"], "field_service.job.created",
                                      "suite_record", job_id, {"technician": technician, "service_date": day})
                flash("Field service appointment scheduled.", "success")
                return redirect(url_for("vanman_ops_mvp.field_service"))
            except ValueError as exc:
                flash(str(exc), "error")
        rows = read_records(user, w, "field_service_job")
        return page("Field service & scheduling", """
        <div class=heading><div><div class=eyebrow>FIELD OPERATIONS</div><h1>Field service & scheduling</h1>
        <p class=muted>Schedule technicians, manage on-site work, record job materials and labour, and capture customer service reports.</p></div></div>
        <div class=split><section class=panel><h2>Schedule a service appointment</h2>
        {% if can_write %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Customer name<input name=customer required maxlength=140></label>
        <label class=field>Service / job description<input name=service required maxlength=180></label>
        <label class=field>Technician<input name=technician required maxlength=140></label>
        <label class=field>On-site address<input name=address required maxlength=240></label>
        <div class=fields><label class=field>Date<input type=date name=service_date required></label><label class=field>Time<input type=time name=service_time required></label></div>
        <label class=field>Materials used / required<textarea name=materials rows=2 maxlength=1200></textarea></label>
        <div class=fields><label class=field>Materials cost (KSh)<input name=materials_cost_kes type=number min=0 step=.01 value=0></label>
        <label class=field>Labour hours<input name=labour_hours type=number min=0 step=.25 value=0></label>
        <label class=field>Labour rate per hour (KSh)<input name=labour_rate_kes type=number min=0 step=.01 value=0></label></div>
        <button class=button>Schedule job</button></form>{% else %}<p class=muted>Your role has read-only access.</p>{% endif %}</section>
        <section class=panel><h2>Scheduled jobs · {{ rows|length }}</h2>
        {% for r in rows %}<article class=row style="display:block"><strong>{{ r.title }}</strong>
        <small>{{ r.metadata.get('customer') }} · {{ r.metadata.get('technician') }} · {{ r.due_at }} at {{ r.metadata.get('service_time') }}</small>
        <small>{{ r.metadata.get('service_address') }}</small>
        <small>Materials: {{ r.metadata.get('materials') or 'Not recorded' }} · KSh {{ r.metadata.get('materials_cost_kes','0') }}</small>
        <small>Labour: {{ r.metadata.get('labour_hours','0') }} hours × KSh {{ r.metadata.get('labour_rate_kes','0') }}/hour</small>
        <small>Estimated job cost: KSh {{ r.metadata.get('job_total_cost_kes','0') }}</small>
        <small>Status: {{ r.status|replace('_',' ')|title }} · Report: {{ r.metadata.get('report_status','not_submitted')|replace('_',' ')|title }}</small>
        {% if can_write %}<form method=post action="{{ url_for('vanman_ops_mvp.update_job_status',job_id=r.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Update job status<select name=status><option value=in_progress>In progress</option><option value=completed>Completed</option><option value=cancelled>Cancelled</option></select></label><button class="button small secondary">Update status</button></form>
        <form method=post action="{{ url_for('vanman_ops_mvp.service_report',job_id=r.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Customer service report<textarea name=service_report rows=3 maxlength=5000 required placeholder="Work completed, findings, customer feedback and follow-up needed"></textarea></label><button class="button small secondary">Save service report</button></form>{% endif %}
        {% if r.metadata.get('service_report') %}<p style="white-space:pre-wrap">{{ r.metadata.get('service_report') }}</p>{% endif %}</article>
        {% else %}<p class=muted>No field jobs scheduled yet.</p>{% endfor %}</section></div>
        """, rows=rows, can_write=can_write_any(w, ("tasks.write", "sales.write", "support.write")))

    @bp.post("/app/field-service/<job_id>/status")
    @require_login
    def update_job_status(job_id):
        user = current_user()
        w = workspace(user)
        if not can_write_any(w, ("tasks.write", "sales.write", "support.write")):
            abort(403)
        target = str(request.form.get("status") or "").strip()
        try:
            with user_db(user) as conn:
                row = conn.execute(text("""
                    select status from public.v2_suite_records
                     where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                       and product_key='workflowgenius' and record_type='field_service_job'
                     for update
                """), {"id": job_id, "w": w["id"]}).mappings().first()
                if not row:
                    abort(404)
                target = valid_job_transition(row["status"], target)
                conn.execute(text("""
                    update public.v2_suite_records set status=:status,updated_at=now()
                     where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                """), {"status": target, "id": job_id, "w": w["id"]})
                write_audit_event(conn, w["id"], user["id"], "field_service.job.status_updated",
                                  "suite_record", job_id, {"status": target})
            flash("Field service job status updated.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("vanman_ops_mvp.field_service"))

    @bp.post("/app/field-service/<job_id>/report")
    @require_login
    def service_report(job_id):
        user = current_user()
        w = workspace(user)
        if not can_write_any(w, ("tasks.write", "sales.write", "support.write")):
            abort(403)
        try:
            report = clean_text(request.form.get("service_report"), "service report", 2, MAX_REPORT)
            with user_db(user) as conn:
                row = conn.execute(text("""
                    select metadata from public.v2_suite_records
                     where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                       and product_key='workflowgenius' and record_type='field_service_job'
                     for update
                """), {"id": job_id, "w": w["id"]}).mappings().first()
                if not row:
                    abort(404)
                metadata = row["metadata"] or {}
                metadata.update({"service_report": report, "report_status": "submitted",
                                 "report_submitted_by": actor_id(user)})
                conn.execute(text("""
                    update public.v2_suite_records
                       set metadata=cast(:metadata as jsonb),updated_at=now()
                     where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                """), {"metadata": json.dumps(metadata), "id": job_id, "w": w["id"]})
                write_audit_event(conn, w["id"], user["id"], "field_service.report.saved",
                                  "suite_record", job_id, {"report_status": "submitted"})
            flash("Customer service report saved.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("vanman_ops_mvp.field_service"))

    @bp.route("/app/approvals", methods=["GET", "POST"])
    @require_login
    def approvals():
        user = current_user()
        w = workspace(user)
        from vanman_v2.approvals import ALLOWED_ACTIONS, request_approval
        if request.method == "POST":
            if not can_request_approval(w):
                abort(403)
            try:
                payload = json.loads(request.form.get("payload") or "")
                with engine().begin() as conn:
                    item = request_approval(
                        conn, w["id"], request.form.get("action_type"), payload,
                        actor_id(user), request.form.get("idempotency_key"),
                        request.form.get("expires_in_hours", 24),
                    )
                    write_audit_event(conn, w["id"], user["id"], "approval.requested",
                                      "approval_request", item["id"], {"action_type": item["action_type"]})
                flash("Approval request recorded as " + str(item["status"]) + ".", "success")
                return redirect(url_for("vanman_ops_mvp.approvals"))
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                flash("Approval request not created: " + str(exc)[:220], "error")
        with engine().connect() as conn:
            rows = [dict(row) for row in conn.execute(text("""
                select id::text, action_type, payload, requested_by, status,
                       created_at, expires_at, reviewed_by, reviewed_at
                  from public.v2_approval_requests
                 where workspace_id=cast(:w as uuid)
                 order by case when status='pending' then 0 else 1 end, created_at desc
                 limit 100
            """), {"w": w["id"]}).mappings()]
        return page("Approval management", """
        <div class=heading><div><div class=eyebrow>WORKSPACE GOVERNANCE</div><h1>Approval management</h1>
        <p class=muted>Require a second person to review sensitive requests. Approval records a decision only; it never executes a payment, deletion or message by itself.</p></div></div>
        <div class=split><section class=panel><h2>Request an approval</h2>{% if can_write %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Action<select name=action_type required>{% for action in actions %}<option value="{{ action }}">{{ action.replace('_',' ')|title }}</option>{% endfor %}</select></label>
        <label class=field>Request details (JSON)<textarea name=payload rows=5 required placeholder='{"reason":"...","reference":"..."}'></textarea></label>
        <label class=field>Unique request key<input name=idempotency_key required maxlength=180></label>
        <label class=field>Expiry in hours<input name=expires_in_hours type=number min=1 max=168 value=24 required></label>
        <button class=button>Submit request</button></form>{% else %}<p class=muted>Your role has read-only access.</p>{% endif %}</section>
        <section class=panel><h2>Requests · {{ rows|length }}</h2>
        {% for item in rows %}<article class=row style="display:block"><strong>{{ item.action_type.replace('_',' ')|title }}</strong>
        <small>{{ item.status|title }} · Requested by {{ item.requested_by }} · {{ item.created_at }}</small>
        <pre style="white-space:pre-wrap;overflow-wrap:anywhere">{{ item.payload|tojson(indent=2) }}</pre>
        <small>Expires {{ item.expires_at }}{% if item.reviewed_by %} · Reviewed by {{ item.reviewed_by }}{% endif %}</small>
        {% if can_approve and item.status == 'pending' and item.requested_by != actor %}<div class=fields><form method=post action="{{ url_for('vanman_ops_mvp.decide_approval_route',approval_id=item.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=decision value=approved><button class="button small">Approve</button></form>
        <form method=post action="{{ url_for('vanman_ops_mvp.decide_approval_route',approval_id=item.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=decision value=rejected><button class="button small secondary">Reject</button></form></div>{% endif %}</article>
        {% else %}<p class=muted>No approval requests yet.</p>{% endfor %}</section></div>
        """, rows=rows, actions=sorted(ALLOWED_ACTIONS), actor=actor_id(user),
            can_write=can_request_approval(w), can_approve=can_approve(w))

    @bp.post("/app/approvals/<approval_id>")
    @require_login
    def decide_approval_route(approval_id):
        user = current_user()
        w = workspace(user)
        if not can_approve(w):
            abort(403)
        from vanman_v2.approvals import ApprovalError, decide_approval
        decision = request.form.get("decision", "")
        try:
            with engine().begin() as conn:
                result = decide_approval(conn, w["id"], approval_id, decision,
                                         actor_id(user), authorized=True)
                write_audit_event(conn, w["id"], user["id"], "approval.decision_recorded",
                                  "approval_request", approval_id, {"decision": result["status"]})
            flash("Decision recorded: " + result["status"] + ". No business action was executed.", "success")
        except ApprovalError as exc:
            flash("Decision not recorded: " + str(exc), "error")
        return redirect(url_for("vanman_ops_mvp.approvals"))

    app.register_blueprint(bp)
