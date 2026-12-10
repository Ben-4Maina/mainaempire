"""Admin-only live integration checks for Vanman V2.

Checks never display credentials or create payments, orders, or delivery jobs.
"""
import json
import os
import urllib.error
import urllib.request

from flask import Blueprint, flash, redirect, url_for
from sqlalchemy import text

bp = Blueprint("vanman_integrations", __name__)

def _clean_paystack_text(value, limit=220):
    """Keep provider diagnostics useful without ever logging credential material."""
    value = str(value or "").replace("\x00", " ")
    value = value.replace("\r", " ").replace("\n", " ")
    value = __import__("re").sub(r"(?i)\b(?:sk|pk|rk)_(?:test|live)_[A-Za-z0-9_-]+", "[redacted-key]", value)
    value = __import__("re").sub(r"(?i)(authorization\s*[:=]\s*bearer\s+)\S+", r"\1[redacted]", value)
    value = __import__("re").sub(r"(?i)(secret|token|password)(\s*[:=]\s*)[^,; ]+", r"\1\2[redacted]", value)
    return " ".join(value.split())[:limit]


def _paystack_http_diagnostic(exc):
    """Extract only safe, bounded response details from a Paystack HTTPError."""
    raw = b""
    try:
        raw = exc.read(8192)
    except Exception:
        pass
    content_type = _clean_paystack_text(exc.headers.get("Content-Type", "") if exc.headers else "", 80)
    server = _clean_paystack_text(exc.headers.get("Server", "") if exc.headers else "", 80)
    request_id = ""
    if exc.headers:
        for header in ("x-request-id", "x-correlation-id", "cf-ray", "request-id"):
            value = exc.headers.get(header)
            if value:
                request_id = _clean_paystack_text(value, 100)
                break

    message = ""
    code = ""
    error_type = ""
    next_step = ""
    if raw:
        decoded = raw.decode("utf-8", errors="replace")
        try:
            payload = json.loads(decoded)
            message = _clean_paystack_text(payload.get("message", ""))
            code = _clean_paystack_text(payload.get("code", ""), 80)
            error_type = _clean_paystack_text(payload.get("type", ""), 80)
            meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
            next_step = _clean_paystack_text(meta.get("nextStep") or meta.get("next_step") or "")
        except (ValueError, AttributeError, TypeError):
            # Do not expose arbitrary HTML or an unstructured upstream response.
            message = _clean_paystack_text(__import__("re").sub(r"<[^>]*>", " ", decoded), 180)

    parts = ["HTTP " + str(exc.code)]
    if message:
        parts.append(message)
    elif content_type:
        parts.append("The upstream response contained no readable JSON error message (content type: " + content_type + ").")
    else:
        parts.append("The upstream response body was empty.")
    if code:
        parts.append("Provider code: " + code + ".")
    if error_type:
        parts.append("Error type: " + error_type + ".")
    if next_step:
        parts.append("Paystack next step: " + next_step)
    if request_id:
        parts.append("Provider request ID: " + request_id + ".")
    elif server:
        parts.append("Upstream server: " + server + ".")
    return _clean_paystack_text(" ".join(parts), 650), {
        "content_type": content_type or "unknown",
        "server": server or "unknown",
        "request_id": request_id or "not supplied",
        "provider_code": code or "not supplied",
        "provider_type": error_type or "not supplied",
    }



def _paystack_unauthenticated_probe(timeout=8):
    """Check whether Paystack's API edge is reachable without sending credentials."""
    request = urllib.request.Request(
        "https://api.paystack.co/balance",
        headers={
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status), _clean_paystack_text(
                response.headers.get("Server", "") if response.headers else "", 80
            )
    except urllib.error.HTTPError as exc:
        # 401 is expected for a reachable endpoint with no authentication.
        server = _clean_paystack_text(
            exc.headers.get("Server", "") if exc.headers else "", 80
        )
        return int(exc.code), server
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, ""


def register(app, helpers):
    require_admin = helpers["require_admin"]
    engine = helpers["engine"]
    page = helpers["page"]

    @bp.get("/")
    @require_admin
    def index():
        status = {
            "Supabase Auth": bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY")),
            "Supabase database credentials": bool(os.getenv("SUPABASE_DB_URL")),
            "Gemini API key": bool(os.getenv("GEMINI_API_KEY")),
            "Paystack API key": bool(os.getenv("PAYSTACK_SECRET_KEY")),
            "Paystack webhook secret": bool(os.getenv("PAYSTACK_WEBHOOK_SECRET")),
            "Brevo API key": bool(os.getenv("BREVO_API_KEY")),
            "Brevo sender address configured": bool(os.getenv("BREVO_SENDER_EMAIL")),
        }
        delivery_worker_enabled = os.getenv("VANMAN_INLINE_DELIVERY_WORKER", "").strip() == "1"
        try:
            with engine().connect() as conn:
                conn.execute(text("select 1"))
            database_live = True
        except Exception:
            app.logger.exception("Admin integration page database check failed")
            database_live = False
        return page(
            "Integration checks",
            """<div class=heading><div><div class=eyebrow>PLATFORM CONTROL</div>
            <h1>Integration checks</h1><p class=muted>Credential presence and live, read-only connectivity checks.
            No secret values are displayed.</p></div></div>
            <section class=panel><h2>Configuration</h2>
            {% for name,configured in status.items() %}
            <div class=row><strong>{{ name }}</strong><span class=status>{{ 'Configured' if configured else 'Missing' }}</span></div>
            {% endfor %}
            <div class=row><strong>Supabase database connection</strong>
            <span class=status>{{ 'Connected' if database_live else 'Not connected' }}</span></div>
            <div class=row><strong>Delivery execution</strong>
            <span class=status>{{ 'Inline worker enabled on this service' if delivery_worker_enabled else 'Automatic worker disabled' }}</span></div>
            </section>
            <div class=split>
            <section class=panel><h2>Test Gemini</h2>
            <p class=muted>Sends a short connectivity prompt to the configured Gemini model.
            It does not create or deliver a customer order.</p>
            <form method=post action="{{ url_for('vanman_integrations.test_gemini') }}">
            <input type=hidden name=csrf_token value="{{ csrf_token() }}">
            <button class=button>Run Gemini test</button></form></section>
            <section class=panel><h2>Test Paystack credentials</h2>
            <p class=muted>Checks the configured backend key with Paystack's read-only balance endpoint.
            No charge, transfer, or transaction is initiated.</p>
            <form method=post action="{{ url_for('vanman_integrations.test_paystack') }}">
            <input type=hidden name=csrf_token value="{{ csrf_token() }}">
            <button class=button>Verify Paystack key</button></form></section>
            <section class=panel><h2>Test Brevo email</h2>
            <p class=muted>Sends one test message only to the configured Vanman administrator email.
            Requires a private Brevo API key and verified sender address. No customer is contacted.</p>
            <form method=post action="{{ url_for('vanman_integrations.test_brevo') }}">
            <input type=hidden name=csrf_token value="{{ csrf_token() }}">
            <button class=button>Send administrator test email</button></form></section>
            </div>
            <p><a href="{{ url_for('admin') }}">Back to administrator console</a></p>""",
            status=status,
            database_live=database_live,
            delivery_worker_enabled=delivery_worker_enabled,
        )

    @bp.post("/gemini")
    @require_admin
    def test_gemini():
        try:
            from vanman_v2.worker import generate
            result = generate(
                "Maina-AI Business Profile",
                "Connectivity test only. Reply with a brief confirmation that Gemini is reachable.",
                timeout=8, max_attempts=1, max_retry_delay=0, max_output_tokens=64,
            )
            flash(
                "Gemini test passed using " + result["model"] +
                ". A response was received; no customer delivery was created.",
                "success",
            )
        except Exception as exc:
            app.logger.warning("Admin-triggered Gemini connectivity test failed: %s", str(exc)[:240])
            message = str(exc).strip()
            if not message or len(message) > 240:
                message = "Gemini connectivity failed. Check the private API key, model setting and Render logs."
            flash("Gemini test failed: " + message, "error")
        return redirect(url_for("vanman_integrations.index"))

    @bp.post("/paystack")
    @require_admin
    def test_paystack():
        key = os.getenv("PAYSTACK_SECRET_KEY", "").strip()
        if not key:
            flash("Paystack backend secret key is missing. Add the secret key privately in Render.", "error")
            return redirect(url_for("vanman_integrations.index"))
        if not key.startswith(("sk_test_", "sk_live_")):
            flash("Paystack key format is not a supported secret-key format. Use the backend secret key (sk_test_ or sk_live_), never a public key.", "error")
            return redirect(url_for("vanman_integrations.index"))

        mode = "test" if key.startswith("sk_test_") else "live"
        req = urllib.request.Request(
            "https://api.paystack.co/balance",
            headers={
                "Authorization": "Bearer " + key,
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not payload.get("status"):
                message = str(payload.get("message") or "Paystack returned an unsuccessful response.")[:180]
                flash("Paystack " + mode + " key was not accepted: " + message, "error")
            else:
                flash("Paystack " + mode + " secret key accepted by its read-only balance API. No payment was made.", "success")
        except urllib.error.HTTPError as exc:
            diagnostic, metadata = _paystack_http_diagnostic(exc)
            # The response body is consumed and sanitized above. Never log request
            # headers, authorization values, full response bodies, or secret keys.
            app.logger.warning(
                "Paystack read-only credential diagnostic: status=%s request_id=%s "
                "content_type=%s server=%s provider_code=%s provider_type=%s",
                exc.code, metadata["request_id"], metadata["content_type"],
                metadata["server"], metadata["provider_code"], metadata["provider_type"],
            )
            if exc.code == 401:
                guidance = "Paystack rejected the " + mode + " secret key (401). " + diagnostic
            elif exc.code == 403:
                # A second request without credentials distinguishes API-edge denial
                # from an authenticated-request/account-policy denial.
                probe_status, probe_server = _paystack_unauthenticated_probe()
                app.logger.warning(
                    "Paystack unauthenticated reachability probe: status=%s server=%s",
                    probe_status if probe_status is not None else "unreachable",
                    probe_server or "not supplied",
                )
                if probe_status == 401:
                    probe_note = (
                        "Unauthenticated probe returned 401 as expected: the API endpoint "
                        "is reachable; the 403 is specific to the authenticated request "
                        "or account/key policy."
                    )
                elif probe_status == 403:
                    probe_note = (
                        "Unauthenticated probe also returned 403: the denial is not caused "
                        "solely by the supplied key. Ask Paystack support to check API-edge, "
                        "account, or network restrictions."
                    )
                elif probe_status is None:
                    probe_note = (
                        "The separate unauthenticated probe could not complete; check "
                        "Render outbound connectivity and retry."
                    )
                else:
                    probe_note = (
                        "Unauthenticated probe returned HTTP " + str(probe_status) +
                        "; include both results when contacting Paystack support."
                    )
                guidance = (
                    "Paystack refused the read-only balance request (403). " +
                    probe_note + " " + diagnostic
                )
            else:
                guidance = "Paystack credential check failed. " + diagnostic
            flash(guidance, "error")
        except (urllib.error.URLError, TimeoutError) as exc:
            app.logger.warning("Paystack credential check could not reach API: %s", str(exc)[:180])
            flash("Vanman could not reach Paystack. Check connectivity and try again.", "error")
        except Exception:
            app.logger.exception("Admin-triggered Paystack credential check failed")
            flash("Paystack check failed unexpectedly. Check Render logs; no payment was made.", "error")
        return redirect(url_for("vanman_integrations.index"))

    @bp.post("/brevo")
    @require_admin
    def test_brevo():
        api_key = os.getenv("BREVO_API_KEY", "").strip()
        sender = os.getenv("BREVO_SENDER_EMAIL", "").strip()
        sender_name = os.getenv("BREVO_SENDER_NAME", "Vanman").strip() or "Vanman"
        recipient = os.getenv("VANMAN_ADMIN_EMAIL", "").strip()
        if not api_key or not sender or not recipient:
            flash("Brevo test is not ready. Configure BREVO_API_KEY and BREVO_SENDER_EMAIL privately in Render; VANMAN_ADMIN_EMAIL must also be set.", "error")
            return redirect(url_for("vanman_integrations.index"))
        payload = {
            "sender": {"name": sender_name, "email": sender},
            "to": [{"email": recipient}],
            "subject": "Vanman Brevo integration test",
            "textContent": "This is a test of Vanman's Brevo transactional email connection. No customer action is required.",
            "htmlContent": "<p>This is a test of Vanman's Brevo transactional email connection.</p><p>No customer action is required.</p>",
        }
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={"api-key": api_key, "Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8") or "{}")
            message_id = str(result.get("messageId") or "")
            app.logger.info("Brevo administrator test accepted; message_id_present=%s", bool(message_id))
            flash("Brevo accepted the administrator test email. Check the Vanman admin inbox.", "success")
        except urllib.error.HTTPError as exc:
            app.logger.warning("Brevo administrator test rejected with HTTP %s", exc.code)
            flash("Brevo rejected the test email (HTTP " + str(exc.code) + "). Check the private API key, sender verification and Brevo account status.", "error")
        except (urllib.error.URLError, TimeoutError, OSError):
            app.logger.warning("Brevo administrator test could not reach the API")
            flash("Vanman could not reach Brevo. Check Render outbound connectivity and retry.", "error")
        except Exception as exc:
            app.logger.warning("Brevo administrator test failed (%s)", type(exc).__name__)
            flash("Brevo test failed unexpectedly. Check the Render logs; no customer email was sent.", "error")
        return redirect(url_for("vanman_integrations.index"))

    app.register_blueprint(bp, url_prefix="/admin/integrations")
