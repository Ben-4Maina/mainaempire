"""Independent regression coverage for Vanman product catalogue and CyberShield safety."""
import socket
import unittest
from unittest.mock import patch

from vanman_v2.cybershield import normalize_domain, public_addresses
from vanman_v2.suite import PRODUCTS


class ProductCatalogueTests(unittest.TestCase):
    def test_all_twenty_four_suite_products_have_complete_record_workflows(self):
        expected = {
            "supportbot", "leadgenius", "profitpilot", "hireflow",
            "estateflow", "commercepilot", "marketflow", "eduflow",
            "workflowgenius", "deliveryflow", "learninghub", "tradeconnect",
            "propertyconnect", "solarconnect",
            "vanman-software", "vanman-saas", "vanman-apps", "vanman-web",
            "vanman-digital", "vanman-search", "vanman-media",
            "vanman-advertising", "vanman-commerce", "vanman-market",
        }
        self.assertEqual(set(PRODUCTS), expected)
        for key, product in PRODUCTS.items():
            with self.subTest(product=key):
                self.assertTrue(product["name"])
                self.assertTrue(product["summary"])
                self.assertTrue(product["types"])
                self.assertEqual(set(product["types"]), set(product["labels"]))
                self.assertTrue(product["note"])


class CyberShieldDomainSafetyTests(unittest.TestCase):
    def test_normalizes_case_whitespace_and_trailing_dot(self):
        self.assertEqual(normalize_domain("  Example.COM. "), "example.com")

    def test_normalizes_international_domain_to_idna(self):
        self.assertEqual(normalize_domain("münich.example"), "xn--mnich-kva.example")

    def test_rejects_urls_paths_ports_and_userinfo(self):
        for value in (
            "https://example.com", "example.com/path",
            "example.com:443", "user@example.com",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_domain(value)

    def test_rejects_localhost_and_single_label_names(self):
        for value in ("localhost", "localhost.localdomain", "internal"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_domain(value)

    def test_rejects_private_or_non_global_dns_targets(self):
        private_result = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))
        ]
        with patch("vanman_v2.cybershield.socket.getaddrinfo", return_value=private_result):
            with self.assertRaisesRegex(ValueError, "non-public address"):
                public_addresses("example.com")

    def test_returns_empty_for_unresolvable_domain(self):
        with patch(
            "vanman_v2.cybershield.socket.getaddrinfo",
            side_effect=socket.gaierror("not found"),
        ):
            self.assertEqual(public_addresses("example.com"), [])


if __name__ == "__main__":
    unittest.main()
