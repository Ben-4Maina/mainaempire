"""Focused Vanman MVP finance workflows built on the existing workspace-isolated record store.

Invoices, expenses and manually confirmed payment allocations are stored in the
existing RLS-protected v2_suite_records table. No destructive schema changes.
"""
import json
import csv
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from flask import Blueprint, Response, abort, flash, redirect, request, url_for
from sqlalchemy import text

bp = Blueprint("vanman_finance_mvp", __name__)

CATEGORIES = (
    "Stock / supplies", "Rent", "Transport", "Utilities", "Salaries",
    "Marketing", "Equipment", "Professional services", "Other",
)
PAYMENT_METHODS = ("M-Pesa", "Bank transfer", "Cash", "Card", "Other")


def csv_safe_cell(value):
    """Neutralize spreadsheet formula prefixes in exported user-controlled text."""
    value = "" if value is None else str(value)
    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def finance_csv(rows):
    """Build a UTF-8 CSV export with a stable, documented header."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("record_type", "reference", "description", "amount_kes", "date", "status"))
    for row in rows:
        metadata = row.get("metadata") or {}
        writer.writerow(tuple(csv_safe_cell(value) for value in (
            row.get("record_type"), metadata.get("invoice_number") or metadata.get("payment_reference") or "",
            row.get("title"), row.get("amount_kes"), row.get("due_at") or row.get("created_at") or "",
            row.get("status"),
        )))
    return output.getvalue()



def _money(value, label):
    try:
        amount = Decimal(str(value or "")).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid " + label + " amount.")
    if not amount.is_finite() or amount <= 0 or amount > Decimal("999999999999.99"):
        raise ValueError("The " + label + " amount must be greater than zero.")
    return amount


def _valid_iso_date(value):
    """Return true only for a real calendar date in ISO YYYY-MM-DD form."""
    try:
        return date.fromisoformat(str(value or "").strip()).isoformat() == str(value or "").strip()
    except (TypeError, ValueError):
        return False


def _text(value, label, minimum=2, maximum=180):
    result = str(value or "").strip()
    if not minimum <= len(result) <= maximum:
        raise ValueError(f"Enter {label} using {minimum}–{maximum} characters.")
    return result


def register(app, helpers):
    current_user = helpers["current_user"]
    require_login = helpers["require_login"]
    workspace = helpers["workspace"]
    user_db = helpers["user_db"]
    page = helpers["page"]

    def records(conn, w, kinds):
        return [dict(row) for row in conn.execute(text("""
            select id::text, record_type, title, details, amount_kes, due_at,
                   status, metadata, created_at
              from public.v2_suite_records
             where workspace_id=cast(:w as uuid)
               and product_key='profitpilot'
               and record_type = any(:kinds)
             order by created_at desc limit 500
        """), {"w": w["id"], "kinds": list(kinds)}).mappings()]

    @bp.get("/app/finance")
    @require_login
    def overview():
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read"):
            abort(403)
        with user_db(user) as conn:
            rows = records(conn, w, ("invoice", "expense", "income"))
        invoices = [r for r in rows if r["record_type"] == "invoice"]
        expenses = [r for r in rows if r["record_type"] == "expense"]
        income = [r for r in rows if r["record_type"] == "income"]
        revenue = sum((Decimal(str(r["amount_kes"] or 0)) for r in income), Decimal("0"))
        expense_total = sum((Decimal(str(r["amount_kes"] or 0)) for r in expenses if r.get("status") == "completed"), Decimal("0"))
        receivables = sum((max(Decimal("0"), Decimal(str(r["amount_kes"] or 0)) -
                              Decimal(str((r.get("metadata") or {}).get("paid_amount_kes", "0"))))
                           for r in invoices), Decimal("0"))
        return page("Business overview", """
        <style>
        .mvp-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:18px 0}
        .mvp-kpi{padding:18px;border:1px solid #2a3c56;border-radius:14px;background:#101d30}
        .mvp-kpi small{display:block;color:#a9bad0}.mvp-kpi strong{display:block;font-size:25px;margin:8px 0;color:#fff}
        .mvp-actions{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
        .mvp-action{display:block;padding:17px;border:1px solid #30445f;border-radius:13px;background:#111f33;color:#edf4ff;text-decoration:none}
        .mvp-action small{display:block;color:#a9bad0;margin-top:6px;line-height:1.5}
        </style>
        <div class=heading><div><div class=eyebrow>VANMAN · SMALL BUSINESS MVP</div><h1>Business overview</h1>
        <p class=muted>{{ w.name }} · Figures are calculated from records saved in this workspace.</p></div></div>
        <section class=mvp-kpis>
          <article class=mvp-kpi><small>Money received / recorded income</small><strong>KSh {{ '{:,.2f}'.format(revenue) }}</strong></article>
          <article class=mvp-kpi><small>Recorded expenses</small><strong>KSh {{ '{:,.2f}'.format(expense_total) }}</strong></article>
          <article class=mvp-kpi><small>Net recorded result</small><strong>KSh {{ '{:,.2f}'.format(revenue-expense_total) }}</strong></article>
          <article class=mvp-kpi><small>Unpaid invoice balance</small><strong>KSh {{ '{:,.2f}'.format(receivables) }}</strong></article>
        </section>
        <div class=mvp-actions>
          <a class=mvp-action href="{{ url_for('vanman_finance_mvp.invoices') }}"><strong>＋ Create an invoice</strong><small>Issue an invoice and record partial or full payments.</small></a>
          <a class=mvp-action href="{{ url_for('vanman_finance_mvp.expenses') }}"><strong>＋ Record an expense</strong><small>Capture daily business costs with a category and payment method.</small></a>
          <a class=mvp-action href="{{ url_for('vanman_finance_mvp.receipt_inbox') }}"><strong>▣ Receipt inbox</strong><small>Capture receipts, review details and approve expenses before they affect totals.</small></a>
          <a class=mvp-action href="{{ url_for('vanman_suite.product',slug='profitpilot') }}"><strong>Finance records</strong><small>Open existing finance records and history.</small></a>
        </div>
        <p class=muted style="margin-top:16px">This is an operational cash-recording view, not statutory double-entry accounting, tax filing or a bank statement. Only payments you record here are included; bank/M-Pesa reconciliation is not automatic yet.</p>
        """, w=w, revenue=revenue, expense_total=expense_total, receivables=receivables)

    @bp.route("/app/invoices", methods=["GET", "POST"])
    @require_login
    def invoices():
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read" if request.method == "GET" else "finance.write"):
            abort(403)
        if request.method == "POST":
            try:
                customer = _text(request.form.get("customer"), "customer name", 2, 120)
                title = _text(request.form.get("title"), "invoice description", 2, 180)
                amount = _money(request.form.get("amount_kes"), "invoice")
                due = (request.form.get("due_at") or "").strip() or None
                if due and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due):
                    raise ValueError("Choose a valid invoice due date.")
                invoice_id = str(uuid4())
                invoice_no = "VM-" + invoice_id[:8].upper()
                metadata = json.dumps({
                    "invoice_number": invoice_no, "customer_name": customer,
                    "customer_email": str(request.form.get("customer_email") or "").strip()[:254],
                    "paid_amount_kes": "0.00", "payment_status": "unpaid",
                    "currency": "KES", "document_version": 1,
                })
                with user_db(user) as conn:
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,amount_kes,due_at,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'profitpilot','invoice',:title,:details,:amount,
                          cast(:due as date),'open',cast(:metadata as jsonb))
                    """), {"id": invoice_id, "w": w["id"], "u": user["id"],
                           "title": title, "details": "Invoice for " + customer,
                           "amount": amount, "due": due, "metadata": metadata})
                flash("Invoice created. Share or send it after checking the details.", "success")
                return redirect(url_for("vanman_finance_mvp.invoices"))
            except ValueError as exc:
                flash(str(exc), "error")
        with user_db(user) as conn:
            rows = records(conn, w, ("invoice",))
        return page("Invoices", """
        <div class=heading><div><div class=eyebrow>VANMAN MVP · SALES</div><h1>Invoices</h1><p class=muted>Create clear invoices and keep track of what customers owe.</p></div><a class="button secondary" href="{{ url_for('vanman_finance_mvp.overview') }}">Business overview</a></div>
        <div class=split><section class=panel><h2>Create invoice</h2>
        <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Customer name<input name=customer required maxlength=120></label>
        <label class=field>Customer email (optional)<input name=customer_email type=email maxlength=254></label>
        <label class=field>What are you charging for?<input name=title required minlength=2 maxlength=180></label>
        <label class=field>Amount (KSh)<input name=amount_kes type=number min=0.01 step=0.01 required></label>
        <label class=field>Due date (optional)<input name=due_at type=date></label>
        <button class=button>Create invoice</button></form></section>
        <section class=panel><h2>Recent invoices</h2>{% for r in rows %}
        <div class=row><div><strong>{{ r.metadata.invoice_number }} · {{ r.title }}</strong><small>{{ r.metadata.customer_name }} · KSh {{ '{:,.2f}'.format(r.amount_kes or 0) }} · Paid KSh {{ '{:,.2f}'.format(r.metadata.paid_amount_kes|float) }}</small><small>{{ r.due_at or 'No due date' }} · {{ r.metadata.payment_status|title }}</small></div></div>
        <form method=post action="{{ url_for('vanman_finance_mvp.record_payment',invoice_id=r.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <div class=fields><label class=field>Payment received (KSh)<input name=amount_kes type=number min=0.01 step=0.01 required></label>
        <label class=field>Method<select name=method>{% for method in methods %}<option>{{ method }}</option>{% endfor %}</select></label>
        <label class=field>Reference<input name=reference required minlength=2 maxlength=100 placeholder="M-Pesa code / bank ref / receipt no."></label></div>
        <button class="button secondary">Record payment</button></form>
        {% else %}<p class=muted>No invoices yet. Create your first invoice above.</p>{% endfor %}</section></div>
        <p class=muted>Payment entries here are manually confirmed by your team. They are not automatically reconciled with M-Pesa or bank accounts, and do not replace Paystack webhook verification.</p>
        """, rows=rows, methods=PAYMENT_METHODS)

    @bp.post("/app/invoices/<invoice_id>/payment")
    @require_login
    def record_payment(invoice_id):
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.write"):
            abort(403)
        try:
            amount = _money(request.form.get("amount_kes"), "payment")
            method = str(request.form.get("method") or "").strip()
            reference = _text(request.form.get("reference"), "payment reference", 2, 100)
            if method not in PAYMENT_METHODS:
                raise ValueError("Choose a valid payment method.")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("vanman_finance_mvp.invoices"))
        with user_db(user) as conn:
            invoice = conn.execute(text("""
                select id::text,title,amount_kes,metadata
                  from public.v2_suite_records
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                   and product_key='profitpilot' and record_type='invoice'
                 for update
            """), {"id": invoice_id, "w": w["id"]}).mappings().first()
            if not invoice:
                abort(404)
            meta = invoice["metadata"] or {}
            paid = Decimal(str(meta.get("paid_amount_kes", "0")))
            total = Decimal(str(invoice["amount_kes"] or 0))
            if paid + amount > total:
                flash("Payment exceeds the remaining invoice balance.", "error")
                return redirect(url_for("vanman_finance_mvp.invoices"))
            duplicate = conn.execute(text("""
                select 1 from public.v2_suite_records
                 where workspace_id=cast(:w as uuid) and product_key='profitpilot'
                   and record_type='income' and metadata->>'payment_reference'=:ref
                 limit 1
            """), {"w": w["id"], "ref": reference}).first()
            if duplicate:
                flash("That payment reference has already been recorded in this workspace.", "error")
                return redirect(url_for("vanman_finance_mvp.invoices"))
            new_paid = paid + amount
            payment_id = str(uuid4())
            payment_meta = json.dumps({
                "source": "manual_invoice_reconciliation", "invoice_id": invoice_id,
                "invoice_number": meta.get("invoice_number"), "payment_reference": reference,
                "payment_method": method, "customer_name": meta.get("customer_name"),
                "confirmed_by_workspace_user": True,
            })
            conn.execute(text("""
                insert into public.v2_suite_records
                  (id,workspace_id,created_by,product_key,record_type,title,details,
                   amount_kes,status,metadata)
                values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                  'profitpilot','income',:title,:details,:amount,'completed',cast(:metadata as jsonb))
            """), {"id": payment_id, "w": w["id"], "u": user["id"],
                   "title": "Payment for " + str(meta.get("invoice_number") or invoice["title"]),
                   "details": method + " · " + reference, "amount": amount,
                   "metadata": payment_meta})
            meta.update({"paid_amount_kes": str(new_paid), "payment_status": "paid" if new_paid == total else "partially_paid"})
            conn.execute(text("""
                update public.v2_suite_records set metadata=cast(:metadata as jsonb),
                       status=:status,updated_at=now()
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
            """), {"metadata": json.dumps(meta), "status": "completed" if new_paid == total else "in_progress",
                   "id": invoice_id, "w": w["id"]})
        flash("Payment recorded against the invoice. Verify the reference against your M-Pesa or bank statement.", "success")
        return redirect(url_for("vanman_finance_mvp.invoices"))

    @bp.route("/app/expenses", methods=["GET", "POST"])
    @require_login
    def expenses():
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read" if request.method == "GET" else "finance.write"):
            abort(403)
        if request.method == "POST":
            try:
                vendor = _text(request.form.get("vendor"), "vendor", 2, 120)
                amount = _money(request.form.get("amount_kes"), "expense")
                category = str(request.form.get("category") or "").strip()
                method = str(request.form.get("method") or "").strip()
                date = (request.form.get("expense_date") or "").strip() or None
                if category not in CATEGORIES or method not in PAYMENT_METHODS:
                    raise ValueError("Choose a valid expense category and payment method.")
                if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                    raise ValueError("Choose a valid expense date.")
                rid = str(uuid4())
                metadata = json.dumps({"vendor": vendor, "category": category,
                                       "payment_method": method, "expense_date": date,
                                       "source": "manual_entry"})
                with user_db(user) as conn:
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,amount_kes,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'profitpilot','expense',:title,:details,:amount,'completed',cast(:metadata as jsonb))
                    """), {"id": rid, "w": w["id"], "u": user["id"],
                           "title": vendor, "details": category + " · " + method,
                           "amount": amount, "metadata": metadata})
                flash("Expense saved in your workspace.", "success")
                return redirect(url_for("vanman_finance_mvp.expenses"))
            except ValueError as exc:
                flash(str(exc), "error")
        with user_db(user) as conn:
            rows = records(conn, w, ("expense",))
        return page("Expenses", """
        <div class=heading><div><div class=eyebrow>VANMAN MVP · CASH OUT</div><h1>Expenses</h1><p class=muted>Record everyday costs so your business overview reflects actual entries.</p></div><a class="button secondary" href="{{ url_for('vanman_finance_mvp.overview') }}">Business overview</a></div>
        <div class=split><section class=panel><h2>Record an expense</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Vendor / who was paid<input name=vendor required maxlength=120></label>
        <label class=field>Amount (KSh)<input name=amount_kes type=number min=0.01 step=0.01 required></label>
        <label class=field>Category<select name=category>{% for c in categories %}<option>{{ c }}</option>{% endfor %}</select></label>
        <label class=field>Payment method<select name=method>{% for m in methods %}<option>{{ m }}</option>{% endfor %}</select></label>
        <label class=field>Date<input name=expense_date type=date></label><button class=button>Save expense</button></form>
        <p class=muted><a href="{{ url_for('vanman_finance_mvp.receipt_inbox') }}">Capture a receipt for review →</a></p></section>
        <section class=panel><h2>Recent expenses</h2>{% for r in rows %}<div class=row><div><strong>{{ r.title }}</strong><small>{{ r.metadata.category }} · {{ r.metadata.payment_method }} · {{ r.status|replace('_',' ')|title }}</small></div><strong>KSh {{ '{:,.2f}'.format(r.amount_kes or 0) }}</strong></div>{% else %}<p class=muted>No expenses recorded yet.</p>{% endfor %}</section></div>
        """, rows=rows, categories=CATEGORIES, methods=PAYMENT_METHODS)


    @bp.route("/app/expenses/receipt", methods=["GET", "POST"])
    @require_login
    def receipt_inbox():
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read" if request.method == "GET" else "finance.write"):
            abort(403)
        if request.method == "POST":
            try:
                vendor = _text(request.form.get("vendor"), "vendor", 2, 120)
                amount = _money(request.form.get("amount_kes"), "receipt")
                category = str(request.form.get("category") or "").strip()
                method = str(request.form.get("method") or "").strip()
                date = (request.form.get("expense_date") or "").strip() or None
                reference = _text(request.form.get("receipt_reference"), "receipt reference", 2, 100)
                note = str(request.form.get("note") or "").strip()[:500]
                if category not in CATEGORIES or method not in PAYMENT_METHODS:
                    raise ValueError("Choose a valid expense category and payment method.")
                if date and not _valid_iso_date(date):
                    raise ValueError("Choose a valid receipt date.")
                rid = str(uuid4())
                metadata = json.dumps({
                    "vendor": vendor, "category": category, "payment_method": method,
                    "expense_date": date, "receipt_reference": reference, "receipt_note": note,
                    "source": "receipt_inbox", "review_status": "pending",
                    "human_confirmed_details": True,
                })
                with user_db(user) as conn:
                    conn.execute(text("""
                        insert into public.v2_suite_records
                          (id,workspace_id,created_by,product_key,record_type,title,
                           details,amount_kes,status,metadata)
                        values(cast(:id as uuid),cast(:w as uuid),cast(:u as uuid),
                          'profitpilot','expense',:title,:details,:amount,'pending_review',cast(:metadata as jsonb))
                    """), {"id": rid, "w": w["id"], "u": user["id"],
                           "title": vendor, "details": category + " · " + method,
                           "amount": amount, "metadata": metadata})
                flash("Receipt details saved to the review inbox. They are excluded from expense totals until approved.", "success")
                return redirect(url_for("vanman_finance_mvp.receipt_inbox"))
            except ValueError as exc:
                flash(str(exc), "error")
        with user_db(user) as conn:
            pending = [dict(row) for row in conn.execute(text("""
                select id::text,title,details,amount_kes,status,metadata,created_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid) and product_key='profitpilot'
                   and record_type='expense' and status='pending_review'
                 order by created_at asc limit 200
            """), {"w": w["id"]}).mappings()]
            reviewed = [dict(row) for row in conn.execute(text("""
                select id::text,title,amount_kes,status,metadata,updated_at
                  from public.v2_suite_records
                 where workspace_id=cast(:w as uuid) and product_key='profitpilot'
                   and record_type='expense' and metadata->>'source'='receipt_inbox'
                   and status='completed'
                 order by updated_at desc limit 30
            """), {"w": w["id"]}).mappings()]
        return page("Receipt inbox", """
        <div class=heading><div><div class=eyebrow>FINANCE · EXPENSE CONTROL</div><h1>Receipt inbox</h1>
        <p class=muted>Capture receipt details, check them, and approve them before they enter your expense totals.</p></div>
        <a class="button secondary" href="{{ url_for('vanman_finance_mvp.overview') }}">Business overview</a></div>
        <div class=split><section class=panel><h2>Capture receipt details</h2>
        <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Vendor / merchant<input name=vendor required maxlength=120></label>
        <label class=field>Receipt number / M-Pesa reference<input name=receipt_reference required minlength=2 maxlength=100></label>
        <label class=field>Amount (KSh)<input name=amount_kes type=number min=0.01 step=0.01 required></label>
        <label class=field>Category<select name=category>{% for c in categories %}<option>{{ c }}</option>{% endfor %}</select></label>
        <label class=field>Payment method<select name=method>{% for m in methods %}<option>{{ m }}</option>{% endfor %}</select></label>
        <label class=field>Receipt date<input name=expense_date type=date></label>
        <label class=field>Notes (optional)<textarea name=note maxlength=500 placeholder="What was purchased? Add details to help the reviewer."></textarea></label>
        <button class=button>Save for review</button></form></section>
        <section class=panel><h2>Awaiting approval · {{ pending|length }}</h2>
        {% for r in pending %}<div class=row><div><strong>{{ r.title }} · KSh {{ '{:,.2f}'.format(r.amount_kes or 0) }}</strong>
        <small>{{ r.metadata.category }} · {{ r.metadata.payment_method }} · Ref {{ r.metadata.receipt_reference }}</small>
        <small>{{ r.metadata.expense_date or 'Date not supplied' }} · {{ r.metadata.receipt_note or 'No notes' }}</small></div>
        <form method=post action="{{ url_for('vanman_finance_mvp.approve_receipt',receipt_id=r.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button small">Approve expense</button></form></div>
        {% else %}<p class=muted>No receipts awaiting review.</p>{% endfor %}</section></div>
        <section class=panel style="margin-top:18px"><h2>Recently approved receipts</h2>
        {% for r in reviewed %}<div class=row><div><strong>{{ r.title }}</strong><small>{{ r.metadata.receipt_reference }} · {{ r.metadata.category }}</small></div><strong>KSh {{ '{:,.2f}'.format(r.amount_kes or 0) }}</strong></div>
        {% else %}<p class=muted>No approved receipts yet.</p>{% endfor %}</section>
        <p class=muted>Receipt details are entered by a team member and must be checked against the original receipt. This release does not perform image OCR or connect to bank/M-Pesa statements. Approval records the expense in this workspace only.</p>
        """, pending=pending, reviewed=reviewed, categories=CATEGORIES, methods=PAYMENT_METHODS)

    @bp.post("/app/expenses/receipt/<receipt_id>/approve")
    @require_login
    def approve_receipt(receipt_id):
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.write"):
            abort(403)
        with user_db(user) as conn:
            result = conn.execute(text("""
                update public.v2_suite_records
                   set status='completed',
                       metadata=metadata || jsonb_build_object(
                           'review_status','approved',
                           'approved_by_workspace_user',cast(:u as text),
                           'approved_at',now()::text),
                       updated_at=now()
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                   and product_key='profitpilot' and record_type='expense'
                   and status='pending_review' and metadata->>'source'='receipt_inbox'
                returning id
            """), {"id": receipt_id, "w": w["id"], "u": user["id"]}).first()
        if not result:
            abort(404)
        flash("Receipt approved. The expense is now included in your recorded totals.", "success")
        return redirect(url_for("vanman_finance_mvp.receipt_inbox"))


    @bp.get("/app/finance/export.csv")
    @require_login
    def export_csv():
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read"):
            abort(403)
        with user_db(user) as conn:
            rows = records(conn, w, ("invoice", "expense", "income"))
        content = finance_csv(rows)
        return Response(
            content,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=vanman-finance-export.csv",
                     "Cache-Control": "no-store"},
        )

    @bp.get("/app/invoices/<invoice_id>/print")
    @require_login
    def print_invoice(invoice_id):
        user = current_user()
        w = workspace(user)
        from vanman_v2.role_permissions import role_has_permission
        if not role_has_permission(w.get("role"), "finance.read"):
            abort(403)
        with user_db(user) as conn:
            row = conn.execute(text("""
                select id::text, title, details, amount_kes, due_at, status, metadata, created_at
                  from public.v2_suite_records
                 where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)
                   and product_key='profitpilot' and record_type='invoice'
            """), {"id": invoice_id, "w": w["id"]}).mappings().first()
        if not row:
            abort(404)
        invoice = dict(row)
        invoice["metadata"] = invoice.get("metadata") or {}
        paid = Decimal(str(invoice["metadata"].get("paid_amount_kes", "0")))
        total = Decimal(str(invoice.get("amount_kes") or 0))
        return page("Invoice " + str(invoice["metadata"].get("invoice_number", "")), """
        <style>
        .invoice-sheet{max-width:760px;margin:20px auto;padding:36px;background:#fff;color:#172033;border-radius:14px}
        .invoice-sheet h1,.invoice-sheet h2,.invoice-sheet strong{color:#172033}
        .invoice-sheet .muted{color:#64748b}
        .invoice-line{display:flex;justify-content:space-between;gap:18px;padding:12px 0;border-bottom:1px solid #e2e8f0}
        @media print{body{background:#fff!important;color:#172033!important}.top,.footer,.no-print{display:none!important}.wrap{max-width:none;margin:0;padding:0}.invoice-sheet{max-width:none;margin:0;padding:18mm;border:0;box-shadow:none;border-radius:0}}
        </style>
        <div class=no-print><a class="button secondary" href="{{ url_for('vanman_finance_mvp.invoices') }}">Back to invoices</a> <button class=button onclick="window.print()">Print / Save PDF</button></div>
        <article class=invoice-sheet><div class=eyebrow>VANMAN · INVOICE</div><h1>{{ invoice.metadata.invoice_number }}</h1>
        <p class=muted>{{ w.name }} · Issued {{ invoice.created_at.strftime('%d %b %Y') }}</p>
        <div class=invoice-line><span>Bill to</span><strong>{{ invoice.metadata.customer_name }}</strong></div>
        <div class=invoice-line><span>Description</span><strong>{{ invoice.title }}</strong></div>
        <div class=invoice-line><span>Due date</span><strong>{{ invoice.due_at or 'On receipt' }}</strong></div>
        <div class=invoice-line><span>Total</span><strong>KSh {{ '{:,.2f}'.format(total) }}</strong></div>
        <div class=invoice-line><span>Paid</span><strong>KSh {{ '{:,.2f}'.format(paid) }}</strong></div>
        <div class=invoice-line><span>Balance due</span><strong>KSh {{ '{:,.2f}'.format(total-paid) }}</strong></div>
        <p class=muted>Payment status: {{ invoice.metadata.payment_status|default('unpaid')|replace('_',' ')|title }}</p>
        <p class=muted>This document reflects the invoice record currently saved in this Vanman workspace.</p></article>
        """, invoice=invoice, total=total, paid=paid, w=w)

    app.register_blueprint(bp)
