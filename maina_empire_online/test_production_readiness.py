import json

import pytest

from app import app, db, User


@pytest.fixture()
def production_client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as client:
        yield client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_health_endpoint_is_lightweight_and_reports_ok(production_client):
    response = production_client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_readiness_endpoint_confirms_database_connection(production_client):
    response = production_client.get("/readyz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready", "database": "available"}


@pytest.mark.parametrize("path", ["/", "/trust", "/privacy", "/robots.txt", "/sitemap.xml"])
def test_public_production_pages_load(production_client, path):
    response = production_client.get(path)
    assert response.status_code == 200
    assert response.data


def test_baseline_security_headers_are_present(production_client):
    response = production_client.get("/")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert response.headers.get("Permissions-Policy") == "camera=(), microphone=(), geolocation=()"


def test_private_pages_are_not_listed_in_sitemap(production_client):
    response = production_client.get("/sitemap.xml")
    body = response.get_data(as_text=True)
    assert "sitemaps.org/schemas/sitemap/0.9" in body
    for private_path in ("/dashboard", "/portal", "/login", "/admin"):
        assert private_path not in body


def test_robots_disallows_private_workspace_routes(production_client):
    response = production_client.get("/robots.txt")
    body = response.get_data(as_text=True)
    for private_path in ("/dashboard", "/portal", "/login", "/admin"):
        assert "Disallow: " + private_path in body


def test_authenticated_responses_are_not_cacheable(production_client):
    with app.app_context():
        admin = User(username="cache-test-admin", role="admin")
        admin.set_password("CacheTestPassword123!")
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
    with production_client.session_transaction() as session:
        session["_user_id"] = str(admin_id)
        session["_fresh"] = True
    response = production_client.get("/dashboard")
    assert response.status_code == 200
    assert response.headers.get("Cache-Control") == "private, no-store"
    assert response.headers.get("Pragma") == "no-cache"
