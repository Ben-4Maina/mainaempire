"""Basic catalogue contract tests; no production provider or payment calls.

Import the legacy Flask application first: it defines the models and helpers
that automatic_services imports, then registers that blueprint at startup.
"""
from app import app as _application  # noqa: F401
from automatic_services import SERVICE_CATALOGUE


def test_catalogue_contains_five_named_introductory_services():
    assert len(SERVICE_CATALOGUE) == 5
    assert {item["name"] for item in SERVICE_CATALOGUE.values()} == {
        "Business Profile",
        "Social Media Content",
        "Marketing Strategy",
        "Business Automation Consultation",
        "Proposal / Quotation Writing",
    }


def test_every_catalogue_service_has_required_fields():
    for service in SERVICE_CATALOGUE.values():
        assert service["fields"]
        assert all(len(field) == 4 for field in service["fields"])
        assert any(field[2] for field in service["fields"])
