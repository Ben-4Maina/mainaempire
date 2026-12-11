import unittest

from vanman_v2.product_portfolio import PRODUCT_PORTFOLIO, portfolio_summary, products_by_division


EXPECTED = ("vanman-crm", "workflowgenius", "commercepilot", "supportbot", "profitpilot")


class ProductPortfolioTests(unittest.TestCase):
    def test_portfolio_contains_only_the_five_approved_products(self):
        summary = portfolio_summary()
        self.assertEqual(summary["divisions"], 1)
        self.assertEqual(summary["products"], 5)
        self.assertEqual(summary["active"], 5)
        self.assertEqual(tuple(p["slug"] for p in PRODUCT_PORTFOLIO), EXPECTED)

    def test_every_catalogue_entry_uses_the_single_vanman_products_group(self):
        self.assertTrue(all(p["division"] == "Vanman Products" for p in PRODUCT_PORTFOLIO))
        self.assertEqual(set(products_by_division()), {"Vanman Products"})

    def test_catalogue_status_does_not_claim_full_production_readiness(self):
        self.assertTrue(all(p["status"] == "active-catalogue" for p in PRODUCT_PORTFOLIO))
        self.assertTrue(all(p["delivery"] == "shared-platform-module" for p in PRODUCT_PORTFOLIO))


if __name__ == "__main__":
    unittest.main()
