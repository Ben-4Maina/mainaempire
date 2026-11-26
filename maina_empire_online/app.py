
import os, secrets, hashlib, hmac, csv, io, smtplib
from email.message import EmailMessage
from urllib.parse import urlparse
from datetime import datetime, date
from functools import wraps
from decimal import Decimal, InvalidOperation
from flask import Flask, request, redirect, url_for, render_template, flash, session, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect, generate_csrf

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-this-before-deploy")
database_url = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(os.path.dirname(__file__), "empire_ledger.db"))
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"
app.config["PERMANENT_SESSION_LIFETIME"] = 60 * 60 * 8

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the control center."

def utcnow():
    return datetime.utcnow()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    @property
    def is_active(self): return self.active
    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    pillar = db.Column(db.String(100), nullable=False)
    subsidiary = db.Column(db.String(120), default="")
    customer = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), default="")
    amount_kes = db.Column(db.Numeric(14,2), nullable=False, default=0)
    expense_kes = db.Column(db.Numeric(14,2), nullable=False, default=0)
    delivery_ref = db.Column(db.String(120), default="")
    cargo_tonnes = db.Column(db.Numeric(10,2), nullable=False, default=0)
    routing_tier = db.Column(db.String(80), default="")
    payment_status = db.Column(db.String(30), default="PENDING")
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(240), nullable=False)
    amount_kes = db.Column(db.Numeric(14,2), nullable=False)
    subsidiary = db.Column(db.String(120), default="")
    spent_on = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=utcnow)

class Outreach(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    channel = db.Column(db.String(100), nullable=False)
    emails_sent = db.Column(db.Integer, default=0)
    ad_spend_kes = db.Column(db.Numeric(14,2), default=0)
    notes = db.Column(db.String(240), default="")
    logged_at = db.Column(db.DateTime, default=utcnow)

class Subsidiary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    wave = db.Column(db.String(80), default="Unscheduled")
    status = db.Column(db.String(30), default="PLANNED")
    created_at = db.Column(db.DateTime, default=utcnow)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), default="")
    phone = db.Column(db.String(50), default="")
    organization = db.Column(db.String(160), default="")
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow)

class CustomerAccount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(50), default="")
    organization = db.Column(db.String(160), default="")
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)

class ServiceRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    division = db.Column(db.String(100), nullable=False)
    service = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    budget_kes = db.Column(db.Numeric(14,2), nullable=False, default=0)
    status = db.Column(db.String(30), nullable=False, default="RECEIVED")
    staff_notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow)
    customer = db.relationship("CustomerAccount", backref=db.backref("requests", lazy=True))

class Invoice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=True, index=True)
    customer_name = db.Column(db.String(160), nullable=False)
    customer_email = db.Column(db.String(180), default="")
    description = db.Column(db.String(240), nullable=False)
    amount_kes = db.Column(db.Numeric(14,2), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="DRAFT")
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    customer = db.relationship("CustomerAccount")

class PaymentRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoice.id"), nullable=False, index=True)
    amount_kes = db.Column(db.Numeric(14,2), nullable=False)
    method = db.Column(db.String(40), nullable=False, default="MANUAL")
    reference = db.Column(db.String(120), default="")
    status = db.Column(db.String(24), nullable=False, default="PENDING")
    received_at = db.Column(db.DateTime, default=utcnow)
    invoice = db.relationship("Invoice", backref=db.backref("payments", lazy=True))

class Shipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_name = db.Column(db.String(160), nullable=False)
    customer_email = db.Column(db.String(180), default="")
    origin = db.Column(db.String(180), nullable=False)
    destination = db.Column(db.String(180), nullable=False)
    cargo_description = db.Column(db.String(240), default="")
    cargo_tonnes = db.Column(db.Numeric(10,2), default=0)
    status = db.Column(db.String(30), nullable=False, default="BOOKED")
    tracking_note = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow)

class AiPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    annual_price_kes = db.Column(db.Numeric(14,2), nullable=False, default=0)
    included_units = db.Column(db.Integer, nullable=False, default=0)
    active = db.Column(db.Boolean, default=True, nullable=False)

class AiSubscription(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("ai_plan.id"), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="PENDING")
    starts_on = db.Column(db.Date, nullable=True)
    ends_on = db.Column(db.Date, nullable=True)
    customer = db.relationship("CustomerAccount")
    plan = db.relationship("AiPlan")

class ApiUsage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    credential_id = db.Column(db.Integer, db.ForeignKey("api_credential.id"), nullable=False, index=True)
    endpoint = db.Column(db.String(180), nullable=False)
    units = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=utcnow)

class ApiCredential(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(120), nullable=False)
    prefix = db.Column(db.String(30), nullable=False)
    key_hash = db.Column(db.String(64), nullable=False, unique=True)
    tier = db.Column(db.String(40), default="STANDARD")
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    last_used_at = db.Column(db.DateTime)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    action = db.Column(db.String(120), nullable=False)
    details = db.Column(db.String(500), default="")
    created_at = db.Column(db.DateTime, default=utcnow)

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            flash("Administrator permission is required.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapped

def audit(action, details=""):
    db.session.add(AuditLog(user_id=current_user.id if current_user.is_authenticated else None,
                            action=action, details=details[:500]))
    db.session.commit()

def send_notification(recipient, subject, body):
    """Send an email only when SMTP is explicitly configured; never block saved business records."""
    host = os.environ.get("SMTP_HOST")
    sender = os.environ.get("SMTP_FROM")
    if not host or not sender or not recipient:
        app.logger.info("Email notification skipped: SMTP settings or recipient missing.")
        return False
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
        username = os.environ.get("SMTP_USERNAME", "")
        password = os.environ.get("SMTP_PASSWORD", "")
        with smtplib.SMTP(host, port, timeout=12) as smtp:
            smtp.ehlo()
            if os.environ.get("SMTP_STARTTLS", "1") == "1":
                smtp.starttls()
                smtp.ehlo()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
        return True
    except Exception:
        app.logger.exception("Email notification delivery failed.")
        return False

def money(value):
    try:
        amount = Decimal(str(value or "0"))
        if not amount.is_finite() or amount < 0: raise ValueError()
        return amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid non-negative amount.")

def summary():
    paid_orders = Order.query.filter_by(payment_status="VERIFIED").all()
    gross = sum((o.amount_kes for o in paid_orders), Decimal("0"))
    order_costs = sum((o.expense_kes for o in paid_orders), Decimal("0"))
    expenses = sum((e.amount_kes for e in Expense.query.all()), Decimal("0"))
    ad_spend = sum((o.ad_spend_kes for o in Outreach.query.all()), Decimal("0"))
    total_expenses = order_costs + expenses + ad_spend
    net = gross - total_expenses
    allocatable = max(net, Decimal("0"))
    return {"gross": gross, "expenses": total_expenses, "net": net,
            "reinvest": allocatable * Decimal(".80"),
            "salary": allocatable * Decimal(".01"),
            "dividend": allocatable * Decimal(".19"),
            "pending": Order.query.filter_by(payment_status="PENDING").count(),
            "orders": Order.query.count(), "customers": Customer.query.count(),
            "subsidiaries": Subsidiary.query.count()}

@login_manager.user_loader
def load_user(user_id): return db.session.get(User, int(user_id))

@app.context_processor
def inject_globals(): return {"csrf_token": generate_csrf, "now": utcnow}

@app.route("/setup", methods=["GET", "POST"])
def setup():
    if User.query.first():
        return redirect(url_for("login"))
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        confirm = request.form.get("confirm","")
        if len(username) < 3 or len(password) < 12:
            flash("Use a username of at least 3 characters and a password of at least 12 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            user = User(username=username, role="admin")
            user.set_password(password)
            db.session.add(user); db.session.commit()
            login_user(user); audit("Initial administrator created", username)
            return redirect(url_for("dashboard"))
    return render_template("setup.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username","").strip()).first()
        if user and user.active and user.check_password(request.form.get("password","")):
            login_user(user); session.permanent = True
            audit("Signed in", user.username)
            next_url = request.args.get("next", "")
            parsed_next = urlparse(next_url)
            if next_url.startswith("/") and not next_url.startswith("//") and not parsed_next.netloc:
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    audit("Signed out", current_user.username)
    logout_user()
    return redirect(url_for("login"))

@app.route("/")
def public_home():
    return render_template("landing.html")

@app.route("/portal/register", methods=["GET", "POST"])
def portal_register():
    if session.get("customer_account_id"):
        return redirect(url_for("customer_portal"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        organization = request.form.get("organization", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if len(name) < 2 or "@" not in email or "." not in email.split("@")[-1]:
            flash("Enter your name and a valid email address.", "error")
        elif len(password) < 12:
            flash("Choose a password with at least 12 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif CustomerAccount.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please sign in.", "error")
        else:
            account = CustomerAccount(name=name, email=email, phone=phone, organization=organization)
            account.set_password(password)
            db.session.add(account); db.session.commit()
            send_notification(account.email, 'Welcome to Maina Empire', 'Hello '+account.name+', your Maina Empire customer account is ready. Sign in to submit and track service requests.')
            session["customer_account_id"] = account.id; session.permanent = True
            flash("Your customer account has been created.", "success")
            return redirect(url_for("customer_portal"))
    return render_template("portal_register.html")

@app.route("/portal/login", methods=["GET", "POST"])
def portal_login():
    if session.get("customer_account_id"):
        return redirect(url_for("customer_portal"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        account = CustomerAccount.query.filter_by(email=email).first()
        if account and account.active and account.check_password(request.form.get("password", "")):
            session["customer_account_id"] = account.id; session.permanent = True
            return redirect(url_for("customer_portal"))
        flash("Email or password is incorrect, or the account is inactive.", "error")
    return render_template("portal_login.html")

def current_customer():
    account_id = session.get("customer_account_id")
    return db.session.get(CustomerAccount, account_id) if account_id else None

@app.route("/portal/payments")
def customer_payments():
    account = current_customer()
    if not account or not account.active:
        session.pop("customer_account_id", None)
        return redirect(url_for("portal_login"))
    return render_template("customer_payments.html", account=account)

@app.route("/payments/webhook", methods=["POST"])
def payment_webhook():
    # Placeholder endpoint: no payment is accepted until a provider-specific,
    # authenticated callback implementation is configured and tested.
    app.logger.warning("Unconfigured payment webhook received; request rejected.")
    return jsonify({"error": "Payment provider integration is not configured."}), 501

@app.route("/portal/logout", methods=["POST"])
def portal_logout():
    session.pop("customer_account_id", None)
    flash("You have signed out of the customer portal.", "success")
    return redirect(url_for("public_home"))

@app.route("/portal", methods=["GET", "POST"])
def customer_portal():
    account = current_customer()
    if not account or not account.active:
        session.pop("customer_account_id", None)
        return redirect(url_for("portal_login"))
    if request.method == "POST":
        division = request.form.get("division", "").strip()
        service = request.form.get("service", "").strip()
        description = request.form.get("description", "").strip()
        try:
            budget = money(request.form.get("budget_kes") or "0")
            if division not in ("Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"):
                raise ValueError("Choose one of the listed business divisions.")
            if not service or len(description) < 10:
                raise ValueError("Enter a service name and at least 10 characters describing your request.")
            item = ServiceRequest(customer_id=account.id, division=division, service=service,
                                  description=description, budget_kes=budget)
            db.session.add(item); db.session.commit()
            send_notification(account.email, 'Maina Empire request received', 'Hello '+account.name+', we received your request #'+str(item.id)+' for '+item.service+'. Current status: RECEIVED.')
            flash("Your request has been received. Our team will review it and contact you.", "success")
            return redirect(url_for("customer_portal"))
        except ValueError as exc:
            flash(str(exc), "error")
    requests = ServiceRequest.query.filter_by(customer_id=account.id).order_by(ServiceRequest.created_at.desc()).all()
    return render_template("customer_portal.html", account=account, requests=requests)

@app.route("/service-requests")
@login_required
def service_requests():
    items = ServiceRequest.query.order_by(ServiceRequest.created_at.desc()).limit(300).all()
    return render_template("service_requests.html", items=items)

@app.route("/service-requests/<int:request_id>/status", methods=["POST"])
@admin_required
def update_service_request(request_id):
    item = db.get_or_404(ServiceRequest, request_id)
    status = request.form.get("status", "")
    if status not in ("RECEIVED", "IN_REVIEW", "QUOTED", "ACCEPTED", "DECLINED", "COMPLETED"):
        flash("Invalid request status.", "error")
    else:
        item.status = status
        item.staff_notes = request.form.get("staff_notes", "").strip()[:2000]
        db.session.commit()
        send_notification(item.customer.email, 'Maina Empire request update', 'Hello '+item.customer.name+', your request #'+str(item.id)+' is now '+status+'. Update: '+(item.staff_notes or 'Please contact our team if you need more information.'))
        audit("Customer service request updated", f"Request #{item.id}: {status}")
        flash("Customer request updated.", "success")
    return redirect(url_for("service_requests"))

@app.route("/dashboard")
@login_required
def dashboard():
    s = summary()
    recent = Order.query.order_by(Order.created_at.desc()).limit(7).all()
    return render_template("dashboard.html", s=s, recent=recent)

@app.route("/orders", methods=["GET","POST"])
@login_required
def orders():
    if request.method == "POST":
        try:
            amount = money(request.form.get("amount"))
            expense = money(request.form.get("expense") or "0")
            # New orders always begin as pending. Only the admin-only verification route
            # may mark a payment as verified after funds are independently confirmed.
            status = "PENDING"
            pillar = request.form.get("pillar","").strip()
            tonnes = money(request.form.get("cargo_tonnes") or "0")
            routing = request.form.get("routing_tier","").strip()
            delivery_ref = ""
            if pillar == "Vanguard-Logistics":
                delivery_ref = "VG-" + secrets.token_hex(4).upper()
                routing = "PRIORITY-EXPRESS" if (amount >= Decimal("1000000") or tonnes >= Decimal("80")) else "STANDARD-CORRIDOR"
            item = Order(pillar=pillar, subsidiary=request.form.get("subsidiary","").strip(),
                customer=request.form.get("customer","").strip(), email=request.form.get("email","").strip(),
                amount_kes=amount, expense_kes=expense, payment_status=status,
                delivery_ref=delivery_ref, cargo_tonnes=tonnes,
                routing_tier=routing, notes=request.form.get("notes","").strip())
            if not item.pillar or not item.customer: raise ValueError("Division and customer are required.")
            db.session.add(item); db.session.commit(); audit("Order recorded", f"#{item.id} {item.pillar} {amount} KES")
            flash("Order recorded. Revenue is counted only when payment status is VERIFIED.", "success")
            return redirect(url_for("orders"))
        except ValueError as e: flash(str(e), "error")
    return render_template("orders.html", items=Order.query.order_by(Order.created_at.desc()).limit(200).all())

@app.route("/orders/<int:item_id>/verify", methods=["POST"])
@admin_required
def verify_order(item_id):
    item = db.get_or_404(Order, item_id)
    if item.payment_status != "PENDING":
        flash("Only pending orders can be verified. Review the current payment status.", "error")
        return redirect(url_for("orders"))
    item.payment_status = "VERIFIED"; db.session.commit()
    audit("Payment marked verified", f"Order #{item.id}; manual admin confirmation")
    flash("Payment marked verified. Confirm the funds in your payment provider before doing this.", "success")
    return redirect(url_for("orders"))

@app.route("/orders/<int:item_id>/cancel", methods=["POST"])
@admin_required
def cancel_order(item_id):
    item = db.get_or_404(Order, item_id); item.payment_status = "CANCELLED"
    db.session.commit(); audit("Order cancelled", f"#{item.id}")
    flash("Order cancelled.", "success"); return redirect(url_for("orders"))

@app.route("/expenses", methods=["GET","POST"])
@login_required
def expenses():
    if request.method == "POST":
        try:
            amount = money(request.form.get("amount"))
            category = request.form.get("category","").strip()
            desc = request.form.get("description","").strip()
            if not category or not desc: raise ValueError("Category and description are required.")
            item = Expense(category=category, description=desc, amount_kes=amount,
                subsidiary=request.form.get("subsidiary","").strip())
            try: item.spent_on = date.fromisoformat(request.form.get("spent_on",""))
            except ValueError: item.spent_on = date.today()
            db.session.add(item); db.session.commit(); audit("Expense recorded", f"{desc}: {amount} KES")
            flash("Expense recorded.", "success"); return redirect(url_for("expenses"))
        except ValueError as e: flash(str(e), "error")
    return render_template("expenses.html", items=Expense.query.order_by(Expense.spent_on.desc()).limit(200).all())

@app.route("/marketing", methods=["GET","POST"])
@login_required
def marketing():
    if request.method == "POST":
        try:
            channel = request.form.get("channel","").strip()
            count = int(request.form.get("emails_sent") or 0)
            spend = money(request.form.get("ad_spend") or "0")
            if not channel or count < 0: raise ValueError("Enter a channel and a non-negative outreach count.")
            item = Outreach(channel=channel, emails_sent=count, ad_spend_kes=spend,
                            notes=request.form.get("notes","").strip())
            db.session.add(item); db.session.commit(); audit("Marketing activity logged", channel)
            flash("Marketing activity recorded.", "success"); return redirect(url_for("marketing"))
        except ValueError as e: flash(str(e), "error")
    return render_template("marketing.html", items=Outreach.query.order_by(Outreach.logged_at.desc()).limit(200).all())

@app.route("/subsidiaries", methods=["GET","POST"])
@login_required
def subsidiaries():
    if request.method == "POST":
        code = request.form.get("code","").strip().upper()
        name = request.form.get("name","").strip()
        if not code or not name:
            flash("Code and company name are required.", "error")
        elif Subsidiary.query.filter_by(code=code).first():
            flash("That subsidiary code already exists.", "error")
        else:
            item = Subsidiary(code=code, name=name, wave=request.form.get("wave","Unscheduled"),
                              status=request.form.get("status","PLANNED"))
            db.session.add(item); db.session.commit(); audit("Subsidiary registered", f"{code}: {name}")
            flash("Subsidiary registered.", "success"); return redirect(url_for("subsidiaries"))
    return render_template("subsidiaries.html", items=Subsidiary.query.order_by(Subsidiary.created_at.desc()).all())

@app.route("/customers", methods=["GET","POST"])
@login_required
def customers():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        if not name: flash("Customer name is required.", "error")
        else:
            item = Customer(name=name, email=request.form.get("email","").strip(),
                phone=request.form.get("phone","").strip(), organization=request.form.get("organization","").strip(),
                notes=request.form.get("notes","").strip())
            db.session.add(item); db.session.commit(); audit("Customer added", name)
            flash("Customer added.", "success"); return redirect(url_for("customers"))
    return render_template("customers.html", items=Customer.query.order_by(Customer.created_at.desc()).all())

@app.route("/treasury")
@login_required
def treasury():
    return render_template("treasury.html", s=summary())

@app.route("/api-keys", methods=["GET","POST"])
@admin_required
def api_keys():
    shown_key = None
    if request.method == "POST":
        label = request.form.get("label","").strip()
        tier = request.form.get("tier","STANDARD")
        if not label: flash("Give the credential a label.", "error")
        else:
            raw = "mai_live_" + secrets.token_urlsafe(32)
            digest = hashlib.sha256(raw.encode()).hexdigest()
            item = ApiCredential(label=label, prefix=raw[:16], key_hash=digest, tier=tier)
            db.session.add(item); db.session.commit(); audit("API credential issued", label)
            shown_key = raw
            flash("Copy this key now. It will not be shown again.", "success")
    return render_template("api_keys.html", items=ApiCredential.query.order_by(ApiCredential.created_at.desc()).all(), shown_key=shown_key)

@app.route("/api-keys/<int:key_id>/toggle", methods=["POST"])
@admin_required
def toggle_key(key_id):
    item = db.get_or_404(ApiCredential, key_id); item.active = not item.active
    db.session.commit(); audit("API credential status changed", f"{item.prefix}: {item.active}")
    return redirect(url_for("api_keys"))

@app.route("/team", methods=["GET","POST"])
@admin_required
def team():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        role = request.form.get("role","staff")
        if len(username) < 3 or len(password) < 12 or role not in ("admin","staff"):
            flash("Username must be 3+ characters, password 12+ characters, and role valid.", "error")
        elif User.query.filter_by(username=username).first():
            flash("That username already exists.", "error")
        else:
            u = User(username=username, role=role); u.set_password(password)
            db.session.add(u); db.session.commit(); audit("Team member created", f"{username} ({role})")
            flash("Team member created.", "success"); return redirect(url_for("team"))
    return render_template("team.html", users=User.query.order_by(User.created_at.desc()).all())

@app.route("/team/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id):
    u = db.get_or_404(User, user_id)
    if u.id == current_user.id:
        flash("You cannot deactivate your own account.", "error")
    else:
        u.active = not u.active; db.session.commit(); audit("Team access changed", u.username)
    return redirect(url_for("team"))

@app.route("/audit")
@admin_required
def audit_page():
    return render_template("audit.html", items=AuditLog.query.order_by(AuditLog.created_at.desc()).limit(300).all())

@app.route("/export.csv")
@login_required
def export_csv():
    output = io.StringIO(); writer = csv.writer(output)
    writer.writerow(["Order ID","Division","Subsidiary","Customer","Email","Amount KES","Recorded cost KES","Payment status","Created UTC"])
    for o in Order.query.order_by(Order.created_at.desc()).all():
        writer.writerow([o.id,o.pillar,o.subsidiary,o.customer,o.email,o.amount_kes,o.expense_kes,o.payment_status,o.created_at.isoformat()])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = "attachment; filename=maina-empire-orders.csv"
    return response

@app.route("/invoices", methods=["GET","POST"])
@admin_required
def invoices():
    if request.method == "POST":
        try:
            name=request.form.get("customer_name","").strip()
            email=request.form.get("customer_email","").strip()
            desc=request.form.get("description","").strip()
            amount=money(request.form.get("amount_kes"))
            if not name or not desc or amount <= 0: raise ValueError("Enter customer, description and an amount greater than zero.")
            due=None
            if request.form.get("due_date"):
                due=date.fromisoformat(request.form["due_date"])
            item=Invoice(customer_name=name,customer_email=email,description=desc,amount_kes=amount,due_date=due,status="ISSUED")
            db.session.add(item); db.session.commit()
            send_notification(email,"Maina Empire invoice #"+str(item.id),"Invoice amount: KES "+str(amount)+". Description: "+desc+". Please request verified payment instructions from our team.")
            audit("Invoice issued", "Invoice #"+str(item.id))
            flash("Invoice issued. Payment instructions must be shared securely by your team.", "success")
            return redirect(url_for("invoices"))
        except ValueError as exc: flash(str(exc),"error")
    return render_template("invoices.html", items=Invoice.query.order_by(Invoice.created_at.desc()).all())

@app.route("/invoices/<int:invoice_id>/payments", methods=["POST"])
@admin_required
def record_payment(invoice_id):
    item=db.get_or_404(Invoice,invoice_id)
    try:
        amount=money(request.form.get("amount_kes"))
        method=request.form.get("method","MANUAL")
        if amount <= 0 or method not in ("MPESA","BANK","CASH","MANUAL"): raise ValueError("Enter a positive amount and valid payment method.")
        payment=PaymentRecord(invoice_id=item.id,amount_kes=amount,method=method,reference=request.form.get("reference","").strip(),status="PENDING")
        db.session.add(payment); db.session.commit()
        audit("Payment recorded pending verification","Invoice #"+str(item.id)+" payment #"+str(payment.id))
        flash("Payment recorded as pending. An administrator must confirm funds independently.", "success")
    except ValueError as exc: flash(str(exc),"error")
    return redirect(url_for("invoices"))

@app.route("/payments/<int:payment_id>/verify", methods=["POST"])
@admin_required
def verify_payment_record(payment_id):
    payment=db.get_or_404(PaymentRecord,payment_id)
    if payment.status != "PENDING":
        flash("Only pending payment records can be verified.","error")
    else:
        payment.status="VERIFIED"
        paid=sum((p.amount_kes for p in payment.invoice.payments if p.status=="VERIFIED"),Decimal("0"))
        if paid >= payment.invoice.amount_kes: payment.invoice.status="PAID"
        else: payment.invoice.status="PARTIALLY_PAID"
        db.session.commit()
        audit("Invoice payment verified", "Payment #"+str(payment.id))
        flash("Payment verified and invoice balance updated.","success")
    return redirect(url_for("invoices"))

@app.route("/shipments", methods=["GET","POST"])
@login_required
def shipments():
    if request.method=="POST":
        name=request.form.get("customer_name","").strip()
        origin=request.form.get("origin","").strip()
        destination=request.form.get("destination","").strip()
        if not name or not origin or not destination:
            flash("Customer, origin and destination are required.","error")
        else:
            ref="VG-"+secrets.token_hex(4).upper()
            item=Shipment(reference=ref,customer_name=name,customer_email=request.form.get("customer_email","").strip(),origin=origin,destination=destination,cargo_description=request.form.get("cargo_description","").strip(),cargo_tonnes=money(request.form.get("cargo_tonnes") or "0"))
            db.session.add(item);db.session.commit();audit("Shipment created",ref)
            flash("Shipment created. Tracking reference: "+ref,"success")
            return redirect(url_for("shipments"))
    items=Shipment.query.order_by(Shipment.created_at.desc()).limit(300).all()
    return render_template("shipments.html",items=items)

@app.route("/shipments/<int:shipment_id>/update", methods=["POST"])
@admin_required
def update_shipment(shipment_id):
    item=db.get_or_404(Shipment,shipment_id)
    status=request.form.get("status","")
    if status not in ("BOOKED","PICKED_UP","IN_TRANSIT","AT_DESTINATION","DELIVERED","ON_HOLD","CANCELLED"):
        flash("Invalid shipment status.","error")
    else:
        item.status=status
        item.tracking_note=request.form.get("tracking_note","").strip()[:500]
        item.updated_at=utcnow()
        db.session.commit()
        send_notification(item.customer_email,"Vanguard shipment "+item.reference+" update","Status: "+status+". "+item.tracking_note)
        audit("Shipment tracking updated",item.reference+" "+status)
        flash("Shipment tracking updated.","success")
    return redirect(url_for("shipments"))

@app.route("/track")
def public_track():
    ref=request.args.get("reference","").strip().upper()
    item=Shipment.query.filter_by(reference=ref).first() if ref else None
    return render_template("track.html",item=item,reference=ref)

@app.route("/ai-plans", methods=["GET","POST"])
@admin_required
def ai_plans():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        try:
            price=money(request.form.get("annual_price_kes"))
            units=int(request.form.get("included_units") or 0)
            if not name or units<0: raise ValueError("Enter a plan name and non-negative annual units.")
            if AiPlan.query.filter_by(name=name).first(): raise ValueError("That plan name already exists.")
            db.session.add(AiPlan(name=name,annual_price_kes=price,included_units=units))
            db.session.commit();audit("AI plan created",name)
            flash("AI plan created. No customer is charged automatically.","success")
            return redirect(url_for("ai_plans"))
        except ValueError as exc: flash(str(exc),"error")
    return render_template("ai_plans.html",plans=AiPlan.query.order_by(AiPlan.name).all(),subs=AiSubscription.query.order_by(AiSubscription.id.desc()).limit(200).all())

@app.route("/ai-plans/<int:plan_id>/subscribe", methods=["POST"])
def subscribe_ai(plan_id):
    account=current_customer()
    if not account or not account.active: return redirect(url_for("portal_login"))
    plan=db.get_or_404(AiPlan,plan_id)
    if not plan.active:
        flash("This plan is not currently available.","error")
    elif AiSubscription.query.filter_by(customer_id=account.id,plan_id=plan.id,status="ACTIVE").first():
        flash("You already have an active subscription to this plan.","error")
    else:
        sub=AiSubscription(customer_id=account.id,plan_id=plan.id,status="PENDING")
        db.session.add(sub);db.session.commit()
        send_notification(os.environ.get("ADMIN_NOTIFICATION_EMAIL",""),"New Maina-AI subscription request","Customer "+account.email+" requested plan "+plan.name+".")
        flash("Subscription request submitted. Our team will contact you with an annual invoice.","success")
    return redirect(url_for("ai_plans_public"))

@app.route("/ai", methods=["GET"])
def ai_plans_public():
    return render_template("ai_public.html",plans=AiPlan.query.filter_by(active=True).order_by(AiPlan.annual_price_kes).all())

@app.route("/ai-usage")
@admin_required
def ai_usage():
    rows=db.session.query(ApiCredential,db.func.count(ApiUsage.id)).outerjoin(ApiUsage,ApiUsage.credential_id==ApiCredential.id).group_by(ApiCredential.id).all()
    return render_template("ai_usage.html",rows=rows)

@app.route("/health")
def health(): return jsonify({"status":"ok","service":"Maina Empire Unified Control Center"})

@app.route("/api/v1/usage", methods=["GET"])
def api_usage():
    auth = request.headers.get("Authorization","")
    raw = auth[7:] if auth.startswith("Bearer ") else ""
    if not raw: return jsonify({"error":"Bearer token required"}), 401
    digest = hashlib.sha256(raw.encode()).hexdigest()
    credential = ApiCredential.query.filter_by(key_hash=digest, active=True).first()
    if not credential: return jsonify({"error":"Invalid or inactive API key"}), 401
    credential.last_used_at = utcnow()
    db.session.add(ApiUsage(credential_id=credential.id, endpoint="/api/v1/usage", units=1))
    db.session.commit()
    return jsonify({"status":"authenticated","tier":credential.tier,"label":credential.label,"recorded_units":1})

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
