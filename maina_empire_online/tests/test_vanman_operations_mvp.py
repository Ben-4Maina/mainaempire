import unittest

from vanman_v2.operations_mvp import (
    clean_text,
    valid_schedule,
    can_write,
    can_approve,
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

    def test_workspace_write_and_approval_roles(self):
        self.assertTrue(can_write({"role": "member"}))
        self.assertTrue(can_write({"role": "owner"}))
        self.assertFalse(can_write({"role": "viewer"}))
        self.assertTrue(can_approve({"role": "admin"}))
        self.assertTrue(can_approve({"role": "owner"}))
        self.assertFalse(can_approve({"role": "member"}))


if __name__ == "__main__":
    unittest.main()
