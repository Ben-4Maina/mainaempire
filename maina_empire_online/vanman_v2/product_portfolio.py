"""The approved five-product Vanman catalogue.

This is the sole active portfolio register. It describes release scope, not a
claim that every feature or external integration is production-complete.
"""
PRODUCT_PORTFOLIO = [
    {"division": "Vanman Products", "name": "Vanman CRM", "slug": "vanman-crm",
     "priority": "launch", "status": "active-catalogue", "delivery": "shared-platform-module"},
    {"division": "Vanman Products", "name": "WorkflowGenius", "slug": "workflowgenius",
     "priority": "launch", "status": "active-catalogue", "delivery": "shared-platform-module"},
    {"division": "Vanman Products", "name": "CommercePilot", "slug": "commercepilot",
     "priority": "launch", "status": "active-catalogue", "delivery": "shared-platform-module"},
    {"division": "Vanman Products", "name": "SupportBot", "slug": "supportbot",
     "priority": "launch", "status": "active-catalogue", "delivery": "shared-platform-module"},
    {"division": "Vanman Products", "name": "ProfitPilot", "slug": "profitpilot",
     "priority": "launch", "status": "active-catalogue", "delivery": "shared-platform-module"},
]

def products_by_division():
    grouped = {}
    for product in PRODUCT_PORTFOLIO:
        grouped.setdefault(product["division"], []).append(product.copy())
    return grouped

def portfolio_summary():
    return {
        "divisions": len({p["division"] for p in PRODUCT_PORTFOLIO}),
        "products": len(PRODUCT_PORTFOLIO),
        "active": sum(p["status"] == "active-catalogue" for p in PRODUCT_PORTFOLIO),
    }
