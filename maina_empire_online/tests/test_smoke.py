import os
import sys
from pathlib import Path

# The CI workflow runs from maina_empire_online, but pytest may place only
# the tests directory on sys.path. Add the application directory explicitly.
APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-only-secret"
os.environ["COOKIE_SECURE"] = "0"

from app import app, db


def setup_module():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.drop_all()
        db.create_all()


def test_public_homepage_loads():
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"MAINA EMPIRE" in response.data


def test_health_endpoint():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_customer_portal_routes_exist():
    rules = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert {"portal_register", "portal_login", "customer_portal", "customer_payments"} <= rules


def test_business_workflow_routes_exist():
    rules = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert {"invoices", "shipments", "public_track", "ai_plans_public", "ai_usage"} <= rules
