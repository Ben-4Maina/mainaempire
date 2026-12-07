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
  return page("Vanman Group divisions", """<section class=hero><div class=eyebrow>VANMAN GROUP</div><h1>One group.<br><span>Distinct divisions.</span></h1><p>Explore each division, its branches and transparent pricing. Select a division to open its dedicated page.</p></section><div class=cards>{% for slug,d in divisions.items() %}<a class=card href="{{ url_for('vanman_divisions.public_division',slug=slug) }}"><div class=eyebrow>GROUP DIVISION · {{ d.branches|length }} BRANCHES</div><h3>{{ d.name }}</h3><p>{{ d.summary }}</p>{% for branch in d.branches %}<div class=row><div><strong>{{ branch[1] }}</strong><small>{{ branch[4] }}</small></div><span class=price>{{ branch[3] }}</span></div>{% endfor %}<strong>Open only {{ d.name }} →</strong></a>{% endfor %}</div>""",divisions=DIVISIONS)
 def render_division(slug,signed_in=False):
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  return page(d["name"], """<div class=heading><div><div class=eyebrow>VANMAN DIVISION PORTAL</div><h1>{{ d.name }}</h1><p class=muted>{{ d.summary }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">All divisions</a></div>
  {% if d.plans %}<section class=panel><h2>Business OS subscription plans</h2><div class=cards>{% for n,p,t in d.plans %}<article class=card><h3>{{ n }}</h3><div class=price>{{ p }}</div><p class=muted>{{ t }}</p></article>{% endfor %}</div></section>{% endif %}
  <section class=panel><h2>{{ d.name }} branches and pricing</h2><div class=cards>{% for slug,name,summary,price,term in d.branches %}<a class=card href="{{ url_for('vanman_divisions.public_branch',slug=division_slug,branch_slug=slug) }}"><div class=eyebrow>BRANCH</div><h3>{{ name }}</h3><p>{{ summary }}</p><div class=price>{{ price }}</div><p class=brief>{{ term }}</p><strong>View branch →</strong></a>{% endfor %}</div><p class=brief>{{ d.note }}</p></section>
  <section class=panel><h2>Open your {{ d.name }} workspace</h2><p class=muted>Sign in to enter this division's dedicated homepage. Its dashboard focuses on this division only.</p><a class=button href="{{ url_for('login',division=division_slug) if not signed_in else url_for('vanman_divisions.workspace_division',slug=division_slug) }}">{{ 'Sign in to this division' if not signed_in else 'Open this division homepage' }}</a></section>""",d=d,division_slug=slug)
 @bp.get("/divisions/<slug>")
 def public_division(slug): return render_division(slug,bool(current_user()))
 def branch_page(slug,branch_slug,signed_in=False):
  if slug == "business-os" and branch_slug in ("supportbot-ai","leadgenius-ai","profitpilot-ai","hireflow-ai","estateflow-ai","commercepilot-ai","marketflow-ai","eduflow-ai","workflowgenius-ai"):
   return redirect(url_for("vanman_suite.public_product",slug=branch_slug))
  if slug == "business-os" and branch_slug == "autobiz-ai":
   return redirect(url_for("vanman_autobiz.index"))
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  b=next((x for x in d["branches"] if x[0]==branch_slug),None)
  if not b: abort(404)
  return page(b[1],"""<div class=heading><div><div class=eyebrow>{{ d.name }} · BRANCH</div><h1>{{ b[1] }}</h1><p class=muted>{{ b[2] }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.public_division',slug=division_slug) }}">Back to {{ d.name }}</a></div><section class=panel><h2>Pricing</h2><div class=price>{{ b[3] }}</div><p class=muted>{{ b[4] }}</p>{% if d.plans %}<h3>Available Business OS plans</h3><div class=cards>{% for n,p,t in d.plans %}<article class=card><strong>{{ n }}</strong><div class=price>{{ p }}</div><p class=brief>{{ t }}</p></article>{% endfor %}</div>{% endif %}<p class=brief>{{ d.note }}</p>{% if product_details %}<h3>What this product includes</h3><ul>{% for feature in product_details[:3] %}<li>{{ feature }}</li>{% endfor %}</ul><p class=brief>{{ product_details[3] }}</p>{% endif %}</section><section class=panel><h2>Continue</h2><p class=muted>Final scope, availability and quote are confirmed before payment.</p><a class=button href="{{ url_for('login',division=division_slug,branch=b[0]) if not signed_in else url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=b[0]) }}">{{ 'Sign in to this branch' if not signed_in else 'Open this branch workspace' }}</a></section>""",d=d,b=b,division_slug=slug,product_details=PRODUCT_DETAILS.get(branch_slug))
 @bp.get("/divisions/<slug>/branches/<branch_slug>")
 def public_branch(slug,branch_slug): return branch_page(slug,branch_slug,bool(current_user()))
 @bp.get("/app/divisions/<slug>")
 @require_login
 def workspace_division(slug):
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  return page(d["name"]+" Workspace","""<div class=heading><div><div class=eyebrow>YOUR DIVISION HOMEPAGE</div><h1>{{ d.name }}</h1><p class=muted>{{ d.summary }}</p></div><span class=role>Dedicated workspace</span></div><section class=panel><h2>{{ d.name }} branches</h2><div class=cards>{% for slug,name,summary,price,term in d.branches %}<a class=card href="{{ url_for('vanman_divisions.workspace_branch',slug=division_slug,branch_slug=slug) }}"><h3>{{ name }}</h3><p>{{ summary }}</p><div class=price>{{ price }}</div><p class=brief>{{ term }}</p><strong>Open branch →</strong></a>{% endfor %}</div></section><p><a class='button secondary' href="{{ url_for('vanman_divisions.directory') }}">Back to all divisions</a></p>""",d=d,division_slug=slug)
 @bp.get("/app/divisions/<slug>/branches/<branch_slug>")
 @require_login
 def workspace_branch(slug,branch_slug):
  suite_routes={"supportbot-ai":"supportbot","leadgenius-ai":"leadgenius","profitpilot-ai":"profitpilot","hireflow-ai":"hireflow","estateflow-ai":"estateflow","commercepilot-ai":"commercepilot","marketflow-ai":"marketflow","eduflow-ai":"eduflow","workflowgenius-ai":"workflowgenius"}
  if slug == "business-os" and branch_slug in suite_routes:
   return redirect(url_for("vanman_suite.product",slug=suite_routes[branch_slug]))
  if slug == "business-os" and branch_slug == "autobiz-ai":
   return redirect(url_for("vanman_autobiz.index"))
  d=DIVISIONS.get(slug)
  if not d: abort(404)
  b=next((x for x in d["branches"] if x[0]==branch_slug),None)
  if not b: abort(404)
  return page(b[1]+" Workspace","""<div class=heading><div><div class=eyebrow>{{ d.name }} · YOUR BRANCH</div><h1>{{ b[1] }}</h1><p class=muted>{{ b[2] }}</p></div><a class='button secondary' href="{{ url_for('vanman_divisions.workspace_division',slug=division_slug) }}">Back to {{ d.name }}</a></div><section class=panel><h2>Branch pricing</h2><div class=price>{{ b[3] }}</div><p class=muted>{{ b[4] }}</p><p class=brief>{{ d.note }}</p></section><section class=panel><h2>Branch workspace</h2>{% if product_details %}<ul>{% for feature in product_details[:3] %}<li>{{ feature }}</li>{% endfor %}</ul><p class=brief>{{ product_details[3] }}</p>{% else %}<p class=muted>This is the dedicated branch landing page. Operational tools and transactions will be shown here as this branch's workflow is activated and tested.</p>{% endif %}</section>""",d=d,b=b,division_slug=slug,product_details=PRODUCT_DETAILS.get(branch_slug))
 app.register_blueprint(bp)
