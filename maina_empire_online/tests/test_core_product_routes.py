"""Route-level workflow tests for Vanman's five focused products.

These tests use a fake SQL connection and never touch production customer data.
They exercise authentication gates, request validation, record creation and
audit-event emission for CRM and the four record-based product workspaces.
"""
from contextlib import ExitStack, contextmanager
from functools import wraps
import unittest
from unittest.mock import patch

from flask import Flask, Response, abort
from vanman_v2.app import app as v2_app
from vanman_v2.suite import register as register_suite


TEST_USER = {"id": "00000000-0000-0000-0000-000000000002", "email": "owner@example.test"}
TEST_WORKSPACE = {"id": "00000000-0000-0000-0000-000000000001", "name": "Test workspace", "role": "owner"}


class FakeResult:
    def __init__(self, value=None, row=None, rows=None):
        self.value = value
        self.row = row
        self.rows = rows or []

    def scalar_one(self):
        return self.value or "00000000-0000-0000-0000-000000000003"

    def first(self):
        return self.row

    def mappings(self):
        return self

    def __iter__(self):
        return iter(self.rows)


class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params=None):
        sql = str(statement)
        self.calls.append((sql, params or {}))
        if "from public.v2_products where active=true" in sql:
            return FakeResult(rows=[
                {"id": "p1", "slug": "crm", "name": "Vanman CRM", "category": "SaaS", "summary": "CRM", "price_kes": 1500},
                {"id": "p2", "slug": "workflowgenius-ai", "name": "WorkflowGenius", "category": "SaaS", "summary": "Workflows", "price_kes": 3000},
                {"id": "p3", "slug": "commercepilot-ai", "name": "CommercePilot", "category": "SaaS", "summary": "Commerce", "price_kes": 3000},
                {"id": "p4", "slug": "supportbot-ai", "name": "SupportBot", "category": "SaaS", "summary": "Support", "price_kes": 2500},
                {"id": "p5", "slug": "profitpilot-ai", "name": "ProfitPilot", "category": "SaaS", "summary": "Finance", "price_kes": 1800},
            ])
        if "select record_type, metadata" in sql:
            return FakeResult(rows=[])
        if "select id::text, record_type, status, metadata" in sql:
            return FakeResult(row={
                "id": "00000000-0000-0000-0000-000000000003",
                "record_type": "workflow",
                "status": "open",
                "metadata": {},
            })
        return FakeResult()


class CoreProductRouteTests(unittest.TestCase):
    def setUp(self):
        v2_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False)
        self.connection = FakeConnection()
        self.stack = ExitStack()
        self.stack.enter_context(patch("vanman_v2.app.current_user", return_value=TEST_USER))
        self.stack.enter_context(patch("vanman_v2.app.configured", return_value=True))
        self.stack.enter_context(patch("vanman_v2.app.ensure_workspace"))
        self.stack.enter_context(patch("vanman_v2.app.workspace", return_value=TEST_WORKSPACE))

        @contextmanager
        def fake_user_db(_user):
            yield self.connection

        self.stack.enter_context(patch("vanman_v2.app.user_db", side_effect=fake_user_db))

        def suite_require_login(fn):
            @wraps(fn)
            def wrapped(*args, **kwargs):
                if not TEST_USER:
                    abort(401)
                return fn(*args, **kwargs)
            return wrapped

        self.suite_app = Flask("vanman-suite-route-tests")
        self.suite_app.config.update(TESTING=True, SECRET_KEY="test-only", WTF_CSRF_ENABLED=False)
        register_suite(self.suite_app, {
            "current_user": lambda: TEST_USER,
            "require_login": suite_require_login,
            "engine": lambda: None,
            "workspace": lambda _user: TEST_WORKSPACE,
            "user_db": fake_user_db,
            "page": lambda _title, body, **_ctx: Response(body, mimetype="text/html"),
        })

    def tearDown(self):
        self.stack.close()

    def test_customer_catalogue_shows_only_the_five_approved_products(self):
        with v2_app.test_client() as client:
            response = client.get("/app/products")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        expected = ("Vanman CRM", "WorkflowGenius", "CommercePilot", "SupportBot", "ProfitPilot")
        for name in expected:
            self.assertIn(name, body)
        self.assertEqual(body.count("<article class=card data-product-card"), 5)
        sql = next(sql for sql, _params in self.connection.calls if "from public.v2_products where active=true" in sql)
        for slug in ("crm", "workflowgenius-ai", "commercepilot-ai", "supportbot-ai", "profitpilot-ai"):
            self.assertIn(slug, sql)
        self.assertNotIn("leadgenius-ai", sql)
        self.assertNotIn("maina-ai-business-profile", sql)

    def _post_suite_record(self, slug, data):
        with self.suite_app.test_client() as client:
            return client.post(f"/app/suite/{slug}/records", data=data, follow_redirects=False)

    def _audit_actions(self):
        return [
            params.get("action")
            for sql, params in self.connection.calls
            if "insert into public.v2_audit_events" in sql
        ]

    def test_workflowgenius_record_creation_emits_audit_event(self):
        response = self._post_suite_record("workflowgenius", {
            "record_type": "workflow", "title": "New lead follow-up",
            "field_one": "Lead intake", "details": "Create a follow-up task",
            "workflow_trigger": "New lead received",
            "workflow_steps": "Create a follow-up task",
            "workflow_owner": "Sales team",
            "workflow_approval_required": "yes",
        })
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("insert into public.v2_suite_records", sql)
        self.assertIn("workflowgenius.record.created", self._audit_actions())

    def test_profitpilot_income_creation_emits_audit_event(self):
        response = self._post_suite_record("profitpilot", {
            "record_type": "income", "title": "December service income",
            "field_one": "Customer invoice", "details": "Recorded service income",
            "amount_kes": "1500", "profit_income_category": "sales",
            "profit_income_date": "2026-12-11",
            "profit_income_reference": "INV-TEST-001",
        })
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("profitpilot.record.created", self._audit_actions())

    def test_supportbot_ticket_creation_emits_audit_event(self):
        response = self._post_suite_record("supportbot", {
            "record_type": "support_ticket", "title": "Login issue",
            "field_one": "Customer report", "details": "Customer cannot sign in.",
            "support_ticket_category": "technical",
            "support_ticket_priority": "high",
        })
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("supportbot.record.created", self._audit_actions())

    def test_commercepilot_product_creation_emits_audit_event(self):
        response = self._post_suite_record("commercepilot", {
            "record_type": "product", "title": "Test stock item",
            "field_one": "SKU-TEST-01", "details": "Opening stock",
            "quantity": "10", "movement_direction": "in",
        })
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("commercepilot.record.created", self._audit_actions())

    def test_crm_contact_creation_emits_audit_event(self):
        with v2_app.test_client() as client:
            response = client.post("/app/crm", data={
                "name": "Test Customer", "company": "Test Ltd",
                "email": "customer@example.test", "phone": "0712345678",
                "status": "lead", "notes": "Follow up",
            }, follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("crm.contact.created", sql)
        self.assertIn("insert into public.v2_audit_events", sql)

    def test_crm_viewer_cannot_create_contact(self):
        with patch("vanman_v2.app.workspace", return_value={**TEST_WORKSPACE, "role": "viewer"}):
            with v2_app.test_client() as client:
                response = client.post("/app/crm", data={"name": "Blocked Viewer"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.connection.calls, [])

    def test_product_viewer_cannot_create_records(self):
        # Register a second, isolated route app with viewer membership so
        # the suite's closure-bound workspace helper returns read-only role.
        viewer_app = Flask("vanman-suite-viewer-tests")
        viewer_app.config.update(TESTING=True, SECRET_KEY="test-only", WTF_CSRF_ENABLED=False)
        def suite_require_login(fn):
            @wraps(fn)
            def wrapped(*args, **kwargs):
                return fn(*args, **kwargs)
            return wrapped
        from vanman_v2.suite import register as register_viewer_suite
        register_viewer_suite(viewer_app, {
            "current_user": lambda: TEST_USER,
            "require_login": suite_require_login,
            "engine": lambda: None,
            "workspace": lambda _user: {**TEST_WORKSPACE, "role": "viewer"},
            "user_db": lambda _user: self._unused_context(),
            "page": lambda _title, body, **_ctx: Response(body, mimetype="text/html"),
        })
        with viewer_app.test_client() as client:
            response = client.post("/app/suite/workflowgenius/records", data={
                "record_type": "workflow", "title": "Blocked",
            })
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.connection.calls, [])

    @contextmanager
    def _unused_context(self):
        yield self.connection

    def test_product_status_update_emits_audit_event(self):
        with self.suite_app.test_client() as client:
            response = client.post(
                "/app/suite/workflowgenius/records/00000000-0000-0000-0000-000000000003/status",
                data={"status": "in_progress"},
            )
        self.assertEqual(response.status_code, 302)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("update public.v2_suite_records", sql)
        self.assertIn("workflowgenius.record.status_updated", self._audit_actions())

    def test_supportbot_reads_only_approved_knowledge_records(self):
        with self.suite_app.test_client() as client:
            response = client.post("/app/suite/supportbot/ask", data={"question": "What is the policy?"})
        self.assertEqual(response.status_code, 200)
        sql = "\n".join(call[0] for call in self.connection.calls)
        self.assertIn("metadata->>'support_knowledge_review'='approved'", sql)


if __name__ == "__main__":
    unittest.main()
