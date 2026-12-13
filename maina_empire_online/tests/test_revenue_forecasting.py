import unittest

from vanman_v2.forecasting import build_revenue_forecast


class RevenueForecastTests(unittest.TestCase):
    def test_uses_six_month_average_and_compounds_growth(self):
        result = build_revenue_forecast([100, 200, 300], 10, 2)
        self.assertEqual(result[0]["revenue"], 220.0)
        self.assertEqual(result[1]["revenue"], 242.0)

    def test_empty_history_does_not_invent_revenue(self):
        self.assertEqual(
            build_revenue_forecast([], 25, 3),
            [
                {"label": "Month +1", "revenue": 0.0},
                {"label": "Month +2", "revenue": 0.0},
                {"label": "Month +3", "revenue": 0.0},
            ],
        )

    def test_growth_is_clamped_and_negative_values_are_ignored(self):
        result = build_revenue_forecast([-50, 100], 500, 1)
        self.assertEqual(result[0]["revenue"], 200.0)

    def test_invalid_assumption_defaults_to_zero_growth(self):
        result = build_revenue_forecast([120, 180], "not-a-number", 1)
        self.assertEqual(result[0]["revenue"], 150.0)


if __name__ == "__main__":
    unittest.main()
