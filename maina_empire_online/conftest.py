"""Repository-wide guard against running destructive tests on live data.

This directory contains legacy fixtures that call db.drop_all(). Validate the
raw environment database URL before importing app.py, because app startup
creates tables and performs additive schema checks.
"""
import os

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


def _assert_isolated_test_database(database_uri):
    try:
        url = make_url(database_uri)
    except (TypeError, ValueError, ArgumentError) as exc:
        raise RuntimeError(
            "Refusing to run tests: DATABASE_URL is missing or invalid. "
            "Configure a dedicated disposable test database."
        ) from exc

    name = (url.database or "").strip().lower()
    backend = url.get_backend_name()
    if backend == "sqlite":
        safe = name in ("", ":memory:") or name.endswith(
            ("_test.db", "_testing.db", "test.db", "testing.db")
        )
    else:
        safe = name.endswith(("_test", "_testing"))

    if not safe:
        raise RuntimeError(
            "Refusing to run tests: database name must end in '_test' or "
            "'_testing' (or use SQLite :memory:/a *_test.db file). "
            "Never point pytest at the live Vanman database."
        )


def pytest_sessionstart(session):
    # Check the environment before importing app: app import runs db.create_all().
    raw_database_url = os.environ.get("DATABASE_URL", "").strip()
    _assert_isolated_test_database(raw_database_url)

    from app import app

    # Confirm the actual SQLAlchemy URI used by destructive fixtures is also safe.
    _assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"))
