"""Customer-facing growth features for Vanman Business OS.

Public storefronts, appointment requests, support tickets, loyalty ledger,
receipts and follow-up tasks. All owner-side routes require an active
Business OS workspace membership. Public actions are rate-limited, validated,
and write only to the workspace selected by the public storefront slug.
"""
import html
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, redirect, render_template_string, request, session, url_for
from flask_login import current_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import func

from app import app, db, limiter, utcnow
from business_os import (
    BusinessOSWorkspace, BusinessOSMembership, BusinessOSRecord,
    business_os_required, _workspace, MODULES,
)

business_os_growth = Blueprint("business_os_growth", __name__, url_prefix="/business-os")

class BusinessOSStorefront(db.Model):
    __tablename__ = "business_os_storefront"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), unique=True, nullable=False, index=True)
    headline = db.Column(db.String(160), nullable=False, default="Welcome to our business")
    description = db.Column(db.Text, nullable=False, default="")
    phone = db.Column(db.String(40), nullable=False, default="")
    public_email = db.Column(db.String(180), nullable=False, default="")
    address = db.Column(db.String(240), nullable=False, default="")
    published = db.Column(db.Boolean, nullable=False, default=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSBooking(db.Model):
    __tablename__ = "business_os_booking"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_email = db.Column(db.String(180), nullable=False, default="")
    customer_phone = db.Column(db.String(40), nullable=False, default="")
    service = db.Column(db.String(160), nullable=False)
    requested_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default="REQUESTED")
    notes = db.Column(db.String(1000), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSSupportTicket(db.Model):
    __tablename__ = "business_os_support_ticket"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_email = db.Column(db.String(180), nullable=False, default="")
    subject = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="OPEN")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSLoyaltyEntry(db.Model):
    __tablename__ = "business_os_loyalty_entry"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    customer_key = db.Column(db.String(180), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    points_delta = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(240), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSFollowUp(db.Model):
    __tablename__ = "business_os_follow_up"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_contact = db.Column(db.String(180), nullable=False, default="")
    note = db.Column(db.String(1000), nullable=False)
    due_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="PENDING")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

def _growth_page(title, content):
    return render_template_string("""
    <!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{{ title }} · Vanman Business OS</title>
    <style>
    body{font:16px system-ui;margin:0;background:#f4f6fa;color:#182338}
    main{max-width:980px;margin:24px auto;padding:0 16px}
    .card{background:white;border:1px solid #e0e6ef;border-radius:12px;padding:18px;margin:12px 0}
    input,textarea,select{box-sizing:border-box;width:100%;padding:10px;margin:5px 0 12px;border:1px solid #cbd4e1;border-radius:8px}
    button,.button{background:#1558a6;color:white;border:0;padding:10px 14px;border-radius:8px;text-decoration:none}
    table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:9px;border-bottom:1px solid #e8edf4}
    .muted{color:#65738a}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
    </style></head><body><main><p><a href="{{ url_for('business_os.home') }}">← Business OS</a></p>
    <h1>{{ title }}</h1>{% for m in get_flashed_messages() %}<p class="card">{{ m }}</p>{% endfor %}
    {% if owner_mode %}<nav class="card"><a href="{{ url_for('business_os_growth.storefront_settings') }}">Storefront</a> ·
    <a href="{{ url_for('business_os_growth.catalogue') }}">Products</a> ·
    <a href="{{ url_for('business_os_growth.product_enquiries') }}">Product enquiries</a> ·
    <a href="{{ url_for('business_os_growth.bookings') }}">Bookings</a> ·
    <a href="{{ url_for('business_os_growth.support_inbox') }}">Support</a> ·
    <a href="{{ url_for('business_os_growth.follow_ups') }}">Follow-ups</a> ·
    <a href="{{ url_for('business_os_growth.loyalty') }}">Loyalty</a> ·
    <a href="{{ url_for('business_os_growth.loyalty_redemptions') }}">Redemptions</a> ·
    <a href="{{ url_for('business_os_growth.receipts') }}">Receipts</a> ·
    <a href="{{ url_for('business_os_growth.growth_analytics') }}">Growth reports</a></nav>{% endif %}
    {{ content|safe }}</main></body></html>
    """, title=title, content=content, csrf_token=generate_csrf, owner_mode=current_user.is_authenticated)

def _form_token():
    return generate_csrf()

def _public_workspace(slug):
    workspace = BusinessOSWorkspace.query.filter_by(slug=slug).first()
    if not workspace:
        abort(404)
    storefront = BusinessOSStorefront.query.filter_by(workspace_id=workspace.id, published=True).first()
    if not storefront:
        abort(404)
    return workspace, storefront

@business_os_growth.route("/storefront", methods=["GET", "POST"])
@business_os_required
def storefront_settings():
    workspace = _workspace()
    store = BusinessOSStorefront.query.filter_by(workspace_id=workspace.id).first()
    if not store:
        store = BusinessOSStorefront(workspace_id=workspace.id, headline=workspace.name)
        db.session.add(store)
        db.session.commit()
    if request.method == "POST":
        headline = request.form.get("headline", "").strip()
        description = request.form.get("description", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip().lower()
        address = request.form.get("address", "").strip()
        if not headline or len(headline) > 160 or len(description) > 3000 or len(phone) > 40 or len(address) > 240:
            flash("Check the storefront fields and their length limits.")
        elif email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter a valid public email address.")
        else:
            store.headline, store.description = headline, description
            store.phone, store.public_email, store.address = phone, email, address
            store.published = request.form.get("published") == "yes"
            store.updated_at = utcnow()
            db.session.commit()
            flash("Storefront settings saved.")
            return redirect(url_for("business_os_growth.storefront_settings"))
    content = render_template_string("""
    <section class="card"><form method="post">
    <input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Public headline</label><input name="headline" maxlength="160" required value="{{ store.headline }}">
    <label>About the business</label><textarea name="description" maxlength="3000">{{ store.description }}</textarea>
    <label>Public phone</label><input name="phone" maxlength="40" value="{{ store.phone }}">
    <label>Public email</label><input name="email" type="email" value="{{ store.public_email }}">
    <label>Business address</label><input name="address" maxlength="240" value="{{ store.address }}">
    <label><input style="width:auto" type="checkbox" name="published" value="yes" {% if store.published %}checked{% endif %}> Publish public page</label>
    <button>Save storefront</button></form>
    {% if store.published %}<p><a href="{{ public_url }}">View public storefront</a></p>{% endif %}
    </section>""", store=store, token=_form_token(), public_url=url_for("business_os_growth.public_storefront", slug=workspace.slug))
    return _growth_page("Your online storefront", content)

@business_os_growth.get("/p/<slug>")
def public_storefront(slug):
    workspace, store = _public_workspace(slug)
    products = BusinessOSProduct.query.filter_by(workspace_id=workspace.id, active=True).order_by(BusinessOSProduct.name.asc()).limit(100).all()
    content = render_template_string("""
    <section class="card"><h2>{{ store.headline }}</h2><p>{{ store.description }}</p>
    <p>{{ store.phone }} · {{ store.public_email }}</p><p>{{ store.address }}</p>
    <p class="muted">This page is published by {{ workspace.name }}.</p></section>
    <div class="grid"><section class="card"><h2>Request an appointment</h2>
    <form method="post" action="{{ url_for('business_os_growth.public_booking', slug=workspace.slug) }}"><input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Your name</label><input name="name" required maxlength="120">
    <label>Email</label><input name="email" type="email" maxlength="180">
    <label>Phone</label><input name="phone" maxlength="40">
    <label>Service</label><input name="service" required maxlength="160">
    <label>Requested date and time</label><input type="datetime-local" name="requested_at" required>
    <label>Notes</label><textarea name="notes" maxlength="1000"></textarea><button>Request booking</button></form></section>
    <section class="card"><h2>Contact support</h2><form method="post" action="{{ url_for('business_os_growth.public_support', slug=workspace.slug) }}"><input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Your name</label><input name="name" required maxlength="120">
    <label>Email</label><input name="email" type="email" maxlength="180">
    <label>Subject</label><input name="subject" required maxlength="180">
    <label>Message</label><textarea name="message" required maxlength="5000"></textarea><button>Send request</button></form></section></div>
    """, store=store, workspace=workspace, token=_form_token())
    if products:
        content += render_template_string("""
        <section class="card"><h2>Products and services</h2><div class="grid">
        {% for p in products %}<article class="card"><h3>{{ p.name }}</h3><p>{{ p.description }}</p>
        <strong>KSh {{ "%.2f"|format(p.price_kes) }}</strong>
        {% if p.sku %}<p class="muted">SKU: {{ p.sku }}</p>{% endif %}
        <form method="post" action="{{ url_for('business_os_growth.public_product_enquiry', slug=workspace.slug, product_id=p.id) }}">
        <input type="hidden" name="csrf_token" value="{{ token }}">
        <label>Your name</label><input name="name" maxlength="120" required>
        <label>Phone or email</label><input name="contact" maxlength="180" required>
        <label>Quantity</label><input name="quantity" type="number" min="1" max="10000" value="1" required>
        <label>Message</label><textarea name="message" maxlength="1000"></textarea><button>Enquire about product</button></form></article>{% endfor %}
        </div></section>""", products=products, workspace=workspace, token=_form_token())
    return _growth_page(html.escape(workspace.name) + " · Storefront", content)

@business_os_growth.post("/p/<slug>/book")
@limiter.limit("10 per hour", methods=["POST"])
def public_booking(slug):
    workspace, _ = _public_workspace(slug)
    name = request.form.get("name", "").strip()
    service = request.form.get("service", "").strip()
    raw_date = request.form.get("requested_at", "").strip()
    if not name or not service or len(name) > 120 or len(service) > 160:
        abort(400)
    try:
        requested = datetime.fromisoformat(raw_date)
    except (ValueError, TypeError):
        abort(400)
    if requested < datetime.utcnow() - timedelta(minutes=1) or requested > datetime.utcnow() + timedelta(days=365):
        abort(400)
    slot_start = requested - timedelta(minutes=30)
    slot_end = requested + timedelta(minutes=30)
    conflict = BusinessOSBooking.query.filter(
        BusinessOSBooking.workspace_id == workspace.id,
        BusinessOSBooking.status.in_(("REQUESTED", "CONFIRMED")),
        BusinessOSBooking.requested_at >= slot_start,
        BusinessOSBooking.requested_at < slot_end,
    ).first()
    if conflict:
        abort(409, description="That appointment time is already requested. Please choose another time.")
    booking = BusinessOSBooking(workspace_id=workspace.id, customer_name=name,
        customer_email=request.form.get("email", "").strip().lower()[:180],
        customer_phone=request.form.get("phone", "").strip()[:40],
        service=service, requested_at=requested,
        notes=request.form.get("notes", "").strip()[:1000])
    db.session.add(booking)
    db.session.commit()
    return _growth_page("Booking request received", "<section class='card'>Thank you. The business will review your appointment request and contact you.</section>")

@business_os_growth.post("/p/<slug>/support")
@limiter.limit("10 per hour", methods=["POST"])
def public_support(slug):
    workspace, _ = _public_workspace(slug)
    name = request.form.get("name", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()
    if not name or not subject or not message or len(name) > 120 or len(subject) > 180 or len(message) > 5000:
        abort(400)
    ticket = BusinessOSSupportTicket(workspace_id=workspace.id, customer_name=name,
        customer_email=request.form.get("email", "").strip().lower()[:180],
        subject=subject, message=message)
    db.session.add(ticket)
    db.session.commit()
    return _growth_page("Support request received", "<section class='card'>Your request has been recorded. The business will follow up.</section>")

@business_os_growth.get("/bookings")
@business_os_required
def bookings():
    workspace = _workspace()
    rows = BusinessOSBooking.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSBooking.requested_at.desc()).limit(250).all()
    content = "<section class='card'><table><tr><th>Customer</th><th>Service</th><th>Requested</th><th>Status</th></tr>"
    for row in rows:
        content += "<tr><td>" + html.escape(row.customer_name) + "</td><td>" + html.escape(row.service) + "</td><td>" + row.requested_at.strftime("%Y-%m-%d %H:%M") + "</td><td>" + html.escape(row.status) + "</td></tr>"
    content += "</table></section>"
    for row in rows:
        content += "<section class='card'><form method='post' action='" + url_for("business_os_growth.booking_status", booking_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><select name='status'><option>CONFIRMED</option><option>DECLINED</option><option>COMPLETED</option><option>CANCELLED</option></select><button>Update booking #" + str(row.id) + "</button></form></section>"
    return _growth_page("Booking requests", content)

@business_os_growth.post("/bookings/<int:booking_id>/status")
@business_os_required
def booking_status(booking_id):
    workspace = _workspace()
    booking = BusinessOSBooking.query.filter_by(id=booking_id, workspace_id=workspace.id).first_or_404()
    status = request.form.get("status", "").upper()
    if status not in {"CONFIRMED", "DECLINED", "COMPLETED", "CANCELLED"}:
        abort(400)
    booking.status = status
    db.session.commit()
    return redirect(url_for("business_os_growth.bookings"))

@business_os_growth.get("/support")
@business_os_required
def support_inbox():
    workspace = _workspace()
    rows = BusinessOSSupportTicket.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSSupportTicket.created_at.desc()).limit(250).all()
    content = "<section class='card'><table><tr><th>Customer</th><th>Subject</th><th>Message</th><th>Status</th></tr>"
    for row in rows:
        content += "<tr><td>" + html.escape(row.customer_name) + "</td><td>" + html.escape(row.subject) + "</td><td>" + html.escape(row.message[:300]) + "</td><td>" + html.escape(row.status) + "</td></tr>"
    content += "</table></section>"
    for row in rows:
        replies = BusinessOSSupportReply.query.filter_by(workspace_id=workspace.id, ticket_id=row.id).order_by(BusinessOSSupportReply.created_at.asc()).all()
        content += "<section class='card'><h3>Ticket #" + str(row.id) + " replies</h3>"
        for reply in replies:
            content += "<p>" + html.escape(reply.message) + "</p>"
        content += "<form method='post' action='" + url_for("business_os_growth.support_status", ticket_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><select name='status'><option>OPEN</option><option>IN_PROGRESS</option><option>RESOLVED</option><option>CLOSED</option></select><button>Update status</button></form>"
        content += "<form method='post' action='" + url_for("business_os_growth.support_reply", ticket_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><textarea name='message' maxlength='3000' required></textarea><button>Save internal reply</button></form></section>"
    return _growth_page("Customer support inbox", content)

@business_os_growth.post("/support/<int:ticket_id>/status")
@business_os_required
def support_status(ticket_id):
    workspace = _workspace()
    ticket = BusinessOSSupportTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    status = request.form.get("status", "").upper()
    if status not in {"OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"}:
        abort(400)
    ticket.status = status
    db.session.commit()
    return redirect(url_for("business_os_growth.support_inbox"))

@business_os_growth.route("/follow-ups", methods=["GET", "POST"])
@business_os_required
def follow_ups():
    workspace = _workspace()
    if request.method == "POST":
        name = request.form.get("customer_name", "").strip()
        note = request.form.get("note", "").strip()
        contact = request.form.get("contact", "").strip()
        try:
            due = datetime.fromisoformat(request.form.get("due_at", ""))
        except (TypeError, ValueError):
            abort(400)
        if not name or not note or len(name) > 120 or len(note) > 1000 or len(contact) > 180:
            abort(400)
        db.session.add(BusinessOSFollowUp(workspace_id=workspace.id, customer_name=name,
            customer_contact=contact, note=note, due_at=due, created_by=current_user.id))
        db.session.commit()
        return redirect(url_for("business_os_growth.follow_ups"))
    rows = BusinessOSFollowUp.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSFollowUp.due_at.asc()).limit(250).all()
    content = render_template_string("""
    <section class="card"><form method="post"><input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Customer</label><input name="customer_name" required maxlength="120">
    <label>Phone or email</label><input name="contact" maxlength="180">
    <label>Follow-up note</label><textarea name="note" required maxlength="1000"></textarea>
    <label>Due date</label><input type="datetime-local" name="due_at" required><button>Add reminder</button></form></section>
    <section class="card"><table><tr><th>Customer</th><th>Due</th><th>Note</th><th>Status</th></tr>
    {% for r in rows %}<tr><td>{{ r.customer_name }}</td><td>{{ r.due_at.strftime('%Y-%m-%d %H:%M') }}</td><td>{{ r.note }}</td><td>{{ r.status }}</td></tr>{% endfor %}
    </table></section>""", rows=rows, token=_form_token())
    for row in rows:
        if row.status != "COMPLETED":
            content += "<section class='card'><form method='post' action='" + url_for("business_os_growth.complete_follow_up", item_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><button>Complete follow-up #" + str(row.id) + "</button></form></section>"
    return _growth_page("Customer follow-ups", content)

@business_os_growth.post("/follow-ups/<int:item_id>/complete")
@business_os_required
def complete_follow_up(item_id):
    workspace = _workspace()
    item = BusinessOSFollowUp.query.filter_by(id=item_id, workspace_id=workspace.id).first_or_404()
    item.status = "COMPLETED"
    db.session.commit()
    return redirect(url_for("business_os_growth.follow_ups"))

@business_os_growth.route("/loyalty", methods=["GET", "POST"])
@business_os_required
def loyalty():
    workspace = _workspace()
    if request.method == "POST":
        name = request.form.get("customer_name", "").strip()
        key = request.form.get("customer_key", "").strip().lower()
        reason = request.form.get("reason", "").strip()
        try:
            points = int(request.form.get("points", "0"))
        except ValueError:
            abort(400)
        if not name or not key or not reason or len(name) > 120 or len(key) > 180 or len(reason) > 240 or points == 0 or abs(points) > 100000:
            abort(400)
        db.session.add(BusinessOSLoyaltyEntry(workspace_id=workspace.id, customer_key=key,
            customer_name=name, points_delta=points, reason=reason, created_by=current_user.id))
        db.session.commit()
        return redirect(url_for("business_os_growth.loyalty"))
    entries = BusinessOSLoyaltyEntry.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSLoyaltyEntry.created_at.desc()).limit(500).all()
    totals = db.session.query(BusinessOSLoyaltyEntry.customer_key, func.max(BusinessOSLoyaltyEntry.customer_name),
        func.sum(BusinessOSLoyaltyEntry.points_delta)).filter_by(workspace_id=workspace.id).group_by(BusinessOSLoyaltyEntry.customer_key).all()
    content = render_template_string("""
    <section class="card"><p>Points are a business-managed ledger. Redemptions and cash value are not automatically processed.</p>
    <form method="post"><input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Customer name</label><input name="customer_name" required>
    <label>Unique customer email or phone</label><input name="customer_key" required>
    <label>Points adjustment (+ earn / - manual reversal)</label><input name="points" type="number" required>
    <label>Reason</label><input name="reason" maxlength="240" required><button>Record points</button></form></section>
    <section class="card"><h2>Balances</h2><table><tr><th>Customer</th><th>Points</th></tr>
    {% for key,name,total in totals %}<tr><td>{{ name }} · {{ key }}</td><td>{{ total }}</td></tr>{% endfor %}</table></section>
    """, token=_form_token(), totals=totals)
    return _growth_page("Customer loyalty", content)

@business_os_growth.get("/receipts/<int:record_id>")
@business_os_required
def receipt(record_id):
    workspace = _workspace()
    record = BusinessOSRecord.query.filter_by(id=record_id, workspace_id=workspace.id, module="finance").first_or_404()
    content = render_template_string("""
    <section class="card"><h2>{{ workspace.name }}</h2><h3>Payment / finance record receipt</h3>
    <p>Reference: {{ record.id }}</p><p>Description: {{ record.title }}</p>
    <p>Recorded amount: KSh {{ "%.2f"|format(record.amount_kes or 0) }}</p>
    <p>Status: {{ record.status }}</p><p>Details: {{ record.details }}</p>
    <p class="muted">This is a record generated by the business, not proof of bank or M-Pesa settlement.</p>
    <button onclick="window.print()">Print receipt</button></section>
    """, workspace=workspace, record=record)
    return _growth_page("Business receipt", content)

@business_os_growth.get("/growth-analytics")
@business_os_required
def growth_analytics():
    workspace = _workspace()
    counts = {
        "booking_requests": BusinessOSBooking.query.filter_by(workspace_id=workspace.id).count(),
        "open_support_tickets": BusinessOSSupportTicket.query.filter_by(workspace_id=workspace.id, status="OPEN").count(),
        "pending_follow_ups": BusinessOSFollowUp.query.filter_by(workspace_id=workspace.id, status="PENDING").count(),
        "loyalty_entries": BusinessOSLoyaltyEntry.query.filter_by(workspace_id=workspace.id).count(),
    }
    content = "<section class='card'><div class='grid'>"
    for label, value in counts.items():
        content += "<div><h3>" + label.replace("_", " ").title() + "</h3><p style='font-size:28px'>" + str(value) + "</p></div>"
    content += "</div><p class='muted'>Operational counts from this workspace only. They are not revenue or profit figures.</p></section>"
    return _growth_page("Growth analytics", content)


# Additional customer conversion and retention features.
class BusinessOSProduct(db.Model):
    __tablename__ = "business_os_product"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    sku = db.Column(db.String(80), nullable=False, default="")
    description = db.Column(db.String(2000), nullable=False, default="")
    price_kes = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSProductEnquiry(db.Model):
    __tablename__ = "business_os_product_enquiry"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("business_os_product.id"), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    customer_contact = db.Column(db.String(180), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    message = db.Column(db.String(1000), nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="NEW")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSSupportReply(db.Model):
    __tablename__ = "business_os_support_reply"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("business_os_support_ticket.id"), nullable=False, index=True)
    responder_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    message = db.Column(db.String(3000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

class BusinessOSLoyaltyRedemption(db.Model):
    __tablename__ = "business_os_loyalty_redemption"
    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("business_os_workspace.id"), nullable=False, index=True)
    customer_key = db.Column(db.String(180), nullable=False, index=True)
    customer_name = db.Column(db.String(120), nullable=False)
    points = db.Column(db.Integer, nullable=False)
    reward_description = db.Column(db.String(240), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="PENDING")
    reviewed_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    reviewed_at = db.Column(db.DateTime)

@business_os_growth.route("/catalogue", methods=["GET", "POST"])
@business_os_required
def catalogue():
    workspace = _workspace()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        sku = request.form.get("sku", "").strip()
        description = request.form.get("description", "").strip()
        try:
            price = Decimal(request.form.get("price", ""))
        except (InvalidOperation, TypeError):
            abort(400)
        if not name or len(name) > 160 or len(sku) > 80 or len(description) > 2000 or not price.is_finite() or price < 0 or price > Decimal("999999999999.99"):
            abort(400)
        db.session.add(BusinessOSProduct(workspace_id=workspace.id, name=name, sku=sku,
            description=description, price_kes=price))
        db.session.commit()
        flash("Product or service added to your public catalogue.")
        return redirect(url_for("business_os_growth.catalogue"))
    products = BusinessOSProduct.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSProduct.created_at.desc()).limit(250).all()
    content = render_template_string("""
    <section class="card"><h2>Add a product or service</h2><form method="post">
    <input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Name</label><input name="name" maxlength="160" required>
    <label>SKU (optional)</label><input name="sku" maxlength="80">
    <label>Description</label><textarea name="description" maxlength="2000"></textarea>
    <label>Price (KSh)</label><input type="number" name="price" min="0" step="0.01" required>
    <button>Add to catalogue</button></form></section>
    <section class="card"><h2>Catalogue items</h2><table><tr><th>Product</th><th>SKU</th><th>Price</th><th>Status</th></tr>
    {% for p in products %}<tr><td>{{ p.name }}</td><td>{{ p.sku }}</td><td>KSh {{ "%.2f"|format(p.price_kes) }}</td><td>{{ "Active" if p.active else "Hidden" }}<form method="post" action="{{ url_for('business_os_growth.product_visibility', product_id=p.id) }}"><input type="hidden" name="csrf_token" value="{{ token }}"><input type="hidden" name="active" value="{{ 'no' if p.active else 'yes' }}"><button>{{ "Hide" if p.active else "Publish" }}</button></form></td></tr>{% endfor %}
    </table></section>""", token=_form_token(), products=products)
    return _growth_page("Products and services", content)

@business_os_growth.post("/catalogue/<int:product_id>/visibility")
@business_os_required
def product_visibility(product_id):
    workspace = _workspace()
    product = BusinessOSProduct.query.filter_by(id=product_id, workspace_id=workspace.id).first_or_404()
    product.active = request.form.get("active") == "yes"
    db.session.commit()
    return redirect(url_for("business_os_growth.catalogue"))

@business_os_growth.post("/p/<slug>/products/<int:product_id>/enquire")
@limiter.limit("10 per hour", methods=["POST"])
def public_product_enquiry(slug, product_id):
    workspace, _ = _public_workspace(slug)
    product = BusinessOSProduct.query.filter_by(id=product_id, workspace_id=workspace.id, active=True).first_or_404()
    name = request.form.get("name", "").strip()
    contact = request.form.get("contact", "").strip()
    message = request.form.get("message", "").strip()
    try:
        quantity = int(request.form.get("quantity", "1"))
    except (ValueError, TypeError):
        abort(400)
    if not name or len(name) > 120 or not contact or len(contact) > 180 or len(message) > 1000 or quantity < 1 or quantity > 10000:
        abort(400)
    db.session.add(BusinessOSProductEnquiry(workspace_id=workspace.id, product_id=product.id,
        customer_name=name, customer_contact=contact, quantity=quantity, message=message))
    db.session.commit()
    return _growth_page("Enquiry received", "<section class='card'>Your enquiry has been recorded. The business will contact you to confirm availability and payment.</section>")

@business_os_growth.get("/product-enquiries")
@business_os_required
def product_enquiries():
    workspace = _workspace()
    rows = BusinessOSProductEnquiry.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSProductEnquiry.created_at.desc()).limit(250).all()
    content = "<section class='card'><table><tr><th>Product</th><th>Customer</th><th>Contact</th><th>Qty</th><th>Status</th></tr>"
    for row in rows:
        product = BusinessOSProduct.query.filter_by(id=row.product_id, workspace_id=workspace.id).first()
        content += "<tr><td>" + html.escape(product.name if product else "Removed product") + "</td><td>" + html.escape(row.customer_name) + "</td><td>" + html.escape(row.customer_contact) + "</td><td>" + str(row.quantity) + "</td><td>" + html.escape(row.status) + "</td></tr>"
        content += "<tr><td colspan='5'><form method='post' action='" + url_for("business_os_growth.product_enquiry_status", enquiry_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><select name='status'><option>NEW</option><option>CONTACTED</option><option>QUOTED</option><option>WON</option><option>LOST</option></select><button>Update enquiry #" + str(row.id) + "</button></form></td></tr>"
    content += "</table></section>"
    return _growth_page("Product enquiries", content)

@business_os_growth.post("/support/<int:ticket_id>/reply")
@business_os_required
def support_reply(ticket_id):
    workspace = _workspace()
    ticket = BusinessOSSupportTicket.query.filter_by(id=ticket_id, workspace_id=workspace.id).first_or_404()
    message = request.form.get("message", "").strip()
    if not message or len(message) > 3000:
        abort(400)
    db.session.add(BusinessOSSupportReply(workspace_id=workspace.id, ticket_id=ticket.id,
        responder_user_id=current_user.id, message=message))
    if ticket.status == "OPEN":
        ticket.status = "IN_PROGRESS"
    db.session.commit()
    flash("Reply saved internally. It has not been emailed or sent to WhatsApp.")
    return redirect(url_for("business_os_growth.support_inbox"))

@business_os_growth.route("/loyalty/redemptions", methods=["GET", "POST"])
@business_os_required
def loyalty_redemptions():
    workspace = _workspace()
    if request.method == "POST":
        key = request.form.get("customer_key", "").strip().lower()
        name = request.form.get("customer_name", "").strip()
        reward = request.form.get("reward", "").strip()
        try:
            points = int(request.form.get("points", "0"))
        except (TypeError, ValueError):
            abort(400)
        earned = db.session.query(func.coalesce(func.sum(BusinessOSLoyaltyEntry.points_delta), 0)).filter_by(
            workspace_id=workspace.id, customer_key=key).scalar()
        reserved = db.session.query(func.coalesce(func.sum(BusinessOSLoyaltyRedemption.points), 0)).filter_by(
            workspace_id=workspace.id, customer_key=key, status="PENDING").scalar()
        if not key or not name or not reward or len(key) > 180 or len(name) > 120 or len(reward) > 240 or points <= 0 or points > 100000 or points > int(earned or 0) - int(reserved or 0):
            flash("Insufficient available points or invalid redemption details.")
            return redirect(url_for("business_os_growth.loyalty_redemptions"))
        db.session.add(BusinessOSLoyaltyRedemption(workspace_id=workspace.id, customer_key=key,
            customer_name=name, points=points, reward_description=reward))
        db.session.commit()
        flash("Redemption request recorded for owner review. No reward has been issued.")
        return redirect(url_for("business_os_growth.loyalty_redemptions"))
    rows = BusinessOSLoyaltyRedemption.query.filter_by(workspace_id=workspace.id).order_by(BusinessOSLoyaltyRedemption.created_at.desc()).limit(250).all()
    content = render_template_string("""
    <section class="card"><h2>Record redemption request</h2><form method="post">
    <input type="hidden" name="csrf_token" value="{{ token }}">
    <label>Customer name</label><input name="customer_name" required>
    <label>Customer email or phone</label><input name="customer_key" required>
    <label>Points requested</label><input name="points" type="number" min="1" required>
    <label>Reward requested</label><input name="reward" maxlength="240" required><button>Submit for review</button></form></section>
    <section class="card"><table><tr><th>Customer</th><th>Points</th><th>Reward</th><th>Status</th></tr>
    {% for r in rows %}<tr><td>{{ r.customer_name }}</td><td>{{ r.points }}</td><td>{{ r.reward_description }}</td><td>{{ r.status }}</td></tr>{% endfor %}
    </table></section>""", token=_form_token(), rows=rows)
    for row in rows:
        if row.status == "PENDING":
            content += "<section class='card'><form method='post' action='" + url_for("business_os_growth.review_redemption", redemption_id=row.id) + "'><input type='hidden' name='csrf_token' value='" + _form_token() + "'><button name='decision' value='APPROVE'>Approve</button> <button name='decision' value='REJECT'>Reject</button></form></section>"
    return _growth_page("Loyalty redemption requests", content)

@business_os_growth.post("/loyalty/redemptions/<int:redemption_id>/review")
@business_os_required
def review_redemption(redemption_id):
    workspace = _workspace()
    redemption = BusinessOSLoyaltyRedemption.query.filter_by(id=redemption_id, workspace_id=workspace.id).first_or_404()
    decision = request.form.get("decision", "").upper()
    if redemption.status != "PENDING" or decision not in {"APPROVE", "REJECT"}:
        abort(400)
    if decision == "APPROVE":
        balance = db.session.query(func.coalesce(func.sum(BusinessOSLoyaltyEntry.points_delta), 0)).filter_by(
            workspace_id=workspace.id, customer_key=redemption.customer_key).scalar()
        pending = db.session.query(func.coalesce(func.sum(BusinessOSLoyaltyRedemption.points), 0)).filter(
            BusinessOSLoyaltyRedemption.workspace_id == workspace.id,
            BusinessOSLoyaltyRedemption.customer_key == redemption.customer_key,
            BusinessOSLoyaltyRedemption.status == "PENDING",
            BusinessOSLoyaltyRedemption.id != redemption.id).scalar()
        if redemption.points > int(balance or 0) - int(pending or 0):
            abort(409, description="Customer no longer has enough available points.")
        db.session.add(BusinessOSLoyaltyEntry(workspace_id=workspace.id, customer_key=redemption.customer_key,
            customer_name=redemption.customer_name, points_delta=-redemption.points,
            reason="Approved redemption: " + redemption.reward_description, created_by=current_user.id))
        redemption.status = "APPROVED"
    else:
        redemption.status = "REJECTED"
    redemption.reviewed_by = current_user.id
    redemption.reviewed_at = utcnow()
    db.session.commit()
    return redirect(url_for("business_os_growth.loyalty_redemptions"))

@business_os_growth.get("/receipts")
@business_os_required
def receipts():
    workspace = _workspace()
    rows = BusinessOSRecord.query.filter_by(workspace_id=workspace.id, module="finance").order_by(BusinessOSRecord.created_at.desc()).limit(250).all()
    content = "<section class='card'><table><tr><th>Record</th><th>Amount</th><th>Status</th><th>Receipt</th></tr>"
    for row in rows:
        content += "<tr><td>" + html.escape(row.title) + "</td><td>KSh " + html.escape(str(row.amount_kes)) + "</td><td>" + html.escape(row.status) + "</td><td><a href='" + url_for("business_os_growth.receipt", record_id=row.id) + "'>Open printable record</a></td></tr>"
    content += "</table><p class='muted'>These are business-entered records, not provider-verified proof of payment.</p></section>"
    return _growth_page("Receipts and finance records", content)


@business_os_growth.post("/product-enquiries/<int:enquiry_id>/status")
@business_os_required
def product_enquiry_status(enquiry_id):
    workspace = _workspace()
    enquiry = BusinessOSProductEnquiry.query.filter_by(id=enquiry_id, workspace_id=workspace.id).first_or_404()
    status = request.form.get("status", "").upper()
    if status not in {"NEW", "CONTACTED", "QUOTED", "WON", "LOST"}:
        abort(400)
    enquiry.status = status
    db.session.commit()
    return redirect(url_for("business_os_growth.product_enquiries"))
