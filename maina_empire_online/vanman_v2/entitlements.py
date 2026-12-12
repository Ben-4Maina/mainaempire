"""Pure helpers for workspace-tier product entitlement policy."""

PRODUCT_ROUTE_ENTITLEMENTS = {
    "crm": "crm",
    "workflowgenius": "workflowgenius-ai",
    "commercepilot": "commercepilot-ai",
    "supportbot": "supportbot-ai",
    "profitpilot": "profitpilot-ai",
}

WORKSPACE_BILLING_ACCESS_STATES = frozenset({"active", "past_due", "non_renewing"})


def workspace_billing_grants_access(status, current_period_valid, grace_period_valid):
    """Return whether a workspace billing state grants product access right now."""
    state = str(status or "").strip().lower()
    if state == "active":
        return bool(current_period_valid)
    if state == "past_due":
        return bool(grace_period_valid)
    if state == "non_renewing":
        return bool(current_period_valid)
    return False


def product_key_for_suite_path(path):
    """Resolve only the four suite product routes; return None for unknown routes."""
    parts = str(path or "").strip("/").split("/")
    if len(parts) < 3 or parts[:2] != ["app", "suite"]:
        return None
    return PRODUCT_ROUTE_ENTITLEMENTS.get(parts[2])
