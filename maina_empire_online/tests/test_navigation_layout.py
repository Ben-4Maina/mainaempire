from pathlib import Path
import unittest


class NavigationLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(__file__).parents[1].joinpath("vanman_v2", "app.py").read_text(encoding="utf-8")

    def test_public_navigation_is_hidden(self):
        self.assertIn(".public-shell .nav{display:none!important}", self.source)
        self.assertIn("{% else %}{% endif %}</nav>", self.source)
        self.assertNotIn("public_plan_comparison') }}\">Plans</a>", self.source)

    def test_authenticated_navigation_is_fixed_to_left_sidebar(self):
        self.assertIn(".workspace-shell .nav{position:fixed", self.source)
        self.assertIn("left:0;top:76px;bottom:0;width:276px", self.source)
        self.assertIn("aria-label=\"Workspace navigation\"", self.source)

    def test_mobile_navigation_uses_a_collapsible_full_width_menu(self):
        self.assertIn(".workspace-shell .nav-toggle-button{display:flex", self.source)
        self.assertIn(".workspace-shell .nav-toggle-input:checked+.nav-toggle-button+.nav-content{display:flex}", self.source)
        self.assertIn(".workspace-shell .wrap{width:auto;max-width:none", self.source)


    def test_public_homepage_has_modern_integrated_platform_layout(self):
        self.assertIn("All your business. Working as one.", self.source)
        self.assertIn("vo-preview", self.source)
        self.assertIn("Everything your business needs to stay in sync.", self.source)
        self.assertIn("Start with your company. Build from there.", self.source)
        self.assertIn("Choose the workspace that fits your business.", self.source)

    def test_public_homepage_preserves_black_and_white_brand(self):
        self.assertIn(".public-shell .wrap{max-width:1240px", self.source)
        self.assertIn(".public-shell .vo{color:#fff!important", self.source)
        self.assertIn(".public-shell .vo-card{background:#080808!important;color:#fff!important", self.source)
        self.assertIn(".public-shell .vo .button{", self.source)

    def test_homepage_does_not_publish_fake_business_metrics(self):
        self.assertIn("Illustrative dashboard layout", self.source)
        self.assertIn("real figures come from your workspace records", self.source)
        self.assertIn("SALES PIPELINE</small><strong>—</strong>", self.source)


    def test_public_homepage_phone_layout_is_single_column_and_overflow_safe(self):
        self.assertIn(".public-shell .wrap{width:calc(100% - 32px)!important", self.source)
        self.assertIn(".public-shell .vo-actions{display:grid;grid-template-columns:1fr", self.source)
        self.assertIn(".public-shell .vo-grid{display:grid;grid-template-columns:minmax(0,1fr)", self.source)
        self.assertIn(".public-shell .vo-steps{display:grid;grid-template-columns:minmax(0,1fr)", self.source)
        self.assertIn(".public-shell .vo-cta{display:flex;flex-direction:column", self.source)
        self.assertIn("@media(max-width:380px)", self.source)


    def test_public_homepage_has_tablet_laptop_and_wide_screen_breakpoints(self):
        self.assertIn("@media(min-width:761px) and (max-width:1199px)", self.source)
        self.assertIn("@media(min-width:1440px)", self.source)
        self.assertIn(".public-shell .vo-grid{grid-template-columns:repeat(2,minmax(0,1fr))", self.source)

    def test_workspace_navigation_is_grouped_and_has_clear_active_states(self):
        self.assertIn('class="nav-group"', self.source)
        self.assertIn("Workspace</div>", self.source)
        self.assertIn("Insights</div>", self.source)
        self.assertIn("Business operations</div>", self.source)
        self.assertIn("Administration</div>", self.source)
        self.assertIn("aria-current=page", self.source)
        self.assertIn("@media(max-width:380px)", self.source)


if __name__ == "__main__":
    unittest.main()

    def test_client_homepage_uses_black_background_and_white_text(self):
        self.assertIn(".public-shell{background:#000!important;color:#fff!important}", self.source)
        self.assertIn(".public-shell .vo-card{background:#000!important;color:#fff!important", self.source)
        self.assertIn("Your business.<br>One place to run it.", self.source)
        self.assertIn("Create your client account", self.source)

    def test_signup_collects_company_name_and_uses_it_for_new_workspace(self):
        self.assertIn('name=company_name required minlength=2 maxlength=100', self.source)
        self.assertIn('company_name=request.form.get("company_name","").strip()', self.source)
        self.assertIn('ensure_workspace(d.get("user") or d, company_name)', self.source)
        self.assertIn('def ensure_workspace(user, workspace_name=None):', self.source)
        self.assertIn('"n":organisation', self.source)
