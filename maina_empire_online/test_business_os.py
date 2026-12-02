import pytest

from app import app, db, User, limiter
from business_os import BusinessOSWorkspace, BusinessOSMembership, BusinessOSRecord
from test_db_safety import assert_isolated_test_database


@pytest.fixture()
def client():
    limiter._storage.reset()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, RATELIMIT_ENABLED=False)
    assert_isolated_test_database(
        app.config.get("SQLALCHEMY_DATABASE_URI"),
        app.config.get("TESTING", False),
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def register_workspace(client, username="owner-one", business_name="Alpha Services"):
    return client.post("/business-os/register", data={
        "business_name": business_name,
        "username": username,
        "email": username + "@example.test",
        "industry": "Professional services",
        "password": "StrongBusinessOSPassword123!",
    }, follow_redirects=True)


def test_business_owner_can_register_and_open_workspace(client):
    response = register_workspace(client)
    assert response.status_code == 200
    assert b"Alpha Services" in response.data
    with app.app_context():
        user = User.query.filter_by(username="owner-one").one()
        workspace = BusinessOSWorkspace.query.filter_by(owner_user_id=user.id).one()
        membership = BusinessOSMembership.query.filter_by(user_id=user.id, workspace_id=workspace.id).one()
        assert user.role == "business_owner"
        assert membership.role == "owner"
        assert workspace.plan == "starter"
        assert workspace.subscription_status == "TRIAL"


def test_workspace_registration_rejects_duplicate_username(client):
    register_workspace(client)
    response = client.post("/business-os/register", data={
        "business_name": "Second Company",
        "username": "owner-one",
        "email": "second@example.test",
        "password": "StrongBusinessOSPassword123!",
    }, follow_redirects=True)
    assert b"already registered" in response.data
    with app.app_context():
        assert BusinessOSWorkspace.query.count() == 1


def test_business_owner_can_create_records_in_all_modules(client):
    register_workspace(client)
    for module in ("crm", "finance", "orders", "inventory", "workforce", "automation", "communications"):
        response = client.post(f"/business-os/{module}", data={
            "title": "Test " + module,
            "status": "OPEN",
            "amount": "125.50",
            "quantity": "3",
            "details": "Test workspace record",
        }, follow_redirects=True)
        assert response.status_code == 200
        assert ("Test " + module).encode() in response.data
    with app.app_context():
        assert BusinessOSRecord.query.count() == 7
        automation = BusinessOSRecord.query.filter_by(module="automation").one()
        assert automation.status == "DISABLED"


def test_tenant_records_are_isolated_between_workspaces(client):
    register_workspace(client)
    with app.app_context():
        first = BusinessOSWorkspace.query.filter_by(name="Alpha Services").one()
        first_id = first.id
        other_user = User(username="owner-two", role="business_owner")
        other_user.set_password("AnotherStrongBusinessOSPassword123!")
        db.session.add(other_user)
        db.session.flush()
        second = BusinessOSWorkspace(
            name="Beta Trading", slug="beta-trading", owner_user_id=other_user.id,
            plan="starter", subscription_status="TRIAL",
        )
        db.session.add(second)
        db.session.flush()
        db.session.add(BusinessOSMembership(
            workspace_id=second.id, user_id=other_user.id, role="owner",
        ))
        db.session.add(BusinessOSRecord(
            workspace_id=second.id, module="crm", title="PRIVATE BETA CUSTOMER",
            status="OPEN", details="Must not leak", created_by=other_user.id,
        ))
        db.session.add(BusinessOSRecord(
            workspace_id=first_id, module="crm", title="ALPHA CUSTOMER",
            status="OPEN", details="Own record", created_by=User.query.filter_by(username="owner-one").one().id,
        ))
        db.session.commit()
    response = client.get("/business-os/crm")
    assert response.status_code == 200
    assert b"ALPHA CUSTOMER" in response.data
    assert b"PRIVATE BETA CUSTOMER" not in response.data


def test_subscription_page_displays_proposed_prices_without_claiming_payment(client):
    register_workspace(client)
    response = client.get("/business-os/billing")
    assert response.status_code == 200
    assert b"KSh 1,000/month" in response.data
    assert b"KSh 2,500/month" in response.data
    assert b"No charge has been made" in response.data


def test_business_os_requires_workspace_membership(client):
    response = client.get("/business-os/crm", follow_redirects=False)
    assert response.status_code == 302
    assert "/business-os/sign-in" in response.headers["Location"]


def test_business_os_sign_out_uses_post(client):
    register_workspace(client)
    response = client.get("/business-os/sign-out")
    assert response.status_code == 405
    response = client.post("/business-os/sign-out", follow_redirects=True)
    assert response.status_code == 200
    assert b"Create business account" in response.data
