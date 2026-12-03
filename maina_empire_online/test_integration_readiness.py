import json

import pytest
from cryptography.fernet import Fernet

from app import app, db, User
from test_db_safety import assert_isolated_test_database


@pytest.fixture()
def integration_admin(monkeypatch):
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"), app.config.get("TESTING", False))
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin = User(username="integration-admin", role="admin")
        admin.set_password("StrongAdminPassword123!")
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
    with app.test_client() as client:
        with client.session_transaction() as session:
            session["_user_id"] = str(admin_id)
            session["_fresh"] = True
        yield client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def clear_integration_environment(monkeypatch):
    for name in (
        "AI_API_BASE_URL", "AI_API_KEY", "AI_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL",
        "GMAIL_OAUTH_CLIENT_JSON", "GMAIL_TOKEN_ENCRYPTION_KEY",
        "GMAIL_OAUTH_REDIRECT_URI", "VANMAN_PUBLIC_URL", "MPESA_ENV", "MPESA_CONSUMER_KEY",
        "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_integration_status_requires_admin(integration_admin):
    # The fixture client is authenticated; a separate client must not see diagnostics.
    with app.test_client() as anonymous:
        response = anonymous.get("/admin/integrations/status")
    assert response.status_code in (302, 401)


def test_integration_status_reports_missing_configuration_safely(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "never-return-this-secret")
    response = integration_admin.get("/admin/integrations/status")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["database"]["ready"] is True
    assert payload["gemini_ai"]["configured"] is False
    assert payload["gmail"]["configured"] is False
    assert payload["mpesa"]["configured"] is False
    assert b"never-return-this-secret" not in response.data
    assert response.headers["Cache-Control"] == "private, no-store"


def test_integration_status_accepts_valid_provider_configuration(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GMAIL_OAUTH_CLIENT_JSON", json.dumps({
        "web": {"client_id": "client-id", "client_secret": "client-secret"}
    }))
    monkeypatch.setenv("GMAIL_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("GMAIL_OAUTH_REDIRECT_URI", "https://mainaempire.onrender.com/sales-intelligence/gmail/callback")
    monkeypatch.setenv("MPESA_ENV", "sandbox")
    monkeypatch.setenv("MPESA_CONSUMER_KEY", "sandbox-key")
    monkeypatch.setenv("MPESA_CONSUMER_SECRET", "sandbox-secret")
    monkeypatch.setenv("MPESA_SHORTCODE", "174379")
    monkeypatch.setenv("MPESA_PASSKEY", "sandbox-passkey")

    payload = integration_admin.get("/admin/integrations/status").get_json()
    assert payload["gemini_ai"]["configured"] is True
    assert payload["gemini_ai"]["provider"] == "Google Gemini"
    assert payload["gmail"]["configured"] is True
    assert payload["mpesa"]["configured"] is True
    assert payload["mpesa"]["environment"] == "sandbox"
    assert payload["configuration_complete"] is True



def test_integration_status_does_not_treat_legacy_ai_key_as_worker_ready(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("AI_API_KEY", "legacy-key-not-used-by-worker")
    monkeypatch.setenv("AI_MODEL", "gemini-2.5-flash")

    payload = integration_admin.get("/admin/integrations/status").get_json()

    assert payload["gemini_ai"]["configured"] is False
    assert payload["gemini_ai"]["model_configured"] is True

    monkeypatch.setenv("GEMINI_API_KEY", "native-gemini-key")
    payload = integration_admin.get("/admin/integrations/status").get_json()
    assert payload["gemini_ai"]["configured"] is True


def test_integration_status_rejects_missing_gemini_model_and_invalid_fernet_key(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    # A model is required; a key alone must not report the worker as ready.
    monkeypatch.setenv("GMAIL_OAUTH_CLIENT_JSON", json.dumps({
        "web": {"client_id": "client-id", "client_secret": "client-secret"}
    }))
    monkeypatch.setenv("GMAIL_TOKEN_ENCRYPTION_KEY", "not-a-fernet-key")
    monkeypatch.setenv("GMAIL_OAUTH_REDIRECT_URI", "https://mainaempire.onrender.com/sales-intelligence/gmail/callback")

    payload = integration_admin.get("/admin/integrations/status").get_json()
    assert payload["gemini_ai"]["configured"] is False
    assert payload["gmail"]["configured"] is False
    assert payload["gmail"]["token_encryption_key_valid"] is False


def test_integration_status_reports_production_mpesa_mode_without_secrets(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "production-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GMAIL_OAUTH_CLIENT_JSON", json.dumps({
        "web": {"client_id": "client-id", "client_secret": "do-not-return-this-secret"}
    }))
    monkeypatch.setenv("GMAIL_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("GMAIL_OAUTH_REDIRECT_URI", "https://mainaempire.onrender.com/sales-intelligence/gmail/callback")
    monkeypatch.setenv("MPESA_ENV", "production")
    monkeypatch.setenv("MPESA_CONSUMER_KEY", "production-consumer-key")
    monkeypatch.setenv("MPESA_CONSUMER_SECRET", "production-consumer-secret")
    monkeypatch.setenv("MPESA_SHORTCODE", "123456")
    monkeypatch.setenv("MPESA_PASSKEY", "production-passkey")

    response = integration_admin.get("/admin/integrations/status")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["mpesa"]["configured"] is True
    assert payload["mpesa"]["environment"] == "production"
    assert b"production-consumer-secret" not in response.data
    assert b"do-not-return-this-secret" not in response.data


def test_integration_status_rejects_noncanonical_gmail_redirect(integration_admin, monkeypatch):
    clear_integration_environment(monkeypatch)
    monkeypatch.setenv("GMAIL_OAUTH_CLIENT_JSON", json.dumps({
        "web": {"client_id": "client-id", "client_secret": "client-secret"}
    }))
    monkeypatch.setenv("GMAIL_TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv(
        "GMAIL_OAUTH_REDIRECT_URI",
        "https://mainaempire.onrender.com/sales-intelligence/gmail/callback/",
    )

    payload = integration_admin.get("/admin/integrations/status").get_json()

    assert payload["gmail"]["https_redirect_configured"] is False
    assert payload["gmail"]["configured"] is False


def test_public_health_and_database_readiness_endpoints(integration_admin):
    health = integration_admin.get("/healthz")
    readiness = integration_admin.get("/readyz")

    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"
    assert readiness.status_code == 200
    assert readiness.get_json() == {"status": "ready", "database": "available"}
