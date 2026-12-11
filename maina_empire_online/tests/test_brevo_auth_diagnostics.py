import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

from vanman_v2 import notifications


class BrevoAuthDiagnosticsTests(unittest.TestCase):
    def test_brevo_check_uses_account_endpoint_and_api_key_header(self):
        with patch.dict(os.environ, {"BREVO_API_KEY": '"xkeysib-test-secret"'}):
            seen = {}

            class Response:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    return json.dumps({"email": "admin@example.com"}).encode()

            def fake_urlopen(req, timeout):
                seen["url"] = req.full_url
                seen["key"] = req.get_header("Api-key")
                seen["timeout"] = timeout
                return Response()

            with patch.object(notifications.urllib.request, "urlopen", fake_urlopen):
                result = notifications.check_connection()

        self.assertTrue(result["ok"])
        self.assertIn("admin@example.com", result["message"])
        self.assertEqual(seen["url"], "https://api.brevo.com/v3/account")
        self.assertEqual(seen["key"], "xkeysib-test-secret")
        self.assertEqual(seen["timeout"], 12)

    def test_brevo_check_reports_safe_provider_401(self):
        secret = "xkeysib-private-test"
        with patch.dict(os.environ, {"BREVO_API_KEY": secret}):
            def fake_urlopen(req, timeout):
                raise urllib.error.HTTPError(
                    req.full_url, 401, "Unauthorized", {},
                    io.BytesIO(json.dumps({
                        "code": "unauthorized",
                        "message": "Key not found " + secret,
                    }).encode()),
                )

            with patch.object(notifications.urllib.request, "urlopen", fake_urlopen):
                result = notifications.check_connection()

        self.assertFalse(result["ok"])
        self.assertIn("Brevo HTTP 401", result["message"])
        self.assertIn("unauthorized", result["message"])
        self.assertNotIn(secret, result["message"])

    def test_brevo_check_handles_missing_key(self):
        with patch.dict(os.environ):
            os.environ.pop("BREVO_API_KEY", None)
            result = notifications.check_connection()
        self.assertEqual(result, {"ok": False, "message": "BREVO_API_KEY is missing."})

    def test_api_key_normalisation_trims_whitespace_and_matching_quotes(self):
        self.assertEqual(notifications._normalise_api_key('  "abc123"  '), "abc123")
        self.assertEqual(notifications._normalise_api_key("  abc123  "), "abc123")
        self.assertEqual(notifications._normalise_api_key("'abc123'"), "abc123")


if __name__ == "__main__":
    unittest.main()
