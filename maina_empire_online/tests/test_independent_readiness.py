"""Regression coverage for the four-product suite catalogue."""
import unittest

from vanman_v2.suite import PRODUCTS


class ProductCatalogueTests(unittest.TestCase):
    def test_only_four_selected_suite_products_have_complete_record_workflows(self):
        expected = {"supportbot", "workflowgenius", "commercepilot", "profitpilot"}
        self.assertEqual(set(PRODUCTS), expected)
        for key, product in PRODUCTS.items():
            with self.subTest(product=key):
                self.assertTrue(product["name"])
                self.assertTrue(product["summary"])
                self.assertTrue(product["types"])
                self.assertEqual(set(product["types"]), set(product["labels"]))
                self.assertTrue(product["note"])


if __name__ == "__main__":
    unittest.main()
