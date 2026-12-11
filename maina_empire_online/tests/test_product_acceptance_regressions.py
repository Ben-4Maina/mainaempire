"""Acceptance regressions for the five approved Vanman products."""
import unittest

from vanman_v2.app import app, validate_crm_contact
from vanman_v2.suite import inventory_balances, validate_inventory_fields


class CRMInputAcceptanceTests(unittest.TestCase):
    def test_crm_rejects_missing_short_and_oversized_names(self):
        for name in ("", "A", "x" * 181):
            with self.subTest(name_length=len(name)), self.assertRaises(ValueError):
                validate_crm_contact({"name": name})

    def test_crm_rejects_invalid_email_and_oversized_notes(self):
        with self.assertRaisesRegex(ValueError, "email"):
            validate_crm_contact({"name": "Valid Customer", "email": "bad-address"})
        with self.assertRaisesRegex(ValueError, "lengths"):
            validate_crm_contact({"name": "Valid Customer", "notes": "x" * 3001})

    def test_crm_normalizes_blank_optional_fields_and_status(self):
        result = validate_crm_contact({"name": " Valid Customer ", "email": " ",
            "phone": " ", "company": " ", "notes": " ", "status": "QUALIFIED"})
        self.assertEqual(result["name"], "Valid Customer")
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(result["email"], "")


class CommercePilotAcceptanceTests(unittest.TestCase):
    def test_inventory_rejects_non_finite_negative_and_excessive_quantities(self):
        for quantity in ("NaN", "Infinity", "-1", "1000000001"):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                validate_inventory_fields("commercepilot", "product", "SKU-1", quantity, "in")

    def test_inventory_balance_ignores_malformed_legacy_rows(self):
        rows = [
            {"record_type": "product", "metadata": {"sku": "SKU-1", "initial_quantity": "10"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-1", "quantity_delta": "bad"}},
            {"record_type": "stock_movement", "metadata": "not-json-object"},
        ]
        self.assertEqual(str(inventory_balances(rows)["SKU-1"]), "10")


class CRMRouteAccessAcceptanceTests(unittest.TestCase):
    def test_core_workspace_pages_require_login(self):
        with app.test_client() as client:
            for path in ("/app/crm", "/app/crm/deals", "/app/suite/commercepilot",
                         "/app/suite/workflowgenius", "/app/suite/supportbot", "/app/suite/profitpilot"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertIn(response.status_code, (302, 401))


if __name__ == "__main__":
    unittest.main()
