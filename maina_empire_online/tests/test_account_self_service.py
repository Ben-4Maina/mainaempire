import unittest

from vanman_v2.account import ACCOUNT_EXPORT_TABLES, valid_profile


class AccountSelfServiceTests(unittest.TestCase):
    def test_export_allowlist_contains_only_workspace_business_records(self):
        self.assertIn("v2_crm_contacts", ACCOUNT_EXPORT_TABLES)
        self.assertIn("v2_service_orders", ACCOUNT_EXPORT_TABLES)
        self.assertNotIn("v2_payment_transactions", ACCOUNT_EXPORT_TABLES)
        self.assertNotIn("v2_workspace_billing_subscriptions", ACCOUNT_EXPORT_TABLES)
        self.assertNotIn("v2_api_keys", ACCOUNT_EXPORT_TABLES)

    def test_profile_validation_trims_values(self):
        self.assertEqual(valid_profile("  Ada Maina ", " +254 700 000 000 "),
                         ("Ada Maina", "+254 700 000 000"))

    def test_profile_validation_rejects_short_name_and_invalid_phone(self):
        with self.assertRaises(ValueError):
            valid_profile("A", "")
        with self.assertRaises(ValueError):
            valid_profile("Ada Maina", "phone-number")


if __name__ == "__main__":
    unittest.main()
