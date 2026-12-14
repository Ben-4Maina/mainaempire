"""Customer self-service account controls and workspace data export."""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, redirect, request, send_file, url_for
from sqlalchemy import text
from io import BytesIO

bp = Blueprint("vanman_account", __name__)

# Deliberate allowlist: never export credentials, webhook payloads, API secrets,
# payment-provider authorization data, or platform-wide administrator records.
ACCOUNT_EXPORT_TABLES = (
    "v2_crm_contacts",
    "v2_crm_deals",
    "v2_autobiz_tasks",
    "v2_autobiz_appointments",
    "v2_desk_tickets",
    "v2_service_orders",
    "v2_files",
)


def valid_profile(full_name, phone):
    full_name = str(full_name or "").strip()
    phone = str(phone or "").strip()
    if not 2 <= len(full_name) <= 120:
        raise ValueError("Your name must contain between 2 and 120 characters.")
    if len(phone) > 40 or (phone and not re.fullmatch(r"[+0-9() .-]{7,40}", phone)):
        raise ValueError("Enter a valid phone number (up to 40 characters).")
    return full_name, phone


def register(app, h):
    current_user = h["current_user"]
    require_login = h["require_login"]
    workspace = h["workspace"]
    user_db = h["user_db"]
    page = h["page"]
    engine = h["engine"]

    @bp.get("/app/account")
    @require_login
    def account_home():
        user = current_user()
        w = workspace(user)
        with user_db(user) as conn:
            profile = conn.execute(text("""
                select full_name, phone, avatar_url, created_at
                from public.v2_profiles where id=cast(:u as uuid)
            """), {"u": user["id"]}).mappings().first()
        profile = dict(profile or {})
        return page("Account & security", """<div class=heading><div><div class=eyebrow>PERSONAL ACCOUNT</div><h1>Account management</h1><p class=muted>Update your personal details, secure your sign-in and export the business data in your active workspace.</p></div></div>
        <div class=split>
        <section class=panel><h2>Personal profile</h2><p class=muted>Your email address is {{ email }}. To protect account ownership, email changes are not offered here.</p>
        <form method=post action="{{ url_for('vanman_account.account_profile') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>Full name<input name=full_name required minlength=2 maxlength=120 value="{{ profile.full_name or '' }}"></label>
        <label class=field>Phone number<input name=phone maxlength=40 value="{{ profile.phone or '' }}" placeholder="+254..."></label>
        <button class=button>Save personal details</button></form></section>
        <section class=panel><h2>Password & sign-in</h2><p class=muted>Use a unique password of at least 12 characters. Your password is sent directly to Supabase Auth over HTTPS and is never stored by Vanman.</p>
        <form method=post action="{{ url_for('vanman_account.account_password') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}">
        <label class=field>New password<input type=password name=new_password required minlength=12 autocomplete=new-password></label>
        <label class=field>Confirm new password<input type=password name=confirm_password required minlength=12 autocomplete=new-password></label>
        <button class=button>Update password</button></form></section></div>
        <section class=panel><h2>Workspace data export</h2><p class=muted>Download a private JSON copy of records in <strong>{{ workspace_name }}</strong>. The export includes CRM contacts and deals, tasks, appointments, support tickets, orders and file metadata. It excludes passwords, access tokens, API keys, webhook payloads and payment authorization credentials.</p>
        <a class=button href="{{ url_for('vanman_account.account_export') }}">Download my workspace data</a>
        <p class=brief>Only records belonging to your active workspace are included. File contents are not bundled; download individual files from Desk & Cloud.</p></section>
        <section class=panel><h2>Account security</h2><div class=row><div><strong>Authenticated session</strong><small>Signed in as {{ email }}</small></div><span class=status>Active</span></div><div class=row><div><strong>Workspace access</strong><small>{{ workspace_name }} · {{ role }}</small></div><span class=status>Verified membership</span></div><p class=muted>Sign out from the navigation menu when using a shared device. For account recovery, use the Forgot password link on the sign-in page.</p></section>
        """, profile=profile, email=user.get("email", ""), workspace_name=w["name"], role=w["role"])

    @bp.post("/app/account/profile")
    @require_login
    def account_profile():
        user = current_user()
        try:
            full_name, phone = valid_profile(request.form.get("full_name"), request.form.get("phone"))
            with user_db(user) as conn:
                conn.execute(text("""
                    insert into public.v2_profiles(id,full_name,phone,updated_at)
                    values(cast(:u as uuid),:name,:phone,now())
                    on conflict(id) do update set full_name=excluded.full_name,
                      phone=excluded.phone,updated_at=now()
                """), {"u": user["id"], "name": full_name, "phone": phone})
            flash("Your personal details have been updated.", "success")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for("vanman_account.account_home"))

    @bp.post("/app/account/password")
    @require_login
    def account_password():
        user = current_user()
        password = str(request.form.get("new_password") or "")
        confirm = str(request.form.get("confirm_password") or "")
        if len(password) < 12 or len(password) > 128:
            flash("Choose a password between 12 and 128 characters.", "error")
            return redirect(url_for("vanman_account.account_home"))
        if password != confirm:
            flash("The password confirmation does not match.", "error")
            return redirect(url_for("vanman_account.account_home"))
        base = os.getenv("SUPABASE_URL", "").rstrip("/")
        anon = os.getenv("SUPABASE_ANON_KEY", "")
        token = __import__("flask").session.get("access_token", "")
        if not base or not anon or not token:
            abort(503)
        req = urllib.request.Request(
            base + "/auth/v1/user",
            data=json.dumps({"password": password}).encode("utf-8"),
            headers={"apikey": anon, "Authorization": "Bearer " + token,
                     "Content-Type": "application/json"},
            method="PUT",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                response.read()
            flash("Your password has been updated.", "success")
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode("utf-8"))
                message = detail.get("msg") or detail.get("message") or "Password update was rejected."
            except Exception:
                message = "Password update was rejected by Supabase Auth."
            flash(str(message)[:180], "error")
        except Exception:
            current_app.logger.exception("Supabase password update failed")
            flash("Password service is temporarily unavailable. Please try again.", "error")
        return redirect(url_for("vanman_account.account_home"))

    @bp.get("/app/account/export")
    @require_login
    def account_export():
        user = current_user()
        w = workspace(user)
        export = {
            "format": "vanman-workspace-export-v1",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "workspace": {"id": w["id"], "name": w["name"], "role": w["role"]},
            "account": {"user_id": user["id"], "email": user.get("email", "")},
            "records": {},
            "excluded": ["passwords", "session tokens", "API keys", "webhook payloads",
                         "payment authorization credentials", "raw file contents"],
        }
        with user_db(user) as conn:
            for table in ACCOUNT_EXPORT_TABLES:
                rows = conn.execute(
                    text(f"select to_jsonb(r) as record from public.{table} r "
                         "where r.workspace_id=cast(:w as uuid) order by r.created_at"),
                    {"w": w["id"]},
                ).mappings().all()
                export["records"][table] = [row["record"] for row in rows]
            profile = conn.execute(text("""
                select full_name,phone,avatar_url,created_at,updated_at
                from public.v2_profiles where id=cast(:u as uuid)
            """), {"u": user["id"]}).mappings().first()
            export["profile"] = dict(profile) if profile else None
        payload = json.dumps(export, ensure_ascii=False, indent=2, default=str).encode("utf-8")
        buffer = BytesIO(payload)
        response = send_file(buffer, mimetype="application/json", as_attachment=True,
                             download_name="vanman-workspace-export.json")
        response.headers["Cache-Control"] = "private, no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.register_blueprint(bp)
