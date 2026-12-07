"""Dedicated public and authenticated homepages for each Vanman group division."""
from flask import Blueprint, abort

bp = Blueprint("vanman_divisions", __name__)

DIVISIONS = {
    "maina-ai": {
        "name": "Maina-AI",
        "summary": "AI services, business automation and practical SME solutions.",
        "items": [
            ("Business profile", "KSh 2,500", "One-time"),
            ("Social media content", "KSh 3,000", "One-time"),
            ("Marketing strategy", "KSh 5,000", "One-time"),
            ("Automation consultation", "KSh 7,500", "One-time"),
            ("Proposal / quotation writing", "KSh 2,500", "One-time"),
        ],
        "note": "Approved introductory prices. Confirm scope and delivery date before payment.",
        "links": [("Products and services", "/app/products")],
    },
    "vanguard-logistics": {
        "name": "Vanguard Logistics",
        "summary": "Shipment coordination, dispatch references and logistics support.",
        "items": [
            ("Shipment coordination", "Custom quotation", "Per shipment / route"),
            ("Dispatch management", "Custom quotation", "Per assignment"),
            ("Business logistics support", "Custom quotation", "By agreed scope"),
        ],
        "note": "Rates depend on route, cargo, distance and service scope. Request a quote.",
        "links": [("Request a logistics service", "/app/products")],
    },
    "business-os": {
        "name": "Vanman Business OS",
        "summary": "Connected business tools for customers, finance, orders, inventory, teams and analytics.",
        "items": [
            ("Starter", "KSh 999", "Monthly · proposed"),
            ("Business", "KSh 2,499", "Monthly · proposed"),
            ("Professional", "KSh 4,999", "Monthly · proposed"),
            ("Enterprise", "Custom quotation", "Monthly"),
        ],
        "note": "The three monthly figures are earlier illustrative proposals, not market-tested or activated checkout prices. Final plan limits and prices require approval.",
        "links": [("Open all ten SaaS products", "/app/suite")],
        "branches": [
            ("CRM and customer management", "Included by plan"),
            ("Finance and invoicing", "Included by plan"),
            ("Orders and service delivery", "Included by plan"),
            ("Inventory and suppliers", "Included by plan"),
            ("Workforce and task management", "Included by plan"),
            ("Automation engine", "Included by plan"),
            ("Communication centre", "Included by plan"),
            ("Business intelligence and analytics", "Included by plan"),
        ],
        "products": [
            ("AutoBiz AI", "Contact for pricing"), ("SupportBot AI", "Contact for pricing"),
            ("LeadGenius AI", "Contact for pricing"), ("ProfitPilot AI", "Contact for pricing"),
            ("HireFlow AI", "Contact for pricing"), ("EstateFlow AI", "Contact for pricing"),
            ("CommercePilot AI", "Contact for pricing"), ("MarketFlow AI", "Contact for pricing"),
            ("EduFlow AI", "Contact for pricing"), ("WorkflowGenius AI", "Contact for pricing"),
        ],
    },
    "cybershield-ai": {
        "name": "CyberShield AI",
        "summary": "Defensive domain visibility, DNS email-security checks and TLS certificate review.",
        "items": [
            ("Domain security check", "Custom quotation", "Per domain / scope"),
            ("Email security review", "Custom quotation", "Per domain / scope"),
            ("Security monitoring", "Custom quotation", "By agreement"),
        ],
        "note": "No CyberShield prices have been approved. Request a quote based on domains and monitoring requirements.",
        "links": [("Open CyberShield AI", "/app/cybershield")],
    },
    "subsidiary-portfolio": {
        "name": "Subsidiary Portfolio",
        "summary": "Group company directory, launch waves and portfolio oversight.",
        "items": [
            ("Company launch support", "Custom quotation", "By scope"),
            ("Portfolio reporting", "Custom quotation", "By agreement"),
            ("Group administration", "Custom quotation", "By agreement"),
        ],
        "note": "Corporate and portfolio services are quoted to scope.",
        "links": [],
    },
}

def register(app, helpers):
    page = helpers["page"]
    require_login = helpers["require_login"]

    @bp.get("/divisions")
    def directory():
        return page("Vanman Group divisions", """<section class=hero><div class=eyebrow>VANMAN GROUP</div><h1>One group.<br><span>Distinct divisions.</span></h1><p>Choose a division to view only its services, branches and pricing.</p></section><div class=cards>{% for slug,d in divisions.items() %}<a class=card href="{{ url_for('vanman_divisions.public_division',slug=slug) }}"><div class=eyebrow>GROUP DIVISION</div><h3>{{ d.name }}</h3><p>{{ d.summary }}</p><strong>Open division →</strong></a>{% endfor %}</div><section class=panel><h2>Ten SaaS products</h2><p class=muted>AutoBiz AI and nine additional SaaS MVPs are grouped under Vanman Business OS. Individual SaaS prices remain contact-for-pricing until approved.</p><a class=button href="/products">View product catalogue</a></section>""", divisions=DIVISIONS)

    def render_division(slug, signed_in=False):
        d = DIVISIONS.get(slug)
        if not d:
            abort(404)
        return page(d["name"], """<div class=heading><div><div class=eyebrow>VANMAN GROUP DIVISION</div><h1>{{ d.name }}</h1><p class=muted>{{ d.summary }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">All divisions</a></div><section class=panel><h2>Services and pricing</h2><div class=cards>{% for name,price,period in d['items'] %}<article class=card><h3>{{ name }}</h3><div class=price>{{ price }}</div><p class=muted>{{ period }}</p></article>{% endfor %}</div><p class=brief>{{ d.note }}</p></section>{% if d.branches %}<section class=panel><h2>Business OS modules and included access</h2><div class=cards>{% for branch,price in d.branches %}<article class=card><h3>{{ branch }}</h3><div class=price>{{ price }}</div></article>{% endfor %}</div></section>{% endif %}{% if d.products %}<section class=panel><h2>Ten SaaS products and pricing</h2><div class=cards>{% for product,price in d.products %}<article class=card><h3>{{ product }}</h3><div class=price>{{ price }}</div></article>{% endfor %}</div><p class=brief>Individual product prices have not yet been approved; no checkout price is being advertised or charged.</p></section>{% endif %}{% if d.links %}<section class=panel><h2>Open this division</h2>{% for label,path in d.links %}<p><a class=button href="{{ path }}">{{ label }}</a></p>{% endfor %}</section>{% endif %}<section class=panel><h2>Get started</h2><p class=muted>Final scope, availability and any custom quotation are confirmed before payment.</p><a class=button href="{{ url_for('signup') if not signed_in else '/app' }}">{{ 'Create an account' if not signed_in else 'Open your workspace' }}</a></section>""", d=d)

    @bp.get("/divisions/<slug>")
    def public_division(slug):
        return render_division(slug, bool(helpers["current_user"]()))

    @bp.get("/app/divisions/<slug>")
    @require_login
    def workspace_division(slug):
        return render_division(slug, True)

    app.register_blueprint(bp)
