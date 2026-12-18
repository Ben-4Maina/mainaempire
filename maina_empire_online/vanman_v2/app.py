"""Fresh Supabase-first Vanman platform. Start: gunicorn vanman_v2.app:app"""
import os,json,re,secrets,hashlib,hmac,time,threading,urllib.request,urllib.error
from uuid import UUID, uuid4
from decimal import Decimal,InvalidOperation
from contextlib import contextmanager
from functools import wraps
from flask import Flask,request,session,g,redirect,url_for,flash,jsonify,abort,render_template_string
from flask_wtf.csrf import CSRFProtect
from markupsafe import Markup
from sqlalchemy import create_engine,text
from sqlalchemy.engine import Engine
from vanman_v2.workspace_access import (workspace_billing_is_valid, route_exempt_from_workspace_plan, dashboard_modules_for_plan)
from vanman_v2.role_permissions import permission_for_route, role_has_permission
from vanman_v2.newsletter import register_newsletter_routes

app=Flask(__name__)

# Optional no-extra-service delivery consumer. It starts only after the first
# request in each Gunicorn process and remains disabled unless explicitly enabled.
_inline_delivery_worker_lock = threading.Lock()
_inline_delivery_worker_thread = None


def _run_inline_delivery_worker():
 try:
  from vanman_v2.worker import main as run_worker
  app.logger.info("Vanman V2 inline automatic delivery worker starting")
  run_worker()
 except Exception:
  app.logger.exception("Vanman V2 inline automatic delivery worker stopped unexpectedly")


def _start_inline_delivery_worker():
 global _inline_delivery_worker_thread
 if os.getenv("VANMAN_INLINE_DELIVERY_WORKER", "").strip() != "1":
  return False
 if not os.getenv("SUPABASE_DB_URL", "").strip() or not os.getenv("GEMINI_API_KEY", "").strip():
  app.logger.error("Inline delivery worker is enabled but SUPABASE_DB_URL or GEMINI_API_KEY is missing; worker was not started")
  return False
 with _inline_delivery_worker_lock:
  if _inline_delivery_worker_thread is not None and _inline_delivery_worker_thread.is_alive():
   return True
  _inline_delivery_worker_thread = threading.Thread(
   target=_run_inline_delivery_worker,
   name="vanman-v2-delivery-worker",
   daemon=True,
  )
  _inline_delivery_worker_thread.start()
  app.logger.info("Vanman V2 inline automatic delivery worker started")
  return True


@app.before_request
def _maybe_start_inline_delivery_worker():
 _start_inline_delivery_worker()
key=os.getenv("SECRET_KEY","")
if os.getenv("RENDER","").lower()=="true" and not key: raise RuntimeError("SECRET_KEY is required.")
app.config.update(SECRET_KEY=key or "local-dev-change-before-deploy",SESSION_COOKIE_HTTPONLY=True,
 SESSION_COOKIE_SECURE=os.getenv("RENDER","").lower()=="true",SESSION_COOKIE_SAMESITE="Lax",
 PERMANENT_SESSION_LIFETIME=1209600,MAX_CONTENT_LENGTH=12*1024*1024)
csrf=CSRFProtect(app); _engine=None; _uri=""
BASE="""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<link rel=icon type=image/svg+xml href="{{ url_for('static', filename='favicon.svg') }}">
<title>{{ title }} · Vanman</title><style>
:root{font-family:Inter,ui-sans-serif,system-ui;color:#172033;background:#f5f7fb}*{box-sizing:border-box}body{margin:0}.top{background:#101c34;color:white;padding:15px max(22px,calc((100% - 1160px)/2));display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap}.brand{font-weight:850;letter-spacing:.12em;color:white;text-decoration:none}.brand span{display:inline-grid;place-items:center;background:#6b8cff;color:#fff;width:34px;height:34px;border-radius:10px;margin-right:9px}.brand small{display:block;font-size:9px;letter-spacing:.16em;color:#9daecb;margin-left:44px;margin-top:-7px}.nav{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.nav a,.nav button{color:#dbe4f7;text-decoration:none;font-size:12px;background:none;border:0;cursor:pointer}.nav .nav-link{display:inline-flex;align-items:center;min-height:34px;padding:8px 10px;border:1px solid transparent;border-radius:9px;white-space:nowrap}.nav .nav-link:hover{background:#1a2b47;border-color:#304768;color:#fff}.nav form button{padding:8px 10px;border-radius:9px}.nav form button:hover{background:#1a2b47}.nav{max-width:100%}@media(max-width:900px){.top{align-items:flex-start}.nav{width:100%;overflow-x:auto;flex-wrap:nowrap;padding:3px 0 7px;scrollbar-width:thin}.nav .nav-link{flex:0 0 auto}}.nav-menu{position:relative;color:#dbe4f7;font-size:13px}.nav-menu summary{cursor:pointer;list-style:none}.nav-menu summary::-webkit-details-marker{display:none}.nav-dropdown{position:absolute;right:0;top:28px;z-index:20;min-width:205px;max-height:70vh;overflow:auto;padding:9px;background:#fff;border:1px solid #e5eaf3;border-radius:12px;box-shadow:0 12px 30px #07152a30}.nav-dropdown a{display:block;color:#20304b;padding:9px 11px;border-radius:7px}.nav-dropdown a:hover{background:#edf2ff}.wrap{max-width:1160px;margin:36px auto;padding:0 22px;min-height:72vh}.hero{padding:65px 0 55px}.eyebrow{font-size:11px;font-weight:800;letter-spacing:.16em;color:#5474d8;text-transform:uppercase}.hero h1{font-size:clamp(42px,7vw,72px);line-height:1.04;letter-spacing:-.055em;margin:17px 0}.hero h1 span{color:#5979df}.hero p{font-size:18px;color:#65718a;max-width:650px;line-height:1.7}.button{display:inline-block;background:#315be8;color:white;border:0;border-radius:10px;padding:12px 18px;font-weight:700;text-decoration:none;cursor:pointer}.secondary{background:white;color:#28416d;border:1px solid #dce3f0}.button.full{width:100%;text-align:center}.button.small{padding:8px 12px;font-size:12px}.cards,.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin:22px 0 34px}.card,.panel,.metric,.auth{background:white;border:1px solid #e5eaf3;border-radius:16px;padding:22px;box-shadow:0 5px 20px #15284a08}.card h3,.panel h2{margin:10px 0}.card p,.muted{color:#68758d;line-height:1.6}.card a{color:#315be8;text-decoration:none;font-weight:700}.metric span,.metric small{display:block;color:#738098;font-size:13px}.metric strong{display:block;font-size:29px;margin:8px 0}.heading{display:flex;justify-content:space-between;align-items:end;gap:18px;flex-wrap:wrap;margin-bottom:24px}.heading h1{font-size:36px;letter-spacing:-.04em;margin:8px 0}.role,.status{font-size:11px;background:#edf2ff;color:#3659bc;padding:6px 9px;border-radius:20px}.split{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}.auth{max-width:460px;margin:45px auto;padding:32px}.auth h1{font-size:32px;margin:8px 0}.auth p{color:#68758d}.field{display:block;margin:15px 0;font-size:13px;font-weight:700}.field input,.field textarea,.field select{display:block;width:100%;padding:12px;margin-top:7px;border:1px solid #dbe2ee;border-radius:9px;font:inherit;background:#fff}.notice{padding:12px 15px;border-radius:10px;margin:10px 0;background:#eaf1ff;color:#23458e}.notice.error{background:#fff0ef;color:#9e2d26}.notice.success{background:#eaf8f0;color:#17623b}.table{width:100%;border-collapse:collapse}.table th,.table td{text-align:left;padding:12px;border-bottom:1px solid #edf0f5;font-size:13px}.table th{color:#77839a}.row{display:flex;justify-content:space-between;gap:14px;align-items:center;padding:13px 0;border-bottom:1px solid #edf0f5}.row small{display:block;color:#77839a;margin-top:5px}.inline{display:inline}.price{font-size:21px;font-weight:800;margin:12px 0}.footer{text-align:center;color:#8a94a8;font-size:12px;padding:25px}.brief{font-size:12px;color:#718099}.keybox{overflow-wrap:anywhere;background:#101c34;color:#fff;padding:15px;border-radius:9px}.warning{border-color:#f3d49b;background:#fffaf0}
/* Vanman dark workspace and public home theme */
:root{color-scheme:dark;font-family:Inter,ui-sans-serif,system-ui;color:#e8edf7;background:#070b14}
html,body{background:#070b14!important;color:#e8edf7!important}
.wrap{color:#e8edf7}
.card,.panel,.metric,.auth,.pricing-card,.dash-kpi,.dash-panel,.dash-product-card,.suite-kpi{background:#101827!important;color:#e8edf7!important;border-color:#263449!important;box-shadow:0 10px 30px #0005}
.card p,.panel p,.muted,.metric span,.metric small,.pricing-card ul,.pricing-hero p,.pricing-product>p,.pricing-card .price small,.dash-kpi span,.dash-kpi small,.dash-sub,.suite-kpi span,.suite-kpi small{color:#a8b5c9!important}
h1,h2,h3,h4,strong,.metric strong,.dash-kpi strong,.suite-kpi strong{color:#f3f6fc}
.field input,.field textarea,.field select,input,textarea,select{background:#0b1220!important;color:#e8edf7!important;border-color:#33445d!important}
.table th,.table td,.row{border-color:#263449!important}
.nav-dropdown{background:#101827!important;border-color:#263449!important}.nav-dropdown a{color:#e8edf7!important}
.pricing-card.popular{border-color:#6588ff!important}
.pricing-notice,.notice{background:#18263b!important;color:#dbe7ff!important;border-color:#344967!important}
.notice.error{background:#3a1c24!important;color:#ffd8dc!important}
.notice.success{background:#123326!important;color:#c8f7df!important}
.bundle-panel,.dash-hero{background:linear-gradient(120deg,#101a2c,#1c3158)!important}
a{color:#91b2ff}
/* Vanman One professional design system — shared by every page rendered through BASE. */
:root{--vm-bg:#080e19;--vm-surface:#101a2b;--vm-surface-2:#142238;--vm-border:#293b55;--vm-text:#f2f6fc;--vm-muted:#a9b7ca;--vm-blue:#5b8cff;--vm-teal:#36c5b4;--vm-radius:16px;--vm-shadow:0 14px 38px #0005}
body{font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;line-height:1.55;letter-spacing:.002em}
.top{position:sticky;top:0;z-index:50;min-height:76px;padding:13px max(22px,calc((100% - 1240px)/2));background:rgba(10,19,34,.94);border-bottom:1px solid #263750;backdrop-filter:blur(16px)}
.brand{font-size:14px;letter-spacing:.13em}.brand span{background:linear-gradient(145deg,#6f9bff,#3768db);box-shadow:0 5px 18px #386be955}
.nav{gap:5px}.nav .nav-link{font-weight:650;font-size:12px;color:#c6d3e7;transition:background .18s,border-color .18s}
.nav .nav-link:hover,.nav-menu[open]>.nav-link{background:#1a2c46;border-color:#385476}
.nav-dropdown{min-width:230px;padding:8px;background:#111d30!important;border-color:#30445f!important;box-shadow:0 20px 50px #0009}
.nav-dropdown a{padding:10px 12px;font-size:12px;color:#e4ecf8!important}.nav-dropdown a:hover{background:#1d3351}
.wrap{max-width:1240px;margin:34px auto 48px;padding:0 26px;min-height:74vh}
h1,h2,h3,h4{line-height:1.2;letter-spacing:-.025em}
h1{font-weight:780}h2{font-weight:720}h3{font-weight:680}
.heading{align-items:center;margin:0 0 26px}.heading h1{font-size:clamp(28px,4vw,38px);margin:7px 0 9px}
.eyebrow{color:#86aaff;font-size:10px;letter-spacing:.17em}
.card,.panel,.metric,.auth,.pricing-card,.dash-kpi,.dash-panel,.dash-product-card,.suite-kpi,.plan-card,.suite-action{border-radius:var(--vm-radius)!important;border:1px solid var(--vm-border)!important;background:linear-gradient(160deg,#121f32,#0f1929)!important;box-shadow:var(--vm-shadow)!important}
.card,.panel,.metric,.auth,.pricing-card,.plan-card{padding:23px}
.card,.suite-action,.dash-product-card{transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease}
.card:hover,.suite-action:hover,.dash-product-card:hover{transform:translateY(-2px);border-color:#496b9b!important;box-shadow:0 18px 42px #0007!important}
.cards,.metrics{gap:17px;margin:22px 0 30px}
.metric{min-height:120px;display:flex;flex-direction:column;justify-content:center}
.metric strong,.dash-kpi strong{font-size:clamp(25px,3vw,32px);font-weight:760;letter-spacing:-.04em;font-variant-numeric:tabular-nums}
.metric span,.metric small,.dash-kpi span,.dash-kpi small{font-size:12px;letter-spacing:.015em}
.panel h2,.card h3{margin-top:2px}
.button,button{font:inherit;font-weight:680;border-radius:10px;transition:transform .15s ease,filter .15s ease,background .15s ease}
.button{background:linear-gradient(135deg,#477cf0,#3262d4);box-shadow:0 7px 18px #3262d433;padding:11px 17px}
.button:hover,button:hover{filter:brightness(1.09);transform:translateY(-1px)}
.button.secondary{background:#172840;color:#dce8fa;border:1px solid #3a506e;box-shadow:none}
.button.small{padding:8px 12px}
input,textarea,select,.field input,.field textarea,.field select{border-radius:10px!important;min-height:42px;padding:10px 12px!important}
textarea{min-height:110px}
input:focus,textarea:focus,select:focus,button:focus-visible,a:focus-visible{outline:2px solid #6b9cff!important;outline-offset:2px}
.table{border-collapse:separate;border-spacing:0;overflow:hidden;border:1px solid #293b55;border-radius:12px}
.table th{background:#17263c;color:#bdcbe0;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.07em}
.table td{color:#e0e8f4}.table th,.table td{padding:13px 15px}
.table tr:last-child td{border-bottom:0}
.row{padding:15px 2px}
.role,.status{background:#1a3150;color:#bcd2ff;border:1px solid #35547a;font-weight:700}
.notice{border:1px solid #344967;border-radius:12px;padding:13px 16px}
.footer{border-top:1px solid #1b2a40;margin-top:30px;color:#8495ad}
hr{border:0;border-top:1px solid #293b55;margin:22px 0}
img{max-width:100%;height:auto}
@media(max-width:760px){.top{position:relative;padding:13px 16px}.wrap{margin:24px auto 34px;padding:0 16px}.heading h1{font-size:29px}.card,.panel,.metric,.auth,.pricing-card,.plan-card{padding:18px}.table{display:block;overflow-x:auto;white-space:nowrap}.nav{gap:3px}.nav .nav-link{font-size:11px;padding:7px 8px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
/* Authenticated navigation lives only in a persistent left sidebar. */
.workspace-shell .top{position:relative;z-index:60;min-height:76px;padding:13px 28px 13px 286px;justify-content:flex-start;background:#0b1526;border-bottom:1px solid #263750}
.workspace-shell .brand{white-space:nowrap}
.workspace-shell .nav{position:fixed;z-index:55;left:0;top:76px;bottom:0;width:258px;max-width:258px;padding:20px 14px 24px;display:flex;flex-direction:column;align-items:stretch;justify-content:flex-start;gap:12px;overflow-y:auto;overflow-x:hidden;flex-wrap:nowrap;background:#0d192b;border-right:1px solid #2a3d58;box-shadow:10px 0 35px #0003}
.workspace-shell .nav>.nav-link{width:100%;justify-content:flex-start;padding:12px 13px;min-height:44px;border-radius:10px;background:#172943;border:1px solid #2d4565;color:#f0f5ff;font-size:13px}
.workspace-shell .nav-menu{display:block;width:100%;padding:9px 8px 7px;border:1px solid #263b56;border-radius:12px;background:#111f33}
.workspace-shell .nav-menu summary{display:block;padding:4px 7px 9px;color:#8eaddd;font-size:10px;font-weight:850;letter-spacing:.12em;cursor:default}
.workspace-shell .nav-menu summary:after{content:"";display:none}
.workspace-shell .nav-dropdown{position:static;display:block;min-width:0;max-height:none;overflow:visible;padding:0;background:transparent!important;border:0!important;border-radius:0;box-shadow:none}
.workspace-shell .nav-dropdown a{display:flex;align-items:center;min-height:39px;margin:2px 0;padding:9px 10px;border-radius:8px;color:#dce7f7!important;font-size:12px;font-weight:600}
.workspace-shell .nav-dropdown a:hover{background:#203653}
.workspace-shell .nav form{margin-top:auto;padding-top:12px;border-top:1px solid #2a3d58}
.workspace-shell .nav form button{width:100%;min-height:42px;text-align:left;padding:10px 12px;color:#ffced3;background:#351e2a;border:1px solid #663444;border-radius:9px}
.workspace-shell .wrap{max-width:1440px;margin:30px 32px 44px 286px;padding:0 28px;min-height:76vh}
.workspace-shell .footer{margin-left:258px}
@media(max-width:900px){
.workspace-shell .top{padding:12px 12px 12px 234px;min-height:68px}
.workspace-shell .nav{top:68px;width:220px;max-width:220px;padding:14px 10px 18px;gap:8px}
.workspace-shell .nav>.nav-link{min-height:40px;padding:10px 9px;font-size:11px}
.workspace-shell .nav-menu{padding:7px}
.workspace-shell .nav-menu summary{font-size:9px}
.workspace-shell .nav-dropdown a{font-size:11px;min-height:35px;padding:8px}
.workspace-shell .wrap{width:calc(100% - 232px);max-width:none;margin:22px 12px 34px 232px;padding:0 8px;min-height:76vh}
.workspace-shell .footer{margin-left:220px}
.workspace-shell .heading h1{font-size:26px}
.workspace-shell .cards,.workspace-shell .metrics{grid-template-columns:1fr}
}
@media(max-width:420px){
.workspace-shell .top{padding-left:226px}
.workspace-shell .nav{width:212px;max-width:212px;padding-left:8px;padding-right:8px}
.workspace-shell .wrap{width:calc(100% - 220px);margin-left:220px;margin-right:8px;padding:0 4px}
.workspace-shell .footer{margin-left:212px}
}
/* Public landing and plan pages have no navigation links. */
.public-shell .nav{display:none!important}
@media(max-width:760px){
.public-shell .top{display:block;padding:14px 16px}
.public-shell .hero{padding:36px 0 30px}
.public-shell .hero h1{font-size:clamp(34px,10vw,52px)}
.public-shell .wrap{margin:20px auto 28px;padding:0 16px}
.public-shell .vo-grid,.public-shell .cards,.public-shell .metrics{grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}
}

/* Workspace navigation remains usable on tablets and phones on every route. */
@media(max-width:760px){
.workspace-shell .top{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:10px 14px;min-height:0}
.workspace-shell .nav{position:relative;inset:auto;width:100%;max-width:100%;height:auto;max-height:44px;min-height:42px;padding:3px 0 7px;display:flex;flex-direction:row;align-items:center;gap:7px;overflow-x:auto;overflow-y:hidden;flex-wrap:nowrap;border:0;border-top:1px solid #263750;background:transparent;box-shadow:none;scrollbar-width:thin}
.workspace-shell .nav>.nav-link{flex:0 0 auto;width:auto;min-height:34px;padding:7px 10px;font-size:11px;white-space:nowrap}
.workspace-shell .nav-menu{position:relative;flex:0 0 auto;width:auto;min-width:132px;padding:0;border:0;background:transparent}
.workspace-shell .nav-menu summary{padding:8px 10px;min-height:34px;white-space:nowrap;border:1px solid #30445f;border-radius:8px;background:#172943;color:#e4ecf8;font-size:10px}
.workspace-shell .nav-menu[open] .nav-dropdown{position:absolute;top:38px;left:0;z-index:80;display:block;min-width:210px;max-height:65vh;overflow:auto;padding:8px;background:#111d30!important;border:1px solid #30445f!important;border-radius:10px;box-shadow:0 15px 40px #0009}
.workspace-shell .nav-menu:not([open]) .nav-dropdown{display:none}
.workspace-shell .nav form{flex:0 0 auto;margin:0;padding:0;border:0}
.workspace-shell .nav form button{width:auto;min-height:34px;padding:7px 10px;font-size:11px;white-space:nowrap}
.workspace-shell .wrap{width:auto;max-width:none;margin:20px 16px 32px;padding:0;min-height:65vh}
.workspace-shell .footer{margin-left:0}
.workspace-shell .cards,.workspace-shell .metrics{grid-template-columns:repeat(2,minmax(0,1fr))}
.workspace-shell .split{grid-template-columns:minmax(0,1fr)}
.workspace-shell .heading{align-items:flex-start}
.workspace-shell .table{display:block;max-width:100%;overflow-x:auto}
}
@media(max-width:560px){
.workspace-shell .wrap{margin:16px 12px 26px}
.workspace-shell .cards,.workspace-shell .metrics{grid-template-columns:minmax(0,1fr)}
.workspace-shell .heading h1{font-size:clamp(23px,7vw,30px);overflow-wrap:anywhere}
.workspace-shell .row{align-items:flex-start;flex-wrap:wrap}
.workspace-shell .auth{width:100%;max-width:100%;margin:20px auto;padding:20px}
.workspace-shell .table th,.workspace-shell .table td{padding:9px;font-size:11px}
}
@media(max-width:360px){
.workspace-shell .top{padding:8px 10px}
.workspace-shell .brand{font-size:11px;letter-spacing:.08em}
.workspace-shell .nav{gap:5px}
.workspace-shell .nav>.nav-link{padding:6px 8px;font-size:10px}
.workspace-shell .wrap{margin:14px 9px 22px}
}

/* Full-width workspace layout: replace the fixed left rail with a top navigation bar. */
.workspace-shell{background:#f4f7fc;color:#142541;overflow-x:hidden}
.workspace-shell .top{position:relative;top:auto;left:auto;right:auto;z-index:60;width:100%;min-height:0;padding:16px clamp(14px,2.2vw,34px);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;background:#071b38;border:0;border-bottom:1px solid #203b5d}
.workspace-shell .brand{color:#fff}
.workspace-shell .brand span{background:linear-gradient(145deg,#69baff,#2468d5)}
.workspace-shell .nav{position:relative;inset:auto;order:2;flex:1 0 100%;width:100%;max-width:none;height:auto;max-height:none;min-height:0;margin:0;padding:12px 0 0;display:flex;flex-direction:row;align-items:center;justify-content:flex-start;gap:7px;overflow:visible;flex-wrap:wrap;background:transparent;border:0;border-top:1px solid #203b5d;box-shadow:none}
.workspace-shell .nav>.nav-link{flex:0 0 auto;width:auto;min-height:36px;padding:8px 11px;border-radius:8px;background:#102b4d;border:1px solid #29496f;color:#eaf3ff;font-size:11px;white-space:nowrap}
.workspace-shell .nav>.nav-link:hover{background:#1a4270;border-color:#69baff;color:#fff}
.workspace-shell .nav-menu{position:relative;display:block;flex:0 0 auto;width:auto;min-width:0;padding:0;border:0;background:transparent;color:#eaf3ff}
.workspace-shell .nav-menu summary{padding:8px 11px;min-height:36px;border:1px solid #29496f;border-radius:8px;background:#102b4d;color:#eaf3ff;font-size:11px;font-weight:700;letter-spacing:0;white-space:nowrap;cursor:pointer}
.workspace-shell .nav-menu summary:after{content:"⌄";display:inline;margin-left:8px}
.workspace-shell .nav-menu[open] .nav-dropdown{position:absolute;top:40px;left:0;right:auto;z-index:90;display:block;min-width:220px;max-height:65vh;overflow:auto;padding:8px;background:#fff!important;border:1px solid #dbe5f2!important;border-radius:10px;box-shadow:0 16px 38px #071b3830}
.workspace-shell .nav-menu:not([open]) .nav-dropdown{display:none}
.workspace-shell .nav-dropdown a{color:#203653!important}
.workspace-shell .nav-dropdown a:hover{background:#eaf2ff}
.workspace-shell .nav form{flex:0 0 auto;margin:0 0 0 auto;padding:0;border:0}
.workspace-shell .nav form button{width:auto;min-height:36px;padding:8px 12px;background:#3b2330;border:1px solid #754255;border-radius:8px;color:#ffe1e8;font-size:11px;white-space:nowrap}
.workspace-shell .wrap{width:100%;max-width:none;margin:0;padding:clamp(18px,2.2vw,34px);min-height:calc(100vh - 150px);color:#142541}
.workspace-shell .footer{width:100%;margin:0;padding:24px clamp(18px,2.2vw,34px);background:#071b38;color:#aebfd4}
.workspace-shell .button{background:#2468d5}
.workspace-shell .button.secondary{background:#fff;color:#21436f;border-color:#d7e3f2}
.workspace-shell .role,.workspace-shell .status{background:#eaf2ff;color:#245cb2}
.workspace-shell .notice{border-color:#c8dcf6;background:#edf5ff;color:#214a83}
@media(max-width:760px){
 .workspace-shell .top{padding:13px 14px;gap:10px}
 .workspace-shell .nav{position:relative;inset:auto;width:100%;max-width:100%;height:auto;max-height:46px;min-height:42px;padding:8px 0 5px;display:flex;flex-direction:row;flex-wrap:nowrap;align-items:center;gap:6px;overflow-x:auto;overflow-y:hidden;scrollbar-width:thin;border-top:1px solid #203b5d}
 .workspace-shell .nav>.nav-link,.workspace-shell .nav-menu summary,.workspace-shell .nav form button{flex:0 0 auto;min-height:34px;padding:7px 9px;font-size:10px}
 .workspace-shell .nav-menu{flex:0 0 auto}
 .workspace-shell .nav-menu[open] .nav-dropdown{position:fixed;top:auto;left:12px;right:12px;bottom:12px;z-index:100;max-height:65vh;min-width:0}
 .workspace-shell .nav form{margin-left:0}
 .workspace-shell .wrap{width:100%;max-width:none;margin:0;padding:18px 14px;min-height:65vh}
 .workspace-shell .footer{margin:0;padding:20px 14px}
}
@media(max-width:420px){
 .workspace-shell .top{padding:11px 10px}
 .workspace-shell .wrap{padding:15px 10px}
 .workspace-shell .nav{gap:5px}
}


/* Vanman One premium design refresh: calm mineral palette, editorial hierarchy, no AI-template gradients. */
:root{color-scheme:light;--vm-bg:#f6f4ef;--vm-surface:#fffefa;--vm-surface-2:#f2efe8;--vm-border:#e5dfd4;--vm-text:#202a2d;--vm-muted:#68736f;--vm-blue:#263e42;--vm-teal:#b28a4b;--vm-radius:8px;--vm-shadow:0 8px 28px #23332b0a}
html,body{background:#f6f4ef!important;color:#202a2d!important}
body{font-family:Inter,"DM Sans",system-ui,sans-serif!important;letter-spacing:0}
.top{background:#fffefa!important;color:#202a2d!important;border-bottom:1px solid #e5dfd4!important;box-shadow:0 3px 16px #1b2a2508!important;backdrop-filter:none!important}
.brand{color:#202a2d!important;letter-spacing:.1em!important}.brand span{background:#b28a4b!important;color:#fff!important;box-shadow:none!important;border-radius:7px!important}
.brand small{color:#737a73!important}
.nav .nav-link{color:#4e5b57!important;border-radius:6px!important}.nav .nav-link:hover{background:#f2efe8!important;border-color:#e5dfd4!important;color:#202a2d!important}
.nav-menu{color:#4e5b57!important}
.nav-dropdown{background:#fffefa!important;border-color:#e5dfd4!important;box-shadow:0 15px 40px #24322b18!important}
.nav-dropdown a{color:#35433f!important}.nav-dropdown a:hover{background:#f3f0e9!important}
.wrap{max-width:1320px!important;color:#202a2d!important}
h1,h2,h3,h4,.heading h1,.metric strong{color:#202a2d!important;letter-spacing:-.035em}
.eyebrow{color:#92713f!important;letter-spacing:.16em}
.card,.panel,.metric,.auth,.pricing-card,.dash-kpi,.dash-panel,.dash-product-card,.suite-kpi,.plan-card,.suite-action{background:#fffefa!important;color:#202a2d!important;border:1px solid #e5dfd4!important;border-radius:8px!important;box-shadow:0 8px 26px #23332b08!important}
.card p,.panel p,.muted,.metric span,.metric small,.dash-kpi span,.dash-kpi small,.pricing-hero p{color:#68736f!important}
.button,.button.primary{background:#263e42!important;color:#fff!important;border:1px solid #263e42!important;border-radius:5px!important;box-shadow:none!important}
.button:hover{background:#1c3033!important;filter:none!important}
.button.secondary{background:#f4f1ea!important;color:#35433f!important;border-color:#ded7ca!important}
input,textarea,select,.field input,.field textarea,.field select{background:#fff!important;color:#202a2d!important;border:1px solid #dcd6ca!important;border-radius:5px!important}
.table th{background:#f3f0e9!important;color:#68736f!important}.table td,.table th{border-color:#e8e2d8!important}
.row{border-color:#e8e2d8!important}
.role,.status{background:#f0eadf!important;color:#765a32!important;border:1px solid #e1d4bf!important}
.notice{background:#f4f0e7!important;color:#4b5149!important;border-color:#e4dccd!important}
.notice.success{background:#eaf2eb!important;color:#315d3b!important}.notice.error{background:#f8e9e6!important;color:#9a4139!important}
.footer{border-color:#e5dfd4!important;color:#788079!important}
.bundle-panel,.dash-hero{background:#eae5d9!important;color:#202a2d!important}
a{color:#8c6b3b}
.auth{background:#fffefa!important}
@media(max-width:900px){.top{padding:13px 18px!important}.nav{overflow-x:auto!important}.wrap{margin:24px auto 38px!important;padding:0 18px!important}}
/* Landing page: restrained ivory, deep green-black and brass details. */
body .vm-home{background:#f6f4ef!important;color:#202a2d!important;border-radius:0!important}
body .vm-home .vm-nav{background:#fffefa!important;border-color:#e5dfd4!important;box-shadow:none!important}
body .vm-home .vm-wordmark{color:#202a2d!important}body .vm-home .vm-wordmark small{color:#778078!important}
body .vm-home .vm-mark{background:#b28a4b!important;color:#fff!important;border-radius:5px!important}
body .vm-home .vm-navlinks a{color:#45534e!important}
body .vm-home .vm-navlinks .vm-nav-cta{background:#263e42!important;color:#fff!important;border:1px solid #263e42!important;border-radius:4px!important}
body .vm-home .vm-hero h1{font-family:Georgia,"Times New Roman",serif!important;font-weight:500!important;color:#202a2d!important;letter-spacing:-.055em!important}
body .vm-home .vm-hero h1 span{background:none!important;color:#a27b43!important}
body .vm-home .vm-eyebrow{color:#98723d!important}
body .vm-home .vm-hero-copy>p{color:#68736f!important}
body .vm-home .vm-button{background:#263e42!important;border:1px solid #263e42!important;border-radius:4px!important;box-shadow:none!important}
body .vm-home .vm-button.alt{background:transparent!important;color:#263e42!important;border-color:#cfc8bb!important}
body .vm-home .vm-proof{color:#68736f!important}
body .vm-home .vm-preview{background:#263e42!important;border:1px solid #405654!important;border-radius:5px!important;box-shadow:0 24px 55px #20322c18!important}
body .vm-home .vm-preview-head{border-color:#4a605b!important;color:#f6f3eb!important}
body .vm-home .vm-kpi,body .vm-home .vm-preview-panel{background:#304846!important;border-color:#4a605b!important;border-radius:4px!important}
body .vm-home .vm-kpi strong,body .vm-home .vm-preview-panel h3{color:#fff!important}
body .vm-home .vm-kpi small,body .vm-home .vm-kpi em,body .vm-home .vm-task{color:#d3d8ce!important}
body .vm-home .vm-bars i{background:#c3a16a!important}
body .vm-home .vm-section{border-color:#e5dfd4!important}
body .vm-home .vm-section h2{font-family:Georgia,"Times New Roman",serif!important;font-weight:500!important;color:#202a2d!important}
body .vm-home .vm-section-intro{color:#68736f!important}
body .vm-home .vm-card,body .vm-home .vm-division,body .vm-home .vm-steps{background:#fffefa!important;border:1px solid #e5dfd4!important;border-radius:5px!important;box-shadow:none!important}
body .vm-home .vm-card h3,body .vm-home .vm-division b,body .vm-home .vm-step h3{color:#202a2d!important}
body .vm-home .vm-card p,body .vm-home .vm-division span,body .vm-home .vm-step p{color:#68736f!important}
body .vm-home .vm-icon{background:#f0eadf!important;color:#8c6b3b!important;border-radius:4px!important}
body .vm-home .vm-step{border-color:#e5dfd4!important}
body .vm-home .vm-price{color:#202a2d!important}
body .vm-home .vm-plan.featured{background:#f1ede4!important;border-color:#b28a4b!important}
body .vm-home .vm-plan li{color:#59655f!important}
body .vm-home .vm-cta{background:#e9e4d9!important;border:1px solid #dcd3c3!important;border-radius:5px!important}
body .vm-home .vm-cta h2{color:#202a2d!important}
body .vm-home .vm-cta p,body .vm-home .vm-note{color:#68736f!important}
body .vm-home .vm-footer{color:#778079!important}


/* Vanman V2 branded in-app navigation loader */
#vanman-loading{position:fixed;inset:0;z-index:99999;display:grid;place-items:center;padding:24px;background:#08110f;color:#f4f1e8;opacity:1;visibility:visible;transition:opacity .22s ease,visibility .22s ease}
#vanman-loading[hidden]{display:none}
#vanman-loading .vm-loader-card{width:min(100%,420px);text-align:center}
#vanman-loading .vm-loader-mark{display:inline-grid;place-items:center;width:58px;height:58px;margin-bottom:20px;border:1px solid #b28a4b;border-radius:12px;background:#263e42;color:#fff;font-size:27px;font-weight:850;letter-spacing:-.06em;box-shadow:0 12px 34px #0006}
#vanman-loading .vm-loader-name{margin:0;color:#f6f4ef;font-size:clamp(22px,5vw,30px);font-weight:800;letter-spacing:.15em}
#vanman-loading .vm-loader-caption{margin:10px 0 28px;color:#b8c1b9;font-size:11px;letter-spacing:.19em;text-transform:uppercase}
#vanman-loading .vm-loader-status{margin:0 0 13px;color:#d6c19c;font-size:13px}
#vanman-loading .vm-loader-track{height:4px;overflow:hidden;border-radius:20px;background:#263b36}
#vanman-loading .vm-loader-bar{width:38%;height:100%;border-radius:20px;background:linear-gradient(90deg,#8c6b3b,#d6b779);animation:vm-loading-progress 1.15s ease-in-out infinite alternate}
@keyframes vm-loading-progress{from{transform:translateX(-15%)}to{transform:translateX(180%)}}
@media(prefers-reduced-motion:reduce){ #vanman-loading .vm-loader-bar{animation:none;width:100%}#vanman-loading{transition:none}}
</style></head><body class="{% if user %}workspace-shell{% else %}public-shell{% endif %}">
<div id="vanman-loading" hidden role="status" aria-live="polite" aria-label="Vanman is loading">
  <div class="vm-loader-card">
    <div class="vm-loader-mark" aria-hidden="true">V</div>
    <p class="vm-loader-name">VANMAN</p>
    <p class="vm-loader-caption">Business operating system</p>
    <p class="vm-loader-status">Preparing your workspace…</p>
    <div class="vm-loader-track" aria-hidden="true"><div class="vm-loader-bar"></div></div>
  </div>
</div>
<header class=top><a class=brand href="{{ url_for('home') }}"><span>V</span>VANMAN ONE<small>UNIFIED BUSINESS OPERATING SYSTEM</small></a><nav class=nav aria-label="Workspace navigation">{% if user %}
<a class="nav-link" href="{{ url_for('dashboard') }}">Overview</a>
<a class="nav-link" href="{{ url_for('vanman_finance_mvp.overview') }}">Business overview</a>
<a class="nav-link" href="{{ url_for('vanman_finance_mvp.invoices') }}">Invoices</a>
<a class="nav-link" href="{{ url_for('vanman_finance_mvp.expenses') }}">Expenses</a>
<a class="nav-link" href="{{ url_for('vanman_ops_mvp.team_messages') }}">Team messages</a>
<a class="nav-link" href="{{ url_for('vanman_ops_mvp.knowledge_base') }}">Knowledge base</a>
<a class="nav-link" href="{{ url_for('vanman_ops_mvp.approvals') }}">Approvals</a>
<a class="nav-link" href="{{ url_for('vanman_automation.index') }}">Automation Centre</a>
<a class="nav-link" href="{{ url_for('vanman_ops_mvp.field_service') }}">Field service</a>
<a class="nav-link" href="{{ url_for('crm') }}">CRM &amp; Sales</a>
<a class="nav-link" href="{{ url_for('vanman_suite.product',slug='profitpilot') }}">Finance &amp; Accounting</a>
<a class="nav-link" href="{{ url_for('vanman_suite.product',slug='commercepilot') }}">Inventory &amp; Fulfilment</a>
<a class="nav-link" href="{{ url_for('vanman_suite.product',slug='workflowgenius') }}">Projects &amp; Workflows</a>
<a class="nav-link" href="{{ url_for('vanman_suite.product',slug='supportbot') }}">Support &amp; Communications</a>
<a class="nav-link" href="{{ url_for('vanman_features.business_insights') }}">Analytics &amp; Growth</a>
<a class="nav-link" href="{{ url_for('revenue_forecast') }}">Forecasts</a>
<a class="nav-link" href="{{ url_for('vanman_ai.assistant') }}">Vanman Intelligence</a>
<a class="nav-link" href="{{ url_for('vanman_features.team') }}">People &amp; Permissions</a>
<a class="nav-link" href="{{ url_for('my_orders') }}">Orders &amp; Invoices</a>
<a class="nav-link" href="/app/files">Files &amp; Documents</a>
<a class="nav-link" href="{{ url_for('developer_apps') }}">Connect &amp; Developer</a>
<a class="nav-link" href="{{ url_for('vanman_features.business_settings') }}">Business Settings</a>
<a class="nav-link" href="{{ url_for('vanman_account.account_home') }}">Account &amp; Security</a>
<a class="nav-link" href="{{ url_for('vanman_features.plan_center') }}">Plan &amp; Access</a>

<form class=inline method=post action="{{ url_for('logout') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button>Sign out</button></form>
{% else %}{% endif %}</nav></header><main class=wrap>{% for category,msg in messages %}<div class="notice {{ category }}">{{ msg }}</div>{% endfor %}{{ body }}</main><footer class=footer>© {{ year }} Vanman Technologies · Secure business tools</footer>
<script>
(function(){
  var loader=document.getElementById("vanman-loading");
  if(!loader)return;
  var timer;
  function show(){loader.hidden=false;document.documentElement.setAttribute("aria-busy","true");}
  function hide(){loader.hidden=true;document.documentElement.removeAttribute("aria-busy");}
  document.addEventListener("click",function(event){
    var link=event.target.closest("a[href]");
    if(!link||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    if(link.target&&link.target!=="_self")return;
    if(link.hasAttribute("download"))return;
    var url;
    try{url=new URL(link.href,window.location.href);}catch(e){return;}
    if(url.origin!==window.location.origin)return;
    if(url.pathname===window.location.pathname&&url.search===window.location.search&&url.hash)return;
    if(link.getAttribute("href").trim().charAt(0)==="#")return;
    window.clearTimeout(timer);
    timer=window.setTimeout(show,90);
  },true);
  window.addEventListener("pageshow",hide);
  window.addEventListener("pagehide",function(){window.clearTimeout(timer);});
  window.addEventListener("load",hide);
})();
</script>
</body></html>"""

def page(title,body,**ctx):
 user=current_user()
 admin=bool(user and os.getenv("VANMAN_ADMIN_EMAIL","").strip().casefold()==user.get("email","").casefold())
 return render_template_string(BASE,title=title,body=Markup(render_template_string(body,**ctx)),
   user=user,admin=admin,messages=__import__("flask").get_flashed_messages(with_categories=True),
   year=__import__("datetime").datetime.now().year,csrf_token=__import__("flask_wtf.csrf",fromlist=["generate_csrf"]).generate_csrf)

def _database_url(uri):
 uri=(uri or "").strip()
 if uri.startswith("postgres://"): uri=uri.replace("postgres://","postgresql+psycopg://",1)
 elif uri.startswith("postgresql://"): uri=uri.replace("postgresql://","postgresql+psycopg://",1)
 # Supabase Session Pooler requires postgres.<project-ref>, not bare postgres.
 try:
  from urllib.parse import urlsplit,urlunsplit
  parsed=urlsplit(uri)
  project_host=urlsplit(os.getenv("SUPABASE_URL","")).hostname or ""
  project_ref=project_host.split(".")[0]
  if ((parsed.hostname or "").endswith(".pooler.supabase.com")
      and parsed.username=="postgres" and project_ref):
   auth="postgres."+project_ref
   if parsed.password is not None: auth+=":"+parsed.password
   netloc=auth+"@"+parsed.netloc.rsplit("@",1)[-1]
   uri=urlunsplit(parsed._replace(netloc=netloc))
 except Exception:
  pass
 return uri

def engine():
 global _engine,_uri
 uri=_database_url(os.getenv("SUPABASE_DB_URL",""))
 if not uri: raise RuntimeError("SUPABASE_DB_URL is not configured.")
 if uri!=_uri:
  if _engine: _engine.dispose()
  _engine=create_engine(uri,pool_pre_ping=True,pool_size=3,max_overflow=2,pool_recycle=300,future=True);_uri=uri
 return _engine

def configured(): return all(os.getenv(k,"").strip() for k in ("SUPABASE_URL","SUPABASE_ANON_KEY","SUPABASE_DB_URL"))

# Public marketing subscriptions are separate from workspace customer records.
register_newsletter_routes(app, engine, page)

def auth_call(path,payload=None,token=None):
 base=os.getenv("SUPABASE_URL","").rstrip("/"); anon=os.getenv("SUPABASE_ANON_KEY","")
 if not base or not anon: raise RuntimeError("Supabase Auth is not configured.")
 headers={"apikey":anon,"Content-Type":"application/json"}
 if token: headers["Authorization"]="Bearer "+token
 data=json.dumps(payload).encode() if payload is not None else None
 req=urllib.request.Request(base+"/auth/v1/"+path,data=data,headers=headers,method="POST" if data else "GET")
 try:
  with urllib.request.urlopen(req,timeout=15) as r:return json.loads(r.read().decode())
 except urllib.error.HTTPError as e:
  try:
   d=json.loads(e.read().decode());msg=d.get("msg") or d.get("message") or d.get("error_description") or "Authentication failed."
  except Exception:msg="Authentication failed."
  raise ValueError(str(msg)[:200]) from e
 except Exception as e: raise RuntimeError("Supabase Auth is unavailable. Try again.") from e

def current_user():
 if "v2user" in g:return g.v2user
 token=session.get("access_token")
 if not token:g.v2user=None;return None
 try:u=auth_call("user",token=token)
 except ValueError:
  refresh=session.get("refresh_token")
  try:
   d=auth_call("token?grant_type=refresh_token",{"refresh_token":refresh})
   session["access_token"]=d["access_token"];session["refresh_token"]=d.get("refresh_token",refresh);u=d["user"]
  except Exception:session.clear();u=None
 except Exception:u=None
 g.v2user=u;return u

def ensure_workspace(user, workspace_name=None):
 uid=user["id"];name=((user.get("user_metadata") or {}).get("full_name") or user.get("email","").split("@")[0] or "My").strip()
 organisation=(str(workspace_name or "").strip()[:100] or (name[:90]+" Workspace"))
 with engine().begin() as c:
  c.execute(text("insert into public.v2_profiles(id,full_name) values(cast(:u as uuid),:n) on conflict(id) do nothing"),{"u":uid,"n":name[:120]})
  exists=c.execute(text("select workspace_id from public.v2_workspace_members where user_id=cast(:u as uuid) limit 1"),{"u":uid}).first()
  if not exists:
   wid=str(uuid4());slug=re.sub(r"[^a-z0-9]+","-",organisation.lower()).strip("-")[:32] or "workspace"
   slug=slug+"-"+secrets.token_hex(3)
   c.execute(text("insert into public.v2_workspaces(id,name,slug,owner_id) values(cast(:id as uuid),:n,:s,cast(:u as uuid))"),{"id":wid,"n":organisation,"s":slug,"u":uid})
   c.execute(text("insert into public.v2_workspace_members(workspace_id,user_id,role) values(cast(:w as uuid),cast(:u as uuid),'owner')"),{"w":wid,"u":uid})

def require_login(fn):
 @wraps(fn)
 def wrapped(*a,**kw):
  u=current_user()
  if not u:return redirect(url_for("login",next=request.path))
  if not configured():abort(503)
  ensure_workspace(u);return fn(*a,**kw)
 return wrapped

def require_admin(fn):
 @wraps(fn)
 @require_login
 def wrapped(*a,**kw):
  expected=os.getenv("VANMAN_ADMIN_EMAIL","").strip().casefold()
  if not expected or not hmac.compare_digest(expected,current_user().get("email","").casefold()):abort(403)
  return fn(*a,**kw)
 return wrapped

@contextmanager
def user_db(user):
 claims=json.dumps({"sub":user["id"],"role":"authenticated","aud":"authenticated"})
 with engine().begin() as c:
  c.execute(text("set local role authenticated"))
  c.execute(text("select set_config('request.jwt.claim.sub',:u,true)"),{"u":user["id"]})
  c.execute(text("select set_config('request.jwt.claims',:v,true)"),{"v":claims})
  yield c

def workspace(user):
 active=session.get("active_workspace_id")
 with user_db(user) as c:
  r=None
  if active:
   r=c.execute(text("""select w.id::text id,w.name,w.slug,m.role from public.v2_workspaces w
    join public.v2_workspace_members m on m.workspace_id=w.id where m.user_id=cast(:u as uuid)
    and w.id=cast(:active as uuid) limit 1"""),{"u":user["id"],"active":active}).mappings().first()
  if not r:
   session.pop("active_workspace_id",None)
   r=c.execute(text("""select w.id::text id,w.name,w.slug,m.role from public.v2_workspaces w
    join public.v2_workspace_members m on m.workspace_id=w.id where m.user_id=cast(:u as uuid)
    order by m.created_at limit 1"""),{"u":user["id"]}).mappings().first()
  if not r:raise RuntimeError("Workspace membership not found.")
  return dict(r)

def workspace_can_write(workspace_context):
 """Only owners, admins and members may change workspace business records."""
 return bool(workspace_context and workspace_context.get("role") in ("owner", "admin", "member"))

class PaystackAPIError(RuntimeError):
 def __init__(self,http_status,body):
  body=body if isinstance(body,dict) else {}
  data=body.get("data") if isinstance(body.get("data"),dict) else {}
  meta=body.get("meta") if isinstance(body.get("meta"),dict) else {}
  self.http_status=http_status
  # Persist only allow-listed provider diagnostics. Never store request headers,
  # API keys, customer phone numbers, or arbitrary provider response fields.
  self.diagnostics={
   "http_status":http_status,
   "status":body.get("status"),
   "message":str(body.get("message") or "")[:300],
   "type":str(body.get("type") or "")[:80],
   "code":str(body.get("code") or "")[:100],
   "next_step":str(meta.get("next_step") or "")[:500],
   "data":{k:data[k] for k in ("status","reference","display_text","message","amount","currency","channel","account_reference") if k in data}
  }
  parts=[self.diagnostics["message"] or "Paystack rejected the request."]
  if data.get("status"):parts.append("charge state: "+str(data["status"])[:40])
  if data.get("message"):parts.append(str(data["message"])[:180])
  if meta.get("next_step"):parts.append("Next step: "+str(meta["next_step"])[:220])
  super().__init__("Paystack returned HTTP "+str(http_status)+": "+"; ".join(parts)+"; no payment was confirmed.")

def paystack(path,payload):
 key=os.getenv("PAYSTACK_SECRET_KEY","").strip()
 if not key:raise RuntimeError("Paystack test/live key is not configured.")
 req=urllib.request.Request("https://api.paystack.co/"+path,data=json.dumps(payload).encode(),
  headers={"Authorization":"Bearer "+key,"Content-Type":"application/json",
   "User-Agent":"Vanman/1.0 (+https://vanman-v2.onrender.com)"},method="POST")
 try:
  with urllib.request.urlopen(req,timeout=25) as r:d=json.loads(r.read().decode())
 except urllib.error.HTTPError as e:
  # Paystack's M-PESA charge is asynchronous. Some gateway responses can carry
  # a usable charge state in data even when the HTTP status is non-2xx.
  # Accept only a reference plus an explicit asynchronous state; never infer payment.
  body={};provider_data={}
  try:
   body=json.loads(e.read().decode())
   provider_data=body.get("data") if isinstance(body,dict) else None
   if (path=="charge" and isinstance(provider_data,dict)
       and provider_data.get("reference")
       and provider_data.get("status") in ("pay_offline","pending")):
    app.logger.info("Paystack charge returned an asynchronous state (HTTP %s, state=%s)",
     e.code,provider_data.get("status"))
    return provider_data
   detail=str(body.get("message") or body.get("error") or "Paystack rejected the request.")
   if isinstance(provider_data,dict):
    state=provider_data.get("status")
    if state:detail+=" (charge state: "+str(state)[:40]+")"
  except Exception:
   detail="Paystack rejected the request."
  app.logger.warning("Paystack API rejected request http_status=%s provider_code=%s provider_type=%s charge_state=%s",
   e.code, (body.get("code") if isinstance(body,dict) else None),
   (body.get("type") if isinstance(body,dict) else None),
   (provider_data.get("status") if isinstance(provider_data,dict) else None))
  raise PaystackAPIError(e.code,body) from e
 except urllib.error.URLError as e:
  reason=getattr(e,"reason",None)
  kind=type(reason).__name__ if reason is not None else "NetworkError"
  raise RuntimeError("Could not connect to Paystack ("+kind+"); no payment was confirmed. Please try again later.") from e
 except TimeoutError as e:
  raise RuntimeError("Paystack connection timed out; no payment was confirmed. Please try again later.") from e
 except Exception as e:
  app.logger.warning("Paystack request failed (%s)",type(e).__name__)
  raise RuntimeError("Paystack request failed; no payment was confirmed. Please try again later.") from e
 if not d.get("status"):raise PaystackAPIError(200,d)
 result=d.get("data") or {}
 if result.get("status")=="failed":
  raise PaystackAPIError(200,{"status":d.get("status"),"message":d.get("message"),"type":d.get("type"),"code":d.get("code"),"meta":d.get("meta"),"data":result})
 return result;

def minor(kes):return int((Decimal(str(kes))*100).quantize(Decimal("1")))


def payment_attempt_active(status):
 return status in ("initiated","pending")

def valid_signature(raw,headers):
 # Paystack may send both signature formats during migration. Validate each
 # independently: a configured but stale signing secret must not mask a valid
 # legacy signature, and neither format is accepted without a constant-time
 # HMAC comparison against the exact raw request bytes.
 modern=headers.get("Paystack-Signature","").strip()
 whsec=os.getenv("PAYSTACK_WEBHOOK_SECRET","").strip()
 if modern and whsec:
  t=None;signatures=[]
  malformed=False
  for part in modern.split(","):
   k,sep,v=part.strip().partition("=")
   if not sep:continue
   if k=="t":
    if t is not None or not v.isdigit():
     malformed=True
     break
    t=int(v)
   elif k=="v1":
    kid,colon,sig=v.partition(":")
    if colon:signatures.append(sig)
  if not malformed and t is not None and abs(int(time.time())-t)<=300:
   expected=hmac.new(whsec.encode(),str(t).encode()+b"."+raw,hashlib.sha512).hexdigest()
   if any(re.fullmatch(r"[0-9a-f]{128}",s) and hmac.compare_digest(expected,s) for s in signatures):
    return True

 # Transitional/deprecated header: Paystack signs the raw body with the API
 # secret key. Keep this strict fallback while the signing-secret header is
 # being configured; never accept a missing or malformed signature.
 old=headers.get("X-Paystack-Signature","").strip()
 secret=os.getenv("PAYSTACK_SECRET_KEY","").strip()
 if not old or not secret or not re.fullmatch(r"[0-9a-f]{128}",old):
  return False
 expected_old=hmac.new(secret.encode(),raw,hashlib.sha512).hexdigest()
 return hmac.compare_digest(expected_old,old)

@app.after_request
def headers(r):
 r.headers.setdefault("X-Content-Type-Options","nosniff");r.headers.setdefault("X-Frame-Options","DENY")
 r.headers.setdefault("Referrer-Policy","strict-origin-when-cross-origin");r.headers.setdefault("Cache-Control","no-store")
 if os.getenv("RENDER","").lower()=="true":r.headers.setdefault("Strict-Transport-Security","max-age=31536000; includeSubDomains")
 return r

@app.get("/healthz")
def health():
 # Liveness is intentionally independent of optional integrations. Render and
 # external monitors must be able to distinguish a running process from readiness.
 out={"status":"ok","auth_configured":bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY")),
  "database_configured":bool(os.getenv("SUPABASE_DB_URL")),"paystack_configured":bool(os.getenv("PAYSTACK_SECRET_KEY")),
  "webhook_secret_configured":bool(os.getenv("PAYSTACK_WEBHOOK_SECRET")),
  "gemini_configured":bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL","gemini-2.5-flash"))}
 try:
  if out["database_configured"]:
   with engine().connect() as c:c.execute(text("select 1"))
   out["database_connected"]=True
  else:out["database_connected"]=False
 except Exception:
  app.logger.exception("Supabase database health check failed")
  out["database_connected"]=False
 out["ready"]=out["auth_configured"] and out["database_connected"]
 return jsonify(out),200


@app.get("/readyz")
def readiness():
 payload=health()[0].get_json()
 ready=bool(payload.get("ready"))
 return jsonify({"status":"ready" if ready else "not_ready",
  "database":"available" if payload.get("database_connected") else "unavailable"}),200 if ready else 503


@app.get("/favicon.ico")
def favicon_ico():
 return redirect(url_for("static",filename="favicon.svg"),code=302)

PUBLIC_PRODUCTS = {
 "vanman-crm": {
  "slug":"vanman-crm","name":"Vanman CRM","category":"Customer relationship management",
  "summary":"Keep customer records, leads, follow-ups and appointments organised in one workspace.",
  "status":"Focused launch product",
  "features":["Customer and company records","Lead pipeline and sales stages","Follow-up tasks and appointments","Workspace-scoped activity and audit events"],
  "scope":"CRM records, lead management and follow-ups. Access is subject to workspace membership and role permissions."
 },
 "workflowgenius": {
  "slug":"workflowgenius","name":"WorkflowGenius","category":"Workflow management",
  "summary":"Document repeatable processes, assign owners and track manual runs with human approvals.",
  "status":"Early access",
  "features":["Workflow templates and steps","Assigned owners and reviewers","Manual-review run records","Approval and status tracking"],
  "scope":"Workflow documentation and manual run tracking only. Automated external execution and integrations are not generally available."
 },
 "commercepilot": {
  "slug":"commercepilot","name":"CommercePilot","category":"Inventory and order operations",
  "summary":"Track products, stock movements and internal order reservations.",
  "status":"Focused launch product",
  "features":["Product and SKU records","Stock-in and stock-out ledger","Stock-aware order reservation","Order cancellation and stock restoration"],
  "scope":"Internal inventory and order workflows. External storefront, POS, courier and payment integrations require separate verification."
 },
 "supportbot": {
  "slug":"supportbot","name":"SupportBot","category":"Customer support management",
  "summary":"Organise support tickets, reviewed knowledge sources and human handoffs.",
  "status":"Early access",
  "features":["Support ticket categories and priorities","Knowledge source references","Knowledge review states","Human handoff tracking"],
  "scope":"Support records and knowledge review. Autonomous AI responses and public AI chat are not enabled."
 },
 "profitpilot": {
  "slug":"profitpilot","name":"ProfitPilot","category":"Financial visibility",
  "summary":"Track income, expenses and documented forecasts with source references.",
  "status":"Early access",
  "features":["Income and expense records","Receipt and invoice references","Cash-flow notes","Assumption-based forecasts"],
  "scope":"Management tracking only; not accounting, tax, audit or regulated financial advice. Verify entries against source records."
 }
}


@app.get("/")
def home():
 return page("Vanman One | Business operating system", r"""
 <style>
 .public-shell .wrap{width:min(1240px,calc(100% - 48px))!important;max-width:1240px!important;margin:0 auto 48px!important;padding:0!important}
 .public-shell .top{display:none!important}
 .vm-home{--vm-line:#263b55;--vm-muted:#b5c4d8;color:#f5f8ff;background:radial-gradient(ellipse at 78% 0%,#193d6a 0%,transparent 42%),linear-gradient(180deg,#081426 0%,#060d18 100%);border-radius:0 0 20px 20px;overflow:hidden}
 .vm-home *{box-sizing:border-box}.vm-home a{color:inherit;text-decoration:none}
 .vm-nav{display:flex;align-items:center;justify-content:space-between;gap:20px;padding:20px 0;border-bottom:1px solid var(--vm-line)}
 .vm-wordmark{display:flex;align-items:center;gap:11px;font-size:14px;font-weight:900;letter-spacing:.12em}
 .vm-mark{display:grid;place-items:center;width:38px;height:38px;border-radius:11px;background:linear-gradient(145deg,#80d5ff,#3978e9);color:#071426;font-size:20px}
 .vm-wordmark small{display:block;margin-top:3px;color:#8fa8c8;font-size:8px;letter-spacing:.16em}
 .vm-navlinks{display:flex;align-items:center;gap:clamp(12px,2vw,25px);flex-wrap:wrap}
 .vm-navlinks a{font-size:12px;color:#c7d5e8}.vm-navlinks a:hover{color:#fff}
 .vm-navlinks .vm-nav-cta{padding:11px 15px;border:1px solid #5c9df2;border-radius:9px;background:#2568cf;color:white;font-weight:800}
 .vm-hero{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(340px,.95fr);gap:clamp(28px,5vw,64px);align-items:center;padding:clamp(52px,7vw,94px) 0 65px}
 .vm-eyebrow{display:inline-flex;align-items:center;gap:9px;color:#8ecaff;font-size:10px;font-weight:850;letter-spacing:.17em;text-transform:uppercase}
 .vm-eyebrow:before{content:"";width:22px;height:1px;background:#66baff}
 .vm-hero h1{max-width:720px;margin:18px 0;font-size:clamp(43px,6.1vw,78px);line-height:.99;letter-spacing:-.065em;color:#f7fbff}
 .vm-hero h1 span{background:linear-gradient(90deg,#75c9ff,#8c83ff);background-clip:text;-webkit-background-clip:text;color:transparent}
 .vm-hero-copy>p{max-width:650px;color:#c1d0e2;font-size:16px;line-height:1.8}
 .vm-actions{display:flex;gap:11px;flex-wrap:wrap;margin:27px 0 20px}
 .vm-button{display:inline-flex;align-items:center;justify-content:center;min-height:47px;padding:12px 18px;border:1px solid #3479dc;border-radius:9px;background:linear-gradient(135deg,#438cf1,#245bc4);color:#fff!important;font-size:12px;font-weight:850;box-shadow:0 8px 22px #1d5dbb35}
 .vm-button:hover{filter:brightness(1.12);transform:translateY(-1px)}
 .vm-button.alt{background:#101f34;border-color:#3b5577;box-shadow:none}
 .vm-proof{display:flex;gap:17px;flex-wrap:wrap;color:#b9c9dc;font-size:10px}.vm-proof span:before{content:"✓";margin-right:7px;color:#62ddb7;font-weight:900}
 .vm-preview{padding:17px;border:1px solid #385574;border-radius:15px;background:linear-gradient(145deg,#152d4a,#0a1729);box-shadow:0 28px 80px #0007}
 .vm-preview-head{display:flex;justify-content:space-between;gap:12px;padding:4px 2px 14px;border-bottom:1px solid #2c4562;font-size:10px;font-weight:850;letter-spacing:.1em}
 .vm-preview-head small{color:#9fb4ce;font-size:9px;font-weight:500}
 .vm-kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:13px 0}
 .vm-kpi{padding:12px 9px;border:1px solid #2b4563;border-radius:8px;background:#0d1d32;min-width:0}
 .vm-kpi small{display:block;color:#9fb3cc;font-size:8px;letter-spacing:.08em}.vm-kpi strong{display:block;margin-top:7px;color:#f4f8ff;font-size:22px}.vm-kpi em{display:block;color:#849bb7;font-size:8px;font-style:normal}
 .vm-preview-lower{display:grid;grid-template-columns:1.2fr .8fr;gap:9px}
 .vm-preview-panel{padding:13px;border:1px solid #2b4563;border-radius:8px;background:#0d1d32;min-width:0}
 .vm-preview-panel h3{margin:0 0 13px;font-size:10px;color:#eaf2fc}
 .vm-bars{height:88px;display:flex;align-items:end;gap:7px;border-bottom:1px solid #45617f;padding:0 3px}
 .vm-bars i{display:block;flex:1;border-radius:4px 4px 0 0;background:linear-gradient(#8bd7ff,#3674d4);height:var(--bar)}
 .vm-task{display:flex;justify-content:space-between;gap:8px;padding:8px 0;border-bottom:1px solid #263e59;color:#d9e5f3;font-size:9px}.vm-task:last-child{border:0}.vm-task span:last-child{color:#8bbcf4}
 .vm-caption{margin-top:10px;color:#8fa4bf;font-size:8px;line-height:1.5}
 .vm-section{padding:clamp(42px,5vw,70px) 0;border-top:1px solid var(--vm-line)}
 .vm-section h2{max-width:790px;margin:12px 0;color:#f4f8ff;font-size:clamp(29px,4vw,45px);line-height:1.08;letter-spacing:-.05em}
 .vm-section-intro{max-width:760px;margin:0;color:var(--vm-muted);font-size:13px;line-height:1.8}
 .vm-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px;margin-top:25px}
 .vm-card{display:flex;flex-direction:column;min-width:0;min-height:170px;padding:20px;border:1px solid #2a415e;border-radius:12px;background:linear-gradient(150deg,#12243b,#0b1728);transition:transform .18s,border-color .18s}
 .vm-card:hover{transform:translateY(-3px);border-color:#649ad9}
 .vm-icon{display:grid;place-items:center;width:34px;height:34px;margin-bottom:17px;border-radius:9px;background:#1b3c60;color:#8fd3ff;font-size:10px;font-weight:900}
 .vm-card h3{margin:0 0 8px;color:#f3f8ff;font-size:14px}.vm-card p{margin:0;color:#aebed2;font-size:11px;line-height:1.7}
 .vm-division-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:24px}
 .vm-division{padding:17px;border:1px solid #2a415e;border-radius:10px;background:#0d1b2e}.vm-division b{display:block;font-size:12px}.vm-division span{display:block;margin-top:6px;color:#a9bad0;font-size:10px;line-height:1.6}
 .vm-steps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin-top:25px;border:1px solid #2a415e;border-radius:12px;overflow:hidden;background:#0c192b}
 .vm-step{padding:20px;border-right:1px solid #2a415e}.vm-step:last-child{border:0}.vm-step b{color:#82bfff;font-size:9px;letter-spacing:.14em}.vm-step h3{margin:15px 0 8px;font-size:13px}.vm-step p{margin:0;color:#aebed2;font-size:10px;line-height:1.7}
 .vm-price{font-size:27px;font-weight:900;letter-spacing:-.04em;margin:12px 0}.vm-price small{font-size:10px;color:#a9bad0;font-weight:500}
 .vm-plan ul{display:grid;gap:8px;margin:15px 0 22px;padding:0;list-style:none}.vm-plan li{position:relative;padding-left:16px;color:#b9c9dc;font-size:10px;line-height:1.5}.vm-plan li:before{content:"✓";position:absolute;left:0;color:#64dcb8}
 .vm-plan .vm-button{width:100%;margin-top:auto}.vm-plan.featured{border-color:#5d9ce5;background:linear-gradient(150deg,#18385c,#0c1a2d)}
 .vm-note{margin:16px 0 0;color:#91a5bf;font-size:9px;line-height:1.7}
 .vm-cta{display:flex;align-items:center;justify-content:space-between;gap:24px;margin:42px 0 10px;padding:clamp(24px,4vw,40px);border:1px solid #3b5d81;border-radius:14px;background:radial-gradient(ellipse at 85% 0,#234b7855,transparent 50%),#0d1c30}
 .vm-cta h2{margin:10px 0;font-size:clamp(25px,3.3vw,36px)}.vm-cta p{max-width:650px;margin:0;color:#b4c5d9;font-size:12px;line-height:1.7}
 .vm-footer{padding:22px 0 0;color:#8297b1;text-align:center;font-size:9px;letter-spacing:.05em}
 @media(max-width:900px){.vm-hero{grid-template-columns:1fr}.vm-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.vm-steps{grid-template-columns:repeat(2,minmax(0,1fr))}.vm-step:nth-child(2){border-right:0}.vm-step:nth-child(-n+2){border-bottom:1px solid #2a415e}}
 @media(max-width:620px){.public-shell .wrap{width:calc(100% - 30px)!important}.vm-nav{align-items:flex-start;flex-wrap:wrap;padding:14px 0}.vm-navlinks{order:3;width:100%;overflow-x:auto;flex-wrap:nowrap;padding:5px 0 3px;gap:18px}.vm-navlinks a{white-space:nowrap}.vm-navlinks .vm-nav-cta{margin-left:auto}.vm-hero{padding:34px 0 42px;gap:24px}.vm-hero h1{font-size:clamp(37px,10vw,52px)}.vm-hero-copy>p{font-size:14px}.vm-actions{display:grid;grid-template-columns:1fr}.vm-button{width:100%;text-align:center}.vm-proof{display:grid;gap:8px}.vm-preview{padding:10px}.vm-kpis{gap:5px}.vm-kpi{padding:8px 6px}.vm-kpi strong{font-size:17px}.vm-preview-lower{grid-template-columns:1fr}.vm-grid,.vm-division-grid,.vm-steps{grid-template-columns:1fr}.vm-step,.vm-step:nth-child(2){border-right:0;border-bottom:1px solid #2a415e}.vm-step:last-child{border-bottom:0}.vm-section{padding:40px 0}.vm-card{min-height:0;padding:18px}.vm-cta{align-items:stretch;flex-direction:column;margin-top:30px;padding:22px}}
 /* Fit-safe public landing page: navigation wraps instead of hiding off-screen. */
 .public-shell{overflow-x:hidden}
 .public-shell .wrap{min-width:0;overflow-x:clip}
 .vm-home{width:100%;min-width:0;overflow:clip}
 .vm-home *{min-width:0;overflow-wrap:anywhere}
 .vm-nav{align-items:center;flex-wrap:wrap}
 .vm-navlinks{flex:1 1 560px;min-width:0;justify-content:flex-end;gap:8px 14px}
 .vm-navlinks a{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:7px 9px;white-space:normal;text-align:center}
 .vm-hero,.vm-grid,.vm-division-grid,.vm-steps,.vm-preview-lower{min-width:0}
 .vm-card,.vm-division,.vm-step,.vm-preview-panel{min-width:0}
 @media(max-width:900px){
  .vm-navlinks{flex-basis:100%;justify-content:flex-start}
  .vm-hero{grid-template-columns:minmax(0,1fr)}
  .vm-grid,.vm-division-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 }
 @media(max-width:620px){
  .vm-nav{gap:12px}
  .vm-navlinks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%;flex:1 1 100%;order:2;overflow:visible;padding:4px 0;gap:7px}
  .vm-navlinks a{width:100%;min-height:40px;padding:8px 6px;border:1px solid #2d4564;border-radius:8px;background:#102039;font-size:11px}
  .vm-navlinks .vm-nav-cta{margin:0;background:#2568cf;border-color:#5c9df2}
  .vm-grid,.vm-division-grid,.vm-steps{grid-template-columns:minmax(0,1fr)}
  .vm-hero h1,.vm-section h2,.vm-cta h2{overflow-wrap:anywhere}
  .vm-kpi strong{font-size:clamp(14px,5vw,17px)}
  .vm-preview-head{align-items:flex-start;flex-wrap:wrap}
 }
 @media(max-width:360px){
  .public-shell .wrap{width:calc(100% - 20px)!important}
  .vm-wordmark{font-size:12px;letter-spacing:.08em}
  .vm-kpis{grid-template-columns:repeat(3,minmax(0,1fr))}
  .vm-kpi{padding:7px 5px}
  .vm-kpi small,.vm-kpi em{font-size:7px}
  .vm-navlinks a{font-size:10px}
 }

 /* Visual match pass: blue hero, clean white sections, structured navigation and footer. */
 .public-shell .wrap{width:100%!important;max-width:none!important;margin:0 auto!important;padding:0!important}
 .vm-home{--vm-line:#e0e8f3;--vm-muted:#64748b;max-width:none;width:100%;padding:0 max(24px,calc((100% - 1240px)/2));border-radius:0;background:#f6f9fe;color:#15233b;overflow:hidden}
 .vm-home .vm-nav{position:relative;background:#fff;margin:0 calc(-1 * max(24px,calc((100vw - 1240px)/2)));padding:16px max(24px,calc((100vw - 1240px)/2));border-bottom:1px solid #e6edf6;box-shadow:0 4px 18px #17345a0a}
 .vm-home .vm-wordmark{color:#10213d}.vm-home .vm-wordmark small{color:#72839c}
 .vm-home .vm-mark{background:linear-gradient(145deg,#69baff,#3168d8);color:#fff}
 .vm-home .vm-navlinks{gap:clamp(10px,1.5vw,21px)}
 .vm-home .vm-navlinks a{color:#34445e;font-size:12px;font-weight:650}
 .vm-home .vm-navlinks a:hover{color:#1e63c9}
 .vm-home .vm-navlinks .vm-nav-cta{background:#2468d5;color:#fff;border-color:#2468d5;padding:11px 17px}
 .vm-home .vm-hero{position:relative;isolation:isolate;margin:0 calc(-1 * max(24px,calc((100vw - 1240px)/2)));padding:clamp(58px,7vw,92px) max(24px,calc((100vw - 1240px)/2)) 76px;background:radial-gradient(ellipse at 82% 8%,#24579a 0%,transparent 42%),linear-gradient(120deg,#071b38 0%,#102f58 55%,#0b1c39 100%);box-shadow:0 0 0 100vmax #0b1c39;clip-path:inset(0 -100vmax)}
 .vm-home .vm-hero h1{font-size:clamp(46px,5.5vw,72px);max-width:660px}
 .vm-home .vm-hero-copy>p{font-size:15px;max-width:590px}
 .vm-home .vm-preview{background:linear-gradient(145deg,#18385e,#0a172a);border-color:#54769e;box-shadow:0 28px 75px #0006}
 .vm-home .vm-section{color:#16243b;border-color:#e3eaf3}
 .vm-home .vm-section h2{color:#142541}
 .vm-home .vm-section-intro{color:#61718a}
 .vm-home .vm-card{background:#fff;border-color:#e0e8f2;box-shadow:0 8px 24px #19385b0b;color:#182943}
 .vm-home .vm-card h3{color:#182943}
 .vm-home .vm-card p,.vm-home .vm-plan li{color:#61718a}
 .vm-home .vm-icon{background:#eaf2ff;color:#2866c8}
 .vm-home .vm-division{background:#fff;border-color:#e0e8f2;color:#182943;box-shadow:0 6px 20px #19385b08}
 .vm-home .vm-division span{color:#61718a}
 .vm-home .vm-steps{background:#fff;border-color:#e0e8f2}
 .vm-home .vm-step{border-color:#e0e8f2}
 .vm-home .vm-step h3{color:#182943}
 .vm-home .vm-step p{color:#61718a}
 .vm-home .vm-price{color:#142541}
 .vm-home .vm-price small{color:#71819a}
 .vm-home .vm-plan.featured{background:linear-gradient(155deg,#f0f6ff,#fff);border-color:#78a7ec;box-shadow:0 14px 34px #2868c51a}
 .vm-home .vm-cta{background:linear-gradient(115deg,#102d54,#173e70);border-color:#2d5d94}
 .vm-home .vm-footer{margin:48px calc(-1 * max(24px,calc((100vw - 1240px)/2))) 0;padding:42px max(24px,calc((100vw - 1240px)/2)) 18px;background:#08172b;color:#dce7f5;text-align:left;letter-spacing:normal}
 .vm-footer-grid{display:grid;grid-template-columns:1.6fr repeat(3,1fr);gap:34px;padding-bottom:30px}
 .vm-footer-grid>div{display:flex;flex-direction:column;align-items:flex-start;gap:10px}
 .vm-footer-grid b{color:#fff;font-size:12px;margin-bottom:4px}
 .vm-footer-grid a{color:#aebfd4;font-size:11px;text-decoration:none}
 .vm-footer-grid a:hover{color:#fff}
 .vm-footer-brand p{max-width:260px;color:#91a6c0;font-size:11px;line-height:1.7}
 .vm-footer-bottom{display:flex;justify-content:space-between;gap:15px;flex-wrap:wrap;padding-top:16px;border-top:1px solid #263b55;color:#8499b5;font-size:9px}
 @media(max-width:900px){.vm-home .vm-navlinks{flex-basis:100%;justify-content:flex-start}.vm-footer-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
 @media(max-width:620px){.vm-home{padding:0 15px}.vm-home .vm-nav{margin:0 -15px;padding:14px 15px}.vm-home .vm-navlinks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%;gap:7px}.vm-home .vm-navlinks a{justify-content:center;min-height:39px;padding:8px 5px;border:1px solid #e0e8f2;border-radius:8px;background:#f8faff;font-size:10px}.vm-home .vm-navlinks .vm-nav-cta{background:#2468d5;border-color:#2468d5}.vm-home .vm-hero{margin:0 -15px;padding:40px 15px 48px}.vm-home .vm-hero h1{font-size:clamp(38px,10vw,52px)}.vm-home .vm-footer{margin:36px -15px 0;padding:30px 15px 16px}.vm-footer-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:24px 18px}.vm-footer-brand{grid-column:1/-1}.vm-footer-bottom{display:grid;gap:8px}}
 @media(max-width:360px){.vm-home{padding:0 10px}.vm-home .vm-nav{margin:0 -10px;padding:12px 10px}.vm-home .vm-hero{margin:0 -10px;padding:34px 10px 40px}.vm-home .vm-footer{margin:30px -10px 0;padding:26px 10px 14px}.vm-footer-grid{gap:18px 12px}.vm-footer-grid a{font-size:10px}}
 @media(prefers-reduced-motion:reduce){.vm-home *{scroll-behavior:auto!important;transition:none!important}}

 /* Vanman One reference refresh: charcoal, emerald and calm editorial layout. */
 @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
 body.public-shell{background:#080a09!important;color:#f4f7f5!important}
 .public-shell .wrap{width:100%!important;max-width:none!important;margin:0!important;padding:0!important}
 .vm-home{--vm-line:#2a312d;--vm-muted:#9aa6a0;width:100%;max-width:none;padding:0 max(24px,calc((100% - 1180px)/2));background:#080a09!important;color:#f4f7f5!important;border-radius:0!important}
 .vm-home,.vm-home *{font-family:"IBM Plex Sans",system-ui,sans-serif}
 .vm-home h1,.vm-home h2,.vm-home h3,.vm-home .vm-wordmark,.vm-home .vm-price{font-family:"Bricolage Grotesque",system-ui,sans-serif}
 .vm-home .vm-nav{margin:0 calc(-1 * max(24px,calc((100vw - 1180px)/2)));padding:15px max(24px,calc((100vw - 1180px)/2));background:#080a09!important;border-color:#2a312d!important;box-shadow:none!important}
 .vm-home .vm-wordmark{color:#f4f7f5!important}.vm-home .vm-wordmark small{color:#9aa6a0!important}
 .vm-home .vm-mark{background:#10b981!important;color:#03140d!important;border-radius:5px!important;box-shadow:none!important}
 .vm-home .vm-navlinks a{color:#c3cdc7!important}.vm-home .vm-navlinks a:hover{color:#34d399!important}
 .vm-home .vm-navlinks .vm-nav-cta{background:#10b981!important;color:#03140d!important;border:1px solid #10b981!important;border-radius:8px!important}
 .vm-home .vm-hero{margin:0 calc(-1 * max(24px,calc((100vw - 1180px)/2)));padding:clamp(54px,7vw,88px) max(24px,calc((100vw - 1180px)/2)) 72px;background:#080a09!important;box-shadow:none!important;clip-path:none!important}
 .vm-home .vm-eyebrow{color:#34d399!important}.vm-home .vm-eyebrow:before{background:#10b981!important}
 .vm-home .vm-hero h1{font-size:clamp(43px,6vw,76px)!important;color:#f4f7f5!important;letter-spacing:-.055em!important}
 .vm-home .vm-hero h1 span{background:none!important;color:#34d399!important}
 .vm-home .vm-hero-copy>p{color:#aeb9b2!important;font-size:16px!important}
 .vm-home .vm-button{background:#10b981!important;color:#03140d!important;border:1px solid #10b981!important;border-radius:8px!important;box-shadow:none!important}
 .vm-home .vm-button:hover{background:#34d399!important;filter:none!important}
 .vm-home .vm-button.alt{background:transparent!important;color:#f4f7f5!important;border-color:#46534b!important}
 .vm-home .vm-proof{color:#aeb9b2!important}.vm-home .vm-proof span:before{color:#34d399!important}
 .vm-home .vm-preview{background:#121614!important;border:1px solid #2a312d!important;border-radius:14px!important;box-shadow:0 24px 70px #0008!important}
 .vm-home .vm-preview-head{color:#f4f7f5!important;border-color:#2a312d!important}.vm-home .vm-preview-head small{color:#9aa6a0!important}
 .vm-home .vm-kpi,.vm-home .vm-preview-panel{background:#1a1f1c!important;border-color:#303a34!important;border-radius:8px!important}
 .vm-home .vm-kpi small,.vm-home .vm-kpi em,.vm-home .vm-task,.vm-home .vm-caption{color:#9aa6a0!important}
 .vm-home .vm-kpi strong,.vm-home .vm-preview-panel h3{color:#f4f7f5!important}
 .vm-home .vm-bars i{background:linear-gradient(#34d399,#0b8057)!important}
 .vm-home .vm-section{border-color:#2a312d!important;color:#f4f7f5!important}
 .vm-home .vm-section h2{color:#f4f7f5!important;font-family:"Bricolage Grotesque",system-ui,sans-serif!important}
 .vm-home .vm-section-intro{color:#9aa6a0!important}
 .vm-home .vm-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:0 36px!important}
 .vm-home .vm-card{background:transparent!important;border:0!important;border-top:1px solid #2a312d!important;border-radius:0!important;box-shadow:none!important;padding:20px 0!important;min-height:0!important}
 .vm-home .vm-card:hover{transform:none!important;border-color:#34d399!important;box-shadow:none!important}
 .vm-home .vm-card h3{color:#34d399!important}.vm-home .vm-card p{color:#9aa6a0!important}
 .vm-home .vm-icon{background:#0b3d2c!important;color:#34d399!important;border-radius:7px!important}
 .vm-home .vm-division{background:#121614!important;border:1px solid #2a312d!important;border-radius:9px!important;color:#f4f7f5!important;box-shadow:none!important}
 .vm-home .vm-division b{color:#f4f7f5!important}.vm-home .vm-division span{color:#9aa6a0!important}
 .vm-home .vm-steps{background:#121614!important;border:1px solid #2a312d!important;border-radius:10px!important}
 .vm-home .vm-step{border-color:#2a312d!important}.vm-home .vm-step b{color:#34d399!important}
 .vm-home .vm-step h3{color:#f4f7f5!important}.vm-home .vm-step p{color:#9aa6a0!important}
 .vm-home .vm-price{color:#f4f7f5!important}.vm-home .vm-price small{color:#9aa6a0!important}
 .vm-home #plans .vm-grid{grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:14px!important}
 .vm-home #plans .vm-card{padding:22px 18px!important;border:1px solid #2a312d!important;border-radius:11px!important;background:#121614!important}
 .vm-home .vm-plan.featured{background:#0e2119!important;border-color:#10b981!important}
 .vm-home .vm-plan li{color:#b4c0b8!important}.vm-home .vm-plan li:before{color:#34d399!important}
 .vm-home .vm-note{color:#9aa6a0!important}
 .vm-home .vm-cta{background:#121614!important;border:1px solid #2a312d!important;border-radius:12px!important}
 .vm-home .vm-cta h2{color:#f4f7f5!important}.vm-home .vm-cta p{color:#9aa6a0!important}
 .vm-home .vm-footer{background:#080a09!important;color:#9aa6a0!important;border-top:1px solid #2a312d!important}
 .vm-home .vm-footer-grid b{color:#f4f7f5!important}.vm-home .vm-footer-grid a{color:#aeb9b2!important}
 .vm-home .vm-footer-grid a:hover{color:#34d399!important}.vm-home .vm-footer-brand p{color:#9aa6a0!important}
 .vm-home .vm-footer-bottom{border-color:#2a312d!important;color:#7f8c84!important}
 @media(max-width:900px){.vm-home #plans .vm-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
 @media(max-width:620px){
  .vm-home{padding:0 16px!important}
  .vm-home .vm-nav{margin:0 -16px!important;padding:14px 16px!important}
  .vm-home .vm-hero{margin:0 -16px!important;padding:40px 16px 48px!important}
  .vm-home .vm-grid,.vm-home #plans .vm-grid{grid-template-columns:minmax(0,1fr)!important;gap:0!important}
  .vm-home .vm-cta{margin-left:0!important;margin-right:0!important}
  .vm-home .vm-footer{margin:34px -16px 0!important;padding:28px 16px 16px!important}
 }
 @media(prefers-reduced-motion:reduce){.vm-home *{transition:none!important;animation:none!important}}
 </style>
 <main class=vm-home>
  <nav class=vm-nav aria-label="Vanman main navigation">
   <a class=vm-wordmark href="{{ url_for('home') }}"><span class=vm-mark>V</span><span>VANMAN ONE<small>UNIFIED BUSINESS OPERATING SYSTEM</small></span></a>
   <div class=vm-navlinks><a href="#platform">Products⌄</a><a href="#divisions">Solutions⌄</a><a href="{{ url_for('vanman_features.public_plan_comparison') }}">Pricing</a><a href="#how-it-works">Resources⌄</a><a href="#company">Company⌄</a><a href="{{ url_for('login') }}">Sign in</a><a class=vm-nav-cta href="{{ url_for('signup') }}">Get started →</a></div>
  </nav>
  <section class=vm-hero>
   <div class=vm-hero-copy><div class=vm-eyebrow>One connected business workspace</div>
    <h1>Run your entire business from <span>one place.</span></h1>
    <p>Invoices, payments, expenses, stock, customers and projects share one workspace and one set of numbers. No more stitching separate tools together.</p>
    <div class=vm-actions><a class=vm-button href="{{ url_for('signup') }}">Create your business workspace →</a><a class="vm-button alt" href="{{ url_for('vanman_features.public_plan_comparison') }}">Explore plans</a></div>
    <div class=vm-proof><span>One company workspace</span><span>Role-based permissions</span><span>Paystack-verified access</span></div>
    <p class=vm-note><strong>PAYSTACK PAYMENT REQUIRED BEFORE PAID DASHBOARD ACCESS.</strong> Complete checkout and wait for verified payment confirmation before paid workspace tools unlock.</p>
   </div>
   <div class=vm-preview aria-label="Illustrative Vanman workspace dashboard">
    <div class=vm-preview-head><span>VANMAN ONE / WORKSPACE</span><small>BUSINESS OVERVIEW</small></div>
    <div class=vm-kpis><div class=vm-kpi><small>SALES PIPELINE</small><strong>—</strong><em>Recorded opportunities</em></div><div class=vm-kpi><small>OPEN TASKS</small><strong>—</strong><em>Team workload</em></div><div class=vm-kpi><small>CUSTOMERS</small><strong>—</strong><em>Saved contacts</em></div></div>
    <div class=vm-preview-lower><div class=vm-preview-panel><h3>Business performance</h3><div class=vm-bars><i style="--bar:28%"></i><i style="--bar:45%"></i><i style="--bar:37%"></i><i style="--bar:68%"></i><i style="--bar:55%"></i><i style="--bar:86%"></i><i style="--bar:73%"></i></div><div class=vm-caption>Illustrative interface · live figures come from workspace records</div></div><div class=vm-preview-panel><h3>Connected work</h3><div class=vm-task><span>Customer follow-ups</span><span>CRM</span></div><div class=vm-task><span>Invoices &amp; expenses</span><span>Finance</span></div><div class=vm-task><span>Orders &amp; stock</span><span>Operations</span></div><div class=vm-task><span>Team activities</span><span>People</span></div></div></div>
   </div>
  </section>
  <section class=vm-section id=platform><div class=vm-eyebrow>One connected platform</div><h2>The tools that keep your business moving.</h2><p class=vm-section-intro>Replace disconnected workflows with one shared view of your organisation, customers and work. Access to individual tools is controlled by workspace role and subscription plan.</p>
   <div class=vm-grid>
    <article class=vm-card><div class=vm-icon>01</div><h3>CRM &amp; Sales</h3><p>Manage contacts, leads, opportunities, customer activity and follow-ups.</p></article>
    <article class=vm-card><div class=vm-icon>02</div><h3>Finance &amp; Accounting</h3><p>Track income, expenses, invoices, cash flow and profitability.</p></article>
    <article class=vm-card><div class=vm-icon>03</div><h3>Inventory &amp; Fulfilment</h3><p>Coordinate products, stock, suppliers, orders and fulfilment.</p></article>
    <article class=vm-card><div class=vm-icon>04</div><h3>Projects &amp; Workflows</h3><p>Plan tasks, approvals, recurring processes and service delivery.</p></article>
    <article class=vm-card><div class=vm-icon>05</div><h3>People &amp; Permissions</h3><p>Invite teammates, assign roles and control access to company data.</p></article>
    <article class=vm-card><div class=vm-icon>06</div><h3>Support &amp; Communications</h3><p>Handle customer requests, service history and team hand-offs.</p></article>
    <article class=vm-card><div class=vm-icon>07</div><h3>Analytics &amp; Growth</h3><p>Review operational indicators and reports from recorded business data.</p></article>
    <article class=vm-card><div class=vm-icon>08</div><h3>Vanman Intelligence</h3><p>Use AI assistance for business analysis and repeatable workflows.</p></article>
    <article class=vm-card><div class=vm-icon>09</div><h3>Connect &amp; Developer</h3><p>Manage approved integrations, APIs, webhooks and developer access.</p></article>
    <article class=vm-card><div class=vm-icon>10</div><h3>Forecasts &amp; Planning</h3><p>Explore budgets, revenue scenarios and forward-looking decisions.</p></article>
    <article class=vm-card><div class=vm-icon>11</div><h3>Orders &amp; Invoices</h3><p>Review order status, invoices, payment records and fulfilment.</p></article>
    <article class=vm-card><div class=vm-icon>12</div><h3>Files &amp; Documents</h3><p>Keep reports and business documents organised by workspace.</p></article>
   </div>
  </section>
  <section class=vm-section id=divisions><div class=vm-eyebrow>Connected divisions</div><h2>A wider portfolio, with one consistent experience.</h2><p class=vm-section-intro>Bring specialist services and business units under a consistent Vanman identity while keeping their work clearly organised.</p>
   <div class=vm-division-grid><article class=vm-division><b>Maina-AI</b><span>AI products, automation and developer services.</span></article><article class=vm-division><b>Vanguard Logistics</b><span>Shipment records, dispatch and logistics operations.</span></article><article class=vm-division><b>CyberShield AI</b><span>Website security reviews and cybersecurity services.</span></article><article class=vm-division><b>Desk &amp; Cloud</b><span>Productivity, document and collaboration tools.</span></article><article class=vm-division><b>Analytics</b><span>Business intelligence, reports and performance insights.</span></article><article class=vm-division><b>Connect &amp; Developer</b><span>APIs, integrations and workflow connectivity.</span></article></div>
  </section>
  <section class=vm-section id=how-it-works><div class=vm-eyebrow>Simple onboarding</div><h2>From sign-up to your workspace in four steps.</h2><p class=vm-section-intro>Your account is created first. Paid workspace access is granted only after the payment provider confirms the transaction.</p>
   <div class=vm-steps><article class=vm-step><b>STEP 01</b><h3>Choose a plan</h3><p>Compare Starter, Growth and Scale and select the level of tools your business needs.</p></article><article class=vm-step><b>STEP 02</b><h3>Create your account</h3><p>Register with your name, business name, email and password.</p></article><article class=vm-step><b>STEP 03</b><h3>Pay securely</h3><p>Complete checkout through Paystack. Pending or failed payments do not unlock paid features.</p></article><article class=vm-step><b>STEP 04</b><h3>Open your workspace</h3><p>After verified payment, access the tools included in your plan and assigned role.</p></article></div>
  </section>
  <section class=vm-section id=plans><div class=vm-eyebrow>Plans &amp; pricing</div><h2>Start with what you need. Expand as you grow.</h2><p class=vm-section-intro>Choose a monthly workspace plan. Enterprise requirements can be scoped with the Vanman team.</p>
   <div class=vm-grid>
    <article class="vm-card vm-plan"><div class=vm-eyebrow>Starter</div><h3>Get organised</h3><div class=vm-price>KSh 1,000<small> / month</small></div><p>For individuals and small teams building consistent business processes.</p><ul><li>Core CRM and sales records</li><li>Essential finance and order tools</li><li>Basic reports and AI guidance</li><li>Single business workspace</li></ul><a class="vm-button alt" href="{{ url_for('vanman_features.public_plan_comparison') }}">Choose Starter</a></article>
    <article class="vm-card vm-plan featured"><div class=vm-eyebrow>Growth · Popular</div><h3>Connect your team</h3><div class=vm-price>KSh 2,500<small> / month</small></div><p>For growing businesses coordinating people and operations.</p><ul><li>Expanded CRM and workflows</li><li>Profitability and cash-flow insights</li><li>Inventory and supplier workflows</li><li>Team collaboration and approvals</li></ul><a class=vm-button href="{{ url_for('vanman_features.public_plan_comparison') }}">Choose Growth</a></article>
    <article class="vm-card vm-plan"><div class=vm-eyebrow>Scale</div><h3>Manage complexity</h3><div class=vm-price>KSh 5,000<small> / month</small></div><p>For established organisations with broader operating needs.</p><ul><li>Advanced customer workflows</li><li>Consolidated finance and forecasting</li><li>Multi-team visibility</li><li>Advanced permissions and reports</li></ul><a class="vm-button alt" href="{{ url_for('vanman_features.public_plan_comparison') }}">Choose Scale</a></article>
    <article class=vm-card><div class=vm-eyebrow>Enterprise</div><h3>Fit your organisation</h3><div class=vm-price>Custom</div><p>For organisations requiring tailored structure and implementation scope.</p><ul><li>Custom organisation structure</li><li>Agreed integrations and reporting</li><li>Custom permissions and service scope</li><li>Implementation planning</li></ul><a class=vm-button alt href="mailto:vanmanltd052@gmail.com?subject=Vanman%20Enterprise">Contact sales</a></article>
   </div>
   <p class=vm-note>Feature availability depends on plan entitlements, workspace role and configured integrations. Payment history and existing access grants are not changed by this public page.</p>
  </section>
  <section class=vm-cta><div><div class=vm-eyebrow>Bring your business together</div><h2>One workspace. Clearer work. Better visibility.</h2><p>Create your Vanman account, set up your business workspace and choose the tools that fit your operations.</p></div><a class=vm-button href="{{ url_for('signup') }}">Create your workspace →</a></section>
  <section class="vm-section" id="updates"><div class=vm-eyebrow>Vanman One updates</div><h2>Practical ideas for running a better business.</h2><p class=vm-section-intro>Get occasional product updates, useful business tips and offers. You must confirm your email before we add you to the mailing list.</p>
   <form method=post action="{{ url_for('vanman_newsletter_subscribe') }}" class="vm-card" style="max-width:720px;margin-top:22px;gap:12px">
    <input type=hidden name=csrf_token value="{{ csrf_token() }}">
    <label class=field>Business name<input name=business_name required minlength=2 maxlength=160 autocomplete=organization></label>
    <label class=field>Email address<input type=email name=email required maxlength=254 autocomplete=email></label>
    <label class=field>Industry<select name=industry required><option value="">Choose your industry</option><option>Agriculture</option><option>Construction</option><option>Education</option><option>Finance</option><option>Healthcare</option><option>Hospitality</option><option>Logistics</option><option>Manufacturing</option><option>Professional services</option><option>Retail &amp; wholesale</option><option>Technology</option><option>Other</option></select></label>
    <div style="position:absolute;left:-10000px" aria-hidden=true><label>Website<input name=website tabindex=-1 autocomplete=off></label></div>
    <label style="display:flex;align-items:flex-start;gap:9px;color:#53647d;font-size:11px;line-height:1.6"><input type=checkbox name=marketing_consent value=yes required style="margin-top:3px"> I agree to receive occasional Vanman One product updates, business tips and offers by email. I can unsubscribe at any time. Read the <a href="{{ url_for('vanman_newsletter_privacy') }}">privacy notice</a>.</label>
    <button class=vm-button type=submit>Subscribe for updates →</button>
   </form>
  </section>
  <footer class="vm-footer" id="company">
   <div class="vm-footer-grid">
    <div class="vm-footer-brand"><a class=vm-wordmark href="{{ url_for('home') }}"><span class=vm-mark>V</span><span>VANMAN ONE<small>UNIFIED BUSINESS OPERATING SYSTEM</small></span></a><p>One connected workspace for the work that keeps your business moving.</p></div>
    <div><b>Platform</b><a href="#platform">Products</a><a href="#divisions">Solutions</a><a href="{{ url_for('vanman_features.public_plan_comparison') }}">Pricing</a></div>
    <div><b>Get started</b><a href="{{ url_for('signup') }}">Create account</a><a href="{{ url_for('login') }}">Sign in</a><a href="#how-it-works">How it works</a></div>
    <div><b>Company & support</b><a href="mailto:vanmanltd052@gmail.com">Contact Vanman</a><a href="mailto:vanmanltd052@gmail.com?subject=Vanman%20Support">Support</a><a href="#company">About Vanman</a></div>
   </div>
   <div class="vm-footer-bottom"><span>© Vanman One · Unified Business Operating System</span><span>Secure access · Paystack-verified payments</span></div>
  </footer>
 </main>""")

def safe_next_path(value):
 value=(value or "").strip()
 if value.startswith("/") and not value.startswith("//") and "\\" not in value and "\r" not in value and "\n" not in value:
  return value
 return ""


AUTH="""<section class=auth><div class=eyebrow>ONE VANMAN ACCOUNT</div><h1>{{ 'Create your workspace' if mode=='signup' else 'Welcome back' }}</h1><p>Use the same account to access every division, subsidiary, product and service you are authorised to use. You will not need a separate login for each area.</p><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=division value="{{ division or '' }}"><input type=hidden name=branch value="{{ branch or '' }}"><input type=hidden name=next value="{{ next_path or '' }}">{% if mode=='signup' %}<label class=field>Your full name<input name=full_name required minlength=2 maxlength=120 autocomplete=name></label><label class=field>Company or business name<input name=company_name required minlength=2 maxlength=100 autocomplete=organization placeholder='Enter your registered or trading name'></label>{% endif %}<label class=field>Email<input type=email name=email required autocomplete=email></label><label class=field>Password<input type=password name=password required autocomplete="{{ 'new-password' if mode=='signup' else 'current-password' }}" minlength="{{ 12 if mode=='signup' else 1 }}"></label><button class='button full'>{{ 'Create one Vanman account' if mode=='signup' else 'Sign in to Vanman' }}</button></form><p>{% if mode=='signup' %}Already registered? <a href="{{ url_for('login',division=division,branch=branch,next=next_path) }}">Sign in</a>{% else %}New to Vanman? <a href="{{ url_for('signup',division=division,branch=branch,next=next_path) }}">Create account</a>{% endif %}</p></section>"""
@app.route("/signup",methods=["GET","POST"])
def signup():
 next_path=safe_next_path(request.values.get("next",""))
 if request.method=="POST":
  next_path=safe_next_path(request.form.get("next",""))
  if not configured():flash("The platform's Supabase connection is not configured yet.","error")
  else:
   email=request.form.get("email","").strip().lower();password=request.form.get("password","");name=request.form.get("full_name","").strip();company_name=request.form.get("company_name","").strip()
   if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email) or len(password)<12 or len(name)<2 or not 2<=len(company_name)<=100:flash("Enter your name, a company or business name (2–100 characters), a valid email and a password of at least 12 characters.","error")
   else:
    try:
     d=auth_call("signup",{"email":email,"password":password,"data":{"full_name":name}})
     s=d.get("session") or d
     if s.get("access_token"):
      session.clear();session["access_token"]=s["access_token"];session["refresh_token"]=s.get("refresh_token","");session.permanent=True
      ensure_workspace(d.get("user") or d, company_name)
      if next_path:return redirect(next_path)
      division=(request.form.get("division") or "").strip();branch=(request.form.get("branch") or "").strip()
      if division in ("maina-ai","vanguard-logistics","business-os","marketing","cybershield-ai","subsidiary-portfolio","logistics-delivery","education-technology","international-trade","property-technology","renewable-energy","digital-technology"):
       if branch and division=="business-os":return redirect(url_for("vanman_divisions.workspace_branch",slug=division,branch_slug=branch))
       return redirect(url_for("vanman_divisions.workspace_division",slug=division))
      return redirect(url_for("vanman_features.plan_center"))
     division=(request.form.get("division") or "").strip();branch=(request.form.get("branch") or "").strip()
     flash("Check your email to confirm your account, then sign in.","success")
     return redirect(url_for("login",division=division,branch=branch,next=next_path))
    except Exception as e:flash(str(e),"error")
 division=(request.values.get("division") or "").strip();branch=(request.values.get("branch") or "").strip()
 if division not in ("maina-ai","vanguard-logistics","business-os","marketing","cybershield-ai","subsidiary-portfolio","logistics-delivery","education-technology","international-trade","property-technology","renewable-energy","digital-technology"):division="";branch=""
 if division!="business-os":branch=""
 return page("Create account",AUTH,mode="signup",division=division,branch=branch,next_path=next_path)

@app.route("/login",methods=["GET","POST"])
def login():
 next_path=safe_next_path(request.values.get("next",""))
 if request.method=="POST":
  next_path=safe_next_path(request.form.get("next",""))
  try:
   d=auth_call("token?grant_type=password",{"email":request.form.get("email","").strip().lower(),"password":request.form.get("password","")})
   session.clear();session["access_token"]=d["access_token"];session["refresh_token"]=d.get("refresh_token","");session.permanent=True
   ensure_workspace(d["user"])
   if next_path:return redirect(next_path)
   division=(request.form.get("division") or "").strip();branch=(request.form.get("branch") or "").strip()
   if division in ("maina-ai","vanguard-logistics","business-os","marketing","cybershield-ai","subsidiary-portfolio","logistics-delivery","education-technology","international-trade","property-technology","renewable-energy","digital-technology"):
    if branch and division=="business-os":return redirect(url_for("vanman_divisions.workspace_branch",slug=division,branch_slug=branch))
    return redirect(url_for("vanman_divisions.workspace_division",slug=division))
   return redirect(url_for("dashboard"))
  except Exception as e:flash(str(e),"error")
 division=(request.values.get("division") or "").strip();branch=(request.values.get("branch") or "").strip()
 if division not in ("maina-ai","vanguard-logistics","business-os","marketing","cybershield-ai","subsidiary-portfolio","logistics-delivery","education-technology","international-trade","property-technology","renewable-energy","digital-technology"):division="";branch=""
 if division!="business-os":branch=""
 return page("Sign in",AUTH,mode="login",division=division,branch=branch,next_path=next_path)

@app.get("/admin/login")
def admin_login():
 # Dedicated administrator entry point; authentication still uses the
 # existing Supabase account and the server-side VANMAN_ADMIN_EMAIL allowlist.
 u=current_user()
 if u:
  expected=os.getenv("VANMAN_ADMIN_EMAIL","").strip().casefold()
  if expected and hmac.compare_digest(expected,u.get("email","").casefold()):
   return redirect(url_for("admin"))
  abort(403)
 return redirect(url_for("login",next="/admin"))


@app.post("/logout")
def logout():session.clear();return redirect(url_for("home"))

@app.before_request
def require_verified_workspace_payment():
 # Unit/integration tests use isolated fake schemas; production always checks
 # the server-only billing ledger before allowing the general customer app.
 if app.testing:
  return None
 if not request.path.startswith("/app") or route_exempt_from_workspace_plan(request.path):
  return None
 user=current_user()
 if not user or not configured():
  return None
 expected=os.getenv("VANMAN_ADMIN_EMAIL","").strip().casefold()
 if expected and hmac.compare_digest(expected,user.get("email","").casefold()):
  return None
 try:
  w=workspace(user)
  # Only a paid workspace-tier record unlocks the general workspace dashboard.
  # Legacy individual product subscriptions are handled separately by the
  # product-specific entitlement gate and cannot unlock the whole application.
  with engine().connect() as c:
   billing=c.execute(text("""select plan_key,status,
       (current_period_end is not null and current_period_end>now()) as period_valid,
       (grace_ends_at is not null and grace_ends_at>now()) as grace_valid
      from public.v2_workspace_billing_subscriptions
      where workspace_id=cast(:w as uuid)"""),{"w":w["id"]}).mappings().first()
  if billing and workspace_billing_is_valid(
      billing["status"],billing["period_valid"],billing["grace_valid"]):
   return None
  flash("A confirmed Starter, Growth or Scale workspace subscription is required to open the business dashboard. Your records are preserved; choose or renew a plan to continue.","error")
  return redirect(url_for("vanman_features.plan_center"))
 except Exception:
  app.logger.exception("Verified workspace-plan access check failed")
  return ("We could not verify your workspace subscription. Dashboard access remains locked until billing can be checked. Please try again shortly.",503)


@app.before_request
def enforce_workspace_role_permissions():
 if app.testing or not request.path.startswith("/app"):
  return None
 permission=permission_for_route(request.path,request.method)
 if not permission:
  return None
 user=current_user()
 if not user or not configured():
  return None
 expected=os.getenv("VANMAN_ADMIN_EMAIL","").strip().casefold()
 if expected and hmac.compare_digest(expected,user.get("email","").casefold()):
  return None
 try:
  w=workspace(user)
 except Exception:
  app.logger.exception("Workspace role permission check failed")
  return ("Workspace permissions could not be verified. Please try again.",503)
 if role_has_permission(w.get("role"),permission):
  return None
 abort(403)


@app.get("/app")
@require_login
def dashboard():
 u=current_user();w=workspace(u)
 with engine().connect() as billing_conn:
  plan_key=str(billing_conn.execute(text("""select plan_key from public.v2_workspace_billing_subscriptions
   where workspace_id=cast(:w as uuid) and ((status in ('active','non_renewing') and current_period_end>now())
     or (status='past_due' and grace_ends_at>now()))"""),{"w":w["id"]}).scalar_one_or_none() or "").lower()
 if plan_key not in ("starter","growth","scale","enterprise"):
  abort(503)
 dashboard_modules=dashboard_modules_for_plan(plan_key)
 with user_db(u) as c:
  stats={k:c.execute(text(q),{"w":w["id"]}).scalar_one() for k,q in {
   "orders":"select count(*) from public.v2_service_orders where workspace_id=cast(:w as uuid)",
   "paid_orders":"select count(*) from public.v2_service_orders where workspace_id=cast(:w as uuid) and status in ('paid','queued','processing','delivered')",
   "revenue_kes":"select coalesce(sum(amount_kes),0) from public.v2_service_orders where workspace_id=cast(:w as uuid) and status in ('paid','queued','processing','delivered')",
   "contacts":"select count(*) from public.v2_crm_contacts where workspace_id=cast(:w as uuid)",
   "deals":"select count(*) from public.v2_crm_deals where workspace_id=cast(:w as uuid)",
   "tickets":"select count(*) from public.v2_desk_tickets where workspace_id=cast(:w as uuid)",
   "suite_records":"select count(*) from public.v2_suite_records where workspace_id=cast(:w as uuid)"}.items()}
  stats["conversion_rate"] = round((stats["paid_orders"] / stats["orders"] * 100),1) if stats["orders"] else 0
  stats["average_order_value"] = round(float(stats["revenue_kes"])/stats["paid_orders"],2) if stats["paid_orders"] else 0
  stats["finance_income"]=c.execute(text("select coalesce(sum(amount_kes),0) from public.v2_suite_records where workspace_id=cast(:w as uuid) and record_type='income' and status not in ('cancelled','void')"),{"w":w["id"]}).scalar_one()
  stats["finance_expenses"]=c.execute(text("select coalesce(sum(amount_kes),0) from public.v2_suite_records where workspace_id=cast(:w as uuid) and record_type='expense' and status not in ('cancelled','void')"),{"w":w["id"]}).scalar_one()
  stats["pipeline_value"]=c.execute(text("select coalesce(sum(value_kes),0) from public.v2_crm_deals where workspace_id=cast(:w as uuid) and stage not in ('won','lost')"),{"w":w["id"]}).scalar_one()
  stats["won_deals"]=c.execute(text("select count(*) from public.v2_crm_deals where workspace_id=cast(:w as uuid) and stage='won'"),{"w":w["id"]}).scalar_one()
  finance_total=float(stats["finance_income"])+float(stats["finance_expenses"])
  income_share=round(float(stats["finance_income"])/finance_total*100,1) if finance_total else 0
  stats["net_recorded_result"]=float(stats["finance_income"])-float(stats["finance_expenses"])
  trend=[dict(x) for x in c.execute(text("""select to_char(month_start,'Mon') label,
    coalesce(sum(amount_kes),0)::numeric revenue
    from generate_series(date_trunc('month',now())-interval '5 months',date_trunc('month',now()),interval '1 month') month_start
    left join public.v2_service_orders o on o.workspace_id=cast(:w as uuid)
      and date_trunc('month',o.created_at)=month_start
      and o.status in ('paid','queued','processing','delivered')
    group by month_start order by month_start"""),{"w":w["id"]}).mappings()]
  peak=max([float(x["revenue"]) for x in trend] or [0]) or 1
  for x in trend:x["bar"]=max(3,round(float(x["revenue"])/peak*100))
  mix=[dict(x) for x in c.execute(text("""select p.name,coalesce(sum(o.amount_kes),0)::numeric revenue
    from public.v2_products p left join public.v2_service_orders o on o.product_id=p.id
      and o.workspace_id=cast(:w as uuid) and o.status in ('paid','queued','processing','delivered')
    where p.slug in ('crm','workflowgenius-ai','commercepilot-ai','supportbot-ai','profitpilot-ai')
    group by p.name order by revenue desc,p.name"""),{"w":w["id"]}).mappings()]
  total_mix=sum(float(x["revenue"]) for x in mix)
  for x in mix:x["share"]=round(float(x["revenue"])/total_mix*100,1) if total_mix else 0
  orders=[dict(x) for x in c.execute(text("""select order_number,status,amount_kes,created_at
    from public.v2_service_orders where workspace_id=cast(:w as uuid)
    order by created_at desc limit 8"""),{"w":w["id"]}).mappings()]
 return page("Vanman One · Business overview","""<style>
 .one-hero{position:relative;overflow:hidden;background:radial-gradient(circle at 88% 12%,#31599a66 0,transparent 34%),linear-gradient(125deg,#0b1425,#142b4c 62%,#1a3c68);border:1px solid #29466e;border-radius:22px;padding:30px;margin:4px 0 22px;color:#f5f8ff;display:flex;justify-content:space-between;align-items:center;gap:22px;flex-wrap:wrap}
 .one-hero h1{font-size:clamp(28px,4vw,40px);line-height:1.08;letter-spacing:-.045em;margin:8px 0}.one-hero p{color:#c4d3e9;max-width:650px;line-height:1.6;margin:8px 0 0}
 .one-actions{display:flex;gap:9px;flex-wrap:wrap}.one-section-head{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap;margin:28px 0 13px}.one-section-head h2{font-size:20px;margin:5px 0}.one-section-head p{color:#9eacc2;font-size:12px;margin:4px 0}
 .one-module-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:13px;margin:14px 0 22px}
 .one-module{position:relative;display:flex;flex-direction:column;min-height:155px;padding:18px;border:1px solid #293b56;border-radius:16px;background:linear-gradient(155deg,#121f33,#0d1727);text-decoration:none;color:#f0f5ff;transition:transform .16s,border-color .16s,box-shadow .16s}
 .one-module:hover{transform:translateY(-2px);border-color:#6288d6;box-shadow:0 12px 28px #0005}
 .one-module .module-icon{width:34px;height:34px;display:grid;place-items:center;border-radius:10px;background:#20395e;color:#a9c7ff;font-weight:850;font-size:15px;margin-bottom:13px}
 .one-module strong{font-size:15px}.one-module p{font-size:12px;line-height:1.5;color:#a9b8ce;margin:7px 0 13px;flex:1}
 .one-module .module-open{font-size:11px;color:#91b4ff;font-weight:750}.one-module.planned{border-style:dashed;opacity:.8}.one-module.planned .module-open{color:#c3a978}.one-module.locked{border-style:dashed;border-color:#7a6337;background:linear-gradient(155deg,#211c15,#111722)}.one-module.locked .module-open{color:#e8c77e}.one-lock{display:inline-flex;align-items:center;gap:5px;font-size:10px;color:#e8c77e;border:1px solid #79633c;border-radius:999px;padding:4px 8px;width:max-content;margin-bottom:10px}
 .one-main-grid{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(270px,1fr);gap:15px;margin:18px 0}
 .one-panel{background:#101b2b;border:1px solid #29384f;border-radius:17px;padding:20px;min-width:0}.one-panel h2{font-size:16px;margin:0 0 5px}.one-muted{font-size:12px;color:#9eacc2;margin:0 0 16px}
 .one-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:16px 0}
 .one-kpi{background:#101b2b;border:1px solid #29384f;border-radius:15px;padding:16px}.one-kpi span{font-size:11px;color:#a5b4c9}.one-kpi strong{display:block;font-size:23px;letter-spacing:-.035em;margin:8px 0 4px;color:#f5f8ff}.one-kpi small{font-size:10px;color:#8fa0b8}
 .one-bars{height:165px;display:flex;align-items:end;gap:11px;border-bottom:1px solid #30415a;padding:8px 2px 0}.one-bar-col{height:100%;flex:1;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:7px;min-width:0}.one-bar{width:min(32px,75%);min-height:3px;background:linear-gradient(180deg,#80adff,#3b68d6);border-radius:6px 6px 2px 2px}.one-bar-col small{font-size:10px;color:#9eacc2}
 .one-link{font-size:12px;color:#9dbdff;font-weight:750;text-decoration:none}
 @media(max-width:760px){.one-main-grid{grid-template-columns:1fr}.one-hero{padding:22px}.one-hero h1{font-size:28px}}
 </style>
 <section class=one-hero><div><div class=eyebrow style='color:#a9c5ff'>VANMAN ONE · YOUR BUSINESS, CONNECTED</div><h1>One workspace for {{ w.name }}.</h1><p>Welcome back, {{ u.email.split('@')[0] }}. Manage customers, money, operations, people and business intelligence from one connected platform.</p></div><div class=one-actions><a class=button href="{{ url_for('vanman_features.plan_center') }}">Subscription &amp; access</a><a class='button secondary' href="{{ url_for('vanman_features.business_settings') }}">Business settings</a></div></section>
 <section class=one-panel style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin:16px 0"><div><div class=eyebrow>WORKSPACE EDITION</div><strong style="font-size:18px">{{ plan_key|title }}</strong><p class=one-muted style="margin:4px 0 0">{% if plan_key=='starter' %}Essential tools and a simple business snapshot for day-to-day control.{% elif plan_key=='growth' %}Deeper operating insight, expanded collaboration and workflow visibility.{% elif plan_key=='scale' %}Advanced business visibility, analytics and organisation-wide operations.{% else %}Enterprise configuration and capabilities according to your agreement.{% endif %}</p></div><a class=one-link href="{{ url_for('vanman_features.plan_center') }}">Manage plan and access →</a></section><div class=one-kpis>
 <article class=one-kpi><span>Verified revenue</span><strong>KSh {{ '{:,.2f}'.format(stats.revenue_kes) }}</strong><small>Confirmed paid and fulfilled orders</small></article>
 <article class=one-kpi><span>Paid orders</span><strong>{{ stats.paid_orders }}</strong><small>Of {{ stats.orders }} recorded orders</small></article>
 <article class=one-kpi><span>Customers &amp; leads</span><strong>{{ stats.contacts }}</strong><small>CRM records in this workspace</small></article>
 <article class=one-kpi><span>Order conversion</span><strong>{{ stats.conversion_rate }}%</strong><small>Paid orders ÷ all orders</small></article>
 <article class=one-kpi><span>Average paid order</span><strong>KSh {{ '{:,.2f}'.format(stats.average_order_value) }}</strong><small>Verified revenue ÷ paid orders</small></article>
 <article class=one-kpi><span>Support tickets</span><strong>{{ stats.tickets }}</strong><small>Tickets recorded in this workspace</small></article>
 <article class=one-kpi><span>Recorded net result</span><strong>KSh {{ '{:,.2f}'.format(stats.net_recorded_result) }}</strong><small>Recorded income less expenses</small></article>
 <article class=one-kpi><span>Open pipeline value</span><strong>KSh {{ '{:,.2f}'.format(stats.pipeline_value) }}</strong><small>Deals not marked won or lost</small></article>
 <article class=one-kpi><span>Deals won</span><strong>{{ stats.won_deals }}</strong><small>CRM deals marked won</small></article>
 </div>
 <div class=one-section-head><div><div class=eyebrow>UNIFIED BUSINESS PLATFORM</div><h2>Your business modules</h2><p>Open a specialist workspace. Modules share your organisation's authorised data.</p></div><a class=one-link href="{{ url_for('vanman_suite.hub') }}">All product workspaces →</a></div>
 <div class=one-module-grid>{% for module in dashboard_modules %}
 {% if module.included %}<a class=one-module href="{{ module.href }}"><span class=module-icon>{{ module.key[:2]|upper }}</span><strong>{{ module.label }}</strong><p>{{ module.description }}</p><span class=module-open>Open {{ module.label }} →</span></a>
 {% else %}<a class="one-module locked" href="{{ url_for('vanman_features.plan_center') }}"><span class=one-lock>LOCKED · {{ module.minimum_plan|title }}+</span><strong>{{ module.label }}</strong><p>{{ module.description }}</p><span class=module-open>Upgrade to {{ module.minimum_plan|title }} →</span></a>{% endif %}
 {% endfor %}
 <div class="one-module planned"><span class=module-icon>CS</span><strong>CyberShield</strong><p>Website security monitoring is planned as a specialist module. It is not yet available for customer use.</p><span class=module-open>Planned module</span></div>
 </div>
 <div class=one-main-grid><section class=one-panel><h2>Revenue performance</h2><p class=one-muted>Monthly verified revenue · last six months</p><div class=one-bars>{% for m in trend %}<div class=one-bar-col><div class=one-bar title="KSh {{ '{:,.2f}'.format(m.revenue) }}" style="height:{{ m.bar }}%"></div><small>{{ m.label }}</small></div>{% endfor %}</div><p class=one-muted style='margin-top:12px'>Only confirmed paid, queued, processing or delivered orders are counted. This is historical activity, not a forecast.</p></section>
 <section class=one-panel><div style='display:flex;justify-content:space-between;gap:8px;align-items:center'><h2>Finance overview</h2><a class=one-link href="{{ url_for('vanman_features.business_insights') }}">Financial analysis →</a></div><p class=one-muted>Recorded income and expenses. Management records are not audited accounts.</p><div style='display:flex;align-items:center;gap:20px;flex-wrap:wrap'><div style='width:145px;height:145px;flex:0 0 auto;border-radius:50%;display:grid;place-items:center;background:conic-gradient(#4f8cf5 0 {{ income_share }}%,#e59b62 {{ income_share }}% 100%)'><div style='width:88px;height:88px;border-radius:50%;background:#101b2b;display:grid;place-items:center;text-align:center;color:#fff;font-size:11px'><strong>KSh {{ '{:,.0f}'.format(stats.net_recorded_result) }}</strong><br>Net result</div></div><div style='flex:1;min-width:180px;font-size:12px;color:#cbd6e6'><p>Recorded income <strong style='float:right'>KSh {{ '{:,.2f}'.format(stats.finance_income) }}</strong></p><p>Recorded expenses <strong style='float:right'>KSh {{ '{:,.2f}'.format(stats.finance_expenses) }}</strong></p><p>Net recorded result <strong style='float:right'>KSh {{ '{:,.2f}'.format(stats.net_recorded_result) }}</strong></p><p>Open pipeline <strong style='float:right'>KSh {{ '{:,.2f}'.format(stats.pipeline_value) }}</strong></p></div></div>{% if not finance_total %}<p class=one-muted>No income or expense entries recorded yet; the chart will populate as records are added.</p>{% endif %}</section></div>
 <section class=one-panel><div style='display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap'><div><h2>Recent business activity</h2><p class=one-muted>Latest orders recorded in this workspace</p></div><a class=one-link href="{{ url_for('my_orders') }}">View all orders →</a></div>{% for o in orders %}<div class=row><div><strong>{{ o.order_number }}</strong><small>{{ o.created_at.strftime('%d %b %Y') }} · KSh {{ '{:,.2f}'.format(o.amount_kes) }}</small></div><span class=status>{{ o.status|replace('_',' ')|title }}</span></div>{% else %}<p class=one-muted>No orders have been recorded yet. Open a module to start managing your business.</p>{% endfor %}</section>
 """,u=u,w=w,stats=stats,orders=orders,trend=trend,mix=mix,plan_key=plan_key,dashboard_modules=dashboard_modules,finance_total=finance_total,income_share=income_share)

@app.route("/app/forecast",methods=["GET"])
@require_login
def revenue_forecast():
 u=current_user();w=workspace(u)
 try:
  growth=float(request.args.get("growth","0"))
 except (TypeError,ValueError):
  growth=0
 growth=max(-50,min(100,growth))
 with user_db(u) as c:
  history=[dict(x) for x in c.execute(text("""select to_char(month_start,'Mon YYYY') label,
    coalesce(sum(o.amount_kes),0)::numeric revenue
    from generate_series(date_trunc('month',now())-interval '5 months',date_trunc('month',now()),interval '1 month') month_start
    left join public.v2_service_orders o on o.workspace_id=cast(:w as uuid)
      and date_trunc('month',o.created_at)=month_start
      and o.status in ('paid','queued','processing','delivered')
    group by month_start order by month_start"""),{"w":w["id"]}).mappings()]
 from vanman_v2.forecasting import build_revenue_forecast
 forecast=build_revenue_forecast([float(x["revenue"] or 0) for x in history],growth,6)
 peak=max([float(x["revenue"]) for x in history]+[float(x["revenue"]) for x in forecast] or [0]) or 1
 for x in history+forecast:x["bar"]=max(2,round(float(x["revenue"])/peak*100))
 average=sum(float(x["revenue"] or 0) for x in history)/len(history) if history else 0
 projected=sum(float(x["revenue"]) for x in forecast)
 return page("Revenue forecast","""<div class=heading><div><div class=eyebrow>FINANCE · PLANNING</div><h1>Revenue forecasting</h1><p class=muted>Six-month projection using verified historical paid orders and an editable growth assumption.</p></div><a class='button secondary' href="{{ url_for('dashboard') }}">Workspace</a></div>
 <section class=panel><form method=get action="{{ url_for('revenue_forecast') }}" class=split><label class=field>Monthly growth assumption (%)<input type=number name=growth min=-50 max=100 step=0.5 value="{{ growth }}"></label><div style='align-self:end;padding-bottom:15px'><button class=button>Recalculate forecast</button></div></form><p class=brief>Assumption range: -50% to +100% monthly. This is a scenario, not a guaranteed result.</p></section>
 <div class=metrics><article class=metric><span>Historical average monthly revenue</span><strong>KSh {{ '{:,.2f}'.format(average) }}</strong><small>Last six calendar months</small></article><article class=metric><span>Projected next six-month revenue</span><strong>KSh {{ '{:,.2f}'.format(projected) }}</strong><small>Based on the selected growth assumption</small></article><article class=metric><span>Growth assumption</span><strong>{{ growth }}%</strong><small>Compounded monthly</small></article></div>
 <section class=panel><h2>Historical vs projected revenue</h2><p class=brief>Historical bars include only confirmed paid, queued, processing or delivered orders. Forecast bars are estimates.</p><div style='display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:8px;align-items:end;height:230px;padding:16px 0;border-bottom:1px solid #263449'>{% for x in history %}<div style='height:100%;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:7px;min-width:0'><div title="KSh {{ '{:,.2f}'.format(x.revenue) }}" style='height:{{ x.bar }}%;width:70%;background:#4b83f0;border-radius:6px 6px 2px 2px'></div><small style='font-size:10px;color:#a8b5c9'>{{ x.label }}</small></div>{% endfor %}{% for x in forecast %}<div style='height:100%;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:7px;min-width:0'><div title="Estimated KSh {{ '{:,.2f}'.format(x.revenue) }}" style='height:{{ x.bar }}%;width:70%;background:#29a88a;border-radius:6px 6px 2px 2px'></div><small style='font-size:10px;color:#a8b5c9'>{{ x.label }}</small></div>{% endfor %}</div><p class=brief>Blue = historical verified revenue. Teal = forecast. If no paid history exists, the forecast starts at zero rather than inventing a baseline.</p></section>
 """,history=history,forecast=forecast,growth=growth,average=average,projected=projected)


@app.get("/app/products")
@require_login
def catalogue():
 with user_db(current_user()) as c:items=[dict(x) for x in c.execute(text("select * from public.v2_products where active=true and slug in ('crm','workflowgenius-ai','commercepilot-ai','supportbot-ai','profitpilot-ai') order by display_order")).mappings()]
 selected=(request.args.get("service") or "").strip()
 return page("Services & Order","""<div class=heading><div><div class=eyebrow>ONE VANMAN SERVICE CATALOGUE</div><h1>Choose what you need</h1><p class=muted>All available Vanman services and products are accessed here using your single account. Select once to create a request; you can review the quote before any payment.</p></div><a class=button href="{{ url_for('my_orders') }}">My orders</a></div><section class=panel><h2>One simple ordering process</h2><div class=metrics><div class=metric><strong>1</strong><span>Select a service</span><small>Browse all available options.</small></div><div class=metric><strong>2</strong><span>Place request</span><small>No repeated account creation.</small></div><div class=metric><strong>3</strong><span>Review quotation</span><small>Confirm scope and price.</small></div><div class=metric><strong>4</strong><span>Pay when ready</span><small>Only after the price is confirmed.</small></div></div></section><section class=panel><label class=field>Search all services<input id=product-search type=search value="{{ selected }}" placeholder='Search by service, product or business need'></label><p class=muted id=product-count aria-live=polite>{{ items|length }} services available</p></section><div class=cards id=product-list>{% for p in items %}<article class=card data-product-card data-search="{{ (p.name ~ ' ' ~ p.category ~ ' ' ~ p.summary ~ ' ' ~ p.slug)|lower }}"><div class=eyebrow>{{ p.category }}</div><h3>{{ p.name }}</h3><p>{{ p.summary }}</p><div class=price>{% if p.price_kes and p.price_kes>0 %}KSh {{ '{:,.2f}'.format(p.price_kes) }}{% else %}Quotation after request{% endif %}</div><form method=post action="{{ url_for('order_create',slug=p.slug) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class='button full'>Select this service</button></form></article>{% endfor %}</div><script>(function(){const input=document.getElementById('product-search');if(!input)return;const cards=[...document.querySelectorAll('[data-product-card]')],count=document.getElementById('product-count');function filter(){const q=input.value.trim().toLowerCase();let n=0;cards.forEach(card=>{const show=!q||card.dataset.search.includes(q);card.hidden=!show;if(show)n++;});count.textContent=n+' matching services';}input.addEventListener('input',filter);filter();if(input.value){const first=cards.find(c=>!c.hidden);if(first){first.scrollIntoView({block:'center',behavior:'smooth'});first.style.outline='2px solid #5875d8';first.style.outlineOffset='3px';}}})();</script>""",items=items,selected=selected)

@app.get("/app/orders")
@require_login
def my_orders():
 u=current_user()
 with user_db(u) as c:
  orders=[dict(x) for x in c.execute(text("""select o.id::text,o.order_number,o.status,o.amount_kes,o.created_at,p.name product
   from public.v2_service_orders o join public.v2_products p on p.id=o.product_id
   where o.customer_user_id=cast(:u as uuid) order by o.created_at desc limit 50"""),{"u":u["id"]}).mappings()]
 counts={"all":len(orders),"paid":sum(1 for x in orders if x["status"] in ("paid","queued","processing","delivered")),
         "pending":sum(1 for x in orders if x["status"] in ("awaiting_payment","pending","payment_pending")),
         "delivery":sum(1 for x in orders if x["status"] in ("queued","processing"))}
 return page("My orders","""<style>
 .orders-hero{background:radial-gradient(circle at 85% 10%,#183b70 0,transparent 38%),linear-gradient(120deg,#080d18,#111c31);border:1px solid #24344f;border-radius:22px;padding:26px;margin:8px 0 20px;color:#f4f7ff}
 .orders-hero h1{font-size:clamp(27px,4vw,36px);letter-spacing:-.045em;margin:7px 0}.orders-hero p{color:#aebbd0;max-width:580px}
 .orders-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
 .orders-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:16px 0}
 .orders-stat{background:#101a2b;border:1px solid #263650;border-radius:16px;padding:15px;min-width:0}
 .orders-stat span{display:block;color:#9eacc2;font-size:12px}.orders-stat strong{display:block;color:#f4f7ff;font-size:25px;margin-top:7px}
 .orders-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:20px 0 14px}
 .orders-search{flex:1;min-width:210px}.orders-search input{width:100%;background:#0d1626;color:#f4f7ff;border:1px solid #2b3a53;border-radius:12px;padding:12px 14px}
 .orders-filters{display:flex;gap:7px;flex-wrap:wrap}.orders-filter{border:1px solid #2b3a53;background:#101a2b;color:#c2cee0;border-radius:999px;padding:8px 13px;cursor:pointer;font-size:12px}
 .orders-filter.active{background:#1d3761;border-color:#5488df;color:#fff}
 .orders-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
 .order-card{display:block;text-decoration:none;background:linear-gradient(145deg,#111c2e,#0c1422);border:1px solid #263650;border-radius:17px;padding:17px;color:#edf3ff;transition:border-color .18s,transform .18s}
 .order-card:hover{border-color:#5b8fe7;transform:translateY(-2px)}
 .order-top,.order-bottom{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
 .order-id{font-size:11px;letter-spacing:.08em;color:#91a6c6}.order-date{font-size:11px;color:#8999b2}
 .order-card h3{font-size:17px;margin:13px 0 7px;color:#f7f9ff}.order-amount{font-size:19px;font-weight:800;letter-spacing:-.03em;color:#fff}
 .order-status{display:inline-flex;align-items:center;border:1px solid #34455f;background:#18263b;color:#d7e4f8;border-radius:999px;padding:5px 9px;font-size:11px;text-transform:capitalize}
 .order-status[data-status="paid"],.order-status[data-status="delivered"]{background:#123328;border-color:#28644e;color:#9ee5c5}
 .order-status[data-status="failed"],.order-status[data-status="cancelled"]{background:#3a2028;border-color:#75404c;color:#ffc1c8}
 .order-status[data-status="awaiting_payment"],.order-status[data-status="pending"]{background:#392f19;border-color:#705b2a;color:#f3d58a}
 .order-open{font-size:12px;color:#8fb5ff}
 .orders-empty{grid-column:1/-1;text-align:center;background:#101a2b;border:1px dashed #34445e;border-radius:18px;padding:34px 20px;color:#aebbd0}
 .orders-empty h2{color:#f4f7ff;margin:8px 0}
 @media(max-width:760px){.orders-stats{grid-template-columns:repeat(2,minmax(0,1fr))}.orders-list{grid-template-columns:1fr}.orders-hero{padding:21px}}
 </style>
 <section class=orders-hero><div class=eyebrow>VANMAN · CUSTOMER CENTRE</div><h1>Your orders, all in one place.</h1><p>Follow every request from payment confirmation through processing and final delivery. Open an order to view its full timeline and payment details.</p><div class=orders-actions><a class=button href="{{ url_for('catalogue') }}">Browse five products</a><a class="button secondary" href="{{ url_for('vanman_features.plan_center') }}">My plan &amp; features</a></div></section>
 <div class=orders-stats><div class=orders-stat><span>Total orders</span><strong>{{ counts.all }}</strong></div><div class=orders-stat><span>Paid / completed</span><strong>{{ counts.paid }}</strong></div><div class=orders-stat><span>Awaiting payment</span><strong>{{ counts.pending }}</strong></div><div class=orders-stat><span>In progress</span><strong>{{ counts.delivery }}</strong></div></div>
 <div class=orders-toolbar><label class=orders-search><input id=orders-search type=search placeholder="Search by order number or product…" aria-label="Search orders"></label><div class=orders-filters aria-label="Filter orders"><button type=button class="orders-filter active" data-filter=all>All</button><button type=button class=orders-filter data-filter=pending>Awaiting payment</button><button type=button class=orders-filter data-filter=paid>Paid / completed</button><button type=button class=orders-filter data-filter=delivery>In progress</button></div></div>
 <p class=muted id=orders-result-count>{{ orders|length }} orders shown</p>
 <div class=orders-list id=orders-list>{% for o in orders %}<a class=order-card data-order-card data-status="{{ o.status|lower }}" data-search="{{ (o.order_number ~ ' ' ~ o.product)|lower }}" href="{{ url_for('order_detail',oid=o.id) }}"><div class=order-top><span class=order-id>{{ o.order_number }}</span><span class=order-date>{{ o.created_at.strftime('%d %b %Y · %H:%M') }}</span></div><h3>{{ o.product }}</h3><div class=order-bottom><strong class=order-amount>KSh {{ '{:,.2f}'.format(o.amount_kes) }}</strong><span class=order-status data-status="{{ o.status|lower }}">{{ o.status|replace('_',' ')|title }}</span></div><div class=order-bottom style="margin-top:15px"><span class=order-open>View order details</span><span class=order-open>→</span></div></a>{% else %}<section class=orders-empty><div class=eyebrow>NO ORDERS YET</div><h2>Your next step starts here.</h2><p>Choose one of the five Vanman products to create your first order. Your payment and delivery updates will appear here.</p><a class=button href="{{ url_for('catalogue') }}">Explore products</a></section>{% endfor %}</div>
 <script>(function(){const cards=[...document.querySelectorAll('[data-order-card]')],search=document.getElementById('orders-search'),buttons=[...document.querySelectorAll('[data-filter]')],count=document.getElementById('orders-result-count');let filter='all';function update(){const q=(search?.value||'').trim().toLowerCase();let shown=0;cards.forEach(card=>{const s=card.dataset.status,group=filter==='pending'?['awaiting_payment','pending','payment_pending'].includes(s):filter==='paid'?['paid','delivered'].includes(s):filter==='delivery'?['queued','processing'].includes(s):true;const visible=group&&card.dataset.search.includes(q);card.hidden=!visible;if(visible)shown++;});if(count)count.textContent=shown+' of '+cards.length+' orders shown';}buttons.forEach(btn=>btn.addEventListener('click',()=>{filter=btn.dataset.filter;buttons.forEach(b=>b.classList.toggle('active',b===btn));update();}));search?.addEventListener('input',update);update();})();</script>
 """,orders=orders,counts=counts)

@app.post("/app/products/<slug>/order")
@require_login
def order_create(slug):
 u=current_user();w=workspace(u)
 with user_db(u) as c:p=c.execute(text("select id::text,price_kes from public.v2_products where slug=:s and active=true"),{"s":slug}).mappings().first()
 if not p:abort(404)
 brief=request.form.get("brief","").strip()
 if len(brief)>5000:flash("Please keep the brief under 5,000 characters.","error");return redirect(url_for("catalogue"))
 oid=str(uuid4());number="VAN-"+secrets.token_hex(5).upper();amount=Decimal(str(p["price_kes"] or 0))
 with engine().begin() as c:c.execute(text("""insert into public.v2_service_orders(id,order_number,workspace_id,customer_user_id,product_id,status,amount_kes,requirements)
 values(cast(:id as uuid),:n,cast(:w as uuid),cast(:u as uuid),cast(:p as uuid),'awaiting_payment',:a,jsonb_build_object('brief',cast(:b as text)))"""),
 {"id":oid,"n":number,"w":w["id"],"u":u["id"],"p":p["id"],"a":amount,"b":brief})
 flash("Order request created. "+("You can proceed to payment." if amount>0 else "Vanman will confirm the price before payment."),"success")
 return redirect(url_for("order_detail",oid=oid))

@app.get("/app/orders/<oid>")
@require_login
def order_detail(oid):
 u=current_user()
 with user_db(u) as c:
  o=c.execute(text("""select o.id::text,o.order_number,o.status,o.amount_kes,o.requirements,o.created_at,p.name product
  from public.v2_service_orders o join public.v2_products p on p.id=o.product_id
  where o.id=cast(:id as uuid) and o.customer_user_id=cast(:u as uuid)"""),{"id":oid,"u":u["id"]}).mappings().first()
  if not o:abort(404)
  pays=[dict(x) for x in c.execute(text("select provider_reference,status,channel,amount_kes from public.v2_payment_transactions where order_id=cast(:id as uuid) order by created_at desc"),{"id":oid}).mappings()]
  job=c.execute(text("select status,output,error_message from public.v2_delivery_jobs where order_id=cast(:id as uuid)"),{"id":oid}).mappings().first()
 return page(o["order_number"],"""<div class=heading><div><div class=eyebrow>{{ o.order_number }}</div><h1>{{ o.product }}</h1><p class=muted>Status: {{ o.status }}</p></div></div><div class=split><section class=panel><h2>Order summary</h2><p>{{ o.requirements.brief if o.requirements else '' }}</p><div class=price>KSh {{ '{:,.2f}'.format(o.amount_kes) }}</div>{% if o.amount_kes>0 and o.status=='awaiting_payment' %}<form method=post action="{{ url_for('pay_order',oid=o.id) }}" id=order-payment-form><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field for=payment-channel>Choose how to pay<select name=channel id=payment-channel required><option value=card selected>Paystack checkout · Cards and enabled payment methods</option><option value=mpesa>M-PESA · STK push</option></select></label><div id=card-payment-details class=notice><strong>Secure Paystack checkout</strong><br>Choose any payment method enabled for this Vanman merchant account. Depending on activation and customer eligibility, Paystack may offer cards (Visa, Mastercard and eligible Amex), M-PESA, Airtel Money, PesaLink, Apple Pay and Google Pay. Vanman never collects or stores card details.</div><div id=mpesa-payment-details hidden><label class=field for=mpesa-phone>M-PESA phone number<input id=mpesa-phone name=phone type=tel inputmode=tel autocomplete=tel placeholder=0712345678 pattern="(?:\\+?254|0)?[17][0-9]{8}" maxlength=13></label><p class=muted>We’ll send an STK push to this number. Confirm it on your phone to continue.</p></div><button class='button full' id=payment-submit>Continue to secure Paystack checkout</button><p class=muted id=payment-security-note>Payment status changes only after Paystack verifies the transaction.</p></form><script>(function(){const method=document.getElementById('payment-channel'),phone=document.getElementById('mpesa-phone'),card=document.getElementById('card-payment-details'),mpesa=document.getElementById('mpesa-payment-details'),submit=document.getElementById('payment-submit'),note=document.getElementById('payment-security-note');if(!method)return;function update(){const value=method.value;card.hidden=value!=='card';mpesa.hidden=value!=='mpesa';if(phone){phone.required=value==='mpesa';phone.disabled=value!=='mpesa';}if(value==='card'){submit.disabled=false;submit.textContent='Continue to secure Paystack checkout';note.textContent='Payment status changes only after Paystack verifies the transaction.';}else{submit.disabled=false;submit.textContent='Send M-PESA payment prompt';note.textContent='The order remains unpaid until Paystack confirms the M-PESA payment.';}}method.addEventListener('change',update);update();})();</script>{% else %}<p class=muted>Pricing must be confirmed before payment is available.</p>{% endif %}</section><section class=panel><h2>Payments</h2>{% for p in pays %}<div class=row><strong>{{ p.provider_reference }}</strong><span class=status>{{ p.status }}</span></div>{% else %}<p class=muted>No payment attempts.</p>{% endfor %}<h2>Delivery</h2>{% if job %}<p>{{ job.status }}</p>{% if job.output %}<pre>{{ job.output.text }}</pre>{% endif %}{% else %}<p class=muted>Delivery begins after verified payment.</p>{% endif %}</section></div>""",o=dict(o),pays=pays,job=dict(job) if job else None)

@app.post("/app/orders/<oid>/pay")
@require_login
def pay_order(oid):
 u=current_user();channel=request.form.get("channel","card");phone=request.form.get("phone","")
 if channel not in ("card","mpesa"):abort(400)
 digits=""
 if channel=="mpesa":
  digits=re.sub(r"\D","",phone)
  if len(digits)==10 and digits.startswith("0"):digits="254"+digits[1:]
  elif len(digits)==9 and digits[0] in "17":digits="254"+digits
  if not re.fullmatch(r"254[17]\d{8}",digits):
   flash("Enter a valid Kenyan mobile number.","error")
   return redirect(url_for("order_detail",oid=oid))
 # Lock the order while reserving an attempt. Concurrent submissions for this
 # order serialize here, so only one active Paystack attempt can be created.
 with engine().begin() as c:
  o=c.execute(text("""select o.id::text,o.order_number,o.amount_kes,o.status
   from public.v2_service_orders o where o.id=cast(:id as uuid)
   and o.customer_user_id=cast(:u as uuid) for update"""),{"id":oid,"u":u["id"]}).mappings().first()
  if not o:abort(404)
  amount=Decimal(str(o["amount_kes"]))
  if o["status"]!="awaiting_payment" or amount<=0:
   flash("A confirmed price is required before payment.","error")
   return redirect(url_for("order_detail",oid=oid))
  active=c.execute(text("""select status from public.v2_payment_transactions
   where order_id=cast(:o as uuid) and status in ('initiated','pending')
   order by created_at desc limit 1"""),{"o":oid}).first()
  if active and payment_attempt_active(active[0]):
   flash("A payment attempt is already in progress. Complete it or wait for Paystack confirmation before trying again; this prevents duplicate charges.","error")
   return redirect(url_for("order_detail",oid=oid))
  ref="VM"+secrets.token_hex(12).upper()
  c.execute(text("""insert into public.v2_payment_transactions
   (order_id,provider,provider_reference,channel,amount_kes,status)
   values(cast(:o as uuid),'paystack',:r,:ch,:a,'initiated')"""),
   {"o":oid,"r":ref,"ch":channel,"a":amount})
 payload={"email":u["email"],"amount":minor(amount),"currency":"KES","reference":ref,
  "metadata":{"order_id":oid,"order_number":o["order_number"]}}
 try:
  if channel=="card":
   payload["callback_url"]=url_for("payment_return",_external=True)
   data=paystack("transaction/initialize",payload);auth_url=data.get("authorization_url");display=""
  else:
   payload["mobile_money"]={"phone":"+"+digits,"provider":"mpesa"}
   data=paystack("charge",payload);auth_url=data.get("authorization_url");display=data.get("display_text","")
   if data.get("reference") and data.get("reference")!=ref:
    raise RuntimeError("Paystack returned a different payment reference.")
   if data.get("status") not in ("pay_offline","pending","success"):
    raise RuntimeError("Paystack did not accept the M-PESA payment request.")
  with engine().begin() as c:
   c.execute(text("""update public.v2_payment_transactions set status='pending',authorization_url=:url,
    provider_payload=cast(:p as jsonb),updated_at=now()
    where provider_reference=:r and status='initiated'"""),
    {"url":auth_url,"p":json.dumps({"status":data.get("status"),"display_text":display}),"r":ref})
  if channel=="card" and auth_url:return redirect(auth_url)
  if channel=="mpesa":
   return redirect(url_for("order_mpesa_wait",oid=oid,reference=ref))
  flash(display or "Payment prompt sent. The order stays unpaid until Paystack confirms it.","success")
 except Exception as e:
  diagnostic=getattr(e,"diagnostics",None)
  if diagnostic is not None:
   app.logger.warning("Paystack payment attempt failed ref=%s http_status=%s provider_code=%s charge_state=%s",
    ref,diagnostic.get("http_status"),diagnostic.get("code"),
    (diagnostic.get("data") or {}).get("status"))
  with engine().begin() as c:
   c.execute(text("""update public.v2_payment_transactions set status='failed',
    provider_payload=coalesce(cast(:p as jsonb),provider_payload),
    updated_at=now() where provider_reference=:r and status='initiated'"""),
    {"r":ref,"p":json.dumps(diagnostic) if diagnostic is not None else None})
  flash(str(e),"error")
 return redirect(url_for("order_detail",oid=oid))

@app.get("/app/orders/<oid>/payment/<reference>")
@require_login
def order_mpesa_wait(oid,reference):
 u=current_user()
 with engine().connect() as c:
  payment=c.execute(text("""select p.provider_reference,p.status,p.amount_kes,o.id::text order_id,o.order_number
   from public.v2_payment_transactions p join public.v2_service_orders o on o.id=p.order_id
   where p.provider_reference=:r and o.id=cast(:o as uuid)
    and o.customer_user_id=cast(:u as uuid) and p.channel='mpesa'"""),
   {"r":reference,"o":oid,"u":u["id"]}).mappings().first()
 if not payment:abort(404)
 if payment["status"]=="paid":return redirect(url_for("order_detail",oid=oid))
 return page("Complete M-PESA payment","""<section class=panel>
 <div class=eyebrow>PAYSTACK · M-PESA STK PUSH</div><h1>Check your phone</h1>
 <p class=muted>Paystack has received your M-PESA request. Enter your M-PESA PIN on your phone to approve it.</p>
 <div class=card><strong>Order {{ payment.order_number }}</strong>
 <div class=price>KSh {{ '{:,.2f}'.format(payment.amount_kes) }}</div>
 <p class=muted>Reference: {{ payment.provider_reference }}</p>
 <p id=payment-state role=status aria-live=polite>Waiting for Paystack confirmation…</p></div>
 <p class=brief>Keep this page open. Your order remains unpaid until Paystack confirms the transaction.</p>
 <a class=button secondary href="{{ url_for('order_detail',oid=oid) }}">Return to order</a></section>
 <script>(function(){const state=document.getElementById('payment-state');
 const endpoint={{ url_for('order_mpesa_status',oid=oid,reference=payment.provider_reference)|tojson }};
 let elapsed=0,stopped=false;
 async function check(){if(stopped)return;try{const r=await fetch(endpoint,{headers:{'Accept':'application/json'},cache:'no-store'});
 if(!r.ok)throw new Error('status unavailable');const d=await r.json();
 if(d.status==='paid'){stopped=true;state.textContent='Payment confirmed. Opening your order…';window.location.assign({{ url_for('order_detail',oid=oid)|tojson }});return;}
 if(d.status==='failed'){stopped=true;state.textContent='Payment was not completed. Return to the order page to try again.';return;}
 state.textContent='Waiting for Paystack confirmation…';
 }catch(e){state.textContent='Checking payment status. Keep this page open.';}
 elapsed+=4;if(elapsed>=180){stopped=true;state.textContent='The STK prompt window has ended. Check the order page shortly before trying again.';return;}
 window.setTimeout(check,4000);}check();})();</script>""",payment=dict(payment),oid=oid)


@app.get("/app/orders/<oid>/payment-status/<reference>")
@require_login
def order_mpesa_status(oid,reference):
 u=current_user()
 with engine().connect() as c:
  status=c.execute(text("""select p.status from public.v2_payment_transactions p
   join public.v2_service_orders o on o.id=p.order_id
   where p.provider_reference=:r and o.id=cast(:o as uuid)
    and o.customer_user_id=cast(:u as uuid) and p.channel='mpesa'"""),
   {"r":reference,"o":oid,"u":u["id"]}).scalar_one_or_none()
 if status is None:abort(404)
 return jsonify(status=status)


@app.get("/payments/return")
@require_login
def payment_return():
 flash("Payment is being verified. Your order updates only after Paystack confirms it.","success");return redirect(url_for("dashboard"))

@app.post("/webhooks/paystack")
@csrf.exempt
def paystack_webhook():
 raw=request.get_data(cache=False,as_text=False)
 if not valid_signature(raw,request.headers):return jsonify(ok=False),401
 try:
  event=json.loads(raw.decode());data=event.get("data") or {};event_type=str(event.get("event") or "")
  # Workspace-tier recurring billing is independent of legacy product orders.
  if event_type=="charge.success":
   ref=str(data.get("reference") or "")
   if ref and data.get("currency")=="KES" and data.get("status")=="success":
    with engine().begin() as c:
     intent=c.execute(text("""select workspace_id::text,plan_key,amount_kes,status
      from public.v2_workspace_billing_checkouts where provider_reference=:r for update"""),{"r":ref}).mappings().first()
     if intent:
      if int(data.get("amount") or 0)!=minor(intent["amount_kes"]):
       return jsonify(ok=False,error="amount_mismatch"),400
      if intent["status"]=="paid":
       return jsonify(ok=True,duplicate=True)
      c.execute(text("""update public.v2_workspace_billing_checkouts set status='paid',paid_at=now(),updated_at=now()
       where provider_reference=:r and status in ('initiated','pending')"""),{"r":ref})
      sub=data.get("subscription") or {};customer=data.get("customer") or {}
      sub_code=str(data.get("subscription_code") or sub.get("subscription_code") or "")[:100]
      customer_code=str(customer.get("customer_code") or "")[:100]
      email=str(customer.get("email") or "")[:180].lower()
      c.execute(text("""insert into public.v2_workspace_billing_subscriptions
       (workspace_id,plan_key,status,amount_kes,currency,customer_email,paystack_customer_code,
        paystack_subscription_code,current_period_start,current_period_end,last_payment_reference,updated_at)
       values(cast(:w as uuid),:plan,'active',:amount,'KES',:email,:customer,:sub,now(),
        now()+interval '1 month',:ref,now())
       on conflict(workspace_id) do update set plan_key=excluded.plan_key,status='active',
        amount_kes=excluded.amount_kes,customer_email=coalesce(nullif(excluded.customer_email,''),v2_workspace_billing_subscriptions.customer_email),
        paystack_customer_code=coalesce(nullif(excluded.paystack_customer_code,''),v2_workspace_billing_subscriptions.paystack_customer_code),
        paystack_subscription_code=coalesce(nullif(excluded.paystack_subscription_code,''),v2_workspace_billing_subscriptions.paystack_subscription_code),
        current_period_start=now(),current_period_end=now()+interval '1 month',grace_ends_at=null,
        cancel_at_period_end=false,last_payment_reference=excluded.last_payment_reference,updated_at=now()"""),
       {"w":intent["workspace_id"],"plan":intent["plan_key"],"amount":intent["amount_kes"],"email":email,"customer":customer_code,"sub":sub_code,"ref":ref})
      c.execute(text("update public.v2_workspaces set plan_key=:plan,updated_at=now() where id=cast(:w as uuid)"),
       {"plan":intent["plan_key"],"w":intent["workspace_id"]})
      c.execute(text("""insert into public.v2_webhook_events(provider,event_id,event_type,payload,signature_verified,processed_at)
       values('paystack',:id,'charge.success',cast(:p as jsonb),true,now()) on conflict(provider,event_id) do nothing"""),
       {"id":ref+":workspace-tier-charge.success","p":json.dumps(event)})
      return jsonify(ok=True,workspace_subscription=True)
  # Paystack sends a fresh charge.success for every recurring invoice. These
  # references are not workspace checkout references, so resolve them by the
  # verified subscription code and extend the paid period idempotently.
  if event_type=="charge.success":
   ref=str(data.get("reference") or "")
   sub=data.get("subscription") or {}
   sub_code=str(data.get("subscription_code") or (sub.get("subscription_code") if isinstance(sub,dict) else "") or "")[:100]
   if ref and sub_code and data.get("currency")=="KES" and data.get("status")=="success":
    with engine().begin() as c:
     subscription=c.execute(text("""select workspace_id::text,amount_kes,status
      from public.v2_workspace_billing_subscriptions
      where paystack_subscription_code=:sub for update"""),{"sub":sub_code}).mappings().first()
     if subscription:
      if int(data.get("amount") or 0)!=minor(subscription["amount_kes"]):
       return jsonify(ok=False,error="amount_mismatch"),400
      event_id=ref+":workspace-tier-renewal"
      inserted=c.execute(text("""insert into public.v2_webhook_events
       (provider,event_id,event_type,payload,signature_verified,processed_at)
       values('paystack',:id,'charge.success',cast(:p as jsonb),true,now())
       on conflict(provider,event_id) do nothing returning id"""),
       {"id":event_id,"p":json.dumps(event)}).first()
      if not inserted:
       return jsonify(ok=True,duplicate=True)
      next_date=str(sub.get("next_payment_date") or "") if isinstance(sub,dict) else ""
      c.execute(text("""update public.v2_workspace_billing_subscriptions set
       status='active',
       current_period_start=coalesce(current_period_end,now()),
       current_period_end=coalesce(nullif(:next_date,'')::timestamptz,
        greatest(coalesce(current_period_end,now()),now())+interval '1 month'),
       grace_ends_at=null,cancel_at_period_end=false,
       last_payment_reference=:ref,updated_at=now()
       where paystack_subscription_code=:sub"""),
       {"next_date":next_date,"ref":ref,"sub":sub_code})
      return jsonify(ok=True,workspace_subscription_renewed=True)
  if event_type=="charge.failed":
   ref=str(data.get("reference") or "")
   if ref:
    with engine().begin() as c:
     c.execute(text("""update public.v2_workspace_billing_checkouts
      set status='failed',updated_at=now()
      where provider_reference=:r and status in ('initiated','pending')"""),{"r":ref})
  if event_type=="subscription.create":
   sub_code=str(data.get("subscription_code") or "")[:100];customer=data.get("customer") or {}
   email=str(customer.get("email") or "")[:180].lower()
   customer_code=str(customer.get("customer_code") or "")[:100]
   if sub_code and email:
    with engine().begin() as c:
     checkout=c.execute(text("""select workspace_id::text,plan_key,amount_kes from public.v2_workspace_billing_checkouts
      where lower(customer_email)=:email and status in ('initiated','pending','paid')
      order by created_at desc limit 1"""),{"email":email}).mappings().first()
     if checkout:
      c.execute(text("""insert into public.v2_workspace_billing_subscriptions
       (workspace_id,plan_key,status,amount_kes,currency,customer_email,paystack_customer_code,
        paystack_subscription_code,updated_at)
       values(cast(:w as uuid),:plan,'pending',:amount,'KES',:email,:customer,:sub,now())
       on conflict(workspace_id) do update set paystack_subscription_code=excluded.paystack_subscription_code,
        paystack_customer_code=coalesce(nullif(excluded.paystack_customer_code,''),v2_workspace_billing_subscriptions.paystack_customer_code),
        updated_at=now()"""),
       {"w":checkout["workspace_id"],"plan":checkout["plan_key"],"amount":checkout["amount_kes"],
        "email":email,"customer":customer_code,"sub":sub_code})
     else:
      c.execute(text("""update public.v2_workspace_billing_subscriptions set paystack_subscription_code=:sub,
       paystack_customer_code=coalesce(nullif(:customer,''),paystack_customer_code),updated_at=now()
       where lower(customer_email)=:email and status in ('active','past_due','pending')"""),
       {"sub":sub_code,"customer":customer_code,"email":email})
   return jsonify(ok=True)
  if event_type=="invoice.payment_failed":
   sub=data.get("subscription") or {}
   sub_code=str(data.get("subscription_code") or (sub.get("subscription_code") if isinstance(sub,dict) else "") or "")[:100]
   invoice=str(data.get("invoice_code") or data.get("id") or "")[:120]
   if sub_code and invoice:
    with engine().begin() as c:
     inserted=c.execute(text("""insert into public.v2_webhook_events
      (provider,event_id,event_type,payload,signature_verified,processed_at)
      values('paystack',:id,'invoice.payment_failed',cast(:p as jsonb),true,now())
      on conflict(provider,event_id) do nothing returning id"""),
      {"id":"workspace-invoice-failed:"+invoice,"p":json.dumps(event)}).first()
     if not inserted:
      return jsonify(ok=True,duplicate=True)
     c.execute(text("""update public.v2_workspace_billing_subscriptions set status='past_due',
      grace_ends_at=now()+interval '3 days',last_invoice_code=:invoice,updated_at=now()
      where paystack_subscription_code=:sub and status in ('active','past_due')"""),
      {"sub":sub_code,"invoice":invoice})
   return jsonify(ok=True)
  if event_type=="invoice.update":
   # invoice.update is a lifecycle notification, not independent proof of a
   # captured payment. Only charge.success can restore or extend paid access.
   sub=data.get("subscription") or {}
   sub_code=str(data.get("subscription_code") or (sub.get("subscription_code") if isinstance(sub,dict) else "") or "")[:100]
   invoice=str(data.get("invoice_code") or data.get("id") or "")[:120]
   invoice_status=str(data.get("status") or "").lower()
   if sub_code and invoice and invoice_status in ("success","paid"):
    with engine().begin() as c:
     c.execute(text("""update public.v2_workspace_billing_subscriptions
      set last_invoice_code=:invoice,updated_at=now()
      where paystack_subscription_code=:sub"""),{"sub":sub_code,"invoice":invoice})
    return jsonify(ok=True,recorded=True)
   return jsonify(ok=True,ignored=True)
  if event_type=="subscription.not_renew":
   sub=data.get("subscription") or {};sub_code=str(data.get("subscription_code") or sub.get("subscription_code") or "")[:100]
   if sub_code:
    with engine().begin() as c:
     c.execute(text("""update public.v2_workspace_billing_subscriptions set cancel_at_period_end=true,
      status='non_renewing',updated_at=now() where paystack_subscription_code=:sub"""),{"sub":sub_code})
   return jsonify(ok=True)
  if event_type=="subscription.disable":
   sub=data.get("subscription") or {};sub_code=str(data.get("subscription_code") or sub.get("subscription_code") or "")[:100]
   if sub_code:
    with engine().begin() as c:
     row=c.execute(text("""update public.v2_workspace_billing_subscriptions set status='cancelled',
      grace_ends_at=null,updated_at=now() where paystack_subscription_code=:sub returning workspace_id::text"""),
      {"sub":sub_code}).first()
     if row:c.execute(text("update public.v2_workspaces set plan_key='starter',updated_at=now() where id=cast(:w as uuid)"),{"w":row[0]})
   return jsonify(ok=True)
  if event_type!="charge.success":return jsonify(ok=True,ignored=True)
  ref=str(data.get("reference") or "")
  if not ref or data.get("currency")!="KES" or data.get("status")!="success":return jsonify(ok=False),400
  with engine().begin() as c:
   p=c.execute(text("""select t.id::text,t.order_id::text,t.amount_kes,t.status payment_status,o.workspace_id,o.product_id,o.order_number,pr.name product_name,pr.delivery_mode,pr.billing_model,u.email customer_email
   from public.v2_payment_transactions t join public.v2_service_orders o on o.id=t.order_id join public.v2_products pr on pr.id=o.product_id
   left join auth.users u on u.id=o.customer_user_id
   where t.provider_reference=:r for update of t"""),{"r":ref}).mappings().first()
   if not p:return jsonify(ok=True,ignored=True)
   if p["payment_status"]=="success":return jsonify(ok=True,duplicate=True)
   if int(data.get("amount") or 0)!=minor(p["amount_kes"]):return jsonify(ok=False,error="amount_mismatch"),400
   c.execute(text("""insert into public.v2_webhook_events(provider,event_id,event_type,payload,signature_verified,processed_at)
    values('paystack',:id,'charge.success',cast(:p as jsonb),true,now()) on conflict(provider,event_id) do nothing"""),
    {"id":ref+":charge.success","p":json.dumps(event)})
   c.execute(text("update public.v2_payment_transactions set status='success',verified_at=now(),updated_at=now() where id=cast(:id as uuid) and status<>'success'"),{"id":p["id"]})
   c.execute(text("update public.v2_service_orders set status='paid',updated_at=now() where id=cast(:id as uuid) and status in ('awaiting_payment','paid')"),{"id":p["order_id"]})
   from vanman_v2.notifications import enqueue_notice
   enqueue_notice(c,p["workspace_id"],"payment-confirmed:"+ref,p["customer_email"],
    "Payment confirmed for Vanman order "+p["order_number"],
    "Payment confirmed",
    "Your payment for "+p["product_name"]+" (order "+p["order_number"]+") has been confirmed. Sign in to your Vanman workspace to view the latest order status.")
   if p["delivery_mode"] in ("automatic","assisted","manual"):
    status="queued" if p["delivery_mode"]=="automatic" else "manual_review"
    c.execute(text("insert into public.v2_delivery_jobs(order_id,status) values(cast(:o as uuid),:s) on conflict(order_id) do nothing"),{"o":p["order_id"],"s":status})
    if status=="queued":c.execute(text("update public.v2_service_orders set status='queued' where id=cast(:o as uuid)"),{"o":p["order_id"]})
   elif p["delivery_mode"]=="workspace" and p["billing_model"] in ("monthly","annual","one_time"):
    # Product billing_model uses the catalogue's actual values: monthly/annual/one_time.
    # Grant or extend access only after this signed, amount-matched Paystack success.
    cycle={"monthly":"monthly","annual":"annual","one_time":"lifetime"}[p["billing_model"]]
    period_months={"monthly":1,"annual":12}.get(cycle,0)
    existing=c.execute(text("""update public.v2_subscriptions
     set status='active',billing_cycle=:cycle,starts_at=coalesce(starts_at,now()),
      ends_at=case when billing_cycle='lifetime' or :cycle='lifetime' then null
       else greatest(coalesce(ends_at,now()),now()) + (:months * interval '1 month') end,
      updated_at=now()
     where workspace_id=cast(:w as uuid) and product_id=cast(:p as uuid)
       and status in ('active','past_due')
     returning id"""),{"w":p["workspace_id"],"p":p["product_id"],"cycle":cycle,"months":period_months}).first()
    if not existing:
     c.execute(text("""insert into public.v2_subscriptions
      (workspace_id,product_id,status,billing_cycle,starts_at,ends_at)
      select workspace_id,product_id,'active',:cycle,now(),
       case when :cycle='lifetime' then null else now()+(:months * interval '1 month') end
      from public.v2_service_orders where id=cast(:o as uuid)"""),
      {"o":p["order_id"],"cycle":cycle,"months":period_months})
  return jsonify(ok=True)
 except Exception:app.logger.exception("Paystack webhook failed");return jsonify(ok=False),500


def validate_crm_next_step(form):
 title=(form.get("next_step_title") or "").strip()
 due_at=(form.get("next_step_due_at") or "").strip()
 note=(form.get("next_step_note") or "").strip()
 if len(title)<2 or len(title)>180:
  raise ValueError("Enter a next-step title between 2 and 180 characters.")
 if not due_at or len(due_at)>40:
  raise ValueError("Choose a due date and time for the next step.")
 if len(note)>1000:
  raise ValueError("Keep next-step notes under 1,000 characters.")
 return {"title":title,"due_at":due_at,"note":note}


def crm_email_exists(conn, workspace_id, email, exclude_id=None):
 """Check for a duplicate email inside one workspace, excluding the edited contact."""
 email = str(email or "").strip().lower()
 if not email:
  return False
 lock_key = "vanman-crm-email:" + str(workspace_id) + ":" + email
 conn.execute(text("select pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
              {"lock_key": lock_key})
 return bool(conn.execute(text("""
  select 1 from public.v2_crm_contacts
   where workspace_id=cast(:w as uuid) and lower(email)=:email
     and (cast(:exclude_id as uuid) is null or id<>cast(:exclude_id as uuid))
   limit 1
 """), {"w":workspace_id,"email":email,"exclude_id":exclude_id}).first())


CRM_CONTACT_STATUSES = ("lead", "qualified", "customer", "inactive")


def validate_crm_contact(form):
 name=(form.get("name") or "").strip()
 email=(form.get("email") or "").strip().lower()
 phone=(form.get("phone") or "").strip()
 company=(form.get("company") or "").strip()
 status=(form.get("status") or "lead").strip().lower()
 notes=(form.get("notes") or "").strip()
 if len(name)<2 or len(name)>180:
  raise ValueError("Enter a contact name between 2 and 180 characters.")
 if email and (len(email)>180 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email)):
  raise ValueError("Enter a valid email address.")
 if len(phone)>50 or len(company)>180 or len(notes)>3000:
  raise ValueError("Check the phone, company and notes lengths.")
 if status not in CRM_CONTACT_STATUSES:
  raise ValueError("Choose a valid customer status.")
 return {"name":name,"email":email,"phone":phone,"company":company,"status":status,"notes":notes}


@app.route("/app/crm",methods=["GET","POST"])
@require_login
def crm():
 u=current_user();w=workspace(u)
 if request.method=="POST":
  if not workspace_can_write(w):abort(403)
  try:data=validate_crm_contact(request.form)
  except ValueError as exc:
   flash(str(exc),"error")
  else:
   with user_db(u) as c:
    if data["email"] and crm_email_exists(c, w["id"], data["email"]):
     flash("A contact with that email already exists in this workspace.","error")
     return redirect(url_for("crm"))
    contact_id=c.execute(text("""insert into public.v2_crm_contacts
     (workspace_id,owner_id,name,email,phone,company,status,notes)
     values(cast(:w as uuid),cast(:u as uuid),:name,:email,:phone,:company,:status,:notes)
     returning id::text"""), {"w":w["id"],"u":u["id"],**data}).scalar_one()
    c.execute(text("""insert into public.v2_audit_events
     (workspace_id,actor_id,action,entity_type,entity_id,metadata)
     values(cast(:w as uuid),cast(:u as uuid),'crm.contact.created','crm_contact',:id,'{}'::jsonb)"""),
     {"w":w["id"],"u":u["id"],"id":contact_id})
   flash("Contact saved to your workspace.","success")
  return redirect(url_for("crm"))
 query=(request.args.get("q") or "").strip()[:100]
 selected=(request.args.get("status") or "all").strip().lower()
 if selected not in ("all",)+CRM_CONTACT_STATUSES:selected="all"
 with user_db(u) as c:
  rows=[dict(x) for x in c.execute(text("""select id::text,owner_id::text,name,email,phone,company,status,notes,created_at
   from public.v2_crm_contacts where workspace_id=cast(:w as uuid)
    and (:status='all' or status=:status)
    and (:q='' or name ilike :pattern or company ilike :pattern or email ilike :pattern or phone ilike :pattern)
   order by created_at desc limit 250"""),
   {"w":w["id"],"status":selected,"q":query,"pattern":"%"+query+"%"}).mappings()]
  counts={r["status"]:r["total"] for r in c.execute(text("""select status,count(*)::int as total
   from public.v2_crm_contacts where workspace_id=cast(:w as uuid) group by status"""),{"w":w["id"]}).mappings()}
 return page("CRM","""<div class=heading><div><div class=eyebrow>VANMAN SOFTWARE · CUSTOMER RELATIONSHIPS</div><h1>Customer CRM</h1><p class=muted>Keep customer records, qualify leads and manage your sales pipeline in one workspace.</p><a href="{{ url_for('crm_deals') }}">Open sales pipeline →</a> · <a href="{{ url_for('vanman_sales_copilot.sales_copilot') }}">Open negotiation copilot →</a></div></div>
 <div class=metrics>{% for s in statuses %}<div class=metric><span>{{ s|title }}</span><strong>{{ counts.get(s,0) }}</strong><small>Workspace contacts</small></div>{% endfor %}</div>
 <div class=split><section class=panel><h2>Add a customer or lead</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
 <label class=field>Name<input name=name required minlength=2 maxlength=180></label>
 <label class=field>Company<input name=company maxlength=180></label>
 <label class=field>Email<input name=email type=email maxlength=180></label>
 <label class=field>Phone<input name=phone maxlength=50></label>
 <label class=field>Relationship stage<select name=status>{% for s in statuses %}<option value="{{ s }}">{{ s|title }}</option>{% endfor %}</select></label>
 <label class=field>Notes<textarea name=notes rows=3 maxlength=3000></textarea></label>
 <button class=button>Save contact</button></form></section>
 <section class=panel><h2>Find contacts</h2><form method=get><label class=field>Search name, company, email or phone<input name=q value="{{ query }}" maxlength=100></label>
 <label class=field>Relationship stage<select name=status>{% for s in ['all']+statuses %}<option value="{{ s }}" {% if selected==s %}selected{% endif %}>{{ s|title }}</option>{% endfor %}</select></label>
 <button class=button>Apply filters</button> <a class="button secondary" href="{{ url_for('crm') }}">Clear</a></form>
 <p class=muted>{{ rows|length }} matching contacts shown (maximum 250).</p></section></div>
 <section class=panel><h2>Contacts</h2>{% for r in rows %}<div class=row><div><strong>{{ r.name }}</strong><small>{{ r.company or 'No company' }}{% if r.email %} · {{ r.email }}{% endif %}{% if r.phone %} · {{ r.phone }}{% endif %}</small>{% if r.notes %}<small>{{ r.notes }}</small>{% endif %}</div><div><span class=status>{{ r.status }}</span><p>{% if r.owner_id==u.id %}<a href="{{ url_for('crm_contact_edit',contact_id=r.id) }}">Edit contact →</a>{% else %}<span class=muted>Managed by another workspace member</span>{% endif %}</p></div></div>{% else %}<p class=muted>No contacts match these filters. Add your first contact or clear the filters.</p>{% endfor %}</section>""",
 rows=rows,w=w,u=u,query=query,selected=selected,statuses=list(CRM_CONTACT_STATUSES),counts=counts)


@app.route("/app/crm/contacts/<contact_id>",methods=["GET","POST"])
@require_login
def crm_contact_edit(contact_id):
 try:contact_id=str(UUID(contact_id))
 except (ValueError,TypeError):abort(404)
 u=current_user();w=workspace(u)
 if request.method=="POST":
  if not workspace_can_write(w):abort(403)
  try:data=validate_crm_contact(request.form)
  except ValueError as exc:
   flash(str(exc),"error")
   return redirect(url_for("crm_contact_edit",contact_id=contact_id))
  with user_db(u) as c:
   current=c.execute(text("""select owner_id::text from public.v2_crm_contacts
    where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),
    {"id":contact_id,"w":w["id"]}).mappings().first()
   if not current:abort(404)
   if current["owner_id"]!=u["id"]:abort(403)
   if data["email"] and crm_email_exists(c, w["id"], data["email"], exclude_id=contact_id):
    flash("A contact with that email already exists in this workspace.","error")
    return redirect(url_for("crm_contact_edit",contact_id=contact_id))
   changed=c.execute(text("""update public.v2_crm_contacts set name=:name,email=:email,phone=:phone,
    company=:company,status=:status,notes=:notes,updated_at=now()
    where id=cast(:id as uuid) and workspace_id=cast(:w as uuid) returning id"""),
    {"id":contact_id,"w":w["id"],**data}).first()
   if changed:
    c.execute(text("""insert into public.v2_audit_events
     (workspace_id,actor_id,action,entity_type,entity_id,metadata)
     values(cast(:w as uuid),cast(:u as uuid),'crm.contact.updated','crm_contact',:id,'{}'::jsonb)"""),
     {"w":w["id"],"u":u["id"],"id":contact_id})
  if not changed:abort(404)
  flash("Contact updated.","success")
  return redirect(url_for("crm"))
 with user_db(u) as c:
  contact=c.execute(text("""select id::text,owner_id::text,name,email,phone,company,status,notes
   from public.v2_crm_contacts where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"""),
   {"id":contact_id,"w":w["id"]}).mappings().first()
 if not contact:abort(404)
 if contact["owner_id"]!=u["id"]:abort(403)
 with user_db(u) as c:
  tasks=[dict(x) for x in c.execute(text("select id::text,title,description,due_at,priority,status from public.v2_autobiz_tasks where workspace_id=cast(:w as uuid) and contact_id=cast(:id as uuid) order by due_at nulls last,created_at desc limit 50"),{"w":w["id"],"id":contact_id}).mappings()]
  appointments=[dict(x) for x in c.execute(text("select id::text,title,description,starts_at,ends_at,status,reminder_minutes from public.v2_autobiz_appointments where workspace_id=cast(:w as uuid) and contact_id=cast(:id as uuid) order by starts_at desc limit 50"),{"w":w["id"],"id":contact_id}).mappings()]
 timeline=[]
 if os.getenv("SUPABASE_DB_URL","").strip():
  with engine().connect() as audit_conn:
   timeline=[dict(x) for x in audit_conn.execute(text("""select created_at,action,summary from (
     select created_at,action,coalesce(metadata->>'note',metadata->>'title',replace(action,'crm.','')) summary
     from public.v2_audit_events where workspace_id=cast(:w as uuid)
       and entity_type='crm_contact' and entity_id=:id
     union all
     select created_at,'crm.follow_up.created',title from public.v2_autobiz_tasks
       where workspace_id=cast(:w as uuid) and contact_id=cast(:id as uuid)
     union all
     select created_at,'crm.appointment.created',title from public.v2_autobiz_appointments
       where workspace_id=cast(:w as uuid) and contact_id=cast(:id as uuid)
    ) activity order by created_at desc limit 50"""),{"w":w["id"],"id":contact_id}).mappings()]
 return page("Edit contact","""<div class=heading><div><div class=eyebrow>CRM &amp; SALES</div><h1>Edit contact</h1></div><a class="button secondary" href="{{ url_for('crm') }}">Back to CRM</a></div>
 <section class=panel><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}">
 <label class=field>Name<input name=name value="{{ contact.name }}" required minlength=2 maxlength=180></label>
 <label class=field>Company<input name=company value="{{ contact.company }}" maxlength=180></label>
 <label class=field>Email<input name=email type=email value="{{ contact.email }}" maxlength=180></label>
 <label class=field>Phone<input name=phone value="{{ contact.phone }}" maxlength=50></label>
 <label class=field>Relationship stage<select name=status>{% for s in statuses %}<option value="{{ s }}" {% if contact.status==s %}selected{% endif %}>{{ s|title }}</option>{% endfor %}</select></label>
 <label class=field>Notes<textarea name=notes rows=4 maxlength=3000>{{ contact.notes }}</textarea></label>
 <button class=button>Save changes</button></form></section>
  <div class=split><section class=panel><h2>Add follow-up task</h2><form method=post action="{{ url_for('crm_contact_task',contact_id=contact.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Task title<input name=title required minlength=2 maxlength=180></label><label class=field>Due date (Kenya time, optional)<input type=datetime-local name=due_at></label><label class=field>Priority<select name=priority><option value=normal>Normal</option><option value=high>High</option><option value=low>Low</option></select></label><label class=field>Notes<textarea name=description rows=2 maxlength=3000></textarea></label><button class=button>Add task</button></form><h3>Follow-ups</h3>{% for task in tasks %}<div class=row><div><strong>{{ task.title }}</strong><small>{{ task.due_at or 'No due date' }} · {{ task.priority }} · {{ task.status }}</small></div></div>{% else %}<p class=muted>No follow-up tasks yet.</p>{% endfor %}</section>
  <section class=panel><h2>Schedule appointment</h2><form method=post action="{{ url_for('crm_contact_appointment',contact_id=contact.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Appointment title<input name=title required minlength=2 maxlength=180></label><label class=field>Starts (Kenya time)<input type=datetime-local name=starts_at required></label><label class=field>Ends (optional)<input type=datetime-local name=ends_at></label><label class=field>Reminder<select name=reminder_minutes><option value=0>At appointment</option><option value=15>15 minutes</option><option value=30 selected>30 minutes</option><option value=60>1 hour</option><option value=1440>1 day</option></select></label><label class=field>Notes<textarea name=description rows=2 maxlength=3000></textarea></label><button class=button>Save appointment</button></form><h3>Appointments</h3>{% for appt in appointments %}<div class=row><div><strong>{{ appt.title }}</strong><small>{{ appt.starts_at }} · {{ appt.status }}</small></div></div>{% else %}<p class=muted>No appointments yet.</p>{% endfor %}</section></div> <section class=panel><h2>Unified activity timeline</h2>{% for item in timeline %}<div class=row><div><strong>{{ item.summary or item.action|replace('crm.','')|replace('.',' ')|title }}</strong><small>{{ item.action|replace('crm.','')|replace('.',' ')|title }} · {{ item.created_at.strftime('%d %b %Y, %H:%M') }}</small></div></div>{% else %}<p class=muted>No activity recorded yet.</p>{% endfor %}</section>
""",contact=contact,statuses=CRM_CONTACT_STATUSES,tasks=tasks,appointments=appointments,timeline=timeline)


@app.post("/app/crm/contacts/<contact_id>/tasks")
@require_login
def crm_contact_task(contact_id):
 try:contact_id=str(UUID(contact_id))
 except (ValueError,TypeError):abort(404)
 from vanman_v2.autobiz import parse_local_datetime
 u=current_user();w=workspace(u)
 if not workspace_can_write(w):abort(403)
 title=(request.form.get("title") or "").strip()
 description=(request.form.get("description") or "").strip()
 priority=(request.form.get("priority") or "normal").strip().lower()
 try:
  due_at=parse_local_datetime(request.form.get("due_at"))
  if len(title)<2 or len(title)>180 or len(description)>3000 or priority not in ("low","normal","high"):
   raise ValueError("Check the task title, notes and priority.")
 except ValueError as exc:
  flash(str(exc),"error");return redirect(url_for("crm_contact_edit",contact_id=contact_id))
 with user_db(u) as c:
  contact=c.execute(text("select owner_id::text from public.v2_crm_contacts where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":contact_id,"w":w["id"]}).mappings().first()
  if not contact:abort(404)
  if contact["owner_id"]!=u["id"]:abort(403)
  task_id=c.execute(text("""insert into public.v2_autobiz_tasks(workspace_id,contact_id,created_by,title,description,due_at,priority)
   values(cast(:w as uuid),cast(:contact as uuid),cast(:u as uuid),:title,:description,:due,:priority) returning id::text"""),
   {"w":w["id"],"contact":contact_id,"u":u["id"],"title":title,"description":description,"due":due_at,"priority":priority}).scalar_one()
  c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
   values(cast(:w as uuid),cast(:u as uuid),'crm.follow_up.created','autobiz_task',:id,'{}'::jsonb)"""),{"w":w["id"],"u":u["id"],"id":task_id})
 flash("Follow-up task added to this CRM contact.","success")
 return redirect(url_for("crm_contact_edit",contact_id=contact_id))


@app.post("/app/crm/contacts/<contact_id>/appointments")
@require_login
def crm_contact_appointment(contact_id):
 try:contact_id=str(UUID(contact_id))
 except (ValueError,TypeError):abort(404)
 from datetime import datetime,timezone
 from vanman_v2.autobiz import parse_local_datetime
 u=current_user();w=workspace(u)
 if not workspace_can_write(w):abort(403)
 title=(request.form.get("title") or "").strip()
 description=(request.form.get("description") or "").strip()
 try:
  starts_at=parse_local_datetime(request.form.get("starts_at"),required=True)
  ends_at=parse_local_datetime(request.form.get("ends_at"))
  reminder=int(request.form.get("reminder_minutes","30"))
  if len(title)<2 or len(title)>180 or len(description)>3000:raise ValueError("Check the appointment title and notes.")
  if starts_at<=datetime.now(timezone.utc):raise ValueError("Choose an appointment time in the future.")
  if ends_at and ends_at<=starts_at:raise ValueError("The end time must be after the start time.")
  if reminder not in (0,15,30,60,1440):raise ValueError("Choose a valid reminder interval.")
 except (ValueError,TypeError) as exc:
  flash(str(exc),"error");return redirect(url_for("crm_contact_edit",contact_id=contact_id))
 with user_db(u) as c:
  contact=c.execute(text("select owner_id::text from public.v2_crm_contacts where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":contact_id,"w":w["id"]}).mappings().first()
  if not contact:abort(404)
  if contact["owner_id"]!=u["id"]:abort(403)
  appointment_id=c.execute(text("""insert into public.v2_autobiz_appointments(workspace_id,contact_id,created_by,title,description,starts_at,ends_at,reminder_minutes)
   values(cast(:w as uuid),cast(:contact as uuid),cast(:u as uuid),:title,:description,:starts,:ends,:reminder) returning id::text"""),
   {"w":w["id"],"contact":contact_id,"u":u["id"],"title":title,"description":description,"starts":starts_at,"ends":ends_at,"reminder":reminder}).scalar_one()
  c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
   values(cast(:w as uuid),cast(:u as uuid),'crm.appointment.created','appointment',:id,'{}'::jsonb)"""),{"w":w["id"],"u":u["id"],"id":appointment_id})
 flash("Appointment added to this CRM contact.","success")
 return redirect(url_for("crm_contact_edit",contact_id=contact_id))


@app.post("/app/crm/deals/<deal_id>/stage")
@require_login
def crm_deal_stage(deal_id):
 try:deal_id=str(UUID(deal_id))
 except (ValueError,TypeError):abort(404)
 stage=(request.form.get("stage") or "").strip().lower()
 if stage not in ("new","qualified","proposal","won","lost"):
  flash("Choose a valid deal stage.","error")
  return redirect(url_for("crm_deals"))
 u=current_user();w=workspace(u)
 if not workspace_can_write(w):abort(403)
 next_step=None;next_due=None
 if stage not in ("won","lost"):
  try:
   next_step=validate_crm_next_step(request.form)
   from vanman_v2.autobiz import parse_local_datetime
   from datetime import datetime,timezone
   next_due=parse_local_datetime(next_step["due_at"],required=True)
   if next_due<=datetime.now(timezone.utc):raise ValueError("Choose a future date and time for the next step.")
  except ValueError as exc:
   flash(str(exc),"error")
   return redirect(url_for("crm_deal_detail",deal_id=deal_id))
 with user_db(u) as c:
  changed=c.execute(text("""update public.v2_crm_deals set stage=:stage,updated_at=now()
   where id=cast(:id as uuid) and workspace_id=cast(:w as uuid) returning id"""),
   {"stage":stage,"id":deal_id,"w":w["id"]}).first()
  if changed:
   c.execute(text("""insert into public.v2_audit_events
    (workspace_id,actor_id,action,entity_type,entity_id,metadata)
    values(cast(:w as uuid),cast(:u as uuid),'crm.deal.stage_updated','crm_deal',:id,cast(:meta as jsonb))"""),
    {"w":w["id"],"u":u["id"],"id":deal_id,"meta":json.dumps({"stage":stage})})
   if next_step:
    c.execute(text("""insert into public.v2_audit_events
     (workspace_id,actor_id,action,entity_type,entity_id,metadata)
     values(cast(:w as uuid),cast(:u as uuid),'crm.deal.next_step_updated','crm_deal',:id,cast(:m as jsonb))"""),
     {"w":w["id"],"u":u["id"],"id":deal_id,"m":json.dumps({"title":next_step["title"],"due_at":next_due.isoformat(),"note":next_step["note"]})})
 if not changed:abort(404)
 flash("Deal stage updated"+(" with a new dated next step." if next_step else "."),"success")
 return redirect(url_for("crm_deals"))


@app.route("/app/desk",methods=["GET","POST"])
@require_login
def desk():
 u=current_user();w=workspace(u)
 if request.method=="POST":
  s=request.form.get("subject","").strip();d=request.form.get("description","").strip()
  if len(s)<4 or len(d)<5:flash("Add a subject and description.","error")
  else:
   with user_db(u) as c:c.execute(text("""insert into public.v2_desk_tickets(workspace_id,created_by,ticket_number,subject,description)
    values(cast(:w as uuid),cast(:u as uuid),:n,:s,:d)"""),{"w":w["id"],"u":u["id"],"n":"VD-"+secrets.token_hex(4).upper(),"s":s[:180],"d":d[:5000]})
   flash("Support ticket created.","success")
  return redirect(url_for("desk"))
 with user_db(u) as c:rows=[dict(x) for x in c.execute(text("select id::text,ticket_number,subject,status,priority,created_at from public.v2_desk_tickets where workspace_id=cast(:w as uuid) order by created_at desc limit 150"),{"w":w["id"]}).mappings()]
 return page("Desk & Cloud","""<div class=heading><div><div class=eyebrow>VANMAN DESK & CLOUD</div><h1>Service desk</h1></div></div><div class=split><section class=panel><h2>Create ticket</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Subject<input name=subject required minlength=4></label><label class=field>Description<textarea name=description required rows=5></textarea></label><button class=button>Create ticket</button></form></section><section class=panel><h2>Tickets</h2>{% for r in rows %}<div class=row><div><strong>{{ r.ticket_number }} · {{ r.subject }}</strong><small>{{ r.created_at.strftime('%d %b %Y') }}</small></div><span class=status>{{ r.status }}</span></div><form method=post action="{{ url_for('desk_reply',ticket_id=r.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Reply<textarea name=body rows=2 required placeholder="Add an update"></textarea></label><button class="button small">Send reply</button></form>{% else %}<p class=muted>No tickets yet.</p>{% endfor %}</section></div>""",rows=rows)

@app.get("/app/analytics")
@require_login
def analytics():
 u=current_user();w=workspace(u)
 with user_db(u) as c:
  stats={k:c.execute(text(q),{"w":w["id"]}).scalar_one() for k,q in {
   "orders":"select count(*) from public.v2_service_orders where workspace_id=cast(:w as uuid)",
   "paid_orders":"select count(*) from public.v2_service_orders where workspace_id=cast(:w as uuid) and status in ('paid','queued','processing','delivered')",
   "revenue_kes":"select coalesce(sum(amount_kes),0) from public.v2_service_orders where workspace_id=cast(:w as uuid) and status in ('paid','queued','processing','delivered')",
   "contacts":"select count(*) from public.v2_crm_contacts where workspace_id=cast(:w as uuid)",
   "deals":"select count(*) from public.v2_crm_deals where workspace_id=cast(:w as uuid)",
   "open_tickets":"select count(*) from public.v2_desk_tickets where workspace_id=cast(:w as uuid) and status not in ('resolved','closed')",
   "suite_records":"select count(*) from public.v2_suite_records where workspace_id=cast(:w as uuid)"}.items()}
  stats["conversion_rate"]=round(stats["paid_orders"]/stats["orders"]*100,1) if stats["orders"] else 0
  stats["average_order_value"]=round(float(stats["revenue_kes"])/stats["paid_orders"],2) if stats["paid_orders"] else 0
  product_rows=[dict(x) for x in c.execute(text("""select p.name,count(o.id)::int orders,
    coalesce(sum(o.amount_kes) filter(where o.status in ('paid','queued','processing','delivered')),0)::numeric revenue
    from public.v2_products p left join public.v2_service_orders o on o.product_id=p.id and o.workspace_id=cast(:w as uuid)
    where p.slug in ('crm','workflowgenius-ai','commercepilot-ai','supportbot-ai','profitpilot-ai')
    group by p.name order by revenue desc,p.name"""),{"w":w["id"]}).mappings()]
  max_revenue=max([float(x["revenue"]) for x in product_rows] or [0]) or 1
  for x in product_rows:x["bar"]=max(2,round(float(x["revenue"])/max_revenue*100))
  trend=[dict(x) for x in c.execute(text("""select to_char(month_start,'Mon YYYY') label,
    coalesce(sum(o.amount_kes),0)::numeric revenue,count(o.id)::int paid_orders
    from generate_series(date_trunc('month',now())-interval '5 months',date_trunc('month',now()),interval '1 month') month_start
    left join public.v2_service_orders o on o.workspace_id=cast(:w as uuid)
      and date_trunc('month',o.created_at)=month_start and o.status in ('paid','queued','processing','delivered')
    group by month_start order by month_start"""),{"w":w["id"]}).mappings()]
  peak=max([float(x["revenue"]) for x in trend] or [0]) or 1
  for x in trend:x["bar"]=max(2,round(float(x["revenue"])/peak*100))
 return page("Analytics","""<style>
 .an-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:13px;margin:20px 0}
 .an-kpi,.an-panel{background:#fff;border:1px solid #e4eaf4;border-radius:16px;padding:19px;box-shadow:0 7px 22px #142a4a08}
 .an-kpi span{font-size:12px;color:#738099}.an-kpi strong{display:block;font-size:24px;margin:8px 0;color:#1b2e50}
 .an-grid{display:grid;grid-template-columns:1.3fr 1fr;gap:15px}.an-panel h2{font-size:17px;margin:0 0 5px}.an-muted{font-size:12px;color:#7a879b;margin:0 0 16px}
 .an-bars{height:190px;display:flex;align-items:end;gap:12px;border-bottom:1px solid #e9eef5}.an-bar-col{height:100%;flex:1;display:flex;flex-direction:column;justify-content:end;align-items:center;gap:7px}.an-bar{width:55%;min-height:3px;background:linear-gradient(180deg,#5a98ff,#315be8);border-radius:6px 6px 0 0}.an-bar-col small{font-size:10px;color:#77849a}
 .an-product{padding:11px 0;border-bottom:1px solid #edf1f6}.an-product-head{display:flex;justify-content:space-between;gap:12px;font-size:12px}.an-track{height:8px;background:#edf1f7;border-radius:8px;margin-top:8px;overflow:hidden}.an-fill{height:100%;background:#4777e8;border-radius:8px}
 @media(max-width:720px){.an-grid{grid-template-columns:1fr}}
 </style><div class=heading><div><div class=eyebrow>VANMAN BUSINESS INTELLIGENCE</div><h1>Analytics &amp; performance</h1><p class=muted>Live workspace indicators calculated from your own records and confirmed payments.</p></div><span class=role>Workspace: {{ w.name }}</span></div>
 <div class=an-kpis>
 <article class=an-kpi><span>Verified revenue</span><strong>KSh {{ '{:,.2f}'.format(stats.revenue_kes) }}</strong></article>
 <article class=an-kpi><span>Paid orders</span><strong>{{ stats.paid_orders }} / {{ stats.orders }}</strong></article>
 <article class=an-kpi><span>Conversion rate</span><strong>{{ stats.conversion_rate }}%</strong></article>
 <article class=an-kpi><span>Average order value</span><strong>KSh {{ '{:,.2f}'.format(stats.average_order_value) }}</strong></article>
 <article class=an-kpi><span>CRM contacts</span><strong>{{ stats.contacts }}</strong></article>
 <article class=an-kpi><span>Sales pipeline deals</span><strong>{{ stats.deals }}</strong></article>
 <article class=an-kpi><span>Open support tickets</span><strong>{{ stats.open_tickets }}</strong></article>
 <article class=an-kpi><span>Suite records</span><strong>{{ stats.suite_records }}</strong></article>
 </div>
 <div class=an-grid><section class=an-panel><h2>Revenue trend</h2><p class=an-muted>Monthly confirmed revenue · six-month view</p><div class=an-bars>{% for m in trend %}<div class=an-bar-col><div class=an-bar title="KSh {{ '{:,.2f}'.format(m.revenue) }}" style="height:{{ m.bar }}%"></div><small>{{ m.label }}</small></div>{% endfor %}</div></section>
 <section class=an-panel><h2>Product revenue mix</h2><p class=an-muted>Verified order revenue by approved product</p>{% for p in product_rows %}<div class=an-product><div class=an-product-head><strong>{{ p.name }}</strong><span>KSh {{ '{:,.2f}'.format(p.revenue) }}</span></div><div class=an-track><div class=an-fill style="width:{{ p.bar }}%"></div></div><p class=an-muted style='margin:5px 0 0'>{{ p.orders }} orders</p></div>{% endfor %}</section></div>
 <section class='an-panel' style='margin-top:15px'><h2>How these metrics are calculated</h2><p class=an-muted>Verified revenue = sum of orders in paid, queued, processing or delivered states. Conversion rate = paid orders ÷ all orders × 100. Average order value = verified revenue ÷ paid orders. Pending and failed payments are excluded. These are historical indicators, not forecasts.</p></section>
 """,stats=stats,product_rows=product_rows,trend=trend,w=w)

@app.route("/app/developer",methods=["GET","POST"])
@require_login
def developer():
 u=current_user();w=workspace(u);issued=session.pop("v2_api_key",None)
 if request.method=="POST":
  if w.get("role") not in ("owner","admin"):abort(403)
  label=request.form.get("label","").strip()
  if len(label)<2:flash("Enter a key label.","error")
  else:
   raw="vm_live_"+secrets.token_urlsafe(32)
   with engine().begin() as c:c.execute(text("insert into public.v2_api_keys(workspace_id,label,prefix,key_hash) values(cast(:w as uuid),:l,:p,:h)"),
    {"w":w["id"],"l":label[:100],"p":raw[:16],"h":hashlib.sha256(raw.encode()).hexdigest()})
   session["v2_api_key"]=raw;return redirect(url_for("developer"))
 return page("Connect & Developer","""<div class=heading><div><div class=eyebrow>CONNECT & DEVELOPER</div><h1>Developer workspace</h1><a href="{{ url_for('developer_apps') }}">Manage connected apps →</a> · <a href="{{ url_for('vanman_features.api_keys') }}">API keys</a> · <a href="{{ url_for('vanman_features.api_docs') }}">API docs</a></div></div>{% if issued %}<section class='panel warning'><h2>Copy your API key now</h2><p>This is the only time it will be shown.</p><div class=keybox>{{ issued }}</div></section>{% endif %}<section class=panel><h2>Create API key</h2>{% if can_manage %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Key label<input name=label required placeholder='Production app'></label><button class=button>Generate key</button></form>{% else %}<p class=muted>Only workspace owners and admins can create API keys.</p>{% endif %}</section>""",issued=issued,can_manage=w.get("role") in ("owner","admin"))

@app.get("/admin")
@require_admin
def admin():
 email_configured=bool(os.getenv("BREVO_API_KEY","").strip() and os.getenv("BREVO_SENDER_EMAIL","").strip())
 with engine().connect() as c:
  stats={k:c.execute(text(q)).scalar_one() for k,q in {
   "users":"select count(*) from auth.users","workspaces":"select count(*) from public.v2_workspaces",
   "orders":"select count(*) from public.v2_service_orders","orders_awaiting_payment":"select count(*) from public.v2_service_orders where status='awaiting_payment'",
   "paid_payments":"select count(*) from public.v2_payment_transactions where status='success'",
   "pending_payments":"select count(*) from public.v2_payment_transactions where status in ('initiated','pending')",
   "failed_payments":"select count(*) from public.v2_payment_transactions where status='failed'",
   "active_subscribers":"select count(*) from public.v2_workspace_billing_subscriptions where ((status in ('active','non_renewing') and current_period_end>now()) or (status='past_due' and grace_ends_at>now()))",
   "workspace_plan_revenue_kes":"select coalesce(sum(amount_kes),0) from public.v2_workspace_billing_checkouts where paid_at is not null",
   "pending_workspace_payments":"select count(*) from public.v2_workspace_billing_checkouts where status in ('initiated','pending')",
   "open_support_tickets":"select count(*) from public.v2_desk_tickets where lower(status) not in ('resolved','closed')",
   "webhook_attention":"select count(*) from public.v2_webhook_events where signature_verified=false or processed_at is null",
   "queued_deliveries":"select count(*) from public.v2_delivery_jobs where status='queued'",
   "processing_deliveries":"select count(*) from public.v2_delivery_jobs where status='processing'",
   "manual_review_deliveries":"select count(*) from public.v2_delivery_jobs where status='manual_review'",
   "delivered_jobs":"select count(*) from public.v2_delivery_jobs where status='delivered'",
   "queued_emails":"select count(*) from public.v2_email_outbox where status='queued'",
   "sent_emails":"select count(*) from public.v2_email_outbox where status='sent'",
   "failed_emails":"select count(*) from public.v2_email_outbox where status='failed'"}.items()}
  products=[dict(x) for x in c.execute(text("select id::text,name,price_kes,billing_model,delivery_mode from public.v2_products order by display_order")).mappings()]
  orders=[dict(x) for x in c.execute(text("select o.id::text,o.order_number,o.status,o.amount_kes,o.created_at,p.name product from public.v2_service_orders o join public.v2_products p on p.id=o.product_id order by o.created_at desc limit 40")).mappings()]
  email_rows=[dict(x) for x in c.execute(text("select recipient_email,subject,status,attempts,created_at,sent_at,last_error from public.v2_email_outbox order by created_at desc limit 10")).mappings()]
  delivery_rows=[dict(x) for x in c.execute(text("""select j.status,j.attempts,j.error_message,j.updated_at,o.order_number,p.name product
   from public.v2_delivery_jobs j join public.v2_service_orders o on o.id=j.order_id
   join public.v2_products p on p.id=o.product_id order by j.updated_at desc limit 10""")).mappings()]
  plan_distribution=[dict(x) for x in c.execute(text("""select plan_key,count(*)::int subscribers
   from public.v2_workspace_billing_subscriptions
   where ((status in ('active','non_renewing') and current_period_end>now())
      or (status='past_due' and grace_ends_at>now()))
   group by plan_key order by plan_key""")).mappings()]
  customer_growth=[dict(x) for x in c.execute(text("""select to_char(month_start,'Mon YYYY') label,
   count(w.id)::int workspaces from generate_series(date_trunc('month',now())-interval '5 months',
   date_trunc('month',now()),interval '1 month') month_start
   left join public.v2_workspaces w on date_trunc('month',w.created_at)=month_start
   group by month_start order by month_start""")).mappings()]
  recent_activity=[dict(x) for x in c.execute(text("""select action,entity_type,created_at
   from public.v2_audit_events order by created_at desc limit 12""")).mappings()]
  webhook_rows=[dict(x) for x in c.execute(text("""select provider,event_type,signature_verified,processed_at,created_at
   from public.v2_webhook_events order by created_at desc limit 10""")).mappings()]
 system_health={
  "Database connection":True,
  "Paystack secret":bool(os.getenv("PAYSTACK_SECRET_KEY","").strip()),
  "Paystack webhook secret":bool(os.getenv("PAYSTACK_WEBHOOK_SECRET","").strip()),
  "Gemini AI":bool(os.getenv("GEMINI_API_KEY","").strip()),
  "Brevo email":email_configured,
 }
 worker_enabled=os.getenv("VANMAN_INLINE_DELIVERY_WORKER","").strip()=="1"
 return page("Platform admin","""<div class=heading><div><div class=eyebrow>VANMAN PLATFORM CONTROL</div><h1>Administrator console</h1><p class=muted>Private operations overview · signed in as {{ admin_email }}</p></div><a class="button secondary small" href="{{ url_for('vanman_approval_queue') }}">Automation approvals</a><form method=post action="{{ url_for('admin_run_delivery_once') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button small">Process one queued delivery</button></form></div>
<div class=metrics>{% for k,v in stats.items() %}<div class=metric><span>{{ k|replace('_',' ')|title }}</span><strong>{{ v }}</strong></div>{% endfor %}<div class=metric><span>Inline delivery worker</span><strong>{{ 'Enabled' if worker_enabled else 'Disabled' }}</strong><small>Flag only; startup is confirmed in service logs</small></div></div>
<div class=split><section class=panel><h2>Active subscription distribution</h2>{% for p in plan_distribution %}<div class=row><div><strong>{{ p.plan_key|title }}</strong><small>Verified active workspace plans</small></div><span class=status>{{ p.subscribers }}</span></div>{% else %}<p class=muted>No active workspace subscriptions recorded.</p>{% endfor %}</section>
<section class=panel><h2>System and integration health</h2>{% for label,healthy in system_health.items() %}<div class=row><strong>{{ label }}</strong><span class=status>{{ 'Configured' if healthy else 'Needs attention' }}</span></div>{% endfor %}<p class=brief>Configuration checks confirm environment variables and database connectivity, not end-to-end provider delivery.</p></section></div>
<div class=split><section class=panel><h2>Customer workspace growth</h2><p class=muted>New workspaces created per month, based on recorded timestamps.</p>{% for month in customer_growth %}<div class=row><strong>{{ month.label }}</strong><span class=status>{{ month.workspaces }}</span></div>{% else %}<p class=muted>No workspace history available.</p>{% endfor %}</section>
<section class=panel><h2>Recent platform activity</h2>{% for event in recent_activity %}<div class=row><div><strong>{{ event.action|replace('_',' ')|title }}</strong><small>{{ event.entity_type|title }} · {{ event.created_at }}</small></div></div>{% else %}<p class=muted>No audit activity recorded.</p>{% endfor %}</section></div>
<section class=panel><h2>Webhook monitoring</h2><p class=muted>Only event metadata is displayed here; raw webhook payloads are not exposed in the dashboard.</p>{% for event in webhook_rows %}<div class=row><div><strong>{{ event.provider|title }} · {{ event.event_type }}</strong><small>{{ event.created_at }} · {% if event.processed_at %}Processed{% else %}Not processed{% endif %}</small></div><span class=status>{{ 'Signature verified' if event.signature_verified else 'Review required' }}</span></div>{% else %}<p class=muted>No webhook events recorded.</p>{% endfor %}</section>
<section class=panel><h2>Recent service delivery jobs</h2><div style=overflow-x:auto><table class=table><thead><tr><th>Order</th><th>Product</th><th>Status</th><th>Attempts</th><th>Last error</th><th>Updated</th></tr></thead><tbody>{% for job in delivery_rows %}<tr><td>{{ job.order_number }}</td><td>{{ job.product }}</td><td>{{ job.status }}</td><td>{{ job.attempts }}</td><td>{{ job.error_message or '—' }}</td><td>{{ job.updated_at }}</td></tr>{% else %}<tr><td colspan=6>No delivery jobs recorded.</td></tr>{% endfor %}</tbody></table></div><p class=muted>Jobs are created only after verified payment. A configuration flag does not prove a job has been delivered.</p></section>
<section class=panel><div class=heading><div><div class=eyebrow>TRANSACTIONAL EMAIL</div><h2>Brevo email operations</h2></div><span class=role>{{ 'Configured' if email_configured else 'Needs configuration' }}</span></div>
<p class=muted>{% if email_configured %}Brevo API key and sender address are present in the server environment. This does not by itself prove successful delivery.{% else %}Add BREVO_API_KEY and BREVO_SENDER_EMAIL in Render to enable transactional email sending.{% endif %}</p>
<p class=muted><strong>If Brevo reports an unrecognised IP:</strong> In Render, open this service’s <a href="https://dashboard.render.com/web/srv-dc9rn5ek1f9s73ftrtjg">service page</a>, choose <strong>Connect → Outbound</strong>, and review the published outbound IP ranges for Frankfurt. In Brevo, open <a href="https://app.brevo.com/security">Settings → Security → Authorized IPs</a> and authorize only the appropriate address or range. Render outbound ranges may be shared; review their scope before authorizing. Do not disable IP protection or authorize <code>0.0.0.0/0</code>. Run the connection check again after saving. This check never sends an email.</p>
<form method=post action="{{ url_for('admin_brevo_check') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><button class="button secondary" {% if not email_configured %}disabled{% endif %}>Check Brevo API connection</button></form>
<form method=post action="{{ url_for('admin_test_email') }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><p class=muted>A test message will be queued to your administrator email: <strong>{{ admin_email }}</strong>.</p><button class=button {% if not email_configured %}disabled{% endif %}>Queue test email to me</button></form>
<h3>Recent email activity</h3><div style=overflow-x:auto><table class=table><thead><tr><th>Recipient</th><th>Subject</th><th>Status</th><th>Attempts</th><th>Last error</th></tr></thead><tbody>{% for e in email_rows %}<tr><td>{{ e.recipient_email }}</td><td>{{ e.subject }}</td><td>{{ e.status }}</td><td>{{ e.attempts }}</td><td>{{ e.last_error or '—' }}</td></tr>{% else %}<tr><td colspan=5>No email activity yet.</td></tr>{% endfor %}</tbody></table></div></section>
<section class=panel><h2>Product pricing &amp; billing</h2>{% for p in products %}<form class=row method=post action="{{ url_for('set_price',pid=p.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><div><strong>{{ p.name }}</strong><small>{{ p.delivery_mode }}</small></div><input type=number name=price min=0 step=.01 value="{{ p.price_kes or '' }}" placeholder=Price required><select name=billing_model><option value=contact_sales {% if p.billing_model=='contact_sales' %}selected{% endif %}>Quote first</option><option value=one_time {% if p.billing_model=='one_time' %}selected{% endif %}>One-time / lifetime</option><option value=monthly {% if p.billing_model=='monthly' %}selected{% endif %}>Monthly access · manual renewal</option><option value=annual {% if p.billing_model=='annual' %}selected{% endif %}>Annual access · manual renewal</option></select><button class='button small'>Save</button></form>{% endfor %}</section>
<section class=panel><h2>Recent orders · quote requests</h2>{% for o in orders %}<form class=row method=post action="{{ url_for('quote',oid=o.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><div><strong>{{ o.order_number }} · {{ o.product }}</strong><small>{{ o.status }}</small></div><input type=number name=amount min=.01 step=.01 value="{{ o.amount_kes if o.amount_kes else '' }}" placeholder=Quote required><button class='button small'>Set quote</button></form>{% else %}<p class=muted>No orders yet.</p>{% endfor %}</section>""",stats=stats,products=products,orders=orders,email_rows=email_rows,email_configured=email_configured,delivery_rows=delivery_rows,worker_enabled=worker_enabled,admin_email=current_user().get("email",""),plan_distribution=plan_distribution,customer_growth=customer_growth,recent_activity=recent_activity,webhook_rows=webhook_rows,system_health=system_health)


@app.post("/admin/email/check")
@require_admin
def admin_brevo_check():
 try:
  from vanman_v2.notifications import check_connection
  result=check_connection()
  flash(result["message"],"success" if result["ok"] else "error")
 except Exception as exc:
  app.logger.exception("Administrator Brevo connection check failed")
  flash("Brevo connection check failed ("+type(exc).__name__+").","error")
 return redirect(url_for("admin"))


@app.post("/admin/email/test")
@require_admin
def admin_test_email():
 if not (os.getenv("BREVO_API_KEY","").strip() and os.getenv("BREVO_SENDER_EMAIL","").strip()):
  flash("Brevo is not configured yet. Add the API key and verified sender in Render.","error")
  return redirect(url_for("admin"))
 try:
  u=current_user();w=workspace(u)
  from vanman_v2.notifications import enqueue_notice
  with engine().begin() as c:
   queued=enqueue_notice(c,w["id"],"admin-test:"+str(uuid4()),u.get("email"),
    "Vanman Brevo test email","Vanman email test",
    "This is a test message from the Vanman administrator console. If you received it, transactional email delivery is working.")
  if queued:
   flash("Test email queued to your administrator inbox. Check the email activity below and your inbox; delivery is not confirmed until its status changes to sent.","success")
  else:
   flash("Your administrator account has no valid email address, so no test email was queued.","error")
 except Exception:
  app.logger.exception("Administrator Brevo test email could not be queued")
  flash("The test email could not be queued. Check the database and email outbox configuration.","error")
 return redirect(url_for("admin"))


@app.post("/admin/deliveries/run-once")
@require_admin
def admin_run_delivery_once():
 try:
  from vanman_v2.worker import get_engine,run_once
  worker_engine=get_engine()
  try:processed=run_once(worker_engine)
  finally:worker_engine.dispose()
  flash("A queued delivery was attempted. Check its order status for delivered or manual review." if processed else "No eligible queued deliveries were found.","success")
 except Exception:
  app.logger.exception("On-demand delivery processing failed")
  flash("Delivery processing could not run. Check the database and Vanman Intelligence configuration; no delivery success was reported.","error")
 return redirect(url_for("admin"))


@app.post("/admin/products/<pid>/price")
@require_admin
def set_price(pid):
 try:a=Decimal(request.form.get("price",""));assert a.is_finite() and a>=0
 except Exception:flash("Enter a valid price.","error");return redirect(url_for("admin"))
 model=request.form.get("billing_model","contact_sales")
 if model not in ("contact_sales","one_time","monthly","annual"):model="contact_sales"
 if a==0:model="contact_sales"
 with engine().begin() as c:r=c.execute(text("update public.v2_products set price_kes=:a,billing_model=:m,updated_at=now() where id=cast(:id as uuid)"),{"a":a,"m":model,"id":pid})
 if r.rowcount!=1:abort(404)
 flash("Price updated.","success");return redirect(url_for("admin"))

@app.post("/admin/orders/<oid>/quote")
@require_admin
def quote(oid):
 from vanman_v2.quote_policy import parse_quote
 try:a=parse_quote(request.form.get("amount",""))
 except ValueError:
  flash("Enter a valid quote greater than zero.","error")
  return redirect(url_for("admin"))
 u=current_user()
 # Lock the order and record every quote change in the same transaction.
 # This prevents edits to paid/cancelled orders and preserves a financial audit trail.
 with engine().begin() as c:
  order=c.execute(text("""select id::text,amount_kes,status from public.v2_service_orders
   where id=cast(:id as uuid) for update"""),{"id":oid}).mappings().first()
  if not order:abort(404)
  if order["status"]!="awaiting_payment": 
   flash("Only orders awaiting payment can be quoted.","error")
   return redirect(url_for("admin"))
  c.execute(text("""insert into public.v2_order_quote_history
   (order_id,previous_amount_kes,quoted_amount_kes,quoted_by)
   values(cast(:id as uuid),:previous,:amount,cast(:admin as uuid))"""),
   {"id":oid,"previous":order["amount_kes"],"amount":a,"admin":u["id"]})
  c.execute(text("""update public.v2_service_orders set amount_kes=:a,updated_at=now()
   where id=cast(:id as uuid) and status='awaiting_payment'"""),{"a":a,"id":oid})
 flash("Quote saved and recorded in the order history. Customer can now pay.","success")
 return redirect(url_for("admin"))


@app.get("/products")
def public_products():
 return redirect(url_for("home"))

@app.get("/products/<slug>")
def public_product_detail(slug):
 if slug not in PUBLIC_PRODUCTS: abort(404)
 return redirect(url_for("home"))

@app.get("/robots.txt")
def robots_txt():
 body = "User-agent: *\\nAllow: /\\nDisallow: /app\\nDisallow: /admin\\nDisallow: /login\\nDisallow: /signup\\nDisallow: /payments\\nDisallow: /webhooks\\nDisallow: /products\\nSitemap: " + url_for("sitemap_xml", _external=True) + "\\n"
 return app.response_class(body, mimetype="text/plain")


@app.get("/sitemap.xml")
def sitemap_xml():
 urls = [
  url_for("home", _external=True),
  url_for("vanman_features.public_plan_comparison", _external=True),
 ]
 from xml.sax.saxutils import escape
 entries = "".join("<url><loc>" + escape(url) + "</loc></url>" for url in urls)
 xml = '<?xml version="1.0" encoding="UTF-8"?>' + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + "</urlset>"
 return app.response_class(xml, mimetype="application/xml")


@app.route("/app/crm/deals",methods=["GET","POST"])
@require_login
def crm_deals():
 u=current_user();w=workspace(u)
 if request.method=="POST":
  if not workspace_can_write(w):abort(403)
  title=request.form.get("title","").strip();stage=request.form.get("stage","new")
  try:value=Decimal(request.form.get("value_kes","0"))
  except Exception:value=Decimal("-1")
  contact=(request.form.get("contact_id") or "").strip() or None
  try:
   next_step=validate_crm_next_step(request.form)
   from vanman_v2.autobiz import parse_local_datetime
   from datetime import datetime,timezone
   next_due=parse_local_datetime(next_step["due_at"],required=True)
   if next_due<=datetime.now(timezone.utc):raise ValueError("Choose a future date and time for the next step.")
  except ValueError as exc:
   flash(str(exc),"error");next_step=None
  if (not next_step or len(title)<2 or len(title)>180 or not value.is_finite()
      or value<0 or stage not in ("new","qualified","proposal")):
   if next_step is not None:flash("Check the deal title, value and open stage.","error")
  else:
   with user_db(u) as conn:
    if contact:
     try:contact=str(UUID(contact))
     except (ValueError,TypeError):abort(400)
     valid=conn.execute(text("select 1 from public.v2_crm_contacts where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":contact,"w":w["id"]}).first()
     if not valid:abort(400)
    deal_id=conn.execute(text("""insert into public.v2_crm_deals(workspace_id,contact_id,title,value_kes,stage)
      values(cast(:w as uuid),cast(:contact as uuid),:title,:value,:stage) returning id::text"""),
      {"w":w["id"],"contact":contact,"title":title,"value":value,"stage":stage}).scalar_one()
    conn.execute(text("""insert into public.v2_audit_events
      (workspace_id,actor_id,action,entity_type,entity_id,metadata)
      values(cast(:w as uuid),cast(:u as uuid),'crm.deal.created','crm_deal',:id,'{}'::jsonb)"""),
      {"w":w["id"],"u":u["id"],"id":deal_id})
    conn.execute(text("""insert into public.v2_audit_events
      (workspace_id,actor_id,action,entity_type,entity_id,metadata)
      values(cast(:w as uuid),cast(:u as uuid),'crm.deal.next_step_updated','crm_deal',:id,cast(:m as jsonb))"""),
      {"w":w["id"],"u":u["id"],"id":deal_id,"m":json.dumps({"title":next_step["title"],"due_at":next_due.isoformat(),"note":next_step["note"]})})
   flash("Deal and dated next step added to your pipeline.","success")
  return redirect(url_for("crm_deals"))
 with user_db(u) as conn:
  contacts=[dict(x) for x in conn.execute(text("select id::text,name from public.v2_crm_contacts where workspace_id=cast(:w as uuid) order by name"),{"w":w["id"]}).mappings()]
  deals=[dict(x) for x in conn.execute(text("""select d.id::text,d.title,d.value_kes,d.stage,d.created_at,d.updated_at,
    (d.stage not in ('won','lost') and d.updated_at<now()-interval '7 days') as stale,
    c.name contact_name
   from public.v2_crm_deals d left join public.v2_crm_contacts c
    on c.id=d.contact_id and c.workspace_id=d.workspace_id
   where d.workspace_id=cast(:w as uuid) order by d.created_at desc limit 250"""),{"w":w["id"]}).mappings()]
 return page("CRM Pipeline","""<div class=heading><div><div class=eyebrow>CRM &amp; SALES</div><h1>Sales pipeline</h1><p class=muted>Track opportunities, deal values and progress from new lead to won or lost.</p><a href="{{ url_for('crm') }}">← Back to contacts</a></div></div><div class=split><section class=panel><h2>Add a deal</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Deal name<input name=title required minlength=2 maxlength=180></label><label class=field>Contact<select name=contact_id><option value="">No contact linked</option>{% for c in contacts %}<option value="{{ c.id }}">{{ c.name }}</option>{% endfor %}</select></label><label class=field>Value (KSh)<input type=number min=0 step=.01 name=value_kes value=0></label><label class=field>Stage<select name=stage>{% for s in ['new','qualified','proposal'] %}<option value="{{ s }}">{{ s|title }}</option>{% endfor %}</select></label><h3>Required next step</h3><label class=field>Next action<input name=next_step_title required minlength=2 maxlength=180 placeholder="e.g. Book discovery call"></label><label class=field>Due date and time (Kenya local time)<input type=datetime-local name=next_step_due_at required></label><label class=field>Internal notes<textarea name=next_step_note maxlength=1000 rows=2></textarea></label><button class=button>Add deal and next step</button></form></section><section class=panel><h2>Pipeline · {{ deals|length }}</h2>{% for d in deals %}<div class=row><div><strong><a href="{{ url_for('crm_deal_detail',deal_id=d.id) }}">{{ d.title }}</a></strong><small>{{ d.contact_name or 'No contact' }} · KSh {{ '{:,.2f}'.format(d.value_kes) }}{% if d.stale %} · <span style="color:#f0b56b">Needs attention · no update in 7+ days</span>{% endif %}</small></div><div><span class=status>{{ d.stage }}</span><form method=post action="{{ url_for('crm_deal_stage',deal_id=d.id) }}"><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Update stage<select name=stage>{% for s in ['new','qualified','proposal','won','lost'] %}<option value="{{ s }}" {% if d.stage==s %}selected{% endif %}>{{ s|title }}</option>{% endfor %}</select></label><label class=field>Next action (required for open stages)<input name=next_step_title minlength=2 maxlength=180></label><label class=field>Next action due (required for open stages)<input type=datetime-local name=next_step_due_at></label><label class=field>Internal note<textarea name=next_step_note maxlength=1000 rows=2></textarea></label><button class='button small secondary'>Save stage and next step</button></form></div></div>{% else %}<p class=muted>No deals yet.</p>{% endfor %}</section></div>""",contacts=contacts,deals=deals)


@app.route("/app/crm/deals/<deal_id>",methods=["GET","POST"])
@require_login
def crm_deal_detail(deal_id):
 try:deal_id=str(UUID(deal_id))
 except (ValueError,TypeError):abort(404)
 u=current_user();w=workspace(u)
 if request.method=="POST":
  if not workspace_can_write(w):abort(403)
  action=(request.form.get("action") or "").strip()
  if action=="note":
   note=(request.form.get("note") or "").strip()
   if len(note)<2 or len(note)>2000:
    flash("Enter a note between 2 and 2,000 characters.","error")
   else:
    with user_db(u) as c:
     exists=c.execute(text("select 1 from public.v2_crm_deals where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":deal_id,"w":w["id"]}).first()
     if not exists:abort(404)
     c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
      values(cast(:w as uuid),cast(:u as uuid),'crm.deal.note_added','crm_deal',:id,cast(:m as jsonb))"""),
      {"w":w["id"],"u":u["id"],"id":deal_id,"m":json.dumps({"note":note})})
    flash("Deal note added to the activity timeline.","success")
  elif action=="next_step":
   try:
    data=validate_crm_next_step(request.form)
    from vanman_v2.autobiz import parse_local_datetime
    from datetime import datetime,timezone
    due=parse_local_datetime(data["due_at"],required=True)
    if due<=datetime.now(timezone.utc):raise ValueError("Choose a future date and time for the next step.")
   except ValueError as exc:
    flash(str(exc),"error")
   else:
    with user_db(u) as c:
     exists=c.execute(text("select 1 from public.v2_crm_deals where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":deal_id,"w":w["id"]}).first()
     if not exists:abort(404)
     c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
      values(cast(:w as uuid),cast(:u as uuid),'crm.deal.next_step_updated','crm_deal',:id,cast(:m as jsonb))"""),
      {"w":w["id"],"u":u["id"],"id":deal_id,"m":json.dumps({"title":data["title"],"due_at":due.isoformat(),"note":data["note"]})})
     c.execute(text("update public.v2_crm_deals set updated_at=now() where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":deal_id,"w":w["id"]})
    flash("Next step saved. This deal is now back on the active follow-up list.","success")
  elif action=="create_room":
   summary=(request.form.get("room_summary") or "").strip()
   try:days=int(request.form.get("room_expires_days","7"))
   except Exception:days=0
   if len(summary)<10 or len(summary)>3000 or days not in (1,7,14,30):
    flash("Add a client-safe summary (10–3,000 characters) and choose a valid expiry.","error")
   else:
    token=secrets.token_urlsafe(32);token_hash=hashlib.sha256(token.encode()).hexdigest()
    with user_db(u) as c:
     deal=c.execute(text("""select id from public.v2_crm_deals where id=cast(:id as uuid)
      and workspace_id=cast(:w as uuid)"""),{"id":deal_id,"w":w["id"]}).first()
     if not deal:abort(404)
     c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
      values(cast(:w as uuid),cast(:u as uuid),'crm.deal.room_created','crm_deal',:id,cast(:m as jsonb))"""),
      {"w":w["id"],"u":u["id"],"id":deal_id,"m":json.dumps({"token_hash":token_hash,"summary":summary,"expires_at":( __import__("datetime").datetime.now(__import__("datetime").timezone.utc)+__import__("datetime").timedelta(days=days)).isoformat()})})
    share_url=request.url_root.rstrip("/")+"/deal-room/"+token
    return page("Client deal room created","""<section class=panel><div class=eyebrow>SECURE CLIENT DEAL ROOM</div><h1>Share link created</h1><p class=muted>This is a read-only link. It expires automatically and can be revoked from the deal page. Anyone with the link can view the client-safe summary, so share it only with the intended recipient.</p><label class=field>One-time share link<input readonly value="{{ share_url }}"></label><p><a class=button href="{{ share_url }}">Preview client room</a> <a class="button secondary" href="{{ url_for('crm_deal_detail',deal_id=deal_id) }}">Return to deal</a></p></section>""",share_url=share_url,deal_id=deal_id)
  elif action=="revoke_rooms":
   with user_db(u) as c:
    exists=c.execute(text("select 1 from public.v2_crm_deals where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":deal_id,"w":w["id"]}).first()
    if not exists:abort(404)
    c.execute(text("""insert into public.v2_audit_events(workspace_id,actor_id,action,entity_type,entity_id,metadata)
     values(cast(:w as uuid),cast(:u as uuid),'crm.deal.room_revoked','crm_deal',:id,'{}'::jsonb)"""),{"w":w["id"],"u":u["id"],"id":deal_id})
   flash("All previously issued client room links for this deal have been revoked.","success")
  else:abort(400)
  return redirect(url_for("crm_deal_detail",deal_id=deal_id))
 with user_db(u) as c:
  deal=c.execute(text("""select d.id::text,d.title,d.value_kes,d.stage,d.expected_close_date,d.created_at,d.updated_at,
    c.name contact_name,c.company contact_company
   from public.v2_crm_deals d left join public.v2_crm_contacts c
    on c.id=d.contact_id and c.workspace_id=d.workspace_id
   where d.id=cast(:id as uuid) and d.workspace_id=cast(:w as uuid)"""),{"id":deal_id,"w":w["id"]}).mappings().first()
 if not deal:abort(404)
 with engine().connect() as c:
  events=[dict(x) for x in c.execute(text("""select action,metadata,created_at from public.v2_audit_events
    where workspace_id=cast(:w as uuid) and entity_type='crm_deal' and entity_id=:id
    order by created_at desc limit 60"""),{"w":w["id"],"id":deal_id}).mappings()]
  rooms=[dict(x) for x in c.execute(text("""select e.created_at,e.metadata->>'expires_at' expires_at,
    exists(select 1 from public.v2_audit_events r where r.workspace_id=e.workspace_id
      and r.entity_type='crm_deal' and r.entity_id=e.entity_id and r.action='crm.deal.room_revoked'
      and r.created_at>e.created_at) revoked
    from public.v2_audit_events e where e.workspace_id=cast(:w as uuid)
      and e.entity_type='crm_deal' and e.entity_id=:id and e.action='crm.deal.room_created'
    order by e.created_at desc limit 10"""),{"w":w["id"],"id":deal_id}).mappings()]
 latest_step=next((e["metadata"] for e in events if e["action"]=="crm.deal.next_step_updated"),None)
 timeline=[{"action":e["action"],"summary":(e["metadata"] or {}).get("note") or (e["metadata"] or {}).get("title") or (e["metadata"] or {}).get("stage") or e["action"].replace("crm.deal.","").replace("_"," ").title(),"created_at":e["created_at"]} for e in events]
 return page("Deal workspace","""<div class=heading><div><div class=eyebrow>CRM &amp; SALES · DEAL WORKSPACE</div><h1>{{ deal.title }}</h1><p class=muted>{{ deal.contact_name or 'No linked contact' }}{% if deal.contact_company %} · {{ deal.contact_company }}{% endif %} · {{ deal.stage|title }}</p></div><a class="button secondary" href="{{ url_for('crm_deals') }}">Back to pipeline</a></div>
 <div class=metrics><div class=metric><span>Deal value</span><strong>KSh {{ '{:,.2f}'.format(deal.value_kes) }}</strong><small>Recorded pipeline value</small></div><div class=metric><span>Stage</span><strong>{{ deal.stage|title }}</strong><small>Current pipeline stage</small></div><div class=metric><span>Next step</span><strong>{{ latest_step.title if latest_step else 'Not set' }}</strong><small>{{ latest_step.due_at if latest_step else 'Add a dated follow-up' }}</small></div></div>
 <div class=split><section class=panel><h2>Next-step commitment</h2><p class=muted>Every open opportunity should have a clear owner action and due date.</p><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=action value=next_step><label class=field>Next action<input name=next_step_title required minlength=2 maxlength=180 placeholder="e.g. Send revised proposal"></label><label class=field>Due date and time (Kenya local time)<input type=datetime-local name=next_step_due_at required></label><label class=field>Internal notes<textarea name=next_step_note maxlength=1000 rows=2></textarea></label><button class=button>Save next step</button></form></section>
 <section class=panel><h2>Record deal activity</h2><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=action value=note><label class=field>Internal note<textarea name=note required minlength=2 maxlength=2000 rows=4></textarea></label><button class=button>Add to timeline</button></form></section></div>
 <section class=panel><h2>Unified deal timeline</h2>{% for item in timeline %}<div class=row><div><strong>{{ item.summary }}</strong><small>{{ item.action|replace('crm.deal.','')|replace('.',' ')|replace('_',' ')|title }} · {{ item.created_at.strftime('%d %b %Y, %H:%M') }}</small></div></div>{% else %}<p class=muted>No deal activity recorded yet.</p>{% endfor %}</section>
 <section class=panel><h2>Client deal room</h2><p class=muted>Create a secure, read-only client link with a summary you approve. Private CRM notes, internal next-step notes and deal value are never exposed.</p><form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=action value=create_room><label class=field>Client-facing summary<textarea name=room_summary required minlength=10 maxlength=3000 rows=4 placeholder="Describe the agreed scope, current status and what the client should review."></textarea></label><label class=field>Link expiry<select name=room_expires_days><option value=1>1 day</option><option value=7 selected>7 days</option><option value=14>14 days</option><option value=30>30 days</option></select></label><button class=button>Create client share link</button></form>
 <h3>Previously created links</h3>{% for room in rooms %}<div class=row><div><strong>{{ 'Revoked' if room.revoked else 'Issued' }}</strong><small>Created {{ room.created_at.strftime('%d %b %Y, %H:%M') }} · Expires {{ room.expires_at }}</small></div></div>{% else %}<p class=muted>No client links created.</p>{% endfor %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><input type=hidden name=action value=revoke_rooms><button class="button secondary">Revoke all issued links</button></form></section>""",
 deal=dict(deal),latest_step=latest_step,events=events,timeline=timeline,rooms=rooms)


@app.get("/deal-room/<token>")
def crm_client_deal_room(token):
 if not re.fullmatch(r"[A-Za-z0-9_-]{32,100}",token):abort(404)
 token_hash=hashlib.sha256(token.encode()).hexdigest()
 with engine().connect() as c:
  room=c.execute(text("""select e.workspace_id::text,e.entity_id deal_id,e.metadata->>'summary' summary,
    e.metadata->>'expires_at' expires_at,d.title,d.stage
   from public.v2_audit_events e join public.v2_crm_deals d
    on d.id=cast(e.entity_id as uuid) and d.workspace_id=e.workspace_id
   where e.entity_type='crm_deal' and e.action='crm.deal.room_created'
    and e.metadata->>'token_hash'=:hash
    and (e.metadata->>'expires_at')::timestamptz>now()
    and not exists(select 1 from public.v2_audit_events r where r.workspace_id=e.workspace_id
      and r.entity_type='crm_deal' and r.entity_id=e.entity_id and r.action='crm.deal.room_revoked'
      and r.created_at>e.created_at)
   order by e.created_at desc limit 1"""),{"hash":token_hash}).mappings().first()
 if not room:abort(404)
 return page("Client deal room","""<section class=panel><div class=eyebrow>VANMAN ONE · SHARED CLIENT ROOM</div><h1>{{ room.title }}</h1><p class=muted>Current status: {{ room.stage|title }}</p><hr><h2>Shared project summary</h2><p style="white-space:pre-wrap;line-height:1.75">{{ room.summary }}</p><p class=muted>This is a read-only, time-limited share. No internal CRM notes, deal value or private next-step notes are shown.</p></section>""",room=dict(room))


@app.post("/app/desk/<ticket_id>/reply")
@require_login
def desk_reply(ticket_id):
 u=current_user();w=workspace(u);body=request.form.get("body","").strip()
 if len(body)<2 or len(body)>3000:
  flash("Enter a reply between 2 and 3,000 characters.","error")
 else:
  with user_db(u) as conn:
   ticket=conn.execute(text("select id from public.v2_desk_tickets where id=cast(:id as uuid) and workspace_id=cast(:w as uuid)"),{"id":ticket_id,"w":w["id"]}).first()
   if not ticket:abort(404)
   conn.execute(text("insert into public.v2_desk_messages(ticket_id,author_id,body,internal) values(cast(:t as uuid),cast(:u as uuid),:b,false)"),{"t":ticket_id,"u":u["id"],"b":body})
  flash("Reply added to the ticket.","success")
 return redirect(url_for("desk"))

@app.route("/app/developer/apps",methods=["GET","POST"])
@require_login
def developer_apps():
 u=current_user();w=workspace(u)
 if request.method=="POST":
  if w.get("role") not in ("owner","admin"):abort(403)
  name=request.form.get("name","").strip();description=request.form.get("description","").strip()
  if len(name)<2:flash("Enter an application name.","error")
  else:
   with engine().begin() as conn:conn.execute(text("""insert into public.v2_developer_apps(workspace_id,created_by,name,description)
    values(cast(:w as uuid),cast(:u as uuid),:n,:d)"""),{"w":w["id"],"u":u["id"],"n":name[:120],"d":description[:500]})
   flash("Developer application created.","success")
  return redirect(url_for("developer_apps"))
 with user_db(u) as conn:
  apps=[dict(x) for x in conn.execute(text("select id::text,name,description,active,created_at from public.v2_developer_apps where workspace_id=cast(:w as uuid) order by created_at desc"),{"w":w["id"]}).mappings()]
 return page("Developer Apps","""<div class=heading><div><div class=eyebrow>CONNECT & DEVELOPER</div><h1>Connected applications</h1></div></div><div class=split><section class=panel><h2>Register an application</h2>{% if can_manage %}<form method=post><input type=hidden name=csrf_token value="{{ csrf_token() }}"><label class=field>Application name<input name=name required></label><label class=field>Description<textarea name=description rows=3></textarea></label><button class=button>Create app</button></form>{% else %}<p class=muted>Only workspace owners and admins can register applications.</p>{% endif %}</section><section class=panel><h2>Your apps</h2>{% for a in apps %}<div class=row><div><strong>{{ a.name }}</strong><small>{{ a.description }}</small></div><span class=status>{{ 'Active' if a.active else 'Paused' }}</span></div>{% else %}<p class=muted>No applications registered.</p>{% endfor %}</section></div>""",apps=apps,can_manage=w.get("role") in ("owner","admin"))

from vanman_v2.account import register as register_vanman_account
register_vanman_account(app, globals())

from vanman_v2.features import register as register_vanman_features
register_vanman_features(app, globals())
from vanman_v2.integrations import register as register_vanman_integrations
register_vanman_integrations(app, globals())
from vanman_v2.suite import register as register_vanman_suite
register_vanman_suite(app, globals())
from vanman_v2.finance_mvp import register as register_vanman_finance_mvp
register_vanman_finance_mvp(app, globals())
from vanman_v2.operations_mvp import register as register_vanman_ops_mvp
register_vanman_ops_mvp(app, globals())

from vanman_v2.automation_centre import register as register_vanman_automation
register_vanman_automation(app, globals())

from vanman_v2.public_quotes import register as register_public_quotes
register_public_quotes(app, globals())

from vanman_v2.divisions import register as register_divisions
register_divisions(app, globals())

from vanman_v2.approvals import register as register_approvals
register_approvals(app, globals())

from vanman_v2.ai_assistant import register as register_vanman_ai
register_vanman_ai(app, globals())

from vanman_v2.sales_copilot import register as register_sales_copilot
register_sales_copilot(app, globals())

@app.errorhandler(503)
def unavailable(e):return page("Setup required","<section class=auth><h1>Vanman is being configured</h1><p class=muted>The secure Supabase connection is not ready. Please try again later.</p></section>"),503

if __name__=="__main__":app.run(host="0.0.0.0",port=int(os.getenv("PORT","5000")))