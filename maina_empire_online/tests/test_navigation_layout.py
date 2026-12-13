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
        self.assertIn("left:0;top:76px;bottom:0;width:258px", self.source)
        self.assertIn("aria-label=\"Workspace navigation\"", self.source)

    def test_mobile_navigation_remains_a_left_sidebar(self):
        self.assertIn("@media(max-width:900px){\n.workspace-shell .top", self.source)
        self.assertIn(".workspace-shell .nav{top:68px;width:220px", self.source)
        self.assertNotIn(".workspace-shell .nav{position:relative", self.source)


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
