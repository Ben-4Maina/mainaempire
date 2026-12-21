"""Business Pulse: a workspace-scoped daily action list for Vanman customers.

This is a read-only operating overview. It surfaces work already present in the
workspace and links users to the relevant module; it never changes records.
"""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort
from sqlalchemy import text

from vanman_v2.role_permissions import role_has_permission

bp = Blueprint("vanman_business_pulse", __name__)


def compose_priorities(overdue_invoices=(), stale_deals=(), open_tickets=(), low_stock=()):
    """Return concise, actionable items; callers provide already scoped records."""
    items = []
    for row in overdue_invoices:
        try:
            total = Decimal(str(row.get("amount_kes") or 0))
            paid = Decimal(str((row.get("metadata") or {}).get("paid_amount_kes") or 0))
            balance = max(Decimal("0"), total - paid)
        except (InvalidOperation, ValueError, TypeError):
            continue
        if balance <= 0:
            continue
        items.append({
            "priority": "High", "kind": "Payment follow-up",
            "title": "Collect payment · " + str((row.get("metadata") or {}).get("invoice_number") or row.get("title") or "Invoice"),
            "detail": "KSh " + format(balance, ",.2f") + " outstanding",
            "url": "/app/invoices", "amount": balance,
        })
    for row in stale_deals:
        items.append({
            "priority": "Medium", "kind": "Sales follow-up",
            "title": "Follow up · " + str(row.get("title") or "Sales opportunity"),
            "detail": (str(row.get("contact_name") or "No linked contact") +
                       " · KSh " + format(Decimal(str(row.get("value_kes") or 0)), ",.2f")),
            "url": "/app/crm/deals", "amount": Decimal("0"),
        })
    for row in open_tickets:
        items.append({
            "priority": "Medium", "kind": "Customer support",
            "title": "Respond · " + str(row.get("subject") or "Support request"),
            "detail": str(row.get("priority") or "Normal").title() + " priority · " +
                      str(row.get("ticket_number") or ""),
            "url": "/app/desk", "amount": Decimal("0"),
        })
    for row in low_stock:
        items.append({
            "priority": "High", "kind": "Stock replenishment",
            "title": "Restock · " + str(row.get("title") or row.get("metadata", {}).get("sku") or "Item"),
            "detail": str(row.get("details") or "Stock is at or below its alert threshold."),
            "url": "/app/suite/commercepilot", "amount": Decimal("0"),
        })
    rank = {"High": 0, "Medium": 1, "Low": 2}
    return sorted(items, key=lambda item: (rank.get(item["priority"], 9), item["kind"], item["title"]))


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    page = helpers["page"]

    @bp.get("/app/business-pulse")
    @require_login
    def business_pulse():
        user = current_user()
        w = workspace(user)
        if not role_has_permission(w.get("role"), "analytics.read"):
            abort(403)

        with user_db(user) as conn:
            overdue = [dict(row) for row in conn.execute(text("""
                select id::text, title, amount_kes, due_at, metadata
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid)
                   and product_key='profitpilot' and record_type='invoice'
                   and due_at < current_date
                   and lower(coalesce(status,'')) not in ('paid','cancelled','void')
                 order by due_at asc limit 100
            """), {"w": w["id"]}).mappings()]
            stale = [dict(row) for row in conn.execute(text("""
                select d.title, d.value_kes, c.name as contact_name
                  from public.v2_crm_deals d
                  left join public.v2_crm_contacts c
                    on c.id=d.contact_id and c.workspace_id=d.workspace_id
                 where d.workspace_id=cast(:w as uuid)
                   and d.stage not in ('won','lost')
                   and d.updated_at < now() - interval '7 days'
                 order by d.updated_at asc limit 100
            """), {"w": w["id"]}).mappings()]
            tickets = [dict(row) for row in conn.execute(text("""
                select ticket_number, subject, priority
                  from public.v2_desk_tickets
                 where workspace_id=cast(:w as uuid)
                   and lower(coalesce(status,'')) not in ('resolved','closed')
                 order by case lower(coalesce(priority,'normal'))
                   when 'urgent' then 0 when 'high' then 1 when 'medium' then 2 else 3 end,
                   created_at asc limit 100
            """), {"w": w["id"]}).mappings()]
            from vanman_v2.automation_centre import inventory_low_stock_events
            stock = inventory_low_stock_events(conn, w["id"])

        actions = compose_priorities(overdue, stale, tickets, stock)
        counts = {
            "urgent": sum(1 for item in actions if item["priority"] == "High"),
            "sales": len(stale), "support": len(tickets),
            "payments": sum(1 for item in actions if item["kind"] == "Payment follow-up"),
            "stock": len(stock),
        }
        return page("Business Pulse", """
        <style>
        .pulse-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin:20px 0}
        .pulse-kpi{background:#fff;border:1px solid #e5dfd4;border-radius:9px;padding:17px}
        .pulse-kpi span{display:block;color:#68736f;font-size:12px}
        .pulse-kpi strong{display:block;font-size:26px;margin-top:7px;color:#263e42}
        .pulse-list{display:grid;gap:10px}
        .pulse-item{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:16px;border:1px solid #e5dfd4;border-radius:9px;background:#fffefa}
        .pulse-item h3{font-size:15px;margin:0 0 5px}.pulse-item p{margin:0;color:#68736f;font-size:12px;line-height:1.5}
        .pulse-tag{font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#72542c}
        .pulse-item a{white-space:nowrap;color:#263e42;font-weight:700;text-decoration:none;border:1px solid #d8d0c2;border-radius:7px;padding:8px 11px}
        @media(max-width:600px){.pulse-item{align-items:flex-start;flex-direction:column}.pulse-item a{width:100%;text-align:center}}
        </style>
        <div class=heading><div><div class=eyebrow>YOUR DAILY OPERATING BRIEF</div><h1>Business Pulse</h1>
        <p class=muted>See what needs attention today, then jump straight to the right workspace.</p></div>
        <a class="button secondary" href="{{ url_for('analytics') }}">View analytics</a></div>
        <section class=pulse-kpis>
          <article class=pulse-kpi><span>High-priority actions</span><strong>{{ counts.urgent }}</strong></article>
          <article class=pulse-kpi><span>Overdue invoices</span><strong>{{ counts.payments }}</strong></article>
          <article class=pulse-kpi><span>Stale sales deals</span><strong>{{ counts.sales }}</strong></article>
          <article class=pulse-kpi><span>Open support tickets</span><strong>{{ counts.support }}</strong></article>
          <article class=pulse-kpi><span>Low-stock items</span><strong>{{ counts.stock }}</strong></article>
        </section>
        <section class=panel><div class=heading><div><h2>Recommended next actions</h2>
        <p class=muted>Generated from records in {{ w.name }}. Nothing is changed automatically.</p></div>
        <a class="button small secondary" href="{{ url_for('vanman_automation.index') }}">Open Automation Centre</a></div>
        <div class=pulse-list>{% for item in actions %}
          <article class=pulse-item><div><span class=pulse-tag>{{ item.priority }} · {{ item.kind }}</span>
          <h3>{{ item.title }}</h3><p>{{ item.detail }}</p></div>
          <a href="{{ item.url }}">Review now →</a></article>
        {% else %}<p class=muted>No urgent items were found in the records checked. Keep your invoices, sales, stock and support records up to date to make this view more useful.</p>{% endfor %}</div></section>
        <p class=muted style="margin-top:14px">Business Pulse is an operational checklist, not a prediction or accounting statement. It can only surface information already recorded in this workspace. Confirm details before taking financial or customer-facing action.</p>
        """, actions=actions, counts=counts, w=w)

    app.register_blueprint(bp)
