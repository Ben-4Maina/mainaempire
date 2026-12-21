"""Tests for the read-only, workspace-scoped Business Pulse action list."""
import unittest

from vanman_v2.business_pulse import compose_priorities


class BusinessPulseTests(unittest.TestCase):
    def test_prioritises_overdue_balances_and_filters_fully_paid_invoices(self):
        items = compose_priorities(
            overdue_invoices=[
                {"title": "Invoice 1", "amount_kes": "1200", "metadata": {"invoice_number": "VM-001", "paid_amount_kes": "200"}},
                {"title": "Invoice 2", "amount_kes": "500", "metadata": {"invoice_number": "VM-002", "paid_amount_kes": "500"}},
            ]
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["priority"], "High")
        self.assertEqual(items[0]["title"], "Collect payment · VM-001")
        self.assertEqual(items[0]["detail"], "KSh 1,000.00 outstanding")

    def test_combines_sales_support_and_stock_actions(self):
        items = compose_priorities(
            stale_deals=[{"title": "Renewal", "value_kes": "3000", "contact_name": "Acme"}],
            open_tickets=[{"subject": "Cannot log in", "priority": "urgent", "ticket_number": "VD-1"}],
            low_stock=[{"title": "Restock · SKU-1", "details": "2 units remaining"}],
        )
        self.assertEqual(len(items), 3)
        self.assertEqual([item["priority"] for item in items], ["High", "Medium", "Medium"])
        self.assertEqual({item["url"] for item in items}, {
            "/app/suite/commercepilot", "/app/crm/deals", "/app/desk"
        })

    def test_ignores_invalid_invoice_amounts(self):
        items = compose_priorities(overdue_invoices=[
            {"title": "Bad invoice", "amount_kes": "not-a-number", "metadata": {}}
        ])
        self.assertEqual(items, [])

    def test_empty_workspace_has_no_recommended_actions(self):
        self.assertEqual(compose_priorities(), [])


if __name__ == "__main__":
    unittest.main()
