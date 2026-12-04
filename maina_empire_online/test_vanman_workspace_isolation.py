"""Regression tests for multi-organisation workspaces and read-only viewer access."""
import hashlib

import pytest

from app import app, db, limiter, CustomerAccount
from saas_workspace import (
    Workspace, WorkspaceMembership, WorkspaceInvitation, CRMContact, WorkspaceDocument,
    DeskTicket, WorkspaceAPIKey,
)
from test_db_safety import assert_isolated_test_database


@pytest.fixture()
def workspace_client(monkeypatch):
    limiter._storage.reset()
    monkeypatch.setattr("app._send_customer_account_email", lambda *args, **kwargs: None)
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
    assert_isolated_test_database(
        app.config.get("SQLALCHEMY_DATABASE_URI"), app.config.get("TESTING", False)
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
        owner_a = CustomerAccount(name="Owner A", email="owner-a@example.test")
        owner_a.set_password("StrongWorkspacePassword123!")
        owner_b = CustomerAccount(name="Owner B", email="owner-b@example.test")
        owner_b.set_password("StrongWorkspacePassword123!")
        viewer = CustomerAccount(name="Workspace Viewer", email="viewer@example.test")
        viewer.set_password("StrongWorkspacePassword123!")
        db.session.add_all([owner_a, owner_b, viewer])
        db.session.flush()

        workspace_a = Workspace(name="Organisation A", owner_customer_id=owner_a.id)
        workspace_b = Workspace(name="Organisation B", owner_customer_id=owner_b.id)
        db.session.add_all([workspace_a, workspace_b])
        db.session.flush()
        db.session.add_all([
            WorkspaceMembership(workspace_id=workspace_a.id, customer_id=owner_a.id, role="owner"),
            WorkspaceMembership(workspace_id=workspace_b.id, customer_id=owner_b.id, role="owner"),
            WorkspaceMembership(workspace_id=workspace_a.id, customer_id=viewer.id, role="viewer"),
            WorkspaceMembership(workspace_id=workspace_b.id, customer_id=viewer.id, role="viewer"),
            CRMContact(workspace_id=workspace_a.id, name="A Private Contact"),
            CRMContact(workspace_id=workspace_b.id, name="B Private Contact"),
            WorkspaceDocument(
                workspace_id=workspace_b.id, uploaded_by=owner_b.id,
                filename="private-b.txt", mimetype="text/plain",
                size_bytes=6, file_data=b"secret",
            ),
        ])
        db.session.commit()
        workspace_a_id, workspace_b_id = workspace_a.id, workspace_b.id

    client = app.test_client()
    login = client.post("/portal/login", data={
        "email": "viewer@example.test",
        "password": "StrongWorkspacePassword123!",
    }, follow_redirects=True)
    assert login.status_code == 200
    with client.session_transaction() as session:
        session["active_workspace_id"] = workspace_a_id

    yield client, workspace_a_id, workspace_b_id

    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_viewer_can_read_but_cannot_write(workspace_client):
    client, _, _ = workspace_client
    page = client.get("/workspace")
    assert page.status_code == 200
    assert b"Organisation A" in page.data
    assert b"A Private Contact" in page.data

    denied = client.post("/workspace/crm/contacts", data={
        "name": "Unauthorised write", "stage": "LEAD",
    })
    assert denied.status_code == 403

    analytics = client.get("/workspace/analytics/export.csv")
    assert analytics.status_code == 200
    assert b"crm_contacts" in analytics.data
    assert "private" in analytics.headers.get("Cache-Control", "")


def test_member_can_switch_only_between_workspaces_they_belong_to(workspace_client):
    client, workspace_a_id, workspace_b_id = workspace_client
    switched = client.post("/workspace/switch", data={
        "workspace_id": str(workspace_b_id),
    })
    assert switched.status_code == 302
    page = client.get("/workspace")
    assert page.status_code == 200
    assert b"Organisation B" in page.data
    assert b"B Private Contact" in page.data
    assert b"A Private Contact" not in page.data

    denied = client.post("/workspace/switch", data={
        "workspace_id": str(workspace_a_id + 99999),
    })
    assert denied.status_code == 403


def test_document_download_is_scoped_to_active_workspace(workspace_client):
    client, _, workspace_b_id = workspace_client
    with app.app_context():
        document_id = WorkspaceDocument.query.filter_by(
            workspace_id=workspace_b_id, filename="private-b.txt"
        ).one().id
    response = client.get(f"/workspace/cloud/documents/{document_id}")
    assert response.status_code == 404



def _owner_client(email, workspace_id):
    client = app.test_client()
    response = client.post("/portal/login", data={
        "email": email,
        "password": "StrongWorkspacePassword123!",
    }, follow_redirects=True)
    assert response.status_code == 200
    with client.session_transaction() as session:
        session["active_workspace_id"] = workspace_id
    return client


def test_crm_contact_edit_is_workspace_scoped(workspace_client):
    _, workspace_a_id, workspace_b_id = workspace_client
    with app.app_context():
        contact_a = CRMContact.query.filter_by(workspace_id=workspace_a_id).one()
        contact_b = CRMContact.query.filter_by(workspace_id=workspace_b_id).one()
        contact_a_id, contact_b_id = contact_a.id, contact_b.id
    client = _owner_client("owner-a@example.test", workspace_a_id)
    updated = client.post(f"/workspace/crm/contacts/{contact_a_id}", data={
        "name": "Updated A Contact", "company": "A Ltd", "email": "a@example.test",
        "phone": "0712345678", "stage": "QUALIFIED", "notes": "Follow up next week",
    })
    assert updated.status_code == 302
    with app.app_context():
        assert db.session.get(CRMContact, contact_a_id).name == "Updated A Contact"
    cross_workspace = client.post(f"/workspace/crm/contacts/{contact_b_id}", data={
        "name": "Attempted cross-tenant edit", "stage": "LEAD",
    })
    assert cross_workspace.status_code == 404


def test_cloud_delete_requires_workspace_and_owner_or_uploader(workspace_client):
    _, workspace_a_id, workspace_b_id = workspace_client
    with app.app_context():
        doc = WorkspaceDocument.query.filter_by(
            workspace_id=workspace_b_id, filename="private-b.txt"
        ).one()
        doc_id = doc.id
    viewer_client, _, _ = workspace_client
    assert viewer_client.post(f"/workspace/cloud/documents/{doc_id}/delete").status_code == 403
    owner_client = _owner_client("owner-b@example.test", workspace_b_id)
    assert owner_client.post(f"/workspace/cloud/documents/{doc_id}/delete").status_code == 302
    with app.app_context():
        assert db.session.get(WorkspaceDocument, doc_id) is None


def test_workspace_api_tickets_never_returns_another_workspace(workspace_client):
    _, workspace_a_id, workspace_b_id = workspace_client
    raw_key = "vmw_live_test_only_workspace_key"
    with app.app_context():
        db.session.add_all([
            WorkspaceAPIKey(
                workspace_id=workspace_a_id, label="test", prefix=raw_key[:18],
                key_hash=hashlib.sha256(raw_key.encode()).hexdigest(), active=True,
            ),
            DeskTicket(workspace_id=workspace_a_id, subject="A ticket", description="Private A ticket"),
            DeskTicket(workspace_id=workspace_b_id, subject="B ticket", description="Private B ticket"),
        ])
        db.session.commit()
    client = app.test_client()
    response = client.get("/api/v1/workspace/tickets", headers={
        "Authorization": "Bearer " + raw_key,
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert any(ticket["subject"] == "A ticket" for ticket in payload["tickets"])
    assert all(ticket["subject"] != "B ticket" for ticket in payload["tickets"])



def test_workspace_api_can_create_contact_and_update_own_ticket_only(workspace_client):
    _, workspace_a_id, workspace_b_id = workspace_client
    raw_key = "vmw_live_api_write_test_key"
    with app.app_context():
        db.session.add(WorkspaceAPIKey(
            workspace_id=workspace_a_id, label="write-test", prefix=raw_key[:18],
            key_hash=hashlib.sha256(raw_key.encode()).hexdigest(), active=True,
        ))
        ticket_a = DeskTicket(workspace_id=workspace_a_id, subject="A ticket", description="A")
        ticket_b = DeskTicket(workspace_id=workspace_b_id, subject="B ticket", description="B")
        db.session.add_all([ticket_a, ticket_b])
        db.session.commit()
        ticket_a_id, ticket_b_id = ticket_a.id, ticket_b.id
    client = app.test_client()
    headers = {"Authorization": "Bearer " + raw_key}
    created = client.post("/api/v1/workspace/contacts", headers=headers, json={
        "name": "API Contact", "company": "Workspace A", "stage": "QUALIFIED",
    })
    assert created.status_code == 201
    assert created.get_json()["contact"]["name"] == "API Contact"
    updated = client.patch(f"/api/v1/workspace/tickets/{ticket_a_id}", headers=headers,
                           json={"status": "IN_PROGRESS"})
    assert updated.status_code == 200
    hidden = client.patch(f"/api/v1/workspace/tickets/{ticket_b_id}", headers=headers,
                          json={"status": "CLOSED"})
    assert hidden.status_code == 404
    invalid = client.post("/api/v1/workspace/contacts", headers=headers,
                          json={"name": "Bad stage", "stage": "MAGIC"})
    assert invalid.status_code == 400
    with app.app_context():
        assert CRMContact.query.filter_by(
            workspace_id=workspace_a_id, name="API Contact").count() == 1
        assert db.session.get(DeskTicket, ticket_a_id).status == "IN_PROGRESS"
        assert db.session.get(DeskTicket, ticket_b_id).status == "OPEN"



def test_workspace_invitation_is_email_bound_single_use_and_role_scoped(workspace_client):
    _, workspace_a_id, _ = workspace_client
    owner = _owner_client("owner-a@example.test", workspace_a_id)
    created = owner.post("/workspace/invitations", data={
        "email": "new-member@example.test", "role": "member",
    }, follow_redirects=False)
    assert created.status_code == 302
    with owner.session_transaction() as session:
        flashes = session.get("_flashes", [])
    message = " ".join(item[1] for item in flashes)
    import re
    match = re.search(r"https?://[^\\s]+/workspace/invitations/([^\\s]+)", message)
    assert match, message
    token = match.group(1)

    with app.app_context():
        invitee = CustomerAccount(name="New Member", email="new-member@example.test")
        invitee.set_password("StrongWorkspacePassword123!")
        wrong_user = CustomerAccount(name="Wrong Email", email="wrong@example.test")
        wrong_user.set_password("StrongWorkspacePassword123!")
        db.session.add_all([invitee, wrong_user])
        db.session.commit()
        invitee_id = invitee.id

    wrong_client = _owner_client("wrong@example.test", workspace_a_id)
    assert wrong_client.get(f"/workspace/invitations/{token}").status_code == 403

    invitee_client = _owner_client("new-member@example.test", workspace_a_id)
    accepted_page = invitee_client.get(f"/workspace/invitations/{token}")
    assert accepted_page.status_code == 200
    accepted = invitee_client.post(f"/workspace/invitations/{token}")
    assert accepted.status_code == 302
    with app.app_context():
        membership = WorkspaceMembership.query.filter_by(
            workspace_id=workspace_a_id, customer_id=invitee_id
        ).one()
        assert membership.role == "member"
        assert WorkspaceInvitation.query.filter_by(
            workspace_id=workspace_a_id, email="new-member@example.test"
        ).one().accepted_at is not None
    assert invitee_client.get(f"/workspace/invitations/{token}").status_code == 404


def test_viewer_cannot_create_workspace_invitation(workspace_client):
    client, _, _ = workspace_client
    response = client.post("/workspace/invitations", data={
        "email": "someone@example.test", "role": "member",
    })
    assert response.status_code == 403
