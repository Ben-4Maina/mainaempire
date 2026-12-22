import unittest
from datetime import date, datetime

from vanman_v2.performance import (
    build_period_series, build_scenario_forecast, infer_monthly_growth,
)


class BusinessPerformanceTests(unittest.TestCase):
    def test_daily_monthly_and_yearly_periods_are_built(self):
        rows = [
            {"record_type": "income", "created_at": datetime(2026, 12, 23, 10), "amount_kes": 1000, "status": "completed"},
            {"record_type": "expense", "created_at": datetime(2026, 12, 23, 11), "amount_kes": 300, "status": "completed"},
            {"record_type": "expense", "created_at": datetime(2026, 12, 23, 12), "amount_kes": 900, "status": "pending_review"},
        ]
        series = build_period_series(rows, date(2026, 12, 23))
        self.assertEqual(len(series["daily"]), 30)
        self.assertEqual(len(series["monthly"]), 12)
        self.assertEqual(len(series["yearly"]), 5)
        self.assertEqual(series["daily"][-1]["income"], 1000)
        self.assertEqual(series["daily"][-1]["expenses"], 300)
        self.assertEqual(series["daily"][-1]["profit"], 700)

    def test_expense_uses_entered_transaction_date(self):
        rows = [{
            "record_type": "expense", "created_at": datetime(2026, 12, 23, 10),
            "amount_kes": 300, "status": "completed",
            "metadata": {"expense_date": "2026-11-28"},
        }]
        series = build_period_series(rows, date(2026, 12, 23))
        self.assertEqual(series["daily"][-1]["expenses"], 0)
        self.assertEqual(series["monthly"][-2]["expenses"], 300)

    def test_forecast_does_not_invent_baseline(self):
        forecast = build_scenario_forecast([], [], periods=3)
        self.assertEqual(forecast["months"][0]["expected"]["income"], 0)
        self.assertFalse(forecast["has_income_history"])
        self.assertEqual(forecast["confidence_label"], "Insufficient history")

    def test_forecast_scenarios_are_ordered(self):
        forecast = build_scenario_forecast([100, 110, 120, 130, 140, 150],
                                           [40, 40, 40, 40, 40, 40], periods=2)
        first = forecast["months"][0]
        self.assertLess(first["cautious"]["income"], first["expected"]["income"])
        self.assertLess(first["expected"]["income"], first["upside"]["income"])
        self.assertEqual(forecast["confidence_label"], "Moderate")

    def test_growth_override_is_bounded(self):
        forecast = build_scenario_forecast([100] * 6, [20] * 6, growth_override=100, periods=1)
        self.assertEqual(forecast["base_growth_pct"], 30)
        self.assertEqual(forecast["months"][0]["expected"]["income"], 130)

    def test_growth_inference_needs_six_periods_and_is_bounded(self):
        self.assertEqual(infer_monthly_growth([100, 200]), 0)
        self.assertLessEqual(infer_monthly_growth([1, 1, 1, 1000, 1000, 1000]), 15)


if __name__ == "__main__":
    unittest.main()
