"""Regression tests for the approved Vanman one-off service catalogue."""
from types import SimpleNamespace

from automatic_services import SERVICE_CATALOGUE
from automatic_delivery_worker import _build_prompt


def test_catalogue_matches_approved_service_names_prices_and_delivery_modes():
    expected = {
        "Business Profile": (2500, "automatic_draft"),
        "Social Media Content": (3000, "automatic_draft"),
        "Marketing Strategy": (5000, "automatic_draft"),
        "Business Automation Consultation": (7500, "human_consultation"),
        "Proposal / Quotation Writing": (2500, "automatic_draft"),
    }
    actual = {
        item["name"]: (item["price_kes"], item["delivery_mode"])
        for item in SERVICE_CATALOGUE.values()
    }
    assert actual == expected


def test_four_document_services_have_automatic_worker_prompts():
    for name in (
        "Business Profile",
        "Social Media Content",
        "Marketing Strategy",
        "Proposal / Quotation Writing",
    ):
        prompt = _build_prompt(SimpleNamespace(
            service=name,
            description="Business name: Test Ltd. Use only the supplied facts.",
        ))
        assert "TASK:" in prompt
        assert "CUSTOMER REQUIREMENTS" in prompt


def test_consultation_is_not_misrepresented_as_automatic_delivery():
    try:
        _build_prompt(SimpleNamespace(
            service="Business Automation Consultation",
            description="Test consultation request",
        ))
    except ValueError as exc:
        assert "human consultation" in str(exc)
    else:
        raise AssertionError("Consultation must remain human-led")
