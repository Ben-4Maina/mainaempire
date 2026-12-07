"""AutoBiz AI: SME customer, appointment, task and in-app reminder MVP."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, flash, redirect, request, url_for
from sqlalchemy import text

bp = Blueprint("vanman_autobiz", __name__)
KENYA_TZ = ZoneInfo("Africa/Nairobi")


def parse_local_datetime(value, required=False):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValueError("Choose a date and time.")
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Enter a valid date and time.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KENYA_TZ)
    return parsed.astimezone(timezone.utc)


def local_label(value):
    if not value:
        return "Not scheduled"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(KENYA_TZ).strftime("%d %b %Y, %I:%M %p")


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    page = helpers["page"]

    def audit(conn, user, workspace_id, action, entity_type, entity_id):
        conn.execute(text("""
            insert into public.v2_audit_events
              (workspace_id, actor_id, action, entity_type, entity_id, metadata)
            values
              (cast(:w as uuid), cast(:u as uuid), :action, :kind, :id, '{}'::jsonb)
        """), {"w": workspace_id, "u": user["id"], "action": action,
               "kind": entity_type, "id": str(entity_id)})

    @bp.get("/app/autobiz")
    @require_login
    def index():
        user = current_user()
        w = workspace(user)
        now = datetime.now(timezone.utc)
        with user_db(user) as conn:
            contacts = [dict(row) for row in conn.execute(text("""
                select id::text, name, company, email, phone
                from public.v2_crm_contacts
                where workspace_id=cast(:w as uuid)
                order by name limit 500
            """), {"w": w["id"]}).mappings()]
            appointments = [dict(row) for row in conn.execute(text("""
                select a.id::text, a.title, a.description, a.starts_at, a.ends_at,
                       a.status, a.reminder_minutes, c.name contact_name
                from public.v2_autobiz_appointments a
                left join public.v2_crm_contacts c
                  on c.id=a.contact_id and c.workspace_id=a.workspace_id
                where a.workspace_id=cast(:w as uuid)
                  and a.starts_at >= now() - interval '7 days'
                order by a.starts_at limit 60
            """), {"w": w["id"]}).mappings()]
            tasks = [dict(row) for row in conn.execute(text("""
                select t.id::text, t.title, t.description, t.due_at,
                       t.priority, t.status, c.name contact_name
                from public.v2_autobiz_tasks t
                left join public.v2_crm_contacts c
                  on c.id=t.contact_id and c.workspace_id=t.workspace_id
                where t.workspace_id=cast(:w as uuid)
                order by case when t.status='open' then 0 else 1 end,
                         t.due_at nulls last, t.created_at desc
                limit 100
            """), {"w": w["id"]}).mappings()]

        reminder_items = []
        for appt in appointments:
            starts = appt["starts_at"]
            if starts.tzinfo is None:
                starts = starts.replace(tzinfo=timezone.utc)
            reminder_at = starts - timedelta(minutes=int(appt["reminder_minutes"]))
            if appt["status"] == "scheduled" and reminder_at <= now <= starts:
                reminder_items.append({
                    "label": appt["title"], "when": local_label(starts),
                    "detail": "Appointment reminder due" +
                              ((" · " + appt["contact_name"]) if appt["contact_name"] else "")
                })
        for task in tasks:
            due = task["due_at"]
            if task["status"] == "open" and due:
                if due.tzinfo is None:
                    due = due.replace(tzinfo=timezone.utc)
                if due <= now + timedelta(hours=24):
                    reminder_items.append({
                        "label": task["title"], "when": local_label(due),
                        "detail": ("Overdue task" if due < now else "Task due within 24 hours") +
                                  ((" · " + task["contact_name"]) if task["contact_name"] else "")
                    })

        for appt in appointments:
            appt["starts_label"] = local_label(appt["starts_at"])
            appt["ends_label"] = local_label(appt["ends_at"]) if appt["ends_at"] else ""
        for task in tasks:
            task["due_label"] = local_label(task["due_at"]) if task["due_at"] else "No due date"

        return page("AutoBiz AI", """<div class=heading><div><div class=eyebrow>MAINA-AI · SME OPERATIONS</div><h1>AutoBiz AI</h1><p class=muted>Keep customers, appointments and follow-ups organised in one workspace.</p></div><span class=role>Early access · MVP</span></div>
        <div class=metrics><div class=metric><span>Customers</span><strong>{{ contacts|length }}</strong><small>From your Vanman CRM</small></div><div class=metric><span>Appointments</span><strong>{{ appointments|length }}</strong><small>Recent and upcoming</small></div><div class=metric><span>Open tasks</span><strong>{{ open_tasks }}</strong><small>Follow-ups to complete</small></div><div class=metric><span>Reminders</span><strong>{{ reminders|length }}</strong><small>Due now or within 24 hours</small></div></div>
        <section class=panel><h2>Reminders and follow-ups</h2>{% for r in reminders %}<div class=row><div><strong>{{ r.label }}</strong><small>{{ r.detail }} · {{ r.when }}</small></div><span class=status>Action needed</span></div>{% else %}<p class=muted>No reminders due right now. Upcoming appointment reminders and task due dates will appear here.</p>{% endfor %}</section>
        <div class=split><section class=panel><h2>Schedule an appointment</h2><form method=post action="{{ url_for('vanman_autobiz.create_appointment') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Appointment title<input name=title required minlength=2 maxlength=180 placeholder="Consultation with a customer"></label><label class=field>Customer (optional)<select name=contact_id><option value="">No customer linked</option>{% for c in contacts %}<option value="{{ c.id }}">{{ c.name }}{% if c.company %} · {{ c.company }}{% endif %}</option>{% endfor %}</select></label><label class=field>Starts (Kenya time)<input type=datetime-local name=starts_at required></label><label class=field>Ends (optional)<input type=datetime-local name=ends_at></label><label class=field>Reminder before appointment<select name=reminder_minutes><option value=0>At appointment time</option><option value=15>15 minutes</option><option value=30 selected>30 minutes</option><option value=60>1 hour</option><option value=1440>1 day</option></select></label><label class=field>Notes<textarea name=description rows=2 maxlength=3000></textarea></label><button class=button>Save appointment</button></form></section>
        <section class=panel><h2>Create a follow-up task</h2><form method=post action="{{ url_for('vanman_autobiz.create_task') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Task title<input name=title required minlength=2 maxlength=180 placeholder="Call customer with quotation"></label><label class=field>Customer (optional)<select name=contact_id><option value="">No customer linked</option>{% for c in contacts %}<option value="{{ c.id }}">{{ c.name }}{% if c.company %} · {{ c.company }}{% endif %}</option>{% endfor %}</select></label><label class=field>Due date (optional)<input type=datetime-local name=due_at></label><label class=field>Priority<select name=priority><option value=normal>Normal</option><option value=high>High</option><option value=low>Low</option></select></label><label class=field>Notes<textarea name=description rows=2 maxlength=3000></textarea></label><button class=button>Create task</button></form></section></div>
        <section class=panel><h2>Appointments</h2>{% for a in appointments %}<div class=row><div><strong>{{ a.title }}</strong><small>{{ a.starts_label }}{% if a.contact_name %} · {{ a.contact_name }}{% endif %}</small></div><div><span class=status>{{ a.status }}</span>{% if a.status=='scheduled' %}<form class=inline method=post action="{{ url_for('vanman_autobiz.appointment_status',appointment_id=a.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=status value=completed><button class='button small secondary'>Complete</button></form><form class=inline method=post action="{{ url_for('vanman_autobiz.appointment_status',appointment_id=a.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=status value=cancelled><button class='button small secondary'>Cancel</button></form>{% endif %}</div></div>{% else %}<p class=muted>No appointments yet.</p>{% endfor %}</section>
        <section class=panel><h2>Tasks and follow-ups</h2>{% for t in tasks %}<div class=row><div><strong>{{ t.title }}</strong><small>{{ t.due_label }}{% if t.contact_name %} · {{ t.contact_name }}{% endif %} · {{ t.priority }} priority</small></div><div><span class=status>{{ t.status }}</span>{% if t.status=='open' %}<form class=inline method=post action="{{ url_for('vanman_autobiz.complete_task',task_id=t.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small secondary'>Mark done</button></form>{% endif %}</div></div>{% else %}<p class=muted>No tasks yet.</p>{% endfor %}</section>
        <section class=panel><h2>Customer records</h2><p class=muted>AutoBiz AI uses your existing workspace CRM contacts, so customer records are not duplicated.</p><a class=button secondary href="{{ url_for('crm') }}">Open customer CRM</a></section>
        <section class='panel warning'><strong>Reminder delivery:</strong> These are in-app reminders shown when a workspace member opens AutoBiz AI. Email, SMS and WhatsApp delivery are not enabled in this first release.</section>
        """, contacts=contacts, appointments=appointments, tasks=tasks,
        open_tasks=sum(1 for task in tasks if task["status"] == "open"),
        reminders=reminder_items)

    @bp.post("/app/autobiz/appointments")
    @require_login
    def create_appointment():
        user = current_user()
        w = workspace(user)
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        contact_id = (request.form.get("contact_id") or "").strip() or None
        try:
            starts_at = parse_local_datetime(request.form.get("starts_at"), required=True)
            ends_at = parse_local_datetime(request.form.get("ends_at"))
            reminder_minutes = int(request.form.get("reminder_minutes", "30"))
            if len(title) < 2 or len(title) > 180 or len(description) > 3000:
                raise ValueError("Check the appointment title and notes.")
            if starts_at <= datetime.now(timezone.utc):
                raise ValueError("Choose an appointment time in the future.")
            if ends_at and ends_at <= starts_at:
                raise ValueError("The end time must be after the start time.")
            if reminder_minutes not in (0, 15, 30, 60, 1440):
                raise ValueError("Choose one of the available reminder intervals.")
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("vanman_autobiz.index"))
        with user_db(user) as conn:
            if contact_id and not conn.execute(text("""
                select 1 from public.v2_crm_contacts
                where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
            """), {"id": contact_id, "w": w["id"]}).first():
                abort(400)
            row = conn.execute(text("""
                insert into public.v2_autobiz_appointments
                  (workspace_id,contact_id,created_by,title,description,starts_at,ends_at,reminder_minutes)
                values (cast(:w as uuid),cast(:contact as uuid),cast(:u as uuid),
                        :title,:description,:starts,:ends,:reminder)
                returning id::text
            """), {"w": w["id"], "contact": contact_id, "u": user["id"],
                   "title": title, "description": description, "starts": starts_at,
                   "ends": ends_at, "reminder": reminder_minutes}).first()
            audit(conn, user, w["id"], "autobiz.appointment.created", "appointment", row[0])
        flash("Appointment saved. Its in-app reminder will appear at the selected time.", "success")
        return redirect(url_for("vanman_autobiz.index"))

    @bp.post("/app/autobiz/tasks")
    @require_login
    def create_task():
        user = current_user()
        w = workspace(user)
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        contact_id = (request.form.get("contact_id") or "").strip() or None
        priority = request.form.get("priority", "normal")
        try:
            due_at = parse_local_datetime(request.form.get("due_at"))
            if len(title) < 2 or len(title) > 180 or len(description) > 3000:
                raise ValueError("Check the task title and notes.")
            if priority not in ("low", "normal", "high"):
                raise ValueError("Choose a valid task priority.")
        except (ValueError, TypeError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("vanman_autobiz.index"))
        with user_db(user) as conn:
            if contact_id and not conn.execute(text("""
                select 1 from public.v2_crm_contacts
                where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
            """), {"id": contact_id, "w": w["id"]}).first():
                abort(400)
            row = conn.execute(text("""
                insert into public.v2_autobiz_tasks
                  (workspace_id,contact_id,created_by,title,description,due_at,priority)
                values (cast(:w as uuid),cast(:contact as uuid),cast(:u as uuid),
                        :title,:description,:due,:priority)
                returning id::text
            """), {"w": w["id"], "contact": contact_id, "u": user["id"],
                   "title": title, "description": description, "due": due_at,
                   "priority": priority}).first()
            audit(conn, user, w["id"], "autobiz.task.created", "task", row[0])
        flash("Follow-up task created.", "success")
        return redirect(url_for("vanman_autobiz.index"))

    @bp.post("/app/autobiz/appointments/<appointment_id>/status")
    @require_login
    def appointment_status(appointment_id):
        user = current_user()
        w = workspace(user)
        status = request.form.get("status", "")
        if status not in ("completed", "cancelled", "no_show"):
            abort(400)
        with user_db(user) as conn:
            row = conn.execute(text("""
                update public.v2_autobiz_appointments
                set status=:status, updated_at=now()
                where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                  and status='scheduled'
                returning id::text
            """), {"status": status, "id": appointment_id, "w": w["id"]}).first()
            if not row:
                abort(404)
            audit(conn, user, w["id"], "autobiz.appointment."+status, "appointment", row[0])
        flash("Appointment updated.", "success")
        return redirect(url_for("vanman_autobiz.index"))

    @bp.post("/app/autobiz/tasks/<task_id>/complete")
    @require_login
    def complete_task(task_id):
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            row = conn.execute(text("""
                update public.v2_autobiz_tasks
                set status='completed', completed_at=now(), updated_at=now()
                where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                  and status='open'
                returning id::text
            """), {"id": task_id, "w": w["id"]}).first()
            if not row:
                abort(404)
            audit(conn, user, w["id"], "autobiz.task.completed", "task", row[0])
        flash("Task marked complete.", "success")
        return redirect(url_for("vanman_autobiz.index"))

    app.register_blueprint(bp)
