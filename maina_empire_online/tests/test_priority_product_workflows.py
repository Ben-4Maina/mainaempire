"""Validation tests for structured workflows in Vanman's priority products."""
import unittest

from vanman_v2.product_workflows import validate_product_workflow, workflow_form_fields, workflow_form_groups
from vanman_v2.app import app
from vanman_v2.suite import inventory_balances, validate_inventory_fields


class PriorityProductWorkflowTests(unittest.TestCase):
    def test_delivery_request_requires_route_and_cargo(self):
        with self.assertRaisesRegex(ValueError, "Pickup location"):
            validate_product_workflow("deliveryflow", "delivery_request", {})
        result = validate_product_workflow("deliveryflow", "delivery_request", {
            "pickup_location": "Nakuru", "dropoff_location": "Nairobi",
            "cargo_description": "Packaged goods",
        })
        self.assertEqual(result["pickup_location"], "Nakuru")

    def test_operator_verification_defaults_to_pending_by_omission(self):
        result = validate_product_workflow("deliveryflow", "operator", {
            "operator_name": "Example Logistics", "operator_contact": "0712345678",
            "operator_service_area": "Nakuru",
        })
        self.assertNotIn("operator_verification", result)

    def test_operator_cannot_self_assert_verified_status(self):
        with self.assertRaisesRegex(ValueError, "verification status"):
            validate_product_workflow("deliveryflow", "operator", {
                "operator_name": "Example Logistics", "operator_contact": "0712345678",
                "operator_service_area": "Nakuru", "operator_verification": "verified",
            })

    def test_installation_cannot_self_assert_partner_verification(self):
        with self.assertRaisesRegex(ValueError, "completion verification"):
            validate_product_workflow("solarconnect", "installation", {
                "installation_partner": "Example Solar", "installation_verification": "partner_confirmed",
            })

    def test_property_lead_requires_explicit_contact_consent(self):
        data = {"property_location": "Nakuru", "property_consent": ""}
        with self.assertRaisesRegex(ValueError, "consent"):
            validate_product_workflow("propertyconnect", "property_lead", data)
        data["property_consent"] = "yes"
        result = validate_product_workflow("propertyconnect", "property_lead", data)
        self.assertTrue(result["property_consent"])

    def test_solar_lead_requires_location_need_and_consent(self):
        data = {"solar_site_location": "Ruiru", "solar_energy_need": "Home backup"}
        with self.assertRaisesRegex(ValueError, "consent"):
            validate_product_workflow("solarconnect", "solar_lead", data)
        data["solar_consent"] = "on"
        self.assertTrue(validate_product_workflow("solarconnect", "solar_lead", data)["solar_consent"])

    def test_property_listing_requires_authority_and_positive_price(self):
        data = {
            "property_listing_location": "Nakuru",
            "property_listing_type": "residential",
            "property_listing_price_kes": "0",
            "property_listing_contact": "Agent",
            "property_listing_authority_reference": "AUTH-1",
        }
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            validate_product_workflow("propertyconnect", "property_listing", data)
        data["property_listing_price_kes"] = "25000"
        data["property_listing_bedrooms"] = "2.5"
        with self.assertRaisesRegex(ValueError, "whole number"):
            validate_product_workflow("propertyconnect", "property_listing", data)
        data["property_listing_bedrooms"] = "2"
        self.assertEqual(
            validate_product_workflow("propertyconnect", "property_listing", data)["property_listing_price_kes"],
            "25000",
        )

    def test_solar_quotation_requires_installer_reference_and_amount(self):
        with self.assertRaisesRegex(ValueError, "Installer company"):
            validate_product_workflow("solarconnect", "quotation", {})
        result = validate_product_workflow("solarconnect", "quotation", {
            "quote_installer_reference": "Installer ref 1",
            "quote_reference": "Q-2026-01",
            "quote_amount_kes": "185000",
        })
        self.assertEqual(result["quote_amount_kes"], "185000")

    def test_delivery_tracking_update_requires_dispatch_reference(self):
        with self.assertRaisesRegex(ValueError, "Dispatch reference"):
            validate_product_workflow("deliveryflow", "tracking_update", {})
        result = validate_product_workflow("deliveryflow", "tracking_update", {
            "tracking_dispatch_reference": "DSP-001",
            "tracking_stage": "in_transit",
            "tracking_location": "Nakuru",
        })
        self.assertEqual(result["tracking_stage"], "in_transit")

    def test_store_order_requires_valid_sku_and_positive_quantity(self):
        with self.assertRaisesRegex(ValueError, "SKU"):
            validate_product_workflow("commercepilot", "store_order", {
                "order_sku": "bad sku", "order_quantity": "1"
            })
        with self.assertRaisesRegex(ValueError, "quantity"):
            validate_product_workflow("commercepilot", "store_order", {
                "order_sku": "SKU-1", "order_quantity": "0"
            })
        result = validate_product_workflow("commercepilot", "store_order", {
            "order_sku": " sku-1 ", "order_quantity": "2"
        })
        self.assertEqual(result["order_sku"], "SKU-1")

    def test_inventory_ledger_counts_order_reservations_and_cancellations(self):
        rows = [
            {"record_type": "product", "metadata": {"sku": "SKU-1", "initial_quantity": "10"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-1", "quantity_delta": "-3", "movement": "order_reservation"}},
            {"record_type": "stock_movement", "metadata": {"sku": "SKU-1", "quantity_delta": "3", "movement": "order_cancellation_reversal"}},
        ]
        self.assertEqual(inventory_balances(rows)["SKU-1"], 10)

    def test_stock_movement_rejects_zero_and_invalid_direction(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            validate_inventory_fields("commercepilot", "stock_movement", "SKU-1", "0", "in")
        with self.assertRaisesRegex(ValueError, "Choose stock received"):
            validate_inventory_fields("commercepilot", "stock_movement", "SKU-1", "2", "unknown")

    def test_workflow_form_fields_are_unique(self):
        for product in ("commercepilot", "deliveryflow", "propertyconnect", "solarconnect"):
            names = [field["name"] for field in workflow_form_fields(product)]
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(names)

    def test_workflow_form_groups_preserve_record_type_context(self):
        for product in ("commercepilot", "deliveryflow", "propertyconnect", "solarconnect"):
            groups = workflow_form_groups(product)
            self.assertTrue(groups)
            self.assertEqual(len({group["record_type"] for group in groups}), len(groups))
            self.assertTrue(all(group["fields"] for group in groups))

    def test_priority_product_workspaces_and_status_route_are_registered(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/app/suite/<slug>", rules)
        self.assertIn("/app/suite/<slug>/records", rules)
        self.assertIn("/app/suite/<slug>/records/<record_id>/status", rules)
        with app.test_client() as client:
            response = client.post(
                "/app/suite/deliveryflow/records/00000000-0000-0000-0000-000000000001/status",
                data={"status": "completed"},
            )
        self.assertIn(response.status_code, (302, 400, 401))


if __name__ == "__main__":
    unittest.main()
