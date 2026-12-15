from pathlib import Path
import unittest


class NavigationLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(__file__).parents[1].joinpath("vanman_v2", "app.py").read_text(encoding="utf-8")

    def test_public_navigation_is_hidden(self):
        self.assertIn(".public-shell .nav{display:none!important}", self.source)
        self.assertIn("{% else %}{% endif %}</nav>", self.source)

    def test_authenticated_navigation_is_fixed_to_left_sidebar(self):
        self.assertIn(".workspace-shell .nav{position:fixed", self.source)
        self.assertIn("left:0;top:76px;bottom:0;width:258px", self.source)
        self.assertIn('aria-label="Workspace navigation"', self.source)

    def test_mobile_navigation_remains_a_left_sidebar(self):
        self.assertIn("@media(max-width:900px){", self.source)
        self.assertIn(".workspace-shell .nav{top:68px;width:220px", self.source)

    def test_public_homepage_has_new_integrated_platform_layout(self):
        self.assertIn("Run every part of your business.", self.source)
        self.assertIn("vm-preview", self.source)
        self.assertIn("The tools that keep your business moving.", self.source)
        self.assertIn("From sign-up to your workspace in four steps.", self.source)
        self.assertIn("Start with what you need. Expand as you grow.", self.source)

    def test_public_homepage_uses_consistent_blue_business_brand(self):
        self.assertIn(".vm-home", self.source)
        self.assertIn(".vm-card", self.source)
        self.assertIn(".vm-button", self.source)
        self.assertIn("linear-gradient(135deg,#438cf1,#245bc4)", self.source)

    def test_homepage_does_not_publish_fake_business_metrics(self):
        self.assertIn("Illustrative interface", self.source)
        self.assertIn("live figures come from workspace records", self.source)
        self.assertIn("SALES PIPELINE</small><strong>—</strong>", self.source)
        self.assertIn("Recorded opportunities", self.source)

    def test_public_homepage_phone_layout_is_single_column_and_overflow_safe(self):
        self.assertIn("@media(max-width:620px)", self.source)
        self.assertIn(".vm-actions{display:grid;grid-template-columns:1fr}", self.source)
        self.assertIn(".vm-grid,.vm-division-grid,.vm-steps{grid-template-columns:1fr}", self.source)
        self.assertIn(".vm-preview-lower{grid-template-columns:1fr}", self.source)

    def test_public_homepage_has_tablet_and_desktop_breakpoints(self):
        self.assertIn("@media(max-width:900px)", self.source)
        self.assertIn(".vm-grid{grid-template-columns:repeat(2,minmax(0,1fr))}", self.source)
        self.assertIn("grid-template-columns:minmax(0,1.05fr) minmax(340px,.95fr)", self.source)

    def test_workspace_navigation_uses_compact_horizontal_mobile_layout(self):
        self.assertIn(".workspace-shell .nav{position:relative;inset:auto;width:100%", self.source)
        self.assertIn(".workspace-shell .nav-menu[open] .nav-dropdown", self.source)
        self.assertIn(".workspace-shell .wrap{width:auto;max-width:none", self.source)
        self.assertIn("@media(max-width:360px)", self.source)


if __name__ == "__main__":
    unittest.main()
