import pytest

from app import app, db, User, _sync_configured_admin
from test_db_safety import assert_isolated_test_database


def test_configured_maina_is_the_only_admin(monkeypatch):
    monkeypatch.setenv("VANMAN_ADMIN_USERNAME", "Maina")
    monkeypatch.setenv("VANMAN_ADMIN_PASSWORD", "Stronger-Vanman-Admin-2026!")
    monkeypatch.setenv("OWNER_USERNAME", "Maina")
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"), True)

    with app.app_context():
        db.drop_all()
        db.create_all()
        maina = User(username="Maina", role="staff")
        maina.set_password("FormerStaffPassword123!")
        old_admin = User(username="old-admin", role="admin")
        old_admin.set_password("OldStrongPassword123!")
        second_admin = User(username="second-admin", role="admin")
        second_admin.set_password("SecondStrongPassword123!")
        db.session.add_all([maina, old_admin, second_admin])
        db.session.commit()

        assert _sync_configured_admin() is True
        maina = User.query.filter_by(username="Maina").one()
        assert maina.role == "admin"
        assert maina.active is True
        assert maina.check_password("Stronger-Vanman-Admin-2026!")
        assert User.query.filter_by(role="admin").count() == 1
        assert User.query.filter_by(username="old-admin").one().role == "staff"
        assert User.query.filter_by(username="second-admin").one().role == "staff"

    client = app.test_client()
    login = client.post("/login", data={
        "username": "Maina",
        "password": "Stronger-Vanman-Admin-2026!",
    }, follow_redirects=False)
    assert login.status_code == 302
    assert client.get("/owner").status_code == 200

    client.post("/logout")
    old_login = client.post("/login", data={
        "username": "old-admin",
        "password": "OldStrongPassword123!",
    }, follow_redirects=False)
    assert old_login.status_code == 302
    assert client.get("/owner").status_code == 404

    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_configured_admin_password_rejects_weak_numeric_secret(monkeypatch):
    from app import _configured_admin_password

    monkeypatch.setenv("VANMAN_ADMIN_USERNAME", "Maina")
    monkeypatch.setenv("VANMAN_ADMIN_PASSWORD", "123456789012")
    with pytest.raises(RuntimeError, match="at least 16 characters"):
        _configured_admin_password()
