"""Regression tests for multi-organisation workspaces and read-only viewer access."""
import pytest

from app import app, db, limiter, CustomerAccount
from saas_workspace import (
    Workspace, WorkspaceMembership, CRMContact, WorkspaceDocument,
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
