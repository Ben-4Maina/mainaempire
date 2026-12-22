import unittest
from decimal import Decimal

from vanman_v2.finance_mvp import _money, _text, _valid_iso_date, CATEGORIES, PAYMENT_METHODS, csv_safe_cell, finance_csv
from vanman_v2.role_permissions import permission_for_route, role_has_permission


class VanmanFinanceMvpValidationTests(unittest.TestCase):
    def test_money_accepts_positive_kes_values(self):
        self.assertEqual(_money("1250.50", "invoice"), Decimal("1250.50"))

    def test_money_rejects_zero_negative_and_invalid_values(self):
        for value in ("0", "-1", "abc", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _money(value, "expense")

    def test_iso_date_validation_accepts_real_dates_and_rejects_invalid_dates(self):
        self.assertTrue(_valid_iso_date("2026-12-23"))
        self.assertFalse(_valid_iso_date("2026-02-30"))
        self.assertFalse(_valid_iso_date("23-12-2026"))
        self.assertFalse(_valid_iso_date(""))

    def test_text_trims_and_enforces_length(self):
        self.assertEqual(_text("  Mwangi Hardware  ", "customer"), "Mwangi Hardware")
        with self.assertRaises(ValueError):
            _text("x", "customer")

    def test_csv_export_neutralizes_spreadsheet_formulas(self):
        self.assertEqual(csv_safe_cell("=1+1"), "'=1+1")
        self.assertEqual(csv_safe_cell("  @SUM(A1:A2)"), "'  @SUM(A1:A2)")
        self.assertEqual(csv_safe_cell("normal text"), "normal text")

    def test_finance_csv_has_stable_columns_and_safe_text(self):
        content = finance_csv([{
            "record_type": "invoice", "title": "=HYPERLINK('x')", "amount_kes": "100.00",
            "status": "open", "due_at": "2026-12-20", "metadata": {"invoice_number": "VM-1"}
        }])
        self.assertIn("record_type,reference,description,amount_kes,date,status", content)
        self.assertIn("VM-1,'=HYPERLINK", content)
        self.assertIn("VM-1", content)

    def test_finance_routes_require_finance_permissions(self):
        self.assertEqual(permission_for_route("/app/invoices", "GET"), "finance.read")
        self.assertEqual(permission_for_route("/app/invoices", "POST"), "finance.write")
        self.assertEqual(permission_for_route("/app/expenses", "POST"), "finance.write")
        self.assertEqual(permission_for_route("/app/expenses/receipt", "GET"), "finance.read")
        self.assertEqual(permission_for_route("/app/expenses/receipt", "POST"), "finance.write")
        self.assertEqual(permission_for_route("/app/expenses/receipt/123/approve", "POST"), "finance.write")
        self.assertTrue(role_has_permission("accountant", "finance.write"))
        self.assertFalse(role_has_permission("sales", "finance.write"))
        self.assertTrue(role_has_permission("owner", "finance.write"))

    def test_finance_options_are_explicit(self):
        self.assertIn("Stock / supplies", CATEGORIES)
        self.assertIn("M-Pesa", PAYMENT_METHODS)
        self.assertIn("Bank transfer", PAYMENT_METHODS)


if __name__ == "__main__":
    unittest.main()
