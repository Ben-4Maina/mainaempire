import pytest
from app import app, db, User, limiter
from business_os import BusinessOSWorkspace, BusinessOSMembership
from business_os_plus import (
    BusinessOSStorefront, BusinessOSBooking, BusinessOSSupportTicket,
    BusinessOSFollowUp, BusinessOSLoyaltyEntry,
)
from test_db_safety import assert_isolated_test_database

@pytest.fixture()
def client():
    limiter._storage.reset()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, RATELIMIT_ENABLED=False)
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


# Additional tests for the extended catalogue and retention workflows.
import pytest
from app import app, db, limiter
from business_os import BusinessOSWorkspace
from business_os_plus import (
    BusinessOSProduct, BusinessOSProductEnquiry, BusinessOSSupportTicket,
    BusinessOSSupportReply, BusinessOSLoyaltyEntry, BusinessOSLoyaltyRedemption,
    BusinessOSBooking,
)
from test_db_safety import assert_isolated_test_database

@pytest.fixture()
def growth_client():
    limiter._storage.reset()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, RATELIMIT_ENABLED=False)
    assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"), app.config.get("TESTING", False))
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as c:
        yield c
    with app.app_context():
        db.session.remove()
        db.drop_all()

def make_owner(c):
    c.post("/business-os/register", data={
        "business_name":"Catalogue Test Ltd", "username":"catalogue-owner",
        "email":"catalogue@example.test", "password":"StrongBusinessOSPassword123!"
    }, follow_redirects=True)
    c.post("/business-os/storefront", data={
        "headline":"Catalogue Test Ltd", "description":"Products",
        "published":"yes"
    }, follow_redirects=True)
    with app.app_context():
        return BusinessOSWorkspace.query.one().slug

def test_catalogue_product_is_public_and_enquiry_is_workspace_scoped(growth_client):
    slug = make_owner(growth_client)
    growth_client.post("/business-os/catalogue", data={
        "name":"Office chair", "sku":"CHAIR-01",
        "description":"Ergonomic chair", "price":"8500"
    }, follow_redirects=True)
    with app.app_context():
        product_id = BusinessOSProduct.query.one().id
    public = growth_client.get("/business-os/p/" + slug)
    assert b"Office chair" in public.data
    response = growth_client.post(f"/business-os/p/{slug}/products/{product_id}/enquire", data={
        "name":"Customer One", "contact":"0700000000", "quantity":"2",
        "message":"Please confirm delivery"
    })
    assert response.status_code == 200
    with app.app_context():
        enquiry = BusinessOSProductEnquiry.query.one()
        assert enquiry.workspace_id == BusinessOSWorkspace.query.one().id
        assert enquiry.quantity == 2

def test_booking_rejects_double_booking_in_same_half_hour(growth_client):
    slug = make_owner(growth_client)
    data = {"name":"First", "service":"Consultation", "requested_at":"2027-01-20T10:00"}
    assert growth_client.post(f"/business-os/p/{slug}/book", data=data).status_code == 200
    second = {"name":"Second", "service":"Consultation", "requested_at":"2027-01-20T10:15"}
    assert growth_client.post(f"/business-os/p/{slug}/book", data=second).status_code == 409
    with app.app_context():
        assert BusinessOSBooking.query.count() == 1

def test_support_reply_is_saved_internally(growth_client):
    slug = make_owner(growth_client)
    growth_client.post(f"/business-os/p/{slug}/support", data={
        "name":"Customer", "subject":"Need help", "message":"Please help"
    })
    response = growth_client.get("/business-os/support")
    assert response.status_code == 200
    with app.app_context():
        ticket_id = BusinessOSSupportTicket.query.one().id
    response = growth_client.post(f"/business-os/support/{ticket_id}/reply", data={
        "message":"We are checking this for you."
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert BusinessOSSupportReply.query.one().message == "We are checking this for you."

def test_loyalty_redemption_requires_balance_and_approval(growth_client):
    make_owner(growth_client)
    growth_client.post("/business-os/loyalty", data={
        "customer_name":"Customer", "customer_key":"customer@example.test",
        "points":"100", "reason":"Purchase"
    }, follow_redirects=True)
    response = growth_client.post("/business-os/loyalty/redemptions", data={
        "customer_name":"Customer", "customer_key":"customer@example.test",
        "points":"40", "reward":"Discount voucher"
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        redemption_id = BusinessOSLoyaltyRedemption.query.one().id
    response = growth_client.post(f"/business-os/loyalty/redemptions/{redemption_id}/review", data={
        "decision":"APPROVE"
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        redemption = BusinessOSLoyaltyRedemption.query.one()
        assert redemption.status == "APPROVED"
        assert sum(row.points_delta for row in BusinessOSLoyaltyEntry.query.all()) == 60

def test_product_from_other_workspace_cannot_be_enquired(growth_client):
    slug = make_owner(growth_client)
    with app.app_context():
        other = BusinessOSWorkspace(name="Other Co", slug="other-co", owner_user_id=BusinessOSWorkspace.query.one().owner_user_id)
        db.session.add(other)
        db.session.flush()
        product = BusinessOSProduct(workspace_id=other.id, name="Private product", price_kes=10)
        db.session.add(product)
        db.session.commit()
        product_id = product.id
    response = growth_client.post(f"/business-os/p/{slug}/products/{product_id}/enquire", data={
        "name":"Intruder", "contact":"0700000000", "quantity":"1"
    })
    assert response.status_code == 404


def test_product_enquiry_status_can_be_updated_by_workspace_owner(growth_client):
    slug = make_owner(growth_client)
    growth_client.post("/business-os/catalogue", data={
        "name":"Notebook", "sku":"NOTE-1", "description":"A5 notebook", "price":"120"
    }, follow_redirects=True)
    with app.app_context():
        product_id = BusinessOSProduct.query.one().id
    growth_client.post(f"/business-os/p/{slug}/products/{product_id}/enquire", data={
        "name":"Buyer", "contact":"buyer@example.test", "quantity":"3"
    })
    with app.app_context():
        enquiry_id = BusinessOSProductEnquiry.query.one().id
    response = growth_client.post(f"/business-os/product-enquiries/{enquiry_id}/status", data={
        "status":"QUOTED"
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert BusinessOSProductEnquiry.query.one().status == "QUOTED"
