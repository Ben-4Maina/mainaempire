import unittest

from vanman_v2.product_portfolio import PRODUCT_PORTFOLIO, portfolio_summary, products_by_division


class ProductPortfolioTests(unittest.TestCase):
    def test_portfolio_has_ten_divisions_and_102_unique_products(self):
        summary = portfolio_summary()
        self.assertEqual(summary["divisions"], 10)
        self.assertEqual(summary["products"], 102)
        self.assertEqual(len({p["slug"] for p in PRODUCT_PORTFOLIO}), 102)

    def test_every_product_is_explicitly_not_misrepresented_as_live(self):
        self.assertTrue(all(p["status"] == "planned" for p in PRODUCT_PORTFOLIO))
        self.assertTrue(all(p["delivery"] == "shared-platform-module" for p in PRODUCT_PORTFOLIO))

    def test_revenue_first_wave_is_identified(self):
        self.assertGreaterEqual(portfolio_summary()["revenue_first"], 8)
        self.assertTrue(all(len(items) == 10 or division == "Vanman Software"
                            for division, items in products_by_division().items()))


if __name__ == "__main__":
    unittest.main()
