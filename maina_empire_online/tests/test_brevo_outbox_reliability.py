"""Disposable PostgreSQL tests for Brevo outbox deduplication and retries."""
import io
import os
from urllib.parse import urlparse
import unittest
from unittest.mock import patch
import urllib.error

from sqlalchemy import create_engine, text

from vanman_v2.notifications import enqueue_notice, send_one


DDL = """create table if not exists public.v2_email_outbox (
    id uuid primary key default gen_random_uuid(),
    workspace_id uuid not null,
    dedupe_key text not null unique,
    recipient_email text not null,
    subject text not null,
    html_content text not null,
    text_content text not null,
    status text not null default 'queued',
    attempts integer not null default 0,
    available_at timestamptz not null default now(),
    locked_at timestamptz,
    provider_message_id text,
    last_error text,
    sent_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
)"""


@unittest.skipUnless(os.getenv("VANMAN_TEST_DATABASE_URL"), "requires dedicated VANMAN_TEST_DATABASE_URL")
class BrevoOutboxReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw_url = os.environ["VANMAN_TEST_DATABASE_URL"]
        database_name = urlparse(raw_url).path.rsplit("/", 1)[-1].split("?", 1)[0].lower()
        if not any(token in database_name for token in ("test", "ci", "integration")):
            raise RuntimeError("Refusing Brevo outbox tests outside a disposable test database.")
        cls.db = create_engine(raw_url, pool_pre_ping=True, future=True)
        with cls.db.begin() as conn:
            conn.execute(text(DDL))

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "db", None) is not None:
            with cls.db.begin() as conn:
                conn.execute(text("drop table if exists public.v2_email_outbox"))
            cls.db.dispose()

    def setUp(self):
        with self.db.begin() as conn:
            conn.execute(text("delete from public.v2_email_outbox"))

    def _enqueue(self, dedupe_key="test-notice-1"):
        with self.db.begin() as conn:
            return enqueue_notice(
                conn, "40000000-0000-0000-0000-000000000001", dedupe_key,
                "customer@example.test", "Vanman test notice", "<Ready>",
                "Your order is ready & safe.",
            )

    def _row(self):
        with self.db.connect() as conn:
            return conn.execute(text("""
                select status,attempts,html_content,text_content,provider_message_id,
                       last_error,available_at,locked_at,sent_at
                from public.v2_email_outbox
                order by created_at desc limit 1
            """)).mappings().one()

    class _Response:
        def __init__(self, payload):
            self.payload = payload
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def read(self):
            return self.payload

    def test_enqueue_escapes_html_and_deduplicates_notice(self):
        self.assertTrue(self._enqueue())
        self.assertTrue(self._enqueue())
        row = self._row()
        with self.db.connect() as conn:
            count = conn.execute(text("select count(*) from public.v2_email_outbox")).scalar_one()
        self.assertEqual(count, 1)
        self.assertIn("&lt;Ready&gt;", row["html_content"])
        self.assertIn("&amp; safe.", row["html_content"])
        self.assertIn("Your order is ready & safe.", row["text_content"])

    def test_successful_brevo_response_marks_outbox_sent(self):
        self._enqueue()
        with patch.dict(os.environ, {"BREVO_API_KEY": "test-secret", "BREVO_SENDER_EMAIL": "sender@example.test"}), \
             patch("vanman_v2.notifications.urllib.request.urlopen",
                   return_value=self._Response(b'{"messageId":"<brevo-test-123>"}')):
            self.assertTrue(send_one(self.db))
        row = self._row()
        self.assertEqual(row["status"], "sent")
        self.assertEqual(row["attempts"], 1)
        self.assertEqual(row["provider_message_id"], "<brevo-test-123>")
        self.assertIsNotNone(row["sent_at"])
        self.assertIsNone(row["locked_at"])

    def test_transient_provider_error_requeues_with_backoff(self):
        self._enqueue()
        error = urllib.error.HTTPError(
            "https://api.brevo.com/v3/smtp/email", 500, "Server Error", {},
            io.BytesIO(b'{"code":"internal_error","message":"temporary outage"}'),
        )
        with patch.dict(os.environ, {"BREVO_API_KEY": "test-secret", "BREVO_SENDER_EMAIL": "sender@example.test"}), \
             patch("vanman_v2.notifications.urllib.request.urlopen", side_effect=error):
            self.assertTrue(send_one(self.db))
        row = self._row()
        self.assertEqual(row["status"], "queued")
        self.assertEqual(row["attempts"], 1)
        self.assertIn("Brevo HTTP 500", row["last_error"])
        self.assertIsNone(row["locked_at"])
        self.assertIsNotNone(row["available_at"])

    def test_permanent_auth_error_marks_failed_without_leaking_api_key(self):
        self._enqueue()
        error = urllib.error.HTTPError(
            "https://api.brevo.com/v3/smtp/email", 401, "Unauthorized", {},
            io.BytesIO(b'{"code":"unauthorized","message":"test-secret rejected"}'),
        )
        with patch.dict(os.environ, {"BREVO_API_KEY": "test-secret", "BREVO_SENDER_EMAIL": "sender@example.test"}), \
             patch("vanman_v2.notifications.urllib.request.urlopen", side_effect=error):
            self.assertTrue(send_one(self.db))
        row = self._row()
        self.assertEqual(row["status"], "failed")
        self.assertNotIn("test-secret", row["last_error"])
        self.assertIsNone(row["locked_at"])

    def test_missing_credentials_never_claim_or_send_outbox_item(self):
        self._enqueue()
        with patch.dict(os.environ, {"BREVO_API_KEY": "", "BREVO_SENDER_EMAIL": ""}, clear=False), \
             patch("vanman_v2.notifications.urllib.request.urlopen") as mocked:
            self.assertFalse(send_one(self.db))
        mocked.assert_not_called()
        row = self._row()
        self.assertEqual(row["status"], "queued")
        self.assertEqual(row["attempts"], 0)


if __name__ == "__main__":
    unittest.main()
