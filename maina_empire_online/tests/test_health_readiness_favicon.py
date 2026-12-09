import unittest
from unittest.mock import patch
from vanman_v2.app import app


class HealthReadinessFaviconTests(unittest.TestCase):
    def test_health_and_readiness_are_separate(self):
        with patch("vanman_v2.app.engine", side_effect=RuntimeError("database offline")):
            with app.test_client() as client:
                live = client.get("/healthz")
                ready = client.get("/readyz")
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.get_json()["status"], "ok")
        self.assertEqual(ready.status_code, 503)
        self.assertEqual(ready.get_json()["status"], "not_ready")
        self.assertEqual(ready.get_json()["database"], "unavailable")

    def test_favicon_routes_resolve_to_svg_asset(self):
        with app.test_client() as client:
            legacy = client.get("/favicon.ico", follow_redirects=False)
            asset = client.get("/static/favicon.svg")
        self.assertEqual(legacy.status_code, 302)
        self.assertTrue(legacy.headers["Location"].endswith("/static/favicon.svg"))
        self.assertEqual(asset.status_code, 200)
        self.assertEqual(asset.mimetype, "image/svg+xml")


if __name__ == "__main__":
    unittest.main()
