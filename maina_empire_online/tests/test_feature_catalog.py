import unittest

from vanman_v2.feature_catalog import FEATURES, features_for_tier, tier_includes
from vanman_v2.ai_assistant import available_agents_for_tier
from vanman_v2.features import tiered_feature_for_path


class VanmanFeatureCatalogTests(unittest.TestCase):
    def test_catalog_contains_unique_features(self):
        keys = [item["key"] for item in FEATURES]
        self.assertEqual(len(keys), 51)
        self.assertEqual(len(keys), len(set(keys)))

    def test_advanced_workspace_routes_map_to_their_tiered_features(self):
        self.assertEqual(tiered_feature_for_path("/app/analytics"), "financial_dashboards")
        self.assertEqual(tiered_feature_for_path("/app/analytics/business-insights"), "financial_dashboards")
        self.assertEqual(tiered_feature_for_path("/app/forecast"), "cashflow_scenarios")
        self.assertEqual(tiered_feature_for_path("/app/developer/apps"), "headless_api")
        self.assertEqual(tiered_feature_for_path("/app/team"), "team_management")
        self.assertEqual(tiered_feature_for_path("/app/team/switch"), "team_management")
        self.assertIsNone(tiered_feature_for_path("/app/crm"))
        self.assertIsNone(tiered_feature_for_path("/app/developer/keys"))

    def test_tier_access_is_cumulative_and_fails_closed(self):
        self.assertTrue(tier_includes("starter", "crm_contacts"))
        self.assertFalse(tier_includes("starter", "deal_rooms"))
        self.assertTrue(tier_includes("growth", "deal_rooms"))
        self.assertFalse(tier_includes("growth", "margin_guardrails"))
        self.assertTrue(tier_includes("scale", "margin_guardrails"))
        self.assertFalse(tier_includes("scale", "custom_objects"))
        self.assertTrue(tier_includes("enterprise", "custom_objects"))
        self.assertFalse(tier_includes("unknown", "crm_contacts"))
        self.assertFalse(tier_includes("enterprise", "not_a_feature"))

    def test_planned_features_are_not_claimed_as_available(self):
        planned = [item for item in FEATURES if item["status"] == "planned"]
        self.assertGreaterEqual(len(planned), 35)
        self.assertEqual(next(item for item in FEATURES if item["key"] == "call_copilot")["status"], "available")
        self.assertEqual(next(item for item in FEATURES if item["key"] == "roleplay_simulator")["status"], "available")
        self.assertTrue(all(item["status"] != "available" for item in planned))

    def test_vanman_intelligence_specialists_follow_paid_tiers(self):
        self.assertEqual(set(available_agents_for_tier("starter")), {"business"})
        self.assertEqual(set(available_agents_for_tier("growth")), {"business", "sales", "analytics"})
        self.assertEqual(set(available_agents_for_tier("scale")), {"business", "sales", "support", "workflow", "analytics"})
        self.assertEqual(set(available_agents_for_tier("enterprise")), set(available_agents_for_tier("scale")))

    def test_feature_view_marks_access_without_mutating_registry(self):
        view = features_for_tier("starter")
        self.assertEqual(len(view), 51)
        self.assertTrue(all("included" in item for item in view))
        self.assertNotIn("included", FEATURES[0])


if __name__ == "__main__":
    unittest.main()
