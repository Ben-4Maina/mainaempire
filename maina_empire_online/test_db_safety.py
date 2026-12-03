"""Shared guard for test fixtures that destroy and recreate database tables."""
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


def assert_isolated_test_database(database_uri, testing):
    if not testing:
        raise RuntimeError("Refusing destructive tests: Flask TESTING must be enabled.")
    try:
        url = make_url(database_uri)
    except (TypeError, ValueError, ArgumentError) as exc:
        raise RuntimeError("Refusing destructive tests: database URL is invalid.") from exc
    name = (url.database or "").strip().lower()
    sqlite_memory = url.get_backend_name() == "sqlite" and name == ":memory:"
    disposable_name = name.endswith(("_test", "_testing"))
    if not (sqlite_memory or disposable_name):
        raise RuntimeError(
            "Refusing destructive tests: database name must end in '_test' or "
            "'_testing', or use SQLite :memory:. Never run tests against production."
        )
