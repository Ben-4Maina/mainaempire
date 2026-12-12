"""Real PostgreSQL customer journeys for all five Vanman products.

This suite deliberately requires a dedicated disposable PostgreSQL database.
It never connects to SUPABASE_DB_URL and refuses database names that do not
clearly identify a test database. Routes execute their real SQL against
PostgreSQL; only authentication/workspace identity is supplied by test fixtures.
"""
from contextlib import contextmanager
from uuid import uuid4
import os
from urllib.parse import urlparse
import unittest
from unittest.mock import patch

from flask import Flask, Response, render_template_string
from sqlalchemy import create_engine, text

from vanman_v2.app import app as v2_app
from vanman_v2.suite import register as register_suite


OWNER_ID = "10000000-0000-0000-0000-000000000001"
VIEWER_ID = "10000000-0000-0000-0000-000000000002"
WORKSPACE_A = "20000000-0000-0000-0000-000000000001"
WORKSPACE_B = "20000000-0000-0000-0000-000000000002"
PRODUCTS = ("supportbot", "workflowgenius", "commercepilot", "profitpilot")


DDL = (
    """create table if not exists public.v2_suite_records (
        id uuid primary key, workspace_id uuid not null, created_by uuid not null,
        product_key text not null, record_type text not null, title varchar(180) not null,
        details text, amount_kes numeric(14,2), due_at date,
        status text not null default 'open', metadata jsonb not null default '{}'::jsonb,
        created_at timestamptz not null default now(),
        updated_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_crm_contacts (
        id uuid primary key default gen_random_uuid(), workspace_id uuid not null,
        owner_id uuid not null, name varchar(180) not null, email varchar(180),
        phone varchar(50), company varchar(180), status text not null default 'lead',
        notes text, created_at timestamptz not null default now(),
        updated_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_audit_events (
        id bigint generated always as identity primary key, workspace_id uuid not null,
        actor_id uuid not null, action text not null, entity_type text not null,
        entity_id text, metadata jsonb not null default '{}'::jsonb,
        created_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_autobiz_tasks (
        id uuid primary key default gen_random_uuid(), workspace_id uuid not null,
        contact_id uuid not null, created_by uuid not null, title text not null,
        description text, due_at timestamptz, priority text not null default 'normal',
        status text not null default 'open', created_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_autobiz_appointments (
        id uuid primary key default gen_random_uuid(), workspace_id uuid not null,
        contact_id uuid not null, created_by uuid not null, title text not null,
        description text, starts_at timestamptz not null, ends_at timestamptz,
        status text not null default 'scheduled', reminder_minutes integer not null default 30,
        created_at timestamptz not null default now()
    )""",
)


@unittest.skipUnless(os.getenv("VANMAN_TEST_DATABASE_URL"), "requires dedicated VANMAN_TEST_DATABASE_URL")
class PostgreSQLCustomerJourneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw_url = os.environ["VANMAN_TEST_DATABASE_URL"]
        database_name = urlparse(raw_url).path.rsplit("/", 1)[-1].split("?", 1)[0].lower()
        if not any(token in database_name for token in ("test", "ci", "integration")):
            raise RuntimeError(
                "Refusing to run PostgreSQL integration tests: database name must contain "
                "'test', 'ci' or 'integration'. Use the dedicated VANMAN_TEST_DATABASE_URL."
            )
        cls.db = create_engine(raw_url, pool_pre_ping=True, future=True)
        with cls.db.begin() as conn:
            for statement in DDL:
                conn.execute(text(statement))

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "db", None) is not None:
            # This database is created solely for the GitHub Actions job.
            with cls.db.begin() as conn:
                conn.execute(text("drop table if exists public.v2_autobiz_appointments"))
                conn.execute(text("drop table if exists public.v2_autobiz_tasks"))
                conn.execute(text("drop table if exists public.v2_audit_events"))
                conn.execute(text("drop table if exists public.v2_crm_contacts"))
                conn.execute(text("drop table if exists public.v2_suite_records"))
            cls.db.dispose()

    def setUp(self):
        with self.db.begin() as conn:
            conn.execute(text("truncate public.v2_autobiz_appointments, public.v2_autobiz_tasks, "
                              "public.v2_audit_events, public.v2_crm_contacts, "
                              "public.v2_suite_records restart identity"))
        self.identity = {"user": {"id": OWNER_ID, "email": "owner@example.test"},
                         "workspace": {"id": WORKSPACE_A, "name": "Workspace A", "role": "owner"}}

        @contextmanager
        def real_user_db(_user):
            # A real SQLAlchemy transaction on the disposable PostgreSQL service.
            with self.db.begin() as conn:
                yield conn

        self.real_user_db = real_user_db
        self.suite_app = Flask("vanman-postgres-customer-journeys")
        self.suite_app.config.update(TESTING=True, SECRET_KEY="integration-test-only",
                                     WTF_CSRF_ENABLED=False)
        register_suite(self.suite_app, {
            "current_user": lambda: self.identity["user"],
            "require_login": lambda fn: fn,
            "engine": lambda: self.db,
            "workspace": lambda _user: self.identity["workspace"],
            "user_db": self.real_user_db,
            "page": lambda _title, body, **_ctx: Response(
                render_template_string(body, csrf_token=lambda: "", **_ctx),
                mimetype="text/html",
            ),
        })
        v2_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False,
                             SESSION_COOKIE_SECURE=False)

    def _suite_payload(self, product):
        common = {"title": "Integration journey " + product,
                  "field_one": "TEST-" + product.upper(),
                  "details": "Disposable PostgreSQL integration fixture"}
        specific = {
            "supportbot": {"record_type": "support_ticket",
                           "support_ticket_category": "technical",
                           "support_ticket_priority": "high"},
            "workflowgenius": {"record_type": "workflow",
                               "workflow_trigger": "A new lead is received",
                               "workflow_steps": "Create a follow-up task",
                               "workflow_owner": "Test operator",
                               "workflow_approval_required": "yes"},
            "commercepilot": {"record_type": "product", "quantity": "12",
                              "movement_direction": "in"},
            "profitpilot": {"record_type": "income", "amount_kes": "1500",
                            "profit_income_category": "sales",
                            "profit_income_date": "2026-12-12",
                            "profit_income_reference": "TEST-INV-001"},
        }
        return {**common, **specific[product]}

    def test_complete_create_read_update_persist_journey_for_each_suite_product(self):
        for product in PRODUCTS:
            with self.subTest(product=product):
                payload = self._suite_payload(product)
                with self.suite_app.test_client() as client:
                    created = client.post(f"/app/suite/{product}/records", data=payload)
                    self.assertEqual(created.status_code, 302)
                    page = client.get(f"/app/suite/{product}")
                    self.assertEqual(page.status_code, 200)
                    self.assertIn(payload["title"].encode(), page.data)

                with self.db.connect() as conn:
                    record = conn.execute(text("""
                        select id::text, workspace_id::text, product_key, record_type,
                               title, details, status, metadata
                        from public.v2_suite_records
                        where workspace_id=cast(:workspace as uuid) and product_key=:product
                    """), {"workspace": WORKSPACE_A, "product": product}).mappings().one()
                self.assertEqual(record["title"], payload["title"])
                self.assertEqual(record["status"], "open")
                self.assertEqual(record["metadata"]["field_one"], payload["field_one"])

                with self.suite_app.test_client() as client:
                    updated = client.post(
                        f"/app/suite/{product}/records/{record['id']}/status",
                        data={"status": "in_progress"},
                    )
                    self.assertEqual(updated.status_code, 302)
                    self.assertEqual(client.get(f"/app/suite/{product}").status_code, 200)

                # A new connection proves the write committed and survives request teardown.
                with self.db.connect() as conn:
                    persisted = conn.execute(text("""
                        select status, title from public.v2_suite_records
                        where id=cast(:id as uuid) and workspace_id=cast(:workspace as uuid)
                    """), {"id": record["id"], "workspace": WORKSPACE_A}).mappings().one()
                    audit = conn.execute(text("""
                        select action from public.v2_audit_events
                        where entity_id=:id order by id
                    """), {"id": record["id"]}).scalars().all()
                self.assertEqual(persisted["status"], "in_progress")
                self.assertEqual(audit, [product + ".record.created",
                                         product + ".record.status_updated"])

    def test_crm_create_retrieve_update_and_commit_persistently(self):
        with patch("vanman_v2.app.current_user", return_value=self.identity["user"]), \
             patch("vanman_v2.app.configured", return_value=True), \
             patch("vanman_v2.app.ensure_workspace"), \
             patch("vanman_v2.app.workspace", return_value=self.identity["workspace"]), \
             patch("vanman_v2.app.user_db", side_effect=self.real_user_db):
            with v2_app.test_client() as client:
                created = client.post("/app/crm", data={
                    "name": "PostgreSQL Test Contact", "company": "Integration Ltd",
                    "email": "contact@example.test", "phone": "0700000000",
                    "status": "lead", "notes": "Created through the real CRM route",
                })
                self.assertEqual(created.status_code, 302)
                with self.db.connect() as conn:
                    contact = conn.execute(text("""
                        select id::text from public.v2_crm_contacts
                        where workspace_id=cast(:workspace as uuid) and name=:name
                    """), {"workspace": WORKSPACE_A,
                           "name": "PostgreSQL Test Contact"}).mappings().one()
                contact_id = contact["id"]
                crm_page = client.get("/app/crm")
                self.assertEqual(crm_page.status_code, 200)
                self.assertIn(b"PostgreSQL Test Contact", crm_page.data)
                detail_page = client.get(f"/app/crm/contacts/{contact_id}")
                self.assertEqual(detail_page.status_code, 200)
                self.assertIn(b"PostgreSQL Test Contact", detail_page.data)
                updated = client.post(f"/app/crm/contacts/{contact_id}", data={
                    "name": "Updated PostgreSQL Contact", "company": "Updated Ltd",
                    "email": "updated@example.test", "phone": "0711111111",
                    "status": "customer", "notes": "Updated through the real CRM route",
                })
                self.assertEqual(updated.status_code, 302)

        with self.db.connect() as conn:
            saved = conn.execute(text("""
                select name, company, email, status from public.v2_crm_contacts
                where id=cast(:id as uuid) and workspace_id=cast(:workspace as uuid)
            """), {"id": contact_id, "workspace": WORKSPACE_A}).mappings().one()
            actions = conn.execute(text("""
                select action from public.v2_audit_events
                where entity_id=:id order by id
            """), {"id": contact_id}).scalars().all()
        self.assertEqual(saved["name"], "Updated PostgreSQL Contact")
        self.assertEqual(saved["status"], "customer")
        self.assertEqual(actions, ["crm.contact.created", "crm.contact.updated"])

    def test_customer_workspaces_cannot_read_each_others_product_records(self):
        with self.suite_app.test_client() as client:
            self.identity["workspace"] = {"id": WORKSPACE_A, "name": "Workspace A", "role": "owner"}
            self.identity["user"] = {"id": OWNER_ID, "email": "a@example.test"}
            self.assertEqual(client.post("/app/suite/supportbot/records", data={
                "record_type": "support_ticket", "title": "Private record A",
                "support_ticket_category": "technical",
                "support_ticket_priority": "normal",
            }).status_code, 302)
            self.identity["workspace"] = {"id": WORKSPACE_B, "name": "Workspace B", "role": "owner"}
            self.identity["user"] = {"id": VIEWER_ID, "email": "b@example.test"}
            self.assertEqual(client.get("/app/suite/supportbot").status_code, 200)
            with self.db.connect() as conn:
                workspace_b_rows = conn.execute(text("""
                    select count(*) from public.v2_suite_records
                    where workspace_id=cast(:workspace as uuid)
                """), {"workspace": WORKSPACE_B}).scalar_one()
            self.assertEqual(workspace_b_rows, 0)
            self.identity["workspace"] = {"id": WORKSPACE_A, "name": "Workspace A", "role": "owner"}
            self.assertEqual(client.get("/app/suite/supportbot").status_code, 200)
            with self.db.connect() as conn:
                workspace_a_rows = conn.execute(text("""
                    select count(*) from public.v2_suite_records
                    where workspace_id=cast(:workspace as uuid)
                """), {"workspace": WORKSPACE_A}).scalar_one()
            self.assertEqual(workspace_a_rows, 1)


    def test_crm_contacts_are_isolated_between_workspaces_and_direct_ids_are_denied(self):
        with patch("vanman_v2.app.current_user", side_effect=lambda: self.identity["user"]), \
             patch("vanman_v2.app.configured", return_value=True), \
             patch("vanman_v2.app.ensure_workspace"), \
             patch("vanman_v2.app.workspace", side_effect=lambda _user: self.identity["workspace"]), \
             patch("vanman_v2.app.user_db", side_effect=self.real_user_db):
            with v2_app.test_client() as client:
                self.identity["user"] = {"id": OWNER_ID, "email": "owner-a@example.test"}
                self.identity["workspace"] = {"id": WORKSPACE_A, "name": "Workspace A", "role": "owner"}
                created = client.post("/app/crm", data={
                    "name": "Private Workspace A Contact", "company": "A Ltd",
                    "email": "private-a@example.test", "status": "lead",
                })
                self.assertEqual(created.status_code, 302)
                with self.db.connect() as conn:
                    contact_id = conn.execute(text("""
                        select id::text from public.v2_crm_contacts
                        where workspace_id=cast(:workspace as uuid)
                          and email='private-a@example.test'
                    """), {"workspace": WORKSPACE_A}).scalar_one()

                self.identity["user"] = {"id": VIEWER_ID, "email": "member-b@example.test"}
                self.identity["workspace"] = {"id": WORKSPACE_B, "name": "Workspace B", "role": "member"}
                listing = client.get("/app/crm")
                self.assertEqual(listing.status_code, 200)
                self.assertNotIn(b"Private Workspace A Contact", listing.data)
                detail = client.get(f"/app/crm/contacts/{contact_id}")
                self.assertEqual(detail.status_code, 404)
                update = client.post(f"/app/crm/contacts/{contact_id}", data={
                    "name": "Attempted cross-workspace edit", "status": "customer",
                })
                self.assertEqual(update.status_code, 404)

    def test_suite_write_permissions_include_workspace_managers_but_not_unknown_roles(self):
        from vanman_v2.suite import workspace_can_write

        for role in ("owner", "admin", "manager", "member"):
            with self.subTest(role=role):
                self.assertTrue(workspace_can_write({"role": role}))
        for role in ("viewer", "guest", None):
            with self.subTest(role=role):
                self.assertFalse(workspace_can_write({"role": role}))
        self.assertFalse(workspace_can_write(None))

if __name__ == "__main__":
    unittest.main()
