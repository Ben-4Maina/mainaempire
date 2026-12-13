import unittest

from vanman_v2.business_metrics import calculate_business_metrics


class BusinessMetricsTests(unittest.TestCase):
    def test_profit_and_margins(self):
        result = calculate_business_metrics({
            "revenue": 100000, "cost_of_goods": 40000,
            "operating_expenses": 20000, "taxes": 5000, "interest": 1000,
        })
        self.assertEqual(result["gross_profit"], 60000)
        self.assertEqual(result["operating_profit"], 40000)
        self.assertEqual(result["net_profit"], 34000)
        self.assertEqual(result["gross_margin_pct"], 60)
        self.assertEqual(result["net_margin_pct"], 34)

    def test_break_even_and_customer_economics(self):
        result = calculate_business_metrics({
            "fixed_costs": 50000, "selling_price": 2500,
            "variable_cost_per_unit": 1500, "marketing_spend": 20000,
            "new_customers": 10, "average_order_value": 3000,
            "purchases_per_year": 4, "retention_years": 2,
            "revenue": 100000, "cost_of_goods": 40000,
        })
        self.assertEqual(result["break_even_units"], 50)
        self.assertEqual(result["customer_acquisition_cost"], 2000)
        self.assertEqual(result["customer_lifetime_value"], 14400)
        self.assertEqual(result["clv_to_cac_ratio"], 7.2)

    def test_sales_marketing_and_cash(self):
        result = calculate_business_metrics({
            "leads": 200, "deals_won": 30, "marketing_spend": 10000,
            "marketing_attributed_revenue": 50000, "cash_balance": 90000,
            "monthly_cash_burn": 30000,
        })
        self.assertEqual(result["lead_conversion_pct"], 15)
        self.assertEqual(result["return_on_ad_spend"], 5)
        self.assertEqual(result["cash_runway_months"], 3)

    def test_inventory_service_and_capacity(self):
        result = calculate_business_metrics({
            "average_daily_units": 8, "supplier_lead_days": 5,
            "safety_stock_units": 12, "tickets_total": 80,
            "tickets_on_time": 72, "billable_hours": 120,
            "available_hours": 160, "cost_of_goods": 50000,
            "average_inventory_value": 25000,
        })
        self.assertEqual(result["inventory_reorder_point_units"], 52)
        self.assertEqual(result["support_sla_pct"], 90)
        self.assertEqual(result["team_utilization_pct"], 75)
        self.assertEqual(result["inventory_turnover"], 2)

    def test_zero_denominators_are_safe_and_invalid_values_are_ignored(self):
        result = calculate_business_metrics({
            "revenue": -100, "leads": 0, "marketing_spend": 0,
            "monthly_cash_burn": 0, "available_hours": 0,
            "selling_price": 100, "variable_cost_per_unit": 100,
        })
        self.assertEqual(result["gross_profit"], 0)
        self.assertEqual(result["lead_conversion_pct"], 0)
        self.assertIsNone(result["return_on_ad_spend"])
        self.assertIsNone(result["cash_runway_months"])
        self.assertIsNone(result["break_even_units"])


if __name__ == "__main__":
    unittest.main()
