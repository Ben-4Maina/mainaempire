import pytest
from app import app, db, User
from business_os import BusinessOSWorkspace, BusinessOSMembership
from business_os_plus import (
    BusinessOSStorefront, BusinessOSBooking, BusinessOSSupportTicket,
    BusinessOSFollowUp, BusinessOSLoyaltyEntry,
)
from test_db_safety import assert_isolated_test_database

@pytest.fixture()
def client():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"), app.config.get("TESTING", False))
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as c:
        yield c
    with app.app_context():
        db.session.remove()
        db.drop_all()

def register(client):
    return client.post("/business-os/register", data={
        "business_name":"Growth Test Co", "username":"growth-owner",
        "email":"owner@example.test", "password":"StrongBusinessOSPassword123!"
    }, follow_redirects=True)

def publish_store(client):
    register(client)
    return client.post("/business-os/storefront", data={
        "headline":"Growth Test Co", "description":"Local service business",
        "phone":"0700000000", "email":"public@example.test",
        "published":"yes"
    }, follow_redirects=True)

def test_storefront_requires_owner_and_can_be_published(client):
    response = client.get("/business-os/storefront")
    assert response.status_code == 302
    publish_store(client)
    with app.app_context():
        store = BusinessOSStorefront.query.one()
        workspace = BusinessOSWorkspace.query.one()
        assert store.published is True
        slug = workspace.slug
    public = client.get("/business-os/p/" + slug)
    assert public.status_code == 200
    assert b"Growth Test Co" in public.data

def test_public_booking_is_saved_to_correct_workspace(client):
    publish_store(client)
    with app.app_context():
        slug = BusinessOSWorkspace.query.one().slug
    response = client.post("/business-os/p/" + slug + "/book", data={
        "name":"Jane Customer", "email":"jane@example.test",
        "service":"Consultation", "requested_at":"2027-01-20T10:00",
        "notes":"Please call"
    })
    assert response.status_code == 200
    with app.app_context():
        booking = BusinessOSBooking.query.one()
        assert booking.customer_name == "Jane Customer"
        assert booking.workspace_id == BusinessOSWorkspace.query.one().id
        assert booking.status == "REQUESTED"

def test_public_support_creates_private_workspace_ticket(client):
    publish_store(client)
    with app.app_context():
        slug = BusinessOSWorkspace.query.one().slug
    response = client.post("/business-os/p/" + slug + "/support", data={
        "name":"Jane", "email":"jane@example.test",
        "subject":"Order question", "message":"Where is my order?"
    })
    assert response.status_code == 200
    with app.app_context():
        ticket = BusinessOSSupportTicket.query.one()
        assert ticket.subject == "Order question"
        assert ticket.status == "OPEN"

def test_followup_and_loyalty_are_tenant_scoped(client):
    publish_store(client)
    response = client.post("/business-os/follow-ups", data={
        "customer_name":"Jane", "contact":"jane@example.test",
        "note":"Call about renewal", "due_at":"2027-01-20T10:00"
    }, follow_redirects=True)
    assert response.status_code == 200
    response = client.post("/business-os/loyalty", data={
        "customer_name":"Jane", "customer_key":"jane@example.test",
        "points":"10", "reason":"First purchase"
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert BusinessOSFollowUp.query.count() == 1
        assert BusinessOSLoyaltyEntry.query.one().points_delta == 10

def test_unpublished_storefront_is_not_public(client):
    register(client)
    with app.app_context():
        slug = BusinessOSWorkspace.query.one().slug
        db.session.add(BusinessOSStorefront(workspace_id=BusinessOSWorkspace.query.one().id, published=False))
        db.session.commit()
    assert client.get("/business-os/p/" + slug).status_code == 404

def test_plan_prices_are_updated_to_requested_amounts(client):
    register(client)
    response = client.get("/business-os/billing")
    assert b"KSh 1,000/month" in response.data
    assert b"KSh 2,500/month" in response.data
    assert b"KSh 5,000/month" in response.data
