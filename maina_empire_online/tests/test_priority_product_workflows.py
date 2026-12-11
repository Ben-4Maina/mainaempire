"""Validation tests for structured workflows in Vanman's priority products."""
import unittest

from vanman_v2.product_workflows import validate_product_workflow, workflow_form_fields, workflow_form_groups
from vanman_v2.app import app
from vanman_v2.suite import PRODUCTS, inventory_balances, validate_inventory_fields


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


    def test_product_record_status_transitions_are_forward_only(self):
        from vanman_v2.suite import validate_record_status_transition

        self.assertEqual(validate_record_status_transition("open", "in_progress"), "in_progress")
        self.assertEqual(validate_record_status_transition("in_progress", "completed"), "completed")
        self.assertEqual(validate_record_status_transition("open", "cancelled"), "cancelled")
        self.assertEqual(validate_record_status_transition("completed", "completed"), "completed")
        self.assertEqual(validate_record_status_transition("cancelled", "cancelled"), "cancelled")
        for current, target in (
            ("open", "completed"), ("completed", "open"),
            ("completed", "in_progress"), ("cancelled", "open"),
            ("cancelled", "completed"), ("unknown", "open"),
        ):
            with self.subTest(current=current, target=target):
                with self.assertRaisesRegex(ValueError, "Invalid status transition"):
                    validate_record_status_transition(current, target)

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


class LearningHubWorkflowTests(unittest.TestCase):
    def test_course_requires_pricing_tutor_and_learning_outcomes(self):
        with self.assertRaisesRegex(ValueError, "Course title"):
            validate_product_workflow("learninghub", "course", {})
        result = validate_product_workflow("learninghub", "course", {
            "course_title": "Bookkeeping Basics", "course_subject": "Business",
            "course_level": "beginner", "course_price_kes": "2500",
            "course_tutor_reference": "TUTOR-1", "course_outline": "Core bookkeeping skills",
        })
        self.assertEqual(result["course_title"], "Bookkeeping Basics")
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            validate_product_workflow("learninghub", "course", {
                "course_title": "Course", "course_subject": "Business",
                "course_level": "beginner", "course_price_kes": "0",
                "course_tutor_reference": "TUTOR-1", "course_outline": "Outcomes",
            })

    def test_learninghub_rejects_invalid_levels_and_non_integer_lesson_sequence(self):
        with self.assertRaisesRegex(ValueError, "valid learning level"):
            validate_product_workflow("learninghub", "course", {
                "course_title": "Course", "course_subject": "Business",
                "course_level": "expert", "course_price_kes": "2500",
                "course_tutor_reference": "TUTOR-1", "course_outline": "Outcomes",
            })
        with self.assertRaisesRegex(ValueError, "positive whole number"):
            validate_product_workflow("learninghub", "lesson", {
                "lesson_course_reference": "COURSE-1", "lesson_title": "Lesson",
                "lesson_sequence": "1.5", "lesson_content_reference": "CONTENT-1",
            })

    def test_tutoring_session_requires_valid_duration_and_learner_reference(self):
        with self.assertRaisesRegex(ValueError, "positive whole number"):
            validate_product_workflow("learninghub", "tutoring_session", {
                "tutoring_course_reference": "COURSE-1", "tutoring_tutor_reference": "TUTOR-1",
                "tutoring_datetime": "2026-12-20T10:00", "tutoring_duration_minutes": "0",
                "tutoring_learner_reference": "LEARNER-1",
            })
        result = validate_product_workflow("learninghub", "tutoring_session", {
            "tutoring_course_reference": "COURSE-1", "tutoring_tutor_reference": "TUTOR-1",
            "tutoring_datetime": "2026-12-20T10:00", "tutoring_duration_minutes": "45",
            "tutoring_learner_reference": "LEARNER-1", "tutoring_guardian_consent": "yes",
        })
        self.assertTrue(result["tutoring_guardian_consent"])


class TradeConnectWorkflowTests(unittest.TestCase):
    def test_sourcing_request_requires_destination_quantity_and_unit(self):
        with self.assertRaisesRegex(ValueError, "Product / service description"):
            validate_product_workflow("tradeconnect", "sourcing_request", {})
        result = validate_product_workflow("tradeconnect", "sourcing_request", {
            "sourcing_product_description": "Packaging materials",
            "sourcing_destination_country": "Kenya", "sourcing_quantity": "1000",
            "sourcing_unit": "pieces", "sourcing_incoterm": "FOB",
        })
        self.assertEqual(result["sourcing_quantity"], "1000")

    def test_sourcing_request_rejects_zero_quantity_and_invalid_incoterm(self):
        base = {
            "sourcing_product_description": "Packaging", "sourcing_destination_country": "Kenya",
            "sourcing_quantity": "0", "sourcing_unit": "pieces",
        }
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            validate_product_workflow("tradeconnect", "sourcing_request", base)
        base["sourcing_quantity"] = "5"
        base["sourcing_incoterm"] = "MADE_UP"
        with self.assertRaisesRegex(ValueError, "valid preferred trade term"):
            validate_product_workflow("tradeconnect", "sourcing_request", base)

    def test_supplier_due_diligence_cannot_be_self_marked_verified(self):
        with self.assertRaisesRegex(ValueError, "valid due diligence status"):
            validate_product_workflow("tradeconnect", "supplier", {
                "supplier_legal_name": "Example Supplier", "supplier_country": "Kenya",
                "supplier_product_categories": "Packaging",
                "supplier_registration_reference": "REG-1",
                "supplier_contact_reference": "CONTACT-1",
                "supplier_due_diligence_status": "verified",
            })
        result = validate_product_workflow("tradeconnect", "supplier", {
            "supplier_legal_name": "Example Supplier", "supplier_country": "Kenya",
            "supplier_product_categories": "Packaging",
            "supplier_registration_reference": "REG-1",
            "supplier_contact_reference": "CONTACT-1",
            "supplier_due_diligence_status": "pending",
        })
        self.assertEqual(result["supplier_due_diligence_status"], "pending")

    def test_buyer_lead_requires_explicit_contact_consent(self):
        data = {
            "buyer_company_name": "Buyer Ltd", "buyer_country": "Kenya",
            "buyer_product_interest": "Packaging", "buyer_destination": "Nairobi",
            "buyer_contact_reference": "CONTACT-1",
        }
        with self.assertRaisesRegex(ValueError, "Consent"):
            validate_product_workflow("tradeconnect", "buyer_lead", data)
        data["buyer_contact_consent"] = "yes"
        self.assertTrue(validate_product_workflow("tradeconnect", "buyer_lead", data)["buyer_contact_consent"])

    def test_learninghub_and_tradeconnect_forms_have_separate_record_groups(self):
        for product in ("learninghub", "tradeconnect"):
            groups = workflow_form_groups(product)
            self.assertEqual(len(groups), 3)
            self.assertTrue(all(group["fields"] for group in groups))


class PropertySolarAcceptanceValidationTests(unittest.TestCase):
    def test_property_budget_and_referral_fee_must_be_positive_when_supplied(self):
        with self.assertRaisesRegex(ValueError, "property budget"):
            validate_product_workflow("propertyconnect", "property_lead", {
                "property_location": "Nakuru", "property_consent": "yes",
                "property_budget_kes": "0",
            })
        with self.assertRaisesRegex(ValueError, "referral fee"):
            validate_product_workflow("propertyconnect", "referral", {
                "referral_partner": "Agency A", "referral_fee_kes": "0",
            })

    def test_property_viewing_rejects_malformed_datetime(self):
        with self.assertRaisesRegex(ValueError, "valid date and time"):
            validate_product_workflow("propertyconnect", "viewing", {
                "viewing_property_reference": "PROP-1",
                "viewing_datetime": "next Tuesday",
                "viewing_contact_reference": "CONTACT-1",
            })

    def test_solar_assessment_and_installation_numeric_values_must_be_positive(self):
        with self.assertRaisesRegex(ValueError, "consumption"):
            validate_product_workflow("solarconnect", "assessment", {
                "assessment_site_reference": "SITE-1",
                "assessment_monthly_kwh": "0",
                "assessment_date": "2026-12-20",
            })
        with self.assertRaisesRegex(ValueError, "system size"):
            validate_product_workflow("solarconnect", "installation", {
                "installation_partner": "Installer A",
                "installation_system_kw": "0",
            })

    def test_solar_quote_amount_and_customer_bill_must_be_positive_when_supplied(self):
        with self.assertRaisesRegex(ValueError, "quotation amount"):
            validate_product_workflow("solarconnect", "quotation", {
                "quote_installer_reference": "INSTALLER-1",
                "quote_reference": "QUOTE-1",
                "quote_amount_kes": "0",
            })
        with self.assertRaisesRegex(ValueError, "electricity bill"):
            validate_product_workflow("solarconnect", "solar_lead", {
                "solar_site_location": "Nakuru",
                "solar_energy_need": "Backup power",
                "solar_consent": "yes",
                "solar_monthly_bill_kes": "0",
            })


class DigitalTechnologyDivisionWorkflowTests(unittest.TestCase):
    def test_all_ten_digital_division_products_have_workspace_record_types(self):
        keys = [
            "vanman-software", "vanman-saas", "vanman-apps", "vanman-web",
            "vanman-digital", "vanman-search", "vanman-media",
            "vanman-advertising", "vanman-commerce", "vanman-market",
        ]
        for key in keys:
            with self.subTest(product=key):
                self.assertIn(key, PRODUCTS)
                groups = workflow_form_groups(key)
                self.assertEqual(len(groups), 3)
                self.assertTrue(all(group["fields"] for group in groups))
                self.assertTrue(all(group["record_type"] in PRODUCTS[key]["types"] for group in groups))

    def test_business_listing_requires_owner_publication_consent(self):
        data = {"search_business_name": "Example Ltd", "search_business_category": "Retail",
                "search_business_location": "Nakuru"}
        with self.assertRaisesRegex(ValueError, "Authorisation"):
            validate_product_workflow("vanman-search", "business_listing", data)
        data["search_listing_consent"] = "yes"
        self.assertTrue(validate_product_workflow("vanman-search", "business_listing", data)["search_listing_consent"])

    def test_media_publication_requires_rights_permission(self):
        data = {"media_publication_title": "Business profile", "media_publication_owner": "OWNER-1"}
        with self.assertRaisesRegex(ValueError, "rights"):
            validate_product_workflow("vanman-media", "publication", data)
        data["media_publication_permission"] = "yes"
        self.assertTrue(validate_product_workflow("vanman-media", "publication", data)["media_publication_permission"])

    def test_advertising_campaign_requires_positive_approved_budget(self):
        data = {"advertising_campaign_objective": "Lead generation",
                "advertising_campaign_channel": "social",
                "advertising_campaign_budget_kes": "0",
                "advertising_campaign_approval": "APPROVAL-1"}
        with self.assertRaisesRegex(ValueError, "budget"):
            validate_product_workflow("vanman-advertising", "campaign", data)
        data["advertising_campaign_budget_kes"] = "5000"
        self.assertEqual(validate_product_workflow("vanman-advertising", "campaign", data)["advertising_campaign_budget_kes"], "5000")

    def test_marketplace_listing_requires_positive_price_and_seller_authority(self):
        data = {"market_listing_title": "Desk", "market_listing_description": "Office desk",
                "market_listing_price_kes": "0", "market_listing_authority": "SELLER-1"}
        with self.assertRaisesRegex(ValueError, "price"):
            validate_product_workflow("vanman-market", "marketplace_listing", data)
        data["market_listing_price_kes"] = "12000"
        self.assertEqual(validate_product_workflow("vanman-market", "marketplace_listing", data)["market_listing_price_kes"], "12000")

    def test_digital_training_attendee_count_must_be_positive_whole_number(self):
        data = {"digital_training_topic": "CRM training",
                "digital_training_datetime": "2026-12-20T10:00",
                "digital_training_attendees": "2.5"}
        with self.assertRaisesRegex(ValueError, "whole number"):
            validate_product_workflow("vanman-digital", "training_session", data)

    def test_domain_and_store_setup_require_authorisation(self):
        with self.assertRaisesRegex(ValueError, "Registrant authorisation"):
            validate_product_workflow("vanman-web", "domain_request", {
                "web_domain_name": "example.co.ke", "web_domain_owner_reference": "OWNER-1",
            })
        with self.assertRaisesRegex(ValueError, "Store terms"):
            validate_product_workflow("vanman-commerce", "store_setup", {
                "commerce_store_name": "Shop", "commerce_store_owner_reference": "OWNER-1",
            })


if __name__ == "__main__":
    unittest.main()
