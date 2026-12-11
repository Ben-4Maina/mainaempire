"""Private Brevo transactional email outbox for Vanman V2.

The worker sends only when both a private API key and sender address are set.
No email is sent by enqueueing; delivery is asynchronous and retryable.
"""
import html
import json
import logging
import os
import urllib.error
import urllib.request

from sqlalchemy import text

log = logging.getLogger("vanman-v2-email")


def enqueue_notice(conn, workspace_id, dedupe_key, recipient, subject, heading, message):
    recipient = str(recipient or "").strip()
    if not recipient or len(recipient) > 254 or "@" not in recipient:
        return False
    subject = str(subject or "Vanman notification").strip()[:250]
    heading = str(heading or subject).strip()[:180]
    message = str(message or "").strip()[:3000]
    safe_heading = html.escape(heading)
    safe_message = html.escape(message)
    html_content = "<!doctype html><html><body><h2>" + safe_heading + "</h2><p>" + safe_message + "</p><p>Vanman Technologies</p></body></html>"
    text_content = heading + "\n\n" + message + "\n\nVanman Technologies"
    conn.execute(text("""
        insert into public.v2_email_outbox
          (workspace_id,dedupe_key,recipient_email,subject,html_content,text_content)
        values (cast(:w as uuid),:d,:r,:s,:h,:t)
        on conflict (dedupe_key) do nothing
    """), {"w": workspace_id, "d": str(dedupe_key)[:220], "r": recipient,
           "s": subject, "h": html_content, "t": text_content})
    return True



def _normalise_api_key(value):
    """Trim whitespace and accidental matching quotes without logging the secret."""
    key = str(value or "").strip()
    if len(key) >= 2 and key[0] == key[-1] and key[0] in ("'", '"'):
        key = key[1:-1].strip()
    return key


def _brevo_http_detail(exc, api_key=""):
    """Return a short, allow-listed provider diagnostic; never include request headers."""
    try:
        body = json.loads(exc.read().decode("utf-8", "replace"))
    except Exception:
        body = {}
    code = str(body.get("code") or "")[:80] if isinstance(body, dict) else ""
    message = str(body.get("message") or "")[:180] if isinstance(body, dict) else ""
    if api_key:
        message = message.replace(api_key, "[redacted]")
    parts = ["Brevo HTTP " + str(exc.code)]
    if code:
        parts.append(code)
    if message:
        parts.append(message)
    return ": ".join(parts)[:300]


def check_connection():
    """Check API-key authentication against Brevo without sending an email."""
    api_key = _normalise_api_key(os.getenv("BREVO_API_KEY", ""))
    if not api_key:
        return {"ok": False, "message": "BREVO_API_KEY is missing."}
    req = urllib.request.Request(
        "https://api.brevo.com/v3/account",
        headers={"api-key": api_key, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            data = json.loads(response.read().decode("utf-8") or "{}")
        account = data.get("email") or data.get("companyName") or "Brevo account"
        return {"ok": True, "message": "Brevo API authentication succeeded for " + str(account)[:120] + "."}
    except urllib.error.HTTPError as exc:
        detail = _brevo_http_detail(exc, api_key)
        # A valid key can be rejected by Brevo's IP security when Render's
        # outbound address has not been authorized. Give admins safe next steps.
        if exc.code in (401, 403) and ("unrecognised IP" in detail.lower() or "unrecognized IP" in detail.lower()):
            detail += ". Check Render Connect → Outbound for this service's Frankfurt ranges, then authorize the appropriate address/range in Brevo Settings → Security → Authorized IPs. Render ranges may be shared; do not disable IP protection or authorize 0.0.0.0/0."
        return {"ok": False, "message": detail[:700]}
    except Exception as exc:
        return {"ok": False, "message": "Brevo connection check failed (" + type(exc).__name__ + ")."}


def send_one(engine):
    api_key = _normalise_api_key(os.getenv("BREVO_API_KEY", ""))
    sender = os.getenv("BREVO_SENDER_EMAIL", "").strip()
    if not api_key or not sender:
        return False
    sender_name = os.getenv("BREVO_SENDER_NAME", "Vanman").strip() or "Vanman"
    with engine.begin() as conn:
        row = conn.execute(text("""
            select id::text,recipient_email,subject,html_content,text_content,attempts
            from public.v2_email_outbox
            where available_at<=now()
              and (status='queued' or (status='processing' and locked_at < now()-interval '10 minutes'))
            order by created_at
            limit 1 for update skip locked
        """)).mappings().first()
        if not row:
            return False
        attempts = int(row["attempts"] or 0) + 1
        conn.execute(text("""
            update public.v2_email_outbox
            set status='processing',attempts=:a,locked_at=now(),updated_at=now()
            where id=cast(:id as uuid)
        """), {"a": attempts, "id": row["id"]})
    payload = {
        "sender": {"name": sender_name, "email": sender},
        "to": [{"email": row["recipient_email"]}],
        "subject": row["subject"],
        "htmlContent": row["html_content"],
        "textContent": row["text_content"],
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
        message_id = str(result.get("messageId") or "")[:250]
        with engine.begin() as conn:
            conn.execute(text("""
                update public.v2_email_outbox
                set status='sent',provider_message_id=:m,last_error=null,locked_at=null,
                    sent_at=now(),updated_at=now()
                where id=cast(:id as uuid)
            """), {"m": message_id or None, "id": row["id"]})
        log.info("Brevo email sent for outbox item %s", row["id"])
    except urllib.error.HTTPError as exc:
        detail = _brevo_http_detail(exc, api_key)
        status = "failed" if exc.code in (400,401,403,404) or attempts >= 5 else "queued"
        delay = min(3600, 60 * (2 ** min(attempts, 5)))
        with engine.begin() as conn:
            conn.execute(text("""
                update public.v2_email_outbox
                set status=:s,last_error=:e,available_at=now()+(:d*interval '1 second'),
                    locked_at=null,updated_at=now()
                where id=cast(:id as uuid)
            """), {"s": status, "e": detail, "d": delay, "id": row["id"]})
        log.warning("Brevo email failed: %s; outbox status=%s", detail, status)
    except Exception as exc:
        status = "failed" if attempts >= 5 else "queued"
        delay = min(3600, 60 * (2 ** min(attempts, 5)))
        with engine.begin() as conn:
            conn.execute(text("""
                update public.v2_email_outbox
                set status=:s,last_error=:e,available_at=now()+(:d*interval '1 second'),
                    locked_at=null,updated_at=now()
                where id=cast(:id as uuid)
            """), {"s": status, "e": type(exc).__name__[:120], "d": delay, "id": row["id"]})
        log.warning("Brevo email delivery error (%s); outbox status=%s", type(exc).__name__, status)
    return True
