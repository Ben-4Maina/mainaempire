import unittest

from vanman_v2.app import app


class VanmanV2LandingPageTests(unittest.TestCase):
    def test_landing_page_renders_complete_public_sections(self):
        with app.test_client() as client:
            response = client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        for expected in (
            "VANMAN ONE",
            "Run every part of your business.",
            "CRM &amp; Sales",
            "Finance &amp; Accounting",
            "CyberShield AI",
            "Paystack",
            "KSh 1,000",
            "KSh 2,500",
            "KSh 5,000",
            "Create your workspace",
            'id=platform',
            'id=divisions',
            'id=how-it-works',
            'id=plans',
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, body)

    def test_landing_page_primary_links_resolve_to_existing_routes(self):
        with app.test_request_context():
            from flask import url_for
            self.assertTrue(url_for("signup").endswith("/signup"))
            self.assertTrue(url_for("login").endswith("/login"))
            self.assertTrue(url_for("vanman_features.public_plan_comparison").startswith("/"))

    def test_landing_page_navigation_and_sections_fit_small_screens(self):
        with app.test_client() as client:
            body = client.get("/").get_data(as_text=True)
        self.assertIn(".vm-navlinks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))", body)
        self.assertIn("overflow:visible;padding:4px 0", body)
        self.assertIn(".vm-grid,.vm-division-grid,.vm-steps{grid-template-columns:minmax(0,1fr)}", body)
        self.assertIn(".public-shell{overflow-x:hidden}", body)
        self.assertIn("@media(max-width:360px)", body)

    def test_landing_page_matches_blue_white_mockup_structure(self):
        with app.test_client() as client:
            body = client.get("/").get_data(as_text=True)
        for marker in ("Visual match pass", "background:#fff", "vm-footer-grid",
                       "Products⌄", "Solutions⌄", "Resources⌄", "Company⌄"):
            self.assertIn(marker, body)
        self.assertIn("vm-footer-bottom", body)

    def test_landing_page_does_not_display_fake_business_metrics(self):
        with app.test_client() as client:
            body = client.get("/").get_data(as_text=True)
        self.assertIn("Illustrative interface", body)
        self.assertIn("Recorded opportunities", body)
        self.assertNotIn("KES 1,250,000", body)


if __name__ == "__main__":
    unittest.main()


    def test_landing_page_is_full_bleed_and_has_compact_account_navigation(self):
        with app.test_client() as client:
            body = client.get("/").get_data(as_text=True)
        self.assertIn("width:100vw!important", body)
        self.assertIn("#14b8a6", body)
        self.assertIn("aria-label=\"Account actions\"", body)
        self.assertNotIn("Products⌄", body)
        self.assertNotIn("Resources⌄", body)
