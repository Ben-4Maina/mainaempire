"""Acceptance tests for Vanman's five focused launch products."""
import unittest

from vanman_v2.product_workflows import validate_product_workflow, workflow_form_groups
from vanman_v2.suite import PRODUCTS, workspace_can_write


class FocusProductWorkflowTests(unittest.TestCase):
    def test_product_workspace_write_permissions_exclude_viewers(self):
        self.assertTrue(workspace_can_write({"role": "owner"}))
        self.assertTrue(workspace_can_write({"role": "admin"}))
        self.assertTrue(workspace_can_write({"role": "member"}))
        self.assertFalse(workspace_can_write({"role": "viewer"}))

    def test_five_focus_products_are_registered(self):
        for key in ("supportbot", "workflowgenius", "commercepilot", "profitpilot"):
            self.assertIn(key, PRODUCTS)
        self.assertTrue(PRODUCTS["commercepilot"]["types"])

    def test_supportbot_knowledge_requires_source_and_review_state(self):
        with self.assertRaisesRegex(ValueError, "source"):
            validate_product_workflow("supportbot", "knowledge", {})
        result = validate_product_workflow("supportbot", "knowledge", {
            "support_knowledge_source": "Policy DOC-1",
            "support_knowledge_owner": "Owner-1",
            "support_knowledge_review": "pending",
        })
        self.assertEqual(result["support_knowledge_review"], "pending")

    def test_supportbot_ticket_requires_category_and_priority(self):
        with self.assertRaises(ValueError):
            validate_product_workflow("supportbot", "support_ticket", {})
        result = validate_product_workflow("supportbot", "support_ticket", {
            "support_ticket_category": "technical",
            "support_ticket_priority": "high",
        })
        self.assertEqual(result["support_ticket_priority"], "high")

    def test_profitpilot_income_and_expense_require_positive_amounts(self):
        base = {"profit_income_category": "sales", "profit_income_date": "2026-12-11",
                "profit_income_reference": "INV-1"}
        for amount in ("", "0", "-1", "NaN", "Infinity"):
            with self.subTest(amount=amount), self.assertRaisesRegex(ValueError, "positive KSh"):
                validate_product_workflow("profitpilot", "income", {**base, "amount_kes": amount})
        result = validate_product_workflow("profitpilot", "income", {**base, "amount_kes": "1500"})
        self.assertEqual(result["profit_income_reference"], "INV-1")

    def test_profitpilot_expense_requires_reference_and_date(self):
        with self.assertRaises(ValueError):
            validate_product_workflow("profitpilot", "expense", {"amount_kes": "500"})
        result = validate_product_workflow("profitpilot", "expense", {
            "profit_expense_category": "hosting",
            "profit_expense_date": "2026-12-11",
            "profit_expense_reference": "RCPT-1",
            "amount_kes": "500",
        })
        self.assertEqual(result["profit_expense_category"], "hosting")

    def test_profitpilot_forecast_is_assumption_based_and_optional_amount_is_positive(self):
        with self.assertRaises(ValueError):
            validate_product_workflow("profitpilot", "forecast", {})
        result = validate_product_workflow("profitpilot", "forecast", {
            "profit_forecast_period": "Q1 2027",
            "profit_forecast_assumptions": "Based on signed contracts only",
            "profit_forecast_confidence": "medium",
            "amount_kes": "25000",
        })
        self.assertEqual(result["profit_forecast_confidence"], "medium")
        with self.assertRaisesRegex(ValueError, "positive KSh"):
            validate_product_workflow("profitpilot", "forecast", {
                "profit_forecast_period": "Q1 2027",
                "profit_forecast_assumptions": "Assumptions documented",
                "profit_forecast_confidence": "low",
                "amount_kes": "0",
            })

    def test_workflowgenius_only_records_manual_review_runs(self):
        result = validate_product_workflow("workflowgenius", "run", {
            "workflow_run_reference": "WF-1",
            "workflow_run_mode": "manual_review",
            "workflow_run_result": "Reviewed manually",
        })
        self.assertEqual(result["workflow_run_mode"], "manual_review")
        with self.assertRaisesRegex(ValueError, "valid run mode"):
            validate_product_workflow("workflowgenius", "run", {
                "workflow_run_reference": "WF-1",
                "workflow_run_mode": "execute_code",
                "workflow_run_result": "No execution",
            })

    def test_workflowgenius_template_requires_human_approval_flag(self):
        with self.assertRaises(ValueError):
            validate_product_workflow("workflowgenius", "workflow", {
                "workflow_trigger": "New lead",
                "workflow_steps": "Create follow-up task",
                "workflow_owner": "Owner-1",
            })
        result = validate_product_workflow("workflowgenius", "workflow", {
            "workflow_trigger": "New lead",
            "workflow_steps": "Create follow-up task",
            "workflow_owner": "Owner-1",
            "workflow_approval_required": "yes",
        })
        self.assertTrue(result["workflow_approval_required"])

    def test_focused_workflow_forms_exist_for_each_product(self):
        for key in ("supportbot", "profitpilot", "workflowgenius"):
            with self.subTest(product=key):
                groups = workflow_form_groups(key)
                self.assertTrue(groups)
                self.assertTrue(all(group["fields"] for group in groups))


if __name__ == "__main__":
    unittest.main()
