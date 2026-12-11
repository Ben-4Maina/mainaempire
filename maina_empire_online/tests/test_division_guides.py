"""Regression tests ensuring retired division portals and guides stay removed."""
from pathlib import Path
import unittest
from unittest.mock import patch

from vanman_v2.app import app

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "vanman_v2" / "static" / "guides"

class RetiredDivisionTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
        self.user_patch = patch("vanman_v2.app.current_user", return_value=None)
        self.user_patch.start()
        self.addCleanup(self.user_patch.stop)
        self.client = app.test_client()

    def test_legacy_division_routes_are_not_available(self):
        for path in ("/divisions", "/divisions/maina-ai", "/divisions/vanguard-logistics",
                     "/divisions/marketing", "/divisions/cybershield-ai",
                     "/divisions/subsidiary-portfolio"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_legacy_division_guide_directory_is_removed(self):
        self.assertFalse(GUIDES.exists())

if __name__ == "__main__":
    unittest.main()
