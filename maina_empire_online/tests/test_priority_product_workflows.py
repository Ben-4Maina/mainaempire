"""Validation tests for structured workflows in Vanman's priority products."""
import unittest

from vanman_v2.product_workflows import validate_product_workflow, workflow_form_fields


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

    def test_workflow_form_fields_are_unique(self):
        for product in ("commercepilot", "deliveryflow", "propertyconnect", "solarconnect"):
            names = [field["name"] for field in workflow_form_fields(product)]
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(names)


if __name__ == "__main__":
    unittest.main()
