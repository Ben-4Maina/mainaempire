"""Basic catalogue contract tests; no production provider or payment calls."""
from automatic_services import SERVICE_CATALOGUE


def test_catalogue_contains_five_named_maina_ai_services():
    assert len(SERVICE_CATALOGUE) == 5
    assert {item["name"] for item in SERVICE_CATALOGUE.values()} == {
        "AI Business Assessment",
        "Social Media Content Package",
        "Business Research Report",
        "Customer Support FAQ Package",
        "Business Automation Plan",
    }


def test_every_catalogue_service_has_required_fields():
    for service in SERVICE_CATALOGUE.values():
        assert service["fields"]
        assert all(len(field) == 4 for field in service["fields"])
        assert any(field[2] for field in service["fields"])
