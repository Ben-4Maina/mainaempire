"""Additional acceptance regressions for CRM and priority product workflows."""
import unittest

from vanman_v2.app import app, validate_crm_contact
from vanman_v2.product_workflows import validate_product_workflow
from vanman_v2.suite import inventory_balances, validate_inventory_fields


class CRMInputAcceptanceTests(unittest.TestCase):
    def test_crm_rejects_missing_short_and_oversized_names(self):
        for name in ("", "A", "x" * 181):
            with self.subTest(name_length=len(name)):
                with self.assertRaises(ValueError):
                    validate_crm_contact({"name": name})

    def test_crm_rejects_invalid_email_and_oversized_notes(self):
        with self.assertRaisesRegex(ValueError, "email"):
            validate_crm_contact({"name": "Valid Customer", "email": "bad-address"})
        with self.assertRaisesRegex(ValueError, "lengths"):
            validate_crm_contact({"name": "Valid Customer", "notes": "x" * 3001})

    def test_crm_normalizes_blank_optional_fields_and_status(self):
        result = validate_crm_contact({
            "name": "  Valid Customer  ", "email": "  ", "phone": "  ",
            "company": "  ", "notes": "  ", "status": "QUALIFIED",
        })
        self.assertEqual(result["name"], "Valid Customer")
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(result["email"], "")
        self.assertEqual(result["phone"], "")


class ProductWorkflowAcceptanceTests(unittest.TestCase):
    def test_numeric_workflow_fields_reject_nan_infinity_negative_and_overflow(self):
        for amount in ("NaN", "Infinity", "-0.01", "1000000000000"):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    validate_product_workflow("solarconnect", "quotation", {
                        "quote_installer_reference": "Installer ref",
                        "quote_reference": "QUOTE-1", "quote_amount_kes": amount,
                    })

    def test_select_fields_reject_values_outside_the_published_options(self):
        with self.assertRaisesRegex(ValueError, "valid property type"):
            validate_product_workflow("propertyconnect", "property_listing", {
                "property_listing_location": "Nakuru",
                "property_listing_type": "unapproved-type",
                "property_listing_price_kes": "25000",
                "property_listing_contact": "Agent",
                "property_listing_authority_reference": "AUTH-1",
            })

    def test_dates_and_local_datetimes_are_strictly_validated(self):
        with self.assertRaisesRegex(ValueError, "valid date"):
            validate_product_workflow("solarconnect", "assessment", {
                "assessment_site_reference": "SITE-1", "assessment_date": "2026-02-30",
            })
        with self.assertRaisesRegex(ValueError, "valid date and time"):
            validate_product_workflow("propertyconnect", "viewing", {
                "viewing_property_reference": "PROP-1",
                "viewing_datetime": "2026-12-11 10:30",
                "viewing_contact_reference": "CONTACT-1",
            })

    def test_optional_text_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "500 characters"):
            validate_product_workflow("deliveryflow", "tracking_update", {
                "tracking_dispatch_reference": "DSP-1", "tracking_note": "x" * 501,
            })

    def test_inventory_rejects_non_finite_and_excessive_quantities(self):
        for quantity in ("NaN", "Infinity", "-1", "1000000001"):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    validate_inventory_fields("commercepilot", "product", "SKU-1", quantity, "in")

    def test_inventory_balance_ignores_malformed_legacy_rows(self):
        rows = [
            {"record_type": "product", "metadata": {"sku": "SKU-1", "initial_quantity": "10"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-1", "quantity_delta": "bad"}},
            {"record_type": "stock_movement", "metadata": "not-json-object"},
        ]
        self.assertEqual(str(inventory_balances(rows)["SKU-1"]), "10")


class CRMRouteAccessAcceptanceTests(unittest.TestCase):
    def test_crm_and_suite_pages_require_login(self):
        with app.test_client() as client:
            for path in ("/app/crm", "/app/crm/deals", "/app/suite/commercepilot"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertIn(response.status_code, (302, 401))


if __name__ == "__main__":
    unittest.main()
