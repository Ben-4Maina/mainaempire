import unittest
from decimal import Decimal

from vanman_v2.finance_mvp import _money, _text, CATEGORIES, PAYMENT_METHODS


class VanmanFinanceMvpValidationTests(unittest.TestCase):
    def test_money_accepts_positive_kes_values(self):
        self.assertEqual(_money("1250.50", "invoice"), Decimal("1250.50"))

    def test_money_rejects_zero_negative_and_invalid_values(self):
        for value in ("0", "-1", "abc", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _money(value, "expense")

    def test_text_trims_and_enforces_length(self):
        self.assertEqual(_text("  Mwangi Hardware  ", "customer"), "Mwangi Hardware")
        with self.assertRaises(ValueError):
            _text("x", "customer")

    def test_finance_options_are_explicit(self):
        self.assertIn("Stock / supplies", CATEGORIES)
        self.assertIn("M-Pesa", PAYMENT_METHODS)
        self.assertIn("Bank transfer", PAYMENT_METHODS)


if __name__ == "__main__":
    unittest.main()
