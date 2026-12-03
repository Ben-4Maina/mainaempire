"""Workspace-isolated Vanman SaaS applications.

This module is imported by app.py after the legacy customer models are defined
and before db.create_all(). Every business record is scoped by workspace_id.
"""
import hashlib
import secrets
from functools import wraps
from datetime import datetime

from flask import request, session, redirect, url_for, flash, render_template, abort, jsonify
from sqlalchemy import func

from app import (
    app, db, CustomerAccount, current_customer, utcnow, limiter,
)


class Workspace(db.Model):
    __tablename__ = "saas_workspace"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class WorkspaceMembership(db.Model):
    __tablename__ = "saas_workspace_membership"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    account_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False, default="MEMBER")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    __table_args__ = (db.UniqueConstraint("workspace_id", "account_id", name="uq_workspace_member"),)
    workspace = db.relationship("Workspace", backref=db.backref("memberships", lazy=True, cascade="all, delete-orphan"))
    account = db.relationship("CustomerAccount")


class CRMContact(db.Model):
    __tablename__ = "saas_crm_contact"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    company = db.Column(db.String(160), nullable=False, default="")
    email = db.Column(db.String(180), nullable=False, default="")
    phone = db.Column(db.String(50), nullable=False, default="")
    stage = db.Column(db.String(24), nullable=False, default="LEAD", index=True)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class CRMTask(db.Model):
    __tablename__ = "saas_crm_task"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    contact_id = db.Column(db.Integer, db.ForeignKey("saas_crm_contact.id"), index=True)
    title = db.Column(db.String(200), nullable=False)
    due_date = db.Column(db.String(10), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="OPEN", index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    contact = db.relationship("CRMContact")


class DeskTicket(db.Model):
    __tablename__ = "saas_desk_ticket"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="OPEN", index=True)
    priority = db.Column(db.String(16), nullable=False, default="NORMAL")
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class DeskMessage(db.Model):
    __tablename__ = "saas_desk_message"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("saas_desk_ticket.id"), nullable=False, index=True)
    account_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class CloudDocument(db.Model):
    """Private text/Markdown document records; binary file hosting is not implied."""
    __tablename__ = "saas_cloud_document"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class WorkspaceAPIKey(db.Model):
    __tablename__ = "saas_workspace_api_key"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("saas_workspace.id"), nullable=False, index=True)
    label = db.Column(db.String(120), nullable=False)
    prefix = db.Column(db.String(24), nullable=False)
    key_hash = db.Column(db.String(64), nullable=False, unique=True)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_used_at = db.Column(db.DateTime)


def _ensure_workspace(account):
    membership = WorkspaceMembership.query.filter_by(account_id=account.id).order_by(WorkspaceMembership.id.asc()).first()
    if membership:
        return membership.workspace
    workspace = Workspace(name=(account.organization or account.name + "'s workspace")[:160], created_by=account.id)
    db.session.add(workspace)
    db.session.flush()
    db.session.add(WorkspaceMembership(workspace_id=workspace.id, account_id=account.id, role="OWNER"))
    db.session.commit()
    return workspace


def _workspace_context():
    account = current_customer()
    if not account:
        return None, None, None
    _ensure_workspace(account)
    membership = None
    selected_id = session.get("saas_workspace_id")
    if selected_id:
        membership = WorkspaceMembership.query.filter_by(account_id=account.id, workspace_id=selected_id).first()
    if not membership:
        membership = WorkspaceMembership.query.filter_by(account_id=account.id).order_by(WorkspaceMembership.id.asc()).first()
        session["saas_workspace_id"] = membership.workspace_id
    return account, membership.workspace, membership


def workspace_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        account, workspace, membership = _workspace_context()
        if not account:
            return redirect(url_for("portal_login", next=request.path))
        return fn(account, workspace, membership, *args, **kwargs)
    return wrapped


def _can_write(role):
    return role in ("OWNER", "ADMIN", "MEMBER")


def _can_manage(role):
    return role in ("OWNER", "ADMIN")


def _page(page, account, workspace, membership, **kwargs):
    workspaces = (Workspace.query.join(WorkspaceMembership)
                  .filter(WorkspaceMembership.account_id == account.id)
                  .order_by(Workspace.name.asc()).all())
    members = (WorkspaceMembership.query.filter_by(workspace_id=workspace.id)
               .order_by(WorkspaceMembership.created_at.asc()).all())
    return render_template("saas_workspace.html", page=page, account=account,
        workspace=workspace, membership=membership, workspaces=workspaces,
        members=members, **kwargs)


@app.route("/portal/workspace")
@workspace_required
def saas_workspace_home(account, workspace, membership):
    return _page("home", account, workspace, membership,
        contacts=CRMContact.query.filter_by(workspace_id=workspace.id).count(),
        open_tasks=CRMTask.query.filter_by(workspace_id=workspace.id, status="OPEN").count(),
        open_tickets=DeskTicket.query.filter_by(workspace_id=workspace.id, status="OPEN").count(),
        documents=CloudDocument.query.filter_by(workspace_id=workspace.id).count())


@app.route("/portal/workspace/create", methods=["POST"])
@workspace_required
def saas_workspace_create(account, workspace, membership):
    name = request.form.get("name", "").strip()
    if not _can_manage(membership.role):
        abort(403)
    if len(name) < 2 or len(name) > 160:
        flash("Workspace name must be between 2 and 160 characters.", "error")
    elif Workspace.query.filter_by(created_by=account.id, name=name).first():
        flash("You already own a workspace with that name.", "error")
    else:
        new_workspace = Workspace(name=name, created_by=account.id)
        db.session.add(new_workspace)
        db.session.flush()
        db.session.add(WorkspaceMembership(workspace_id=new_workspace.id, account_id=account.id, role="OWNER"))
        db.session.commit()
        session["saas_workspace_id"] = new_workspace.id
        flash("Workspace created. You are its owner.", "success")
    return redirect(url_for("saas_workspace_home"))


@app.route("/portal/workspace/<int:workspace_id>/switch", methods=["POST"])
@workspace_required
def saas_workspace_switch(account, workspace, membership, workspace_id):
    allowed = WorkspaceMembership.query.filter_by(account_id=account.id, workspace_id=workspace_id).first()
    if not allowed:
        abort(404)
    session["saas_workspace_id"] = workspace_id
    return redirect(url_for("saas_workspace_home"))


@app.route("/portal/workspace/members", methods=["GET", "POST"])
@workspace_required
def saas_workspace_members(account, workspace, membership):
    if request.method == "POST":
        if not _can_manage(membership.role):
            abort(403)
        email = request.form.get("email", "").strip().lower()
        role = request.form.get("role", "MEMBER").strip().upper()
        invited = CustomerAccount.query.filter_by(email=email, active=True).first()
        if role not in ("ADMIN", "MEMBER", "VIEWER") or not invited:
            flash("Choose an existing active Vanman customer account and a valid role.", "error")
        elif WorkspaceMembership.query.filter_by(workspace_id=workspace.id, account_id=invited.id).first():
            flash("That account is already a workspace member.", "error")
        else:
            db.session.add(WorkspaceMembership(workspace_id=workspace.id, account_id=invited.id, role=role))
            db.session.commit()
            flash("Workspace member added. They can access this workspace using their existing account.", "success")
        return redirect(url_for("saas_workspace_members"))
    return _page("members", account, workspace, membership)


@app.route("/portal/workspace/members/<int:member_id>/role", methods=["POST"])
@workspace_required
def saas_workspace_member_role(account, workspace, membership, member_id):
    if not _can_manage(membership.role):
        abort(403)
    member = WorkspaceMembership.query.filter_by(id=member_id, workspace_id=workspace.id).first_or_404()
    role = request.form.get("role", "").strip().upper()
    if member.role == "OWNER" or role not in ("ADMIN", "MEMBER", "VIEWER"):
        flash("The workspace owner cannot be changed here; choose Admin, Member or Viewer for others.", "error")
    else:
        member.role = role
        db.session.commit()
        flash("Member role updated.", "success")
    return redirect(url_for("saas_workspace_members"))


@app.route("/portal/workspace/members/<int:member_id>/remove", methods=["POST"])
@workspace_required
def saas_workspace_member_remove(account, workspace, membership, member_id):
    if not _can_manage(membership.role):
        abort(403)
    member = WorkspaceMembership.query.filter_by(id=member_id, workspace_id=workspace.id).first_or_404()
    if member.role == "OWNER":
        flash("The workspace owner cannot be removed.", "error")
    else:
        db.session.delete(member)
        db.session.commit()
        flash("Workspace member access revoked.", "success")
    return redirect(url_for("saas_workspace_members"))


@app.route("/portal/workspace/crm", methods=["GET", "POST"])
@workspace_required
def saas_workspace_crm(account, workspace, membership):
    stages = ("LEAD", "QUALIFIED", "CUSTOMER", "PARTNER", "INACTIVE")
    if request.method == "POST":
        if not _can_write(membership.role):
            abort(403)
        name = request.form.get("name", "").strip()
        stage = request.form.get("stage", "LEAD").strip().upper()
        if len(name) < 2 or stage not in stages:
            flash("Enter a contact name and valid pipeline stage.", "error")
        else:
            db.session.add(CRMContact(workspace_id=workspace.id, name=name,
                company=request.form.get("company", "").strip()[:160],
                email=request.form.get("email", "").strip().lower()[:180],
                phone=request.form.get("phone", "").strip()[:50], stage=stage,
                notes=request.form.get("notes", "").strip()[:5000], created_by=account.id))
            db.session.commit()
            flash("CRM contact saved to this workspace.", "success")
        return redirect(url_for("saas_workspace_crm"))
    contacts = CRMContact.query.filter_by(workspace_id=workspace.id).order_by(CRMContact.updated_at.desc()).all()
    tasks = CRMTask.query.filter_by(workspace_id=workspace.id).order_by(CRMTask.created_at.desc()).limit(100).all()
    return _page("crm", account, workspace, membership, contacts=contacts, tasks=tasks, stages=stages)


@app.route("/portal/workspace/crm/<int:contact_id>/stage", methods=["POST"])
@workspace_required
def saas_workspace_crm_stage(account, workspace, membership, contact_id):
    if not _can_write(membership.role):
        abort(403)
    contact = CRMContact.query.filter_by(id=contact_id, workspace_id=workspace.id).first_or_404()
    stage = request.form.get("stage", "").strip().upper()
    if stage not in ("LEAD", "QUALIFIED", "CUSTOMER", "PARTNER", "INACTIVE"):
        abort(400)
    contact.stage = stage
    db.session.commit()
    return redirect(url_for("saas_workspace_crm"))


@app.route("/portal/workspace/crm/tasks", methods=["POST"])
@workspace_required
def saas_workspace_crm_task(account, workspace, membership):
    if not _can_write(membership.role):
        abort(403)
    title = request.form.get("title", "").strip()
    contact_id = request.form.get("contact_id", type=int)
    contact = CRMContact.query.filter_by(id=contact_id, workspace_id=workspace.id).first() if contact_id else None
    if len(title) < 3 or (contact_id and not contact):
        flash("Enter a task title and choose a contact in this workspace.", "error")
    else:
        due = request.form.get("due_date", "").strip()
        db.session.add(CRMTask(workspace_id=workspace.id, contact_id=contact.id if contact else None,
            title=title[:200], due_date=due[:10], created_by=account.id))
        db.session.commit()
        flash("Follow-up task created.", "success")
    return redirect(url_for("saas_workspace_crm"))


@app.route("/portal/workspace/crm/tasks/<int:task_id>/complete", methods=["POST"])
@workspace_required
def saas_workspace_crm_task_complete(account, workspace, membership, task_id):
    if not _can_write(membership.role):
        abort(403)
    task = CRMTask.query.filter_by(id=task_id, workspace_id=workspace.id).first_or_404()
    task.status = "DONE"
    db.session.commit()
    return redirect(url_for("saas_workspace_crm"))


@app.route("/portal/workspace/desk", methods=["GET", "POST"])
@workspace_required
def saas_workspace_desk(account, workspace, membership):
    if request.method == "POST":
        if not _can_write(membership.role):
            abort(403)
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "NORMAL").strip().upper()
        if len(title) < 3 or len(description) < 10 or priority not in ("LOW", "NORMAL", "HIGH", "URGENT"):
            flash("Enter a title, at least 10 characters of detail and a valid priority.", "error")
        else:
            ticket = DeskTicket(workspace_id=workspace.id, title=title[:200],
                description=description[:10000], priority=priority, created_by=account.id)
            db.session.add(ticket)
            db.session.flush()
            db.session.add(DeskMessage(workspace_id=workspace.id, ticket_id=ticket.id,
                account_id=account.id, message=description[:10000]))
            db.session.commit()
            flash("Support ticket created.", "success")
        return redirect(url_for("saas_workspace_desk"))
    tickets = DeskTicket.query.filter_by(workspace_id=workspace.id).order_by(DeskTicket.updated_at.desc()).all()
    messages = DeskMessage.query.filter_by(workspace_id=workspace.id).order_by(DeskMessage.created_at.asc()).all()
    return _page("desk", account, workspace, membership, tickets=tickets, messages=messages)


@app.route("/portal/workspace/desk/<int:ticket_id>/reply", methods=["POST"])
@workspace_required
def saas_workspace_desk_reply(account, workspace, membership, ticket_id):
    if not _can_write(membership.role):
        abort(403)
    ticket = DeskTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    message = request.form.get("message", "").strip()
    if len(message) < 2 or len(message) > 10000:
        flash("Message must contain between 2 and 10,000 characters.", "error")
    else:
        db.session.add(DeskMessage(workspace_id=workspace.id, ticket_id=ticket.id,
            account_id=account.id, message=message))
        ticket.updated_at = utcnow()
        db.session.commit()
        flash("Reply added to ticket.", "success")
    return redirect(url_for("saas_workspace_desk"))


@app.route("/portal/workspace/desk/<int:ticket_id>/status", methods=["POST"])
@workspace_required
def saas_workspace_desk_status(account, workspace, membership, ticket_id):
    if not _can_write(membership.role):
        abort(403)
    ticket = DeskTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    status = request.form.get("status", "").strip().upper()
    if status not in ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"):
        abort(400)
    ticket.status = status
    ticket.updated_at = utcnow()
    db.session.commit()
    return redirect(url_for("saas_workspace_desk"))


@app.route("/portal/workspace/cloud", methods=["GET", "POST"])
@workspace_required
def saas_workspace_cloud(account, workspace, membership):
    if request.method == "POST":
        if not _can_write(membership.role):
            abort(403)
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if len(title) < 2 or not body or len(body) > 50000:
            flash("Enter a title and document text (up to 50,000 characters).", "error")
        else:
            db.session.add(CloudDocument(workspace_id=workspace.id, title=title[:200],
                body=body, created_by=account.id))
            db.session.commit()
            flash("Private workspace document saved.", "success")
        return redirect(url_for("saas_workspace_cloud"))
    documents = CloudDocument.query.filter_by(workspace_id=workspace.id).order_by(CloudDocument.updated_at.desc()).all()
    return _page("cloud", account, workspace, membership, documents=documents)


@app.route("/portal/workspace/cloud/<int:document_id>", methods=["GET", "POST"])
@workspace_required
def saas_workspace_cloud_document(account, workspace, membership, document_id):
    document = CloudDocument.query.filter_by(id=document_id, workspace_id=workspace.id).first_or_404()
    if request.method == "POST":
        if not _can_write(membership.role):
            abort(403)
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if len(title) < 2 or not body or len(body) > 50000:
            flash("Enter a title and document text (up to 50,000 characters).", "error")
        else:
            document.title, document.body, document.updated_at = title[:200], body, utcnow()
            db.session.commit()
            flash("Document updated.", "success")
        return redirect(url_for("saas_workspace_cloud"))
    return _page("document", account, workspace, membership, document=document)


@app.route("/portal/workspace/analytics")
@workspace_required
def saas_workspace_analytics(account, workspace, membership):
    contacts = CRMContact.query.filter_by(workspace_id=workspace.id)
    stages = {stage: contacts.filter_by(stage=stage).count()
              for stage in ("LEAD", "QUALIFIED", "CUSTOMER", "PARTNER", "INACTIVE")}
    ticket_statuses = {status: DeskTicket.query.filter_by(workspace_id=workspace.id, status=status).count()
                       for status in ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED")}
    tasks_open = CRMTask.query.filter_by(workspace_id=workspace.id, status="OPEN").count()
    tasks_done = CRMTask.query.filter_by(workspace_id=workspace.id, status="DONE").count()
    docs = CloudDocument.query.filter_by(workspace_id=workspace.id).count()
    return _page("analytics", account, workspace, membership, stages=stages,
        ticket_statuses=ticket_statuses, tasks_open=tasks_open, tasks_done=tasks_done, documents=docs)


@app.route("/portal/workspace/developer", methods=["GET", "POST"])
@workspace_required
def saas_workspace_developer(account, workspace, membership):
    shown_key = None
    if request.method == "POST":
        if not _can_manage(membership.role):
            abort(403)
        label = request.form.get("label", "").strip()
        if len(label) < 2:
            flash("Give the API credential a descriptive label.", "error")
        else:
            raw = "vmw_live_" + secrets.token_urlsafe(32)
            item = WorkspaceAPIKey(workspace_id=workspace.id, label=label[:120],
                prefix=raw[:20], key_hash=hashlib.sha256(raw.encode()).hexdigest(),
                created_by=account.id)
            db.session.add(item)
            db.session.commit()
            shown_key = raw
            flash("API key created. Copy it now; it cannot be displayed again.", "success")
    keys = WorkspaceAPIKey.query.filter_by(workspace_id=workspace.id).order_by(WorkspaceAPIKey.created_at.desc()).all()
    return _page("developer", account, workspace, membership, keys=keys, shown_key=shown_key)


@app.route("/portal/workspace/developer/keys/<int:key_id>/revoke", methods=["POST"])
@workspace_required
def saas_workspace_revoke_key(account, workspace, membership, key_id):
    if not _can_manage(membership.role):
        abort(403)
    key = WorkspaceAPIKey.query.filter_by(id=key_id, workspace_id=workspace.id).first_or_404()
    key.active = False
    db.session.commit()
    flash("Workspace API key revoked.", "success")
    return redirect(url_for("saas_workspace_developer"))


@app.route("/api/v1/workspaces/<int:workspace_id>/contacts", methods=["GET", "POST"])
@limiter.limit("60 per minute")
def saas_workspace_contacts_api(workspace_id):
    auth = request.headers.get("Authorization", "")
    raw = auth[7:] if auth.startswith("Bearer ") else ""
    if not raw:
        return jsonify({"error": "Bearer workspace API key required"}), 401
    key = WorkspaceAPIKey.query.filter_by(
        workspace_id=workspace_id, key_hash=hashlib.sha256(raw.encode()).hexdigest(), active=True
    ).first()
    if not key:
        return jsonify({"error": "Invalid or revoked workspace API key"}), 401
    key.last_used_at = utcnow()
    if request.method == "GET":
        rows = CRMContact.query.filter_by(workspace_id=workspace_id).order_by(CRMContact.id.asc()).limit(200).all()
        db.session.commit()
        return jsonify({"items": [{"id": x.id, "name": x.name, "company": x.company,
            "email": x.email, "phone": x.phone, "stage": x.stage} for x in rows]})
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name", "")).strip()
    if len(name) < 2:
        db.session.rollback()
        return jsonify({"error": "Contact name must contain at least 2 characters"}), 400
    contact = CRMContact(workspace_id=workspace_id, name=name[:160],
        company=str(payload.get("company", ""))[:160],
        email=str(payload.get("email", "")).strip().lower()[:180],
        phone=str(payload.get("phone", ""))[:50], stage="LEAD",
        notes=str(payload.get("notes", ""))[:5000], created_by=key.created_by)
    db.session.add(contact)
    db.session.commit()
    return jsonify({"id": contact.id, "created": True}), 201
