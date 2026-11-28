import pytest

from app import app, db, User, CustomerAccount, ServiceRequest, CustomerNotification, ServiceRequestEvent


@pytest.fixture()
def operations_client(monkeypatch):
    monkeypatch.setattr("app._send_customer_account_email", lambda *args, **kwargs: None)
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin = User(username="ops-admin", role="admin")
        admin.set_password("StrongAdminPassword123!")
        customer = CustomerAccount(name="Customer One", email="one@example.com", email_verified=True)
        customer.set_password("StrongCustomerPassword123!")
        other = CustomerAccount(name="Customer Two", email="two@example.com", email_verified=True)
        other.set_password("StrongCustomerPassword123!")
        db.session.add_all([admin, customer, other])
        db.session.commit()
        request_one = ServiceRequest(customer_id=customer.id, division="Maina-AI",
            service="Lead generation", description="Need qualified business leads",
            reference_code="ME-TEST-001")
        request_two = ServiceRequest(customer_id=other.id, division="Marketing",
            service="Campaign", description="Need a marketing campaign",
            reference_code="ME-TEST-002")
        db.session.add_all([request_one, request_two])
        db.session.commit()
        ids = {"admin": admin.id, "customer": customer.id,
               "request": request_one.id, "other_request": request_two.id}
    with app.test_client() as client:
        yield client, ids
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_admin_can_update_request_and_create_customer_notification(operations_client):
    client, ids = operations_client
    with client.session_transaction() as session:
        session["_user_id"] = str(ids["admin"])
        session["_fresh"] = True
    response = client.post(f"/admin/operations/{ids['request']}/update", data={
        "status": "IN_PROGRESS", "urgency": "HIGH", "assigned_staff": "Operations Team",
        "customer_message": "Work has started.", "internal_note": "Prioritise this account."
    })
    assert response.status_code == 302
    with app.app_context():
        item = db.session.get(ServiceRequest, ids["request"])
        notice = CustomerNotification.query.filter_by(customer_id=ids["customer"]).one()
        assert item.status == "IN_PROGRESS"
        assert item.urgency == "HIGH"
        assert item.assigned_staff == "Operations Team"
        assert notice.message == "Work has started."
        assert ServiceRequestEvent.query.filter_by(request_id=item.id, visibility="INTERNAL").count() == 1


def test_customer_cannot_read_or_message_another_customers_request(operations_client):
    client, ids = operations_client
    with client.session_transaction() as session:
        session["customer_account_id"] = ids["customer"]
    response = client.post(f"/portal/requests/{ids['other_request']}/message",
                           data={"message": "Please update this request"})
    assert response.status_code == 404
    with app.app_context():
        assert ServiceRequestEvent.query.filter_by(request_id=ids["other_request"]).count() == 0


def test_customer_notification_centre_is_private(operations_client):
    client, ids = operations_client
    with app.app_context():
        db.session.add(CustomerNotification(customer_id=ids["customer"],
            request_id=ids["request"], event_key="private-test-event",
            title="Request update", message="Your request is being reviewed."))
        db.session.commit()
    with client.session_transaction() as session:
        session["customer_account_id"] = ids["customer"]
    response = client.get("/portal/notifications")
    assert response.status_code == 200
    assert b"Your request is being reviewed." in response.data
    with app.app_context():
        assert CustomerNotification.query.filter_by(event_key="private-test-event").one().is_read is True


def test_operations_dashboard_and_export_require_admin(operations_client):
    client, ids = operations_client
    assert client.get("/admin/operations").status_code in (302, 401)
    with client.session_transaction() as session:
        session["_user_id"] = str(ids["admin"])
        session["_fresh"] = True
    assert client.get("/admin/operations").status_code == 200
    export = client.get("/admin/operations/export")
    assert export.status_code == 200
    assert b"Reference,Customer,Email" in export.data
