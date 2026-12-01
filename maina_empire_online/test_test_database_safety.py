import pytest

from conftest import _assert_isolated_test_database


@pytest.mark.parametrize(
    "uri",
    [
        "postgresql+psycopg://user:password@localhost/vanman_test",
        "postgresql://user:password@localhost/vanman_testing",
        "sqlite:///:memory:",
        "sqlite:///vanman_test.db",
        "sqlite:///vanman_testing.db",
    ],
)
def test_isolated_test_database_names_are_accepted(uri):
    _assert_isolated_test_database(uri)


@pytest.mark.parametrize(
    "uri",
    [
        "postgresql://user:password@localhost/vanman",
        "postgresql://user:password@localhost/production",
        "sqlite:///empire_ledger.db",
        "sqlite:///vanman.db",
    ],
)
def test_production_or_ambiguous_database_names_are_rejected(uri):
    with pytest.raises(RuntimeError, match="Refusing to run tests"):
        _assert_isolated_test_database(uri)


def test_missing_database_url_is_rejected():
    with pytest.raises(RuntimeError, match="missing or invalid"):
        _assert_isolated_test_database("")
