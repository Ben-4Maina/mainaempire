"""Repository-wide safety gate for tests that create/drop application tables.

Several legacy test fixtures call db.drop_all().  This hook runs before test
collection and refuses to start unless DATABASE_URL points at an unmistakable
test database.  It prevents an accidental local/Render production environment
from being destroyed by a normal pytest invocation.
"""
from sqlalchemy.engine import make_url


def _assert_isolated_test_database(database_uri):
    try:
        url = make_url(database_uri)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "Refusing to run tests: DATABASE_URL is missing or invalid. "
            "Configure a dedicated disposable test database."
        ) from exc

    database_name = (url.database or "").strip().lower()
    backend = url.get_backend_name()
    if backend == "sqlite":
        # SQLite in-memory databases and explicitly named test files are safe.
        safe = database_name in ("", ":memory:") or database_name.endswith(
            ("_test.db", "_testing.db", "test.db", "testing.db")
        )
    else:
        safe = database_name.endswith(("_test", "_testing"))

    if not safe:
        raise RuntimeError(
            "Refusing to run tests: the configured database name must end "
            "with '_test' or '_testing' (or use SQLite :memory:/a *_test.db "
            "file). Tests contain destructive schema reset fixtures. "
            "Never point pytest at the live Vanman database."
        )


def pytest_sessionstart(session):
    # Import the application before fixtures execute so the guard checks the
    # exact SQLAlchemy URI that db.drop_all()/create_all() will use.
    from app import app

    app.config["TESTING"] = True
    _assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"))
