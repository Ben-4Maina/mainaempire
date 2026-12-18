"""Workspace role permissions with conservative legacy-role compatibility."""

ROLE_LABELS = {
    "owner": "Owner",
    "admin": "Administrator",
    "manager": "Manager",
    "accountant": "Accountant",
    "sales": "Sales Representative",
    "support": "Support Agent",
    "employee": "Employee",
    "viewer": "Read-only Viewer",
    "member": "Member (legacy)",
    "agent": "Support Agent (legacy)",
    "developer": "Developer (legacy)",
}

ROLE_PERMISSIONS = {
    "owner": {"*"},
    # Workspace administrators can operate the workspace but cannot transfer
    # ownership; only the owner can alter membership roles or remove members.
    "admin": {
        "workspace.view", "workspace.manage",
        "crm.read", "crm.write", "sales.read", "sales.write",
        "finance.read", "finance.write", "inventory.read", "inventory.write",
        "automation.read", "automation.write", "support.read", "support.write",
        "analytics.read", "files.read", "files.write",
        "team.view", "team.invite", "team.message", "integrations.read", "integrations.write",
        "tasks.read", "tasks.write",
    },
    "manager": {
        "workspace.view", "crm.read", "crm.write", "sales.read", "sales.write",
        "inventory.read", "inventory.write", "automation.read", "automation.write",
        "support.read", "support.write", "analytics.read", "files.read",
        "team.view", "team.message", "tasks.read", "tasks.write",
    },
    "accountant": {
        "workspace.view", "finance.read", "finance.write", "sales.read",
        "crm.read", "analytics.read", "team.message", "files.read",
    },
    "sales": {
        "workspace.view", "crm.read", "crm.write", "sales.read", "sales.write",
        "tasks.read", "tasks.write", "team.message", "files.read",
    },
    "support": {
        "workspace.view", "support.read", "support.write", "crm.read",
        "tasks.read", "tasks.write", "files.read",
    },
    "employee": {
        "workspace.view", "tasks.read", "tasks.write", "files.read",
    },
    "viewer": {
        "workspace.view", "crm.read", "sales.read", "finance.read",
        "inventory.read", "automation.read", "support.read", "analytics.read",
        "files.read", "team.view", "tasks.read", "integrations.read",
    },
    "member": {
        "workspace.view", "crm.read", "sales.read", "support.read",
        "tasks.read", "tasks.write", "files.read",
    },
    "agent": {"workspace.view", "support.read", "support.write", "team.message", "tasks.read"},
    "developer": {"workspace.view", "integrations.read", "integrations.write", "team.message", "files.read"},
}

ROUTE_PERMISSION_PREFIXES = (
    ("/app/team", "team"),
    ("/app/business-settings", "workspace"),
    ("/app/crm", "crm"),
    ("/app/orders", "sales"),
    ("/app/finance", "finance"),
    ("/app/invoices", "finance"),
    ("/app/expenses", "finance"),
    ("/app/suite/profitpilot", "finance"),
    ("/app/suite/commercepilot", "inventory"),
    ("/app/suite/workflowgenius", "automation"),
    ("/app/automation", "automation"),
    ("/app/suite/supportbot", "support"),
    ("/app/desk", "support"),
    ("/app/analytics", "analytics"),
    ("/app/forecast", "analytics"),
    ("/app/files", "files"),
    ("/app/developer", "integrations"),
)


def role_has_permission(role, permission):
    role_key = str(role or "").strip().lower()
    permissions = ROLE_PERMISSIONS.get(role_key, set())
    return "*" in permissions or str(permission or "") in permissions


def permission_for_route(path, method="GET"):
    """Resolve known workspace routes to read/write permissions."""
    value = str(path or "").rstrip("/") or "/"
    for prefix, resource in ROUTE_PERMISSION_PREFIXES:
        if value == prefix or value.startswith(prefix + "/"):
            write = str(method or "GET").upper() not in ("GET", "HEAD", "OPTIONS")
            # Team invitation is an administrative action; role changes and
            # membership removal are owner-only at their route handlers.
            if resource == "team":
                if write and value == "/app/team":
                    return "team.invite"
                return "team.view"
            if resource == "workspace":
                return "workspace.manage" if write else "workspace.view"
            return resource + (".write" if write else ".read")
    return None


def assignable_roles(actor_role):
    actor = str(actor_role or "").strip().lower()
    choices = ("manager", "accountant", "sales", "support", "employee", "viewer", "admin")
    if actor == "owner":
        return choices
    if actor == "admin":
        return tuple(role for role in choices if role != "admin")
    return ()
