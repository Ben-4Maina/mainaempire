"""Public Vanman newsletter sign-up with double opt-in and Brevo list sync."""
import hashlib
import hmac
import html
import json
import logging
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

from flask import flash, redirect, request, url_for
from sqlalchemy import text

log = logging.getLogger("vanman-v2-newsletter")
CONSENT_VERSION = "vanman-marketing-consent-v1"
CONSENT_COPY = (
    "I agree to receive occasional Vanman One product updates, business tips and offers by email. "
    "I can unsubscribe at any time. My details will be used for this purpose as described in the Vanman privacy notice."
)


def _digest(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def _valid_email(value):
    value = str(value or "").strip().lower()
    return value if len(value) <= 254 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value) else ""


def _api(method, path, payload=None):
    key = os.getenv("BREVO_API_KEY", "").strip().strip("'").strip('"')
    if not key:
        raise RuntimeError("Brevo API key is not configured")
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://api.brevo.com/v3" + path,
        data=data,
        headers={"api-key": key, "Accept": "application/json", "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        raw = response.read().decode("utf-8") or "{}"
        return json.loads(raw)


def _ensure_brevo_list(db_engine):
    with db_engine.begin() as conn:
        found = conn.execute(text(
            "select setting_value from public.v2_newsletter_settings where setting_key='brevo_list_id'"
        )).scalar()
        if found:
            return int(found)
    folders = _api("GET", "/contacts/folders?limit=50")
    folder_rows = folders.get("folders", []) if isinstance(folders, dict) else []
    folder = next((x for x in folder_rows if x.get("name") == "Vanman One"), None)
    if folder:
        folder_id = int(folder["id"])
    else:
        folder_id = int(_api("POST", "/contacts/folders", {"name": "Vanman One"})["id"])
    created = _api("POST", "/contacts/lists", {
        "name": "Vanman One - Confirmed Subscribers",
        "folderId": folder_id,
    })
    list_id = int(created["id"])
    with db_engine.begin() as conn:
        conn.execute(text("""
            insert into public.v2_newsletter_settings(setting_key,setting_value)
            values ('brevo_list_id',:v)
            on conflict (setting_key) do update set setting_value=excluded.setting_value
        """), {"v": str(list_id)})
    return list_id


def _sync_confirmed_contact(db_engine, subscriber):
    list_id = _ensure_brevo_list(db_engine)
    _api("POST", "/contacts", {
        "email": subscriber["email"],
        "listIds": [list_id],
        "updateEnabled": True,
    })
    with db_engine.begin() as conn:
        conn.execute(text("""
            update public.v2_newsletter_subscribers
            set brevo_synced_at=now(),updated_at=now()
            where email=:email and status='confirmed'
        """), {"email": subscriber["email"]})


def _send_confirmation(email, business_name, token):
    sender = os.getenv("BREVO_SENDER_EMAIL", "").strip()
    sender_name = os.getenv("BREVO_SENDER_NAME", "Vanman One").strip() or "Vanman One"
    if not sender:
        raise RuntimeError("Brevo sender is not configured")
    base_url = os.getenv("VANMAN_PUBLIC_URL", "https://vanman-v2.onrender.com").strip().rstrip("/")
    confirm_url = base_url + url_for("vanman_newsletter_confirm", token=token)
    safe_business = html.escape(business_name or "there")
    safe_url = html.escape(confirm_url, quote=True)
    payload = {
        "sender": {"name": sender_name, "email": sender},
        "to": [{"email": email}],
        "subject": "Confirm your Vanman One email subscription",
        "htmlContent": (
            "<!doctype html><html><body style='font-family:Arial,sans-serif;color:#17243a'>"
            "<h2>Confirm your subscription</h2><p>Hello " + safe_business + ",</p>"
            "<p>Please confirm that you want to receive occasional Vanman One product updates, "
            "business tips and offers by email.</p><p><a href='" + safe_url + "'>Confirm my subscription</a></p>"
            "<p>If you did not request this, you can ignore this message.</p></body></html>"
        ),
        "textContent": (
            "Confirm your Vanman One subscription\n\n"
            "Please open this link to confirm: " + confirm_url +
            "\n\nIf you did not request this, ignore this message."
        ),
    }
    _api("POST", "/smtp/email", payload)


def register_newsletter_routes(app, db_engine, page):
    @app.get("/privacy")
    def vanman_newsletter_privacy():
        return page("Vanman privacy notice", """
          <section class=auth><div class=eyebrow>PRIVACY NOTICE</div><h1>Marketing email privacy</h1>
          <p>When you subscribe, Vanman One collects your business name, email address, industry, consent timestamp and the page where you signed up. We use this information to send the product updates, business tips and offers you requested and to record your consent.</p>
          <p>Your email is not added to the marketing list until you confirm the link we email you. The confirmed mailing list is managed through Brevo. We do not sell your subscriber details. You can unsubscribe at any time using the link in a marketing email.</p>
          <p>We retain your subscription and consent record while your subscription is active and keep a minimal suppression record after unsubscribe so we do not email you again. For privacy requests, contact <a href="mailto:vanmanltd052@gmail.com">vanmanltd052@gmail.com</a>.</p>
          <p>This notice applies to the Vanman One marketing subscription form and is separate from information used to operate a paid workspace.</p></section>
        """)

    @app.route("/subscribe", methods=["GET", "POST"])
    def vanman_newsletter_subscribe():
        if request.method == "GET":
            return page("Subscribe to Vanman One", """
              <section class=auth><div class=eyebrow>VANMAN ONE UPDATES</div>
              <h1>Get useful business updates</h1>
              <p>Sign up for occasional product news, practical business tips and offers. Confirm your email before you are added to the mailing list.</p>
              <form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
              <label class=field>Business name<input name=business_name required maxlength=160></label>
              <label class=field>Email address<input type=email name=email required maxlength=254 autocomplete=email></label>
              <label class=field>Industry<select name=industry required><option value="">Choose your industry</option>
              {% for x in industries %}<option>{{ x }}</option>{% endfor %}</select></label>
              <div style="position:absolute;left:-10000px" aria-hidden=true><label>Website<input name=website tabindex=-1 autocomplete=off></label></div>
              <label><input type=checkbox name=marketing_consent value=yes required> I agree to receive occasional Vanman One product updates, business tips and offers by email. I can unsubscribe at any time. See the <a href="/privacy">privacy notice</a>.</label>
              <button class="button full">Send me a confirmation email</button></form>
              <p class=muted>We will not add you to the mailing list until you confirm your email.</p></section>
            """, industries=["Agriculture","Construction","Education","Finance","Healthcare","Hospitality","Logistics","Manufacturing","Professional services","Retail & wholesale","Technology","Other"])
        email = _valid_email(request.form.get("email"))
        business = str(request.form.get("business_name") or "").strip()[:160]
        industry = str(request.form.get("industry") or "").strip()[:100]
        if request.form.get("website", "").strip():
            return page("Subscription request received", "<section class=auth><h1>Thank you</h1><p>If the address is eligible, you will receive a confirmation email.</p></section>")
        if not email or len(business) < 2 or not industry or request.form.get("marketing_consent") != "yes":
            flash("Enter a valid email, business name and industry, and tick the marketing consent box.", "error")
            return redirect(url_for("vanman_newsletter_subscribe"))
        secret = os.getenv("SECRET_KEY", "vanman-newsletter").encode("utf-8")
        rate_key_hash = hmac.new(secret, ("signup:" + email).encode("utf-8"), hashlib.sha256).hexdigest()
        token = secrets.token_urlsafe(32)
        token_hash = _digest(token)
        try:
            with db_engine.begin() as conn:
                count = conn.execute(text("""
                    insert into public.v2_newsletter_rate_limits(rate_key_hash,window_started_at,request_count)
                    values (:rate_key,now(),1)
                    on conflict (rate_key_hash) do update set
                      request_count=case when v2_newsletter_rate_limits.window_started_at < now()-interval '1 hour'
                        then 1 else v2_newsletter_rate_limits.request_count+1 end,
                      window_started_at=case when v2_newsletter_rate_limits.window_started_at < now()-interval '1 hour'
                        then now() else v2_newsletter_rate_limits.window_started_at end
                    returning request_count
                """), {"rate_key": rate_key_hash}).scalar_one()
                if int(count) > 5:
                    flash("Too many sign-up attempts. Please try again later.", "error")
                    return redirect(url_for("vanman_newsletter_subscribe"))
                existing = conn.execute(text("""
                    select status from public.v2_newsletter_subscribers where email=:email
                """), {"email": email}).scalar()
                conn.execute(text("""
                    insert into public.v2_newsletter_subscribers
                      (email,business_name,industry,status,consent_at,consent_version,consent_copy,
                       signup_source,consent_ip_hash,token_hash,token_expires_at)
                    values (:email,:business,:industry,'pending',now(),:version,:copy,
                            'vanman-v2-website',:ip,:token,now()+interval '24 hours')
                    on conflict (email) do update set
                      business_name=excluded.business_name,industry=excluded.industry,status='pending',
                      consent_at=now(),consent_version=excluded.consent_version,consent_copy=excluded.consent_copy,
                      signup_source=excluded.signup_source,consent_ip_hash=excluded.consent_ip_hash,
                      token_hash=excluded.token_hash,token_expires_at=excluded.token_expires_at,
                      unsubscribed_at=null,brevo_synced_at=null,updated_at=now()
                """), {"email": email, "business": business, "industry": industry,
                       "version": CONSENT_VERSION, "copy": CONSENT_COPY, "ip": rate_key_hash, "token": token_hash})
            _send_confirmation(email, business, token)
            return page("Check your email", """
              <section class=auth><div class=eyebrow>ONE MORE STEP</div><h1>Check your inbox</h1>
              <p>We sent a confirmation link to <strong>{{ email }}</strong>. Your address will be added to the Vanman mailing list only after you confirm.</p></section>
            """, email=email)
        except Exception as exc:
            log.warning("Newsletter signup processing failed (%s)", type(exc).__name__)
            return page("Subscription pending", """
              <section class=auth><h1>We could not send the confirmation email</h1>
              <p>Your request was not added to the marketing list. Please try again later or contact Vanman support.</p></section>
            """), 503

    @app.get("/subscribe/confirm/<token>")
    def vanman_newsletter_confirm(token):
        if len(token) > 200:
            return page("Invalid confirmation", "<section class=auth><h1>Invalid link</h1><p>Please request a new subscription confirmation.</p></section>"), 400
        token_hash = _digest(token)
        with db_engine.begin() as conn:
            row = conn.execute(text("""
                select email,business_name,industry from public.v2_newsletter_subscribers
                where token_hash=:token and status='pending' and token_expires_at>now()
                for update
            """), {"token": token_hash}).mappings().first()
            if not row:
                return page("Link expired", "<section class=auth><h1>Link expired or already used</h1><p>Please submit the sign-up form again to receive a fresh confirmation link.</p><a class=button href='/subscribe'>Subscribe</a></section>"), 400
            conn.execute(text("""
                update public.v2_newsletter_subscribers
                set status='confirmed',confirmed_at=now(),token_hash=null,token_expires_at=null,updated_at=now()
                where email=:email
            """), {"email": row["email"]})
        try:
            _sync_confirmed_contact(db_engine, row)
            message = "Your email is confirmed and you have been added to the Vanman One updates list."
        except Exception as exc:
            log.warning("Brevo contact sync failed (%s)", type(exc).__name__)
            message = "Your email is confirmed. The mailing-list sync is pending; you do not need to sign up again."
        return page("Subscription confirmed", "<section class=auth><div class=eyebrow>CONFIRMED</div><h1>Thank you for subscribing</h1><p>" + html.escape(message) + "</p><a class=button href='/'>Return to Vanman One</a></section>")

    @app.get("/subscribe/unsubscribe")
    def vanman_newsletter_unsubscribe():
        email = _valid_email(request.args.get("email"))
        token = request.args.get("token", "")
        secret = os.getenv("SECRET_KEY", "vanman-newsletter").encode("utf-8")
        expected = hmac.new(secret, ("unsubscribe:" + email).encode("utf-8"), hashlib.sha256).hexdigest() if email else ""
        if not email or not hmac.compare_digest(token, expected):
            return page("Invalid unsubscribe link", "<section class=auth><h1>Invalid link</h1><p>This unsubscribe link is not valid.</p></section>"), 400
        with db_engine.begin() as conn:
            conn.execute(text("""
                update public.v2_newsletter_subscribers
                set status='unsubscribed',business_name=null,industry=null,consent_ip_hash=null,
                unsubscribed_at=now(),brevo_synced_at=null,updated_at=now()
                where email=:email
            """), {"email": email})
        try:
            _api("PUT", "/contacts/" + urllib.parse.quote(email, safe=""), {"emailBlacklisted": True})
        except Exception as exc:
            log.warning("Brevo unsubscribe sync failed (%s)", type(exc).__name__)
        return page("Unsubscribed", "<section class=auth><h1>You are unsubscribed</h1><p>You will no longer receive Vanman One marketing emails.</p></section>")
