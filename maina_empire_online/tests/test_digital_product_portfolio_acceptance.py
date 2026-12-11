"""Portfolio-wide acceptance checks for Vanman's ten Digital Technology products."""
import unittest

from vanman_v2.product_workflows import (
    WORKFLOW_FIELDS,
    validate_product_workflow,
    workflow_form_groups,
)
from vanman_v2.suite import PRODUCTS


DIGITAL_PRODUCTS = (
    "vanman-software", "vanman-saas", "vanman-apps", "vanman-web",
    "vanman-digital", "vanman-search", "vanman-media",
    "vanman-advertising", "vanman-commerce", "vanman-market",
)


class DigitalProductCatalogueAcceptanceTests(unittest.TestCase):
    def test_each_digital_product_has_matching_catalogue_and_workflow_types(self):
        for product_key in DIGITAL_PRODUCTS:
            with self.subTest(product=product_key):
                self.assertIn(product_key, PRODUCTS)
                self.assertIn(product_key, WORKFLOW_FIELDS)
                self.assertEqual(set(PRODUCTS[product_key]["types"]), set(WORKFLOW_FIELDS[product_key]))
                self.assertEqual(set(PRODUCTS[product_key]["labels"]), set(PRODUCTS[product_key]["types"]))

    def test_every_record_type_has_a_nonempty_unique_field_group(self):
        for product_key in DIGITAL_PRODUCTS:
            with self.subTest(product=product_key):
                groups = workflow_form_groups(product_key)
                self.assertTrue(groups)
                self.assertEqual(
                    {group["record_type"] for group in groups},
                    set(PRODUCTS[product_key]["types"]),
                )
                for group in groups:
                    names = [field["name"] for field in group["fields"]]
                    self.assertTrue(names)
                    self.assertEqual(len(names), len(set(names)))

    def test_required_text_fields_are_rejected_when_missing(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                required = next(
                    (field for field in fields if field.get("required") and field["type"] != "checkbox"),
                    None,
                )
                if required is None:
                    continue
                with self.subTest(product=product_key, record_type=record_type):
                    with self.assertRaisesRegex(ValueError, "is required"):
                        validate_product_workflow(product_key, record_type, {})

    def test_required_checkboxes_are_rejected_when_unchecked(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                required = next(
                    (field for field in fields if field.get("required") and field["type"] == "checkbox"),
                    None,
                )
                if required is None:
                    continue
                with self.subTest(product=product_key, record_type=record_type):
                    with self.assertRaisesRegex(ValueError, "is required"):
                        validate_product_workflow(product_key, record_type, {required["name"]: ""})

    def test_all_select_fields_reject_values_outside_the_declared_options(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for field in fields:
                    if field["type"] != "select":
                        continue
                    with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                        data = {field["name"]: "__not_an_allowed_option__"}
                        with self.assertRaisesRegex(ValueError, "Choose a valid"):
                            validate_product_workflow(product_key, record_type, data)

    def test_all_number_fields_reject_non_numeric_values(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for field in fields:
                    if field["type"] != "number":
                        continue
                    with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                        with self.assertRaisesRegex(ValueError, "Enter a valid non-negative value"):
                            validate_product_workflow(product_key, record_type, {field["name"]: "not-a-number"})

    def test_all_text_fields_enforce_shared_length_limit(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                field = next((item for item in fields if item["type"] == "text"), None)
                if field is None:
                    continue
                with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                    with self.assertRaisesRegex(ValueError, "500 characters or fewer"):
                        validate_product_workflow(product_key, record_type, {field["name"]: "x" * 501})


if __name__ == "__main__":
    unittest.main()
