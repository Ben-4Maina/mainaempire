import hashlib
import hmac
import json
import os
import time
import unittest
from decimal import Decimal
from unittest.mock import patch

from vanman_v2.app import app, minor, valid_signature, _database_url, payment_attempt_active
from sqlalchemy.engine import make_url


class VanmanV2Tests(unittest.TestCase):
    def test_landing_page_is_available_without_database_credentials(self):
        with app.test_client() as client:
            response = client.get("/", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"VANMAN", response.data)

    def test_signup_page_is_available(self):
        with app.test_client() as client:
            response = client.get("/signup")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Create your workspace", response.data)

    def test_database_url_uses_installed_psycopg_driver(self):
        self.assertEqual(make_url(_database_url("postgresql://user:pass@host/db")).drivername, "postgresql+psycopg")
        self.assertEqual(make_url(_database_url("postgres://user:pass@host/db")).drivername, "postgresql+psycopg")

    def test_workspace_features_are_registered(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        for path in ("/app/team", "/app/files", "/app/subscriptions",
                     "/app/invitations/<token>", "/api/v1/workspace",
                     "/api/v1/contacts", "/api/v1/orders"):
            self.assertIn(path, rules)

    def test_api_docs_route_is_registered(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/app/developer/docs", rules)

    def test_gemini_worker_parses_generate_content_output(self):
        from vanman_v2.worker import generate

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"candidates": [{"content": {"parts": [
                    {"text": "Vanman test draft"}
                ]}}]}).encode()

        with patch.dict(os.environ, {"GEMINI_API_KEY": "unit-test-key", "GEMINI_MODEL": "gemini-2.5-flash"}):
            with patch("urllib.request.urlopen", return_value=FakeResponse()) as mocked:
                result = generate("Maina-AI Business Profile", "Test brief")

        self.assertEqual(result["text"], "Vanman test draft")
        request = mocked.call_args.args[0]
        self.assertIn("generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent", request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"), "unit-test-key")
        payload = json.loads(request.data)
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"], 5000)
        self.assertIn("Test brief", payload["contents"][0]["parts"][0]["text"])

    def test_gemini_worker_refuses_to_fake_delivery_without_credentials(self):
        from vanman_v2.worker import generate
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "GEMINI_MODEL": ""}):
            with self.assertRaisesRegex(RuntimeError, "Gemini is not configured"):
                generate("Maina-AI Business Profile", "Test brief")

    def test_inline_delivery_worker_is_disabled_by_default(self):
        from vanman_v2 import app as app_module
        with patch.dict(os.environ, {}, clear=True):
            with patch.object(app_module, "_inline_delivery_worker_thread", None):
                self.assertFalse(app_module._start_inline_delivery_worker())

    def test_inline_delivery_worker_requires_database_and_gemini(self):
        from vanman_v2 import app as app_module
        with patch.dict(os.environ, {"VANMAN_INLINE_DELIVERY_WORKER": "1",
                                     "SUPABASE_DB_URL": "",
                                     "GEMINI_API_KEY": ""}, clear=True):
            with patch.object(app_module, "_inline_delivery_worker_thread", None):
                self.assertFalse(app_module._start_inline_delivery_worker())

    def test_inline_delivery_worker_starts_once_when_explicitly_enabled(self):
        from vanman_v2 import app as app_module
        class FakeThread:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.started = False
            def is_alive(self):
                return self.started
            def start(self):
                self.started = True
        created = []
        def make_thread(**kwargs):
            thread = FakeThread(**kwargs)
            created.append(thread)
            return thread
        with patch.dict(os.environ, {"VANMAN_INLINE_DELIVERY_WORKER": "1",
                                     "SUPABASE_DB_URL": "postgresql://example/db",
                                     "GEMINI_API_KEY": "test-key"}, clear=True):
            with patch.object(app_module, "_inline_delivery_worker_thread", None):
                with patch("vanman_v2.app.threading.Thread", side_effect=make_thread):
                    self.assertTrue(app_module._start_inline_delivery_worker())
                    self.assertTrue(app_module._start_inline_delivery_worker())
                    self.assertEqual(len(created), 1)

    def test_active_payment_attempt_blocks_duplicate_checkout(self):
        self.assertTrue(payment_attempt_active("initiated"))
        self.assertTrue(payment_attempt_active("pending"))
        self.assertFalse(payment_attempt_active("failed"))
        self.assertFalse(payment_attempt_active("success"))

    def test_kes_to_paystack_subunits(self):
        self.assertEqual(minor(Decimal("1.00")), 100)
        self.assertEqual(minor(Decimal("1250.50")), 125050)

    def test_legacy_paystack_signature_uses_raw_body(self):
        raw = b'{"event":"charge.success","data":{"amount":10000}}'
        secret = "sk_test_unit_test_secret"
        signature = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": secret, "PAYSTACK_WEBHOOK_SECRET": ""}):
            self.assertTrue(valid_signature(raw, {"X-Paystack-Signature": signature}))
            self.assertFalse(valid_signature(raw + b" ", {"X-Paystack-Signature": signature}))

    def test_modern_paystack_signature_checks_timestamp_and_raw_body(self):
        raw = b'{"event":"charge.success"}'
        secret = "whsec_unit_test_secret"
        timestamp = int(time.time())
        digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + raw,
                          hashlib.sha512).hexdigest()
        header = "t=" + str(timestamp) + ",v1=whk_unit:" + digest
        with patch.dict(os.environ, {"PAYSTACK_WEBHOOK_SECRET": secret}):
            self.assertTrue(valid_signature(raw, {"Paystack-Signature": header}))
            self.assertFalse(valid_signature(raw + b"x", {"Paystack-Signature": header}))
            stale = "t=" + str(timestamp - 1000) + ",v1=whk_unit:" + digest
            self.assertFalse(valid_signature(raw, {"Paystack-Signature": stale}))



    def test_commission_rates_are_configured_for_each_new_product(self):
        from decimal import Decimal
        from vanman_v2.suite import PRODUCTS
        expected = {"deliveryflow": Decimal("8"), "learninghub": Decimal("15"),
                    "tradeconnect": Decimal("5"), "propertyconnect": Decimal("1"),
                    "solarconnect": Decimal("3")}
        for key, rate in expected.items():
            self.assertEqual(Decimal(PRODUCTS[key]["commission_rate"]), rate)
            self.assertTrue(PRODUCTS[key]["commission_types"])

    def test_five_new_divisions_are_registered_and_nonfocus_products_require_login(self):
        from vanman_v2.divisions import DIVISIONS
        expected = {"logistics-delivery", "education-technology", "international-trade",
                    "property-technology", "renewable-energy"}
        self.assertTrue(expected.issubset(DIVISIONS))
        with app.test_client() as client:
            self.assertEqual(client.get("/products/deliveryflow").status_code, 404)
            directory_response = client.get("/divisions", follow_redirects=False)
            self.assertEqual(directory_response.status_code, 302)
            self.assertTrue(directory_response.headers.get("Location", "").endswith("/products"))
            branch_response = client.get("/divisions/logistics-delivery/branches/delivery-marketplace", follow_redirects=False)
            self.assertEqual(branch_response.status_code, 302)
            self.assertIn("/login", branch_response.headers.get("Location", ""))
            self.assertIn("delivery-marketplace", branch_response.headers.get("Location", ""))
        for slug in expected:
            with app.test_client() as client:
                response = client.get("/divisions/" + slug, follow_redirects=False)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers.get("Location", ""))

    def test_five_new_suite_products_have_record_types_and_prices(self):
        from vanman_v2.suite import PRODUCTS
        expected = {"deliveryflow", "learninghub", "tradeconnect",
                    "propertyconnect", "solarconnect"}
        self.assertTrue(expected.issubset(PRODUCTS))
        for key in expected:
            self.assertTrue(PRODUCTS[key]["types"])
            self.assertTrue(PRODUCTS[key]["pricing"])
            self.assertTrue(PRODUCTS[key]["note"])

if __name__ == "__main__":
    unittest.main()

    def test_brevo_ip_allowlist_diagnostic_includes_safe_resolution_steps(self):
        import urllib.error
        from vanman_v2.notifications import check_connection
        body = json.dumps({"code": "unauthorized", "message": "We have detected an unrecognised IP address 74.220.51.161."}).encode()
        error = urllib.error.HTTPError("https://api.brevo.com/v3/account", 401, "Unauthorized", {}, __import__("io").BytesIO(body))
        with patch.dict(os.environ, {"BREVO_API_KEY": "test-key"}):
            with patch("urllib.request.urlopen", side_effect=error):
                result = check_connection()
        self.assertFalse(result["ok"])
        self.assertIn("74.220.51.161", result["message"])
        self.assertIn("Render Connect", result["message"])
        self.assertIn("Brevo Settings", result["message"])
        self.assertIn("0.0.0.0/0", result["message"])
        self.assertNotIn("test-key", result["message"])

    def test_brevo_invalid_key_diagnostic_does_not_claim_ip_block(self):
        import urllib.error
        from vanman_v2.notifications import check_connection
        body = json.dumps({"code": "unauthorized", "message": "Invalid API key"}).encode()
        error = urllib.error.HTTPError("https://api.brevo.com/v3/account", 401, "Unauthorized", {}, __import__("io").BytesIO(body))
        with patch.dict(os.environ, {"BREVO_API_KEY": "test-key"}):
            with patch("urllib.request.urlopen", side_effect=error):
                result = check_connection()
        self.assertFalse(result["ok"])
        self.assertIn("Invalid API key", result["message"])
        self.assertNotIn("Render Connect", result["message"])
