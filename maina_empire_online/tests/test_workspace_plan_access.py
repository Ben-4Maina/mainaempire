import unittest

from vanman_v2.workspace_access import (
    dashboard_modules_for_plan,
    minimum_plan_for_product,
    plan_includes,
    route_exempt_from_workspace_plan,
    workspace_billing_is_valid,
)


class WorkspacePlanAccessTests(unittest.TestCase):
    def test_unpaid_exceptions_are_limited_to_account_billing_and_product_routes(self):
        self.assertTrue(route_exempt_from_workspace_plan("/app/plan"))
        self.assertTrue(route_exempt_from_workspace_plan("/app/account/export"))
        self.assertTrue(route_exempt_from_workspace_plan("/app/developer/keys/key-id/revoke"))
        self.assertTrue(route_exempt_from_workspace_plan("/app/crm/contacts"))
        self.assertFalse(route_exempt_from_workspace_plan("/app"))
        self.assertFalse(route_exempt_from_workspace_plan("/app/team"))
        self.assertFalse(route_exempt_from_workspace_plan("/app/business-settings"))

    def test_workspace_access_requires_valid_paid_period_or_grace(self):
        self.assertTrue(workspace_billing_is_valid("active", True, False))
        self.assertTrue(workspace_billing_is_valid("non_renewing", True, False))
        self.assertTrue(workspace_billing_is_valid("past_due", False, True))
        for state in ("pending", "cancelled", "expired", "unknown", None):
            with self.subTest(state=state):
                self.assertFalse(workspace_billing_is_valid(state, True, True))
        self.assertFalse(workspace_billing_is_valid("active", False, True))
        self.assertFalse(workspace_billing_is_valid("past_due", True, False))

    def test_plan_hierarchy_fails_closed_for_unknown_tiers(self):
        self.assertTrue(plan_includes("starter", "starter"))
        self.assertTrue(plan_includes("growth", "scale"))
        self.assertFalse(plan_includes("scale", "growth"))
        self.assertFalse(plan_includes("growth", "unknown"))

    def test_product_routes_have_distinct_workspace_plan_minimums(self):
        self.assertEqual(minimum_plan_for_product("crm"), "starter")
        self.assertEqual(minimum_plan_for_product("profitpilot-ai"), "starter")
        self.assertEqual(minimum_plan_for_product("commercepilot-ai"), "growth")
        self.assertEqual(minimum_plan_for_product("workflowgenius-ai"), "growth")
        self.assertEqual(minimum_plan_for_product("supportbot-ai"), "growth")
        self.assertEqual(minimum_plan_for_product("connect-developer"), "scale")
        self.assertIsNone(minimum_plan_for_product("unknown"))

    def test_dashboard_modules_have_plan_specific_access(self):
        starter = {x["key"]: x["included"] for x in dashboard_modules_for_plan("starter")}
        growth = {x["key"]: x["included"] for x in dashboard_modules_for_plan("growth")}
        scale = {x["key"]: x["included"] for x in dashboard_modules_for_plan("scale")}
        self.assertTrue(starter["crm"])
        self.assertFalse(starter["inventory"])
        self.assertTrue(growth["inventory"])
        self.assertTrue(growth["analytics"])
        self.assertFalse(growth["connect"])
        self.assertTrue(scale["connect"])


if __name__ == "__main__":
    unittest.main()
