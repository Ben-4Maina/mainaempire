"""Paystack webhook signature verification regression tests."""
import hashlib
import hmac
import os
import time
import unittest
from unittest.mock import patch

from vanman_v2.app import valid_signature


class PaystackSignatureTests(unittest.TestCase):
    def test_accepts_valid_legacy_signature(self):
        raw = b'{"event":"charge.success"}'
        secret = "sk_test_unit_test_secret"
        signature = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": secret}, clear=False):
            self.assertTrue(valid_signature(raw, {"X-Paystack-Signature": signature}))

    def test_rejects_invalid_legacy_signature(self):
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": "sk_test_unit_test_secret"}, clear=False):
            self.assertFalse(valid_signature(b"{}", {"X-Paystack-Signature": "0" * 128}))

    def test_accepts_valid_timestamped_signature(self):
        raw = b'{"event":"charge.success"}'
        secret = "webhook_signing_secret"
        timestamp = int(time.time())
        digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + raw, hashlib.sha512).hexdigest()
        header = f"t={timestamp},v1=test-key:{digest}"
        with patch.dict(os.environ, {"PAYSTACK_WEBHOOK_SECRET": secret}, clear=False):
            self.assertTrue(valid_signature(raw, {"Paystack-Signature": header}))

    def test_rejects_expired_timestamped_signature(self):
        raw = b"{}"
        secret = "webhook_signing_secret"
        timestamp = int(time.time()) - 301
        digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + raw, hashlib.sha512).hexdigest()
        header = f"t={timestamp},v1=test-key:{digest}"
        with patch.dict(os.environ, {"PAYSTACK_WEBHOOK_SECRET": secret}, clear=False):
            self.assertFalse(valid_signature(raw, {"Paystack-Signature": header}))

    def test_rejects_modern_signature_when_signing_secret_missing_and_no_legacy_header(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PAYSTACK_WEBHOOK_SECRET", None)
            os.environ.pop("PAYSTACK_SECRET_KEY", None)
            self.assertFalse(valid_signature(b"{}", {"Paystack-Signature": f"t={int(time.time())},v1=test-key:" + "a" * 128}))

    def test_uses_valid_legacy_signature_during_signing_secret_setup(self):
        raw = b'{"event":"charge.success"}'
        secret = "sk_live_unit_test_secret"
        legacy = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        modern = f"t={int(time.time())},v1=test-key:" + "a" * 128
        with patch.dict(os.environ, {"PAYSTACK_SECRET_KEY": secret}, clear=False):
            os.environ.pop("PAYSTACK_WEBHOOK_SECRET", None)
            self.assertTrue(valid_signature(raw, {
                "Paystack-Signature": modern,
                "X-Paystack-Signature": legacy,
            }))

    def test_falls_back_to_valid_legacy_signature_when_modern_secret_is_mismatched(self):
        raw = b'{"event":"charge.success"}'
        api_secret = "sk_live_unit_test_secret"
        legacy = hmac.new(api_secret.encode(), raw, hashlib.sha512).hexdigest()
        with patch.dict(os.environ, {
            "PAYSTACK_SECRET_KEY": api_secret,
            "PAYSTACK_WEBHOOK_SECRET": "whsec_unit_test_secret",
        }, clear=False):
            self.assertTrue(valid_signature(raw, {
                "Paystack-Signature": f"t={int(time.time())},v1=test-key:" + "a" * 128,
                "X-Paystack-Signature": legacy,
            }))

    def test_rejects_both_invalid_signature_formats(self):
        raw = b'{"event":"charge.success"}'
        with patch.dict(os.environ, {
            "PAYSTACK_SECRET_KEY": "sk_test_unit_test_secret",
            "PAYSTACK_WEBHOOK_SECRET": "whsec_unit_test_secret",
        }, clear=False):
            self.assertFalse(valid_signature(raw, {
                "Paystack-Signature": f"t={int(time.time())},v1=test-key:" + "a" * 128,
                "X-Paystack-Signature": "0" * 128,
            }))


if __name__ == "__main__":
    unittest.main()
