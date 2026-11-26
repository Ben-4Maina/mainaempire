import pytest

from app import app, db, limiter, User, CustomerAccount, ServiceRequest


@pytest.fixture()
def client():
    # Each test gets a clean rate-limit store; tests share one in-memory limiter.
    limiter._storage.reset()
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SESSION_COOKIE_SECURE=False,
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def register(client, email="customer@example.com", name="Test Customer"):
    return client.post("/portal/register", data={
        "name": name,
        "email": email,
        "phone": "",
        "organization": "",
        "password": "StrongTestPassword123!",
        "confirm": "StrongTestPassword123!",
    }, follow_redirects=True)


def test_customer_can_register_and_open_portal(client):
    response = register(client)
    assert response.status_code == 200
    assert b"Welcome, Test Customer" in response.data
    with app.app_context():
        account = CustomerAccount.query.filter_by(email="customer@example.com").one()
        assert account.password_hash != "StrongTestPassword123!"
        assert account.check_password("StrongTestPassword123!")


def test_duplicate_email_is_rejected(client):
    register(client)
    other = client.post("/portal/logout", follow_redirects=True)
    assert other.status_code == 200
    response = register(client)
    assert b"already exists" in response.data


def test_customer_can_submit_and_only_see_own_requests(client):
    register(client)
    response = client.post("/portal", data={
        "division": "Maina-AI",
        "service": "AI assistant",
        "description": "I need an assistant for customer enquiries.",
        "budget_kes": "5000",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"AI assistant" in response.data

    with app.app_context():
        other = CustomerAccount(
            name="Other Customer",
            email="other@example.com",
            password_hash="unused",
        )
        db.session.add(other)
        db.session.flush()
        db.session.add(ServiceRequest(
            customer_id=other.id,
            division="Marketing",
            service="Private request",
            description="This belongs to another customer.",
            budget_kes=0,
        ))
        db.session.commit()

    response = client.get("/portal")
    assert b"AI assistant" in response.data
    assert b"Private request" not in response.data


def test_customer_cannot_open_admin_request_page(client):
    register(client)
    response = client.get("/service-requests", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_admin_can_review_and_update_customer_request(client):
    with app.app_context():
        admin = User(username="admin", role="admin")
        admin.set_password("AnotherStrongPassword123!")
        customer = CustomerAccount(
            name="Customer",
            email="customer@example.com",
            password_hash="unused",
        )
        db.session.add_all([admin, customer])
        db.session.flush()
        item = ServiceRequest(
            customer_id=customer.id,
            division="Vanguard Logistics",
            service="Delivery",
            description="Please arrange a delivery.",
            budget_kes=1000,
        )
        db.session.add(item)
        db.session.commit()
        request_id = item.id

    login = client.post("/login", data={
        "username": "admin",
        "password": "AnotherStrongPassword123!",
    }, follow_redirects=True)
    assert login.status_code == 200

    response = client.post("/service-requests", data={
        "request_id": str(request_id),
        "status": "IN_REVIEW",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(ServiceRequest, request_id).status == "IN_REVIEW"


def test_customer_registration_preserves_admin_session(client):
    with app.app_context():
        admin = User(username="admin", role="admin")
        admin.set_password("AnotherStrongPassword123!")
        db.session.add(admin)
        db.session.commit()

    response = client.post("/login", data={
        "username": "admin",
        "password": "AnotherStrongPassword123!",
    }, follow_redirects=True)
    assert response.status_code == 200

    response = register(client, email="second@example.com")
    assert response.status_code == 200
    assert b"Welcome, Test Customer" in response.data

    # The customer session and Flask-Login admin session coexist in one browser.
    assert client.get("/", follow_redirects=False).status_code == 200
    assert client.get("/portal", follow_redirects=False).status_code == 200


def test_customer_login_is_rate_limited(client):
    for attempt in range(5):
        response = client.post("/portal/login", data={
            "email": "missing@example.com",
            "password": "wrong-password",
        })
        assert response.status_code == 200
    blocked = client.post("/portal/login", data={
        "email": "missing@example.com",
        "password": "wrong-password",
    })
    assert blocked.status_code == 429
