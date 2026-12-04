"""Workspace-scoped Vanman SaaS applications.

Every customer account receives a private workspace. All product records are
queried through that workspace; membership is checked on every browser route.
Small documents are stored in the database and downloaded only by workspace
members (not exposed through a public static URL).
"""
import csv
import hashlib
import io
import secrets
from functools import wraps

from flask import Blueprint, abort, flash, jsonify, make_response, redirect, render_template, request, send_file, session, url_for
from sqlalchemy import func

from app import db, current_customer, limiter, utcnow

saas_workspace = Blueprint("saas_workspace", __name__)

ROLE_RANK = {"viewer": 0, "member": 1, "admin": 2, "owner": 3}
TICKET_STATUSES = {"OPEN", "IN_PROGRESS", "WAITING", "RESOLVED", "CLOSED"}


class Workspace(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    owner_customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class WorkspaceMembership(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    role = db.Column(db.String(16), nullable=False, default="member")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    customer = db.relationship("CustomerAccount")
    workspace = db.relationship("Workspace")
    __table_args__ = (db.UniqueConstraint("workspace_id", "customer_id", name="uq_workspace_member"),)


class CRMContact(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), nullable=False, default="")
    phone = db.Column(db.String(50), nullable=False, default="")
    company = db.Column(db.String(160), nullable=False, default="")
    stage = db.Column(db.String(24), nullable=False, default="LEAD")
    notes = db.Column(db.String(1000), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class CRMTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    contact_id = db.Column(db.Integer, db.ForeignKey("crm_contact.id"), index=True)
    title = db.Column(db.String(180), nullable=False)
    due_date = db.Column(db.Date)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class DeskTicket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    subject = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(12), nullable=False, default="NORMAL")
    status = db.Column(db.String(20), nullable=False, default="OPEN")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    messages = db.relationship("DeskTicketMessage", backref="ticket", lazy=True, cascade="all, delete-orphan")


class DeskTicketMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("desk_ticket.id"), nullable=False, index=True)
    author_customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    message = db.Column(db.String(4000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    author = db.relationship("CustomerAccount")


class WorkspaceDocument(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    filename = db.Column(db.String(180), nullable=False)
    mimetype = db.Column(db.String(120), nullable=False, default="application/octet-stream")
    size_bytes = db.Column(db.Integer, nullable=False)
    file_data = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class WorkspaceAPIKey(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    label = db.Column(db.String(120), nullable=False)
    prefix = db.Column(db.String(24), nullable=False)
    key_hash = db.Column(db.String(64), nullable=False, unique=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_used_at = db.Column(db.DateTime)


class WorkspaceAPIUsage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    api_key_id = db.Column(db.Integer, db.ForeignKey("workspace_api_key.id"), nullable=False)
    endpoint = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


def _workspace_for(account, create=True):
    # A customer may belong to multiple organisations. Honour the explicitly
    # selected workspace only after verifying the membership on every request.
    selected_id = session.get("active_workspace_id")
    if selected_id:
        selected_membership = WorkspaceMembership.query.filter_by(
            workspace_id=selected_id, customer_id=account.id).first()
        if selected_membership:
            selected_workspace = db.session.get(Workspace, selected_id)
            if selected_workspace:
                return selected_workspace, selected_membership
        session.pop("active_workspace_id", None)

    membership = (WorkspaceMembership.query
        .filter_by(customer_id=account.id)
        .order_by(WorkspaceMembership.created_at.asc()).first())
    if membership:
        workspace = db.session.get(Workspace, membership.workspace_id)
        if workspace:
            session["active_workspace_id"] = workspace.id
            return workspace, membership
    workspace = Workspace.query.filter_by(owner_customer_id=account.id).first()
    if workspace:
        membership = WorkspaceMembership.query.filter_by(
            workspace_id=workspace.id, customer_id=account.id).first()
        if not membership and create:
            membership = WorkspaceMembership(workspace_id=workspace.id, customer_id=account.id, role="owner")
            db.session.add(membership)
            db.session.commit()
        if membership:
            session["active_workspace_id"] = workspace.id
        return workspace, membership
    if not create:
        return None, None
    workspace = Workspace(
        name=(account.organization or account.name or "My Vanman workspace")[:160],
        owner_customer_id=account.id)
    db.session.add(workspace)
    db.session.flush()
    membership = WorkspaceMembership(workspace_id=workspace.id, customer_id=account.id, role="owner")
    db.session.add(membership)
    db.session.commit()
    session["active_workspace_id"] = workspace.id
    return workspace, membership


def _context():
    account = current_customer()
    if not account:
        return None, None, None
    workspace, membership = _workspace_for(account)
    return account, workspace, membership


def _minimum_role(required="member"):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            account, workspace, membership = _context()
            if not account:
                return redirect(url_for("portal_login"))
            if not membership or membership.role not in ROLE_RANK or ROLE_RANK[membership.role] < ROLE_RANK[required]:
                abort(403)
            return fn(account, workspace, membership, *args, **kwargs)
        return wrapped
    return decorator


@saas_workspace.route("/workspace")
@_minimum_role("viewer")
def workspace_home(account, workspace, membership):
    contacts = CRMContact.query.filter_by(workspace_id=workspace.id).count()
    open_tickets = DeskTicket.query.filter_by(workspace_id=workspace.id).filter(
        DeskTicket.status.in_(("OPEN", "IN_PROGRESS", "WAITING"))).count()
    tasks_due = CRMTask.query.filter_by(workspace_id=workspace.id, completed=False).count()
    members = (WorkspaceMembership.query.filter_by(workspace_id=workspace.id)
               .order_by(WorkspaceMembership.created_at.asc()).all())
    return render_template("saas_workspace.html", account=account, workspace=workspace,
        membership=membership, contacts=contacts, open_tickets=open_tickets,
        tasks_due=tasks_due, members=members,
        crm_contacts=CRMContact.query.filter_by(workspace_id=workspace.id).order_by(CRMContact.created_at.desc()).limit(100).all(),
        tasks=CRMTask.query.filter_by(workspace_id=workspace.id).order_by(CRMTask.created_at.desc()).limit(100).all(),
        tickets=DeskTicket.query.filter_by(workspace_id=workspace.id).order_by(DeskTicket.updated_at.desc()).limit(100).all(),
        documents=WorkspaceDocument.query.filter_by(workspace_id=workspace.id).order_by(WorkspaceDocument.created_at.desc()).limit(100).all(),
        api_keys=WorkspaceAPIKey.query.filter_by(workspace_id=workspace.id).order_by(WorkspaceAPIKey.created_at.desc()).all(),
        usage=WorkspaceAPIUsage.query.filter_by(workspace_id=workspace.id).count(),
        workspace_memberships=WorkspaceMembership.query.filter_by(customer_id=account.id).order_by(WorkspaceMembership.created_at.asc()).all())


@saas_workspace.route("/workspace/switch", methods=["POST"])
def workspace_switch():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    workspace_id = request.form.get("workspace_id", type=int)
    membership = WorkspaceMembership.query.filter_by(
        workspace_id=workspace_id, customer_id=account.id).first() if workspace_id else None
    if not membership:
        abort(403)
    session["active_workspace_id"] = membership.workspace_id
    return redirect(url_for("saas_workspace.workspace_home"))


@saas_workspace.route("/workspace/settings", methods=["POST"])
@_minimum_role("owner")
def workspace_settings(account, workspace, membership):
    name = request.form.get("name", "").strip()
    if len(name) < 2 or len(name) > 160:
        flash("Workspace name must be between 2 and 160 characters.", "error")
    else:
        workspace.name = name
        db.session.commit()
        flash("Workspace name updated.", "success")
    return redirect(url_for("saas_workspace.workspace_home"))


@saas_workspace.route("/workspace/members", methods=["POST"])
@_minimum_role("admin")
def workspace_add_member(account, workspace, membership):
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "member").strip()
    if role not in ("admin", "member", "viewer"):
        abort(400)
    from app import CustomerAccount
    invited = CustomerAccount.query.filter_by(email=email, active=True).first()
    if not invited:
        flash("The person must first create a Vanman customer account using that email.", "error")
    elif WorkspaceMembership.query.filter_by(workspace_id=workspace.id, customer_id=invited.id).first():
        flash("That account is already a workspace member.", "info")
    else:
        db.session.add(WorkspaceMembership(workspace_id=workspace.id, customer_id=invited.id, role=role))
        db.session.commit()
        flash("Workspace access granted to the existing customer account.", "success")
    return redirect(url_for("saas_workspace.workspace_home"))


@saas_workspace.route("/workspace/members/<int:member_id>/role", methods=["POST"])
@_minimum_role("owner")
def workspace_change_role(account, workspace, membership, member_id):
    target = WorkspaceMembership.query.filter_by(id=member_id, workspace_id=workspace.id).first_or_404()
    role = request.form.get("role", "")
    if target.customer_id == workspace.owner_customer_id or role not in ("admin", "member", "viewer"):
        abort(400)
    target.role = role
    db.session.commit()
    flash("Member role updated.", "success")
    return redirect(url_for("saas_workspace.workspace_home"))


@saas_workspace.route("/workspace/members/<int:member_id>/remove", methods=["POST"])
@_minimum_role("owner")
def workspace_remove_member(account, workspace, membership, member_id):
    target = WorkspaceMembership.query.filter_by(id=member_id, workspace_id=workspace.id).first_or_404()
    if target.customer_id == workspace.owner_customer_id:
        abort(400)
    db.session.delete(target)
    db.session.commit()
    flash("Workspace membership removed.", "success")
    return redirect(url_for("saas_workspace.workspace_home"))


@saas_workspace.route("/workspace/crm/contacts", methods=["POST"])
@_minimum_role()
def crm_add_contact(account, workspace, membership):
    name = request.form.get("name", "").strip()
    stage = request.form.get("stage", "LEAD").strip().upper()
    if not name or len(name) > 160 or stage not in {"LEAD", "QUALIFIED", "PROPOSAL", "CUSTOMER", "LOST"}:
        flash("Enter a contact name and valid sales stage.", "error")
    else:
        db.session.add(CRMContact(workspace_id=workspace.id, name=name,
            email=request.form.get("email", "").strip()[:180],
            phone=request.form.get("phone", "").strip()[:50],
            company=request.form.get("company", "").strip()[:160],
            stage=stage, notes=request.form.get("notes", "").strip()[:1000]))
        db.session.commit()
        flash("CRM contact saved in this workspace.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/crm/contacts/<int:contact_id>", methods=["POST"])
@_minimum_role()
def crm_update_contact(account, workspace, membership, contact_id):
    contact = CRMContact.query.filter_by(id=contact_id, workspace_id=workspace.id).first_or_404()
    name = request.form.get("name", "").strip()
    stage = request.form.get("stage", "LEAD").strip().upper()
    if not name or len(name) > 160 or stage not in {"LEAD", "QUALIFIED", "PROPOSAL", "CUSTOMER", "LOST"}:
        abort(400)
    contact.name = name
    contact.company = request.form.get("company", "").strip()[:160]
    contact.email = request.form.get("email", "").strip()[:180]
    contact.phone = request.form.get("phone", "").strip()[:50]
    contact.notes = request.form.get("notes", "").strip()[:1000]
    contact.stage = stage
    db.session.commit()
    flash("CRM contact updated.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/crm/contacts/<int:contact_id>/delete", methods=["POST"])
@_minimum_role("admin")
def crm_delete_contact(account, workspace, membership, contact_id):
    contact = CRMContact.query.filter_by(id=contact_id, workspace_id=workspace.id).first_or_404()
    CRMTask.query.filter_by(workspace_id=workspace.id, contact_id=contact.id).update(
        {"contact_id": None}, synchronize_session=False)
    db.session.delete(contact)
    db.session.commit()
    flash("Contact deleted; its follow-up tasks were retained without the contact link.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/crm/tasks", methods=["POST"])
@_minimum_role()
def crm_add_task(account, workspace, membership):
    title = request.form.get("title", "").strip()
    if not title or len(title) > 180:
        flash("Enter a task title (up to 180 characters).", "error")
    else:
        contact_id = request.form.get("contact_id", type=int)
        contact = CRMContact.query.filter_by(id=contact_id, workspace_id=workspace.id).first() if contact_id else None
        if contact_id and not contact:
            abort(404)
        from datetime import date
        due = request.form.get("due_date", "").strip()
        try:
            due_date = date.fromisoformat(due) if due else None
        except ValueError:
            due_date = None
        db.session.add(CRMTask(workspace_id=workspace.id, contact_id=contact.id if contact else None,
            title=title, due_date=due_date))
        db.session.commit()
        flash("Follow-up task created.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/crm/tasks/<int:task_id>/toggle", methods=["POST"])
@_minimum_role()
def crm_toggle_task(account, workspace, membership, task_id):
    task = CRMTask.query.filter_by(id=task_id, workspace_id=workspace.id).first_or_404()
    task.completed = not task.completed
    db.session.commit()
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/crm/tasks/<int:task_id>/delete", methods=["POST"])
@_minimum_role()
def crm_delete_task(account, workspace, membership, task_id):
    task = CRMTask.query.filter_by(id=task_id, workspace_id=workspace.id).first_or_404()
    db.session.delete(task)
    db.session.commit()
    flash("Follow-up task deleted.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#crm")


@saas_workspace.route("/workspace/desk/tickets", methods=["POST"])
@_minimum_role()
def desk_create_ticket(account, workspace, membership):
    subject = request.form.get("subject", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "NORMAL").upper()
    if not subject or len(subject) > 180 or len(description) < 5 or len(description) > 5000 or priority not in {"LOW", "NORMAL", "HIGH", "URGENT"}:
        flash("Enter a subject, a description (5–5,000 characters) and valid priority.", "error")
    else:
        db.session.add(DeskTicket(workspace_id=workspace.id, subject=subject,
            description=description, priority=priority))
        db.session.commit()
        flash("Support ticket created.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#desk")


@saas_workspace.route("/workspace/desk/tickets/<int:ticket_id>/status", methods=["POST"])
@_minimum_role()
def desk_update_ticket(account, workspace, membership, ticket_id):
    ticket = DeskTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    status = request.form.get("status", "").upper()
    if status not in TICKET_STATUSES:
        abort(400)
    ticket.status = status
    db.session.commit()
    return redirect(url_for("saas_workspace.workspace_home") + "#desk")


@saas_workspace.route("/workspace/desk/tickets/<int:ticket_id>/messages", methods=["POST"])
@_minimum_role()
def desk_add_message(account, workspace, membership, ticket_id):
    ticket = DeskTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    message = request.form.get("message", "").strip()
    if not message or len(message) > 4000:
        flash("Enter a message of 1–4,000 characters.", "error")
    else:
        db.session.add(DeskTicketMessage(
            workspace_id=workspace.id, ticket_id=ticket.id,
            author_customer_id=account.id, message=message))
        ticket.updated_at = utcnow()
        db.session.commit()
        flash("Reply added to the support ticket.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#desk")


@saas_workspace.route("/workspace/cloud/upload", methods=["POST"])
@_minimum_role()
def cloud_upload(account, workspace, membership):
    upload = request.files.get("document")
    if not upload or not upload.filename:
        flash("Choose a document to upload.", "error")
        return redirect(url_for("saas_workspace.workspace_home") + "#cloud")
    data = upload.stream.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        flash("Documents are limited to 5 MB each.", "error")
    elif not data:
        flash("The selected document is empty.", "error")
    else:
        from werkzeug.utils import secure_filename
        filename = secure_filename(upload.filename)[:180] or "document"
        mimetype = (upload.mimetype or "application/octet-stream")[:120]
        db.session.add(WorkspaceDocument(workspace_id=workspace.id, uploaded_by=account.id,
            filename=filename, mimetype=mimetype, size_bytes=len(data), file_data=data))
        db.session.commit()
        flash("Document stored privately in your Vanman workspace.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#cloud")


@saas_workspace.route("/workspace/cloud/documents/<int:document_id>")
@_minimum_role("viewer")
def cloud_download(account, workspace, membership, document_id):
    document = WorkspaceDocument.query.filter_by(id=document_id, workspace_id=workspace.id).first_or_404()
    response = send_file(io.BytesIO(document.file_data), mimetype=document.mimetype,
        as_attachment=True, download_name=document.filename, max_age=0)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@saas_workspace.route("/workspace/cloud/documents/<int:document_id>/delete", methods=["POST"])
@_minimum_role()
def cloud_delete(account, workspace, membership, document_id):
    document = WorkspaceDocument.query.filter_by(
        id=document_id, workspace_id=workspace.id
    ).first_or_404()
    if membership.role not in ("owner", "admin") and document.uploaded_by != account.id:
        abort(403)
    db.session.delete(document)
    db.session.commit()
    flash("Document deleted from this workspace.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#cloud")


@saas_workspace.route("/workspace/analytics")
@_minimum_role("viewer")
def workspace_analytics(account, workspace, membership):
    from datetime import timedelta
    start = utcnow() - timedelta(days=30)
    stages = dict(db.session.query(CRMContact.stage, func.count(CRMContact.id))
        .filter(CRMContact.workspace_id == workspace.id).group_by(CRMContact.stage).all())
    tickets = dict(db.session.query(DeskTicket.status, func.count(DeskTicket.id))
        .filter(DeskTicket.workspace_id == workspace.id).group_by(DeskTicket.status).all())
    recent_contacts = CRMContact.query.filter_by(workspace_id=workspace.id).filter(CRMContact.created_at >= start).count()
    recent_tickets = DeskTicket.query.filter_by(workspace_id=workspace.id).filter(DeskTicket.created_at >= start).count()
    total_tasks = CRMTask.query.filter_by(workspace_id=workspace.id).count()
    completed_tasks = CRMTask.query.filter_by(workspace_id=workspace.id, completed=True).count()
    open_tasks = total_tasks - completed_tasks
    storage_bytes = db.session.query(func.coalesce(func.sum(WorkspaceDocument.size_bytes), 0)).filter(
        WorkspaceDocument.workspace_id == workspace.id).scalar()
    priorities = dict(db.session.query(DeskTicket.priority, func.count(DeskTicket.id))
        .filter(DeskTicket.workspace_id == workspace.id).group_by(DeskTicket.priority).all())
    return render_template("saas_analytics.html", workspace=workspace, stages=stages,
        tickets=tickets, priorities=priorities, recent_contacts=recent_contacts, recent_tickets=recent_tickets,
        total_contacts=CRMContact.query.filter_by(workspace_id=workspace.id).count(),
        total_tasks=total_tasks, completed_tasks=completed_tasks, open_tasks=open_tasks,
        storage_bytes=int(storage_bytes or 0),
        total_documents=WorkspaceDocument.query.filter_by(workspace_id=workspace.id).count())


@saas_workspace.route("/workspace/analytics/export.csv")
@_minimum_role("viewer")
def workspace_analytics_export(account, workspace, membership):
    rows = [["metric", "category", "count"]]
    for stage, count in db.session.query(CRMContact.stage, func.count(CRMContact.id)).filter(
        CRMContact.workspace_id == workspace.id).group_by(CRMContact.stage).all():
        rows.append(["crm_contacts", stage, count])
    for status, count in db.session.query(DeskTicket.status, func.count(DeskTicket.id)).filter(
        DeskTicket.workspace_id == workspace.id).group_by(DeskTicket.status).all():
        rows.append(["support_tickets", status, count])
    rows.extend([
        ["totals", "contacts", CRMContact.query.filter_by(workspace_id=workspace.id).count()],
        ["totals", "tasks", CRMTask.query.filter_by(workspace_id=workspace.id).count()],
        ["totals", "documents", WorkspaceDocument.query.filter_by(workspace_id=workspace.id).count()],
    ])
    output = io.StringIO()
    csv.writer(output).writerows(rows)
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = 'attachment; filename="vanman-workspace-analytics.csv"'
    response.headers["Cache-Control"] = "private, no-store"
    return response


@saas_workspace.route("/workspace/developer/docs")
@_minimum_role("viewer")
def developer_docs(account, workspace, membership):
    return render_template("saas_developer_docs.html", workspace=workspace)


@saas_workspace.route("/workspace/developer/keys", methods=["POST"])
@_minimum_role("admin")
def developer_create_key(account, workspace, membership):
    label = request.form.get("label", "").strip()
    if not label or len(label) > 120:
        flash("Enter a key label up to 120 characters.", "error")
    else:
        raw = "vmw_live_" + secrets.token_urlsafe(32)
        item = WorkspaceAPIKey(workspace_id=workspace.id, label=label,
            prefix=raw[:18], key_hash=hashlib.sha256(raw.encode()).hexdigest())
        db.session.add(item)
        db.session.commit()
        flash("Copy your API key now; it is displayed only once: " + raw, "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#developer")


@saas_workspace.route("/workspace/developer/keys/<int:key_id>/revoke", methods=["POST"])
@_minimum_role("admin")
def developer_revoke_key(account, workspace, membership, key_id):
    key = WorkspaceAPIKey.query.filter_by(id=key_id, workspace_id=workspace.id).first_or_404()
    key.active = False
    db.session.commit()
    flash("API key revoked.", "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#developer")


def _api_workspace():
    auth = request.headers.get("Authorization", "")
    raw = auth[7:] if auth.startswith("Bearer ") else ""
    if not raw:
        return None, None
    digest = hashlib.sha256(raw.encode()).hexdigest()
    key = WorkspaceAPIKey.query.filter_by(key_hash=digest, active=True).first()
    if not key:
        return None, None
    key.last_used_at = utcnow()
    db.session.add(WorkspaceAPIUsage(workspace_id=key.workspace_id, api_key_id=key.id, endpoint=request.path[:120]))
    db.session.commit()
    return Workspace.query.filter_by(id=key.workspace_id).first(), key


@saas_workspace.route("/api/v1/workspace/summary")
@limiter.limit("60 per minute")
def workspace_api_summary():
    workspace, key = _api_workspace()
    if not workspace:
        return jsonify({"error": "A valid workspace bearer token is required"}), 401
    return jsonify({
        "workspace": workspace.name,
        "crm_contacts": CRMContact.query.filter_by(workspace_id=workspace.id).count(),
        "open_tickets": DeskTicket.query.filter_by(workspace_id=workspace.id).filter(
            DeskTicket.status.in_(("OPEN", "IN_PROGRESS", "WAITING"))).count(),
        "incomplete_tasks": CRMTask.query.filter_by(workspace_id=workspace.id, completed=False).count(),
        "documents": WorkspaceDocument.query.filter_by(workspace_id=workspace.id).count()
    })


@saas_workspace.route("/api/v1/workspace/contacts")
@limiter.limit("60 per minute")
def workspace_api_contacts():
    workspace, key = _api_workspace()
    if not workspace:
        return jsonify({"error": "A valid workspace bearer token is required"}), 401
    contacts = CRMContact.query.filter_by(workspace_id=workspace.id).order_by(CRMContact.created_at.desc()).limit(100).all()
    return jsonify({"contacts": [{"id": c.id, "name": c.name, "company": c.company,
        "email": c.email, "stage": c.stage, "created_at": c.created_at.isoformat()} for c in contacts]})


@saas_workspace.route("/api/v1/workspace/contacts", methods=["POST"])
@limiter.limit("30 per minute")
def workspace_api_create_contact():
    workspace, key = _api_workspace()
    if not workspace:
        return jsonify({"error": "A valid workspace bearer token is required"}), 401
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    name = str(payload.get("name", "")).strip()
    stage = str(payload.get("stage", "LEAD")).strip().upper()
    if not name or len(name) > 160:
        return jsonify({"error": "name is required and must be at most 160 characters"}), 400
    if stage not in {"LEAD", "QUALIFIED", "PROPOSAL", "CUSTOMER", "LOST"}:
        return jsonify({"error": "stage is not supported"}), 400
    contact = CRMContact(
        workspace_id=workspace.id, name=name,
        company=str(payload.get("company", "")).strip()[:160],
        email=str(payload.get("email", "")).strip()[:180],
        phone=str(payload.get("phone", "")).strip()[:50],
        notes=str(payload.get("notes", "")).strip()[:1000],
        stage=stage,
    )
    db.session.add(contact)
    db.session.commit()
    return jsonify({"contact": {
        "id": contact.id, "name": contact.name, "company": contact.company,
        "email": contact.email, "stage": contact.stage,
        "created_at": contact.created_at.isoformat(),
    }}), 201


@saas_workspace.route("/api/v1/workspace/tickets/<int:ticket_id>", methods=["PATCH"])
@limiter.limit("30 per minute")
def workspace_api_update_ticket(ticket_id):
    workspace, key = _api_workspace()
    if not workspace:
        return jsonify({"error": "A valid workspace bearer token is required"}), 401
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    status = str(payload.get("status", "")).strip().upper()
    if status not in TICKET_STATUSES:
        return jsonify({"error": "status must be OPEN, IN_PROGRESS, WAITING, RESOLVED or CLOSED"}), 400
    ticket = DeskTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first()
    if ticket is None:
        return jsonify({"error": "Ticket not found in this workspace"}), 404
    ticket.status = status
    ticket.updated_at = utcnow()
    db.session.commit()
    return jsonify({"ticket": {"id": ticket.id, "status": ticket.status,
        "updated_at": ticket.updated_at.isoformat()}})


@saas_workspace.route("/api/v1/workspace/tickets")
@limiter.limit("60 per minute")
def workspace_api_tickets():
    workspace, key = _api_workspace()
    if not workspace:
        return jsonify({"error": "A valid workspace bearer token is required"}), 401
    tickets = DeskTicket.query.filter_by(workspace_id=workspace.id).order_by(
        DeskTicket.updated_at.desc()).limit(100).all()
    return jsonify({"tickets": [{
        "id": ticket.id, "subject": ticket.subject, "priority": ticket.priority,
        "status": ticket.status, "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
    } for ticket in tickets]})


class WorkspaceInvitation(db.Model):
    """Single-use, email-bound invitation to a private customer workspace."""
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("workspace.id"), nullable=False, index=True)
    email = db.Column(db.String(180), nullable=False, index=True)
    role = db.Column(db.String(16), nullable=False, default="member")
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    invited_by_customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    accepted_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


@saas_workspace.route("/workspace/invitations", methods=["POST"])
@_minimum_role("admin")
def workspace_create_invitation(account, workspace, membership):
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "member").strip().lower()
    if (not email or len(email) > 180 or "@" not in email
            or role not in ("admin", "member", "viewer")):
        abort(400)
    from app import CustomerAccount
    invited_account = CustomerAccount.query.filter_by(email=email, active=True).first()
    if invited_account and WorkspaceMembership.query.filter_by(
            workspace_id=workspace.id, customer_id=invited_account.id).first():
        flash("That customer is already a member of this workspace.", "info")
        return redirect(url_for("saas_workspace.workspace_home") + "#team")

    from datetime import timedelta
    now = utcnow()
    WorkspaceInvitation.query.filter_by(
        workspace_id=workspace.id, email=email, accepted_at=None, revoked_at=None
    ).update({"revoked_at": now}, synchronize_session=False)
    raw_token = secrets.token_urlsafe(32)
    invitation = WorkspaceInvitation(
        workspace_id=workspace.id, email=email, role=role,
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        invited_by_customer_id=account.id,
        expires_at=now + timedelta(days=7),
    )
    db.session.add(invitation)
    db.session.commit()
    invite_url = url_for("saas_workspace.workspace_accept_invitation",
                         token=raw_token, _external=True)
    flash("Invitation created. Share this private, single-use link with " + email
          + " (valid for 7 days): " + invite_url, "success")
    return redirect(url_for("saas_workspace.workspace_home") + "#team")


@saas_workspace.route("/workspace/invitations/<token>", methods=["GET", "POST"])
def workspace_accept_invitation(token):
    account = current_customer()
    if not account:
        flash("Sign in or create a customer account using the invited email, then open the invitation link again.", "info")
        return redirect(url_for("portal_login"))
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    invitation = WorkspaceInvitation.query.filter_by(token_hash=digest).first()
    now = utcnow()
    if (not invitation or invitation.accepted_at or invitation.revoked_at
            or invitation.expires_at <= now):
        abort(404)
    if (account.email or "").strip().lower() != invitation.email:
        abort(403)
    workspace = db.session.get(Workspace, invitation.workspace_id)
    if not workspace:
        abort(404)
    if request.method == "POST":
        existing = WorkspaceMembership.query.filter_by(
            workspace_id=workspace.id, customer_id=account.id).first()
        if not existing:
            db.session.add(WorkspaceMembership(
                workspace_id=workspace.id, customer_id=account.id, role=invitation.role))
        invitation.accepted_at = now
        db.session.commit()
        session["active_workspace_id"] = workspace.id
        flash("You joined " + workspace.name + ".", "success")
        return redirect(url_for("saas_workspace.workspace_home"))
    return render_template("workspace_invitation.html",
                           invitation=invitation, workspace=workspace, account=account)
