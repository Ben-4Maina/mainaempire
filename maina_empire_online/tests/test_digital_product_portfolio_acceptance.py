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


def valid_form(fields):
    values = {}
    for field in fields:
        kind = field["type"]
        if kind == "checkbox":
            values[field["name"]] = "yes"
        elif kind == "select":
            values[field["name"]] = field.get("options", [""])[0]
        elif kind == "number":
            values[field["name"]] = "1"
        elif kind == "date":
            values[field["name"]] = "2027-01-15"
        elif kind == "datetime-local":
            values[field["name"]] = "2027-01-15T10:00"
        else:
            values[field["name"]] = "Valid test value"
    return values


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
                for required in (field for field in fields if field.get("required") and field["type"] != "checkbox"):
                    with self.subTest(product=product_key, record_type=record_type, field=required["name"]):
                        data = valid_form(fields)
                        data[required["name"]] = ""
                        with self.assertRaisesRegex(ValueError, "is required"):
                            validate_product_workflow(product_key, record_type, data)

    def test_required_checkboxes_are_rejected_when_unchecked(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for required in (field for field in fields if field.get("required") and field["type"] == "checkbox"):
                    with self.subTest(product=product_key, record_type=record_type, field=required["name"]):
                        data = valid_form(fields)
                        data[required["name"]] = ""
                        with self.assertRaisesRegex(ValueError, "is required"):
                            validate_product_workflow(product_key, record_type, data)

    def test_all_select_fields_reject_values_outside_the_declared_options(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for field in fields:
                    if field["type"] != "select":
                        continue
                    with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                        data = valid_form(fields)
                        data[field["name"]] = "__not_an_allowed_option__"
                        with self.assertRaisesRegex(ValueError, "Choose a valid"):
                            validate_product_workflow(product_key, record_type, data)

    def test_all_number_fields_reject_non_numeric_values(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for field in fields:
                    if field["type"] != "number":
                        continue
                    with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                        data = valid_form(fields)
                        data[field["name"]] = "not-a-number"
                        with self.assertRaisesRegex(ValueError, "Enter a valid non-negative value"):
                            validate_product_workflow(product_key, record_type, data)

    def test_all_text_fields_enforce_shared_length_limit(self):
        for product_key in DIGITAL_PRODUCTS:
            for record_type, fields in WORKFLOW_FIELDS[product_key].items():
                for field in fields:
                    if field["type"] != "text":
                        continue
                    with self.subTest(product=product_key, record_type=record_type, field=field["name"]):
                        data = valid_form(fields)
                        data[field["name"]] = "x" * 501
                        with self.assertRaisesRegex(ValueError, "500 characters or fewer"):
                            validate_product_workflow(product_key, record_type, data)


if __name__ == "__main__":
    unittest.main()
