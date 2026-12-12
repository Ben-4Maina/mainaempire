"""Tests for the Vanman Business OS tier catalogue and cumulative feature model."""
import unittest

from vanman_v2.subscription_plans import (
    PLAN_ORDER, PLANS, PRODUCTS, get_plan, product_features,
)


class SubscriptionPlanCatalogueTests(unittest.TestCase):
    def test_four_subscription_levels_keep_approved_prices(self):
        self.assertEqual(PLAN_ORDER, ("starter", "growth", "scale", "enterprise"))
        self.assertEqual(
            [PLANS[key]["price_kes"] for key in PLAN_ORDER],
            [1000, 2500, 5000, None],
        )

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
            self.assertGreater(
                len(product_features(product_key, "growth")),
                len(product_features(product_key, "starter")),
            )
            self.assertGreater(
                len(product_features(product_key, "scale")),
                len(product_features(product_key, "growth")),
            )
            self.assertGreater(
                len(product_features(product_key, "enterprise")),
                len(product_features(product_key, "scale")),
            )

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


if __name__ == "__main__":
    unittest.main()
