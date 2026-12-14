import unittest

from vanman_v2.role_permissions import (
    ROLE_LABELS,
    assignable_roles,
    permission_for_route,
    role_has_permission,
)


class WorkspaceRolePermissionTests(unittest.TestCase):
    def test_owner_and_administrator_have_distinct_privileges(self):
        self.assertTrue(role_has_permission("owner", "team.roles.manage"))
        self.assertTrue(role_has_permission("admin", "finance.write"))
        self.assertFalse(role_has_permission("admin", "team.roles.manage"))

    def test_accountant_can_manage_finance_without_admin_rights(self):
        self.assertTrue(role_has_permission("accountant", "finance.read"))
        self.assertTrue(role_has_permission("accountant", "finance.write"))
        self.assertFalse(role_has_permission("accountant", "workspace.manage"))
        self.assertFalse(role_has_permission("accountant", "team.invite"))

    def test_sales_and_support_roles_are_scoped(self):
        self.assertTrue(role_has_permission("sales", "crm.write"))
        self.assertTrue(role_has_permission("sales", "sales.write"))
        self.assertFalse(role_has_permission("sales", "finance.read"))
        self.assertTrue(role_has_permission("support", "support.write"))
        self.assertFalse(role_has_permission("support", "finance.read"))

    def test_viewer_is_read_only_and_unknown_roles_fail_closed(self):
        self.assertTrue(role_has_permission("viewer", "crm.read"))
        self.assertFalse(role_has_permission("viewer", "crm.write"))
        self.assertFalse(role_has_permission("unknown", "crm.read"))

    def test_route_permissions_distinguish_read_and_write(self):
        self.assertEqual(permission_for_route("/app/crm/contacts", "GET"), "crm.read")
        self.assertEqual(permission_for_route("/app/crm/contacts", "POST"), "crm.write")
        self.assertEqual(permission_for_route("/app/team", "POST"), "team.invite")
        self.assertEqual(permission_for_route("/app/team/switch", "POST"), "team.view")
        self.assertEqual(permission_for_route("/app/business-settings", "GET"), "workspace.view")
        self.assertEqual(permission_for_route("/app/business-settings", "POST"), "workspace.manage")
        self.assertEqual(permission_for_route("/app/suite/profitpilot", "GET"), "finance.read")
        self.assertIsNone(permission_for_route("/app/account/export", "GET"))

    def test_only_owner_can_assign_administrator_role(self):
        self.assertIn("admin", assignable_roles("owner"))
        self.assertNotIn("admin", assignable_roles("admin"))
        self.assertEqual(assignable_roles("manager"), ())

    def test_every_new_role_has_a_display_label(self):
        for role in ("owner", "admin", "manager", "accountant", "sales", "support", "employee", "viewer"):
            self.assertTrue(ROLE_LABELS[role])


if __name__ == "__main__":
    unittest.main()
