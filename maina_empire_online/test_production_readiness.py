import json
import xml.etree.ElementTree as ET

import pytest
from sqlalchemy.engine import make_url

from app import app, db, User


def _assert_safe_test_database(database_uri, testing):
    """Refuse destructive schema setup unless this is unmistakably a test DB."""
    if not testing:
        raise RuntimeError("Refusing destructive tests: Flask TESTING must be enabled.")

    try:
        database_url = make_url(database_uri)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Refusing destructive tests: database URL is invalid.") from exc

    database_name = (database_url.database or "").strip().lower()
    is_sqlite_memory = database_url.get_backend_name() == "sqlite" and database_name == ":memory:"
    has_test_name = database_name.endswith(("_test", "_testing"))
    if not (is_sqlite_memory or has_test_name):
        raise RuntimeError(
            "Refusing destructive tests: database name must end in '_test' or "
            "'_testing', or use SQLite :memory:. Never run this test suite "
            "against production."
        )


@pytest.fixture()
def production_client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    # This suite drops and recreates tables. Validate the target before either
    # operation so a mistakenly configured production DATABASE_URL is rejected.
    _assert_safe_test_database(
        app.config.get("SQLALCHEMY_DATABASE_URI"),
        app.config.get("TESTING", False),
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
    try:
        with app.test_client() as client:
            yield client
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()


def test_destructive_test_guard_rejects_production_database():
    with pytest.raises(RuntimeError, match="database name must end"):
        _assert_safe_test_database("postgresql://user:pass@host/vanman", True)


def test_destructive_test_guard_rejects_when_testing_is_disabled():
    with pytest.raises(RuntimeError, match="TESTING must be enabled"):
        _assert_safe_test_database("postgresql://user:pass@host/vanman_test", False)


@pytest.mark.parametrize(
    "database_uri",
    [
        "postgresql://user:pass@host/vanman_test",
        "postgresql://user:pass@host/vanman_testing",
        "sqlite:///:memory:",
    ],
)
def test_destructive_test_guard_accepts_isolated_test_database(database_uri):
    _assert_safe_test_database(database_uri, True)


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


def test_static_assets_are_served_with_content(production_client):
    css = production_client.get("/static/style.css")
    assert css.status_code == 200
    assert css.mimetype == "text/css"
    assert css.data.strip()
    assert b":root" in css.data
    assert b"body" in css.data

    favicon = production_client.get("/static/favicon.svg")
    assert favicon.status_code == 200
    assert favicon.mimetype == "image/svg+xml"
    root = ET.fromstring(favicon.data)
    assert root.tag.rsplit("}", 1)[-1] == "svg"


def test_public_homepage_references_the_svg_favicon(production_client):
    response = production_client.get("/")
    assert response.status_code == 200
    assert b'href="/static/favicon.svg"' in response.data
    assert b'href="/static/style.css"' in response.data
