"""Workspace-scoped Vanman Automation Centre.

Executes deterministic internal workflows only. It never moves money, changes
payment state, sends external messages, or calls arbitrary URLs/code.
"""
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from flask import Blueprint, abort, flash, redirect, request, url_for
from sqlalchemy import text

from vanman_v2.role_permissions import role_has_permission

bp = Blueprint("vanman_automation", __name__)

TRIGGERS = {
    "manual": "Run manually",
    "low_stock": "Low-stock check (hourly)",
    "invoice_overdue": "Overdue invoice check (hourly)",
    "daily_summary": "Daily business summary",
}
ACTIONS = {
    "manual": "Create an internal task",
    "low_stock": "Create a replenishment task",
    "invoice_overdue": "Create a customer follow-up task",
    "daily_summary": "Create a daily summary report",
}
SCHEDULE_MINUTES = {"low_stock": 60, "invoice_overdue": 60, "daily_summary": 1440}
MAX_RULES = 100

# Persist only states allowed by v2_suite_records' database CHECK constraint.
RULE_ACTIVE_STATUS = "open"
RULE_PAUSED_STATUS = "cancelled"
RUN_RECORD_STATUS = "completed"


def _rule_status(enabled):
    return RULE_ACTIVE_STATUS if enabled else RULE_PAUSED_STATUS


def _run_outcome(created):
    return "completed" if created else "no_actions"


def utc_now():
    return datetime.now(timezone.utc)


def _metadata(value):
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError):
            return {}
    return {}


def validate_rule(title, trigger, details=""):
    title = str(title or "").strip()
    trigger = str(trigger or "").strip()
    details = str(details or "").strip()
    if not 3 <= len(title) <= 120:
        raise ValueError("Give the automation a name between 3 and 120 characters.")
    if trigger not in TRIGGERS:
        raise ValueError("Choose a supported automation trigger.")
    if len(details) > 1200:
        raise ValueError("Automation instructions must be 1,200 characters or fewer.")
    if trigger == "manual" and len(details) < 3:
        raise ValueError("Describe the task this manual automation should create.")
    return {"title": title, "trigger": trigger, "details": details}


def inventory_low_stock_events(conn, workspace_id):
    rows = conn.execute(text("""
        select record_type, metadata
          from public.v2_suite_records
         where workspace_id=cast(:w as uuid)
           and product_key='commercepilot'
           and record_type in ('product','stock_movement')
         order by created_at, id
    """), {"w": workspace_id}).mappings()
    balances = {}
    thresholds = {}
    for row in rows:
        meta = _metadata(row["metadata"])
        sku = str(meta.get("sku") or "").strip().upper()
        if not sku:
            continue
        field = "initial_quantity" if row["record_type"] == "product" else "quantity_delta"
        try:
            quantity = Decimal(str(meta.get(field, "0")))
            if not quantity.is_finite():
                continue
            balances[sku] = balances.get(sku, Decimal("0")) + quantity
            if row["record_type"] == "product":
                threshold = Decimal(str(meta.get("low_stock_threshold", "0")))
                if threshold.is_finite() and threshold > 0:
                    thresholds[sku] = threshold
        except (InvalidOperation, ValueError, TypeError):
            continue
    return [
        {"key": "low_stock:" + sku + ":" + str(balance) + ":" + str(threshold),
         "title": "Replenish stock: " + sku,
         "details": "SKU " + sku + " has " + str(balance) +
                    " units remaining, at or below its alert threshold of " + str(threshold) + ".",
         "metadata": {"sku": sku, "balance": str(balance), "threshold": str(threshold)}}
        for sku, balance in sorted(balances.items())
        if sku in thresholds and balance <= thresholds[sku]
    ]


def overdue_invoice_events(conn, workspace_id):
    rows = conn.execute(text("""
        select id::text, title, amount_kes, due_at, status, metadata
          from public.v2_suite_records
         where workspace_id=cast(:w as uuid)
           and product_key='profitpilot'
           and record_type='invoice'
           and due_at is not null
           and due_at < current_date
           and lower(coalesce(status,'')) not in ('paid','cancelled','void')
         order by due_at asc
         limit 200
    """), {"w": workspace_id}).mappings()
    events = []
    for row in rows:
        meta = _metadata(row["metadata"])
        try:
            amount = Decimal(str(row["amount_kes"] or "0"))
            paid = Decimal(str(meta.get("paid_amount_kes", "0") or "0"))
            outstanding = max(Decimal("0"), amount - paid)
        except (InvalidOperation, ValueError, TypeError):
            continue
        if outstanding <= 0:
            continue
        invoice_id = str(row["id"])
        events.append({
            "key": "invoice_overdue:" + invoice_id,
            "title": "Follow up overdue invoice: " + str(row["title"])[:130],
            "details": "Invoice " + str(row["title"]) + " is overdue. Outstanding balance: KSh " +
                       format(outstanding, ",.2f") + ". Review the account and contact the customer using an approved channel.",
            "metadata": {"invoice_id": invoice_id, "outstanding_kes": str(outstanding),
                         "due_at": str(row["due_at"])},
        })
    return events


def daily_summary_event(conn, workspace_id):
    rows = conn.execute(text("""
        select record_type, coalesce(sum(amount_kes),0) as total, count(*) as records
          from public.v2_suite_records
         where workspace_id=cast(:w as uuid)
           and product_key='profitpilot'
           and record_type in ('income','expense','invoice')
         group by record_type
    """), {"w": workspace_id}).mappings()
    totals = {row["record_type"]: (Decimal(str(row["total"] or "0")), int(row["records"] or 0))
              for row in rows}
    income = totals.get("income", (Decimal("0"), 0))[0]
    expenses = totals.get("expense", (Decimal("0"), 0))[0]
    invoices = totals.get("invoice", (Decimal("0"), 0))[1]
    today = utc_now().date().isoformat()
    return [{
        "key": "daily_summary:" + today,
        "title": "Daily business summary · " + today,
        "details": "Recorded income: KSh " + format(income, ",.2f") +
                   "\nRecorded expenses: KSh " + format(expenses, ",.2f") +
                   "\nNet recorded result: KSh " + format(income - expenses, ",.2f") +
                   "\nInvoices on record: " + str(invoices) +
                   "\nFigures reflect Vanman records only, not bank balances or audited accounts.",
        "metadata": {"date": today, "income_kes": str(income),
                     "expenses_kes": str(expenses), "net_kes": str(income - expenses),
                     "invoice_count": invoices},
    }]


def events_for_rule(conn, workspace_id, rule):
    meta = _metadata(rule.get("metadata"))
    trigger = meta.get("trigger")
    if trigger == "low_stock":
        return inventory_low_stock_events(conn, workspace_id)
    if trigger == "invoice_overdue":
        return overdue_invoice_events(conn, workspace_id)
    if trigger == "daily_summary":
        return daily_summary_event(conn, workspace_id)
    if trigger == "manual":
        return [{
            "key": "manual:" + str(uuid4()),
            "title": str(rule.get("title") or "Manual automation task"),
            "details": str(rule.get("details") or "Review this manually triggered task."),
            "metadata": {"trigger": "manual"},
        }]
    return []


def _insert_audit(conn, workspace_id, actor_id, action, entity_id, metadata):
    conn.execute(text("""
        insert into public.v2_audit_events
          (workspace_id, actor_id, action, entity_type, entity_id, metadata)
        values (cast(:w as uuid), cast(:actor as uuid), :action, 'automation', :id,
                cast(:metadata as jsonb))
    """), {"w": workspace_id, "actor": actor_id, "action": action,
           "id": str(entity_id), "metadata": json.dumps(metadata or {})})


def execute_rule(conn, workspace_id, actor_id, rule):
    meta = _metadata(rule.get("metadata"))
    if rule.get("status") != RULE_ACTIVE_STATUS or not meta.get("enabled", True):
        raise ValueError("This automation is paused.")
    trigger = meta.get("trigger")
    if trigger not in TRIGGERS:
        raise ValueError("This automation has an unsupported trigger.")
    events = events_for_rule(conn, workspace_id, rule)
    created = 0
    duplicates = 0
    for event in events:
        dedupe_key = str(rule["id"]) + ":" + event["key"]
        exists = conn.execute(text("""
            select 1 from public.v2_suite_records
             where workspace_id=cast(:w as uuid)
               and product_key='workflowgenius'
               and record_type in ('automation_task','automation_report')
               and metadata->>'automation_dedupe_key'=:key
             limit 1
        """), {"w": workspace_id, "key": dedupe_key}).first()
        if exists:
            duplicates += 1
            continue
        is_report = trigger == "daily_summary"
        record_type = "automation_report" if is_report else "automation_task"
        record_id = str(uuid4())
        record_meta = dict(event.get("metadata") or {})
        record_meta.update({
            "automation_rule_id": str(rule["id"]),
            "automation_dedupe_key": dedupe_key,
            "trigger": trigger,
            "created_by_automation": True,
        })
        conn.execute(text("""
            insert into public.v2_suite_records
              (id,workspace_id,created_by,product_key,record_type,title,details,
               due_at,status,metadata)
            values(cast(:id as uuid),cast(:w as uuid),cast(:actor as uuid),
              'workflowgenius',:kind,:title,:details,
              case when :report then current_date else current_date + 1 end,
              'open',cast(:metadata as jsonb))
        """), {"id": record_id, "w": workspace_id, "actor": actor_id,
               "kind": record_type, "title": event["title"],
               "details": event["details"], "report": is_report,
               "metadata": json.dumps(record_meta)})
        _insert_audit(conn, workspace_id, actor_id, "automation.record.created",
                      record_id, {"rule_id": str(rule["id"]), "record_type": record_type,
                                  "trigger": trigger})
        created += 1
    run_id = str(uuid4())
    run_meta = {"rule_id": str(rule["id"]), "trigger": trigger,
                "matched": len(events), "created": created, "duplicates": duplicates}
    run_outcome = _run_outcome(created)
    run_meta["outcome"] = run_outcome
    conn.execute(text("""
        insert into public.v2_suite_records
          (id,workspace_id,created_by,product_key,record_type,title,details,status,metadata)
        values(cast(:id as uuid),cast(:w as uuid),cast(:actor as uuid),
          'workflowgenius','automation_run',:title,:details,:status,cast(:metadata as jsonb))
    """), {"id": run_id, "w": workspace_id, "actor": actor_id,
           "title": "Automation run: " + str(rule.get("title") or "Untitled")[:140],
           "details": str(created) + " action(s) created; " + str(duplicates) +
                      " duplicate(s) skipped; " + str(len(events)) + " event(s) matched.",
           "status": RUN_RECORD_STATUS, "metadata": json.dumps(run_meta)})
    _insert_audit(conn, workspace_id, actor_id, "automation.rule.executed",
                  run_id, run_meta)
    return {"run_id": run_id, "matched": len(events), "created": created,
            "duplicates": duplicates, "status": run_outcome}


def run_scheduled_once(engine, max_rules=20):
    """Execute due internal schedules once, using row locks to prevent overlap."""
    now = utc_now()
    processed = 0
    with engine.begin() as conn:
        rules = conn.execute(text("""
            select id::text,workspace_id::text,created_by::text,title,details,status,metadata
              from public.v2_suite_records
             where product_key='workflowgenius'
               and record_type='automation_rule'
               and status='open'
               and metadata->>'trigger' in ('low_stock','invoice_overdue','daily_summary')
               and (metadata->>'next_run_at' is null
                    or (metadata->>'next_run_at')::timestamptz <= now())
             order by created_at
             limit :limit
             for update skip locked
        """), {"limit": max(1, min(int(max_rules), 100))}).mappings().all()
        for rule in rules:
            meta = _metadata(rule["metadata"])
            try:
                execute_rule(conn, rule["workspace_id"], rule["created_by"], dict(rule))
                minutes = SCHEDULE_MINUTES.get(meta.get("trigger"), 60)
                meta["last_run_at"] = now.isoformat()
                meta["next_run_at"] = (now + timedelta(minutes=minutes)).isoformat()
                conn.execute(text("""
                    update public.v2_suite_records
                       set metadata=cast(:metadata as jsonb)
                     where id=cast(:id as uuid)
                       and workspace_id=cast(:w as uuid)
                """), {"metadata": json.dumps(meta), "id": rule["id"],
                       "w": rule["workspace_id"]})
                processed += 1
            except Exception:
                # A bad rule must not stop other workspaces' schedules.
                meta["last_error_at"] = now.isoformat()
                meta["next_run_at"] = (now + timedelta(minutes=15)).isoformat()
                conn.execute(text("""
                    update public.v2_suite_records
                       set metadata=cast(:metadata as jsonb)
                     where id=cast(:id as uuid)
                       and workspace_id=cast(:w as uuid)
                """), {"metadata": json.dumps(meta), "id": rule["id"],
                       "w": rule["workspace_id"]})
    return processed


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    page = helpers["page"]

    def require_permission(w, permission):
        if not role_has_permission(w.get("role"), permission):
            abort(403)

    @bp.route("/app/automation", methods=["GET", "POST"])
    @require_login
    def index():
        user = current_user()
        w = workspace(user)
        require_permission(w, "automation.read")
        if request.method == "POST":
            require_permission(w, "automation.write")
            try:
                values = validate_rule(request.form.get("title"),
                                       request.form.get("trigger"),
                                       request.form.get("details"))
                enabled = request.form.get("enabled") == "on"
                now = utc_now()
                metadata = {"trigger": values["trigger"], "enabled": enabled,
                            "next_run_at": now.isoformat() if values["trigger"] in SCHEDULE_MINUTES else None}
                rule_id = str(uuid4())
                with user_db(user) as conn:
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,status,due_at,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:actor as uuid),
                          'workflowgenius','automation_rule',:title,:details,
                          :status,case when :scheduled then current_date else null end,
                          cast(:metadata as jsonb))
                    """), {"id": rule_id, "w": w["id"], "actor": user["id"],
                           "title": values["title"], "details": values["details"],
                           "status": _rule_status(enabled),
                           "scheduled": values["trigger"] in SCHEDULE_MINUTES,
                           "metadata": json.dumps(metadata)})
                    _insert_audit(conn, w["id"], user["id"], "automation.rule.created",
                                  rule_id, {"trigger": values["trigger"], "enabled": enabled})
                flash("Automation rule saved in this workspace.", "success")
            except ValueError as exc:
                flash(str(exc), "error")
            return redirect(url_for("vanman_automation.index"))
        with user_db(user) as conn:
            rules = [dict(row) for row in conn.execute(text("""
                select id::text,title,details,status,metadata,created_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius'
                   and record_type='automation_rule'
                 order by created_at desc limit :limit
            """), {"w": w["id"], "limit": MAX_RULES}).mappings()]
            runs = [dict(row) for row in conn.execute(text("""
                select id::text,title,details,status,metadata,created_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius'
                   and record_type='automation_run'
                 order by created_at desc limit 20
            """), {"w": w["id"]}).mappings()]
            tasks = [dict(row) for row in conn.execute(text("""
                select id::text,title,details,status,due_at,created_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius'
                   and record_type='automation_task'
                 order by created_at desc limit 20
            """), {"w": w["id"]}).mappings()]
        return page("Automation Centre", """
        <style>
        .automation-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
        .automation-stat{background:#101d30;border:1px solid #2a3c56;border-radius:14px;padding:16px}
        .automation-stat strong{display:block;font-size:24px;margin-top:6px}
        .automation-item{padding:14px 0;border-bottom:1px solid #263449}
        .automation-item:last-child{border-bottom:0}
        .automation-item p{white-space:pre-wrap;overflow-wrap:anywhere}
        .automation-item form{display:inline-block;margin:6px 6px 0 0}
        .automation-note{border:1px solid #42516b;background:#101b2c;border-radius:12px;padding:14px;color:#c5d2e6}
        </style>
        <div class=heading><div><div class=eyebrow>VANMAN ONE · BUSINESS AUTOMATION</div>
        <h1>Automation Centre</h1><p class=muted>Build workspace-scoped rules, run internal checks and review every action.</p></div></div>
        <section class=automation-grid>
          <article class=automation-stat><span class=muted>Saved rules</span><strong>{{ rules|length }}</strong></article>
          <article class=automation-stat><span class=muted>Recent executions</span><strong>{{ runs|length }}</strong></article>
          <article class=automation-stat><span class=muted>Open automation tasks</span><strong>{{ tasks|selectattr('status','equalto','open')|list|length }}</strong></article>
        </section>
        <div class=automation-note><strong>Execution boundaries:</strong> Vanman can create internal tasks and reports from your workspace data. It does not move money, change payment status, send WhatsApp messages, contact customers, or run arbitrary code. Scheduled checks use the existing V2 worker when enabled; manual runs work from this page.</div>
        <div class=automation-grid style="margin-top:18px">
          <section class=panel><h2>Create an automation</h2>
          <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
          <label class=field>Automation name<input name=title required minlength=3 maxlength=120 placeholder="e.g. Alert me when stock is low"></label>
          <label class=field>Trigger<select name=trigger required>{% for key,label in triggers.items() %}<option value="{{ key }}">{{ label }}</option>{% endfor %}</select></label>
          <label class=field>Task instructions<textarea name=details rows=4 maxlength=1200 placeholder="Describe the task Vanman should create. Required for manual rules."></textarea></label>
          <label class=field><input type=checkbox name=enabled checked style="display:inline;width:auto"> Enable this rule</label>
          <button class=button>Save automation</button></form>
          <p class=brief>Templates: low-stock replenishment, overdue invoice follow-up, daily summary and manual task creation.</p>
          </section>
          <section class=panel><h2>My automations</h2>
          {% for rule in rules %}<article class=automation-item><strong>{{ rule.title }}</strong>
          <p class=muted>{{ triggers.get(rule.metadata.get('trigger',''), 'Unknown trigger') }} · {{ 'Active' if rule.status == 'open' else 'Paused' }}</p>
          {% if rule.details %}<p>{{ rule.details }}</p>{% endif %}
          <form method=post action="{{ url_for('vanman_automation.run_rule',rule_id=rule.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button small">Run now</button></form>
          <form method=post action="{{ url_for('vanman_automation.toggle_rule',rule_id=rule.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button secondary small">{{ 'Pause' if rule.status=='open' else 'Enable' }}</button></form>
          </article>{% else %}<p class=muted>No automations created yet.</p>{% endfor %}
          </section>
          <section class=panel><h2>Execution history</h2>
          {% for run in runs %}<article class=automation-item><strong>{{ run.title }}</strong><p>{{ run.details }}</p><small>{{ run.metadata.get('outcome', run.status)|replace('_',' ')|title }} · {{ run.created_at }}</small></article>
          {% else %}<p class=muted>No executions yet.</p>{% endfor %}
          </section>
          <section class=panel><h2>Tasks created by automation</h2>
          {% for task in tasks %}<article class=automation-item><strong>{{ task.title }}</strong><p>{{ task.details }}</p><small>{{ task.status|title }} · Due {{ task.due_at or 'Not set' }}</small></article>
          {% else %}<p class=muted>No automation tasks yet.</p>{% endfor %}
          </section>
        </div>
        """, rules=rules, runs=runs, tasks=tasks, triggers=TRIGGERS)

    @bp.post("/app/automation/<rule_id>/run")
    @require_login
    def run_rule(rule_id):
        user = current_user()
        w = workspace(user)
        require_permission(w, "automation.write")
        with user_db(user) as conn:
            rule = conn.execute(text("""
                select id::text,title,details,status,metadata,created_by::text
                  from public.v2_suite_records
                 where id=cast(:id as uuid)
                   and workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius'
                   and record_type='automation_rule'
                 for update
            """), {"id": rule_id, "w": w["id"]}).mappings().first()
            if not rule:
                abort(404)
            try:
                result = execute_rule(conn, w["id"], user["id"], dict(rule))
                flash("Automation ran: " + str(result["created"]) +
                      " action(s) created; " + str(result["duplicates"]) +
                      " duplicate(s) skipped.", "success")
            except ValueError as exc:
                flash(str(exc), "error")
        return redirect(url_for("vanman_automation.index"))

    @bp.post("/app/automation/<rule_id>/toggle")
    @require_login
    def toggle_rule(rule_id):
        user = current_user()
        w = workspace(user)
        require_permission(w, "automation.write")
        with user_db(user) as conn:
            rule = conn.execute(text("""
                select id::text,status,metadata from public.v2_suite_records
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                   and product_key='workflowgenius' and record_type='automation_rule'
                 for update
            """), {"id": rule_id, "w": w["id"]}).mappings().first()
            if not rule:
                abort(404)
            next_status = RULE_PAUSED_STATUS if rule["status"] == RULE_ACTIVE_STATUS else RULE_ACTIVE_STATUS
            next_label = "paused" if next_status == RULE_PAUSED_STATUS else "active"
            meta = _metadata(rule["metadata"])
            meta["enabled"] = next_status == RULE_ACTIVE_STATUS
            if next_status == RULE_ACTIVE_STATUS and meta.get("trigger") in SCHEDULE_MINUTES:
                meta["next_run_at"] = utc_now().isoformat()
            conn.execute(text("""
                update public.v2_suite_records
                   set status=:status,metadata=cast(:metadata as jsonb)
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
            """), {"status": next_status, "metadata": json.dumps(meta),
                   "id": rule_id, "w": w["id"]})
            _insert_audit(conn, w["id"], user["id"], "automation.rule." + next_label,
                          rule_id, {"status": next_status})
        flash("Automation " + next_label + ".", "success")
        return redirect(url_for("vanman_automation.index"))

    app.register_blueprint(bp)
