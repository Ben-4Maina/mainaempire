"""Tests for the Vanman Business OS tier catalogue and workspace plan center."""
from contextlib import contextmanager
import unittest
from unittest.mock import patch

from vanman_v2.app import app as v2_app
from vanman_v2.subscription_plans import (
    PLAN_ORDER, PLANS, PRODUCTS, get_plan, product_features,
)

TEST_USER = {"id": "00000000-0000-0000-0000-000000000002", "email": "owner@example.test"}
TEST_WORKSPACE = {"id": "00000000-0000-0000-0000-000000000001", "name": "Test workspace", "role": "owner"}


class FakeResult:
    def __init__(self, value=None, rows=None):
        self.value = value
        self.rows = rows or []

    def scalar_one(self):
        return self.value

    def mappings(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def __iter__(self):
        return iter(self.rows)


class FakeConnection:
    def execute(self, statement, params=None):
        sql = str(statement)
        if "select w.id::text id,w.name,w.slug,m.role" in sql:
            return FakeResult(rows=[{"id": TEST_WORKSPACE["id"], "name": TEST_WORKSPACE["name"], "slug": "test-workspace", "role": "owner"}])
        if "select plan_key from public.v2_workspaces" in sql:
            return FakeResult("starter")
        if "select p.name,p.slug,s.status,s.billing_cycle,s.ends_at" in sql:
            return FakeResult(rows=[])
        if "select count(*)" in sql:
            return FakeResult(0)
        raise AssertionError("Unexpected SQL in plan-center test: " + sql)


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

    def test_public_plan_comparison_renders_all_tiers_and_products(self):
        with v2_app.test_client() as client:
            response = client.get("/plans")
        self.assertEqual(response.status_code, 200)
        for text in ("Starter", "Growth", "Scale", "Enterprise", "Vanman CRM",
                     "WorkflowGenius", "CommercePilot", "SupportBot", "ProfitPilot"):
            self.assertIn(text.encode(), response.data)

    def test_workspace_plan_center_uses_workspace_plan_and_real_usage_queries(self):
        connection = FakeConnection()

        @contextmanager
        def fake_user_db(_user):
            yield connection

        with patch("vanman_v2.app.auth_call", return_value=TEST_USER), \
             patch("vanman_v2.app.configured", return_value=True), \
             patch("vanman_v2.app.ensure_workspace"), \
             patch("vanman_v2.app.user_db", side_effect=fake_user_db):
            with v2_app.test_client() as client:
                with client.session_transaction() as session:
                    session["access_token"] = "test-access-token"
                response = client.get("/app/plan")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Starter", response.data)
        self.assertIn(b"Workspace usage", response.data)


if __name__ == "__main__":
    unittest.main()
