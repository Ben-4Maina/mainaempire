"""Public-facing five-product catalogue and product detail route tests."""
import unittest
from unittest.mock import patch

from vanman_v2.app import app


EXPECTED = (
    "Vanman CRM",
    "WorkflowGenius",
    "CommercePilot",
    "SupportBot",
    "ProfitPilot",
)


class PublicFiveProductPageTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
        self.user_patch = patch("vanman_v2.app.current_user", return_value=None)
        self.user_patch.start()
        self.addCleanup(self.user_patch.stop)
        self.client = app.test_client()

    def test_homepage_presents_one_integrated_vanman_one_platform(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        for capability in (
            "VANMAN ONE", "CRM &amp; Sales", "Finance &amp; Accounting",
            "Inventory &amp; Fulfilment", "Projects &amp; Workflows",
            "Support &amp; Communications", "Analytics &amp; Growth",
            "Maina AI", "Connect &amp; Developer",
        ):
            self.assertIn(capability, body)
        for former_product in EXPECTED:
            self.assertNotIn(former_product, body)
        self.assertNotIn('class=pricing-product', body)
        for tier in ("STARTER", "GROWTH", "SCALE", "ENTERPRISE"):
            self.assertIn(tier, body)
        for retired in ("Vanguard Logistics", "Subsidiary Portfolio", "Maina-AI"):
            self.assertNotIn(retired, body)

    def test_public_catalogue_contains_exactly_five_products(self):
        response = self.client.get("/products")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        for name in EXPECTED:
            self.assertIn(name, body)
        self.assertEqual(body.count('class="product-card"'), 5)

    def test_all_five_public_product_detail_pages_load(self):
        for slug, name in zip(
            ("vanman-crm", "workflowgenius", "commercepilot", "supportbot", "profitpilot"),
            EXPECTED,
        ):
            with self.subTest(product=name):
                response = self.client.get(f"/products/{slug}")
                self.assertEqual(response.status_code, 200)
                self.assertIn(name.encode(), response.data)
                self.assertIn(b"Availability and scope", response.data)

    def test_public_discovery_metadata_excludes_private_workspace_routes(self):
        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn(b"Disallow: /app", robots.data)
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        body = sitemap.get_data(as_text=True)
        for slug in ("vanman-crm", "workflowgenius", "commercepilot", "supportbot", "profitpilot"):
            self.assertIn(f"/products/{slug}", body)
        self.assertNotIn("/app", body)

    def test_unknown_or_retired_product_slug_returns_404(self):
        self.assertEqual(self.client.get("/products/crm-flow").status_code, 404)
        self.assertEqual(self.client.get("/products/vanguard-logistics").status_code, 404)
        for retired in ("leadgenius", "hireflow", "estateflow", "marketflow", "eduflow",
                        "deliveryflow", "learninghub", "tradeconnect", "propertyconnect",
                        "solarconnect", "vanman-software", "vanman-saas", "vanman-apps",
                        "vanman-web", "vanman-digital", "vanman-search", "vanman-media",
                        "vanman-advertising", "vanman-commerce", "vanman-market"):
            with self.subTest(retired_product=retired):
                self.assertEqual(self.client.get(f"/products/{retired}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
