import pytest
from app import app, db
from business_os import BusinessOSWorkspace
from business_os_plus import (
    BusinessOSProduct, BusinessOSProductEnquiry, BusinessOSSupportTicket,
    BusinessOSSupportReply, BusinessOSLoyaltyEntry, BusinessOSLoyaltyRedemption,
    BusinessOSBooking,
)
from test_db_safety import assert_isolated_test_database

@pytest.fixture()
def growth_client():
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
