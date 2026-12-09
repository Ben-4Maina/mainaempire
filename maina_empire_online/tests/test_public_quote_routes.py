import unittest
from vanman_v2.app import app


class PublicQuoteRouteTests(unittest.TestCase):
    def test_guest_quote_and_admin_routes_are_registered(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/quote", rules)
        self.assertIn("/quote/status/<token>", rules)
        self.assertIn("/admin/quote-requests", rules)
        self.assertIn("/admin/quote-requests/<request_id>/quote", rules)


if __name__ == "__main__":
    unittest.main()
