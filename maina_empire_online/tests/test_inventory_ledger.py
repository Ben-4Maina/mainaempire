"""Pure validation tests for the workspace-scoped CommercePilot inventory ledger."""
import unittest
from decimal import Decimal

from vanman_v2.suite import inventory_balances, validate_inventory_fields


class InventoryLedgerValidationTests(unittest.TestCase):
    def test_product_record_normalizes_sku_and_stores_opening_quantity(self):
        result = validate_inventory_fields("commercepilot", "product", " sku-01 ", "12", "in")
        self.assertEqual(result["sku"], "SKU-01")
        self.assertEqual(Decimal(result["initial_quantity"]), Decimal("12"))
        self.assertEqual(result["movement"], "opening")

    def test_stock_movement_records_signed_quantity(self):
        received = validate_inventory_fields("commercepilot", "stock_movement", "SKU-01", "5", "in")
        issued = validate_inventory_fields("commercepilot", "stock_movement", "SKU-01", "2", "out")
        self.assertEqual(Decimal(received["quantity_delta"]), Decimal("5"))
        self.assertEqual(Decimal(issued["quantity_delta"]), Decimal("-2"))

    def test_invalid_sku_quantity_and_direction_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_inventory_fields("commercepilot", "product", "bad sku", "1", "in")
        with self.assertRaises(ValueError):
            validate_inventory_fields("commercepilot", "stock_movement", "SKU", "0", "in")
        with self.assertRaises(ValueError):
            validate_inventory_fields("commercepilot", "stock_movement", "SKU", "1", "sideways")

    def test_other_products_are_not_affected(self):
        self.assertEqual(validate_inventory_fields("leadgenius", "prospect", "", "", ""), {})

    def test_balance_sums_opening_stock_and_signed_movements(self):
        rows = [
            {"record_type": "product", "metadata": {"sku": "SKU-01", "initial_quantity": "12"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-01", "quantity_delta": "5"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-01", "quantity_delta": "-3"}},
        ]
        self.assertEqual(inventory_balances(rows)["SKU-01"], Decimal("14"))


if __name__ == "__main__":
    unittest.main()
