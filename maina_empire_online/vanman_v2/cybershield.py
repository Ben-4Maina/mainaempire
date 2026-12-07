"""CyberShield AI: workspace-isolated, ownership-gated defensive domain checks."""
import ipaddress, json, re, secrets, socket, ssl
from datetime import datetime, timezone
from flask import Blueprint, abort, flash, redirect, request, url_for
from sqlalchemy import text
import dns.resolver

bp = Blueprint("vanman_cybershield", __name__)
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")

def normalize_domain(value):
    domain = (value or "").strip().lower().rstrip(".")
    if "://" in domain or any(ch in domain for ch in "/:@"):
        raise ValueError("Enter a domain only, such as example.com.")
    try:
        domain = domain.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Enter a valid domain name.") from exc
    if not DOMAIN_RE.fullmatch(domain) or domain in {"localhost", "localhost.localdomain"}:
        raise ValueError("Enter a valid public domain name.")
    return domain

def txt_records(name):
    try:
        answers = dns.resolver.resolve(name, "TXT", lifetime=5)
        return ["".join(part.decode("utf-8", "ignore") for part in row.strings) for row in answers]
    except Exception:
        return []

def public_addresses(domain):
    try:
        rows = socket.getaddrinfo(domain, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return []
    addresses = sorted({row[4][0] for row in rows})
    if not addresses:
        return []
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError("The domain resolves to a non-public address. Scan refused.")
    return addresses

def run_checks(domain):
    findings = []
    addresses = public_addresses(domain)
    findings.append({"key":"dns","title":"Public DNS resolution","severity":"info" if addresses else "high",
      "status":"pass" if addresses else "fail",
      "details":f"Resolved to {len(addresses)} public address(es)." if addresses else "No public A/AAAA address resolved.",
      "recommendation":"Keep DNS records limited to services you operate."})
    try: mx = list(dns.resolver.resolve(domain, "MX", lifetime=5))
    except Exception: mx = []
    findings.append({"key":"mx","title":"Mail exchanger (MX)","severity":"info" if mx else "medium",
      "status":"pass" if mx else "warning","details":f"Found {len(mx)} MX record(s)." if mx else "No MX record found.",
      "recommendation":"If this domain handles email, configure the correct MX records."})
    spf = any(item.lower().startswith("v=spf1") for item in txt_records(domain))
    findings.append({"key":"spf","title":"SPF email policy","severity":"info" if spf else "medium",
      "status":"pass" if spf else "warning","details":"SPF record detected." if spf else "No SPF TXT record detected at the root domain.",
      "recommendation":"Publish one SPF record listing authorized senders; avoid multiple SPF records."})
    dmarc = any(item.lower().startswith("v=dmarc1") for item in txt_records("_dmarc." + domain))
    findings.append({"key":"dmarc","title":"DMARC email policy","severity":"info" if dmarc else "high",
      "status":"pass" if dmarc else "warning","details":"DMARC record detected." if dmarc else "No DMARC record detected.",
      "recommendation":"Publish a DMARC policy. Start with monitoring, review reports, then consider enforcement."})
    tls_ok, tls_detail = False, "Could not establish a valid TLS connection on port 443."
    if addresses:
        context = ssl.create_default_context()
        for address in addresses[:3]:
            try:
                raw = socket.create_connection((address,443),timeout=5)
                with context.wrap_socket(raw,server_hostname=domain) as conn:
                    expiry_text = conn.getpeercert().get("notAfter")
                    if expiry_text:
                        expiry = datetime.strptime(expiry_text,"%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                        days = (expiry-datetime.now(timezone.utc)).days
                        tls_ok = days >= 0
                        tls_detail = f"Certificate is valid; approximately {days} day(s) until expiry."
                    else: tls_ok, tls_detail = True, "TLS connection succeeded; expiry was unavailable."
                    break
            except Exception: continue
    findings.append({"key":"tls","title":"HTTPS / TLS certificate","severity":"info" if tls_ok else "high",
      "status":"pass" if tls_ok else "fail","details":tls_detail,
      "recommendation":"Use a trusted certificate, renew before expiry, and enforce HTTPS."})
    weights={"medium":12,"high":25}
    score=max(0,100-sum(weights.get(x["severity"],0) for x in findings if x["status"] in {"warning","fail"}))
    return score, findings

def register(app, helpers):
    current_user, require_login = helpers["current_user"], helpers["require_login"]
    workspace, user_db, page = helpers["workspace"], helpers["user_db"], helpers["page"]

    @bp.get("/app/cybershield")
    @require_login
    def index():
        user=current_user(); w=workspace(user)
        with user_db(user) as conn:
            domains=[dict(x) for x in conn.execute(text("""select id::text,domain,verified,created_at
              from public.v2_cybershield_domains where workspace_id=cast(:w as uuid) order by created_at desc"""),
              {"w":w["id"]}).mappings()]
            scans=[dict(x) for x in conn.execute(text("""select s.id::text,d.domain,s.score,s.created_at
              from public.v2_cybershield_scans s join public.v2_cybershield_domains d on d.id=s.domain_id
              where s.workspace_id=cast(:w as uuid) order by s.created_at desc limit 10"""),
              {"w":w["id"]}).mappings()]
        return page("CyberShield AI", """<p><a href="{{ url_for('vanman_cybershield.divisions') }}">← View all Vanman divisions and products</a></p><div class=heading><div><div class=eyebrow>VANMAN SECURITY DIVISION</div><h1>CyberShield AI</h1><p class=muted>Understand website and email security configuration risks. Only scan domains your workspace owns or is authorized to assess.</p></div><span class=role>Defensive checks</span></div>
        <div class=split><section class=panel><h2>Add a domain</h2><form method=post action="{{ url_for('vanman_cybershield.add_domain') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Domain name<input name=domain required maxlength=253 placeholder=example.com></label><button class=button>Add domain</button></form><p class=muted>Publish the DNS TXT ownership challenge before scanning.</p></section><section class=panel><h2>Checks included</h2><p class=muted>Public DNS, MX, SPF, DMARC and HTTPS/TLS certificate validity. This is a configuration review—not a penetration test or certification.</p></section></div>
        <section class=panel><h2>Your domains</h2>{% for d in domains %}<div class=row><div><strong>{{ d.domain }}</strong><small>{{ 'Verified' if d.verified else 'Ownership not verified' }} · Added {{ d.created_at.strftime('%d %b %Y') }}</small></div><div>{% if d.verified %}<form class=inline method=post action="{{ url_for('vanman_cybershield.scan_domain',domain_id=d.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small'>Run scan</button></form>{% else %}<form class=inline method=post action="{{ url_for('vanman_cybershield.verify_domain',domain_id=d.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button small secondary'>Verify TXT</button></form>{% endif %}</div></div>{% else %}<p class=muted>No domains added yet.</p>{% endfor %}</section>
        <section class=panel><h2>Recent scans</h2>{% for s in scans %}<div class=row><div><strong>{{ s.domain }}</strong><small>{{ s.created_at.strftime('%d %b %Y %H:%M') }}</small></div><span class=status>{{ s.score }}/100</span></div>{% else %}<p class=muted>No scans yet.</p>{% endfor %}</section>""",domains=domains,scans=scans)

    @bp.post("/app/cybershield/domains")
    @require_login
    def add_domain():
        user=current_user(); w=workspace(user)
        try: domain=normalize_domain(request.form.get("domain"))
        except ValueError as exc:
            flash(str(exc),"error"); return redirect(url_for("vanman_cybershield.index"))
        token="cybershield-verification="+secrets.token_urlsafe(24)
        with user_db(user) as conn:
            existing=conn.execute(text("""select id::text,verified from public.v2_cybershield_domains
              where workspace_id=cast(:w as uuid) and domain=:d"""),{"w":w["id"],"d":domain}).mappings().first()
            if existing and existing["verified"]:
                flash("This domain is already verified for this workspace.","success")
            else:
                if existing:
                    conn.execute(text("""update public.v2_cybershield_domains set verification_token=:t
                      where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),
                      {"t":token,"id":existing["id"],"w":w["id"]})
                else:
                    conn.execute(text("""insert into public.v2_cybershield_domains
                      (workspace_id,created_by,domain,verification_token)
                      values(cast(:w as uuid),cast(:u as uuid),:d,:t)"""),
                      {"w":w["id"],"u":user["id"],"d":domain,"t":token})
                flash("Publish TXT record _cybershield-verification."+domain+" with value "+token,"success")
        return redirect(url_for("vanman_cybershield.index"))

    @bp.post("/app/cybershield/domains/<domain_id>/verify")
    @require_login
    def verify_domain(domain_id):
        user=current_user(); w=workspace(user)
        with user_db(user) as conn:
            row=conn.execute(text("""select id::text,domain,verification_token,verified
              from public.v2_cybershield_domains where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),
              {"id":domain_id,"w":w["id"]}).mappings().first()
            if not row: abort(404)
            if row["verified"]:
                flash("Domain ownership is already verified.","success"); return redirect(url_for("vanman_cybershield.index"))
            if row["verification_token"] not in txt_records("_cybershield-verification."+row["domain"]):
                flash("TXT record not found yet. Check its exact name and value, then retry after DNS propagation.","error")
                return redirect(url_for("vanman_cybershield.index"))
            conn.execute(text("""update public.v2_cybershield_domains set verified=true,verified_at=now()
              where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),{"id":domain_id,"w":w["id"]})
        flash("Domain ownership verified. You can now run a defensive scan.","success")
        return redirect(url_for("vanman_cybershield.index"))

    @bp.post("/app/cybershield/domains/<domain_id>/scan")
    @require_login
    def scan_domain(domain_id):
        user=current_user(); w=workspace(user)
        with user_db(user) as conn:
            row=conn.execute(text("""select id::text,domain,verified from public.v2_cybershield_domains
              where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),{"id":domain_id,"w":w["id"]}).mappings().first()
            if not row: abort(404)
            if not row["verified"]: abort(403)
            try: score, findings=run_checks(row["domain"])
            except ValueError as exc:
                flash(str(exc),"error"); return redirect(url_for("vanman_cybershield.index"))
            conn.execute(text("""insert into public.v2_cybershield_scans(workspace_id,domain_id,score,findings)
              values(cast(:w as uuid),cast(:d as uuid),:score,cast(:findings as jsonb))"""),
              {"w":w["id"],"d":domain_id,"score":score,"findings":json.dumps(findings)})
        flash(f"Scan complete for {row['domain']}: configuration score {score}/100. Not a certification.","success")
        return redirect(url_for("vanman_cybershield.index"))


    @bp.get("/divisions")
    def divisions():
        division_rows = [
            {"name":"Maina-AI","focus":"AI products, business automation, subscriptions and API services.","status":"Division defined"},
            {"name":"Vanguard Logistics","focus":"Shipment records, dispatch references and logistics operations.","status":"Division defined"},
            {"name":"Marketing Division","focus":"Campaign planning, lead generation, advertising activity and performance reporting.","status":"Division defined"},
            {"name":"Subsidiary Portfolio","focus":"Group company registry, subsidiary oversight and launch waves.","status":"Division defined"},
            {"name":"CyberShield AI","focus":"Defensive domain checks for public DNS, MX, SPF, DMARC and HTTPS/TLS, gated by domain ownership verification.","status":"Integrated module; live verification pending"},
        ]
        product_rows = [
            {"name":"AutoBiz AI","category":"SME operations automation","division":"Maina-AI","summary":"Customer records, appointments, tasks, invoices and follow-up reminders."},
            {"name":"SupportBot AI","category":"AI customer support","division":"Maina-AI","summary":"Approved knowledge base, website chat, grounded answers and human handoff."},
            {"name":"LeadGenius AI","category":"Lead generation","division":"Marketing Division","summary":"Lead discovery and qualification workflows for business development."},
            {"name":"ProfitPilot AI","category":"Business finance insights","division":"Maina-AI","summary":"Profit and operating insights; human review remains necessary for financial decisions."},
            {"name":"HireFlow AI","category":"Recruitment workflow","division":"Maina-AI","summary":"Recruitment administration and candidate workflow support; no automated final hiring decisions."},
            {"name":"EstateFlow AI","category":"Property and rental management","division":"Maina-AI","summary":"Property, unit, lease, rent ledger and maintenance tracking."},
            {"name":"CommercePilot AI","category":"E-commerce operations","division":"Maina-AI","summary":"Product catalog, inventory movements, orders and sales reporting."},
            {"name":"MarketFlow AI","category":"Marketing campaign operations","division":"Marketing Division","summary":"Campaign calendar, content drafts, approval workflow and KPI reporting."},
            {"name":"EduFlow AI","category":"School administration","division":"Maina-AI","summary":"Student records, classes, attendance, fee ledger and guardian communication."},
            {"name":"WorkflowGenius AI","category":"Workflow automation","division":"Maina-AI","summary":"Template-led workflows with triggers, actions, run history and approval gates."},
        ]
        for product in product_rows:\n            product["status"] = "Planned · brief only"\n            if product["name"] == "AutoBiz AI":\n                product["status"] = "MVP added · live test pending"\n        return page("Vanman Group Divisions", """<div class=heading><div><div class=eyebrow>VANMAN GROUP · DIVISION DIRECTORY</div><h1>One group. Connected businesses.</h1><p class=muted>Central platform services support the divisions; each business area should retain workspace-level access controls and isolated records.</p></div><a class='button secondary' href="{{ url_for('vanman_cybershield.index') }}">Open CyberShield AI</a></div>
        <section class=panel><h2>Group divisions</h2><div class=cards>{% for d in division_rows %}<article class=card><div class=eyebrow>{{ d.status }}</div><h3>{{ d.name }}</h3><p>{{ d.focus }}</p>{% if d.name=='CyberShield AI' %}<a href="{{ url_for('vanman_cybershield.index') }}">Open division →</a>{% endif %}</article>{% endfor %}</div></section>
        <section class=panel><h2>SaaS product portfolio</h2><p class=muted>These ten concepts come from the uploaded development pack. They are planning briefs, not finished or launched products. Build and validate one product first.</p><div class=cards>{% for p in product_rows %}<article class=card><div class=eyebrow>{{ p.division }} · {{ p.category }}</div><h3>{{ p.name }}</h3><p>{{ p.summary }}</p><span class=role>{{ p.status }}</span></article>{% endfor %}</div></section>
        <section class='panel warning'><h2>Shared group services</h2><p class=muted>Central identity and workspace management, team permissions, subscriptions, Paystack billing, file storage, developer APIs, delivery processing, administration and monitoring.</p><p class=muted>Product prices in the development pack are illustrative hypotheses only. No prices or paid services have been activated by this portfolio update.</p></section>""", division_rows=division_rows, product_rows=product_rows)

    app.register_blueprint(bp)
