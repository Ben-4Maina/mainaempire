"""Vanman group directory, division-specific portals and branch pricing."""
from flask import Blueprint, abort, redirect, url_for

bp = Blueprint("vanman_divisions", __name__)

DIVISIONS = {
 "maina-ai": {
  "name":"Maina-AI","summary":"AI products, business automation and practical SME solutions.",
  "branches":[
   ("ai-customer-support","AI Customer Support","AI-assisted customer service setup and knowledge workflows","KSh 50,000–250,000","One-time setup · proposed"),
   ("business-automation","Business Automation","Workflow discovery, setup and business process automation","KSh 100,000–500,000","One-time setup · proposed"),
   ("ai-marketing","AI Marketing Automation","Campaign planning, content workflows and marketing automation","KSh 30,000–150,000","Monthly · proposed"),
   ("enterprise-ai","Enterprise AI Implementation","Custom AI implementation, integrations and deployment","KSh 1M–10M+","Project quote · proposed"),
   ("ai-consulting","AI Consultation","Discovery, planning and practical AI adoption","Custom quote","By scope"),
  ],
  "note":"Prices marked proposed are earlier planning estimates, not approved checkout prices. Final quotes depend on scope, integrations and support."
 },
 "vanguard-logistics":{
  "name":"Vanguard Logistics","summary":"Shipment coordination, dispatch operations and logistics technology.",
  "branches":[
   ("shipment-coordination","Shipment Coordination","Coordinate shipment requests and dispatch references","Custom quote","Per shipment / route"),
   ("dispatch-management","Dispatch Management","Dispatch planning and assignment tracking","Custom quote","Per assignment"),
   ("logistics-platform","Logistics Management Software","Workspace software for logistics operations","KSh 50,000–500,000","Monthly · proposed"),
   ("business-logistics","Business Logistics Support","Operational logistics support for businesses","Custom quote","By scope"),
  ],
  "note":"Logistics rates depend on route, cargo, distance, frequency and service scope. Software range is a planning estimate, not an activated price."
 },

 "logistics-delivery":{
  "name":"Logistics & Delivery","summary":"A delivery-request marketplace that matches customers with independently verified transport operators.",
  "branches":[("delivery-marketplace","Delivery Marketplace","Request a delivery, record pickup and drop-off details, and coordinate operator hand-offs","KSh 100–300 booking + 8% completed delivery value","Proposed fee; operator transport charges separate")],
  "note":"Vanman coordinates marketplace requests; independent operators provide transport. Operator identity, insurance, licences and service areas must be verified before activation."
 },
 "education-technology":{
  "name":"Education Technology","summary":"An online learning platform for courses, learning modules and human-reviewed AI tutoring support.",
  "branches":[("online-learning","Online Learning & Tutoring","Organise courses, lessons and tutoring-session requests","KSh 1,500–15,000 courses · KSh 500–1,500 tutoring","Proposed prices; 15% platform commission on paid sales")],
  "note":"Course quality, tutor credentials, learner privacy, child safeguards and any accreditation claims must be reviewed before public listings."
 },
 "international-trade":{
  "name":"International Trade","summary":"A sourcing and introductions platform connecting verified buyers and suppliers across markets.",
  "branches":[("supplier-buyer-network","Supplier & Buyer Network","Track product sourcing requests, supplier due diligence and buyer leads","KSh 5,000 consultation + 5% completed order value","Proposed; written agreement required")],
  "note":"Vanman does not take custody of trade funds or represent itself as importer/exporter of record. Customs, product and counterparty checks remain mandatory."
 },
 "property-technology":{
  "name":"Property Technology","summary":"A property lead and viewing coordination platform for verified property firms.",
  "branches":[("property-lead-network","Property Lead Network","Capture buyer and tenant requirements, viewing requests and referral status","KSh 2,500 qualified lead · proposed 1% success fee","Subject to licensing and written partner agreement")],
  "note":"Lead generation only unless appropriately licensed. Property facts, ownership, listing authority and partner credentials must be checked."
 },
 "renewable-energy":{
  "name":"Renewable Energy","summary":"A customer acquisition and referral platform for qualified solar and renewable-energy installers.",
  "branches":[("solar-lead-network","Solar Lead Network","Capture customer energy needs and refer consented enquiries to qualified installers","KSh 1,500 qualified lead · proposed 3% completed installation","Partner agreement required; installer sets technical quote")],
  "note":"Vanman does not install or certify systems. Technical advice, site assessment and installation are performed by appropriately qualified and licensed partners."
 },
 "business-os":{
  "name":"Vanman Business OS","summary":"A connected operating system with ten focused SaaS products.",
  "branches":[
   ("autobiz-ai","AutoBiz AI","Customers, appointments, tasks and follow-ups","KSh 2,000–50,000","Monthly SaaS range · proposed"),
   ("supportbot-ai","SupportBot AI","Support knowledge, tickets and human handoffs","Included in plan / quote","Pricing not approved"),
   ("leadgenius-ai","LeadGenius AI","Prospect qualification and sales follow-ups","Included in plan / quote","Pricing not approved"),
   ("profitpilot-ai","ProfitPilot AI","Income, expense and cash-flow visibility","Included in plan / quote","Pricing not approved"),
   ("hireflow-ai","HireFlow AI","Vacancies, candidates and interview stages","Included in plan / quote","Pricing not approved"),
   ("estateflow-ai","EstateFlow AI","Property, tenancy and maintenance records","Included in plan / quote","Pricing not approved"),
   ("commercepilot-ai","CommercePilot AI","Products, stock movements and order records","Included in plan / quote","Pricing not approved"),
   ("marketflow-ai","MarketFlow AI","Campaign planning, drafts and approvals","Included in plan / quote","Pricing not approved"),
   ("eduflow-ai","EduFlow AI","Classes, attendance and fee ledger notes","Included in plan / quote","Pricing not approved"),
   ("workflowgenius-ai","WorkflowGenius AI","Workflow templates, runs and approvals","Included in plan / quote","Pricing not approved"),
  ],
  "plans":[("Starter","KSh 999","Monthly · proposed"),("Business","KSh 2,499","Monthly · proposed"),("Professional","KSh 4,999","Monthly · proposed"),("Enterprise","Custom quote","Monthly · scoped")],
  "note":"Plan prices are earlier illustrative proposals, not approved market-tested checkout prices. Plan limits and product entitlements must be confirmed before charging."
 },
 "digital-technology":{
  "name":"Digital Technology Division","summary":"Ten specialist technology businesses under Vanman Empire, sharing one secure account and workspace foundation while keeping each business's services and records distinct.",
  "branches":[
   ("vanman-software","Vanman Software","Custom business systems, inventory, CRM, HR and payroll workflows, invoicing, bookings, dashboards and API integrations.","Custom quote","Discovery-led project"),
   ("vanman-saas","Vanman SaaS","Subscription software products for customer management, operations and business productivity. First product: Vanman CRM.","Plans to be confirmed","Subscription; no new price activated"),
   ("vanman-apps","Vanman Apps","Mobile application design and development for businesses. First offer: Vanman Business app.","Custom quote","Project-based; scope required"),
   ("vanman-web","Vanman Web","Business websites, online stores, website builder projects and ongoing maintenance.","Custom quote","Build and maintenance scoped separately"),
   ("vanman-digital","Vanman Digital","Digital transformation consulting, workflow discovery and business process automation.","Custom quote","Assessment-led engagement"),
   ("vanman-search","Vanman Search","Business and product discovery directory, beginning with a curated Kenyan business discovery experience.","Early access / enquire","Listings require owner verification and consent"),
   ("vanman-media","Vanman Media","Business and technology publication, editorial features, video and podcast production.","Enquire","Editorial and production services; no audience claims"),
   ("vanman-advertising","Vanman Advertising","Campaign planning, management and reporting across customer-approved third-party advertising platforms.","Custom quote","Management fee separate from ad spend"),
   ("vanman-commerce","Vanman Commerce","Online store setup, product catalogues, checkout and order-management workflows.","Custom quote","Checkout activation subject to payment and fulfilment tests"),
   ("vanman-market","Vanman Market","Buyer-seller marketplace foundation with seller onboarding, product discovery and proposed commissions.","Early access / enquire","No live sellers, listings or payouts implied")
  ],
  "note":"These are the ten businesses in the Digital Technology Division. Initial public pages support discovery and enquiries; they do not imply that every service, marketplace, mobile app, checkout, listing, integration or payout is already operational. Prices are confirmed by written scope before payment. Shared login does not remove workspace-level access controls."
 },
 "marketing":{
  "name":"Marketing","summary":"Campaign strategy, content production, advertising operations and reporting.",
  "branches":[
   ("campaign-strategy","Campaign Strategy","Audience, positioning and campaign plans","Custom quote","By campaign"),
   ("content-production","Content Production","Social posts, copywriting and creative briefs","KSh 3,000","Starting estimate · one-time"),
   ("paid-advertising","Paid Advertising Management","Campaign setup, optimisation and reporting","Custom quote","Management fee; ad spend separate"),
   ("marketing-automation","Marketing Automation","Lead capture and campaign follow-up workflows","KSh 30,000–150,000","Monthly · proposed"),
  ],
  "note":"Content estimate is a planning starting point. Ad spend is separate. Final rates depend on deliverables, channels and campaign complexity."
 },
 "cybershield-ai":{
  "name":"CyberShield AI","summary":"Defensive domain visibility, DNS email-security checks and TLS review.",
  "branches":[
   ("domain-security","Domain Security Check","DNS, SPF, DMARC and TLS configuration review","Custom quote","Per domain"),
   ("email-security","Email Security Review","Review SPF, DKIM readiness and DMARC posture","Custom quote","Per domain"),
   ("security-monitoring","Security Monitoring","Recurring review and security posture reporting","Custom quote","Monthly · by agreement"),
  ],
  "note":"No CyberShield prices have been approved. The current MVP performs non-invasive checks; monitoring and incident response are not implied."
 },
 "subsidiary-portfolio":{
  "name":"Subsidiary Portfolio","summary":"Group company directory, launch waves and portfolio oversight.",
  "branches":[
   ("company-registry","Company Registry","Maintain group company and subsidiary profiles","Internal group function","Not a public paid service"),
   ("launch-management","Launch Management","Track launch waves, readiness and dependencies","Internal group function","Not a public paid service"),
   ("portfolio-reporting","Portfolio Reporting","Group-level performance and governance reporting","Internal group function","By agreement"),
  ],
  "note":"Portfolio administration is primarily an internal group function. Any external consulting is separately scoped."
 }
}

PRODUCT_DETAILS = {
 "autobiz-ai":("Customer and appointment records","Follow-up task tracking","In-app reminders and activity overview","MVP available; external messaging and invoicing are not yet included."),
 "supportbot-ai":("Support knowledge-base records","Ticket and hand-off workflow","Workspace-scoped support notes","Early MVP foundation; AI responses and public chat are not enabled."),
 "leadgenius-ai":("Prospect and lead records","Qualification stages and follow-up notes","Sales pipeline organisation","Early MVP foundation; no automated scraping or unsolicited outreach."),
 "profitpilot-ai":("Income and expense records","Cash-flow assumptions","Management overview","Early MVP foundation; not a certified accounting or tax system."),
 "hireflow-ai":("Vacancy and candidate records","Interview-stage tracking","Recruitment workflow overview","Early MVP foundation; hiring decisions remain human-led."),
 "estateflow-ai":("Property and tenancy records","Maintenance request tracking","Workspace property overview","Early MVP foundation; no rent collection or custody."),
 "commercepilot-ai":("Product and stock records","Stock movement notes","Order operations overview","Early MVP foundation; no live checkout or transactional inventory reservation."),
 "marketflow-ai":("Campaign planning records","Content drafts and approvals","Marketing activity overview","Early MVP foundation; publishing requires human approval."),
 "eduflow-ai":("Class and attendance records","Fee ledger notes","Education administration overview","Early MVP foundation; minimise learner data and restrict access."),
 "workflowgenius-ai":("Workflow template records","Run and approval-step notes","Operational workflow overview","Early MVP foundation; does not execute arbitrary code or external actions.")
}

def register(app, helpers):
 page=helpers["page"]; require_login=helpers["require_login"]; current_user=helpers["current_user"]
 @bp.get("/divisions")
 def directory():
  signed_in=bool(current_user())
  if not signed_in:
   return redirect(url_for("public_products"))
  return page("Vanman Group divisions", """<section class=hero><div class=eyebrow>ONE VANMAN ACCOUNT · CONNECTED GROUP</div><h1>Every division.<br><span>One sign-in.</span></h1><p>Move between Vanman divisions and subsidiaries from one account. Each area keeps its own workspaces, data boundaries and access permissions.</p><a class=button href="{{ url_for('dashboard') if signed_in else url_for('login',next=url_for('dashboard')) }}">Enter Vanman</a> <a class='button secondary' href="{{ url_for('catalogue') if signed_in else url_for('public_products') }}">Services &amp; Order</a></section><div class=cards>{% for slug,d in divisions.items() %}<a class=card href="{{ url_for('vanman_divisions.workspace_division',slug=slug) if signed_in else url_for('vanman_divisions.public_division',slug=slug) }}"><div class=eyebrow>GROUP DIVISION · {{ d.branches|length }} AREAS</div><h3>{{ d.name }}</h3><p>{{ d.summary }}</p>{% for branch in d.branches %}<div class=row><div><strong>{{ branch[1] }}</strong><small>{{ branch[4] }}</small></div><span class=price>{{ branch[3] }}</span></div>{% endfor %}<strong>{{ 'Open workspace →' if signed_in else 'Explore division →' }}</strong></a>{% endfor %}</div>""",divisions=DIVISIONS,signed_in=signed_in)
 def render_division(slug,signed_in=False):
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  return page(d["name"], """<div class=heading><div><div class=eyebrow>VANMAN DIVISION PORTAL</div><h1>{{ d.name }}</h1><p class=muted>{{ d.summary }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">All divisions</a> <a class='button secondary' href="{{ guide_path }}">Read division guide</a></div>
  {% if d.plans %}<section class=panel><h2>Business OS subscription plans</h2><div class=cards>{% for n,p,t in d.plans %}<article class=card><h3>{{ n }}</h3><div class=price>{{ p }}</div><p class=muted>{{ t }}</p></article>{% endfor %}</div></section>{% endif %}
  <section class=panel><h2>{{ d.name }} branches and pricing</h2><div class=cards>{% for slug,name,summary,price,term in d.branches %}<a class=card href="{{ url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=slug) if signed_in else url_for('vanman_divisions.public_branch',slug=division_slug,branch_slug=slug) }}"><div class=eyebrow>BRANCH</div><h3>{{ name }}</h3><p>{{ summary }}</p><div class=price>{{ price }}</div><p class=brief>{{ term }}</p><strong>View branch →</strong></a>{% endfor %}</div><p class=brief>{{ d.note }}</p></section>
  <section class=panel><h2>Open your {{ d.name }} workspace</h2><p class=muted>Sign in to enter this division's dedicated homepage. Its dashboard focuses on this division only.</p><a class=button href="{{ url_for('login',next=url_for('vanman_divisions.workspace_division',slug=division_slug)) if not signed_in else url_for('vanman_divisions.workspace_division',slug=division_slug) }}">{{ 'Sign in to this division' if not signed_in else 'Open this division homepage' }}</a></section>""",d=d,division_slug=slug,guide_path="/static/guides/"+slug+".html",signed_in=signed_in)
 @bp.get("/divisions/<slug>")
 def public_division(slug):
  if not current_user():
   return redirect(url_for("login",next=url_for("vanman_divisions.workspace_division",slug=slug)))
  return render_division(slug,True)
 def branch_page(slug,branch_slug,signed_in=False):
  suite_routes={"supportbot-ai":"supportbot","leadgenius-ai":"leadgenius","profitpilot-ai":"profitpilot","hireflow-ai":"hireflow","estateflow-ai":"estateflow","commercepilot-ai":"commercepilot","marketflow-ai":"marketflow","eduflow-ai":"eduflow","workflowgenius-ai":"workflowgenius","delivery-marketplace":"deliveryflow","online-learning":"learninghub","supplier-buyer-network":"tradeconnect","property-lead-network":"propertyconnect","solar-lead-network":"solarconnect"}
  if branch_slug in suite_routes:
   return redirect(url_for("login",next=url_for("vanman_suite.product",slug=suite_routes[branch_slug])))
  if slug == "business-os" and branch_slug == "autobiz-ai":
   return redirect(url_for("vanman_autobiz.index"))
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  b=next((x for x in d["branches"] if x[0]==branch_slug),None)
  if not b: abort(404)
  return page(b[1],"""<div class=heading><div><div class=eyebrow>{{ d.name }} · BRANCH</div><h1>{{ b[1] }}</h1><p class=muted>{{ b[2] }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.public_division',slug=division_slug) }}">Back to {{ d.name }}</a></div><section class=panel><h2>Pricing</h2><div class=price>{{ b[3] }}</div><p class=muted>{{ b[4] }}</p>{% if d.plans %}<h3>Available Business OS plans</h3><div class=cards>{% for n,p,t in d.plans %}<article class=card><strong>{{ n }}</strong><div class=price>{{ p }}</div><p class=brief>{{ t }}</p></article>{% endfor %}</div>{% endif %}<p class=brief>{{ d.note }}</p>{% if product_details %}<h3>What this product includes</h3><ul>{% for feature in product_details[:3] %}<li>{{ feature }}</li>{% endfor %}</ul><p class=brief>{{ product_details[3] }}</p>{% endif %}</section><section class=panel><h2>Continue</h2><p class=muted>Final scope, availability and quote are confirmed before payment.</p><a class=button href="{{ url_for('login',next=url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=b[0])) if not signed_in else url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=b[0]) }}">{{ 'Sign in to this branch' if not signed_in else 'Open this branch workspace' }}</a></section>""",d=d,b=b,division_slug=slug,product_details=PRODUCT_DETAILS.get(branch_slug),signed_in=signed_in)
 @bp.get("/divisions/<slug>/branches/<branch_slug>")
 def public_branch(slug,branch_slug):
  if not current_user():
   return redirect(url_for("login",next=url_for("vanman_divisions.workspace_branch",slug=slug,branch_slug=branch_slug)))
  return branch_page(slug,branch_slug,True)
 @bp.get("/app/divisions/<slug>")
 @require_login
 def workspace_division(slug):
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  return page(d["name"]+" Workspace","""<div class=heading><div><div class=eyebrow>YOUR DIVISION HOMEPAGE</div><h1>{{ d.name }}</h1><p class=muted>{{ d.summary }}</p></div><span class=role>Dedicated workspace</span> <a class='button secondary' href="{{ guide_path }}">Read division guide</a></div><section class=panel><h2>{{ d.name }} branches</h2><div class=cards>{% for slug,name,summary,price,term in d.branches %}<a class=card href="{{ url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=slug) }}"><h3>{{ name }}</h3><p>{{ summary }}</p><div class=price>{{ price }}</div><p class=brief>{{ term }}</p><strong>Open branch →</strong></a>{% endfor %}</div></section><p><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">Back to all divisions</a></p>""",d=d,division_slug=slug,guide_path="/static/guides/"+slug+".html")
 @bp.get("/app/divisions/<slug>/branches/<branch_slug>")
 @require_login
 def workspace_branch(slug,branch_slug):
  suite_routes={"supportbot-ai":"supportbot","delivery-marketplace":"deliveryflow","online-learning":"learninghub","supplier-buyer-network":"tradeconnect","property-lead-network":"propertyconnect","solar-lead-network":"solarconnect","leadgenius-ai":"leadgenius","profitpilot-ai":"profitpilot","hireflow-ai":"hireflow","estateflow-ai":"estateflow","commercepilot-ai":"commercepilot","marketflow-ai":"marketflow","eduflow-ai":"eduflow","workflowgenius-ai":"workflowgenius"}
  if branch_slug in suite_routes:
   return redirect(url_for("vanman_suite.product",slug=suite_routes[branch_slug]))
  if slug == "business-os" and branch_slug == "autobiz-ai":
   return redirect(url_for("vanman_autobiz.index"))
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  b=next((x for x in d["branches"] if x[0]==branch_slug),None)
  if not b: abort(404)
  return page(b[1]+" Workspace","""<div class=heading><div><div class=eyebrow>{{ d.name }} · YOUR BRANCH</div><h1>{{ b[1] }}</h1><p class=muted>{{ b[2] }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.workspace_division',slug=division_slug) }}">Back to {{ d.name }}</a></div><section class=panel><h2>Branch pricing</h2><div class=price>{{ b[3] }}</div><p class=muted>{{ b[4] }}</p><p class=brief>{{ d.note }}</p></section><section class=panel><h2>Branch workspace</h2>{% if product_details %}<ul>{% for feature in product_details[:3] %}<li>{{ feature }}</li>{% endfor %}</ul><p class=brief>{{ product_details[3] }}</p>{% else %}<p class=muted>This is the dedicated branch landing page. Operational tools and transactions will be shown here as this branch's workflow is activated and tested.</p>{% endif %}</section>""",d=d,b=b,division_slug=slug,product_details=PRODUCT_DETAILS.get(branch_slug))

 @bp.get("/guide")
 def customer_guide():
  guide = [
   {"name":"Maina-AI","summary":"Practical AI services and business automation for organisations that want to save time, improve customer response and make routine work more consistent.","branches":[
    ("AI Customer Support","Organise approved answers, support topics and hand-off processes so customers can get clearer, more consistent help. Benefit: fewer repeated questions and a clearer path to a human. Delivery: scoped setup and knowledge workflow; automated public chatbot is not represented as live."),
    ("Business Automation","Map repetitive admin or sales processes and design workflows to reduce manual hand-offs. Benefit: less repetitive work and clearer accountability. Delivery: discovery and scoped implementation; integrations depend on quote and testing."),
    ("AI Marketing Automation","Plan campaign content and lead follow-up workflows. Benefit: more consistent marketing activity and faster preparation. Delivery: campaign planning and workflow setup; ad spend and publishing are separate and require approval."),
    ("Enterprise AI Implementation","Assess a larger organisation's use case, integrations, controls and deployment requirements. Benefit: a scoped adoption plan rather than disconnected AI experiments. Delivery: custom project; architecture, security review and acceptance criteria agreed first."),
    ("AI Consultation","Identify suitable AI opportunities, risks and a practical starting roadmap. Benefit: clearer priorities before investing. Delivery: consultation and written recommendations; no implementation implied.")
   ]},
   {"name":"Vanguard Logistics","summary":"Shipment and dispatch coordination services and software concepts for organisations that move goods or coordinate field operations.","branches":[
    ("Shipment Coordination","Coordinate shipment requests, route details and dispatch references. Benefit: a clearer record of what was requested and where it stands. Delivery: coordination scope confirmed per route/shipment; carrier availability and transport are not guaranteed by the software."),
    ("Dispatch Management","Plan dispatch assignments and keep assignment status visible. Benefit: fewer missed hand-offs and better operational visibility. Delivery: process setup and tracking; live driver tracking is not claimed."),
    ("Logistics Management Software","A proposed workspace for shipment, dispatch and operational records. Benefit: bring logistics information into one managed workspace. Delivery: software scope and integrations require confirmation; published planning ranges are not activated checkout prices."),
    ("Business Logistics Support","Operational assistance for businesses with recurring logistics needs. Benefit: a defined support process and clearer responsibilities. Delivery: scoped after reviewing cargo, route, frequency and service requirements.")
   ]},
   {"name":"Vanman Business OS","summary":"A suite of focused business workspaces designed to help small teams organise daily operations. Records are workspace-scoped; the suite products are MVP foundations, not mature enterprise systems.","branches":[
    ("AutoBiz AI","Manage customer contacts, appointments, follow-up tasks and in-app reminders. Benefit: fewer forgotten follow-ups and a single view of customer activity. Status: working MVP; reminders are in-app only, not email, SMS or WhatsApp."),
    ("SupportBot AI","Organise knowledge articles, support tickets and human hand-offs. Benefit: a more structured support process and reusable answers. Status: early record-management MVP; AI answers and public chat widget are not enabled."),
    ("LeadGenius AI","Track prospects, qualification notes and next follow-up actions. Benefit: a more organised sales pipeline. Status: early MVP; no automated scraping or unsolicited outreach."),
    ("ProfitPilot AI","Record income, expenses and cash-flow assumptions. Benefit: a simple management view of financial activity. Status: early MVP; not certified accounting, tax, audit or investment software."),
    ("HireFlow AI","Organise vacancies, candidate references and interview stages. Benefit: consistent recruitment administration. Status: early MVP; people make all hiring decisions and sensitive CV access must be restricted."),
    ("EstateFlow AI","Track property, tenancy references and maintenance requests. Benefit: easier property administration and issue follow-up. Status: early MVP; no rent collection or custody of funds."),
    ("CommercePilot AI","Organise product, stock movement and store-order records. Benefit: a clearer operations record. Status: early MVP; no live storefront checkout or transactional inventory reservation."),
    ("MarketFlow AI","Plan campaigns, prepare content drafts and record approvals. Benefit: more orderly marketing production. Status: early MVP; publishing requires human approval."),
    ("EduFlow AI","Organise class, attendance and fee-ledger notes. Benefit: a central administrative record. Status: early MVP; minimise learner data and apply strict access controls."),
    ("WorkflowGenius AI","Document workflow templates, run notes and approval steps. Benefit: make repeatable processes easier to understand and audit. Status: early MVP; it does not execute arbitrary code or external actions.")
   ]},
   {"name":"Marketing","summary":"Campaign planning, content preparation, paid-advertising management and marketing workflow support.","branches":[
    ("Campaign Strategy","Define audience, positioning, campaign goals and a practical plan. Benefit: marketing activity tied to a clear objective. Delivery: campaign scope and deliverables agreed before work."),
    ("Content Production","Prepare social posts, copy and creative briefs. Benefit: a consistent content pipeline that saves preparation time. Delivery: starting estimate is not a final quote; volume, channels and revisions affect scope."),
    ("Paid Advertising Management","Set up and manage agreed advertising campaigns and report activity. Benefit: more structured campaign execution and review. Delivery: management fee is separate from advertising spend; results are not guaranteed."),
    ("Marketing Automation","Design lead capture and follow-up workflows. Benefit: reduce missed enquiries and improve response consistency. Delivery: proposed implementation; integrations and messaging permissions must be confirmed.")
   ]},
   {"name":"CyberShield AI","summary":"Defensive visibility into a customer's own domain, DNS, email-authentication posture and TLS configuration.","branches":[
    ("Domain Security Check","Review public DNS records, domain configuration and TLS posture. Benefit: identify configuration gaps that may affect trust and availability. Status: non-invasive checks on authorised domains; not a penetration test or guarantee of security."),
    ("Email Security Review","Review SPF, DMARC and DKIM readiness signals. Benefit: understand email-authentication gaps and spoofing-risk controls. Status: configuration review; it does not send mail or guarantee inbox placement."),
    ("Security Monitoring","A proposed recurring review and posture-reporting service. Benefit: periodic visibility into agreed security indicators. Status: monitoring is not automatically running; cadence, alerting and response commitments require a written agreement.")
   ]},
   {"name":"Subsidiary Portfolio","summary":"Internal group-management capabilities for tracking subsidiaries, launch readiness and portfolio information.","branches":[
    ("Company Registry","Maintain company profiles, ownership references and operating information. Benefit: a more organised group-company directory. Status: internal group function, not a public paid service."),
    ("Launch Management","Track launch waves, dependencies, owners and readiness checkpoints. Benefit: clearer launch accountability and fewer overlooked prerequisites. Status: internal planning function; not a guarantee that a subsidiary is operational."),
    ("Portfolio Reporting","Compile group-level performance and governance information. Benefit: more consistent oversight and decision support. Status: internal reporting capability; any external advisory work is separately scoped.")
   ]}
  ]
  return page("Customer Branch Guide", """<div class=heading><div><div class=eyebrow>VANMAN GROUP · CUSTOMER GUIDE</div><h1>What each branch does for your business</h1><p class=muted>Understand the problem each service addresses, the customer benefit and what is currently available before you enquire.</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">All divisions</a></div>
  <section class=panel><h2>How to use this guide</h2><p>Choose the division that matches your need, then review its branch. Tell Vanman your requirements so scope, availability, delivery time and final price can be confirmed before payment. A listed capability is not a promise that every integration or automation is already live.</p></section>
  {% for division in guide %}<section class=panel><div class=eyebrow>VANMAN DIVISION</div><h2>{{ division.name }}</h2><p class=muted>{{ division.summary }}</p><div class=cards>{% for branch in division.branches %}<article class=card><h3>{{ branch[0] }}</h3><p>{{ branch[1] }}</p></article>{% endfor %}</div></section>{% endfor %}
  <section class='panel warning'><h2>Customer safeguards and service status</h2><p>Vanman will confirm the exact deliverables, price, timing, data access and support arrangements before accepting a paid order. Early-access SaaS products are clearly identified as MVPs. AI outputs require human review; advertising spend, third-party subscriptions and external integrations are not included unless stated in a written quote. CyberShield checks are defensive and non-invasive. No results, savings, security outcome or business growth are guaranteed.</p><p>For enquiries, contact <a href="mailto:vanmanltd052@gmail.com">vanmanltd052@gmail.com</a>.</p></section>""", guide=guide)

 app.register_blueprint(bp)
