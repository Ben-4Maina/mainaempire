"""PostgreSQL-backed tests for workspace-tier Paystack webhook lifecycle events."""
import os
from urllib.parse import urlparse
import unittest
from uuid import UUID
from unittest.mock import patch

from sqlalchemy import create_engine, text

from vanman_v2.app import app as v2_app


WORKSPACE = "30000000-0000-0000-0000-000000000001"
REFERENCE = "VWS-RECURRING-TEST-001"
SUBSCRIPTION_CODE = "SUB_TEST_RECURRING_001"


DDL = (
    """create table if not exists public.v2_workspaces (
        id uuid primary key, plan_key text not null default 'starter',
        updated_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_workspace_billing_checkouts (
        id uuid primary key default gen_random_uuid(),
        provider_reference text not null unique, workspace_id uuid not null,
        plan_key text not null, amount_kes numeric(12,2) not null,
        status text not null default 'initiated', customer_email text not null,
        paystack_plan_code text not null, paid_at timestamptz,
        created_at timestamptz not null default now(),
        updated_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_workspace_billing_subscriptions (
        id uuid primary key default gen_random_uuid(),
        workspace_id uuid not null unique, plan_key text not null,
        status text not null default 'pending', amount_kes numeric(12,2) not null,
        currency text not null default 'KES', customer_email text not null,
        paystack_customer_code text, paystack_subscription_code text,
        current_period_start timestamptz, current_period_end timestamptz,
        grace_ends_at timestamptz, cancel_at_period_end boolean not null default false,
        last_invoice_code text, last_payment_reference text,
        created_at timestamptz not null default now(),
        updated_at timestamptz not null default now()
    )""",
    """create table if not exists public.v2_webhook_events (
        id bigint generated always as identity primary key,
        provider text not null, event_id text not null, event_type text not null,
        payload jsonb not null, signature_verified boolean not null,
        processed_at timestamptz, unique(provider,event_id)
    )""",
)


@unittest.skipUnless(os.getenv("VANMAN_TEST_DATABASE_URL"), "requires dedicated VANMAN_TEST_DATABASE_URL")
class WorkspaceBillingWebhookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw_url = os.environ["VANMAN_TEST_DATABASE_URL"]
        database_name = urlparse(raw_url).path.rsplit("/", 1)[-1].split("?", 1)[0].lower()
        if not any(token in database_name for token in ("test", "ci", "integration")):
            raise RuntimeError("Refusing webhook integration tests outside a disposable test database.")
        cls.db = create_engine(raw_url, pool_pre_ping=True, future=True)
        with cls.db.begin() as conn:
            for statement in DDL:
                conn.execute(text(statement))

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "db", None) is not None:
            with cls.db.begin() as conn:
                conn.execute(text("drop table if exists public.v2_webhook_events"))
                conn.execute(text("drop table if exists public.v2_workspace_billing_subscriptions"))
                conn.execute(text("drop table if exists public.v2_workspace_billing_checkouts"))
                conn.execute(text("drop table if exists public.v2_workspaces"))
            cls.db.dispose()

    def setUp(self):
        with self.db.begin() as conn:
            conn.execute(text("delete from public.v2_webhook_events"))
            conn.execute(text("delete from public.v2_workspace_billing_subscriptions"))
            conn.execute(text("delete from public.v2_workspace_billing_checkouts"))
            conn.execute(text("delete from public.v2_workspaces"))
            conn.execute(text("""
                insert into public.v2_workspaces(id,plan_key)
                values(cast(:w as uuid),'starter')
            """), {"w": WORKSPACE})
            conn.execute(text("""
                insert into public.v2_workspace_billing_checkouts
                  (provider_reference,workspace_id,plan_key,amount_kes,status,customer_email,paystack_plan_code)
                values(:r,cast(:w as uuid),'growth',2500,'pending','billing@example.test','PLN_TEST')
            """), {"r": REFERENCE, "w": WORKSPACE})

    def _post(self, event, data):
        with patch("vanman_v2.app.engine", return_value=self.db), \
             patch("vanman_v2.app.valid_signature", return_value=True):
            with v2_app.test_client() as client:
                return client.post("/webhooks/paystack", json={"event": event, "data": data})

    def test_initial_charge_activates_plan_only_for_matching_successful_kes_payment(self):
        response = self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"customer_code": "CUS_TEST_001", "email": "billing@example.test"},
        })
        self.assertEqual(response.status_code, 200)
        with self.db.connect() as conn:
            checkout = conn.execute(text("""
                select status,paid_at from public.v2_workspace_billing_checkouts
                where provider_reference=:r
            """), {"r": REFERENCE}).mappings().one()
            subscription = conn.execute(text("""
                select plan_key,status,amount_kes,paystack_subscription_code,
                       last_payment_reference,current_period_end
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).mappings().one()
            plan_key = conn.execute(text("""
                select plan_key from public.v2_workspaces where id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        self.assertEqual(checkout["status"], "paid")
        self.assertIsNotNone(checkout["paid_at"])
        self.assertEqual(subscription["plan_key"], "growth")
        self.assertEqual(subscription["status"], "active")
        self.assertEqual(subscription["paystack_subscription_code"], SUBSCRIPTION_CODE)
        self.assertEqual(subscription["last_payment_reference"], REFERENCE)
        self.assertIsNotNone(subscription["current_period_end"])
        self.assertEqual(plan_key, "growth")

    def test_duplicate_initial_charge_is_idempotent(self):
        payload = {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"customer_code": "CUS_TEST_001", "email": "billing@example.test"},
        }
        first = self._post("charge.success", payload)
        second = self._post("charge.success", payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.get_json().get("duplicate"))

    def test_amount_mismatch_does_not_activate_workspace_plan(self):
        response = self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 100,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        self.assertEqual(response.status_code, 400)
        with self.db.connect() as conn:
            checkout_status = conn.execute(text("""
                select status from public.v2_workspace_billing_checkouts where provider_reference=:r
            """), {"r": REFERENCE}).scalar_one()
            billing_count = conn.execute(text("select count(*) from public.v2_workspace_billing_subscriptions")).scalar_one()
        self.assertEqual(checkout_status, "pending")
        self.assertEqual(billing_count, 0)

    def test_invoice_update_alone_does_not_restore_access_after_failed_payment(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        failed = self._post("invoice.payment_failed", {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE}, "invoice_code": "INV-FAILED-1"
        })
        self.assertEqual(failed.status_code, 200)
        invoice = self._post("invoice.update", {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "status": "success", "invoice_code": "INV-PAID-2",
        })
        self.assertEqual(invoice.status_code, 200)
        with self.db.connect() as conn:
            state = conn.execute(text("""
                select status,grace_ends_at,last_invoice_code,last_payment_reference
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).mappings().one()
        self.assertEqual(state["status"], "past_due")
        self.assertIsNotNone(state["grace_ends_at"])
        self.assertEqual(state["last_invoice_code"], "INV-PAID-2")
        self.assertEqual(state["last_payment_reference"], REFERENCE)

    def test_duplicate_failed_invoice_does_not_restart_grace_period(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        payload = {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "invoice_code": "INV-FAILED-DUPLICATE",
        }
        first = self._post("invoice.payment_failed", payload)
        with self.db.connect() as conn:
            first_grace_end = conn.execute(text("""
                select grace_ends_at from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        second = self._post("invoice.payment_failed", payload)
        with self.db.connect() as conn:
            second_grace_end = conn.execute(text("""
                select grace_ends_at from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.get_json().get("duplicate"))
        self.assertEqual(second_grace_end, first_grace_end)

    def test_successful_recurring_charge_recovers_grace_and_extends_paid_period(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        with self.db.connect() as conn:
            before = conn.execute(text("""
                select current_period_end from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        self._post("invoice.payment_failed", {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE}, "invoice_code": "INV-FAILED-1"
        })
        renewal = self._post("charge.success", {
            "reference": "PAYSTACK-RENEWAL-001", "currency": "KES", "status": "success",
            "amount": 250000, "subscription": {"subscription_code": SUBSCRIPTION_CODE},
        })
        self.assertEqual(renewal.status_code, 200)
        self.assertTrue(renewal.get_json().get("workspace_subscription_renewed"))
        with self.db.connect() as conn:
            state = conn.execute(text("""
                select status,grace_ends_at,current_period_end,last_payment_reference
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).mappings().one()
        self.assertEqual(state["status"], "active")
        self.assertIsNone(state["grace_ends_at"])
        self.assertGreater(state["current_period_end"], before)
        self.assertEqual(state["last_payment_reference"], "PAYSTACK-RENEWAL-001")

    def test_duplicate_recurring_charge_does_not_extend_paid_period_twice(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        payload = {
            "reference": "PAYSTACK-RENEWAL-DUP-001", "currency": "KES", "status": "success",
            "amount": 250000, "subscription": {"subscription_code": SUBSCRIPTION_CODE},
        }
        first = self._post("charge.success", payload)
        with self.db.connect() as conn:
            after_first = conn.execute(text("""
                select current_period_end from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        second = self._post("charge.success", payload)
        with self.db.connect() as conn:
            after_second = conn.execute(text("""
                select current_period_end from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        self.assertEqual(first.status_code, 200)
        self.assertTrue(first.get_json().get("workspace_subscription_renewed"))
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.get_json().get("duplicate"))
        self.assertEqual(after_second, after_first)

    def test_recurring_charge_amount_mismatch_does_not_extend_access(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        with self.db.connect() as conn:
            before = conn.execute(text("""
                select current_period_end from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        response = self._post("charge.success", {
            "reference": "PAYSTACK-RENEWAL-WRONG-AMOUNT", "currency": "KES",
            "status": "success", "amount": 100,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
        })
        self.assertEqual(response.status_code, 400)
        with self.db.connect() as conn:
            state = conn.execute(text("""
                select status,current_period_end,last_payment_reference
                from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).mappings().one()
        self.assertEqual(state["status"], "active")
        self.assertEqual(state["current_period_end"], before)
        self.assertEqual(state["last_payment_reference"], REFERENCE)

    def test_nonrenewal_and_disable_update_subscription_and_workspace_plan(self):
        self._post("charge.success", {
            "reference": REFERENCE, "currency": "KES", "status": "success", "amount": 250000,
            "subscription": {"subscription_code": SUBSCRIPTION_CODE},
            "customer": {"email": "billing@example.test"},
        })
        nonrenew = self._post("subscription.not_renew", {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE}
        })
        self.assertEqual(nonrenew.status_code, 200)
        with self.db.connect() as conn:
            state = conn.execute(text("""
                select status,cancel_at_period_end from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).mappings().one()
        self.assertEqual(state["status"], "non_renewing")
        self.assertTrue(state["cancel_at_period_end"])

        disabled = self._post("subscription.disable", {
            "subscription": {"subscription_code": SUBSCRIPTION_CODE}
        })
        self.assertEqual(disabled.status_code, 200)
        with self.db.connect() as conn:
            status = conn.execute(text("""
                select status from public.v2_workspace_billing_subscriptions
                where workspace_id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
            plan = conn.execute(text("""
                select plan_key from public.v2_workspaces where id=cast(:w as uuid)
            """), {"w": WORKSPACE}).scalar_one()
        self.assertEqual(status, "cancelled")
        self.assertEqual(plan, "starter")


if __name__ == "__main__":
    unittest.main()
