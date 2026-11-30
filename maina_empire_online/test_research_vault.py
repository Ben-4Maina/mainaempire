import uuid
import pytest
from sqlalchemy import select, inspect

import app as app_module
from app import app, db, User, research_records, initialise_research_store


@pytest.fixture()
def research_admin_client(tmp_path, monkeypatch):
    research_path = tmp_path / "research.sqlite"
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    monkeypatch.setitem(app.config, "VANMAN_RESEARCH_DATABASE_URL", "sqlite:///" + str(research_path))
    assert initialise_research_store() is True
    username = "research-admin-" + uuid.uuid4().hex[:8]
    with app.app_context():
        # Other tests may drop the isolated CI schema during teardown; recreate
        # the primary test tables before creating the temporary admin account.
        # CI supplies a dedicated disposable database for this test suite.
        db.create_all()
        admin = User(username=username, role="admin")
        admin.set_password("TestAdminPassword123!")
        db.session.add(admin)
        db.session.commit()
    client = app.test_client()
    response = client.post("/login", data={"username": username, "password": "TestAdminPassword123!"})
    assert response.status_code == 302
    yield client
    # The login and audit trail intentionally reference this temporary user.
    # CI uses a disposable test database, so leave the row for the suite teardown
    # rather than violating the audit_log foreign-key constraint.
    if app_module._research_engine is not None:
        app_module._research_engine.dispose()
        app_module._research_engine = None
        app_module._research_engine_url = None


def test_research_vault_saves_records_to_separate_database(research_admin_client):
    response = research_admin_client.post("/research", data={
        "record_type": "AI_RESEARCH",
        "division": "Maina-AI",
        "title": "Gemini market research",
        "content": "Research findings and checked assumptions.",
        "source": "https://example.com/report",
        "tags": "Gemini, market research",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Research record saved" in response.data
    engine = app_module._get_research_engine()
    with engine.connect() as connection:
        rows = connection.execute(select(research_records)).fetchall()
    assert len(rows) == 1
    assert rows[0]._mapping["title"] == "Gemini market research"
    assert rows[0]._mapping["division"] == "Maina-AI"
    with app.app_context():
        assert "vanman_research_records" not in inspect(db.engine).get_table_names()


def test_research_vault_is_admin_only(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "VANMAN_RESEARCH_DATABASE_URL", "")
    client = app.test_client()
    response = client.get("/research", follow_redirects=False)
    assert response.status_code == 302


def test_research_vault_does_not_fall_back_when_not_configured(monkeypatch):
    monkeypatch.setitem(app.config, "VANMAN_RESEARCH_DATABASE_URL", "")
    assert app_module._get_research_engine() is None


def test_research_record_type_and_division_are_validated(research_admin_client):
    response = research_admin_client.post("/research", data={
        "record_type": "CUSTOM_SECRET_TYPE",
        "division": "Unknown division",
        "title": "Invalid record",
        "content": "This should not be saved.",
    }, follow_redirects=True)
    assert response.status_code == 200
    engine = app_module._get_research_engine()
    with engine.connect() as connection:
        rows = connection.execute(select(research_records)).fetchall()
    assert rows == []
