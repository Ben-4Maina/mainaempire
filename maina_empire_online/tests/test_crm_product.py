"""Tests for the Vanman CRM first commercial workflow slice."""
import unittest

from vanman_v2.app import app, validate_crm_contact, CRM_CONTACT_STATUSES, workspace_can_write, crm_email_exists
from vanman_v2.features import product_gate_for_path


class VanmanCRMProductTests(unittest.TestCase):
    def test_duplicate_email_check_is_workspace_scoped_and_supports_edit_exclusion(self):
        class FakeResult:
            def first(self):
                return {"exists": 1}
        class FakeConnection:
            def __init__(self):
                self.calls = []
            def execute(self, statement, params):
                self.calls.append((str(statement), params))
                return FakeResult() if "select 1 from public.v2_crm_contacts" in str(statement) else FakeResult()
        conn = FakeConnection()
        self.assertTrue(crm_email_exists(conn, "workspace-1", " USER@example.com "))
        self.assertEqual(conn.calls[-1][1]["email"], "user@example.com")
        self.assertIsNone(conn.calls[-1][1]["exclude_id"])
        self.assertTrue(crm_email_exists(conn, "workspace-1", "user@example.com", exclude_id="contact-1"))
        self.assertEqual(conn.calls[-1][1]["exclude_id"], "contact-1")
        self.assertFalse(crm_email_exists(conn, "workspace-1", ""))

    def test_contact_validation_normalizes_valid_data(self):
        result = validate_crm_contact({
            "name": "  Amina Wanjiku  ",
            "email": " AMINA@example.com ",
            "phone": "0712345678",
            "company": "Example Limited",
            "status": "qualified",
            "notes": "Follow up next Tuesday",
        })
        self.assertEqual(result, {
            "name": "Amina Wanjiku",
            "email": "amina@example.com",
            "phone": "0712345678",
            "company": "Example Limited",
            "status": "qualified",
            "notes": "Follow up next Tuesday",
        })

    def test_contact_validation_rejects_invalid_email_and_stage(self):
        with self.assertRaisesRegex(ValueError, "email"):
            validate_crm_contact({
                "name": "Valid Name",
                "email": "not-an-email",
                "status": "lead",
            })
        with self.assertRaisesRegex(ValueError, "status"):
            validate_crm_contact({
                "name": "Valid Name",
                "email": "",
                "status": "administrator",
            })

    def test_contact_validation_rejects_oversized_fields(self):
        with self.assertRaisesRegex(ValueError, "lengths"):
            validate_crm_contact({
                "name": "Valid Name",
                "notes": "x" * 3001,
                "status": "lead",
            })

    def test_workspace_write_permissions_exclude_viewers(self):
        self.assertTrue(workspace_can_write({"role": "owner"}))
        self.assertTrue(workspace_can_write({"role": "admin"}))
        self.assertTrue(workspace_can_write({"role": "member"}))
        self.assertFalse(workspace_can_write({"role": "viewer"}))
        self.assertFalse(workspace_can_write(None))

    def test_contact_statuses_are_explicit(self):
        self.assertEqual(
            CRM_CONTACT_STATUSES,
            ("lead", "qualified", "customer", "inactive"),
        )


    def test_next_step_validation_requires_title_due_date_and_bounds(self):
        from vanman_v2.app import validate_crm_next_step
        self.assertEqual(
            validate_crm_next_step({
                "next_step_title": "Send proposal",
                "next_step_due_at": "2026-12-14T10:00",
                "next_step_note": "Confirm scope",
            }),
            {"title": "Send proposal", "due_at": "2026-12-14T10:00", "note": "Confirm scope"},
        )
        with self.assertRaisesRegex(ValueError, "title"):
            validate_crm_next_step({"next_step_title": "x", "next_step_due_at": "2026-12-14T10:00"})
        with self.assertRaisesRegex(ValueError, "due date"):
            validate_crm_next_step({"next_step_title": "Valid next step"})


    def test_open_deal_next_step_is_required_and_closed_stages_can_skip_it(self):
        from vanman_v2.app import validate_crm_next_step
        with self.assertRaisesRegex(ValueError, "title"):
            validate_crm_next_step({"next_step_title": "", "next_step_due_at": "2026-12-14T10:00"})
        with self.assertRaisesRegex(ValueError, "due date"):
            validate_crm_next_step({"next_step_title": "Call buyer"})
        self.assertEqual(
            validate_crm_next_step({
                "next_step_title": "Confirm budget",
                "next_step_due_at": "2026-12-14T12:00",
            })["title"],
            "Confirm budget",
        )

    def test_deal_detail_and_public_room_routes_are_registered(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/app/crm/deals/<deal_id>", rules)
        self.assertIn("/deal-room/<token>", rules)
        with app.test_client() as client:
            response = client.get("/deal-room/not-a-valid-token")
        self.assertEqual(response.status_code, 404)

    def test_all_nested_crm_routes_keep_subscription_gate(self):
        self.assertEqual(product_gate_for_path("/app/crm"), "crm")
        self.assertEqual(product_gate_for_path("/app/crm/deals"), "crm")
        self.assertEqual(product_gate_for_path("/app/crm/contacts/123"), "crm")
        self.assertEqual(product_gate_for_path("/app/crm/contacts/123/notes"), "crm")
        self.assertEqual(product_gate_for_path("/app/crm/contacts/123/tasks"), "crm")
        self.assertEqual(product_gate_for_path("/app/crm/contacts/123/appointments"), "crm")
        self.assertIsNone(product_gate_for_path("/app/crmish"))

    def test_crm_management_routes_are_registered_and_login_protected(self):
        rules = {rule.rule for rule in app.url_map.iter_rules()}
        self.assertIn("/app/crm", rules)
        self.assertIn("/app/crm/deals", rules)
        self.assertIn("/app/crm/contacts/<contact_id>", rules)
        self.assertIn("/app/crm/contacts/<contact_id>/tasks", rules)
        self.assertIn("/app/crm/contacts/<contact_id>/appointments", rules)
        self.assertIn("/app/crm/deals/<deal_id>/stage", rules)
        with app.test_client() as client:
            response = client.get(
                "/app/crm/contacts/00000000-0000-0000-0000-000000000001"
            )
        self.assertIn(response.status_code, (302, 401))
        with app.test_client() as client:
            task_response = client.post("/app/crm/contacts/00000000-0000-0000-0000-000000000001/tasks")
            appointment_response = client.post("/app/crm/contacts/00000000-0000-0000-0000-000000000001/appointments")
        self.assertIn(task_response.status_code, (302, 400, 401))
        self.assertIn(appointment_response.status_code, (302, 400, 401))


if __name__ == "__main__":
    unittest.main()
