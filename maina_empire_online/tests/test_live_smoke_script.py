import unittest

from scripts.vanman_live_smoke import count_approved_product_links


class ProductLinkCounterTests(unittest.TestCase):
    def test_counts_exactly_one_link_for_each_approved_product(self):
        html = """
        <a href="/products/vanman-crm">CRM</a>
        <a href="/products/workflowgenius">Workflow</a>
        <a href="/products/commercepilot">Commerce</a>
        <a href="/products/supportbot">Support</a>
        <a href="/products/profitpilot">Profit</a>
        """
        self.assertEqual(
            count_approved_product_links(html),
            {
                "vanman-crm": 1,
                "workflowgenius": 1,
                "commercepilot": 1,
                "supportbot": 1,
                "profitpilot": 1,
            },
        )

    def test_ignores_retired_products_and_similar_paths(self):
        html = """
        <a href="/products/vanman-crm">CRM</a>
        <a href="/products/vanman-crm/extra">Not the product route</a>
        <a href="/products/leadgenius">Retired</a>
        <a href="https://example.test/products/supportbot">External</a>
        """
        counts = count_approved_product_links(html)
        self.assertEqual(counts["vanman-crm"], 1)
        self.assertEqual(counts["supportbot"], 0)
        self.assertEqual(counts["profitpilot"], 0)


if __name__ == "__main__":
    unittest.main()
