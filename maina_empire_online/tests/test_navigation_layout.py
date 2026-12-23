from pathlib import Path
import unittest


class NavigationLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(__file__).parents[1].joinpath("vanman_v2", "app.py").read_text(encoding="utf-8")

    def test_public_navigation_is_hidden(self):
        self.assertIn(".public-shell .nav{display:none!important}", self.source)
        self.assertIn("{% else %}{% endif %}</nav>", self.source)

    def test_authenticated_navigation_uses_horizontal_desktop_layout(self):
        self.assertIn('aria-label="Workspace navigation"', self.source)
        sidebar_rule = self.source.index(".workspace-shell .nav{position:fixed")
        desktop_rule = self.source.index(
            "/* Desktop workspace navigation follows the Vanman One horizontal navigation spec. */",
            sidebar_rule,
        )
        desktop_css = self.source[desktop_rule:self.source.index("</style>", desktop_rule)]
        self.assertIn("@media(min-width:761px)", desktop_css)
        self.assertIn("position:static", desktop_css)
        self.assertIn("flex-direction:row", desktop_css)
        self.assertIn(".workspace-shell .wrap{", desktop_css)
        self.assertGreater(desktop_rule, sidebar_rule)

    def test_mobile_navigation_remains_horizontal_and_scrollable(self):
        self.assertIn("@media(max-width:900px){", self.source)
        self.assertIn(".workspace-shell .nav{position:relative;inset:auto;width:100%", self.source)
        self.assertIn("overflow-x:auto", self.source)

    def test_public_homepage_has_the_vanman_one_reference_layout(self):
        for marker in (
            "Run your entire business",
            "one-demo",
            "Everything your growing business keeps in separate tools.",
            "Set up your business workspace in four steps.",
            "One price per month. No per-tool fees.",
        ):
            self.assertIn(marker, self.source)

    def test_public_homepage_uses_dark_charcoal_and_emerald_brand(self):
        for marker in (
            ".one-landing",
            ".one-module",
            ".one-button",
            "--one-bg:#080a09",
            "--one-em:#10b981",
            "--one-em2:#34d399",
        ):
            self.assertIn(marker, self.source)

    def test_homepage_does_not_publish_fake_business_metrics(self):
        for marker in (
            "Illustrative interface",
            "live figures come from workspace records",
            "Recorded opportunities",
            "this preview does not process a payment",
        ):
            self.assertIn(marker, self.source)
        self.assertNotIn("KSh 212,400", self.source)
        self.assertNotIn("Payment matched.", self.source)

    def test_public_homepage_phone_layout_is_single_column_and_overflow_safe(self):
        self.assertIn("@media(max-width:640px)", self.source)
        self.assertIn(".one-actions{display:grid;grid-template-columns:1fr}", self.source)
        self.assertIn(".one-steps,.one-plans{grid-template-columns:1fr}", self.source)
        self.assertIn(".one-modules{grid-template-columns:1fr}", self.source)
        self.assertIn(".public-shell{overflow-x:hidden", self.source)

    def test_public_homepage_has_tablet_and_desktop_breakpoints(self):
        self.assertIn("@media(max-width:960px)", self.source)
        self.assertIn(".one-plans{grid-template-columns:repeat(2,minmax(0,1fr))}", self.source)
        self.assertIn("grid-template-columns:1.05fr .95fr", self.source)

    def test_workspace_navigation_uses_compact_horizontal_mobile_layout(self):
        self.assertIn(".workspace-shell .nav{position:relative;inset:auto;width:100%", self.source)
        self.assertIn(".workspace-shell .nav-menu[open] .nav-dropdown", self.source)
        self.assertIn(".workspace-shell .wrap{width:auto;max-width:none", self.source)
        self.assertIn("@media(max-width:360px)", self.source)


if __name__ == "__main__":
    unittest.main()
