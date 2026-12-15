import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone

from vanman_v2.approvals import (
    ALLOWED_ACTIONS, ApprovalError, decide_status, validate_idempotent_replay, validate_request,
)


class ApprovalValidationTests(unittest.TestCase):
    def test_all_high_impact_action_types_are_explicitly_allowlisted(self):
        self.assertEqual(len(ALLOWED_ACTIONS), 9)
        self.assertIn("payment_refund", ALLOWED_ACTIONS)
        self.assertIn("production_migration", ALLOWED_ACTIONS)

    def test_valid_request_is_normalized_and_json_encoded(self):
        action, actor, key, encoded, hours = validate_request(
            "payout", {"amount_kes": 500, "currency": "KES"},
            "owner-1", "payout:invoice-10", 48,
        )
        self.assertEqual((action, actor, key, hours), ("payout", "owner-1", "payout:invoice-10", 48))
        self.assertIn('"amount_kes":500', encoded)

    def test_unknown_action_is_rejected(self):
        with self.assertRaises(ApprovalError):
            validate_request("send_all_emails", {}, "owner", "key")

    def test_payload_must_be_small_json_object(self):
        with self.assertRaises(ApprovalError):
            validate_request("payout", ["not", "an", "object"], "owner", "key")
        with self.assertRaises(ApprovalError):
            validate_request("payout", {"text": "x" * 17000}, "owner", "key")

    def test_idempotent_replay_returns_same_request_only_for_same_payload(self):
        existing = {
            "id": "approval-1", "status": "pending", "action_type": "payout",
            "payload": {"amount_kes": 500}, "requested_by": "owner-1",
        }
        replay = validate_idempotent_replay(
            existing, "payout", {"amount_kes": 500}, "owner-1"
        )
        self.assertEqual(replay["id"], "approval-1")
        with self.assertRaisesRegex(ApprovalError, "different request"):
            validate_idempotent_replay(
                existing, "payout", {"amount_kes": 900}, "owner-1"
            )
        with self.assertRaisesRegex(ApprovalError, "different request"):
            validate_idempotent_replay(
                existing, "payment_refund", {"amount_kes": 500}, "owner-1"
            )
        with self.assertRaisesRegex(ApprovalError, "different request"):
            validate_idempotent_replay(
                existing, "payout", {"amount_kes": 500}, "another-user"
            )

    def test_expiry_bounds_are_enforced(self):
        for hours in (0, 169, -1):
            with self.subTest(hours=hours), self.assertRaises(ApprovalError):
                validate_request("payout", {}, "owner", "key", hours)

    def test_only_authorized_owner_or_admin_can_decide(self):
        with self.assertRaisesRegex(ApprovalError, "authorized"):
            decide_status("pending", "approved", None, authorized=False)

    def test_pending_request_can_be_approved_or_rejected(self):
        self.assertEqual(decide_status("pending", "approved", None, authorized=True), "approved")
        self.assertEqual(decide_status("pending", "rejected", None, authorized=True), "rejected")

    def test_requester_cannot_approve_own_request(self):
        with self.assertRaisesRegex(ApprovalError, "own request"):
            decide_status("pending", "approved", None, authorized=True,
                          requested_by="same-user", reviewer_id="same-user")

    def test_already_decided_or_expired_requests_cannot_be_reused(self):
        with self.assertRaises(ApprovalError):
            decide_status("approved", "rejected", None, authorized=True)
        expired = datetime.now(timezone.utc) - timedelta(minutes=1)
        with self.assertRaisesRegex(ApprovalError, "expired"):
            decide_status("pending", "approved", expired, authorized=True)

    def test_migration_creates_workspace_scoped_table_and_restricts_decisions(self):
        migration = Path("vanman_v2/migrations/202612150001_approval_requests.sql").read_text()
        self.assertIn("create table if not exists public.v2_approval_requests", migration)
        self.assertIn("unique (workspace_id, idempotency_key)", migration)
        self.assertIn("alter table public.v2_approval_requests enable row level security", migration)
        self.assertIn("m.role in ('owner','admin')", migration)
        self.assertIn("reviewed_by = (select auth.uid())::text", migration)
        self.assertIn("status in ('approved','rejected')", migration)
        self.assertIn("requested_by = (select auth.uid())::text", migration)
        self.assertIn("grant update (status, reviewed_by, reviewed_at)", migration)
        self.assertIn("revoke all on public.v2_approval_requests from anon", migration)


if __name__ == "__main__":
    unittest.main()
