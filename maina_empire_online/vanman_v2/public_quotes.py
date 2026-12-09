"""Account-free public service quote requests for Vanman."""
import re
import secrets
from decimal import Decimal
from flask import request, redirect, url_for, abort, flash
from sqlalchemy import text


def register(app, helpers):
    page = helpers["page"]
    engine = helpers["engine"]
    require_admin = helpers["require_admin"]

    def ensure_table():
        # Idempotent bootstrap keeps this feature deployable without changing existing
        # customer/workspace tables. The database owner connection is used only here.
        with engine().begin() as conn:
            conn.execute(text("""
                create table if not exists public.v2_public_quote_requests (
                    id uuid primary key default gen_random_uuid(),
                    quote_token text not null unique,
                    product_id uuid not null references public.v2_products(id),
                    customer_name text not null,
                    contact_type text not null check (contact_type in ('email','phone')),
                    contact_value text not null,
                    brief text not null default '',
                    status text not null default 'requested'
                        check (status in ('requested','quoted','accepted','closed')),
                    quoted_amount_kes numeric(12,2),
                    created_at timestamptz not null default now(),
                    updated_at timestamptz not null default now()
                )
            """))
            conn.execute(text("""
                create index if not exists v2_public_quote_requests_created_idx
                on public.v2_public_quote_requests(created_at desc)
            """))
            # Public quote tokens are served only through the Flask application.
            # Never expose customer contact data through Supabase's client APIs.
            conn.execute(text("""
                alter table public.v2_public_quote_requests enable row level security
            """))
            conn.execute(text("""
                revoke all on table public.v2_public_quote_requests from anon, authenticated
            """))

    @app.route("/quote", methods=["GET", "POST"])
    def public_quote_request():
        ensure_table()
        if request.method == "POST":
            slug = request.form.get("service", "").strip()
            name = request.form.get("name", "").strip()
            kind = request.form.get("contact_type", "").strip()
            contact = request.form.get("contact", "").strip()
            brief = request.form.get("brief", "").strip()
            if len(name) < 2 or len(name) > 120 or kind not in ("email", "phone") or not contact or len(contact) > 180 or len(brief) > 2000:
                flash("Enter your name and one valid contact method. A description is optional.", "error")
                return redirect(url_for("public_quote_request"))
            if kind == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact):
                flash("Enter a valid email address.", "error")
                return redirect(url_for("public_quote_request"))
            if kind == "phone" and not re.fullmatch(r"[+0-9()\s.-]{7,25}", contact):
                flash("Enter a valid phone number.", "error")
                return redirect(url_for("public_quote_request"))
            with engine().begin() as conn:
                product = conn.execute(text("""
                    select id,price_kes from public.v2_products
                    where slug=:slug and active=true limit 1
                """), {"slug": slug}).first()
                if not product:
                    abort(404)
                token = secrets.token_urlsafe(32)
                conn.execute(text("""
                    insert into public.v2_public_quote_requests
                    (quote_token, product_id, customer_name, contact_type, contact_value, brief,
                     status, quoted_amount_kes)
                    values (:token, :product, :name, :kind, :contact, :brief,
                            case when :price is not null and :price > 0 then 'quoted' else 'requested' end,
                            case when :price is not null and :price > 0 then :price else null end)
                """), {"token": token, "product": str(product.id), "name": name,
                       "kind": kind, "contact": contact, "brief": brief,
                       "price": product.price_kes})
            return redirect(url_for("public_quote_status", token=token))
        with engine().connect() as conn:
            products = [dict(row) for row in conn.execute(text("""
                select slug, name, category, summary, price_kes
                from public.v2_products where active=true order by display_order
            """)).mappings()]
        return page("Request a quote", """
        <section class=panel><div class=eyebrow>NO ACCOUNT NEEDED</div>
        <h1>Choose a service. Vanman will quote the price.</h1>
        <p class=muted>Select one service and leave one way for us to contact you.
        You do not need to register, create a password or pay to request a quote. The displayed catalogue price is the standard quote; custom scope may need review.</p>
        <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Choose a service<select name=service required>
        <option value="">Select a service</option>{% for p in products %}
        <option value="{{ p.slug }}">{{ p.name }} — {{ p.category }}{% if p.price_kes and p.price_kes > 0 %} · KSh {{ '{:,.2f}'.format(p.price_kes) }}{% else %} · Custom quote{% endif %}</option>{% endfor %}
        </select></label>
        <label class=field>Your name<input name=name required minlength=2 maxlength=120 autocomplete=name></label>
        <label class=field>How should we contact you?<select name=contact_type id=contact-type>
        <option value=email>Email</option><option value=phone>Phone / WhatsApp</option></select></label>
        <label class=field>Email address or phone number<input name=contact required maxlength=180 autocomplete=off></label>
        <label class=field>What do you need? <span class=muted>(optional)</span>
        <textarea name=brief rows=3 maxlength=2000 placeholder="You can leave this blank."></textarea></label>
        <button class="button full">Request my price quote</button></form>
        <p class=muted>When a standard price is configured, Vanman quotes it immediately. Custom requests without a configured price are sent for review. No account or payment is required to request a quote.</p></section>
        """, products=products)

    @app.get("/quote/status/<token>")
    def public_quote_status(token):
        ensure_table()
        with engine().connect() as conn:
            row = conn.execute(text("""
                select q.customer_name,q.status,q.quoted_amount_kes,q.created_at,p.name product
                from public.v2_public_quote_requests q
                join public.v2_products p on p.id=q.product_id
                where q.quote_token=:token limit 1
            """), {"token": token}).mappings().first()
        if not row:
            abort(404)
        return page("Quote status", """
        <section class=panel><div class=eyebrow>VANMAN QUOTE REQUEST</div>
        <h1>Thank you, {{ row.customer_name }}.</h1><p>Your selected service: <strong>{{ row.product }}</strong></p>
        {% if row.status == 'quoted' %}
        <p>Your quote is ready:</p><div class=price>KSh {{ '{:,.2f}'.format(row.quoted_amount_kes) }}</div>
        <p class=muted>This is the standard catalogue quote. If your request needs extra work or a different scope, Vanman may contact you to confirm any adjustment. No payment has been taken.</p>
        {% else %}<p class=notice>Your request has been received. Vanman is reviewing it and will contact you with the price.</p>{% endif %}
        <a class=button href="{{ url_for('public_quote_request') }}">Request another quote</a></section>
        """, row=dict(row))

    @app.get("/admin/quote-requests")
    @require_admin
    def admin_public_quote_requests():
        ensure_table()
        with engine().connect() as conn:
            rows = [dict(row) for row in conn.execute(text("""
                select q.id::text,q.quote_token,q.customer_name,q.contact_type,q.contact_value,q.brief,
                       q.status,q.quoted_amount_kes,q.created_at,p.name product
                from public.v2_public_quote_requests q
                join public.v2_products p on p.id=q.product_id
                order by q.created_at desc limit 200
            """)).mappings()]
        return page("Public quote requests", """
        <div class=heading><div><div class=eyebrow>SALES INBOX</div><h1>Account-free quote requests</h1></div></div>
        <section class=panel><p class=muted>{{ rows|length }} recent requests. Contact details are visible only to the administrator.</p>
        {% for r in rows %}<form class=row method=post action="{{ url_for('admin_set_public_quote',request_id=r.id) }}">
        <input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <div><strong>{{ r.product }} · {{ r.customer_name }}</strong>
        <small>{{ r.contact_type }}: {{ r.contact_value }} · {{ r.status }}</small>
        {% if r.brief %}<small>{{ r.brief }}</small>{% endif %}
        <small><a href="{{ url_for('public_quote_status', token=r.quote_token, _external=True) }}">Open private customer quote link</a></small></div>
        <input type=number name=amount min=.01 step=.01 required placeholder="Quote (KSh)" value="{{ r.quoted_amount_kes or '' }}">
        <button class="button small">Send quote</button></form>{% else %}
        <p class=muted>No quote requests yet.</p>{% endfor %}</section>
        """, rows=rows)

    @app.post("/admin/quote-requests/<request_id>/quote")
    @require_admin
    def admin_set_public_quote(request_id):
        ensure_table()
        try:
            amount = Decimal(request.form.get("amount", ""))
            if not amount.is_finite() or amount <= 0:
                raise ValueError()
        except Exception:
            flash("Enter a valid quote greater than zero.", "error")
            return redirect(url_for("admin_public_quote_requests"))
        with engine().begin() as conn:
            result = conn.execute(text("""
                update public.v2_public_quote_requests
                set quoted_amount_kes=:amount,status='quoted',updated_at=now()
                where id=cast(:id as uuid) and status in ('requested','quoted')
            """), {"amount": amount, "id": request_id})
        if result.rowcount != 1:
            abort(404)
        flash("Quote saved. The customer can view it using their private quote link.", "success")
        return redirect(url_for("admin_public_quote_requests"))
