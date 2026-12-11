import unittest
from decimal import Decimal

from vanman_v2.quote_policy import parse_quote


class QuotePolicyTests(unittest.TestCase):
    def test_accepts_valid_kes_amounts(self):
        self.assertEqual(parse_quote("1250"), Decimal("1250"))
        self.assertEqual(parse_quote("1250.50"), Decimal("1250.50"))

    def test_rejects_empty_non_numeric_zero_and_negative_values(self):
        for value in ("", "abc", "0", "-1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_quote(value)

    def test_rejects_nan_infinity_and_excess_precision(self):
        for value in ("NaN", "Infinity", "1.001"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_quote(value)
