"""Vanman Business OS workspace subscription catalogue.

This module defines the workspace-tier prices and feature packaging. Workspace
plan checkout and recurring Paystack billing are implemented in features.py
and verified through signed webhooks in app.py. Legacy individual-product
subscriptions remain separate entitlements and do not unlock the full workspace.
"""

PLAN_ORDER = ("starter", "growth", "scale", "enterprise")

PRODUCTS = {
    "crm": {
        "name": "Vanman CRM",
        "starter": ["Customer and company records", "Lead and deal pipeline", "Follow-up tracking"],
        "growth": ["Appointment scheduling", "Deal activity history", "Team-owned follow-ups"],
        "scale": ["Advanced pipeline reporting", "Workspace-wide sales visibility", "Developer API access (with Connect entitlement)"],
        "enterprise": ["Custom sales process design", "Custom reporting requirements"],
    },
    "workflowgenius": {
        "name": "WorkflowGenius",
        "starter": ["Workflow templates", "Manual workflow runs", "Approval-step records"],
        "growth": ["Assigned workflow owners", "Reviewer hand-offs", "Run status tracking"],
        "scale": ["Cross-team workflow governance", "Integration-led workflow design"],
        "enterprise": ["Custom workflow architecture", "Enterprise implementation planning"],
    },
    "commercepilot": {
        "name": "CommercePilot",
        "starter": ["Product and SKU records", "Stock-in and stock-out ledger", "Order reservations"],
        "growth": ["Stock movement history", "Order cancellation and stock restoration", "Operational exception tracking"],
        "scale": ["Multi-team inventory operations", "Integration-ready commerce records"],
        "enterprise": ["Custom commerce processes", "Custom integration planning"],
    },
    "supportbot": {
        "name": "SupportBot",
        "starter": ["Support ticket records", "Knowledge-source records", "Human hand-off tracking"],
        "growth": ["Ticket priority and category management", "Knowledge review workflow", "Support activity history"],
        "scale": ["Team support operations", "Advanced support reporting"],
        "enterprise": ["Custom support workflows", "Agreed service-level objectives"],
    },
    "profitpilot": {
        "name": "ProfitPilot",
        "starter": ["Income and expense records", "Cash-flow notes", "Assumption-based forecasts"],
        "growth": ["Receipt and invoice references", "Period-based financial review", "Forecast scenario notes"],
        "scale": ["Consolidated performance views", "Advanced management reporting"],
        "enterprise": ["Custom management reporting", "Finance-process onboarding"],
    },
}

PLANS = {
    "starter": {
        "key": "starter", "name": "Starter", "price_kes": 1000,
        "billing": "per workspace / month", "position": "Essential business operations",
        "description": "A practical starting point for a small business bringing its core records into one workspace.",
        "shared": ["One Vanman workspace", "Workspace-scoped customer data", "Owner and member access", "Core activity and audit records", "Secure sign-in and payment history"],
        "highlights": ["Core capabilities across all five products", "Central customer and operational records", "Simple workflow and approval tracking"],
    },
    "growth": {
        "key": "growth", "name": "Growth", "price_kes": 2500,
        "billing": "per workspace / month", "position": "For growing teams",
        "description": "More collaboration, stronger operating controls and deeper day-to-day workflows.",
        "shared": ["Everything in Starter", "Team invitations and workspace switching", "Private workspace file storage", "Expanded team collaboration", "Richer operational history"],
        "highlights": ["More collaboration in every product", "Appointments and team-owned follow-ups", "Support and knowledge review workflows"],
    },
    "scale": {
        "key": "scale", "name": "Scale", "price_kes": 5000,
        "billing": "per workspace / month", "position": "Advanced business operations",
        "description": "For businesses coordinating multiple teams, deeper reporting and connected systems.",
        "shared": ["Everything in Growth", "Analytics workspace (Analytics entitlement required)", "Developer API and key management (Connect entitlement required)", "Integration management (connected provider required)", "Advanced workspace governance"],
        "highlights": ["Advanced reporting and API capabilities", "Integration-ready operations", "Cross-team visibility and governance"],
    },
    "enterprise": {
        "key": "enterprise", "name": "Enterprise", "price_kes": None,
        "billing": "custom agreement", "position": "Configured around your organisation",
        "description": "A tailored deployment and operating model for larger organisations and complex requirements.",
        "shared": ["Everything in Scale", "Custom onboarding and rollout planning", "Custom workflow and reporting design", "Agreed support and service objectives", "Architecture and integration review"],
        "highlights": ["Custom implementation scope", "Organisation-specific governance design", "Commercial and service terms by agreement"],
    },
}

def get_plan(plan_key):
    """Return a defensive copy of the requested plan, defaulting safely to Starter."""
    key = str(plan_key or "starter").strip().lower()
    plan = PLANS.get(key, PLANS["starter"])
    return {
        **plan,
        "shared": list(plan["shared"]),
        "highlights": list(plan["highlights"]),
    }

def product_features(product_key, plan_key):
    """Return product capabilities included at a tier, cumulative from Starter."""
    key = str(plan_key or "starter").strip().lower()
    if key not in PLANS:
        key = "starter"
    levels = PLAN_ORDER[:PLAN_ORDER.index(key) + 1]
    result = []
    for level in levels:
        result.extend(PRODUCTS[product_key].get(level, []))
    return result
