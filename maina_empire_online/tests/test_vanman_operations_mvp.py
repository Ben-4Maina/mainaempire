import unittest
from decimal import Decimal

from vanman_v2.operations_mvp import (
    clean_text,
    valid_schedule,
    can_write,
    calculate_job_cost,
    write_audit_event,
    can_write_any,
    can_request_approval,
    can_approve,
    nonnegative_decimal,
    valid_job_transition,
)


class VanmanOperationsMvpTests(unittest.TestCase):
    def test_clean_text_trims_and_enforces_bounds(self):
        self.assertEqual(clean_text("  Team update  ", "subject"), "Team update")
        with self.assertRaises(ValueError):
            clean_text(" ", "subject")
        with self.assertRaises(ValueError):
            clean_text("x" * 181, "subject")

    def test_schedule_requires_iso_date_and_24_hour_time(self):
        self.assertEqual(valid_schedule("2026-12-20", "09:30"), ("2026-12-20", "09:30"))
        for day, time_value in (("20/12/2026", "09:30"), ("2026-12-20", "25:00"), ("", "09:30")):
            with self.subTest(day=day, time=time_value):
                with self.assertRaises(ValueError):
                    valid_schedule(day, time_value)

    def test_field_costs_are_nonnegative_and_numeric(self):
        self.assertEqual(nonnegative_decimal("125.5", "materials cost"), "125.50")
        self.assertEqual(nonnegative_decimal("", "labour hours"), "0.00")
        for value in ("-1", "abc", "NaN"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    nonnegative_decimal(value, "materials cost")

    def test_audit_event_uses_workspace_actor_and_entity_context(self):
        class FakeConnection:
            def __init__(self):
                self.statement = None
                self.params = None
            def execute(self, statement, params):
                self.statement = str(statement)
                self.params = params
        conn = FakeConnection()
        write_audit_event(conn, "workspace-1", "actor-1", "field_service.job.created",
                          "suite_record", "job-1", {"technician": "Alex"})
        self.assertIn("insert into public.v2_audit_events", conn.statement)
        self.assertEqual(conn.params["workspace_id"], "workspace-1")
        self.assertEqual(conn.params["entity_id"], "job-1")
        self.assertIn('"technician": "Alex"', conn.params["metadata"])

    def test_field_job_cost_includes_materials_and_labour(self):
        self.assertEqual(calculate_job_cost("1500.25", "2.5", "800"), Decimal("3500.25"))
        self.assertEqual(calculate_job_cost("0", "0", "0"), Decimal("0.00"))
        with self.assertRaises(ValueError):
            calculate_job_cost("-1", "2", "800")

    def test_field_job_status_moves_forward_only(self):
        self.assertEqual(valid_job_transition("open", "in_progress"), "in_progress")
        self.assertEqual(valid_job_transition("in_progress", "completed"), "completed")
        with self.assertRaises(ValueError):
            valid_job_transition("completed", "open")
        with self.assertRaises(ValueError):
            valid_job_transition("open", "completed")

    def test_workspace_write_and_approval_roles(self):
        self.assertTrue(can_write({"role": "member"}, "tasks.write"))
        self.assertTrue(can_write({"role": "owner"}, "team.message"))
        self.assertFalse(can_write({"role": "viewer"}, "team.message"))
        self.assertFalse(can_write({"role": "accountant"}, "tasks.write"))
        self.assertTrue(can_write_any({"role": "sales"}, ("tasks.write", "sales.write")))
        self.assertFalse(can_write_any({"role": "viewer"}, ("tasks.write", "sales.write")))
        self.assertTrue(can_request_approval({"role": "accountant"}))
        self.assertTrue(can_request_approval({"role": "manager"}))
        self.assertFalse(can_request_approval({"role": "viewer"}))
        self.assertTrue(can_approve({"role": "admin"}))
        self.assertTrue(can_approve({"role": "owner"}))
        self.assertFalse(can_approve({"role": "member"}))


if __name__ == "__main__":
    unittest.main()
