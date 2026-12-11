"""Tests for the Vanman CRM first commercial workflow slice."""
from vanman_v2.app import app, validate_crm_contact, CRM_CONTACT_STATUSES
from vanman_v2.features import product_gate_for_path


def test_crm_contact_validation_normalizes_and_accepts_valid_data():
    result = validate_crm_contact({
        "name": "  Amina Wanjiku  ",
        "email": " AMINA@example.com ",
        "phone": "0712345678",
        "company": "Example Limited",
        "status": "qualified",
        "notes": "Follow up next Tuesday",
    })
    assert result == {
        "name": "Amina Wanjiku",
        "email": "amina@example.com",
        "phone": "0712345678",
        "company": "Example Limited",
        "status": "qualified",
        "notes": "Follow up next Tuesday",
    }


def test_crm_contact_validation_rejects_invalid_email_and_stage():
    base = {"name": "Valid Name", "email": "not-an-email", "status": "lead"}
    try:
        validate_crm_contact(base)
    except ValueError as exc:
        assert "email" in str(exc).lower()
    else:
        raise AssertionError("Invalid email should be rejected")

    base["email"] = ""
    base["status"] = "administrator"
    try:
        validate_crm_contact(base)
    except ValueError as exc:
        assert "status" in str(exc).lower()
    else:
        raise AssertionError("Invalid stage should be rejected")


def test_crm_contact_statuses_are_explicit():
    assert CRM_CONTACT_STATUSES == ("lead", "qualified", "customer", "inactive")


def test_all_nested_crm_routes_keep_subscription_gate():
    assert product_gate_for_path("/app/crm") == "crm"
    assert product_gate_for_path("/app/crm/deals") == "crm"
    assert product_gate_for_path("/app/crm/contacts/123") == "crm"
    assert product_gate_for_path("/app/crm/contacts/123/notes") == "crm"
    assert product_gate_for_path("/app/crmish") is None


def test_crm_management_routes_are_registered_and_login_protected():
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert "/app/crm" in rules
    assert "/app/crm/deals" in rules
    assert "/app/crm/contacts/<contact_id>" in rules
    assert "/app/crm/deals/<deal_id>/stage" in rules
    with app.test_client() as client:
        response = client.get("/app/crm/contacts/00000000-0000-0000-0000-000000000001")
    assert response.status_code in (302, 401)
