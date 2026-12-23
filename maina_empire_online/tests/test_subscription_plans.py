"""Tests for the Vanman Business OS tier catalogue and plan routes."""
import unittest

from vanman_v2.app import app as v2_app
from vanman_v2.subscription_plans import (
    PLAN_ORDER, PLANS, PRODUCTS, get_plan, product_features,
)


class SubscriptionPlanCatalogueTests(unittest.TestCase):
    def setUp(self):
        v2_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)

    def test_four_subscription_levels_keep_approved_prices(self):
        self.assertEqual(PLAN_ORDER, ("starter", "growth", "scale", "enterprise"))
        self.assertEqual([PLANS[key]["price_kes"] for key in PLAN_ORDER], [1000, 2500, 5000, None])

    def test_only_five_approved_products_are_included(self):
        self.assertEqual(
            set(PRODUCTS),
            {"crm", "workflowgenius", "commercepilot", "supportbot", "profitpilot"},
        )

    def test_every_product_has_features_at_every_subscription_level(self):
        for product_key in PRODUCTS:
            for plan_key in PLAN_ORDER:
                with self.subTest(product=product_key, plan=plan_key):
                    self.assertTrue(product_features(product_key, plan_key))

    def test_higher_tiers_include_lower_tier_product_features(self):
        for product_key in PRODUCTS:
            starter = set(product_features(product_key, "starter"))
            growth = set(product_features(product_key, "growth"))
            scale = set(product_features(product_key, "scale"))
            enterprise = set(product_features(product_key, "enterprise"))
            self.assertLessEqual(starter, growth)
            self.assertLessEqual(growth, scale)
            self.assertLessEqual(scale, enterprise)

    def test_each_higher_tier_adds_capabilities(self):
        for product_key in PRODUCTS:
            self.assertGreater(len(product_features(product_key, "growth")), len(product_features(product_key, "starter")))
            self.assertGreater(len(product_features(product_key, "scale")), len(product_features(product_key, "growth")))
            self.assertGreater(len(product_features(product_key, "enterprise")), len(product_features(product_key, "scale")))

    def test_get_plan_returns_defensive_lists(self):
        plan = get_plan("growth")
        plan["shared"].append("not persisted")
        self.assertNotIn("not persisted", PLANS["growth"]["shared"])

    def test_unknown_plan_falls_back_to_starter(self):
        self.assertEqual(get_plan("unknown")["key"], "starter")
        self.assertEqual(product_features("crm", "unknown"), product_features("crm", "starter"))

    def test_plan_catalogue_has_clear_billing_terms(self):
        for key in PLAN_ORDER:
            self.assertTrue(PLANS[key]["billing"])
            self.assertTrue(PLANS[key]["description"])
            self.assertTrue(PLANS[key]["shared"])
            self.assertTrue(PLANS[key]["highlights"])

    def test_workspace_recurring_billing_prices_match_approved_option_a(self):
        self.assertEqual([PLANS[k]["price_kes"] for k in ("starter", "growth", "scale")],
                         [1000, 2500, 5000])
        self.assertTrue(all(PLANS[k]["billing"] == "per workspace / month"
                            for k in ("starter", "growth", "scale")))

    def test_workspace_plan_checkout_requires_authentication(self):
        with v2_app.test_client() as client:
            response = client.post("/app/plan/checkout", data={"plan_key": "starter"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    def test_public_plan_comparison_renders_unified_tiers_and_feature_catalog(self):
        with v2_app.test_client() as client:
            response = client.get("/plans")
        self.assertEqual(response.status_code, 200)
        for value in ("Starter", "Growth", "Scale", "Enterprise",
                      "Customer and company records", "Mutual client deal rooms",
                      "Live margin and discount guardrails",
                      "Documented self-hosted deployment option",
                      "selected_plan%3Dstarter", "selected_plan%3Dgrowth",
                      "selected_plan%3Dscale", "selected_plan%3Denterprise"):
            self.assertIn(value.encode(), response.data)
        for former_product in ("Vanman CRM", "WorkflowGenius", "CommercePilot",
                               "SupportBot", "ProfitPilot"):
            self.assertNotIn(former_product.encode(), response.data)

    def test_my_plan_features_page_requires_authentication(self):
        with v2_app.test_client() as client:
            response = client.get("/app/plan")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    def test_owner_plan_management_is_not_public(self):
        with v2_app.test_client() as client:
            response = client.get("/app/admin/plans")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    def test_subscription_management_link_requires_authentication(self):
        with v2_app.test_client() as client:
            response = client.post("/app/plan/manage")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    def test_legacy_subscription_copy_distinguishes_workspace_recurring_billing(self):
        from pathlib import Path
        source = Path(__file__).parents[1].joinpath("vanman_v2", "features.py").read_text(encoding="utf-8")
        self.assertIn("Legacy individual-product subscriptions listed here do not automatically renew", source)
        self.assertIn("Workspace-tier card subscriptions are managed separately", source)
        self.assertIn("Workspace M-PESA payments are one-time and require manual renewal", source)

    def test_workspace_plan_center_requires_authentication(self):
        with v2_app.test_client() as client:
            response = client.get("/app/plan")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))


    def test_public_homepage_presents_one_platform_and_workspace_tiers(self):
        with v2_app.test_client() as client:
            response = client.get("/")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        for capability in (
            "CRM &amp; Sales", "Finance &amp; Accounting",
            "Inventory &amp; Fulfilment", "Projects &amp; Workflows",
            "People &amp; Permissions", "Support &amp; Communications",
            "Analytics &amp; Growth", "Vanman Intelligence",
            "Connect &amp; Developer", "Orders &amp; Invoices",
        ):
            self.assertIn(capability, page)
        for former_product in ("Vanman CRM", "WorkflowGenius", "CommercePilot",
                               "SupportBot", "ProfitPilot"):
            self.assertNotIn(former_product, page)
        for tier in ("Starter", "Growth", "Scale", "Enterprise"):
            self.assertIn(tier, page)
        for price in ("KSh 1,000", "KSh 2,500", "KSh 5,000"):
            self.assertIn(price, page)
        self.assertIn("Paystack", page)
        self.assertIn("PAYSTACK PAYMENT REQUIRED BEFORE PAID DASHBOARD ACCESS", page)
        self.assertIn("Pending or failed payments do not unlock paid features", page)
        self.assertNotIn("KSh 3,500", page)
        self.assertNotIn("KSh 9,000", page)
        self.assertNotIn("KSh 18,000", page)
        self.assertIn("Payment history and existing access grants are not changed", page)
        self.assertNotIn("Gemini", page)


if __name__ == "__main__":
    unittest.main()
