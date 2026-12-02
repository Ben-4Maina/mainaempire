"""End-to-end acceptance test for the customer quote/payment/queue journey.

Runs only against the disposable test database configured by the CI workflow.
No live Safaricom request is made: the customer submits a clearly synthetic
manual-M-Pesa receipt and the admin review is exercised as a test action.
"""
import pytest

from app import (
    app, db, limiter, User, CustomerAccount, ServiceRequest, ServiceQuote,
    ManualMpesaSubmission, AutomaticDeliveryJob,
)
from test_db_safety import assert_isolated_test_database


@pytest.fixture()
def journey_clients(monkeypatch):
    limiter._storage.reset()
    monkeypatch.setattr("app._send_customer_account_email", lambda *args, **kwargs: None)
    monkeypatch.setenv("VANMAN_AUTOMATIC_DELIVERY_ENABLED", "1")
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SESSION_COOKIE_SECURE=False,
    )
    assert_isolated_test_database(
        app.config.get("SQLALCHEMY_DATABASE_URI"),
        app.config.get("TESTING", False),
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
        admin = User(username="journey-admin", role="admin")
        admin.set_password("TestAdminPassword123!")
        db.session.add(admin)
        db.session.commit()
    with app.test_client() as customer, app.test_client() as administrator:
        yield customer, administrator
    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_customer_quote_payment_and_automatic_queue_journey(journey_clients):
    customer, administrator = journey_clients

    # 1. Register and sign in as a disposable customer.
    registered = customer.post("/portal/register", data={
        "name": "Journey Test Customer",
        "email": "journey-customer@example.test",
        "phone": "0712345678",
        "organization": "Journey Test Ltd",
        "password": "TestCustomerPassword123!",
        "confirm": "TestCustomerPassword123!",
    }, follow_redirects=True)
    assert registered.status_code == 200
    signed_in = customer.post("/portal/login", data={
        "email": "journey-customer@example.test",
        "password": "TestCustomerPassword123!",
    }, follow_redirects=True)
    assert signed_in.status_code == 200

    # 2. Submit a service request using a service eligible for the existing
    # automatic-delivery queue. This test does not claim the worker generated it.
    submitted = customer.post("/portal", data={
        "division": "Maina-AI",
        "service": "AI Business Assessment",
        "description": "Assess our customer enquiry workflow and recommend improvements.",
        "budget_kes": "2500",
    }, follow_redirects=True)
    assert submitted.status_code == 200
    with app.app_context():
        account = CustomerAccount.query.filter_by(
            email="journey-customer@example.test"
        ).one()
        request_item = ServiceRequest.query.filter_by(customer_id=account.id).one()
        request_id = request_item.id
        assert request_item.status == "RECEIVED"

    # 3. Admin accepts the request and creates the formal quotation.
    admin_login = administrator.post("/login", data={
        "username": "journey-admin",
        "password": "TestAdminPassword123!",
    }, follow_redirects=True)
    assert admin_login.status_code == 200
    accepted = administrator.post("/service-requests", data={
        "request_id": str(request_id),
        "status": "ACCEPTED",
        "approved_amount_kes": "2500",
    }, follow_redirects=True)
    assert accepted.status_code == 200
    with app.app_context():
        quote = ServiceQuote.query.filter_by(request_id=request_id).one()
        quote_id = quote.id
        assert str(quote.amount_kes) in ("2500.00", "2500")
        assert quote.status == "UNPAID"

    # 4. Both authorised customer and admin can open the quotation.
    customer_quote = customer.get(
        f"/portal/requests/{request_id}/quotation"
    )
    admin_quote = administrator.get(
        f"/portal/requests/{request_id}/quotation"
    )
    assert customer_quote.status_code == 200
    assert admin_quote.status_code == 200
    assert b"2500" in customer_quote.data

    # 5. Submit a synthetic receipt, then have the test admin independently
    # approve it. This does not call Safaricom or represent a real payment.
    submitted_payment = customer.post(
        f"/portal/service-requests/{request_id}/manual-mpesa",
        data={
            "sender_phone": "0712345678",
            "receipt_number": "TESTJOURNEY001",
            "amount_kes": "2500",
        },
        follow_redirects=True,
    )
    assert submitted_payment.status_code == 200
    with app.app_context():
        submission = ManualMpesaSubmission.query.filter_by(
            receipt_number="TESTJOURNEY001"
        ).one()
        submission_id = submission.id
        assert submission.status == "PENDING"
        assert db.session.get(ServiceQuote, quote_id).status == "UNPAID"

    approved_payment = administrator.post(
        "/admin/manual-mpesa-payments",
        data={"submission_id": str(submission_id), "action": "APPROVE"},
        follow_redirects=True,
    )
    assert approved_payment.status_code == 200

    # 6. Verify payment state and that the paid order enters the automatic queue.
    with app.app_context():
        quote = db.session.get(ServiceQuote, quote_id)
        submission = db.session.get(ManualMpesaSubmission, submission_id)
        job = AutomaticDeliveryJob.query.filter_by(request_id=request_id).one()
        assert quote.status == "PAID"
        assert submission.status == "APPROVED"
        assert job.status == "QUEUED"

    # 7. Confirm customer and administrator views agree on the request state.
    customer_portal = customer.get("/portal")
    admin_operations = administrator.get("/admin/operations")
    admin_delivery_monitor = administrator.get("/admin/automatic-deliveries")
    assert customer_portal.status_code == 200
    assert admin_operations.status_code == 200
    assert admin_delivery_monitor.status_code == 200
    assert b"AI Business Assessment" in customer_portal.data
    assert b"AI Business Assessment" in admin_operations.data
    assert b"QUEUED" in admin_delivery_monitor.data

    # The current queue is only a hand-off. Generation, completed-file download,
    # and matching COMPLETED state are deliberately not asserted here.
