from io import BytesIO
import pytest
from pypdf import PdfReader

from app import app, db, limiter, User, CustomerAccount, ServiceRequest, ServiceQuote, AutomaticDeliveryJob, _enqueue_automatic_delivery, SalesProspect, SalesEmailDraft, Order, CustomerChatMessage
from sales_suite import SalesActivity, EmailSuppression
from test_db_safety import assert_isolated_test_database


@pytest.fixture()
def client(monkeypatch):
    # Each test gets a clean rate-limit store; tests share one in-memory limiter.
    limiter._storage.reset()
    monkeypatch.setattr("app._send_customer_account_email", lambda *args, **kwargs: None)
    app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        SESSION_COOKIE_SECURE=False,
    )
    assert_isolated_test_database(app.config.get("SQLALCHEMY_DATABASE_URI"), app.config.get("TESTING", False))
    with app.app_context():
        db.drop_all()
        db.create_all()
    with app.test_client() as test_client:
        yield test_client
    with app.app_context():
        db.session.remove()
        db.drop_all()


def register(client, email="customer@example.com", name="Test Customer"):
    with app.app_context():
        existed = CustomerAccount.query.filter_by(email=email).first() is not None
    response = client.post("/portal/register", data={
        "name": name,
        "email": email,
        "phone": "",
        "organization": "",
        "password": "StrongTestPassword123!",
        "confirm": "StrongTestPassword123!",
    }, follow_redirects=True)
    if not existed:
        response = client.post("/portal/login", data={
            "email": email, "password": "StrongTestPassword123!"
        }, follow_redirects=True)
    return response


def test_customer_can_register_and_open_portal(client):
    response = register(client)
    assert response.status_code == 200
    assert b"Good to see you, Test Customer." in response.data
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


def test_customer_cannot_open_internal_admin_data_pages(client):
    register(client)
    for path in ("/dashboard", "/orders", "/expenses", "/marketing", "/subsidiaries",
                 "/customers", "/treasury", "/export.csv", "/audit", "/api-keys",
                 "/team", "/admin/operations", "/admin/deliveries"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 302, path
        assert "/login" in response.headers["Location"], path


def test_staff_cannot_open_administrator_only_business_pages(client):
    with app.app_context():
        staff = User(username="limited-staff", role="staff")
        staff.set_password("AnotherStrongPassword123!")
        db.session.add(staff)
        db.session.commit()
    client.post("/login", data={"username": "limited-staff",
                                "password": "AnotherStrongPassword123!"})
    for path in ("/orders", "/expenses", "/marketing", "/subsidiaries",
                 "/customers", "/treasury", "/export.csv"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 302, path
        assert response.headers["Location"].endswith("/dashboard"), path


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

    response = client.post("/portal/register", data={
        "name": "Test Customer", "email": "second@example.com", "phone": "",
        "organization": "", "password": "StrongTestPassword123!",
        "confirm": "StrongTestPassword123!",
    }, follow_redirects=True)
    assert response.status_code == 200
    # Registration no longer requires email verification and preserves the
    # administrator's existing authenticated session.
    with app.app_context():
        account = CustomerAccount.query.filter_by(email="second@example.com").one()
        assert account.active is True
        assert account.check_password("StrongTestPassword123!")
    # Registering a customer must not sign out the existing administrator.
    admin_page = client.get("/admin", follow_redirects=True)
    assert admin_page.status_code == 200
    assert b"Your business, in one clear view." in admin_page.data

    # Registration does not clear or replace the administrator's Flask-Login session.
    # Signed-in staff are now intentionally redirected from the public homepage
    # to their internal dashboard.
    home_response = client.get("/", follow_redirects=False)
    assert home_response.status_code == 302
    assert home_response.headers["Location"].endswith("/dashboard")
    assert client.get("/dashboard", follow_redirects=False).status_code == 200
    assert client.get("/portal", follow_redirects=False).status_code == 302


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


def admin_login(client):
    with app.app_context():
        admin = User(username="salesadmin", role="admin")
        admin.set_password("AnotherStrongPassword123!")
        db.session.add(admin)
        db.session.commit()
    return client.post("/login", data={
        "username": "salesadmin",
        "password": "AnotherStrongPassword123!",
    }, follow_redirects=True)


def test_sales_research_page_is_admin_only(client):
    response = client.get("/sales-intelligence", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_prospect_requires_source_and_records_unknown_permission(client):
    admin_login(client)
    response = client.post("/sales-intelligence", data={
        "organization": "Example SME",
        "division": "Maina-AI",
        "email": "owner@example.com",
        "source_url": "https://example.com/about",
        "consent_status": "UNKNOWN",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Prospect saved" in response.data
    with app.app_context():
        prospect = SalesProspect.query.filter_by(organization="Example SME").one()
        assert prospect.consent_status == "UNKNOWN"
        assert prospect.email_drafts == []


def test_email_draft_requires_recorded_opt_in(client):
    admin_login(client)
    with app.app_context():
        prospect = SalesProspect(
            division="Maina-AI",
            organization="Example SME",
            email="owner@example.com",
            source_url="https://example.com",
            consent_status="UNKNOWN",
        )
        db.session.add(prospect)
        db.session.commit()
        prospect_id = prospect.id

    response = client.post(
        f"/sales-intelligence/{prospect_id}/draft",
        follow_redirects=True,
    )
    assert b"Record explicit permission" in response.data
    with app.app_context():
        assert SalesEmailDraft.query.count() == 0


def test_opted_in_prospect_can_have_internal_draft_but_nothing_is_sent(client):
    admin_login(client)
    with app.app_context():
        prospect = SalesProspect(
            division="Marketing",
            organization="Example Restaurant",
            email="owner@example.com",
            source_url="https://example.com",
            consent_status="OPTED_IN",
            consent_evidence="Customer ticked email marketing consent on 2026-11-27.",
        )
        db.session.add(prospect)
        db.session.commit()
        prospect_id = prospect.id

    response = client.post(
        f"/sales-intelligence/{prospect_id}/draft",
        follow_redirects=True,
    )
    assert b"NOT been sent" in response.data
    with app.app_context():
        draft = SalesEmailDraft.query.one()
        assert draft.status == "DRAFT"
        assert "Example Restaurant" in draft.body


def test_csv_import_defaults_permission_to_unknown_and_skips_duplicates(client):
    admin_login(client)
    payload = (
        "organization,division,source_url,email,contact_name,website,location,research_notes\n"
        "Sample SME,Maina-AI,https://example.com,owner@example.com,Owner,https://example.com,Nakuru,Needs workflow support\n"
        "Sample SME,Maina-AI,https://example.com,owner@example.com,Owner,https://example.com,Nakuru,Duplicate row\n"
    )
    response = client.post(
        "/sales-intelligence/import",
        data={"prospects_csv": (BytesIO(payload.encode("utf-8")), "prospects.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Imported 1 prospects" in response.data
    with app.app_context():
        assert SalesProspect.query.count() == 1
        prospect = SalesProspect.query.one()
        assert prospect.consent_status == "UNKNOWN"
        assert prospect.email == "owner@example.com"


def test_csv_import_rejects_missing_required_columns(client):
    admin_login(client)
    payload = "organization,email\nSample SME,owner@example.com\n"
    response = client.post(
        "/sales-intelligence/import",
        data={"prospects_csv": (BytesIO(payload.encode("utf-8")), "bad.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"must include organization, division and source_url" in response.data
    with app.app_context():
        assert SalesProspect.query.count() == 0


def test_sales_pipeline_records_reply_and_meeting(client):
    admin_login(client)
    with app.app_context():
        prospect = SalesProspect(
            division="Maina-AI", organization="Pipeline SME",
            source_url="https://example.com", consent_status="UNKNOWN",
        )
        db.session.add(prospect)
        db.session.commit()
        prospect_id = prospect.id

    response = client.post(f"/sales-intelligence/{prospect_id}/activity", data={
        "activity_type": "MEETING", "stage": "MEETING",
        "notes": "Discovery meeting scheduled",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        prospect = db.session.get(SalesProspect, prospect_id)
        assert prospect.sales_stage == "MEETING"
        activity = SalesActivity.query.filter_by(prospect_id=prospect_id).one()
        assert activity.activity_type == "MEETING"


def test_admin_opt_out_adds_address_to_suppression_list(client):
    admin_login(client)
    with app.app_context():
        prospect = SalesProspect(
            division="Maina-AI", organization="Opt-out SME",
            email="stop@example.com", source_url="https://example.com",
            consent_status="OPTED_IN", consent_evidence="Test opt-in",
        )
        db.session.add(prospect)
        db.session.commit()
        prospect_id = prospect.id

    response = client.post(f"/sales-intelligence/{prospect_id}/permission", data={
        "consent_status": "OPTED_OUT", "consent_evidence": "Asked to stop",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert EmailSuppression.query.filter_by(email="stop@example.com").one()


def test_invalid_unsubscribe_token_is_rejected(client):
    response = client.get("/sales-intelligence/unsubscribe?email=person%40example.com&token=invalid")
    assert response.status_code == 400


def test_new_orders_always_start_pending_even_if_client_submits_verified(client):
    admin_login(client)
    response = client.post("/orders", data={
        "pillar": "Maina-AI",
        "customer": "Payment Safety Test",
        "amount": "2500",
        "expense": "0",
        "payment_status": "VERIFIED",
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        order = Order.query.filter_by(customer="Payment Safety Test").one()
        assert order.payment_status == "PENDING"


def test_system_check_is_admin_only_and_does_not_expose_secret_values(client, monkeypatch):
    response = client.get("/admin/system-check", follow_redirects=False)
    assert response.status_code == 302
    admin_login(client)
    monkeypatch.setenv("AI_API_KEY", "never-render-this-secret")
    response = client.get("/admin/system-check")
    assert response.status_code == 200
    assert b"AI_API_KEY" in response.data
    assert b"never-render-this-secret" not in response.data
    assert b"System readiness" in response.data


def test_owner_control_centre_is_hidden_from_other_admins(client, monkeypatch):
    admin_login(client)
    monkeypatch.setenv("OWNER_USERNAME", "empireowner")
    response = client.get("/owner", follow_redirects=False)
    assert response.status_code == 404


def test_configured_owner_can_open_owner_control_centre(client, monkeypatch):
    monkeypatch.setenv("OWNER_USERNAME", "empireowner")
    with app.app_context():
        owner = User(username="empireowner", role="admin")
        owner.set_password("AnotherStrongPassword123!")
        db.session.add(owner)
        db.session.commit()
    response = client.post("/login", data={
        "username": "empireowner",
        "password": "AnotherStrongPassword123!",
    }, follow_redirects=True)
    assert response.status_code == 200
    page = client.get("/owner")
    assert page.status_code == 200
    assert b"Owner Control Centre" in page.data
    assert b"System connections" in page.data


def test_public_homepage_is_accessible_without_login(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"VANMAN" in response.data
    assert b"Create account" in response.data
    for product in (b"Vanman CRM", b"WorkflowGenius", b"CommercePilot", b"SupportBot", b"ProfitPilot"):
        assert product in response.data
    for retired in (b"Vanguard Logistics", b"Marketing", b"Subsidiary Portfolio"):
        assert retired not in response.data


def test_internal_dashboard_remains_login_protected(client):
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

def test_admin_must_set_final_price_before_accepting_request(client):
    admin_login(client)
    with app.app_context():
        customer = CustomerAccount(name='Quoted Customer', email='quote@example.com', password_hash='unused')
        db.session.add(customer)
        db.session.flush()
        item = ServiceRequest(customer_id=customer.id, division='Maina-AI', service='Automation',
            description='Please automate customer enquiries.', budget_kes=5000)
        db.session.add(item)
        db.session.commit()
        request_id = item.id
    response = client.post('/service-requests', data={'request_id': str(request_id), 'status': 'ACCEPTED'}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        item = db.session.get(ServiceRequest, request_id)
        assert item.status == 'RECEIVED'
        assert ServiceQuote.query.count() == 0
    response = client.post('/service-requests', data={'request_id': str(request_id), 'status': 'ACCEPTED', 'approved_amount_kes': '12500'}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        item = db.session.get(ServiceRequest, request_id)
        quote = ServiceQuote.query.filter_by(request_id=request_id).one()
        assert item.status == 'ACCEPTED'
        assert float(quote.amount_kes) == 12500

def test_customer_cannot_pay_another_customers_service_request(client, monkeypatch):
    register(client)
    with app.app_context():
        other = CustomerAccount(name='Other', email='other-pay@example.com', password_hash='unused')
        db.session.add(other)
        db.session.flush()
        item = ServiceRequest(customer_id=other.id, division='Maina-AI', service='Private',
            description='Private customer request.', budget_kes=0, status='ACCEPTED')
        db.session.add(item)
        db.session.flush()
        quote = ServiceQuote(request_id=item.id, amount_kes=1000)
        db.session.add(quote)
        db.session.commit()
        request_id = item.id
    response = client.post('/portal/service-requests/%s/pay' % request_id, data={'phone_number': '0712345678'})
    assert response.status_code == 404


def test_public_privacy_notice_is_accessible_without_login(client):
    response = client.get("/privacy")
    assert response.status_code == 200
    assert b"Privacy Notice" in response.data
    assert b"Data Protection Act" in response.data


def test_homepage_links_to_privacy_notice(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"/privacy" in response.data


def test_baseline_security_headers_are_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["Permissions-Policy"]


def test_authenticated_pages_are_not_cached(client):
    admin_login(client)
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "private, no-store"



def test_homepage_has_no_admin_button_in_main_navigation_and_links_to_separate_admin_url(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Staff / Admin" not in response.data
    assert b'href="/admin"' not in response.data
    assert b'href="/portal/login"' in response.data
    assert b'href="/portal/register"' in response.data


def test_public_homepage_shows_only_the_five_focus_products(client):
    response = client.get("/")
    assert response.status_code == 200
    expected = (
        b"Vanman CRM", b"WorkflowGenius", b"CommercePilot",
        b"SupportBot", b"ProfitPilot",
    )
    for product in expected:
        assert product in response.data
    assert response.data.count(b'<article class="card">') == 5
    assert b"Vanguard Logistics" not in response.data
    assert b"Marketing strategy" not in response.data
    assert b"Business profile" not in response.data


def test_public_product_catalogue_contains_exactly_five_products(client):
    response = client.get("/products")
    assert response.status_code == 200
    for product in (
        b"Vanman CRM", b"WorkflowGenius", b"CommercePilot",
        b"SupportBot", b"ProfitPilot",
    ):
        assert product in response.data
    assert response.data.count(b'class="product-card"') == 5
    assert b"Vanguard Logistics" not in response.data
    assert b"crm-flow" not in response.data


def test_all_five_public_product_detail_pages_load(client):
    for slug in (
        "vanman-crm", "workflowgenius", "commercepilot",
        "supportbot", "profitpilot",
    ):
        response = client.get(f"/products/{slug}")
        assert response.status_code == 200, slug
        assert b"request product access" in response.data.lower() or b"request access" in response.data.lower(), slug


def test_retired_product_slug_is_not_publicly_available(client):
    response = client.get("/products/crm-flow")
    assert response.status_code == 404


def test_signed_in_customer_visiting_public_homepage_sees_customer_workspace(client):
    register(client)
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/portal")
    page = client.get("/portal")
    assert page.status_code == 200
    assert b"CUSTOMER PORTAL" in page.data
    assert b"All requests" in page.data
    assert b"Request a service" in page.data


def test_public_health_endpoint_reports_process_alive(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_public_readiness_endpoint_confirms_database_available(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready", "database": "available"}


def test_readiness_endpoint_returns_service_unavailable_when_database_fails(client, monkeypatch):
    def fail_database_query(*args, **kwargs):
        raise RuntimeError("simulated database outage")

    monkeypatch.setattr(db.session, "execute", fail_database_query)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.get_json() == {"status": "not_ready", "database": "unavailable"}


def test_remember_me_keeps_customer_signed_in_across_browser_client(client):
    register(client)
    client.post("/portal/logout")
    response = client.post("/portal/login", data={
        "email": "customer@example.com",
        "password": "StrongTestPassword123!",
        "remember_me": "on",
    })
    assert response.status_code == 302
    with client.session_transaction() as customer_session:
        assert customer_session.permanent is True

    cookie = client.get_cookie(app.config["SESSION_COOKIE_NAME"])
    assert cookie is not None
    returning_client = app.test_client()
    returning_client.set_cookie(app.config["SESSION_COOKIE_NAME"], cookie.value)
    dashboard = returning_client.get("/portal")
    assert dashboard.status_code == 200
    assert b"Good to see you, Test Customer." in dashboard.data


def test_customer_can_change_password_and_must_sign_in_again(client):
    register(client)
    response = client.post("/portal/change-password", data={
        "current_password": "StrongTestPassword123!",
        "new_password": "NewStrongPassword456!",
        "confirm": "NewStrongPassword456!",
    }, follow_redirects=False)
    assert response.status_code == 302
    assert "/portal/login" in response.headers["Location"]
    with app.app_context():
        account = CustomerAccount.query.filter_by(email="customer@example.com").one()
        assert account.check_password("NewStrongPassword456!")
        assert not account.check_password("StrongTestPassword123!")
    assert client.get("/portal", follow_redirects=False).status_code == 302


def test_customer_cannot_change_password_with_wrong_current_password(client):
    register(client)
    response = client.post("/portal/change-password", data={
        "current_password": "incorrect-current-password",
        "new_password": "NewStrongPassword456!",
        "confirm": "NewStrongPassword456!",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"current password is incorrect" in response.data
    with app.app_context():
        account = CustomerAccount.query.filter_by(email="customer@example.com").one()
        assert account.check_password("StrongTestPassword123!")


def test_customer_chat_saves_messages_and_sends_safe_automatic_acknowledgement(client):
    register(client)
    response = client.post("/portal/chat", data={"message": "Please send me a quotation and price for automation."}, follow_redirects=True)
    assert response.status_code == 200
    assert b"not a price offer" in response.data
    with app.app_context():
        rows = CustomerChatMessage.query.order_by(CustomerChatMessage.id.asc()).all()
        assert [row.sender_type for row in rows] == ["CUSTOMER", "AUTO"]
        assert "formal quotation" in rows[1].message

def test_admin_can_read_and_reply_to_customer_chat(client):
    register(client)
    client.post("/portal/chat", data={"message": "I need help with my service request."})
    client.post("/portal/logout")
    admin_login(client)
    with app.app_context():
        customer_id = CustomerAccount.query.filter_by(email="customer@example.com").one().id
    inbox = client.get("/admin/customer-chat")
    assert inbox.status_code == 200 and b"Test Customer" in inbox.data
    thread = client.post("/admin/customer-chat/%s" % customer_id, data={"message": "Our team will review your requirements."}, follow_redirects=True)
    assert thread.status_code == 200 and b"Our team will review your requirements" in thread.data
    with app.app_context():
        assert CustomerChatMessage.query.filter_by(customer_id=customer_id, sender_type="CUSTOMER").one().is_read is True
        assert CustomerChatMessage.query.filter_by(customer_id=customer_id, sender_type="ADMIN").one().is_read is False

def test_customer_chat_is_private_between_accounts(client):
    register(client, email="first@example.com", name="First Customer")
    client.post("/portal/chat", data={"message": "Private message for the first account."})
    client.post("/portal/logout")
    register(client, email="second@example.com", name="Second Customer")
    page = client.get("/portal/chat")
    assert page.status_code == 200
    assert b"Private message for the first account" not in page.data
    assert b"First Customer" not in page.data


def test_customer_can_register_and_sign_in_without_email_verification(client):
    response = client.post("/portal/register", data={
        "name": "New Customer", "email": "new@example.com", "phone": "",
        "organization": "", "password": "StrongTestPassword123!",
        "confirm": "StrongTestPassword123!",
    }, follow_redirects=True)
    assert response.status_code == 200
    login = client.post("/portal/login", data={
        "email": "new@example.com", "password": "StrongTestPassword123!"
    }, follow_redirects=False)
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/portal")


def test_email_verification_endpoints_are_removed(client):
    assert client.get("/portal/verify-email/obsolete-token").status_code == 404
    assert client.get("/portal/resend-verification").status_code == 404
    assert client.post("/portal/resend-verification", data={"email": "unknown@example.com"}).status_code == 404



def test_customer_can_download_only_own_generated_paid_deliverable(client):
    register(client)
    with app.app_context():
        account = CustomerAccount.query.filter_by(email="customer@example.com").one()
        item = ServiceRequest(
            customer_id=account.id, division="Maina-AI",
            service="AI Business Assessment", description="Test requirements",
            budget_kes=0, status="COMPLETED",
        )
        db.session.add(item)
        db.session.flush()
        quote = ServiceQuote(request_id=item.id, amount_kes=1000, status="PAID")
        job = AutomaticDeliveryJob(
            request_id=item.id, status="GENERATED",
            output_text="# Business assessment\n\n" + ("Verified test content. " * 30),
        )
        db.session.add_all([quote, job])
        db.session.commit()
        request_id = item.id

    response = client.get(f"/portal/requests/{request_id}/download")
    assert response.status_code == 200
    assert "attachment;" in response.headers.get("Content-Disposition", "")
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF-")
    from io import BytesIO
    extracted = "\\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(response.data)).pages)
    assert "Business assessment" in extracted
    assert "Verified test content" in extracted

    with app.app_context():
        other = CustomerAccount(
            name="Other Customer", email="other@example.com", password_hash="unused",
        )
        db.session.add(other)
        db.session.flush()
        other_item = ServiceRequest(
            customer_id=other.id, division="Maina-AI",
            service="Private assessment", description="Private requirements",
            budget_kes=0, status="COMPLETED",
        )
        db.session.add(other_item)
        db.session.flush()
        db.session.add_all([
            ServiceQuote(request_id=other_item.id, amount_kes=1000, status="PAID"),
            AutomaticDeliveryJob(
                request_id=other_item.id, status="GENERATED",
                output_text="Private customer deliverable " * 30,
            ),
        ])
        db.session.commit()
        other_request_id = other_item.id

    denied = client.get(f"/portal/requests/{other_request_id}/download")
    assert denied.status_code == 404



def test_verified_paid_catalogue_order_is_queued_once_when_enabled(client, monkeypatch):
    monkeypatch.setenv("VANMAN_AUTOMATIC_DELIVERY_ENABLED", "1")
    with app.app_context():
        customer = CustomerAccount(
            name="Auto Customer", email="auto@example.com", password_hash="unused",
        )
        db.session.add(customer)
        db.session.flush()
        item = ServiceRequest(
            customer_id=customer.id, division="Maina-AI",
            service="Business Profile", description="Business details",
            budget_kes=0, status="ACCEPTED",
        )
        db.session.add(item)
        db.session.flush()
        db.session.add(ServiceQuote(request_id=item.id, amount_kes=2500, status="PAID"))
        db.session.flush()
        assert _enqueue_automatic_delivery(item) is True
        db.session.commit()
        assert _enqueue_automatic_delivery(item) is False
        db.session.commit()
        assert AutomaticDeliveryJob.query.filter_by(request_id=item.id).count() == 1


def test_automatic_delivery_stays_disabled_by_default(client, monkeypatch):
    monkeypatch.delenv("VANMAN_AUTOMATIC_DELIVERY_ENABLED", raising=False)
    with app.app_context():
        customer = CustomerAccount(
            name="Manual Customer", email="manual@example.com", password_hash="unused",
        )
        db.session.add(customer)
        db.session.flush()
        item = ServiceRequest(
            customer_id=customer.id, division="Maina-AI",
            service="AI Business Assessment", description="Business details",
            budget_kes=0, status="ACCEPTED",
        )
        db.session.add(item)
        db.session.flush()
        db.session.add(ServiceQuote(request_id=item.id, amount_kes=2500, status="PAID"))
        db.session.flush()
        assert _enqueue_automatic_delivery(item) is False
        db.session.commit()
        assert AutomaticDeliveryJob.query.filter_by(request_id=item.id).count() == 0



def test_page_catalog_requires_a_real_customer_session_and_allows_customer_pages(client):
    response = client.get("/pages/crm-overview", follow_redirects=False)
    assert response.status_code == 302
    assert "/portal/login" in response.headers["Location"]

    register(client)
    response = client.get("/pages/crm-overview")
    assert response.status_code == 200
    assert b"CRM overview" in response.data
    index = client.get("/pages")
    assert index.status_code == 200
    assert b"CRM overview" in index.data
    assert b"Administrator command centre" not in index.data


def test_page_catalog_admin_pages_remain_admin_only(client):
    register(client)
    response = client.get("/pages/admin-payments", follow_redirects=False)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    client.post("/portal/logout")
    with app.app_context():
        admin = User(username="catalog-admin", role="admin")
        admin.set_password("AnotherStrongPassword123!")
        db.session.add(admin)
        db.session.commit()
    client.post("/login", data={"username": "catalog-admin",
                                "password": "AnotherStrongPassword123!"})
    response = client.get("/pages/admin-payments")
    assert response.status_code == 200
    assert b"Payments" in response.data
