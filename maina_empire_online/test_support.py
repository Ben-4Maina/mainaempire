"""Safety helpers shared by tests that recreate the application schema."""
from sqlalchemy.engine import make_url


def assert_safe_test_database(database_uri, testing):
    """Refuse destructive schema setup unless the target is unmistakably disposable."""
    if not testing:
        raise RuntimeError("Refusing destructive tests: Flask TESTING must be enabled.")
    try:
        parsed = make_url(database_uri)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Refusing destructive tests: database URL is invalid.") from exc
    name = (parsed.database or "").strip().lower()
    if parsed.get_backend_name() == "sqlite" and name == ":memory:":
        return
    if name.endswith(("_test", "_testing")):
        return
    raise RuntimeError(
        "Refusing destructive tests: database name must end in '_test' or "
        "'_testing', or use SQLite :memory:. Never run tests against production."
    )
