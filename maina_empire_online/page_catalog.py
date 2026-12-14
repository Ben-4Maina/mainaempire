"""Role-aware 104-page information architecture for Vanman Business OS.

This catalog replaces the old page navigation without deleting existing business
routes, records, integrations, authentication, or payment handlers.
"""
from flask import abort, redirect, request, url_for

# (number, slug, title, section, access)
_RAW_PAGES = [
(1,"home","Vanman Business OS","Public","public"),
(2,"products","Products and divisions","Public","public"),
(3,"pricing","Plans and pricing","Public","public"),
(4,"about","About Vanman","Public","public"),
(5,"contact","Contact","Public","public"),
(6,"documentation","Documentation","Public","public"),
(7,"trust-legal","Trust, privacy and terms","Public","public"),
(8,"login","Sign in","Authentication","public"),
(9,"register","Create account","Authentication","public"),
(10,"forgot-password","Forgot password","Authentication","public"),
(11,"reset-password","Reset password","Authentication","public"),
(12,"business-onboarding","Business onboarding","Authentication","customer"),
(13,"plan-selection","Choose a plan","Authentication","customer"),
(14,"customer-home","Customer home","Customer workspace","customer"),
(15,"business-profile","Business profile","Customer workspace","customer"),
(16,"workspace-overview","Workspace overview","Customer workspace","customer"),
(17,"subscriptions","Subscriptions","Customer workspace","customer"),
(18,"billing-history","Billing history","Customer workspace","customer"),
(19,"notifications","Notifications","Customer workspace","customer"),
(20,"activity","Activity timeline","Customer workspace","customer"),
(21,"team-members","Team members","Customer workspace","customer"),
(22,"workspace-settings","Workspace settings","Customer workspace","customer"),
(23,"help-centre","Help centre","Customer workspace","customer"),
(24,"crm-overview","CRM overview","CRM","customer"),
(25,"crm-contacts","Contacts","CRM","customer"),
(26,"crm-leads","Leads","CRM","customer"),
(27,"crm-deals","Deals and pipeline","CRM","customer"),
(28,"crm-companies","Companies","CRM","customer"),
(29,"crm-activities","Sales activities","CRM","customer"),
(30,"crm-reports","CRM reports","CRM","customer"),
(31,"crm-settings","CRM settings","CRM","customer"),
(32,"operations-overview","Operations overview","Business Operations","customer"),
(33,"workflow-library","Workflow library","Business Operations","customer"),
(34,"workflow-builder","Workflow builder","Business Operations","customer"),
(35,"task-management","Task management","Business Operations","customer"),
(36,"approvals","Approvals","Business Operations","customer"),
(37,"team-operations","Team operations","Business Operations","customer"),
(38,"automation-history","Automation history","Business Operations","customer"),
(39,"operations-reports","Operations reports","Business Operations","customer"),
(40,"desk-cloud-overview","Desk & Cloud overview","Desk & Cloud","customer"),
(41,"commerce-products","Products and catalogue","Desk & Cloud","customer"),
(42,"inventory","Inventory","Desk & Cloud","customer"),
(43,"orders","Orders","Desk & Cloud","customer"),
(44,"customer-support","Customer support","Desk & Cloud","customer"),
(45,"knowledge-base","Knowledge base","Desk & Cloud","customer"),
(46,"support-assistant","Support assistant","Desk & Cloud","customer"),
(47,"service-reports","Service reports","Desk & Cloud","customer"),
(48,"analytics-overview","Analytics overview","Analytics","customer"),
(49,"revenue","Revenue","Analytics","customer"),
(50,"expenses","Expenses","Analytics","customer"),
(51,"profit-loss","Profit and loss","Analytics","customer"),
(52,"cash-flow","Cash flow","Analytics","customer"),
(53,"customer-analytics","Customer analytics","Analytics","customer"),
(54,"product-analytics","Product analytics","Analytics","customer"),
(55,"analytics-reports","Reports","Analytics","customer"),
(56,"connect-overview","Connect overview","Connect & Developer","customer"),
(57,"app-marketplace","App marketplace","Connect & Developer","customer"),
(58,"api-management","API management","Connect & Developer","customer"),
(59,"webhooks","Webhooks","Connect & Developer","customer"),
(60,"developer-docs","Developer documentation","Connect & Developer","customer"),
(61,"usage-limits","Usage and limits","Connect & Developer","customer"),
(62,"security-centre","Workspace security centre","Connect & Developer","customer"),
(63,"ai-command-centre","AI command centre","AI Command Centre","customer"),
(64,"ai-assistant","Business assistant","AI Command Centre","customer"),
(65,"ai-business-reports","AI business reports","AI Command Centre","customer"),
(66,"sales-intelligence","Sales intelligence","AI Command Centre","customer"),
(67,"workflow-assistant","Workflow assistant","AI Command Centre","customer"),
(68,"document-studio","Document studio","AI Command Centre","customer"),
(69,"knowledge-centre","Knowledge centre","AI Command Centre","customer"),
(70,"ai-activity","AI activity history","AI Command Centre","customer"),
(71,"ai-configuration","AI configuration","AI Command Centre","customer"),
(72,"cybershield-overview","CyberShield AI overview","CyberShield AI","customer"),
(73,"website-scanner","Website scanner","CyberShield AI","customer"),
(74,"security-findings","Security findings","CyberShield AI","customer"),
(75,"security-reports","Security reports","CyberShield AI","customer"),
(76,"scan-history","Scan history","CyberShield AI","customer"),
(77,"cybershield-settings","CyberShield settings","CyberShield AI","customer"),
(78,"admin-command-centre","Administrator command centre","Administration","admin"),
(79,"admin-customers","Customer management","Administration","admin"),
(80,"admin-users","User management","Administration","admin"),
(81,"admin-workspaces","Workspace management","Administration","admin"),
(82,"admin-subscriptions","Subscription management","Administration","admin"),
(83,"admin-payments","Payments","Administration","admin"),
(84,"admin-orders-delivery","Orders and delivery","Administration","admin"),
(85,"admin-support","Support administration","Administration","admin"),
(86,"admin-products","Product management","Administration","admin"),
(87,"admin-divisions","Division management","Administration","admin"),
(88,"admin-staff-roles","Staff and roles","Administration","admin"),
(89,"admin-audit-logs","Audit logs","Administration","admin"),
(90,"admin-platform-analytics","Platform analytics","Administration","admin"),
(91,"admin-integrations","Integration management","Administration","admin"),
(92,"admin-monitoring","System monitoring","Administration","admin"),
(93,"admin-backups","Backups and recovery","Administration","admin"),
(94,"admin-security","Platform security","Administration","admin"),
(95,"profile","My profile","Account and system","customer"),
(96,"security-settings","Security settings","Account and system","customer"),
(97,"invitations","Invitations","Account and system","customer"),
(98,"customer-notifications","Notification preferences","Account and system","customer"),
(99,"support-ticket","Support ticket details","Account and system","customer"),
(100,"invoice","Invoice details","Account and system","customer"),
(101,"checkout","Checkout","Account and system","customer"),
(102,"payment-result","Payment result","Account and system","customer"),
(103,"error","Error page","Account and system","public"),
(104,"maintenance","Maintenance notice","Account and system","public"),
]

PAGE_CATALOG = [
    {"number": n, "slug": slug, "title": title, "section": section, "access": access,
     "description": f"{title} for your Vanman Business OS account. This page is part of the {section} workspace."}
    for n, slug, title, section, access in _RAW_PAGES
]
PAGE_BY_SLUG = {page["slug"]: page for page in PAGE_CATALOG}

# Each section gets its own dashboard purpose and useful navigation context.
# These are labels and navigation links only; live metrics are rendered only
# when a real, workspace-scoped data source is connected.
DASHBOARD_SECTIONS = {
    "Public": ("Explore Vanman", "Explore platform information, products and ways to get started."),
    "Authentication": ("Account access", "Manage sign-in, registration and account recovery securely."),
    "Customer workspace": ("Business workspace", "Manage your business profile, subscription, people and workspace activity."),
    "CRM": ("Customer relationships", "Organise contacts, qualify leads, manage deals and plan follow-ups."),
    "Business Operations": ("Run daily operations", "Coordinate tasks, workflows, approvals and team execution."),
    "Desk & Cloud": ("Customer service and commerce", "Manage products, orders, support requests and shared business resources."),
    "Analytics": ("Understand performance", "Review business performance using verified workspace records and reporting periods."),
    "Connect & Developer": ("Connect your systems", "Manage integrations, API access, webhooks and developer resources."),
    "AI Command Centre": ("AI business assistance", "Use Gemini-powered assistance for drafts, summaries and approved business tasks."),
    "CyberShield AI": ("Website security workspace", "Organise website scans, findings, reports and security settings."),
    "Administration": ("Platform administration", "Manage authorised platform operations, access, billing and security controls."),
    "Account and system": ("Account and preferences", "Manage your profile, security, invitations, notifications and account documents."),
}

def dashboard_context(page, related_pages):
    """Build honest, page-specific dashboard copy without fabricated metrics."""
    title, purpose = DASHBOARD_SECTIONS.get(
        page["section"], ("Workspace dashboard", page["description"])
    )
    return {
        "section_dashboard_title": title,
        "section_dashboard_purpose": purpose,
        "dashboard_actions": related_pages[:6],
        "dashboard_page_count": len([
            item for item in PAGE_CATALOG if item["section"] == page["section"]
        ]),
    }


def register_page_catalog(app, current_user, current_customer, render_template):
    """Register the 104 page routes with explicit role-aware access checks."""

    def visible_pages(access):
        auth_slugs = {"login", "register", "forgot-password", "reset-password"}
        if access == "admin":
            return [p for p in PAGE_CATALOG
                    if p["access"] in ("public", "admin") and p["slug"] not in auth_slugs]
        if access == "customer":
            return [p for p in PAGE_CATALOG
                    if p["access"] in ("customer", "public") and p["slug"] not in auth_slugs]
        return [p for p in PAGE_CATALOG if p["access"] == "public"]

    @app.get("/pages")
    def page_catalog_index():
        if current_customer():
            access = "customer"
        elif getattr(current_user, "is_authenticated", False) and getattr(current_user, "role", "") == "admin":
            access = "admin"
        else:
            access = "public"
        return render_template("catalog_page.html", page=None, pages=visible_pages(access),
                               page_groups=group_pages(visible_pages(access)), access=access)

    @app.get("/pages/<slug>")
    def catalog_page(slug):
        page = PAGE_BY_SLUG.get(slug)
        if page is None:
            abort(404)
        access = page["access"]
        if access == "customer" and not current_customer():
            return redirect(url_for("portal_login", next=request.path))
        if access == "admin":
            if not getattr(current_user, "is_authenticated", False):
                return redirect(url_for("login", next=request.path))
            if getattr(current_user, "role", "") != "admin":
                abort(404)
        nav_access = "admin" if access == "admin" else ("customer" if access == "customer" else "public")
        pages = visible_pages(nav_access)
        peers = [p for p in pages if p["section"] == page["section"] and p["slug"] != slug]
        return render_template("page_dashboard.html", page=page, pages=pages,
                               page_groups=group_pages(pages), related_pages=peers[:8], access=nav_access,
                               **dashboard_context(page, peers))


def group_pages(pages):
    groups = []
    by_section = {}
    for page in pages:
        by_section.setdefault(page["section"], []).append(page)
    for section, items in by_section.items():
        groups.append({"name": section, "pages": items})
    return groups
