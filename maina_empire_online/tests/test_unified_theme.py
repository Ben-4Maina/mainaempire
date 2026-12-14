"""Static regression checks for the shared Vanman dark responsive theme."""
from pathlib import Path
import unittest


class UnifiedThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = Path(__file__).parents[1].joinpath("static", "style.css").read_text(encoding="utf-8")

    def test_public_customer_auth_and_workspace_surfaces_use_dark_tokens(self):
        for token in (
            "--bg:#080808!important",
            "--panel:#111111!important",
            "--text:#f7f7f7!important",
            "body{background:#080808!important;color:#f7f7f7!important",
            ".customer-home>section",
            ".authcard",
            ".vw-head,.vw-panel",
        ):
            with self.subTest(token=token):
                self.assertIn(token, self.css)

    def test_forms_and_keyboard_focus_remain_accessible(self):
        self.assertIn(":focus-visible", self.css)
        self.assertIn("outline:2px solid #a5b4fc!important", self.css)
        self.assertIn("background:#090909!important;color:#fff!important", self.css)

    def test_phone_and_tablet_layout_rules_are_present(self):
        self.assertIn("@media(max-width:900px)", self.css)
        self.assertIn("@media(max-width:560px)", self.css)
        self.assertIn("grid-template-columns:minmax(0,1fr)!important", self.css)
        self.assertIn("overflow-x:hidden", self.css)

    def test_reduced_motion_preference_is_respected(self):
        self.assertIn("@media(prefers-reduced-motion:reduce)", self.css)


if __name__ == "__main__":
    unittest.main()
