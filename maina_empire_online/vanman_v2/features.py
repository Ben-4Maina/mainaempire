"""Workspace collaboration, private files, subscription entitlements and public API."""
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import wraps
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template_string, request, send_file, session, url_for
from markupsafe import escape
from werkzeug.utils import secure_filename
from sqlalchemy import text

from vanman_v2.entitlements import product_key_for_suite_path, workspace_billing_grants_access
from vanman_v2.feature_catalog import FEATURE_BY_KEY, features_for_tier, tier_includes
from vanman_v2.workspace_access import minimum_plan_for_product, plan_includes
from vanman_v2.role_permissions import ROLE_LABELS, assignable_roles, role_has_permission

bp = Blueprint("vanman_features", __name__)

def product_gate_for_path(path):
    """Map authenticated product workspace routes to their purchase entitlement."""
    # Credential inspection/revocation remains available after expiry for
    # security cleanup; creation is still owner/admin-only and paid-gated.
    if path == "/app/developer/keys" or path.startswith("/app/developer/keys/"):
        return None
    gates = {
        "/app/crm": "crm",
        "/app/desk": "supportbot-ai",
        "/app/analytics": "profitpilot-ai",
        "/app/forecast": "profitpilot-ai",
        # Shared workspace utilities are available to customers with any one
        # of the five approved product subscriptions or a paid workspace tier.
        "/app/developer": "connect-developer",
        "/app/developer/apps": "connect-developer",
        "/app/developer/keys": "connect-developer",
        "/app/developer/docs": "connect-developer",
        "/app/files": "desk-cloud",
    }
    if path in gates:
        return gates[path]
    if path.startswith("/app/crm/"):
        return "crm"
    if path.startswith("/app/desk/"):
        return "supportbot-ai"
    if path.startswith("/app/analytics/"):
        return "profitpilot-ai"
    if path.startswith("/app/developer/"):
        return "connect-developer"
    if path.startswith("/app/files/"):
        return "desk-cloud"
    return product_key_for_suite_path(path)

TIERED_ROUTE_FEATURES = {
    "/app/analytics": "financial_dashboards",
    "/app/team": "team_management",
    "/app/forecast": "cashflow_scenarios",
    "/app/developer": "headless_api",
    "/app/developer/apps": "headless_api",
    "/app/developer/docs": "headless_api",
}


def tiered_feature_for_path(path):
    """Resolve only the advanced routes with a paid workspace-tier minimum."""
    value = str(path or "").rstrip("/")
    # API-key inspection and revocation remain available for security cleanup
    # even after a subscription expires; key creation has its own owner gate.
    if value == "/app/developer/keys" or value.startswith("/app/developer/keys/"):
        return None
    for prefix, feature_key in TIERED_ROUTE_FEATURES.items():
        if value == prefix or value.startswith(prefix + "/"):
            return feature_key
    return None


BUCKET = "vanman-workspace-files"
MAX_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_MIME = {
    "application/pdf", "image/png", "image/jpeg", "text/plain", "text/csv",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".docx", ".xlsx"}

def register(app, h):
    current_user = h["current_user"]
    require_login = h["require_login"]
    workspace = h["workspace"]
    ensure_workspace = h["ensure_workspace"]
    user_db = h["user_db"]
    page = h["page"]
    engine = h["engine"]
    paystack = h["paystack"]
    auth_configured = h["configured"]

    from vanman_v2.subscription_plans import PLANS, PLAN_ORDER, PRODUCTS, get_plan, product_features
    from vanman_v2.feature_catalog import FEATURES

    @bp.get("/plans")
    def public_plan_comparison():
        return page("Vanman Business OS plans", """<style>
        .plan-intro{max-width:760px}
        .plan-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,245px),1fr));gap:16px;margin:26px 0 30px;align-items:stretch}
        .plan-card{position:relative;display:flex;flex-direction:column;min-width:0;background:linear-gradient(155deg,#121e30,#0b1320);border:1px solid #2a3a53;border-radius:18px;padding:23px;color:#f3f7ff;box-shadow:0 16px 38px #0004}
        .plan-card.featured{border:1px solid #6d91ff;box-shadow:0 16px 42px #285bd633;transform:translateY(-4px)}
        .plan-popular{display:inline-flex;align-self:flex-start;border:1px solid #6d91ff;background:#1b3157;color:#cbdcff;border-radius:999px;padding:5px 9px;font-size:10px;font-weight:850;letter-spacing:.08em;margin-bottom:12px}
        .plan-card h2{font-size:23px;letter-spacing:-.035em;margin:7px 0}
        .plan-card .eyebrow{color:#91b4ff}
        .plan-price{font-size:clamp(27px,3vw,34px);font-weight:850;letter-spacing:-.045em;margin:12px 0;color:#fff}
        .plan-price small{font-size:12px;font-weight:600;letter-spacing:0;color:#9eacc2}
        .plan-card p{color:#aebbd0;line-height:1.6;min-height:72px}
        .plan-card ul{padding-left:19px;color:#c7d2e4;line-height:1.75;margin:8px 0 22px;flex:1}
        .plan-card li::marker{color:#79a6ff}
        .plan-card .button{display:flex;justify-content:center;align-items:center;min-height:46px}
        .plan-card .button.secondary{background:#16243a;color:#e7efff;border:1px solid #3b4e6c}
        .plan-matrix{background:#0d1726;border:1px solid #273750;border-radius:17px;padding:20px;margin:20px 0}
        .plan-matrix .row{border-bottom:1px solid #243249;padding:12px 0}
        .plan-matrix .row:last-child{border-bottom:0}
        .plan-note{background:#101b2c;border:1px solid #31425d;border-radius:14px;padding:17px;color:#c3d0e4;margin-top:18px}
        @media(max-width:720px){.plan-card.featured{transform:none}.plan-card p{min-height:0}}
        </style>
        <div class=heading><div class=plan-intro><div class=eyebrow>VANMAN BUSINESS OS · SUBSCRIPTION PLANS</div><h1>Choose the operating level that fits your business</h1><p class=muted>One connected workspace. Clear plan boundaries. Upgrade as your organisation and operating needs grow.</p></div></div>
        <div class=plan-grid>{% for key in plan_order %}{% set plan=plans[key] %}<article class="plan-card {% if key=='growth' %}featured{% endif %}">
        {% if key=='growth' %}<span class=plan-popular>RECOMMENDED FOR GROWING TEAMS</span>{% endif %}
        <div class=eyebrow>{{ plan.position }}</div><h2>{{ plan.name }}</h2><div class=plan-price data-usd-price="{{ plan.price_usd if plan.price_usd else '' }}">{% if plan.price_usd %}${{ '{:,.0f}'.format(plan.price_usd) }} <small>/ month</small>{% else %}Custom{% endif %}</div><p>{{ plan.description }}</p><ul>{% for item in plan.shared %}<li>{{ item }}</li>{% endfor %}</ul>
        <a class="button {% if key!='growth' %}secondary{% endif %} full" href="{{ url_for('signup', next='/app/plan?selected_plan=' ~ key) }}">{{ 'Request Enterprise quote' if key=='enterprise' else 'Select ' ~ plan.name ~ ' & continue to checkout' }}</a></article>{% endfor %}</div>
        <section class=plan-matrix><div class=eyebrow>VANMAN ONE CAPABILITY MATRIX</div><h2>Know what is included before you subscribe</h2><p class=muted>Available means the capability is implemented. Planned means it is not yet enabled for customer use. Access is enforced by the server against your paid plan.</p>
        {% for item in feature_catalog %}<div class=row><div><strong>{{ item.name }}</strong><small>{{ item.category }} · {{ item.min_tier|title }} tier · {{ item.status|title }}</small></div><span class=status>{% if item.status != 'available' %}Planned · {{ item.min_tier|title }}+{% else %}Available · {{ item.min_tier|title }}+{% endif %}</span></div>{% endfor %}</section>
        <section class=plan-note><strong>PAYSTACK PAYMENT REQUIRED BEFORE DASHBOARD ACCESS</strong><p>Every new workspace must choose a paid plan and complete secure Paystack checkout. Creating an account alone does not unlock the business dashboard. Vanman verifies the signed Paystack webhook and matching payment amount on the server; only a confirmed successful payment activates the subscription and unlocks the workspace. Failed, abandoned or pending payments do not grant paid access. Your account and business records remain available for billing, security and export.</p><p>Legacy individual product subscriptions, where applicable, grant access only to their purchased product and do not unlock the full workspace dashboard.</p></section>
        <script>(function(){var region=(navigator.language||'en-US').split('-').pop().toUpperCase();var currencies={KE:'KES',US:'USD',GB:'GBP',IE:'EUR',DE:'EUR',FR:'EUR',IT:'EUR',ES:'EUR',NL:'EUR',BE:'EUR',PT:'EUR',AT:'EUR',FI:'EUR',GR:'EUR',CA:'CAD',AU:'AUD',NZ:'NZD',IN:'INR',NG:'NGN',ZA:'ZAR',UG:'UGX',TZ:'TZS',RW:'RWF',GH:'GHS',AE:'AED',SA:'SAR',CH:'CHF',JP:'JPY',SG:'SGD',HK:'HKD',BR:'BRL',MX:'MXN'};var currency=currencies[region]||'USD';if(currency==='USD')return;var nodes=Array.from(document.querySelectorAll('[data-usd-price]')).filter(function(n){return n.dataset.usdPrice;});if(!nodes.length)return;fetch('https://api.frankfurter.app/latest?from=USD&to='+encodeURIComponent(currency)).then(function(r){if(!r.ok)throw Error('rate unavailable');return r.json();}).then(function(data){var rate=data.rates&&data.rates[currency];if(!Number.isFinite(rate))throw Error('rate unavailable');nodes.forEach(function(n){n.textContent=new Intl.NumberFormat(navigator.language||'en-US',{style:'currency',currency:currency,maximumFractionDigits:2}).format(Number(n.dataset.usdPrice)*rate)+' / month';});}).catch(function(){});})();</script>
        """, plans=PLANS, plan_order=PLAN_ORDER, products=PRODUCTS, product_features=product_features, feature_catalog=FEATURES)

    @bp.get("/app/plan")
    @require_login
    def plan_center():
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            plan_key = conn.execute(text("select plan_key from public.v2_workspaces where id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one()
            active = [dict(row) for row in conn.execute(text("""
                select s.status,s.billing_cycle,s.starts_at,s.ends_at
                from public.v2_subscriptions s join public.v2_products p on p.id=s.product_id
                where s.workspace_id=cast(:w as uuid) and s.status='active'
                  and (s.starts_at is null or s.starts_at<=now())
                  and (s.ends_at is null or s.ends_at>now())
                order by p.display_order
            """), {"w": w["id"]}).mappings()]
            usage = {
                "Contacts": conn.execute(text("select count(*) from public.v2_crm_contacts where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
                "Deals": conn.execute(text("select count(*) from public.v2_crm_deals where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
                "Support tickets": conn.execute(text("select count(*) from public.v2_desk_tickets where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
                "Product workspace records": conn.execute(text("select count(*) from public.v2_suite_records where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
                "Private files": conn.execute(text("select count(*) from public.v2_files where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
                "Team members": conn.execute(text("select count(*) from public.v2_workspace_members where workspace_id=cast(:w as uuid)"), {"w": w["id"]}).scalar_one(),
            }
        # Billing and custom plan-feature ledgers are server-only tables. Keep
        # their reads on the privileged server connection, always workspace-scoped.
        with engine().connect() as conn:
            billing = conn.execute(text("""select s.plan_key,s.status,s.amount_kes,s.current_period_start,s.current_period_end,
                s.grace_ends_at,s.cancel_at_period_end,s.paystack_subscription_code,s.last_payment_reference,
                checkout.paid_at as last_paid_at
                from public.v2_workspace_billing_subscriptions s
                left join public.v2_workspace_billing_checkouts checkout
                  on checkout.provider_reference=s.last_payment_reference
                where s.workspace_id=cast(:w as uuid)"""),
                {"w": w["id"]}).mappings().first()
            payment_history = [dict(x) for x in conn.execute(text("""
                select provider_reference,plan_key,amount_kes,status,paid_at,created_at
                from public.v2_workspace_billing_checkouts
                where workspace_id=cast(:w as uuid) and paid_at is not null
                order by paid_at desc limit 24
            """), {"w": w["id"]}).mappings()]
            custom = [dict(x) for x in conn.execute(text("""
                select product_key,feature_name,created_at
                from public.v2_workspace_plan_features
                where workspace_id=cast(:w as uuid) and revoked_at is null
                order by product_key,created_at
            """), {"w": w["id"]}).mappings()]
        plan = get_plan(plan_key)
        feature_catalog = features_for_tier(plan_key)
        billing = dict(billing) if billing else None
        selected_plan = str(request.args.get("selected_plan") or "").strip().lower()
        if selected_plan not in ("starter", "growth", "scale", "enterprise"):
            selected_plan = ""
        selected_plan_details = get_plan(selected_plan) if selected_plan else None
        return page("My Plan & Features", """<div class=heading><div><div class=eyebrow>YOUR WORKSPACE SUBSCRIPTION</div><h1>My Plan &amp; Features</h1><p class=muted>{{ w.name }} · Your package, active product access and included capabilities.</p></div><span class=role>{{ plan.name }}</span></div>
        {% if selected_plan_details %}<section class=panel style="border-color:#6d91ff!important"><div class=eyebrow>YOUR SELECTED PLAN</div><h2>{{ selected_plan_details.name }}{% if selected_plan_details.price_usd %} · ${{ '{:,.0f}'.format(selected_plan_details.price_usd) }} / month{% else %} · Custom quotation{% endif %}</h2><p class=muted>{% if selected_plan == 'enterprise' %}Your Enterprise selection is saved for this visit. Request a custom quotation; no price or payment will be invented.{% else %}You selected this plan before creating or signing in to your account. Review the details, then continue to secure Paystack checkout below.{% endif %}</p></section>{% endif %}
        <div class=split><section class=panel><div class=eyebrow>CURRENT WORKSPACE PLAN</div><h2>{{ plan.name }}</h2><div class=price>{% if plan.price_usd %}${{ '{:,.0f}'.format(plan.price_usd) }} / month{% else %}Custom agreement{% endif %}</div><p class=muted>{{ plan.description }}</p><a class=button href="{{ url_for('vanman_features.public_plan_comparison') }}">Compare plans</a></section>
        <section class=panel><h2>Workspace usage</h2>{% for label,value in usage.items() %}<div class=row><strong>{{ label }}</strong><span class=status>{{ value }}</span></div>{% endfor %}<p class=brief>These are live record counts, not enforced billing quotas.</p></section></div>
        <section class=panel><div class=eyebrow>WORKSPACE RECURRING BILLING</div><h2>Workspace plan payment</h2>
        {% if billing %}<div class=row><div><strong>{{ billing.plan_key|title }} · KSh {{ '{:,.0f}'.format(billing.amount_kes) }} / month</strong><small>Status: {{ billing.status|replace('_',' ')|title }} · {% if billing.last_paid_at %}Last payment confirmed {{ billing.last_paid_at.strftime('%d %b %Y, %H:%M UTC') }} · {% endif %}{% if billing.current_period_end %}Paid access through {{ billing.current_period_end.strftime('%d %b %Y, %H:%M UTC') }}{% endif %}</small></div><span class=status>{{ 'Cancellation scheduled' if billing.cancel_at_period_end else billing.status|title }}</span></div>
        {% if billing.grace_ends_at %}<p class=brief>Payment issue grace period ends {{ billing.grace_ends_at.strftime('%d %b %Y, %H:%M') }}. Update the payment method to retain paid access.</p>{% endif %}
        {% if billing.paystack_subscription_code %}<form method=post action="{{ url_for('vanman_features.workspace_plan_manage_link') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button secondary">Manage subscription or update card with Paystack</button></form>{% endif %}
        {% if payment_history %}<div class=panel><h3>Confirmed payment history</h3><p class=brief>Each successful payment remains recorded here after paid access expires.</p><div style="overflow-x:auto"><table class=table><thead><tr><th>Paid at (UTC)</th><th>Plan</th><th>Amount</th><th>Reference</th></tr></thead><tbody>{% for payment in payment_history %}<tr><td>{{ payment.paid_at.strftime('%d %b %Y, %H:%M') }}</td><td>{{ payment.plan_key|title }}</td><td>KSh {{ '{:,.2f}'.format(payment.amount_kes) }}</td><td>{{ payment.provider_reference }}</td></tr>{% endfor %}</tbody></table></div></div>{% endif %}
        {% else %}<p class=muted>No paid workspace plan is active. Choose a monthly tier below.</p>{% endif %}
        <div class=split>{% for key in ['starter','growth','scale'] %}<form method=post action="{{ url_for('vanman_features.workspace_plan_checkout') }}" class=card data-plan-checkout {% if selected_plan == key %}style="border-color:#6d91ff!important;box-shadow:0 0 0 1px #6d91ff!important"{% endif %}><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=plan_key value="{{ key }}"><strong>{{ key|title }}{% if selected_plan == key %} · SELECTED{% endif %}</strong><div class=price>${{ '{:,.0f}'.format(plans[key].price_usd) }} <small>/ month</small></div><label class=field>Payment method<select name=channel class=plan-payment-channel><option value=card>Visa / Mastercard · Paystack</option><option value=mpesa>M-PESA · STK Push</option></select></label><label class=field data-plan-phone-label hidden>M-PESA phone number<input name=phone type=tel inputmode=numeric autocomplete=tel placeholder=0712345678 pattern="(?:\\+?254|0)?[17][0-9]{8}" maxlength=13 disabled></label><p class=brief data-plan-payment-note>Card checkout supports recurring monthly billing.</p><button class='button full' data-plan-submit>Continue to checkout</button></form>{% endfor %}</div><script>(function(){document.querySelectorAll('[data-plan-checkout]').forEach(function(form){const method=form.querySelector('.plan-payment-channel'),phoneLabel=form.querySelector('[data-plan-phone-label]'),phone=form.querySelector('[name=phone]'),note=form.querySelector('[data-plan-payment-note]'),button=form.querySelector('[data-plan-submit]');function update(){const mpesa=method.value==='mpesa';phoneLabel.hidden=!mpesa;phone.disabled=!mpesa;phone.required=mpesa;note.textContent=mpesa?'One-time M-PESA payment. Your monthly access starts only after Paystack confirms payment; renew manually each month.':'Card checkout supports recurring monthly billing.';button.textContent='Continue to checkout';}method.addEventListener('change',update);update();});})();</script>
        {% if selected_plan == 'enterprise' %}<div class=card><strong>Enterprise quotation</strong><p class=muted>Enterprise pricing and billing terms are agreed after a requirements review. Contact Vanman before payment.</p><a class=button href="mailto:vanmanltd052@gmail.com?subject=Vanman%20Enterprise%20quotation">Request Enterprise quotation</a></div>{% endif %}
        <p class=muted>Recurring billing uses a reusable card authorization through Paystack. M-Pesa remains available for one-time payments/manual renewals. Enterprise is quoted separately. Existing individual product subscriptions are not changed by this workspace plan.</p></section>
        <section class=panel><h2>Existing subscription access records</h2>{% for item in active %}<div class=row><div><strong>Existing module access</strong><small>{{ item.billing_cycle }} · {% if item.ends_at %}valid until {{ item.ends_at.strftime('%d %b %Y') }}{% else %}No expiry recorded{% endif %}</small></div><span class=status>Active</span></div>{% else %}<p class=muted>No active legacy subscription access records are recorded for this workspace.</p>{% endfor %}</section>
        <section class=panel><h2>Features included in {{ plan.name }}</h2><p class=muted>Shared workspace capabilities</p><ul>{% for item in plan.shared %}<li>{{ item }}</li>{% endfor %}</ul></section>
        <section class=panel><h2>Vanman One feature access</h2><p class=muted>Access is determined by your paid tier. Planned items are not yet enabled even if listed in your tier.</p>{% for item in feature_catalog %}<div class=row><div><strong>{{ item.name }}</strong><small>{{ item.category }} · {{ item.min_tier|title }} tier · {{ item.status|title }}</small></div><span class=status>{% if not item.included %}Upgrade required{% elif item.status != 'available' %}Planned{% else %}Included{% endif %}</span></div>{% endfor %}</section>

        <section class=panel><h2>Additional features assigned to this workspace</h2>{% for item in custom %}<div class=row><div><strong>{{ item.feature_name }}</strong><small>{{ item.product_key|replace('_',' ')|title }} · Added {{ item.created_at.strftime('%d %b %Y') }}</small></div><span class=status>Owner added</span></div>{% else %}<p class=muted>No custom features have been assigned by the Vanman owner.</p>{% endfor %}</section>
        <section class='panel warning'><p class=muted>Workspace-tier product access is enabled only after Paystack's signed confirmation activates the workspace billing record. Individual product subscriptions also continue to grant access. Some advanced capabilities still require their own connected provider.</p></section>
        """, w=w, plan=plan, usage=usage, active=active, products=PRODUCTS, product_features=product_features, custom=custom, plans=PLANS, billing=billing, payment_history=payment_history, feature_catalog=feature_catalog, selected_plan=selected_plan, selected_plan_details=selected_plan_details)

    @bp.post("/app/plan/checkout")
    @require_login
    def workspace_plan_checkout():
        user = current_user()
        w = workspace(user)
        if w.get("role") not in ("owner", "admin"):
            abort(403)
        # Never create a second recurring charge while this workspace already
        # has a paid period or an active grace period. Customers manage the
        # existing subscription through Paystack before starting another plan.
        with engine().connect() as conn:
            current = conn.execute(text("""
                select status,
                    (current_period_end is null or current_period_end > now()) as period_open,
                    (grace_ends_at is not null and grace_ends_at > now()) as grace_open
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": w["id"]}).mappings().first()
        if current and workspace_billing_grants_access(
            current["status"], current["period_open"], current["grace_open"]
        ):
            flash("This workspace already has a current subscription. Manage the existing subscription first to avoid duplicate recurring charges.", "error")
            return redirect(url_for("vanman_features.plan_center"))
        plan_key = (request.form.get("plan_key") or "").strip().lower()
        if plan_key not in ("starter", "growth", "scale"):
            abort(400)
        plan = PLANS[plan_key]
        channel = (request.form.get("channel") or "card").strip().lower()
        if channel not in ("card", "mpesa"):
            abort(400)
        digits = ""
        if channel == "mpesa":
            digits = re.sub(r"\D", "", request.form.get("phone", ""))
            if len(digits) == 10 and digits.startswith("0"):
                digits = "254" + digits[1:]
            elif len(digits) == 9 and digits[0] in ("1", "7"):
                digits = "254" + digits
            if not re.fullmatch(r"254[17]\d{8}", digits):
                flash("Enter a valid Kenyan M-PESA number, such as 0712345678.", "error")
                return redirect(url_for("vanman_features.plan_center", selected_plan=plan_key))
        plan_code = os.getenv("PAYSTACK_PLAN_" + plan_key.upper(), "").strip()
        if channel == "card" and not plan_code:
            flash("This recurring card plan is not ready for checkout yet. Vanman must configure its Paystack plan code first.", "error")
            return redirect(url_for("vanman_features.plan_center", selected_plan=plan_key))
        reference = "VWS" + secrets.token_hex(12).upper()
        amount = int(plan["price_kes"])
        with engine().begin() as conn:
            conn.execute(text("""insert into public.v2_workspace_billing_checkouts
                (provider_reference,workspace_id,user_id,plan_key,amount_kes,currency,status,customer_email,paystack_plan_code)
                values(:ref,cast(:w as uuid),cast(:u as uuid),:plan,:amount,'KES','initiated',:email,:code)"""),
                {"ref": reference, "w": w["id"], "u": user["id"], "plan": plan_key,
                 "amount": amount, "email": user.get("email", "").lower(),
                 "code": plan_code if channel == "card" else ""})
        try:
            metadata = {"billing_type": "workspace_tier", "workspace_id": w["id"],
                        "plan_key": plan_key, "plan_amount_kes": amount}
            if channel == "card":
                callback = url_for("vanman_features.plan_payment_return", _external=True)
                result = paystack("transaction/initialize", {
                    "email": user["email"], "amount": amount * 100, "currency": "KES",
                    "reference": reference, "plan": plan_code, "callback_url": callback,
                    "metadata": metadata
                })
                auth_url = result.get("authorization_url")
                if not auth_url:
                    raise RuntimeError("Paystack did not return a secure checkout URL.")
                display = ""
            else:
                result = paystack("charge", {
                    "email": user["email"], "amount": amount * 100, "currency": "KES",
                    "reference": reference,
                    "mobile_money": {"phone": "+" + digits, "provider": "mpesa"},
                    "metadata": metadata
                })
                auth_url = result.get("authorization_url")
                display = result.get("display_text", "")
            with engine().begin() as conn:
                conn.execute(text("""update public.v2_workspace_billing_checkouts set status='pending',
                    authorization_url=:url,updated_at=now() where provider_reference=:ref and status='initiated'"""),
                    {"url": auth_url, "ref": reference})
            if channel == "card":
                if not auth_url:
                    raise RuntimeError("Paystack did not return a secure checkout URL.")
                return redirect(auth_url)
            # M-PESA is an asynchronous STK Push. Keep the customer on Vanman
            # while Paystack sends the prompt; activation remains webhook-only.
            return redirect(url_for("vanman_features.workspace_mpesa_wait", reference=reference))
        except Exception as exc:
            with engine().begin() as conn:
                conn.execute(text("""update public.v2_workspace_billing_checkouts set status='failed',
                    updated_at=now() where provider_reference=:ref and status='initiated'"""), {"ref": reference})
            current_app.logger.warning("Workspace plan checkout failed ref=%s error=%s", reference, type(exc).__name__)
            flash("Paystack could not start this payment. No workspace plan was activated.", "error")
            return redirect(url_for("vanman_features.plan_center", selected_plan=plan_key))

    @bp.get("/app/plan/payment/<reference>")
    @require_login
    def workspace_mpesa_wait(reference):
        user = current_user()
        w = workspace(user)
        with engine().connect() as conn:
            checkout = conn.execute(text("""
                select provider_reference,plan_key,amount_kes,status,created_at
                from public.v2_workspace_billing_checkouts
                where provider_reference=:ref and workspace_id=cast(:w as uuid)
            """), {"ref": reference, "w": w["id"]}).mappings().first()
        if not checkout:
            abort(404)
        if checkout["status"] == "paid":
            return redirect(url_for("vanman_features.plan_center"))
        return page("Complete M-PESA payment", """<section class=panel>
        <div class=eyebrow>PAYSTACK · M-PESA STK PUSH</div>
        <h1>Check your phone</h1>
        <p class=muted>Paystack has received your M-PESA payment request. If the prompt has arrived, enter your M-PESA PIN to approve it.</p>
        <div class=card><strong>{{ checkout.plan_key|title }} workspace plan</strong>
        <div class=price>KSh {{ '{:,.0f}'.format(checkout.amount_kes) }}</div>
        <p class=muted>Reference: {{ checkout.provider_reference }}</p>
        <p id=payment-state role=status aria-live=polite>Waiting for Paystack confirmation…</p></div>
        <p class=brief>This page updates automatically. Do not submit another payment while this request is pending. Your plan activates only after Paystack verifies the payment.</p>
        <a class=button secondary href="{{ url_for('vanman_features.plan_center') }}">Return to plan page</a>
        </section>
        <script>
        (function(){
          const state=document.getElementById('payment-state');
          const endpoint={{ url_for('vanman_features.workspace_mpesa_status',reference=checkout.provider_reference)|tojson }};
          let elapsed=0,stopped=false;
          async function check(){
            if(stopped)return;
            try{
              const response=await fetch(endpoint,{headers:{'Accept':'application/json'},cache:'no-store'});
              if(!response.ok)throw new Error('status unavailable');
              const result=await response.json();
              if(result.status==='paid'){stopped=true;state.textContent='Payment confirmed. Your workspace plan is active.';window.location.assign({{ url_for('vanman_features.plan_center')|tojson }});return;}
              if(result.status==='failed'){stopped=true;state.textContent='The payment was not completed. Return to the plan page to try again.';return;}
              state.textContent='Waiting for Paystack confirmation…';
            }catch(e){state.textContent='Checking payment status. Keep this page open.';}
            elapsed+=4;
            if(elapsed>=180){stopped=true;state.textContent='The prompt window has ended. Paystack may still be processing the result; refresh your plan page shortly before trying again.';return;}
            window.setTimeout(check,4000);
          }
          check();
        })();
        </script>""", checkout=dict(checkout))

    @bp.get("/app/plan/payment-status/<reference>")
    @require_login
    def workspace_mpesa_status(reference):
        user = current_user()
        w = workspace(user)
        with engine().connect() as conn:
            status = conn.execute(text("""
                select status from public.v2_workspace_billing_checkouts
                where provider_reference=:ref and workspace_id=cast(:w as uuid)
            """), {"ref": reference, "w": w["id"]}).scalar_one_or_none()
        if status is None:
            abort(404)
        return jsonify(status=status)

    @bp.get("/app/plan/payment-return")
    @require_login
    def plan_payment_return():
        flash("Workspace plan payment is being verified. Your plan changes only after Paystack confirms the payment.", "success")
        return redirect(url_for("vanman_features.plan_center"))


    @bp.post("/app/plan/manage")
    @require_login
    def workspace_plan_manage_link():
        user = current_user()
        w = workspace(user)
        if w.get("role") not in ("owner", "admin"):
            abort(403)
        with engine().connect() as conn:
            subscription = conn.execute(text("""
                select paystack_subscription_code
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
                  and status in ('active','past_due','non_renewing')
            """), {"w": w["id"]}).mappings().first()
        code = str((subscription or {}).get("paystack_subscription_code") or "").strip()
        secret = os.getenv("PAYSTACK_SECRET_KEY", "").strip()
        if not code or not secret:
            flash("No manageable Paystack subscription is available for this workspace.", "error")
            return redirect(url_for("vanman_features.plan_center"))
        endpoint = "https://api.paystack.co/subscription/" + urllib.parse.quote(code, safe="") + "/manage/link"
        req = urllib.request.Request(endpoint, headers={"Authorization": "Bearer " + secret},
                                     method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
            link = str(((result.get("data") or {}).get("link")) or "")
            parsed = urllib.parse.urlparse(link)
            if not result.get("status") or parsed.scheme != "https" or parsed.hostname != "paystack.com":
                raise RuntimeError("Paystack did not return a valid subscription management link.")
            return redirect(link)
        except Exception as exc:
            current_app.logger.warning("Paystack subscription management link failed: %s", type(exc).__name__)
            flash("Paystack could not create a subscription management link. Please try again.", "error")
            return redirect(url_for("vanman_features.plan_center"))


    @bp.get("/app/admin/launch-readiness")
    @require_login
    def launch_readiness():
        user = current_user()
        expected = os.getenv("VANMAN_ADMIN_EMAIL", "").strip().casefold()
        if not expected or not hmac.compare_digest(expected, user.get("email", "").casefold()):
            abort(403)

        required_environment = (
            ("Supabase project URL", "SUPABASE_URL"),
            ("Supabase anonymous key", "SUPABASE_ANON_KEY"),
            ("Supabase database connection", "SUPABASE_DB_URL"),
            ("Vanman Intelligence model connection", "GEMINI_API_KEY"),
            ("Paystack API secret", "PAYSTACK_SECRET_KEY"),
            ("Paystack webhook signing secret", "PAYSTACK_WEBHOOK_SECRET"),
            ("Paystack Starter monthly plan", "PAYSTACK_PLAN_STARTER"),
            ("Paystack Growth monthly plan", "PAYSTACK_PLAN_GROWTH"),
            ("Paystack Scale monthly plan", "PAYSTACK_PLAN_SCALE"),
            ("Brevo API key", "BREVO_API_KEY"),
            ("Brevo sender email", "BREVO_SENDER_EMAIL"),
            ("Vanman administrator email", "VANMAN_ADMIN_EMAIL"),
        )
        configured = [
            {"name": label, "present": bool(os.getenv(key, "").strip())}
            for label, key in required_environment
        ]
        operator_checks = (
            ("Recurring card subscription", "Run a Paystack Test Mode checkout and verify signed subscription and renewal webhooks."),
            ("M-Pesa one-time payment", "Complete a supported Paystack test transaction and confirm the final order state."),
            ("Five authenticated product journeys", "Verify create, read, update and persistence in CRM and all four suite products."),
            ("Workspace member isolation", "Verify a member cannot read or change another workspace's records or private files."),
            ("Brevo inbox receipt", "Confirm a real test notification arrives in the intended inbox; provider acceptance alone is insufficient."),
            ("Production backup restore", "Export a fresh backup and restore it into a separate disposable database; never restore over production."),
            ("Security and performance review", "Record the production security and response-time checks before public launch."),
        )
        return page("Owner · Launch readiness", """<div class=heading><div><div class=eyebrow>VANMAN OWNER CONTROLS</div><h1>Launch readiness</h1><p class=muted>Configuration presence and the remaining evidence needed before public launch.</p></div><span class=role>Owner only</span></div>
        <section class=panel><h2>Required configuration</h2><p class=muted>Only presence is shown. Secret values are never displayed. A configured key is not proof that its provider connection or transaction works.</p>
        {% for item in configured %}<div class=row><strong>{{ item.name }}</strong><span class=status>{{ "Configured" if item.present else "Missing" }}</span></div>{% endfor %}
        <p class=brief>{{ configured|selectattr("present")|list|length }} of {{ configured|length }} required settings are present.</p></section>
        <section class=panel><h2>Operator verification still required</h2><p class=muted>Mark these complete only after observing the actual production or provider evidence.</p>
        {% for name,instructions in operator_checks %}<div class=row><div><strong>{{ name }}</strong><small>{{ instructions }}</small></div><span class=status>Evidence required</span></div>{% endfor %}</section>
        <section class='panel warning'><strong>Launch rule:</strong> This dashboard does not run payments, send email, access customer content or create backups. It does not certify launch readiness. Do not launch until required configuration is present and each applicable verification has recorded evidence.</section>
        """, configured=configured, operator_checks=operator_checks)

    @bp.route("/app/admin/plans", methods=["GET", "POST"])
    @require_login
    def owner_plan_management():
        user = current_user()
        expected = os.getenv("VANMAN_ADMIN_EMAIL", "").strip().casefold()
        if not expected or not hmac.compare_digest(expected, user.get("email", "").casefold()):
            abort(403)
        if request.method == "POST":
            workspace_id = request.form.get("workspace_id", "").strip()
            product_key = request.form.get("product_key", "").strip()
            feature_name = request.form.get("feature_name", "").strip()
            if product_key not in PRODUCTS or len(feature_name) < 3 or len(feature_name) > 180:
                flash("Choose a valid product and enter a feature name (3–180 characters).", "error")
                return redirect(url_for("vanman_features.owner_plan_management"))
            with engine().begin() as conn:
                exists = conn.execute(text("select 1 from public.v2_workspaces where id=cast(:w as uuid)"), {"w": workspace_id}).first()
                if not exists:
                    abort(404)
                conn.execute(text("""
                    insert into public.v2_workspace_plan_features(workspace_id,product_key,feature_name,granted_by)
                    values(cast(:w as uuid),:product,:feature,cast(:u as uuid))
                    on conflict (workspace_id,product_key,feature_name) where revoked_at is null do nothing
                """), {"w": workspace_id, "product": product_key, "feature": feature_name, "u": user["id"]})
            flash("Custom feature assigned to the workspace.", "success")
            return redirect(url_for("vanman_features.owner_plan_management"))
        with engine().connect() as conn:
            workspaces = [dict(x) for x in conn.execute(text("""
                select w.id::text,w.name,w.plan_key,coalesce(u.email,'') owner_email
                from public.v2_workspaces w left join auth.users u on u.id=w.owner_id
                order by w.created_at desc limit 250
            """)).mappings()]
            grants = [dict(x) for x in conn.execute(text("""
                select f.id::text,f.workspace_id::text,w.name workspace_name,
                       f.product_key,f.feature_name,f.created_at
                from public.v2_workspace_plan_features f
                join public.v2_workspaces w on w.id=f.workspace_id
                where f.revoked_at is null order by f.created_at desc limit 500
            """)).mappings()]
        return page("Owner · Plan management", """<div class=heading><div><div class=eyebrow>VANMAN OWNER CONTROLS</div><h1>Plan Management</h1><p class=muted>Assign workspace-specific features without changing customer payments or their purchased product entitlements.</p></div></div>
        <section class=panel><h2>Add a feature to a customer workspace</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Customer workspace<select name=workspace_id required>{% for w in workspaces %}<option value="{{ w.id }}">{{ w.name }} · {{ w.owner_email }} · {{ w.plan_key }}</option>{% endfor %}</select></label><label class=field>Product<select name=product_key required>{% for key,p in products.items() %}<option value="{{ key }}">{{ p.name }}</option>{% endfor %}</select></label><label class=field>Additional feature<input name=feature_name minlength=3 maxlength=180 required placeholder="e.g. Dedicated onboarding session"></label><button class=button>Assign feature</button></form></section>
        <section class=panel><h2>Current custom feature assignments</h2>{% for item in grants %}<div class=row><div><strong>{{ item.feature_name }}</strong><small>{{ item.workspace_name }} · {{ products[item.product_key].name }} · {{ item.created_at.strftime('%d %b %Y') }}</small></div><form method=post action="{{ url_for('vanman_features.revoke_plan_feature',feature_id=item.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small secondary'>Remove</button></form></div>{% else %}<p class=muted>No custom features assigned yet.</p>{% endfor %}</section>""", workspaces=workspaces, grants=grants, products=PRODUCTS)

    @bp.post("/app/admin/plans/features/<feature_id>/revoke")
    @require_login
    def revoke_plan_feature(feature_id):
        user = current_user()
        expected = os.getenv("VANMAN_ADMIN_EMAIL", "").strip().casefold()
        if not expected or not hmac.compare_digest(expected, user.get("email", "").casefold()):
            abort(403)
        with engine().begin() as conn:
            result = conn.execute(text("""
                update public.v2_workspace_plan_features set revoked_at=now()
                where id=cast(:id as uuid) and revoked_at is null
            """), {"id": feature_id})
        if result.rowcount != 1:
            abort(404)
        flash("Custom feature removed from the workspace.", "success")
        return redirect(url_for("vanman_features.owner_plan_management"))


    def paid_workspace_plan(user):
        """Return the active paid workspace tier; individual legacy purchases remain separate."""
        ensure_workspace(user)
        w = workspace(user)
        with engine().connect() as conn:
            billing = conn.execute(text("""
                select plan_key,status,
                       (current_period_end is not null and current_period_end>now()) as period_valid,
                       (grace_ends_at is not null and grace_ends_at>now()) as grace_valid
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": w["id"]}).mappings().first()
        if billing and workspace_billing_grants_access(
            billing["status"], billing["period_valid"], billing["grace_valid"]
        ):
            return str(billing["plan_key"] or "starter").lower()
        return None

    def has_entitlement(user, slug):
        """Accept either an active individual product purchase or paid workspace tier."""
        ensure_workspace(user)
        w = workspace(user)
        with user_db(user) as conn:
            if slug in ("connect-developer", "desk-cloud"):
                # These are shared workspace utilities rather than separate
                # products in the approved five-product catalogue.
                individual = conn.execute(text("""
                    select 1 from public.v2_subscriptions s
                    join public.v2_products p on p.id=s.product_id
                    where s.workspace_id=cast(:w as uuid)
                      and p.slug in ('crm','workflowgenius-ai','commercepilot-ai','supportbot-ai','profitpilot-ai')
                      and s.status='active'
                      and (s.starts_at is null or s.starts_at<=now())
                      and (s.ends_at is null or s.ends_at>now())
                    limit 1
                """), {"w": w["id"]}).first()
            else:
                individual = conn.execute(text("""
                    select 1 from public.v2_subscriptions s
                    join public.v2_products p on p.id=s.product_id
                    where s.workspace_id=cast(:w as uuid) and p.slug=:slug
                      and s.status='active'
                      and (s.starts_at is null or s.starts_at<=now())
                      and (s.ends_at is null or s.ends_at>now())
                    limit 1
                """), {"w": w["id"], "slug": slug}).first()
        # Workspace billing is intentionally not readable by authenticated
        # database sessions. The workspace ID above is membership-verified.
        with engine().connect() as conn:
            billing = conn.execute(text("""
                select status,
                       (current_period_end is not null and current_period_end>now()) as period_valid,
                       (grace_ends_at is not null and grace_ends_at>now()) as grace_valid
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": w["id"]}).mappings().first()
        tier_access = bool(billing and workspace_billing_grants_access(
            billing["status"], billing["period_valid"], billing["grace_valid"]
        ))
        return bool(individual or tier_access)

    @bp.before_app_request
    def enforce_product_entitlements():
        slug = product_gate_for_path(request.path)
        if not slug:
            return None
        user = current_user()
        if not user:
            return None
        if not auth_configured():
            return None
        try:
            # Expire workspace-tier access after the renewal grace period or
            # at the paid-through date for a non-renewing subscription.
            ensure_workspace(user)
            w = workspace(user)
            with engine().begin() as conn:
                expired = conn.execute(text("""update public.v2_workspace_billing_subscriptions
                    set status='expired',grace_ends_at=null,updated_at=now()
                    where workspace_id=cast(:w as uuid)
                      and ((status='past_due' and coalesce(grace_ends_at,current_period_end)<=now())
                        or (status in ('active','non_renewing') and current_period_end<=now()))
                    returning workspace_id::text"""), {"w": w["id"]}).first()
                if expired:
                    conn.execute(text("update public.v2_workspaces set plan_key='starter',updated_at=now() where id=cast(:w as uuid)"),
                                 {"w": expired[0]})
            tier_feature = tiered_feature_for_path(request.path)
            if tier_feature:
                active_tier = paid_workspace_plan(user)
                if active_tier and not tier_includes(active_tier, tier_feature):
                    required = FEATURE_BY_KEY[tier_feature]["min_tier"].title()
                    label = FEATURE_BY_KEY[tier_feature]["name"]
                    flash(label + " is included from the " + required + " tier. Upgrade to unlock it.", "error")
                    return redirect(url_for("vanman_features.plan_center"))
            if not has_entitlement(user, slug):
                flash("This workspace feature needs an active Vanman One subscription.", "error")
                return redirect(url_for("vanman_features.subscriptions"))
            active_tier = paid_workspace_plan(user)
            minimum_tier = minimum_plan_for_product(slug)
            if active_tier and minimum_tier and not plan_includes(minimum_tier, active_tier):
                flash("This module is included from the " + minimum_tier.title() + " plan. Upgrade to unlock it.", "error")
                return redirect(url_for("vanman_features.plan_center"))
        except Exception:
            current_app.logger.exception("Entitlement check failed")
            return ("Subscription access could not be verified. Please try again.", 503)
        return None

    def storage_request(method, path, token, data=None, content_type=None):
        base = os.getenv("SUPABASE_URL", "").rstrip("/")
        anon = os.getenv("SUPABASE_ANON_KEY", "")
        if not base or not anon or not token:
            raise RuntimeError("Supabase Storage is not configured for this account.")
        headers = {"apikey": anon, "Authorization": "Bearer "+token}
        if content_type:
            headers["Content-Type"] = content_type
        if method == "POST":
            headers["x-upsert"] = "false"
        req = urllib.request.Request(base+"/storage/v1/"+path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                return response.read(), dict(response.headers)
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read().decode("utf-8", "replace")
                parsed = json.loads(detail)
                message = parsed.get("message") or parsed.get("error") or "Storage request failed."
            except Exception:
                message = "Storage request failed."
            raise RuntimeError(str(message)[:180]) from exc
        except Exception as exc:
            raise RuntimeError("Supabase Storage could not be reached.") from exc

    @bp.route("/app/subscriptions", methods=["GET"])
    @require_login
    def subscriptions():
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            active = [dict(x) for x in conn.execute(text("""
                select p.name,p.slug,s.status,s.billing_cycle,s.starts_at,s.ends_at
                from public.v2_subscriptions s join public.v2_products p on p.id=s.product_id
                where s.workspace_id=cast(:w as uuid) order by s.created_at desc
            """), {"w": w["id"]}).mappings()]
            products = [dict(x) for x in conn.execute(text("""
                select id::text,slug,name,price_kes,billing_model
                from public.v2_products where active=true and delivery_mode='workspace'
                order by display_order
            """)).mappings()]
        return page("Subscriptions", """<div class=heading><div><div class=eyebrow>WORKSPACE BILLING</div><h1>Subscriptions & access</h1><p class=muted><a href="{{ url_for('vanman_features.plan_center') }}">View workspace plan and usage</a> · <a href="{{ url_for('vanman_features.public_plan_comparison') }}">Compare all plans</a></p><p class=muted>Paid SaaS access is enabled only after Paystack confirms a successful payment. Automatic Paystack subscription renewals are not yet connected; monthly and annual access currently requires a new confirmed payment at renewal.</p></div></div><section class=panel><h2>Your subscriptions</h2>{% for s in active %}<div class=row><div><strong>{{ s.name }}</strong><small>{{ s.billing_cycle }} · {% if s.ends_at %}ends {{ s.ends_at.strftime('%d %b %Y') }}{% else %}no expiry recorded{% endif %}</small></div><span class=status>{{ s.status }}</span></div>{% else %}<p class=muted>No active subscriptions yet.</p>{% endfor %}</section><section class=panel><h2>Available Vanman products</h2><p class=muted>Prices are confirmed by Vanman before payment. Request a product from the catalogue to receive a quote.</p>{% for p in products %}<div class=row><div><strong>{{ p.name }}</strong><small>{% if p.price_kes %}KSh {{ '{:,.2f}'.format(p.price_kes) }}{% else %}Contact for pricing{% endif %} · {{ p.billing_model }}</small></div><a href="{{ url_for('catalogue') }}">View catalogue</a></div>{% endfor %}</section>""", active=active, products=products)

    @bp.route("/app/team", methods=["GET", "POST"])
    @require_login
    def team():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            if not role_has_permission(w["role"], "team.invite"):
                abort(403)
            email = request.form.get("email", "").strip().lower()
            role = request.form.get("role", "member")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or role not in assignable_roles(w["role"]):
                flash("Choose a valid email and a role you are authorised to invite.", "error")
                return redirect(url_for("vanman_features.team"))
            token = secrets.token_urlsafe(32)
            with engine().begin() as conn:
                exists = conn.execute(text("""
                    select 1 from public.v2_workspace_members m join auth.users u on u.id=m.user_id
                    where m.workspace_id=cast(:w as uuid) and lower(u.email)=:email
                """), {"w": w["id"], "email": email}).first()
                if exists:
                    flash("That person is already a workspace member.", "error")
                    return redirect(url_for("vanman_features.team"))
                conn.execute(text("""
                    insert into public.v2_workspace_invites(workspace_id,email,role,invited_by,token_hash)
                    values(cast(:w as uuid),:email,:role,cast(:u as uuid),:hash)
                    on conflict (workspace_id, (lower(email))) do update set role=excluded.role,
                      invited_by=excluded.invited_by,token_hash=excluded.token_hash,
                      expires_at=now()+interval '7 days',accepted_at=null,created_at=now()
                """), {"w": w["id"], "email": email, "role": role, "u": user["id"],
                       "hash": hashlib.sha256(token.encode()).hexdigest()})
            session["vanman_invite_link"] = url_for("vanman_features.accept_invite", token=token, _external=True)
            flash("Invitation created. Copy the secure link and send it to the invited person.", "success")
            return redirect(url_for("vanman_features.team"))
        invite_link = session.pop("vanman_invite_link", None)
        with engine().connect() as conn:
            members = [dict(x) for x in conn.execute(text("""
                select m.user_id::text,u.email,m.role,m.created_at
                from public.v2_workspace_members m join auth.users u on u.id=m.user_id
                where m.workspace_id=cast(:w as uuid) order by m.created_at
            """), {"w": w["id"]}).mappings()]
            invites = [dict(x) for x in conn.execute(text("""
                select email,role,expires_at,created_at from public.v2_workspace_invites
                where workspace_id=cast(:w as uuid) and accepted_at is null and expires_at>now()
                order by created_at desc
            """), {"w": w["id"]}).mappings()]
        with user_db(user) as conn:
            workspaces = [dict(x) for x in conn.execute(text("""
                select w.id::text,w.name,m.role from public.v2_workspaces w
                join public.v2_workspace_members m on m.workspace_id=w.id
                where m.user_id=cast(:u as uuid) order by m.created_at
            """), {"u": user["id"]}).mappings()]
        return page("Team", """<div class=heading><div><div class=eyebrow>WORKSPACE ACCESS</div><h1>Team & permissions</h1><p class=muted>Invite teammates as members or managers. Invitations expire after seven days.</p></div></div>{% if invite_link %}<section class='panel warning'><h2>Invitation link</h2><p>Copy and send this link to the invited person. They must sign in using the invited email address.</p><div class=keybox>{{ invite_link }}</div></section>{% endif %}<div class=split><section class=panel><h2>Invite a teammate</h2>{% if can_manage %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Email address<input type=email name=email required></label><label class=field>Role<select name=role required>{% for role in role_options %}<option value="{{ role }}">{{ role_labels.get(role,role|title) }}</option>{% endfor %}</select></label><button class=button>Create invitation</button></form>{% else %}<p class=muted>Only workspace owners and administrators can invite teammates.</p>{% endif %}</section><section class=panel><h2>Members · {{ members|length }}</h2>{% for m in members %}<div class=row><div><strong>{{ m.email }}</strong><small>{{ role_labels.get(m.role,m.role|title) }} · {{ m.created_at.strftime('%d %b %Y') }}</small></div>{% if can_manage_roles and m.role!='owner' and m.user_id!=current_user_id %}<div class=inline><form method=post action="{{ url_for('vanman_features.update_member_role',member_id=m.user_id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><select name=role aria-label="Role for {{ m.email }}">{% for role in role_options %}<option value="{{ role }}" {% if role==m.role %}selected{% endif %}>{{ role_labels.get(role,role|title) }}</option>{% endfor %}</select><button class='button small secondary'>Save role</button></form><form method=post action="{{ url_for('vanman_features.remove_member',member_id=m.user_id) }}" onsubmit="return confirm('Remove this member from the workspace?')"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small secondary'>Remove</button></form></div>{% endif %}</div>{% endfor %}<h2>Pending invitations</h2>{% for i in invites %}<div class=row><div><strong>{{ i.email }}</strong><small>Expires {{ i.expires_at.strftime('%d %b %Y') }}</small></div><span class=status>{{ i.role }}</span></div>{% else %}<p class=muted>No pending invitations.</p>{% endfor %}</section></div><section class=panel><h2>Your workspaces</h2>{% for x in workspaces %}<form method=post action="{{ url_for('vanman_features.switch_workspace') }}" class=row><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=workspace_id value="{{ x.id }}"><div><strong>{{ x.name }}</strong><small>{{ x.role }}</small></div><button class='button small secondary'>Switch workspace</button></form>{% endfor %}</section>""", invite_link=invite_link, members=members, invites=invites, can_manage=role_has_permission(w["role"], "team.invite"), can_manage_roles=w["role"]=="owner", role_options=assignable_roles(w["role"]), role_labels=ROLE_LABELS, current_user_id=user["id"], workspaces=workspaces)

    @bp.post("/app/team/<member_id>/role")
    @require_login
    def update_member_role(member_id):
        user = current_user()
        w = workspace(user)
        if w["role"] != "owner":
            abort(403)
        role = str(request.form.get("role") or "").strip().lower()
        if role not in assignable_roles("owner"):
            abort(400)
        with engine().begin() as conn:
            target = conn.execute(text("""
                select role from public.v2_workspace_members
                where workspace_id=cast(:w as uuid) and user_id=cast(:u as uuid)
            """), {"w": w["id"], "u": member_id}).mappings().first()
            if not target or target["role"] == "owner":
                abort(404)
            conn.execute(text("""
                update public.v2_workspace_members set role=:role
                where workspace_id=cast(:w as uuid) and user_id=cast(:u as uuid)
                  and role <> 'owner'
            """), {"w": w["id"], "u": member_id, "role": role})
        flash("Workspace member role updated.", "success")
        return redirect(url_for("vanman_features.team"))

    @bp.post("/app/team/<member_id>/remove")
    @require_login
    def remove_member(member_id):
        user = current_user()
        w = workspace(user)
        if w["role"] != "owner" or str(member_id) == str(user["id"]):
            abort(403)
        with engine().begin() as conn:
            result = conn.execute(text("""
                delete from public.v2_workspace_members
                where workspace_id=cast(:w as uuid) and user_id=cast(:u as uuid)
                  and role <> 'owner'
            """), {"w": w["id"], "u": member_id})
        if result.rowcount != 1:
            abort(404)
        flash("Member removed from this workspace. Their Vanman account and other workspace memberships remain intact.", "success")
        return redirect(url_for("vanman_features.team"))

    @bp.post("/app/team/switch")
    @require_login
    def switch_workspace():
        user = current_user()
        wid = request.form.get("workspace_id", "")
        with user_db(user) as conn:
            valid = conn.execute(text("""
                select 1 from public.v2_workspace_members where workspace_id=cast(:w as uuid)
                and user_id=cast(:u as uuid)
            """), {"w": wid, "u": user["id"]}).first()
        if not valid:
            abort(403)
        session["active_workspace_id"] = wid
        flash("Workspace switched.", "success")
        return redirect(url_for("dashboard"))

    @bp.route("/app/invitations/<token>", methods=["GET", "POST"])
    @require_login
    def accept_invite(token):
        user = current_user()
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with engine().begin() as conn:
            invite = conn.execute(text("""
                select id::text,workspace_id::text,email,role from public.v2_workspace_invites
                where token_hash=:hash and accepted_at is null and expires_at>now()
                for update
            """), {"hash": token_hash}).mappings().first()
            if not invite:
                abort(404)
            if user.get("email", "").strip().lower() != invite["email"].strip().lower():
                abort(403)
            if request.method == "POST":
                conn.execute(text("""
                    insert into public.v2_workspace_members(workspace_id,user_id,role)
                    values(cast(:w as uuid),cast(:u as uuid),:role)
                    on conflict (workspace_id,user_id) do nothing
                """), {"w": invite["workspace_id"], "u": user["id"], "role": invite["role"]})
                conn.execute(text("update public.v2_workspace_invites set accepted_at=now() where id=cast(:id as uuid)"), {"id": invite["id"]})
                session["active_workspace_id"] = invite["workspace_id"]
                flash("You joined the workspace.", "success")
                return redirect(url_for("dashboard"))
        return page("Accept invitation", """<section class=auth><div class=eyebrow>WORKSPACE INVITATION</div><h1>Join this team?</h1><p>You are signed in as {{ email }}. Accept to join as {{ role }}.</p><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class=button>Accept invitation</button></form></section>""", email=user.get("email"), role=invite["role"])

    @bp.route("/app/files", methods=["GET", "POST"])
    @require_login
    def files():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            uploaded = request.files.get("file")
            if not uploaded or not uploaded.filename:
                flash("Choose a file to upload.", "error")
                return redirect(url_for("vanman_features.files"))
            name = secure_filename(uploaded.filename)[:180]
            data = uploaded.read(MAX_FILE_BYTES + 1)
            mime = uploaded.mimetype or "application/octet-stream"
            ext = os.path.splitext(name.lower())[1]
            if not name or len(data) > MAX_FILE_BYTES or ext not in ALLOWED_EXT or mime not in ALLOWED_MIME:
                flash("Allowed files: PDF, PNG, JPG, TXT, CSV, DOCX or XLSX, up to 10 MB.", "error")
                return redirect(url_for("vanman_features.files"))
            object_path = w["id"]+"/"+secrets.token_hex(12)+"_"+name
            try:
                storage_request("POST", "object/"+BUCKET+"/"+urllib.parse.quote(object_path, safe="/"), session.get("access_token"), data, mime)
                with user_db(user) as conn:
                    conn.execute(text("""
                        insert into public.v2_files(workspace_id,uploader_id,object_path,original_name,mime_type,size_bytes)
                        values(cast(:w as uuid),cast(:u as uuid),:path,:name,:mime,:size)
                    """), {"w": w["id"], "u": user["id"], "path": object_path, "name": name, "mime": mime, "size": len(data)})
                flash("File uploaded to your private workspace storage.", "success")
            except Exception as exc:
                flash(str(exc), "error")
            return redirect(url_for("vanman_features.files"))
        with user_db(user) as conn:
            rows = [dict(x) for x in conn.execute(text("""
                select id::text,original_name,mime_type,size_bytes,created_at
                from public.v2_files where workspace_id=cast(:w as uuid) order by created_at desc
            """), {"w": w["id"]}).mappings()]
        return page("Files", """<div class=heading><div><div class=eyebrow>DESK & CLOUD</div><h1>Private workspace files</h1><p class=muted>Files are private and visible only to workspace members. Maximum 10 MB each.</p></div></div><section class=panel><h2>Upload a file</h2><form method=post enctype=multipart/form-data><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Choose file<input type=file name=file required accept='.pdf,.png,.jpg,.jpeg,.txt,.csv,.docx,.xlsx'></label><button class=button>Upload securely</button></form></section><section class=panel><h2>Stored files · {{ rows|length }}</h2>{% for f in rows %}<div class=row><div><strong>{{ f.original_name }}</strong><small>{{ (f.size_bytes/1024)|round(1) }} KB · {{ f.created_at.strftime('%d %b %Y') }}</small></div><span><a href="{{ url_for('vanman_features.download_file',file_id=f.id) }}">Download</a> · <form class=inline method=post action="{{ url_for('vanman_features.delete_file',file_id=f.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button>Delete</button></form></span></div>{% else %}<p class=muted>No files uploaded yet.</p>{% endfor %}</section>""", rows=rows)

    @bp.get("/app/files/<file_id>/download")
    @require_login
    def download_file(file_id):
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            row = conn.execute(text("""
                select object_path,original_name,mime_type from public.v2_files
                where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
            """), {"id": file_id, "w": w["id"]}).mappings().first()
        if not row:
            abort(404)
        data, headers = storage_request("GET", "object/authenticated/"+BUCKET+"/"+urllib.parse.quote(row["object_path"], safe="/"), session.get("access_token"))
        return send_file(io.BytesIO(data), mimetype=row["mime_type"], as_attachment=True, download_name=row["original_name"])

    @bp.post("/app/files/<file_id>/delete")
    @require_login
    def delete_file(file_id):
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            row = conn.execute(text("""
                select object_path from public.v2_files where id=cast(:id as uuid)
                and workspace_id=cast(:w as uuid)
            """), {"id": file_id, "w": w["id"]}).mappings().first()
        if not row:
            abort(404)
        try:
            storage_request("DELETE", "object/"+BUCKET+"/"+urllib.parse.quote(row["object_path"], safe="/"), session.get("access_token"))
            with user_db(user) as conn:
                conn.execute(text("delete from public.v2_files where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"), {"id": file_id, "w": w["id"]})
            flash("File deleted.", "success")
        except Exception as exc:
            flash(str(exc), "error")
        return redirect(url_for("vanman_features.files"))

    @bp.route("/app/business-settings", methods=["GET", "POST"])
    @require_login
    def business_settings():
        user = current_user()
        w = workspace(user)
        if request.method == "POST":
            if w.get("role") not in ("owner", "admin"):
                abort(403)
            business_name = str(request.form.get("business_name") or "").strip()
            if len(business_name) < 2 or len(business_name) > 100:
                flash("Business name must be between 2 and 100 characters.", "error")
            else:
                with engine().begin() as conn:
                    conn.execute(text("""
                        update public.v2_workspaces
                        set name=:name, updated_at=now()
                        where id=cast(:w as uuid)
                    """), {"name": business_name, "w": w["id"]})
                flash("Business / workspace name updated.", "success")
                return redirect(url_for("vanman_features.business_settings"))
        return page("Business settings", """<div class=heading><div><div class=eyebrow>BUSINESS CONTROL CENTRE</div><h1>Business settings</h1><p class=muted>Manage your workspace identity, access credentials and the core records used to run your business.</p></div></div>
        <div class=split><section class=panel><h2>Business identity</h2><p class=muted>This name appears as your Vanman workspace name. It does not change your legal registration details.</p>{% if can_manage %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Business / workspace name<input name=business_name required minlength=2 maxlength=100 value="{{ business_name }}"></label><button class=button>Save business name</button></form>{% else %}<p class=muted>Only workspace owners and admins can edit business identity.</p>{% endif %}</section>
        <section class=panel><h2>Business access keys</h2><p class=muted>Create, view metadata for and revoke workspace API keys. A new secret is shown only once; store it securely and never share it in browser-side code.</p>{% if can_manage %}<a class=button href="{{ url_for('developer') }}">Create API key</a> <a class='button secondary' href="{{ url_for('vanman_features.api_keys') }}">Manage existing keys</a>{% else %}<p class=muted>Only workspace owners and admins can manage API keys.</p>{% endif %}</section></div>
        <h2 style="margin:24px 0 12px">Business management areas</h2><div class=cards>
        <a class=card href="{{ url_for('crm') }}"><h3>Customers & sales</h3><p>Contacts, leads, deals, tasks and appointments.</p></a>
        <a class=card href="{{ url_for('vanman_suite.product',slug='commercepilot') }}"><h3>Products & inventory</h3><p>Product records, SKU balances, stock movements and order records.</p></a>
        <a class=card href="{{ url_for('vanman_suite.product',slug='workflowgenius') }}"><h3>Processes & approvals</h3><p>Workflow templates, owners, run records and approval steps.</p></a>
        <a class=card href="{{ url_for('vanman_suite.product',slug='supportbot') }}"><h3>Customer support</h3><p>Support records, reviewed knowledge and human handoffs.</p></a>
        <a class=card href="{{ url_for('vanman_suite.product',slug='profitpilot') }}"><h3>Finance & forecasting</h3><p>Income, expenses, cash-flow notes and assumptions.</p></a>
        <a class=card href="{{ url_for('vanman_features.team') }}"><h3>People & permissions</h3><p>Invite team members and manage workspace access.</p></a>
        <a class=card href="{{ url_for('vanman_features.files') }}"><h3>Business documents</h3><p>Workspace files and shared records.</p></a>
        <a class=card href="{{ url_for('vanman_features.plan_center') }}"><h3>Plans & billing</h3><p>Subscription status, payment history and usage.</p></a>
        </div>""", business_name=w.get("name") or "My business", can_manage=w.get("role") in ("owner", "admin"))

    @bp.route("/app/developer/keys", methods=["GET"])
    @require_login
    def api_keys():
        user = current_user()
        w = workspace(user)
        # API-key metadata is deliberately denied to direct authenticated
        # database clients by RLS. This route is server-side and authenticated;
        # keep the privileged query tightly scoped to the active workspace.
        with engine().connect() as conn:
            keys = [dict(x) for x in conn.execute(text("""
                select id::text,label,prefix,created_at,last_used_at,revoked_at
                from public.v2_api_keys
                where workspace_id=cast(:w as uuid)
                order by created_at desc
            """), {"w": w["id"]}).mappings()]
        return page("API keys", """<div class=heading><div><div class=eyebrow>CONNECT & DEVELOPER</div><h1>API keys</h1><p class=muted>Keys are displayed only once. Revoke a key immediately if it is exposed.</p></div></div><section class=panel>{% for k in keys %}<div class=row><div><strong>{{ k.label }} · {{ k.prefix }}</strong><small>Created {{ k.created_at.strftime('%d %b %Y') }} · {% if k.last_used_at %}Last used {{ k.last_used_at.strftime('%d %b %Y') }}{% else %}Never used{% endif %}</small></div>{% if k.revoked_at %}<span class=status>Revoked</span>{% elif can_manage %}<form method=post action="{{ url_for('vanman_features.revoke_key',key_id=k.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small secondary'>Revoke</button></form>{% else %}<span class=brief>Owner/admin only</span>{% endif %}</div>{% else %}<p class=muted>No API keys created yet.</p>{% endfor %}</section><p><a href="{{ url_for('developer') }}">Generate another key</a> · <a href="{{ url_for('vanman_features.api_docs') }}">API documentation</a></p>""", keys=keys, can_manage=w.get("role") in ("owner", "admin"))

    @bp.post("/app/developer/keys/<key_id>/revoke")
    @require_login
    def revoke_key(key_id):
        user = current_user()
        w = workspace(user)
        if w.get("role") not in ("owner", "admin"):
            abort(403)
        # Keep key management server-side: the table's RLS policy intentionally
        # denies direct client access. The workspace predicate prevents cross-
        # workspace revocation even though this connection uses server privileges.
        with engine().begin() as conn:
            result = conn.execute(text("""
                update public.v2_api_keys set revoked_at=now()
                where id=cast(:id as uuid)
                  and workspace_id=cast(:w as uuid)
                  and revoked_at is null
            """), {"id": key_id, "w": w["id"]})
        if result.rowcount != 1:
            abort(404)
        flash("API key revoked.", "success")
        return redirect(url_for("vanman_features.api_keys"))

    @bp.get("/app/developer/docs")
    @require_login
    def api_docs():
        return page("Developer API", """<div class=heading><div><div class=eyebrow>DEVELOPER DOCUMENTATION</div><h1>Vanman API v1</h1><p class=muted>Use a workspace API key in the Authorization header. Never expose a key in browser code.</p></div></div><section class=panel><h2>Authentication</h2><pre>Authorization: Bearer vm_live_YOUR_KEY</pre><h2>Endpoints</h2><p><strong>GET /api/v1/workspace</strong> — workspace profile</p><p><strong>GET /api/v1/contacts</strong> — list up to 100 contacts</p><p><strong>POST /api/v1/contacts</strong> — create a contact using JSON: name, email, phone, company</p><p><strong>GET /api/v1/orders</strong> — recent service orders</p><p>Responses use JSON. Rate limit: 120 requests per minute per API key. All data is restricted to the key's workspace.</p></section>""")

    def api_auth(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            raw = header[7:].strip() if header.lower().startswith("bearer ") else ""
            if not raw or len(raw) > 256:
                return jsonify(error="A valid bearer API key is required."), 401
            digest = hashlib.sha256(raw.encode()).hexdigest()
            with engine().begin() as conn:
                key = conn.execute(text("""
                    select k.id::text key_id,k.workspace_id::text workspace_id,w.owner_id::text owner_id
                    from public.v2_api_keys k join public.v2_workspaces w on w.id=k.workspace_id
                    where k.key_hash=:hash and k.revoked_at is null
                """), {"hash": digest}).mappings().first()
                if not key:
                    return jsonify(error="Invalid or revoked API key."), 401
                entitled = conn.execute(text("""
                    select
                      exists(
                        select 1 from public.v2_subscriptions s
                        join public.v2_products p on p.id=s.product_id
                        where s.workspace_id=cast(:w as uuid)
                          and p.slug in ('crm','workflowgenius-ai','commercepilot-ai','supportbot-ai','profitpilot-ai')
                          and s.status='active'
                          and (s.starts_at is null or s.starts_at<=now())
                          and (s.ends_at is null or s.ends_at>now())
                      )
                      or exists(
                        select 1 from public.v2_workspace_billing_subscriptions b
                        where b.workspace_id=cast(:w as uuid)
                          and ((b.status in ('active','non_renewing') and b.current_period_end>now())
                            or (b.status='past_due' and b.grace_ends_at>now()))
                      )
                """), {"w": key["workspace_id"]}).scalar_one()
                if not entitled:
                    return jsonify(error="An active subscription to one of the five Vanman products or a paid workspace plan is required."), 403
                count = conn.execute(text("""
                    select count(*) from public.v2_api_request_events
                    where api_key_id=cast(:id as uuid) and occurred_at>now()-interval '1 minute'
                """), {"id": key["key_id"]}).scalar_one()
                if count >= 120:
                    return jsonify(error="API rate limit exceeded. Try again shortly."), 429
                conn.execute(text("update public.v2_api_keys set last_used_at=now() where id=cast(:id as uuid)"), {"id": key["key_id"]})
                conn.execute(text("""
                    insert into public.v2_api_request_events(workspace_id,api_key_id,method,path,status_code)
                    values(cast(:w as uuid),cast(:id as uuid),:method,:path,200)
                """), {"w": key["workspace_id"], "id": key["key_id"], "method": request.method, "path": request.path})
            g.api_key = dict(key)
            g.api_user = {"id": key["owner_id"]}
            return fn(*args, **kwargs)
        return wrapped

    @bp.get("/api/v1/workspace")
    @api_auth
    def api_workspace():
        with user_db(g.api_user) as conn:
            w = conn.execute(text("""
                select id::text,name,slug,plan_key from public.v2_workspaces
                where id=cast(:w as uuid)
            """), {"w": g.api_key["workspace_id"]}).mappings().first()
        return jsonify(data=dict(w) if w else {})

    @bp.route("/api/v1/contacts", methods=["GET", "POST"])
    @api_auth
    def api_contacts():
        with user_db(g.api_user) as conn:
            if request.method == "GET":
                try:
                    limit = max(1, min(100, int(request.args.get("limit", "50"))))
                except ValueError:
                    limit = 50
                rows = [dict(x) for x in conn.execute(text("""
                    select id::text,name,email,phone,company,status,created_at
                    from public.v2_crm_contacts where workspace_id=cast(:w as uuid)
                    order by created_at desc limit :limit
                """), {"w": g.api_key["workspace_id"], "limit": limit}).mappings()]
                return jsonify(data=rows, count=len(rows))
            body = request.get_json(silent=True) or {}
            name = str(body.get("name", "")).strip()
            if len(name) < 2 or len(name) > 180:
                return jsonify(error="Contact name must be 2–180 characters."), 400
            values = {k: str(body.get(k, "")).strip()[:limit] for k, limit in (("email",180),("phone",50),("company",180))}
            row = conn.execute(text("""
                insert into public.v2_crm_contacts(workspace_id,owner_id,name,email,phone,company)
                values(cast(:w as uuid),cast(:u as uuid),:name,:email,:phone,:company)
                returning id::text,name,email,phone,company,status,created_at
            """), {"w": g.api_key["workspace_id"], "u": g.api_user["id"], "name": name, **values}).mappings().one()
            return jsonify(data=dict(row)), 201

    @bp.get("/api/v1/orders")
    @api_auth
    def api_orders():
        with user_db(g.api_user) as conn:
            rows = [dict(x) for x in conn.execute(text("""
                select order_number,status,amount_kes,currency,created_at
                from public.v2_service_orders where workspace_id=cast(:w as uuid)
                order by created_at desc limit 50
            """), {"w": g.api_key["workspace_id"]}).mappings()]
        return jsonify(data=rows, count=len(rows))


    @bp.route("/app/analytics/business-insights", methods=["GET", "POST"])
    @require_login
    def business_insights():
        from vanman_v2.business_metrics import calculate_business_metrics
        fields = [
            ("revenue", "Revenue", "Finance"), ("cost_of_goods", "Cost of goods sold", "Finance"),
            ("operating_expenses", "Operating expenses", "Finance"), ("taxes", "Taxes", "Finance"),
            ("interest", "Interest / finance costs", "Finance"), ("fixed_costs", "Fixed costs", "Break-even"),
            ("selling_price", "Average selling price per unit", "Break-even"),
            ("variable_cost_per_unit", "Variable cost per unit", "Break-even"),
            ("marketing_spend", "Marketing spend", "Sales & customers"),
            ("new_customers", "New customers acquired", "Sales & customers"),
            ("average_order_value", "Average order value", "Sales & customers"),
            ("purchases_per_year", "Purchases per customer / year", "Sales & customers"),
            ("retention_years", "Customer retention (years)", "Sales & customers"),
            ("leads", "Total leads", "Sales & customers"), ("deals_won", "Deals won", "Sales & customers"),
            ("marketing_attributed_revenue", "Revenue attributed to marketing", "Sales & customers"),
            ("cash_balance", "Available cash balance", "Cash & operations"),
            ("monthly_cash_burn", "Monthly net cash burn", "Cash & operations"),
            ("average_daily_units", "Average units sold per day", "Inventory & service"),
            ("supplier_lead_days", "Supplier lead time (days)", "Inventory & service"),
            ("safety_stock_units", "Safety stock units", "Inventory & service"),
            ("tickets_total", "Support tickets received", "Inventory & service"),
            ("tickets_on_time", "Tickets resolved within SLA", "Inventory & service"),
            ("billable_hours", "Billable team hours", "Inventory & service"),
            ("available_hours", "Available team hours", "Inventory & service"),
            ("average_inventory_value", "Average inventory value", "Inventory & service"),
        ]
        values = {key: (request.form.get(key, "") if request.method == "POST" else "") for key, _, _ in fields}
        results = calculate_business_metrics(values) if request.method == "POST" else None
        labels = [
            ("gross_profit", "Gross profit", "KSh"), ("operating_profit", "Operating profit", "KSh"),
            ("net_profit", "Net profit", "KSh"), ("gross_margin_pct", "Gross margin", "%"),
            ("net_margin_pct", "Net profit margin", "%"), ("break_even_units", "Break-even sales volume", "units"),
            ("customer_acquisition_cost", "Customer acquisition cost (CAC)", "KSh"),
            ("customer_lifetime_value", "Customer lifetime value (CLV)", "KSh"),
            ("clv_to_cac_ratio", "CLV : CAC ratio", "x"), ("lead_conversion_pct", "Lead conversion rate", "%"),
            ("return_on_ad_spend", "Return on ad spend (ROAS)", "x"),
            ("cash_runway_months", "Cash runway", "months"),
            ("inventory_reorder_point_units", "Inventory reorder point", "units"),
            ("support_sla_pct", "Support SLA attainment", "%"),
            ("team_utilization_pct", "Team capacity utilization", "%"),
            ("inventory_turnover", "Inventory turnover", "x"),
        ]
        return page("Business Insights & Calculators", """<div class=heading><div><div class=eyebrow>VANMAN ONE · FINANCE & ANALYTICS</div><h1>Business Insights &amp; Calculators</h1><p class=muted>Use your company's own figures to calculate profitability, customer economics, sales performance, cash runway, stock levels and service quality.</p></div><span class=role>Workspace private</span></div>
        <section class=panel><h2>Enter your business figures</h2><p class=brief>Figures are calculated when you submit this form and are not saved to your workspace. Use the same reporting period and currency for comparable inputs. Missing values are treated as zero.</p>
        <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        {% for group in ['Finance','Break-even','Sales & customers','Cash & operations','Inventory & service'] %}
        <h3>{{ group }}</h3><div class=split>{% for key,label,section in fields if section==group %}
        <label class=field>{{ label }}<input type=number min=0 step=0.01 name="{{ key }}" value="{{ values[key] }}" inputmode=decimal></label>
        {% endfor %}</div>{% endfor %}
        <button class=button type=submit>Calculate business performance</button></form></section>
        {% if results is not none %}<section class=panel><div class=eyebrow>CALCULATED RESULTS</div><h2>Your operating scorecard</h2><div class=split>{% for key,label,unit in labels %}<article class=metric><span>{{ label }}</span><strong>{% if results[key] is none %}—{% else %}{{ '{:,.2f}'.format(results[key]) }}{% endif %}</strong><small>{{ unit }}{% if results[key] is none %} · enter a valid denominator to calculate{% endif %}</small></article>{% endfor %}</div>
        <p class=brief>These are management indicators, not audited accounts or tax advice. Confirm accounting treatment with your accountant before filing or making regulated decisions.</p></section>{% endif %}
        <section class=panel><h2>How the formulas work</h2><div class=split>
        <div><strong>Profitability</strong><p class=brief>Gross profit = revenue − cost of goods sold. Operating profit = gross profit − operating expenses. Net profit = operating profit − taxes − interest.</p></div>
        <div><strong>Break-even</strong><p class=brief>Break-even units = fixed costs ÷ (selling price per unit − variable cost per unit).</p></div>
        <div><strong>Customer economics</strong><p class=brief>CAC = marketing spend ÷ new customers. CLV = average order value × purchases per year × retention years × gross margin.</p></div>
        <div><strong>Growth &amp; cash</strong><p class=brief>Conversion = deals won ÷ leads. ROAS = marketing-attributed revenue ÷ marketing spend. Cash runway = cash balance ÷ monthly cash burn.</p></div>
        <div><strong>Inventory &amp; service</strong><p class=brief>Reorder point = average daily demand × supplier lead time + safety stock. SLA attainment = on-time tickets ÷ total tickets.</p></div>
        <div><strong>Team &amp; stock</strong><p class=brief>Utilization = billable hours ÷ available hours. Inventory turnover = cost of goods sold ÷ average inventory value.</p></div>
        </div></section>""", fields=fields, values=values, results=results, labels=labels)

    app.register_blueprint(bp)
