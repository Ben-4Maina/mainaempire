import unittest

from vanman_v2.app import app


class LaunchReadinessAccessTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)

    def test_launch_readiness_is_not_public(self):
        with app.test_client() as client:
            response = client.get("/app/admin/launch-readiness")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))


if __name__ == "__main__":
    unittest.main()
