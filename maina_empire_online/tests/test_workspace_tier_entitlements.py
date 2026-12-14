import unittest

from vanman_v2.entitlements import (
    PRODUCT_ROUTE_ENTITLEMENTS,
    product_key_for_suite_path,
    workspace_billing_grants_access,
)
from vanman_v2.features import product_gate_for_path, tiered_feature_for_path


class WorkspaceTierEntitlementPolicyTests(unittest.TestCase):
    def test_exactly_four_suite_routes_map_to_approved_product_slugs(self):
        self.assertEqual(
            PRODUCT_ROUTE_ENTITLEMENTS,
            {
                "crm": "crm",
                "workflowgenius": "workflowgenius-ai",
                "commercepilot": "commercepilot-ai",
                "supportbot": "supportbot-ai",
                "profitpilot": "profitpilot-ai",
            },
        )

    def test_suite_route_resolver_accepts_nested_product_actions(self):
        self.assertEqual(product_key_for_suite_path("/app/suite/supportbot/ask"), "supportbot-ai")
        self.assertEqual(product_key_for_suite_path("/app/suite/profitpilot"), "profitpilot-ai")

    def test_suite_route_resolver_rejects_unknown_or_unrelated_routes(self):
        self.assertIsNone(product_key_for_suite_path("/app/suite/not-a-product"))
        self.assertIsNone(product_key_for_suite_path("/app/plan"))
        self.assertIsNone(product_key_for_suite_path("/products/supportbot"))

    def test_shared_workspace_routes_map_to_the_five_product_entitlements(self):
        self.assertEqual(product_gate_for_path("/app/analytics"), "profitpilot-ai")
        self.assertEqual(product_gate_for_path("/app/forecast"), "profitpilot-ai")
        self.assertEqual(product_gate_for_path("/app/desk"), "supportbot-ai")
        self.assertIsNone(product_gate_for_path("/app/developer/keys"))
        self.assertIsNone(product_gate_for_path("/app/developer/keys/key-id/revoke"))
        self.assertEqual(product_gate_for_path("/app/files"), "desk-cloud")
        self.assertEqual(product_gate_for_path("/app/files/file-id/download"), "desk-cloud")
        self.assertEqual(product_gate_for_path("/app/desk/tickets"), "supportbot-ai")
        self.assertEqual(tiered_feature_for_path("/app/team"), "team_management")
        self.assertEqual(tiered_feature_for_path("/app/team/switch"), "team_management")

    def test_active_subscription_grants_access_only_during_paid_period(self):
        self.assertTrue(workspace_billing_grants_access("active", True, False))
        self.assertFalse(workspace_billing_grants_access("active", False, True))

    def test_past_due_subscription_grants_access_only_during_grace(self):
        self.assertTrue(workspace_billing_grants_access("past_due", False, True))
        self.assertFalse(workspace_billing_grants_access("past_due", True, False))

    def test_non_renewing_subscription_grants_access_until_paid_period_ends(self):
        self.assertTrue(workspace_billing_grants_access("non_renewing", True, False))
        self.assertFalse(workspace_billing_grants_access("non_renewing", False, True))

    def test_pending_cancelled_expired_and_unknown_states_never_grant_access(self):
        for state in ("pending", "cancelled", "expired", "unknown", None):
            with self.subTest(state=state):
                self.assertFalse(workspace_billing_grants_access(state, True, True))


if __name__ == "__main__":
    unittest.main()
