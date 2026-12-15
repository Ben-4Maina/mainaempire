
import os, secrets, hashlib, hmac, csv, io, base64, json, re, threading
import urllib.request, urllib.error
from zoneinfo import ZoneInfo
from datetime import datetime, date, timedelta, timezone
from functools import wraps
from urllib.parse import urlsplit
from decimal import Decimal, InvalidOperation
from flask import Flask, request, redirect, url_for, render_template, flash, session, jsonify, make_response, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect, generate_csrf
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy import inspect, text, func, create_engine, MetaData, Table, Column, Integer, String, Text, DateTime, JSON, select, insert, delete
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

app = Flask(__name__)
_secret_key = os.environ.get("SECRET_KEY", "").strip()
if os.environ.get("RENDER", "").lower() == "true" and not _secret_key:
    raise RuntimeError("SECRET_KEY must be configured in the production environment.")
app.config["SECRET_KEY"] = _secret_key or "local-development-only-change-before-deploy"
database_url = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(os.path.dirname(__file__), "empire_ledger.db"))
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
research_database_url = os.environ.get("VANMAN_RESEARCH_DATABASE_URL", "").strip()
if research_database_url.startswith("postgres://"):
    research_database_url = research_database_url.replace("postgres://", "postgresql://", 1)
app.config["VANMAN_RESEARCH_DATABASE_URL"] = research_database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Secure cookies are the default; on Render they are always HTTPS-only.
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("COOKIE_SECURE", "1") == "1"
    or os.environ.get("RENDER", "").lower() == "true"
)
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
# Refresh permanent customer sessions while active; the 30-day lifetime still applies.
app.config["SESSION_REFRESH_EACH_REQUEST"] = True

db = SQLAlchemy(app)

# The research vault has its own engine and database URL. It never falls back
# to the customer/operations database when the separate URL is absent.
_research_engine = None
_research_engine_url = None
research_metadata = MetaData()
research_records = Table(
    "vanman_research_records", research_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("record_type", String(40), nullable=False, index=True),
    Column("division", String(100), nullable=False, index=True),
    Column("title", String(240), nullable=False),
    Column("content", Text, nullable=False),
    Column("source", String(500), nullable=False, default=""),
    Column("tags", JSON, nullable=False, default=list),
    Column("created_by", String(80), nullable=False),
    Column("created_at", DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)),
)

def _get_research_engine():
    """Return a separate research engine, or None when not configured."""
    global _research_engine, _research_engine_url
    uri = app.config.get("VANMAN_RESEARCH_DATABASE_URL", "").strip()
    if not uri:
        return None
    if uri != _research_engine_url:
        if _research_engine is not None:
            _research_engine.dispose()
        _research_engine = create_engine(uri, pool_pre_ping=True, future=True)
        _research_engine_url = uri
    return _research_engine

def initialise_research_store():
    """Create only the research table in the explicitly configured research DB."""
    try:
        engine = _get_research_engine()
        if engine is not None:
            research_metadata.create_all(engine, checkfirst=True)
        return engine is not None
    except Exception:
        # A research database outage must not prevent the core customer portal
        # and operations application from starting.
        app.logger.exception("Research database initialisation failed")
        return False

csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the control center."
limiter = Limiter(get_remote_address, app=app, default_limits=[], storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"))


@app.after_request
def add_security_headers(response):
    """Apply baseline browser security headers to every response."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if os.environ.get("RENDER", "").lower() == "true":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if current_user.is_authenticated or session.get("customer_account_id"):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Pragma"] = "no-cache"
    return response

def utcnow():
    # Keep naive UTC values for existing database columns without deprecated utcnow().
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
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

class SalesProspect(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    division = db.Column(db.String(100), nullable=False, index=True)
    organization = db.Column(db.String(180), nullable=False)
    contact_name = db.Column(db.String(160), default="")
    email = db.Column(db.String(180), default="", index=True)
    website = db.Column(db.String(500), default="")
    location = db.Column(db.String(160), default="")
    source_url = db.Column(db.String(500), nullable=False)
    research_notes = db.Column(db.Text, default="")
    consent_status = db.Column(db.String(20), nullable=False, default="UNKNOWN")
    consent_evidence = db.Column(db.String(500), default="")
    consent_recorded_at = db.Column(db.DateTime)
    sales_stage = db.Column(db.String(30), nullable=False, default="NEW", index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

class SalesEmailDraft(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    prospect_id = db.Column(db.Integer, db.ForeignKey("sales_prospect.id"), nullable=False, index=True)
    subject = db.Column(db.String(240), nullable=False)
    body = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="DRAFT")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    prospect = db.relationship("SalesProspect", backref=db.backref("email_drafts", lazy=True))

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

def _configured_admin_password():
    """Read the owner-managed admin secret; never store it in source control."""
    password = os.environ.get("VANMAN_ADMIN_PASSWORD", "")
    if not password:
        return None
    categories = sum(bool(re.search(pattern, password)) for pattern in (
        r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"
    ))
    if len(password) < 16 or categories < 3:
        raise RuntimeError(
            "VANMAN_ADMIN_PASSWORD must be at least 16 characters and use at least "
            "three of lowercase, uppercase, numbers and symbols."
        )
    configured_username = os.environ.get("VANMAN_ADMIN_USERNAME", "Maina").strip()
    if configured_username != "Maina":
        raise RuntimeError("VANMAN_ADMIN_USERNAME must be exactly Maina.")
    return password


def _sync_configured_admin():
    """Make Maina the sole active administrator when owner credentials are configured."""
    password = _configured_admin_password()
    if not password:
        return False
    admin = User.query.filter(func.lower(User.username) == "maina").first()
    if admin is None:
        admin = User.query.filter_by(role="admin").order_by(User.id.asc()).first()
        if admin is not None:
            admin.username = "Maina"
        else:
            admin = User(username="Maina", role="admin", active=True)
            db.session.add(admin)
            db.session.flush()
    admin.username = "Maina"
    admin.role = "admin"
    admin.active = True
    if not admin.check_password(password):
        admin.set_password(password)
    for other in User.query.filter(User.role == "admin", User.id != admin.id).all():
        other.role = "staff"
    db.session.commit()
    return True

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
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
    # Revoke previously issued sessions immediately when an account is deactivated.
    return user if user and user.active else None

@app.context_processor
def inject_globals():
    owner_name = os.environ.get("OWNER_USERNAME", "").strip().casefold()
    is_owner = bool(owner_name and current_user.is_authenticated and current_user.username.casefold() == owner_name and current_user.role == "admin")
    public_contact_email = os.environ.get("PUBLIC_CONTACT_EMAIL", "vanmanltd052@gmail.com").strip() or "vanmanltd052@gmail.com"
    return {"csrf_token": generate_csrf, "now": utcnow, "is_owner": is_owner,
            "public_contact_email": public_contact_email}

@app.route("/setup", methods=["GET", "POST"])
def setup():
    if User.query.first():
        return redirect(url_for("login"))
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        confirm = request.form.get("confirm","")
        configured_password = _configured_admin_password()
        if configured_password:
            if password != configured_password:
                flash("Use the administrator password configured by the owner.", "error")
            elif password != confirm:
                flash("Passwords do not match.", "error")
            else:
                user = User(username="Maina", role="admin")
                user.set_password(password)
                db.session.add(user); db.session.commit()
                _sync_configured_admin()
                user = User.query.filter_by(username="Maina").one()
                login_user(user)
                audit("Initial administrator created", "Maina")
                return redirect(url_for("dashboard"))
        elif len(username) < 3 or len(password) < 12:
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

@app.route("/admin", methods=["GET", "POST"])
@app.route("/login", methods=["GET","POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username","").strip()).first()
        configured_password = _configured_admin_password()
        admin_identity_ok = (
            not configured_password or not user or user.role != "admin" or user.username == "Maina"
        )
        if user and user.active and admin_identity_ok and user.check_password(request.form.get("password","")):
            login_user(user); session.permanent = False
            audit("Signed in", user.username)
            next_url = request.args.get("next", "")
            next_parts = urlsplit(next_url)
            if next_url.startswith("/") and not next_url.startswith("//") and not next_parts.netloc and not next_parts.scheme:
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
    """Send signed-in users to their workspace; show the public landing page to visitors."""
    if current_customer():
        return redirect(url_for("customer_portal"))
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")



# Vanman SaaS product suite: separate product discovery and access requests.
VANMAN_SAAS_PRODUCTS = {
 "vanman-crm":{"name":"Vanman CRM","tagline":"Know every customer. Move every opportunity forward.","summary":"Organise leads, customer records, follow-ups, sales stages and team activity.","features":["Customer and company records","Lead and sales pipeline","Follow-up tasks and appointments","Workspace-scoped activity"],"status":"Focused launch product","scope":"CRM records, lead management and follow-ups; activation depends on tested workspace access."},
 "workflowgenius":{"name":"WorkflowGenius","tagline":"Make repeatable work easier to manage.","summary":"Document workflows, assign owners, record runs and capture human approvals.","features":["Workflow templates","Manual-review run records","Approval and reviewer tracking","Workflow ownership"],"status":"Early access","scope":"Workflow documentation and manual run tracking. Automated execution and external integrations are not yet generally available."},
 "commercepilot":{"name":"CommercePilot","tagline":"Keep products, stock and orders under control.","summary":"Manage product records, inventory movements and internal order workflows.","features":["Product and SKU records","Stock-in and stock-out ledger","Stock-aware order reservation","Order cancellation and stock restoration"],"status":"Focused launch product","scope":"Internal inventory and order workflows. External storefront, POS, courier and payment integrations require separate verification."},
 "supportbot":{"name":"SupportBot","tagline":"Give every customer request a clear next step.","summary":"Organise support tickets, approved knowledge references and human handoffs.","features":["Support ticket categories and priorities","Knowledge source and review tracking","Human handoff requests","Workspace-scoped support records"],"status":"Early access","scope":"Support records and knowledge review. Public AI answers and autonomous responses are not enabled pending grounding and safety checks."},
 "profitpilot":{"name":"ProfitPilot","tagline":"See the numbers behind your business decisions.","summary":"Track income, expenses and documented forecasts with source references.","features":["Income and expense records","Receipt and invoice references","Cash-flow notes","Assumption-based forecasts"],"status":"Early access","scope":"Management tracking only; not accounting, tax, audit or regulated financial advice. Verify entries against source records."}
}

@app.route("/products")
def saas_products():
    return render_template("product_suite.html", products=VANMAN_SAAS_PRODUCTS, customer=current_customer())

@app.route("/products/<slug>", methods=["GET", "POST"])
def saas_product_detail(slug):
    product = VANMAN_SAAS_PRODUCTS.get(slug)
    if product is None:
        abort(404)
    account = current_customer()
    if request.method == "POST":
        if not account:
            flash("Sign in or create a customer account to request product access.", "info")
            return redirect(url_for("portal_login"))
        plan = request.form.get("plan", "Individual product").strip()[:80]
        company = request.form.get("company", "").strip()[:160]
        needs = request.form.get("needs", "").strip()[:1500]
        if len(needs) < 10:
            flash("Please describe what you want to use this product for (at least 10 characters).", "error")
        else:
            item = ServiceRequest(customer_id=account.id, division="Vanman Products",
                service=product["name"] + " — " + plan,
                description="Product access enquiry\nOrganisation: " + (company or account.organization or "Not provided") + "\nRequested scope: " + product["scope"] + "\nCustomer requirements: " + needs,
                budget_kes=0)
            item.reference_code = "VM-" + utcnow().strftime("%y%m%d") + "-" + secrets.token_hex(3).upper()
            db.session.add(item)
            db.session.flush()
            db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="SYSTEM", visibility="CUSTOMER",
                message="Your " + product["name"] + " access enquiry was received. This is not a paid subscription or activation. Vanman will confirm availability, scope, price and onboarding before access is enabled.",
                new_status="RECEIVED"))
            db.session.commit()
            flash("Your product enquiry has been submitted. Track it in your customer workspace.", "success")
            return redirect(url_for("customer_product_hub"))
    return render_template("product_detail.html", product=product, slug=slug, customer=account)

@app.route("/portal/products")
def customer_product_hub():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    product_requests = ServiceRequest.query.filter_by(customer_id=account.id, division="Vanman Products").order_by(ServiceRequest.created_at.desc()).all()
    return render_template("customer_product_hub.html", products=VANMAN_SAAS_PRODUCTS, requests=product_requests, customer=account)

@app.route("/trust")
def trust_transparency():
    """Public trust, service-scope and customer-support information."""
    return render_template(
        "trust.html",
        public_email=os.environ.get("PUBLIC_CONTACT_EMAIL", "vanmanltd052@gmail.com").strip() or "vanmanltd052@gmail.com",
        public_phone=os.environ.get("PUBLIC_CONTACT_PHONE", "").strip(),
        public_location=os.environ.get("PUBLIC_BUSINESS_LOCATION", "").strip(),
    )

@app.route("/privacy")
def privacy_notice():
    """Public summary of customer information handling and privacy rights."""
    return render_template("privacy.html")


@app.route("/healthz")
def healthz():
    """Lightweight process health check for uptime monitoring."""
    return jsonify({"status": "ok"}), 200


@app.route("/readyz")
def readyz():
    """Readiness check confirms the application can reach its database."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ready", "database": "available"}), 200
    except Exception:
        db.session.rollback()
        app.logger.warning("Readiness check failed: database unavailable")
        return jsonify({"status": "not_ready", "database": "unavailable"}), 503


@app.route("/robots.txt")
def robots_txt():
    """Keep private account and administration routes out of search indexes."""
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /dashboard\n"
        "Disallow: /owner\n"
        "Disallow: /admin\n"
        "Disallow: /portal\n"
        "Disallow: /login\n"
        "Disallow: /setup\n"
        "Disallow: /api-keys\n"
        "Sitemap: " + url_for("sitemap_xml", _external=True) + "\n"
    )
    return app.response_class(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    """Publish only public pages in the search-engine sitemap."""
    pages = [url_for("public_home", _external=True), url_for("privacy_notice", _external=True)]
    entries = "".join("<url><loc>" + url + "</loc></url>" for url in pages)
    xml = '<?xml version="1.0" encoding="UTF-8"?>' + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + "</urlset>"
    return app.response_class(xml, mimetype="application/xml")


@app.route("/research", methods=["GET", "POST"])
@admin_required
def research_vault():
    try:
        engine = _get_research_engine()
    except Exception:
        app.logger.exception("Research database connection configuration is invalid")
        engine = None
    if engine is None:
        return render_template("research_vault.html", configured=False, records=[], query="", record_types=[], divisions=[])
    if request.method == "POST":
        record_type = request.form.get("record_type", "AI_RESEARCH").strip().upper()
        division = request.form.get("division", "GROUP").strip()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        source = request.form.get("source", "").strip()
        raw_tags = request.form.get("tags", "")
        tags = [tag.strip()[:40] for tag in raw_tags.split(",") if tag.strip()][:20]
        allowed_types = {"AI_RESEARCH", "REPORT", "PROMPT", "ANALYSIS", "DOCUMENT", "BUSINESS_INTELLIGENCE", "MEETING_NOTE", "OTHER"}
        allowed_divisions = {"GROUP", "Maina-AI", "Marketing", "Vanguard Logistics", "Subsidiary Portfolio", "Finance", "Operations", "Legal"}
        if record_type not in allowed_types or division not in allowed_divisions:
            flash("Choose a valid record type and division.", "error")
        elif not title or len(title) > 240 or not content or len(content) > 200000 or len(source) > 500:
            flash("Enter a title and content. Content must be 200,000 characters or fewer.", "error")
        else:
            try:
                with engine.begin() as connection:
                    result = connection.execute(insert(research_records).values(
                        record_type=record_type, division=division, title=title,
                        content=content, source=source, tags=tags,
                        created_by=current_user.username, created_at=utcnow(),
                    ))
                audit("Research vault record created", "type=" + record_type + "; division=" + division)
                flash("Research record saved to the separate research database.", "success")
                return redirect(url_for("research_vault"))
            except Exception:
                app.logger.exception("Research vault write failed")
                flash("The research database could not save this record. No customer database fallback was used.", "error")
    query = request.args.get("q", "").strip()[:120]
    statement = select(research_records).order_by(research_records.c.created_at.desc()).limit(100)
    if query:
        pattern = "%" + query.replace("%", "\\%").replace("_", "\\_") + "%"
        statement = select(research_records).where(
            research_records.c.title.ilike(pattern) | research_records.c.content.ilike(pattern)
        ).order_by(research_records.c.created_at.desc()).limit(100)
    try:
        with engine.connect() as connection:
            records = [dict(row._mapping) for row in connection.execute(statement).fetchall()]
        return render_template("research_vault.html", configured=True, records=records, query=query,
            record_types=["AI_RESEARCH", "REPORT", "PROMPT", "ANALYSIS", "DOCUMENT", "BUSINESS_INTELLIGENCE", "MEETING_NOTE", "OTHER"],
            divisions=["GROUP", "Maina-AI", "Marketing", "Vanguard Logistics", "Subsidiary Portfolio", "Finance", "Operations", "Legal"])
    except Exception:
        app.logger.exception("Research vault read failed")
        flash("The research database is unavailable. Existing customer and operations data remain separate.", "error")
        return render_template("research_vault.html", configured=True, records=[], query=query,
            record_types=["AI_RESEARCH", "REPORT", "PROMPT", "ANALYSIS", "DOCUMENT", "BUSINESS_INTELLIGENCE", "MEETING_NOTE", "OTHER"],
            divisions=["GROUP", "Maina-AI", "Marketing", "Vanguard Logistics", "Subsidiary Portfolio", "Finance", "Operations", "Legal"])

@app.route("/research/<int:record_id>", methods=["POST"])
@admin_required
def delete_research_record(record_id):
    engine = _get_research_engine()
    if engine is None:
        abort(503)
    try:
        with engine.begin() as connection:
            connection.execute(delete(research_records).where(research_records.c.id == record_id))
        audit("Research vault record deleted", "record_id=" + str(record_id))
        flash("Research record deleted.", "success")
    except Exception:
        app.logger.exception("Research vault delete failed")
        flash("Could not delete the research record.", "error")
    return redirect(url_for("research_vault"))

@app.route("/dashboard")
@login_required
def dashboard():
    s = summary()
    recent = Order.query.order_by(Order.created_at.desc()).limit(7).all()
    return render_template("dashboard.html", s=s, recent=recent)

@app.route("/orders", methods=["GET","POST"])
@admin_required
def orders():
    if request.method == "POST":
        try:
            amount = money(request.form.get("amount"))
            expense = money(request.form.get("expense") or "0")
            # Orders must never become paid based on a browser-submitted form value.
            # Only the separate administrator verification action may mark receipt.
            pillar = request.form.get("pillar","").strip()
            tonnes = money(request.form.get("cargo_tonnes") or "0")
            routing = request.form.get("routing_tier","").strip()
            delivery_ref = ""
            if pillar == "Vanguard-Logistics":
                delivery_ref = "VG-" + secrets.token_hex(4).upper()
                routing = "PRIORITY-EXPRESS" if (amount >= Decimal("1000000") or tonnes >= Decimal("80")) else "STANDARD-CORRIDOR"
            item = Order(pillar=pillar, subsidiary=request.form.get("subsidiary","").strip(),
                customer=request.form.get("customer","").strip(), email=request.form.get("email","").strip(),
                amount_kes=amount, expense_kes=expense, payment_status="PENDING",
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
@admin_required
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
@admin_required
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
@admin_required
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
@admin_required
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
@admin_required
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
@admin_required
def export_csv():
    output = io.StringIO(); writer = csv.writer(output)
    writer.writerow(["Order ID","Division","Subsidiary","Customer","Email","Amount KES","Recorded cost KES","Payment status","Created UTC"])
    for o in Order.query.order_by(Order.created_at.desc()).all():
        writer.writerow([o.id,o.pillar,o.subsidiary,o.customer,o.email,o.amount_kes,o.expense_kes,o.payment_status,o.created_at.isoformat()])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = "attachment; filename=maina-empire-orders.csv"
    return response

@app.route("/health")
def health(): return jsonify({"status":"ok","service":"Vanman Unified Control Center"})

@app.route("/api/v1/usage", methods=["GET"])
def api_usage():
    auth = request.headers.get("Authorization","")
    raw = auth[7:] if auth.startswith("Bearer ") else ""
    if not raw: return jsonify({"error":"Bearer token required"}), 401
    digest = hashlib.sha256(raw.encode()).hexdigest()
    credential = ApiCredential.query.filter_by(key_hash=digest, active=True).first()
    if not credential: return jsonify({"error":"Invalid or inactive API key"}), 401
    credential.last_used_at = utcnow(); db.session.commit()
    return jsonify({"status":"authenticated","tier":credential.tier,"label":credential.label})



# Customer portal: separate customer accounts and customer-owned service requests.
class CustomerAccount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(50), default="")
    organization = db.Column(db.String(160), default="")
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class ServiceRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    division = db.Column(db.String(100), nullable=False)
    service = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    budget_kes = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    status = db.Column(db.String(30), nullable=False, default="RECEIVED")
    reference_code = db.Column(db.String(40), unique=True, index=True)
    urgency = db.Column(db.String(20), nullable=False, default="NORMAL")
    assigned_staff = db.Column(db.String(120), default="")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    customer = db.relationship("CustomerAccount", backref=db.backref("service_requests", lazy=True))


class ServiceRequestEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("service_request.id"), nullable=False, index=True)
    actor_type = db.Column(db.String(20), nullable=False, default="SYSTEM")
    actor_id = db.Column(db.Integer)
    visibility = db.Column(db.String(20), nullable=False, default="CUSTOMER")
    message = db.Column(db.Text, nullable=False)
    old_status = db.Column(db.String(30), default="")
    new_status = db.Column(db.String(30), default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    service_request = db.relationship("ServiceRequest", backref=db.backref("events", lazy=True, cascade="all, delete-orphan"))

class CustomerNotification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    request_id = db.Column(db.Integer, db.ForeignKey("service_request.id"), index=True)
    event_key = db.Column(db.String(180), unique=True, nullable=False)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    customer = db.relationship("CustomerAccount", backref=db.backref("notifications", lazy=True, cascade="all, delete-orphan"))

class CustomerChatMessage(db.Model):
    """Private, persistent customer/admin chat message."""
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer_account.id"), nullable=False, index=True)
    sender_type = db.Column(db.String(12), nullable=False, index=True)
    sender_id = db.Column(db.Integer)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    customer = db.relationship("CustomerAccount", backref=db.backref("chat_messages", lazy=True, cascade="all, delete-orphan"))

class ServiceQuote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey('service_request.id'), nullable=False, unique=True, index=True)
    amount_kes = db.Column(db.Numeric(14, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='UNPAID')
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    service_request = db.relationship('ServiceRequest', backref=db.backref('quote', uselist=False))

class ServiceDelivery(db.Model):
    """Auditable delivery queue record; external work is never performed implicitly."""
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("service_request.id"), nullable=False, unique=True, index=True)
    division = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="QUEUED", index=True)
    workflow_summary = db.Column(db.Text, nullable=False, default="")
    delivery_notes = db.Column(db.Text, nullable=False, default="")
    started_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime)
    service_request = db.relationship("ServiceRequest", backref=db.backref("delivery", uselist=False))


class AutomaticDeliveryJob(db.Model):
    """Durable, idempotent job consumed by the separate Render background worker."""
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("service_request.id"), nullable=False, unique=True, index=True)
    status = db.Column(db.String(24), nullable=False, default="QUEUED", index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=3)
    output_text = db.Column(db.Text, nullable=False, default="")
    error_code = db.Column(db.String(80), nullable=False, default="")
    error_message = db.Column(db.String(500), nullable=False, default="")
    next_attempt_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    service_request = db.relationship("ServiceRequest", backref=db.backref("automatic_job", uselist=False))


class MpesaPaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quote_id = db.Column(db.Integer, db.ForeignKey('service_quote.id'), nullable=False, index=True)
    phone_number = db.Column(db.String(12), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='INITIATING')
    merchant_request_id = db.Column(db.String(100))
    checkout_request_id = db.Column(db.String(100), unique=True, index=True)
    receipt_number = db.Column(db.String(40), unique=True, index=True)
    result_code = db.Column(db.String(20))
    result_description = db.Column(db.String(240), default='')
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    quote = db.relationship('ServiceQuote', backref=db.backref('payment_attempts', lazy=True))

class ManualMpesaSubmission(db.Model):
    """Customer-submitted Send Money receipt awaiting independent admin verification."""
    id = db.Column(db.Integer, primary_key=True)
    quote_id = db.Column(db.Integer, db.ForeignKey('service_quote.id'), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer_account.id'), nullable=False, index=True)
    sender_phone = db.Column(db.String(12), nullable=False)
    receipt_number = db.Column(db.String(40), nullable=False, unique=True, index=True)
    amount_kes = db.Column(db.Numeric(14, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='PENDING', index=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    review_note = db.Column(db.String(240), nullable=False, default='')
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    reviewed_at = db.Column(db.DateTime)
    quote = db.relationship('ServiceQuote', backref=db.backref('manual_mpesa_submissions', lazy=True))
    customer = db.relationship('CustomerAccount')

def _customer_token_serializer():
    return URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="maina-empire-customer-account-v1")


def _send_customer_account_email(recipient, subject, body):
    """Send transactional customer mail through the already-authorised admin Gmail connection."""
    from sales_suite import GmailConnection
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from googleapiclient.discovery import build
    from cryptography.fernet import Fernet
    raw_key = os.environ.get("GMAIL_TOKEN_ENCRYPTION_KEY", "")
    if not raw_key:
        raise RuntimeError("Customer email delivery requires GMAIL_TOKEN_ENCRYPTION_KEY.")
    connection = GmailConnection.query.order_by(GmailConnection.updated_at.desc()).first()
    if not connection:
        raise RuntimeError("Connect an administrator Gmail account before sending customer account emails.")
    token_data = Fernet(raw_key.encode()).decrypt(connection.encrypted_token.encode()).decode()
    credentials = Credentials.from_authorized_user_info(json.loads(token_data), scopes=[
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.send",
    ])
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(GoogleAuthRequest())
        connection.encrypted_token = Fernet(raw_key.encode()).encrypt(credentials.to_json().encode()).decode()
        connection.updated_at = utcnow()
        db.session.commit()
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    from email.mime.text import MIMEText
    message = MIMEText(body, "plain", "utf-8")
    message["to"] = recipient
    message["subject"] = subject
    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode()
    service.users().messages().send(userId="me", body={"raw": encoded}).execute()


def _customer_account_email_link(endpoint, account, token):
    return url_for(endpoint, token=token, _external=True)


def current_customer():
    customer_id = session.get("customer_account_id")
    if not customer_id:
        return None
    account = db.session.get(CustomerAccount, customer_id)
    if not account or not account.active:
        session.pop("customer_account_id", None)
        return None
    return account


@app.route("/portal/register", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def portal_register():
    if current_customer():
        return redirect(url_for("customer_portal"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if len(name) < 2 or "@" not in email:
            flash("Enter your name and a valid email address.", "error")
        elif len(password) < 12:
            flash("Use a password with at least 12 characters.", "error")
        elif password != confirm:
            flash("The passwords do not match.", "error")
        elif CustomerAccount.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please sign in.", "error")
        else:
            account = CustomerAccount(name=name, email=email,
                phone=request.form.get("phone", "").strip(),
                organization=request.form.get("organization", "").strip())
            account.set_password(password)
            db.session.add(account)
            db.session.commit()
            flash("Your account was created. You can now sign in with your email and password.", "success")
            return redirect(url_for("portal_login"))
    return render_template("portal_register.html")


@app.route("/portal/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def portal_forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        account = CustomerAccount.query.filter_by(email=email, active=True).first()
        if account:
            token = _customer_token_serializer().dumps({
                "purpose": "password-reset", "account_id": account.id,
                "email": account.email, "password_hash": account.password_hash
            })
            reset_url = _customer_account_email_link("portal_reset_password", account, token)
            try:
                _send_customer_account_email(account.email, "Reset your Vanman password",
                    "Use this link to reset your password (valid for 1 hour). If you did not request this, ignore this email:\n\n" + reset_url)
            except Exception:
                app.logger.exception("Customer password reset email delivery failed")
        flash("If an active account exists for that address, a password-reset email has been sent.", "success")
        return redirect(url_for("portal_login"))
    return render_template("portal_forgot_password.html")


@app.route("/portal/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def portal_reset_password(token):
    try:
        payload = _customer_token_serializer().loads(token, max_age=3600)
        if payload.get("purpose") != "password-reset":
            raise BadSignature("Wrong token purpose")
        account = db.session.get(CustomerAccount, int(payload.get("account_id", 0)))
        if (not account or not account.active or
                account.email.casefold() != str(payload.get("email", "")).casefold() or
                not secrets.compare_digest(account.password_hash, str(payload.get("password_hash", "")))):
            raise BadSignature("Reset token is no longer valid")
    except SignatureExpired:
        flash("That password-reset link has expired. Request another one.", "error")
        return redirect(url_for("portal_forgot_password"))
    except (BadSignature, ValueError, TypeError):
        flash("That password-reset link is invalid or has already been used.", "error")
        return redirect(url_for("portal_forgot_password"))
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if len(password) < 12:
            flash("Use a password with at least 12 characters.", "error")
        elif password != confirm:
            flash("The passwords do not match.", "error")
        else:
            account.set_password(password)
            db.session.commit()
            flash("Your password has been reset. Please sign in.", "success")
            return redirect(url_for("portal_login"))
    return render_template("portal_reset_password.html")


@app.route("/portal/change-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def customer_change_password():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm = request.form.get("confirm", "")
        if not account.check_password(current_password):
            flash("Your current password is incorrect.", "error")
        elif len(new_password) < 12:
            flash("Use a new password with at least 12 characters.", "error")
        elif new_password != confirm:
            flash("The new passwords do not match.", "error")
        elif account.check_password(new_password):
            flash("Choose a password different from your current password.", "error")
        else:
            account.set_password(new_password)
            db.session.commit()
            session.clear()
            flash("Your password has been changed. Please sign in again.", "success")
            return redirect(url_for("portal_login"))
    return render_template("portal_change_password.html")


@app.route("/portal/profile", methods=["POST"])
def customer_profile_update():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    organization = request.form.get("organization", "").strip()
    if len(name) < 2 or len(name) > 160 or len(phone) > 50 or len(organization) > 160:
        flash("Check your name, phone and organisation details.", "error")
    else:
        account.name = name
        account.phone = phone
        account.organization = organization
        db.session.commit()
        flash("Your profile has been updated.", "success")
    return redirect(url_for("customer_portal"))


@app.route("/portal/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def portal_login():
    if current_customer():
        return redirect(url_for("customer_portal"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        account = CustomerAccount.query.filter_by(email=email).first()
        if account and account.active and account.check_password(request.form.get("password", "")):
            session.clear()
            session["customer_account_id"] = account.id
            remember = request.form.get("remember_me") == "on"
            session.permanent = remember
            next_url = request.args.get("next", "")
            next_parts = urlsplit(next_url)
            if next_url.startswith("/") and not next_url.startswith("//") and not next_parts.netloc and not next_parts.scheme:
                return redirect(next_url)
            return redirect(url_for("customer_portal"))
        flash("Email or password is incorrect, or the account is inactive.", "error")
    return render_template("portal_login.html")


@app.route("/portal/logout", methods=["POST"])
def portal_logout():
    session.clear()
    flash("You have signed out of the customer portal.", "success")
    return redirect(url_for("portal_login"))


@app.route("/portal", methods=["GET", "POST"])
def customer_portal():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    divisions = ["Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"]
    if request.method == "POST":
        division = request.form.get("division", "").strip()
        service = request.form.get("service", "").strip()
        description = request.form.get("description", "").strip()
        try:
            budget = money(request.form.get("budget_kes") or "0")
            if division not in divisions:
                raise ValueError("Choose a valid Vanman division.")
            if len(service) < 2 or len(description) < 10:
                raise ValueError("Enter a service name and a description of at least 10 characters.")
            item = ServiceRequest(customer_id=account.id, division=division,
                service=service, description=description, budget_kes=budget)
            item.reference_code = "ME-" + utcnow().strftime("%y%m%d") + "-" + secrets.token_hex(3).upper()
            urgency_terms = ("urgent", "emergency", "asap", "critical")
            request_text = (service + " " + description).lower()
            item.urgency = "URGENT" if any(term in request_text for term in urgency_terms) else "NORMAL"
            db.session.add(item)
            db.session.flush()
            db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="SYSTEM",
                visibility="CUSTOMER", message="Your request was received and queued for review.",
                new_status="RECEIVED"))
            db.session.commit()
            _notify_service_customer(item, "Request received",
                "We received your request " + item.reference_code + " and our team will review it.",
                "request-received-" + str(item.id))
            db.session.commit()
            flash("Your service request was submitted. Reference: " + item.reference_code, "success")
            return redirect(url_for("customer_portal"))
        except ValueError as exc:
            flash(str(exc), "error")
    requests = ServiceRequest.query.filter_by(customer_id=account.id).order_by(ServiceRequest.created_at.desc()).all()
    open_requests = ServiceRequest.query.filter_by(customer_id=account.id).filter(
        ServiceRequest.status.notin_(("COMPLETED", "DECLINED"))).count()
    completed_requests = ServiceRequest.query.filter_by(customer_id=account.id, status="COMPLETED").count()
    unread_notifications = CustomerNotification.query.filter_by(
        customer_id=account.id, is_read=False).count()
    customer_quotes = ServiceQuote.query.join(ServiceRequest).filter(
        ServiceRequest.customer_id == account.id).all()
    paid_quotes = [quote for quote in customer_quotes if quote.status == "PAID"]
    unpaid_quotes = [quote for quote in customer_quotes if quote.status == "UNPAID"]
    paid_total = sum((quote.amount_kes for quote in paid_quotes), Decimal("0"))
    outstanding_total = sum((quote.amount_kes for quote in unpaid_quotes), Decimal("0"))
    unread_chat_messages = CustomerChatMessage.query.filter(
        CustomerChatMessage.customer_id == account.id,
        CustomerChatMessage.sender_type.in_(("ADMIN", "AUTO")),
        CustomerChatMessage.is_read.is_(False)).count()
    return render_template("customer_portal.html", customer=account, requests=requests,
        divisions=divisions, open_requests=open_requests,
        completed_requests=completed_requests, unread_notifications=unread_notifications,
        paid_quote_count=len(paid_quotes), paid_total=paid_total,
        unpaid_quote_count=len(unpaid_quotes), outstanding_total=outstanding_total,
        unread_chat_messages=unread_chat_messages,
        manual_payment_number=os.environ.get("VANMAN_MANUAL_MPESA_NUMBER", "").strip())


@app.route("/service-requests", methods=["GET", "POST"])
@admin_required
def service_requests():
    allowed_statuses = ("RECEIVED", "IN_REVIEW", "ACCEPTED", "IN_PROGRESS", "COMPLETED", "DECLINED")
    if request.method == "POST":
        item = db.get_or_404(ServiceRequest, request.form.get("request_id", type=int))
        new_status = request.form.get("status", "").strip()
        if new_status not in allowed_statuses:
            flash("Choose a valid service-request status.", "error")
        elif new_status == "ACCEPTED":
            try:
                approved = money(request.form.get("approved_amount_kes"))
                if approved <= 0 or approved != approved.quantize(Decimal("1")):
                    raise ValueError("Enter a positive whole-KSh agreed price before accepting.")
                quote = ServiceQuote.query.filter_by(request_id=item.id).first()
                if quote and (quote.status == "PAID" or any(a.status in ("PENDING", "SUCCESS") for a in quote.payment_attempts)) and quote.amount_kes != approved:
                    raise ValueError("A payment has already started; the agreed price cannot be changed.")
                if not quote:
                    db.session.add(ServiceQuote(request_id=item.id, amount_kes=approved, created_by=current_user.id))
                else:
                    quote.amount_kes = approved
                previous_status = item.status
                item.status = new_status
                db.session.commit()
                audit("Customer service request accepted", "Request #%s; agreed price KES %s" % (item.id, approved))
                db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
                    actor_id=current_user.id, visibility="CUSTOMER",
                    message="Your request has been accepted. The agreed price is KSh " + str(approved) + ".",
                    old_status=previous_status, new_status="ACCEPTED"))
                _notify_service_customer(item, "Request accepted",
                    "Your request has been accepted. The agreed price is KSh " + str(approved) + ".",
                    "legacy-status-" + str(item.id) + "-ACCEPTED-" + (item.updated_at.isoformat() if item.updated_at else "accepted"))
                db.session.commit()
                flash("Request accepted and final price saved.", "success")
            except ValueError as exc:
                db.session.rollback()
                flash(str(exc), "error")
        else:
            old_status = item.status
            item.status = new_status
            db.session.commit()
            audit("Customer service request updated", "Request #%s: %s" % (item.id, new_status))
            if old_status != new_status:
                message = "Your request status is now " + new_status.replace("_", " ").lower() + "."
                db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
                    actor_id=current_user.id, visibility="CUSTOMER", message=message,
                    old_status=old_status, new_status=new_status))
                _notify_service_customer(item, "Service request update", message,
                    "legacy-status-" + str(item.id) + "-" + new_status + "-" + (item.updated_at.isoformat() if item.updated_at else new_status))
                db.session.commit()
            flash("Service request status updated.", "success")
        return redirect(url_for("service_requests"))
    items = ServiceRequest.query.order_by(ServiceRequest.created_at.desc()).limit(300).all()
    return render_template("service_requests.html", items=items, statuses=allowed_statuses)


def _notify_service_customer(item, title, message, event_key):
    """Persist one in-app notification; email is best-effort and never blocks operations."""
    existing = CustomerNotification.query.filter_by(event_key=event_key).first()
    if existing:
        return existing
    notice = CustomerNotification(customer_id=item.customer_id, request_id=item.id,
        event_key=event_key[:180], title=title[:160], message=message[:500])
    db.session.add(notice)
    db.session.flush()
    try:
        _send_customer_account_email(item.customer.email,
            "Vanman: " + title, message + "\n\nRequest reference: " + (item.reference_code or ("#" + str(item.id))))
    except Exception:
        app.logger.warning("Customer operations email could not be delivered for request %s", item.id)
    return notice


@app.route("/portal/requests/<int:request_id>/quotation")
def customer_quotation(request_id):
    """Render a printable quotation for its customer or an authenticated admin."""
    item = db.get_or_404(ServiceRequest, request_id)
    account = current_customer()
    is_admin = bool(current_user.is_authenticated and getattr(current_user, "role", "") == "admin")
    if not is_admin and (not account or item.customer_id != account.id):
        abort(404)
    quote = ServiceQuote.query.filter_by(request_id=item.id).first_or_404()
    if item.status not in ("ACCEPTED", "IN_PROGRESS", "COMPLETED") and quote.status != "PAID":
        abort(404)
    issued_at = quote.created_at or item.created_at
    expires_at = issued_at + timedelta(days=7)
    return render_template(
        "customer_quotation.html", item=item, quote=quote,
        issued_at=issued_at, expires_at=expires_at,
    )


@app.route("/admin/operations")
@admin_required
def operations_dashboard():
    total = ServiceRequest.query.count()
    pending = ServiceRequest.query.filter(ServiceRequest.status.in_(("RECEIVED", "IN_REVIEW"))).count()
    active = ServiceRequest.query.filter(ServiceRequest.status.in_(("ACCEPTED", "IN_PROGRESS"))).count()
    completed = ServiceRequest.query.filter_by(status="COMPLETED").count()
    division_rows = db.session.query(ServiceRequest.division, func.count(ServiceRequest.id)).group_by(ServiceRequest.division).all()
    paid_revenue = db.session.query(func.coalesce(func.sum(ServiceQuote.amount_kes), 0)).filter(ServiceQuote.status == "PAID").scalar()
    response_hours = []
    for request_item in ServiceRequest.query.all():
        first_response = ServiceRequestEvent.query.filter(
            ServiceRequestEvent.request_id == request_item.id,
            ServiceRequestEvent.actor_type == "ADMIN").order_by(ServiceRequestEvent.created_at.asc()).first()
        if first_response:
            response_hours.append(max(0, (first_response.created_at - request_item.created_at).total_seconds()) / 3600)
    average_response_hours = round(sum(response_hours) / len(response_hours), 1) if response_hours else None
    items = ServiceRequest.query.order_by(ServiceRequest.created_at.desc()).limit(200).all()
    return render_template("operations_dashboard.html", total=total, pending=pending,
        active=active, completed=completed, division_rows=division_rows,
        paid_revenue=paid_revenue, average_response_hours=average_response_hours, items=items)


@app.route("/admin/operations/export")
@admin_required
def operations_export():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Reference", "Customer", "Email", "Division", "Service", "Status",
                     "Urgency", "Assigned staff", "Created at", "Agreed KES", "Payment status"])
    for item in ServiceRequest.query.order_by(ServiceRequest.created_at.desc()).all():
        writer.writerow([item.reference_code or item.id, item.customer.name, item.customer.email,
            item.division, item.service, item.status, item.urgency or "NORMAL",
            item.assigned_staff or "", item.created_at.isoformat(),
            str(item.quote.amount_kes) if item.quote else "",
            item.quote.status if item.quote else ""])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=maina-empire-operations.csv"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.route("/admin/operations/<int:request_id>/update", methods=["POST"])
@admin_required
def operations_update_request(request_id):
    item = db.get_or_404(ServiceRequest, request_id)
    statuses = ("RECEIVED", "IN_REVIEW", "ACCEPTED", "IN_PROGRESS", "COMPLETED", "DECLINED")
    new_status = request.form.get("status", item.status).strip()
    urgency = request.form.get("urgency", item.urgency or "NORMAL").strip()
    if new_status not in statuses or urgency not in ("NORMAL", "HIGH", "URGENT"):
        flash("Choose a valid status and urgency.", "error")
        return redirect(url_for("operations_dashboard"))
    old_status = item.status
    division = request.form.get("division", item.division).strip()
    if division not in ("Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"):
        flash("Choose a valid Vanman division.", "error")
        return redirect(url_for("operations_dashboard"))
    item.division = division
    if new_status == "ACCEPTED":
        try:
            agreed = money(request.form.get("approved_amount_kes"))
            if agreed <= 0 or agreed != agreed.quantize(Decimal("1")):
                raise ValueError("Enter a positive whole-KSh agreed price before accepting.")
            quote = ServiceQuote.query.filter_by(request_id=item.id).first()
            if quote and (quote.status == "PAID" or any(a.status in ("PENDING", "SUCCESS") for a in quote.payment_attempts)) and quote.amount_kes != agreed:
                raise ValueError("A payment has started; the agreed price cannot be changed.")
            if not quote:
                db.session.add(ServiceQuote(request_id=item.id, amount_kes=agreed, created_by=current_user.id))
            else:
                quote.amount_kes = agreed
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return redirect(url_for("operations_dashboard"))
    item.status = new_status
    item.urgency = urgency
    item.assigned_staff = request.form.get("assigned_staff", "").strip()[:120]
    customer_message = request.form.get("customer_message", "").strip()[:1000]
    internal_note = request.form.get("internal_note", "").strip()[:1000]
    if customer_message:
        db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
            actor_id=current_user.id, visibility="CUSTOMER", message=customer_message,
            old_status=old_status, new_status=new_status))
    if internal_note:
        db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
            actor_id=current_user.id, visibility="INTERNAL", message=internal_note,
            old_status=old_status, new_status=new_status))
    if new_status != old_status and not customer_message:
        db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
            actor_id=current_user.id, visibility="CUSTOMER",
            message="Your request status is now " + new_status.replace("_", " ").lower() + ".",
            old_status=old_status, new_status=new_status))
    db.session.commit()
    audit("Operations request updated", "Request %s: %s -> %s; urgency %s" %
          (item.reference_code or item.id, old_status, new_status, urgency))
    if new_status != old_status or customer_message:
        msg = customer_message or ("Your request status changed to " + new_status.replace("_", " ").lower() + ".")
        notification_title = "Service completed" if new_status == "COMPLETED" else ("Request declined" if new_status == "DECLINED" else ("Request accepted" if new_status == "ACCEPTED" else "Service request update"))
        _notify_service_customer(item, notification_title, msg,
            "request-update-%s-%s-%s" % (item.id, new_status, (item.updated_at.isoformat() if item.updated_at else "") + (utcnow().isoformat() if customer_message else "")))
        db.session.commit()
    flash("Request workflow updated.", "success")
    return redirect(url_for("operations_dashboard"))


@app.route("/admin/deliveries")
@admin_required
def delivery_centre():
    deliveries = ServiceDelivery.query.order_by(ServiceDelivery.created_at.desc()).limit(200).all()
    eligible = (ServiceRequest.query.join(ServiceQuote, ServiceQuote.request_id == ServiceRequest.id)
        .filter(ServiceQuote.status == "PAID", ServiceRequest.status.in_(("ACCEPTED", "IN_PROGRESS")))
        .filter(~ServiceRequest.delivery.has()).count())
    return render_template("delivery_centre.html", deliveries=deliveries, eligible=eligible)


@app.route("/admin/deliveries/start-paid", methods=["POST"])
@admin_required
def start_paid_deliveries():
    """Queue up to 50 paid requests once each; this does not dispatch or email externally."""
    candidates = (ServiceRequest.query.join(ServiceQuote, ServiceQuote.request_id == ServiceRequest.id)
        .filter(ServiceQuote.status == "PAID", ServiceRequest.status.in_(("ACCEPTED", "IN_PROGRESS")))
        .filter(~ServiceRequest.delivery.has()).order_by(ServiceRequest.created_at.asc())
        .with_for_update(of=ServiceRequest).limit(50).all())
    started = 0
    for item in candidates:
        steps = {
            "Maina-AI": "Confirm agreed scope; configure the approved workflow; test with customer data; review outputs; obtain customer acceptance.",
            "Marketing": "Confirm brand assets and campaign brief; prepare approved content; review claims and budget; obtain approval before publishing.",
            "Vanguard Logistics": "Confirm cargo, route, price and insured carrier; obtain dispatch approval; record carrier and tracking evidence before handover.",
            "Subsidiary Portfolio": "Confirm the named subsidiary, responsible operator, scope, milestones and customer acceptance criteria."
        }
        delivery = ServiceDelivery(request_id=item.id, division=item.division,
            status="QUEUED", started_by=current_user.id,
            workflow_summary=steps.get(item.division, "Confirm the agreed scope, responsible operator, delivery evidence and customer acceptance criteria."))
        db.session.add(delivery)
        old_status = item.status
        item.status = "IN_PROGRESS"
        db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="SYSTEM",
            visibility="CUSTOMER", message="Your paid service has entered Vanman's delivery queue. The team will update you as work progresses.",
            old_status=old_status, new_status="IN_PROGRESS"))
        db.session.add(CustomerNotification(customer_id=item.customer_id, request_id=item.id,
            event_key="delivery-queued-" + str(item.id), title="Delivery started",
            message="Your paid service has entered Vanman's delivery queue. The team will update you as work progresses."))
        started += 1
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Paid delivery queue could not be committed")
        flash("The delivery queue could not be updated. Refresh the page and check the queue before retrying.", "error")
        return redirect(url_for("delivery_centre"))
    if started:
        audit("Paid service deliveries queued", str(started) + " request(s); no external dispatch or email action triggered")
    flash(str(started) + " paid request(s) queued. Work still requires the division team and any required approvals.", "success")
    return redirect(url_for("delivery_centre"))


@app.route("/admin/deliveries/<int:delivery_id>/complete", methods=["POST"])
@admin_required
def complete_service_delivery(delivery_id):
    delivery = db.get_or_404(ServiceDelivery, delivery_id)
    if delivery.status == "COMPLETED":
        flash("This delivery is already marked completed.", "info")
        return redirect(url_for("delivery_centre"))
    notes = request.form.get("delivery_notes", "").strip()
    if len(notes) < 10 or len(notes) > 3000:
        flash("Enter at least 10 characters of delivery evidence or completion notes.", "error")
        return redirect(url_for("delivery_centre"))
    item = delivery.service_request
    delivery.delivery_notes = notes
    delivery.status = "COMPLETED"
    delivery.completed_at = utcnow()
    old_status = item.status
    item.status = "COMPLETED"
    db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="ADMIN",
        actor_id=current_user.id, visibility="CUSTOMER",
        message="Your service has been marked complete. Vanman delivery notes: " + notes[:700],
        old_status=old_status, new_status="COMPLETED"))
    db.session.add(CustomerNotification(customer_id=item.customer_id, request_id=item.id,
        event_key="delivery-completed-" + str(item.id), title="Service completed",
        message=("Your service has been marked complete. " + notes[:350])[:500]))
    db.session.commit()
    audit("Service delivery completed", "Delivery #%s; request %s" % (delivery.id, item.reference_code or item.id))
    flash("Delivery marked complete and the customer was notified in-app.", "success")
    return redirect(url_for("delivery_centre"))


@app.route("/admin/automatic-deliveries")
@admin_required
def automatic_delivery_monitor():
    jobs = AutomaticDeliveryJob.query.order_by(AutomaticDeliveryJob.created_at.desc()).limit(200).all()
    counts = {status: AutomaticDeliveryJob.query.filter_by(status=status).count()
              for status in ("QUEUED", "PROCESSING", "RETRY", "GENERATED", "FAILED", "BLOCKED")}
    enabled = os.environ.get("VANMAN_AUTOMATIC_DELIVERY_ENABLED", "").strip() == "1"
    return render_template("automatic_delivery_monitor.html", jobs=jobs, counts=counts, enabled=enabled)


@app.route("/portal/requests/<int:request_id>/message", methods=["POST"])
@limiter.limit("10 per hour", methods=["POST"])
def customer_request_message(request_id):
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    item = db.get_or_404(ServiceRequest, request_id)
    if item.customer_id != account.id:
        abort(404)
    message = request.form.get("message", "").strip()
    if len(message) < 3 or len(message) > 1000:
        flash("Enter a message between 3 and 1,000 characters.", "error")
    else:
        db.session.add(ServiceRequestEvent(request_id=item.id, actor_type="CUSTOMER",
            actor_id=account.id, visibility="INTERNAL",
            message="Customer update: " + message))
        db.session.commit()
        audit("Customer added service-request information", item.reference_code or str(item.id))
        flash("Your additional information was sent to the team.", "success")
    return redirect(url_for("customer_portal"))


def _customer_chat_auto_reply(message):
    """Conservative rule-based acknowledgement; never invents prices or commitments."""
    text_value = (message or "").casefold()
    if any(word in text_value for word in ("quote", "quotation", "price", "cost", "budget")):
        return ("Thank you for your quotation enquiry. A Vanman administrator will review your "
                "requirements and respond here with any questions and a formal quotation. "
                "This automatic reply is not a price offer.")
    if any(word in text_value for word in ("payment", "mpesa", "m-pesa", "receipt")):
        return ("Thank you for the payment message. Our administrator will check the payment "
                "records before confirming receipt. Please do not treat this automatic reply "
                "as payment confirmation.")
    if any(word in text_value for word in ("human", "admin", "person", "call me", "speak")):
        return ("Your message has been added to the Vanman team inbox for administrator follow-up.")
    return ("Thank you for contacting Vanman. Your message has been saved and our team can "
            "review it here. We will reply in this chat; this is an automatic acknowledgement.")


@app.route("/portal/chat", methods=["GET", "POST"])
@limiter.limit("20 per hour", methods=["POST"])
def customer_chat():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if len(message) < 2 or len(message) > 2000:
            flash("Enter a message between 2 and 2,000 characters.", "error")
        else:
            db.session.add(CustomerChatMessage(customer_id=account.id, sender_type="CUSTOMER", sender_id=account.id, message=message))
            db.session.flush()
            db.session.add(CustomerChatMessage(customer_id=account.id, sender_type="AUTO", message=_customer_chat_auto_reply(message), is_read=True))
            db.session.commit()
            flash("Your message was sent to Vanman.", "success")
        return redirect(url_for("customer_chat"))
    incoming = CustomerChatMessage.query.filter(
        CustomerChatMessage.customer_id == account.id,
        CustomerChatMessage.sender_type.in_(("ADMIN", "AUTO")),
        CustomerChatMessage.is_read.is_(False)
    ).all()
    for message in incoming:
        message.is_read = True
    if incoming:
        db.session.commit()
    messages = CustomerChatMessage.query.filter_by(customer_id=account.id).order_by(
        CustomerChatMessage.created_at.asc(), CustomerChatMessage.id.asc()
    ).limit(300).all()
    return render_template("customer_chat.html", customer=account, messages=messages)


@app.route("/admin/customer-chat")
@admin_required
def admin_customer_chat():
    recent_messages = CustomerChatMessage.query.order_by(CustomerChatMessage.created_at.desc()).limit(1000).all()
    latest = {}
    unread = {}
    for message in recent_messages:
        latest.setdefault(message.customer_id, message)
        if message.sender_type == "CUSTOMER" and not message.is_read:
            unread[message.customer_id] = unread.get(message.customer_id, 0) + 1
    accounts = {account.id: account for account in CustomerAccount.query.filter(CustomerAccount.id.in_(list(latest.keys()) or [-1])).all()}
    conversations = [(accounts[cid], latest[cid], unread.get(cid, 0)) for cid in latest if cid in accounts]
    conversations.sort(key=lambda row: row[1].created_at, reverse=True)
    return render_template("admin_customer_chat.html", conversations=conversations)


@app.route("/admin/customer-chat/<int:customer_id>", methods=["GET", "POST"])
@admin_required
def admin_customer_chat_thread(customer_id):
    account = db.get_or_404(CustomerAccount, customer_id)
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if len(message) < 2 or len(message) > 2000:
            flash("Enter a message between 2 and 2,000 characters.", "error")
        else:
            db.session.add(CustomerChatMessage(customer_id=account.id, sender_type="ADMIN", sender_id=current_user.id, message=message))
            db.session.add(CustomerNotification(customer_id=account.id, title="New message from Vanman",
                message="Vanman has replied to your customer chat.",
                event_key="customer-chat-admin-" + str(account.id) + "-" + secrets.token_hex(8)))
            db.session.commit()
            audit("Customer chat reply sent", "Customer account #%s" % account.id)
            flash("Your reply was sent to the customer.", "success")
        return redirect(url_for("admin_customer_chat_thread", customer_id=account.id))
    unread_messages = CustomerChatMessage.query.filter_by(customer_id=account.id, sender_type="CUSTOMER", is_read=False).all()
    for message in unread_messages:
        message.is_read = True
    if unread_messages:
        db.session.commit()
    messages = CustomerChatMessage.query.filter_by(customer_id=account.id).order_by(
        CustomerChatMessage.created_at.asc(), CustomerChatMessage.id.asc()
    ).limit(300).all()
    return render_template("admin_customer_chat_thread.html", customer=account, messages=messages)

@app.route("/portal/notifications")
def customer_notifications():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    notices = CustomerNotification.query.filter_by(customer_id=account.id).order_by(CustomerNotification.created_at.desc()).limit(100).all()
    for notice in notices:
        notice.is_read = True
    db.session.commit()
    return render_template("customer_notifications.html", customer=account, notices=notices)



@app.route("/admin/integrations/status")
@admin_required
def integration_status():
    """Return configuration readiness without ever returning secret values."""
    # Match the native Gemini credentials used by automatic_delivery_worker.py.
    # AI_MODEL remains a supported model-name alias; AI_API_KEY is not sufficient
    # because the worker intentionally uses GEMINI_API_KEY only.
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_model = (
        os.environ.get("GEMINI_MODEL", "").strip()
        or os.environ.get("AI_MODEL", "").strip()
    )
    ai_ready = bool(gemini_key and gemini_model)
    ai_provider = "Google Gemini"

    gmail_client_ok = False
    gmail_client = os.environ.get("GMAIL_OAUTH_CLIENT_JSON", "").strip()
    if gmail_client:
        try:
            gmail_data = json.loads(gmail_client)
            gmail_data = gmail_data.get("web") or gmail_data.get("installed") or gmail_data
            gmail_client_ok = bool(gmail_data.get("client_id") and gmail_data.get("client_secret"))
        except (ValueError, TypeError, AttributeError):
            gmail_client_ok = False
    gmail_encryption_ok = False
    gmail_key = os.environ.get("GMAIL_TOKEN_ENCRYPTION_KEY", "").strip()
    if gmail_key:
        try:
            from cryptography.fernet import Fernet
            Fernet(gmail_key.encode())
            gmail_encryption_ok = True
        except Exception:
            gmail_encryption_ok = False
    gmail_redirect = os.environ.get("GMAIL_OAUTH_REDIRECT_URI", "").strip()
    gmail_public_base = os.environ.get(
        "VANMAN_PUBLIC_URL", "https://mainaempire.onrender.com"
    ).strip().rstrip("/")
    gmail_expected_redirect = gmail_public_base + "/sales-intelligence/gmail/callback"
    gmail_redirect_ok = bool(
        gmail_public_base.startswith("https://")
        and gmail_redirect == gmail_expected_redirect
    )
    gmail_ready = gmail_client_ok and gmail_encryption_ok and gmail_redirect_ok

    mpesa_env = os.environ.get("MPESA_ENV", "sandbox").strip().lower()
    mpesa_names = ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY")
    mpesa_missing = [name for name in mpesa_names if not os.environ.get(name, "").strip()]
    mpesa_shortcode = os.environ.get("MPESA_SHORTCODE", "").strip()
    mpesa_ready = (
        mpesa_env in ("sandbox", "production")
        and not mpesa_missing
        and mpesa_shortcode.isdigit()
    )

    try:
        db.session.execute(text("SELECT 1"))
        database_ready = True
    except Exception:
        db.session.rollback()
        database_ready = False

    result = {
        "database": {"ready": database_ready},
        "gemini_ai": {
            "configured": ai_ready,
            "provider": ai_provider,
            "model_configured": bool(gemini_model),
            "https_endpoint": True,
        },
        "gmail": {
            "configured": gmail_ready,
            "oauth_client_configured": gmail_client_ok,
            "token_encryption_key_valid": gmail_encryption_ok,
            "https_redirect_configured": gmail_redirect_ok,
        },
        "mpesa": {
            "configured": mpesa_ready,
            "environment": mpesa_env if mpesa_env in ("sandbox", "production") else "invalid",
            "required_settings_present": not mpesa_missing,
            "shortcode_is_numeric": bool(mpesa_shortcode and mpesa_shortcode.isdigit()),
        },
    }
    result["configuration_complete"] = all(
        result[name]["ready"] if name == "database" else result[name]["configured"]
        for name in ("database", "gemini_ai", "gmail", "mpesa")
    )
    response = jsonify(result)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/admin/monitoring")
@admin_required
def admin_monitoring():
    """Administrator-only operational overview using live database and integration checks."""
    integrations = integration_status().get_json() or {}
    delivery_statuses = ("QUEUED", "PROCESSING", "RETRY", "GENERATED", "FAILED", "BLOCKED")
    delivery_counts = {
        status: AutomaticDeliveryJob.query.filter_by(status=status).count()
        for status in delivery_statuses
    }
    recent_jobs = AutomaticDeliveryJob.query.order_by(
        AutomaticDeliveryJob.created_at.desc()
    ).limit(12).all()
    recent_audit = AuditLog.query.order_by(
        AuditLog.created_at.desc()
    ).limit(15).all()
    return render_template(
        "admin_monitoring.html",
        integrations=integrations,
        delivery_counts=delivery_counts,
        recent_jobs=recent_jobs,
        recent_audit=recent_audit,
        customer_count=CustomerAccount.query.count(),
        request_count=ServiceRequest.query.count(),
        pending_requests=ServiceRequest.query.filter(
            ServiceRequest.status.in_(("RECEIVED", "IN_REVIEW", "ACCEPTED", "IN_PROGRESS"))
        ).count(),
        automatic_delivery_enabled=os.environ.get("VANMAN_AUTOMATIC_DELIVERY_ENABLED", "").strip() == "1",
        inline_worker_enabled=os.environ.get("VANMAN_INLINE_DELIVERY_WORKER", "").strip() == "1",
    )


def _mpesa_config():
    env = os.environ.get('MPESA_ENV', 'sandbox').strip().lower()
    if env not in ('sandbox', 'production'): raise ValueError('MPESA_ENV must be sandbox or production.')
    base = 'https://sandbox.safaricom.co.ke' if env == 'sandbox' else 'https://api.safaricom.co.ke'
    keys = ('MPESA_CONSUMER_KEY', 'MPESA_CONSUMER_SECRET', 'MPESA_SHORTCODE', 'MPESA_PASSKEY')
    config = {key: os.environ.get(key, '').strip() for key in keys}
    if not all(config.values()): raise ValueError('M-Pesa configuration is incomplete. Check the required Render environment variables.')
    return base, config

def _mpesa_call(url, payload=None, token=None, basic=None):
    headers = {'Accept': 'application/json'}
    data = None
    if payload is not None: headers['Content-Type'] = 'application/json'; data = json.dumps(payload).encode('utf-8')
    if token: headers['Authorization'] = 'Bearer ' + token
    if basic: headers['Authorization'] = 'Basic ' + basic
    req = urllib.request.Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=20) as response: return json.loads(response.read().decode('utf-8'))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc: raise RuntimeError('Safaricom could not be reached. Please retry later.') from exc

def _mpesa_token(base, config):
    raw = (config['MPESA_CONSUMER_KEY'] + ':' + config['MPESA_CONSUMER_SECRET']).encode()
    basic = base64.b64encode(raw).decode()
    result = _mpesa_call(base + '/oauth/v1/generate?grant_type=client_credentials', basic=basic)
    if not result.get('access_token'): raise RuntimeError('Safaricom did not issue an access token.')
    return result['access_token']

def _enqueue_automatic_delivery(item):
    """Queue one job only after a quote is independently recorded as PAID."""
    if os.environ.get("VANMAN_AUTOMATIC_DELIVERY_ENABLED", "").strip() != "1":
        return False
    if item.division != "Maina-AI" or not item.quote or item.quote.status != "PAID":
        return False
    allowed = {
        "Business Profile",
        "Social Media Content",
        "Marketing Strategy",
        "Proposal / Quotation Writing",
    }
    if item.service not in allowed:
        return False
    existing = AutomaticDeliveryJob.query.filter_by(request_id=item.id).first()
    if existing:
        return False
    db.session.add(AutomaticDeliveryJob(
        request_id=item.id, status="QUEUED", next_attempt_at=utcnow()
    ))
    db.session.add(ServiceRequestEvent(
        request_id=item.id, actor_type="SYSTEM", visibility="CUSTOMER",
        message="Payment is verified. Your order has been added to Vanman's automatic processing queue.",
        old_status=item.status, new_status=item.status,
    ))
    db.session.add(CustomerNotification(
        customer_id=item.customer_id, request_id=item.id,
        event_key="automatic-job-queued-" + str(item.id),
        title="Automatic processing started",
        message="Your payment is verified and your " + item.service + " is queued for automatic preparation.",
    ))
    return True


def _kenyan_phone(value):
    digits = re.sub(r'\D', '', value or '')
    if len(digits) == 10 and digits.startswith('0'): digits = '254' + digits[1:]
    elif len(digits) == 9 and digits[0] in ('7', '1'): digits = '254' + digits
    if not re.fullmatch(r'254[17]\d{8}', digits): raise ValueError('Enter a valid Kenyan mobile number, for example 0712345678.')
    return digits

def _mpesa_timestamp(): return datetime.now(ZoneInfo('Africa/Nairobi')).strftime('%Y%m%d%H%M%S')

@app.route('/portal/service-requests/<int:request_id>/pay', methods=['POST'])
def pay_service_request(request_id):
    account = current_customer()
    if not account: return redirect(url_for('portal_login'))
    item = ServiceRequest.query.filter_by(id=request_id, customer_id=account.id).first_or_404()
    quote = ServiceQuote.query.filter_by(request_id=item.id).first()
    if item.status != 'ACCEPTED' or not quote or quote.status != 'UNPAID':
        flash('This request is not currently ready for payment.', 'error'); return redirect(url_for('customer_portal'))
    try:
        phone = _kenyan_phone(request.form.get('phone_number') or account.phone)
        if quote.amount_kes != quote.amount_kes.quantize(Decimal('1')): raise ValueError('The agreed amount must be a whole number of KSh for M-Pesa.')
        base, config = _mpesa_config(); token = _mpesa_token(base, config); stamp = _mpesa_timestamp()
        shortcode = config['MPESA_SHORTCODE']
        password = base64.b64encode((shortcode + config['MPESA_PASSKEY'] + stamp).encode()).decode()
        attempt = MpesaPaymentAttempt(quote_id=quote.id, phone_number=phone, status='INITIATING')
        db.session.add(attempt); db.session.commit()
        payload = {'BusinessShortCode': shortcode, 'Password': password, 'Timestamp': stamp, 'TransactionType': 'CustomerPayBillOnline',
            'Amount': int(quote.amount_kes), 'PartyA': phone, 'PartyB': shortcode, 'PhoneNumber': phone,
            'CallBackURL': url_for('mpesa_callback', _external=True), 'AccountReference': 'ME-SR-' + str(item.id),
            'TransactionDesc': 'Vanman service request ' + str(item.id)}
        result = _mpesa_call(base + '/mpesa/stkpush/v1/processrequest', payload, token=token)
        checkout_id = result.get('CheckoutRequestID')
        if result.get('ResponseCode') != '0' or not checkout_id:
            attempt.status = 'FAILED'; attempt.result_description = str(result.get('ResponseDescription', 'STK Push was not accepted'))[:240]
            db.session.commit(); flash('Safaricom did not accept the payment request. Please try again.', 'error')
        else:
            attempt.merchant_request_id = result.get('MerchantRequestID'); attempt.checkout_request_id = checkout_id; attempt.status = 'PENDING'
            db.session.commit(); flash('M-Pesa prompt sent. Enter your PIN on your phone; payment remains pending until Safaricom confirms it.', 'success')
    except (ValueError, RuntimeError) as exc:
        db.session.rollback(); flash(str(exc), 'error')
    return redirect(url_for('customer_portal'))

@app.route('/portal/service-requests/<int:request_id>/manual-mpesa', methods=['POST'])
def submit_manual_mpesa_payment(request_id):
    account = current_customer()
    if not account:
        return redirect(url_for('portal_login'))
    item = ServiceRequest.query.filter_by(id=request_id, customer_id=account.id).first_or_404()
    quote = ServiceQuote.query.filter_by(request_id=item.id).first()
    if item.status != 'ACCEPTED' or not quote or quote.status != 'UNPAID':
        flash('This request is not currently ready for payment.', 'error')
        return redirect(url_for('customer_portal'))
    try:
        sender_phone = _kenyan_phone(request.form.get('sender_phone', ''))
        receipt = re.sub(r'[^A-Za-z0-9]', '', request.form.get('receipt_number', '').upper())
        if not re.fullmatch(r'[A-Z0-9]{8,20}', receipt):
            raise ValueError('Enter the M-Pesa transaction code exactly as shown in your confirmation message.')
        submitted_amount = money(request.form.get('amount_kes', ''))
        if submitted_amount != quote.amount_kes:
            raise ValueError('The submitted amount must match the agreed service price.')
        if ManualMpesaSubmission.query.filter_by(receipt_number=receipt).first():
            raise ValueError('That M-Pesa transaction code has already been submitted.')
        db.session.add(ManualMpesaSubmission(
            quote_id=quote.id, customer_id=account.id, sender_phone=sender_phone,
            receipt_number=receipt, amount_kes=submitted_amount, status='PENDING'
        ))
        db.session.commit()
        flash('Payment details submitted for verification. Your request remains unpaid until an administrator confirms the transaction.', 'success')
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), 'error')
    return redirect(url_for('customer_portal'))

@app.route('/admin/manual-mpesa-payments', methods=['GET', 'POST'])
@admin_required
def admin_manual_mpesa_payments():
    if request.method == 'POST':
        submission = db.get_or_404(ManualMpesaSubmission, request.form.get('submission_id', type=int))
        action = request.form.get('action', '').strip().upper()
        if submission.status != 'PENDING':
            flash('This submission has already been reviewed.', 'error')
        elif action == 'APPROVE':
            duplicate = ManualMpesaSubmission.query.filter(
                ManualMpesaSubmission.id != submission.id,
                ManualMpesaSubmission.receipt_number == submission.receipt_number,
                ManualMpesaSubmission.status == 'APPROVED'
            ).first()
            if duplicate or submission.quote.status != 'UNPAID' or submission.amount_kes != submission.quote.amount_kes:
                flash('Cannot approve: receipt may be duplicated or quote/amount no longer matches. Reconcile manually.', 'error')
            else:
                submission.status = 'APPROVED'
                submission.reviewed_by = current_user.id
                submission.reviewed_at = utcnow()
                submission.review_note = 'Administrator independently verified the transaction.'
                submission.quote.status = 'PAID'
                _enqueue_automatic_delivery(submission.quote.service_request)
                db.session.add(ServiceRequestEvent(
                    request_id=submission.quote.request_id, actor_type='ADMIN',
                    actor_id=current_user.id, visibility='CUSTOMER',
                    message='Your M-Pesa payment was verified by Vanman.',
                    new_status=submission.quote.service_request.status
                ))
                db.session.commit()
                audit('Manual M-Pesa payment verified', 'Submission #%s; request #%s' % (submission.id, submission.quote.request_id))
                flash('Payment marked paid after administrator verification.', 'success')
        elif action == 'REJECT':
            submission.status = 'REJECTED'
            submission.reviewed_by = current_user.id
            submission.reviewed_at = utcnow()
            submission.review_note = (request.form.get('review_note', '').strip() or 'Not verified')[:240]
            db.session.commit()
            audit('Manual M-Pesa submission rejected', 'Submission #%s' % submission.id)
            flash('Submission rejected; the service request remains unpaid.', 'success')
        else:
            flash('Choose a valid review action.', 'error')
        return redirect(url_for('admin_manual_mpesa_payments'))
    submissions = ManualMpesaSubmission.query.order_by(ManualMpesaSubmission.created_at.desc()).limit(300).all()
    return render_template('manual_mpesa_review.html', submissions=submissions,
        payment_number=os.environ.get('VANMAN_MANUAL_MPESA_NUMBER', '').strip())

@app.route('/payments/mpesa/callback', methods=['POST'])
@csrf.exempt
def mpesa_callback():
    body = request.get_json(silent=True) or {}; callback = body.get('Body', {}).get('stkCallback', {})
    checkout_id = callback.get('CheckoutRequestID')
    if not checkout_id: return jsonify({'ResultCode': 0, 'ResultDesc': 'Callback received'})
    attempt = MpesaPaymentAttempt.query.filter_by(checkout_request_id=checkout_id).first()
    if not attempt or attempt.status != 'PENDING': return jsonify({'ResultCode': 0, 'ResultDesc': 'Callback received'})
    try:
        base, config = _mpesa_config(); token = _mpesa_token(base, config); stamp = _mpesa_timestamp(); shortcode = config['MPESA_SHORTCODE']
        password = base64.b64encode((shortcode + config['MPESA_PASSKEY'] + stamp).encode()).decode()
        verified = _mpesa_call(base + '/mpesa/stkpushquery/v1/query', {'BusinessShortCode': shortcode, 'Password': password, 'Timestamp': stamp, 'CheckoutRequestID': checkout_id}, token=token)
        if str(verified.get('ResultCode')) != '0':
            code = verified.get('ResultCode'); attempt.status = 'FAILED' if code not in (None, '') else 'PENDING'
            attempt.result_code = str(code or '')[:20]; attempt.result_description = str(verified.get('ResultDesc', 'Payment not confirmed'))[:240]
            db.session.commit(); return jsonify({'ResultCode': 0, 'ResultDesc': 'Payment status checked'})
        metadata = callback.get('CallbackMetadata', {}).get('Item', [])
        details = {entry.get('Name'): entry.get('Value') for entry in metadata if isinstance(entry, dict)}
        amount, phone, receipt = details.get('Amount'), str(details.get('PhoneNumber', '')), str(details.get('MpesaReceiptNumber', '')).strip()
        if amount is None or int(float(amount)) != int(attempt.quote.amount_kes) or phone != attempt.phone_number or not receipt:
            attempt.result_description = 'Provider verification details did not match expected amount and phone; reconciliation required.'
            db.session.commit(); return jsonify({'ResultCode': 0, 'ResultDesc': 'Payment requires reconciliation'})
        attempt.status = 'SUCCESS'; attempt.receipt_number = receipt; attempt.result_code = '0'
        attempt.result_description = 'Safaricom STK Query confirmed payment.'; attempt.quote.status = 'PAID'; db.session.commit()
        service_item = attempt.quote.service_request
        db.session.add(ServiceRequestEvent(request_id=service_item.id, actor_type="SYSTEM",
            visibility="CUSTOMER", message="Your payment has been confirmed by Safaricom.",
            new_status=service_item.status))
        _notify_service_customer(service_item, "Payment confirmed",
            "Safaricom has confirmed payment for your service request.",
            "payment-confirmed-" + str(attempt.id))
        _enqueue_automatic_delivery(service_item)
        db.session.commit()
    except Exception:
        db.session.rollback(); app.logger.exception('M-Pesa callback verification failed')
    return jsonify({'ResultCode': 0, 'ResultDesc': 'Callback processed'})

@app.route("/sales-intelligence", methods=["GET", "POST"])
@admin_required
def sales_intelligence():
    divisions = ["Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"]
    if request.method == "POST":
        organization = request.form.get("organization", "").strip()
        division = request.form.get("division", "").strip()
        source_url = request.form.get("source_url", "").strip()
        email = request.form.get("email", "").strip().lower()
        permission = request.form.get("consent_status", "UNKNOWN").strip().upper()
        source_parts = urlsplit(source_url)
        website_value = request.form.get("website", "").strip()
        website_parts = urlsplit(website_value) if website_value else None
        if not organization or division not in divisions or source_parts.scheme not in ("http", "https") or not source_parts.netloc:
            flash("Business name, valid division and an http/https research source are required.", "error")
        elif website_value and (website_parts.scheme not in ("http", "https") or not website_parts.netloc):
            flash("Website must be a valid http/https address.", "error")
        elif email and ("@" not in email or "." not in email.rsplit("@", 1)[-1]):
            flash("Enter a valid email address or leave it blank.", "error")
        elif permission not in ("UNKNOWN", "OPTED_IN", "OPTED_OUT"):
            flash("Invalid contact permission status.", "error")
        elif permission == "OPTED_IN" and not request.form.get("consent_evidence", "").strip():
            flash("Permission evidence is required before marking OPTED_IN.", "error")
        else:
            prospect = SalesProspect(
                division=division, organization=organization,
                contact_name=request.form.get("contact_name", "").strip(),
                email=email,
                website=website_value,
                location=request.form.get("location", "").strip(),
                source_url=source_url,
                research_notes=request.form.get("research_notes", "").strip(),
                consent_status=permission,
                consent_evidence=request.form.get("consent_evidence", "").strip(),
                consent_recorded_at=utcnow() if permission == "OPTED_IN" else None
            )
            db.session.add(prospect)
            db.session.commit()
            audit("Sales prospect added", f"{division}: {organization}; permission={permission}")
            flash("Prospect saved. No email has been sent.", "success")
            return redirect(url_for("sales_intelligence"))
    prospects = SalesProspect.query.order_by(SalesProspect.created_at.desc()).limit(500).all()
    return render_template("sales_intelligence.html", prospects=prospects, divisions=divisions)

@app.route("/sales-intelligence/import", methods=["POST"])
@admin_required
def import_sales_prospects():
    upload = request.files.get("prospects_csv")
    if not upload or not upload.filename.lower().endswith(".csv"):
        flash("Choose a CSV file to import.", "error")
        return redirect(url_for("sales_intelligence"))
    raw = upload.stream.read(1000001)
    if len(raw) > 1000000:
        flash("CSV file is too large. Keep it under 1 MB.", "error")
        return redirect(url_for("sales_intelligence"))
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        required = {"organization", "division", "source_url"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("CSV must include organization, division and source_url columns.")
        added = 0
        skipped = 0
        divisions = {"Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"}
        for row in reader:
            if added + skipped >= 500:
                break
            organization = (row.get("organization") or "").strip()
            division = (row.get("division") or "").strip()
            source_url = (row.get("source_url") or "").strip()
            parts = urlsplit(source_url)
            if not organization or division not in divisions or parts.scheme not in ("http", "https") or not parts.netloc:
                skipped += 1
                continue
            email = (row.get("email") or "").strip().lower()
            if email and ("@" not in email or "." not in email.rsplit("@", 1)[-1]):
                skipped += 1
                continue
            duplicate = False
            if email and SalesProspect.query.filter(db.func.lower(SalesProspect.email) == email).first():
                duplicate = True
            if not duplicate and SalesProspect.query.filter(
                db.func.lower(SalesProspect.organization) == organization.lower(),
                SalesProspect.division == division
            ).first():
                duplicate = True
            if duplicate:
                skipped += 1
                continue
            db.session.add(SalesProspect(
                division=division,
                organization=organization,
                contact_name=(row.get("contact_name") or "").strip(),
                email=email,
                website=(row.get("website") or "").strip(),
                location=(row.get("location") or "").strip(),
                source_url=source_url,
                research_notes=(row.get("research_notes") or "").strip(),
                consent_status="UNKNOWN",
                consent_evidence="",
            ))
            added += 1
        db.session.commit()
        audit("Sales prospects imported", f"{added} added; {skipped} skipped; permission defaulted to UNKNOWN")
        flash(f"Imported {added} prospects. Skipped {skipped} invalid or duplicate rows. All imported contacts are UNKNOWN permission; no email was sent.", "success")
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        db.session.rollback()
        flash(f"Could not import CSV: {exc}", "error")
    return redirect(url_for("sales_intelligence"))


@app.route("/sales-intelligence/<int:prospect_id>/draft", methods=["POST"])
@admin_required
def create_sales_email_draft(prospect_id):
    prospect = db.get_or_404(SalesProspect, prospect_id)
    if prospect.consent_status != "OPTED_IN":
        flash("Record explicit permission for marketing email, with evidence, before preparing a draft.", "error")
        return redirect(url_for("sales_intelligence"))
    if not prospect.email:
        flash("Add a verified business email address before preparing a draft.", "error")
        return redirect(url_for("sales_intelligence"))
    offers = {
        "Maina-AI": "a practical business workflow and automation assessment",
        "Vanguard Logistics": "a delivery and transport requirements assessment",
        "Marketing": "a digital marketing needs assessment",
        "Subsidiary Portfolio": "a discussion about potential business partnerships"
    }
    offer = offers.get(prospect.division, "a business needs discussion")
    greeting = ("Hello " + prospect.contact_name + ",") if prospect.contact_name else "Hello,"
    subject = prospect.organization + " - " + prospect.division + " enquiry"
    body = (
        greeting + "\n\n"
        + "I am contacting you on behalf of Vanman regarding " + offer + ". "
        + "We are learning about your organisation needs before suggesting any service.\n\n"
        + "Would you be open to a short conversation about whether this could be relevant to "
        + prospect.organization + "? I can share a brief overview if you are interested.\n\n"
        + "Regards,\nVanman\nBUILDING OPPORTUNITY. DELIVERING EXCELLENCE.\n\n"
        + "If you do not wish to receive further marketing messages, reply STOP."
    )
    db.session.add(SalesEmailDraft(prospect_id=prospect.id, subject=subject, body=body))
    db.session.commit()
    audit("Sales email draft prepared", f"Prospect #{prospect.id}; not sent")
    flash("Email draft prepared for review. It has NOT been sent.", "success")
    return redirect(url_for("sales_intelligence"))

@app.route("/sales-intelligence/<int:prospect_id>/permission", methods=["POST"])
@admin_required
def update_prospect_permission(prospect_id):
    prospect = db.get_or_404(SalesProspect, prospect_id)
    permission = request.form.get("consent_status", "").strip().upper()
    evidence = request.form.get("consent_evidence", "").strip()
    if permission not in ("UNKNOWN", "OPTED_IN", "OPTED_OUT"):
        flash("Invalid permission status.", "error")
    elif permission == "OPTED_IN" and not evidence:
        flash("Permission evidence is required before marking OPTED_IN.", "error")
    else:
        prospect.consent_status = permission
        prospect.consent_evidence = evidence
        if permission == "OPTED_OUT":
            from sales_suite import EmailSuppression
            normalized_email = (prospect.email or "").strip().lower()
            if normalized_email and not EmailSuppression.query.filter_by(email=normalized_email).first():
                db.session.add(EmailSuppression(email=normalized_email, reason="Marked opted out by administrator"))
        prospect.consent_recorded_at = utcnow() if permission == "OPTED_IN" else None
        db.session.commit()
        audit("Prospect permission updated", f"Prospect #{prospect.id}: {permission}")
        flash("Contact permission record updated.", "success")
    return redirect(url_for("sales_intelligence"))


@app.route("/owner")
@login_required
def owner_control_centre():
    owner_name = os.environ.get("OWNER_USERNAME", "").strip().casefold()
    if not owner_name or current_user.role != "admin" or current_user.username.casefold() != owner_name:
        abort(404)
    from sales_suite import SalesActivity, EmailEvent, EmailSuppression, GmailConnection
    s = summary()
    divisions_list = ["Maina-AI", "Vanguard Logistics", "Marketing", "Subsidiary Portfolio"]
    pipeline = {stage: SalesProspect.query.filter_by(sales_stage=stage).count()
                for stage in ("NEW", "RESEARCHED", "QUALIFIED", "CONTACTED", "REPLIED", "MEETING", "PROPOSAL", "WON", "LOST")}
    division_stats = [{
        "name": division,
        "prospects": SalesProspect.query.filter_by(division=division).count(),
        "orders": Order.query.filter_by(pillar=division).count(),
        "requests": ServiceRequest.query.filter_by(division=division).count(),
        "verified_orders": Order.query.filter_by(pillar=division, payment_status="VERIFIED").count(),
        "verified_service_revenue": db.session.query(func.coalesce(func.sum(ServiceQuote.amount_kes), 0))
            .join(ServiceRequest, ServiceQuote.request_id == ServiceRequest.id)
            .filter(ServiceRequest.division == division, ServiceQuote.status == "PAID").scalar() or Decimal("0"),
    } for division in divisions_list]
    # Customer portal and fulfilment metrics come from their own operational records.
    # Only quotes explicitly marked PAID count as customer-service receipts.
    customer_accounts_total = CustomerAccount.query.count()
    customer_accounts_active = CustomerAccount.query.filter_by(active=True).count()
    open_service_requests = ServiceRequest.query.filter(
        ServiceRequest.status.notin_(("COMPLETED", "DECLINED"))).count()
    completed_service_requests = ServiceRequest.query.filter_by(status="COMPLETED").count()
    paid_service_quotes = ServiceQuote.query.filter_by(status="PAID").all()
    unpaid_service_quotes = ServiceQuote.query.filter_by(status="UNPAID").all()
    paid_service_revenue = sum((q.amount_kes for q in paid_service_quotes), Decimal("0"))
    outstanding_service_quotes = sum((q.amount_kes for q in unpaid_service_quotes), Decimal("0"))
    pending_manual_payment_reviews = ManualMpesaSubmission.query.filter_by(status="PENDING").count()
    active_deliveries = ServiceDelivery.query.filter(
        ServiceDelivery.status.in_(("QUEUED", "IN_PROGRESS"))).count()
    failed_automatic_jobs = AutomaticDeliveryJob.query.filter_by(status="FAILED").count()
    unread_customer_messages = CustomerChatMessage.query.filter_by(
        sender_type="CUSTOMER", is_read=False).count()
    provider_names = ["AI_API_BASE_URL", "AI_API_KEY", "AI_MODEL", "GMAIL_OAUTH_CLIENT_JSON",
                      "GMAIL_OAUTH_REDIRECT_URI", "GMAIL_TOKEN_ENCRYPTION_KEY", "MPESA_CONSUMER_KEY",
                      "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY", "MPESA_ENV"]
    provider_checks = [{"name": name, "configured": bool(os.environ.get(name, "").strip())} for name in provider_names]
    try:
        db.session.execute(text("SELECT 1"))
        database_ok = True
    except Exception:
        db.session.rollback()
        database_ok = False
    return render_template(
        "owner_control_centre.html", s=s, divisions=division_stats, pipeline=pipeline,
        recent_orders=Order.query.order_by(Order.created_at.desc()).limit(10).all(),
        recent_requests=ServiceRequest.query.order_by(ServiceRequest.created_at.desc()).limit(10).all(),
        recent_prospects=SalesProspect.query.order_by(SalesProspect.created_at.desc()).limit(10).all(),
        recent_expenses=Expense.query.order_by(Expense.created_at.desc()).limit(10).all(),
        recent_activity=AuditLog.query.order_by(AuditLog.created_at.desc()).limit(20).all(),
        sales_activity=SalesActivity.query.order_by(SalesActivity.created_at.desc()).limit(10).all(),
        users=User.query.order_by(User.created_at.desc()).all(), provider_checks=provider_checks,
        database_ok=database_ok, total_requests=ServiceRequest.query.count(),
        total_prospects=SalesProspect.query.count(), total_drafts=SalesEmailDraft.query.count(),
        total_email_events=EmailEvent.query.count(), total_suppressions=EmailSuppression.query.count(),
        gmail_connections=GmailConnection.query.count(), active_users=User.query.filter_by(active=True).count(),
        customer_accounts_total=customer_accounts_total, customer_accounts_active=customer_accounts_active,
        open_service_requests=open_service_requests, completed_service_requests=completed_service_requests,
        paid_service_quote_count=len(paid_service_quotes), paid_service_revenue=paid_service_revenue,
        unpaid_service_quote_count=len(unpaid_service_quotes), outstanding_service_quotes=outstanding_service_quotes,
        pending_manual_payment_reviews=pending_manual_payment_reviews, active_deliveries=active_deliveries,
        failed_automatic_jobs=failed_automatic_jobs, unread_customer_messages=unread_customer_messages,
    )


@app.route("/admin/system-check")
@admin_required
def system_check():
    groups = [
        ("Maina-AI", ["AI_API_BASE_URL", "AI_API_KEY", "AI_MODEL"]),
        ("Gmail", ["GMAIL_OAUTH_CLIENT_JSON", "GMAIL_OAUTH_REDIRECT_URI", "GMAIL_TOKEN_ENCRYPTION_KEY"]),
        ("M-Pesa", ["MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY", "MPESA_ENV"]),
        ("Manual M-Pesa Send Money", ["VANMAN_MANUAL_MPESA_NUMBER"]),
        ("Security", ["SECRET_KEY", "SALES_UNSUBSCRIBE_SECRET"]),
        ("Owner access", ["OWNER_USERNAME"]),
    ]
    checks = []
    for group, names in groups:
        items = [{"name": name, "configured": bool(os.environ.get(name, "").strip())} for name in names]
        checks.append({"group": group, "items": items, "ready": all(item["configured"] for item in items)})
    try:
        db.session.execute(text("SELECT 1"))
        database_ok = True
    except Exception:
        db.session.rollback()
        database_ok = False
    return render_template("system_check.html", checks=checks, database_ok=database_ok)

from sales_suite import sales_suite
app.register_blueprint(sales_suite)
from automatic_services import automatic_services
app.register_blueprint(automatic_services)
from business_os import business_os
app.register_blueprint(business_os)
from saas_workspace import saas_workspace
app.register_blueprint(saas_workspace)


with app.app_context():
    db.create_all()
    _sync_configured_admin()
    initialise_research_store()
    # Additive schema migration: create_all does not add columns to existing tables.
    # Legacy email-verification columns are no longer read or written. Existing
    # installations may retain those unused columns; this change does not drop them.
    request_columns = {column["name"] for column in inspect(db.engine).get_columns("service_request")}
    request_additions = {
        "reference_code": "VARCHAR(40)",
        "urgency": "VARCHAR(20) NOT NULL DEFAULT 'NORMAL'",
        "assigned_staff": "VARCHAR(120) NOT NULL DEFAULT ''",
        "updated_at": "TIMESTAMP",
    }
    for column_name, sql_type in request_additions.items():
        if column_name not in request_columns:
            db.session.execute(text("ALTER TABLE service_request ADD COLUMN " + column_name + " " + sql_type))
            db.session.commit()
    prospect_columns = {column["name"] for column in inspect(db.engine).get_columns("sales_prospect")}
    if "sales_stage" not in prospect_columns:
        db.session.execute(text("ALTER TABLE sales_prospect ADD COLUMN sales_stage VARCHAR(30) NOT NULL DEFAULT 'NEW'"))
        db.session.commit()


# Optional no-extra-service fulfilment runner. Disabled unless explicitly enabled.
_inline_delivery_start_lock = threading.Lock()
_inline_delivery_started = False


def _start_inline_delivery_worker():
    """Start one durable-queue consumer thread in this web process."""
    global _inline_delivery_started
    if os.environ.get("VANMAN_INLINE_DELIVERY_WORKER", "").strip() != "1":
        return
    with _inline_delivery_start_lock:
        if _inline_delivery_started:
            return
        _inline_delivery_started = True

        def _run():
            try:
                from automatic_delivery_worker import run_worker
                run_worker()
            except Exception:
                app.logger.exception("Inline automatic-delivery worker stopped")

        thread = threading.Thread(
            target=_run, name="vanman-inline-delivery", daemon=True
        )
        thread.start()


@app.before_request
def _ensure_inline_delivery_worker():
    # Starting on the first web request avoids running a thread during build,
    # migrations, CLI commands, or a preloaded Gunicorn master process.
    _start_inline_delivery_worker()


# Transitional same-domain mount for the V2 workspace application.
# Keep this opt-in until Supabase Auth, billing, webhook delivery and account
# linking have been verified on the main Render service.
if os.environ.get("VANMAN_ENABLE_V2_WORKSPACE", "").strip() == "1":
    from werkzeug.middleware.dispatcher import DispatcherMiddleware
    from vanman_v2.app import app as vanman_workspace_app

    # V2 uses Supabase Auth and must not overwrite the legacy Flask session
    # cookie. Restrict its cookie to its mounted path.
    vanman_workspace_app.config.update(
        SESSION_COOKIE_NAME="vanman_workspace_session",
        SESSION_COOKIE_PATH="/workspace",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=(
            os.environ.get("COOKIE_SECURE", "1") == "1"
            or os.environ.get("RENDER", "").lower() == "true"
        ),
    )
    app.wsgi_app = DispatcherMiddleware(
        app.wsgi_app,
        {"/workspace": vanman_workspace_app},
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
