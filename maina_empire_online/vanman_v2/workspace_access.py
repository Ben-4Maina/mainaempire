"""Workspace-plan access policy shared by the request gate and dashboard."""
PLAN_ORDER = ("starter", "growth", "scale", "enterprise")

# These routes are deliberately available without a workspace plan so customers
# can sign in, renew, secure their account, and export their own business data.
UNPAID_CUSTOMER_ROUTES = (
    "/app/plan",
    "/app/account",
    "/app/developer/keys",
)

# Individually purchased product subscriptions remain valid for their own
# product routes. They do not grant the customer the general workspace dashboard.
PRODUCT_SCOPED_PREFIXES = (
    "/app/crm",
    "/app/desk",
    "/app/analytics",
    "/app/forecast",
    "/app/developer",
    "/app/files",
    "/app/suite/",
)


def route_exempt_from_workspace_plan(path):
    value = str(path or "").rstrip("/") or "/"
    if any(value == prefix or value.startswith(prefix + "/")
           for prefix in UNPAID_CUSTOMER_ROUTES):
        return True
    return any(value == prefix or value.startswith(prefix + "/")
               for prefix in PRODUCT_SCOPED_PREFIXES)


def workspace_billing_is_valid(status, period_valid, grace_valid):
    """Fail closed unless a verified workspace plan is in its paid/grace period."""
    state = str(status or "").strip().lower()
    if state in ("active", "non_renewing"):
        return bool(period_valid)
    if state == "past_due":
        return bool(grace_valid)
    return False


def plan_includes(required_plan, active_plan):
    required = str(required_plan or "").strip().lower()
    active = str(active_plan or "").strip().lower()
    if required not in PLAN_ORDER or active not in PLAN_ORDER:
        return False
    return PLAN_ORDER.index(active) >= PLAN_ORDER.index(required)


def dashboard_modules_for_plan(plan_key):
    """Describe the customer navigation without advertising unfinished features."""
    modules = (
        ("crm", "CRM & Sales", "starter", "Customer records, leads and sales pipeline", "/crm"),
        ("finance", "Finance", "starter", "Income, expenses and financial records", "/suite/profitpilot"),
        ("inventory", "Inventory & Operations", "growth", "Products, stock and operational records", "/suite/commercepilot"),
        ("automation", "AI & Automation", "growth", "Workflow templates and process automation", "/suite/workflowgenius"),
        ("support", "Customer Support", "growth", "Support tickets and service knowledge", "/suite/supportbot"),
        ("analytics", "Analytics", "growth", "Business insights and financial dashboards", "/app/analytics/business-insights"),
        ("connect", "Connect & Developer", "scale", "API credentials and connected systems", "/app/developer/keys"),
    )
    active = str(plan_key or "").strip().lower()
    result = []
    for key, label, minimum, description, href in modules:
        included = plan_includes(minimum, active)
        result.append({
            "key": key, "label": label, "minimum_plan": minimum,
            "description": description, "href": href, "included": included,
        })
    return result
