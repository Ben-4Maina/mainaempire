"""Tier registry for the Vanman One capability roadmap.

Only capabilities marked available are currently implemented and production-verified.
Planned entries are product commitments, not active UI or API functionality.
"""
from copy import deepcopy

TIER_ORDER = ("starter", "growth", "scale", "enterprise")

FEATURES = [
 {"key":"crm_contacts","name":"Customer and company records","min_tier":"starter","status":"available","category":"CRM"},
 {"key":"crm_deals","name":"Lead and deal pipeline","min_tier":"starter","status":"available","category":"CRM"},
 {"key":"finance_ledger","name":"Income and expense ledger","min_tier":"starter","status":"available","category":"Finance"},
 {"key":"inventory_ledger","name":"Products and stock movement ledger","min_tier":"starter","status":"available","category":"Operations"},
 {"key":"support_tickets","name":"Support tickets and knowledge records","min_tier":"starter","status":"available","category":"Service"},
 {"key":"project_records","name":"Project and task records","min_tier":"starter","status":"planned","category":"Operations"},
 {"key":"activity_timeline","name":"Unified contact and deal timeline","min_tier":"growth","status":"available","category":"CRM"},
 {"key":"team_management","name":"Team invitations and workspace roles","min_tier":"growth","status":"available","category":"Team"},
 {"key":"email_calendar_sync","name":"Opt-in email and calendar sync","min_tier":"growth","status":"planned","category":"Communications"},
 {"key":"click_to_call","name":"Consent-based browser click-to-call","min_tier":"growth","status":"planned","category":"Communications"},
 {"key":"whatsapp_threads","name":"WhatsApp, SMS and voice-note threads","min_tier":"growth","status":"planned","category":"Communications"},
 {"key":"deal_rooms","name":"Mutual client deal rooms","min_tier":"growth","status":"available","category":"Sales"},
 {"key":"roi_proposals","name":"Interactive buyer-side ROI proposals","min_tier":"growth","status":"planned","category":"Sales"},
 {"key":"next_step_enforcement","name":"Next-step prompts and stale-deal alerts","min_tier":"growth","status":"available","category":"Sales"},
 {"key":"stage_gates","name":"Mandatory stage-gate checklists","min_tier":"growth","status":"planned","category":"Sales"},
 {"key":"quote_builder","name":"Quotes and proposal builder","min_tier":"growth","status":"planned","category":"Finance"},
 {"key":"margin_guardrails","name":"Live margin and discount guardrails","min_tier":"scale","status":"planned","category":"Finance"},
 {"key":"commission_ledger","name":"Split commissions and partner ledger","min_tier":"scale","status":"planned","category":"Finance"},
 {"key":"buying_committee_map","name":"Evidence-backed buying committee maps","min_tier":"scale","status":"planned","category":"Sales"},
 {"key":"competitor_signals","name":"Public-source competitor change alerts","min_tier":"scale","status":"planned","category":"Sales"},
 {"key":"lead_enrichment","name":"Consent-based B2B lead enrichment","min_tier":"scale","status":"planned","category":"Sales"},
 {"key":"contact_hygiene","name":"Contact change detection and review queue","min_tier":"scale","status":"planned","category":"CRM"},
 {"key":"deal_rooms_docs","name":"Deal-room document and approval tracking","min_tier":"scale","status":"planned","category":"Sales"},
 {"key":"call_copilot","name":"Deal preparation and objection negotiation copilot","min_tier":"scale","status":"available","category":"Sales"},
 {"key":"call_recap","name":"Post-call recap and action suggestions","min_tier":"growth","status":"planned","category":"Communications"},
 {"key":"executive_briefing","name":"Executive account briefings","min_tier":"scale","status":"planned","category":"Intelligence"},
 {"key":"roleplay_simulator","name":"AI sales roleplay and objection practice","min_tier":"growth","status":"available","category":"Intelligence"},
 {"key":"relationship_radar","name":"Relationship warmth and decay indicators","min_tier":"scale","status":"planned","category":"CRM"},
 {"key":"churn_warning","name":"Customer health and churn early warning","min_tier":"scale","status":"planned","category":"Customer Success"},
 {"key":"feature_revenue_link","name":"Feature request to revenue impact links","min_tier":"scale","status":"planned","category":"Customer Success"},
 {"key":"custom_objects","name":"Custom business objects and relationships","min_tier":"enterprise","status":"planned","category":"Platform"},
 {"key":"schema_builder","name":"Prompt-assisted schema and process builder","min_tier":"enterprise","status":"planned","category":"Platform"},
 {"key":"workflow_builder","name":"Visual low-code workflow builder","min_tier":"scale","status":"planned","category":"Automation"},
 {"key":"approval_chains","name":"Multi-stage approval chains","min_tier":"growth","status":"planned","category":"Automation"},
 {"key":"layout_builder","name":"Role-specific no-code screen layouts","min_tier":"enterprise","status":"planned","category":"Platform"},
 {"key":"natural_language_query","name":"Natural-language business querying","min_tier":"growth","status":"planned","category":"Intelligence"},
 {"key":"autonomous_agents","name":"Permissioned multi-step AI agents","min_tier":"enterprise","status":"planned","category":"Intelligence"},
 {"key":"shadow_crm","name":"Opt-in email, calendar and call activity capture","min_tier":"scale","status":"planned","category":"CRM"},
 {"key":"sentiment_signals","name":"Observable objection and response-pattern signals","min_tier":"scale","status":"planned","category":"Intelligence"},
 {"key":"inbound_analytics","name":"Consent-based first-party inbound analytics","min_tier":"growth","status":"planned","category":"Analytics"},
 {"key":"financial_dashboards","name":"Finance growth charts and management dashboards","min_tier":"growth","status":"available","category":"Analytics"},
 {"key":"cashflow_scenarios","name":"Cash-flow scenarios and forecast ranges","min_tier":"growth","status":"planned","category":"Finance"},
 {"key":"multi_warehouse","name":"Multi-warehouse stock and transfer control","min_tier":"scale","status":"planned","category":"Operations"},
 {"key":"purchase_orders","name":"Purchase orders and supplier management","min_tier":"growth","status":"planned","category":"Operations"},
 {"key":"reorder_planning","name":"Demand and reorder planning","min_tier":"growth","status":"planned","category":"Operations"},
 {"key":"project_capacity","name":"Project resource and capacity planning","min_tier":"scale","status":"planned","category":"Operations"},
 {"key":"native_erp","name":"Shared CRM, finance, inventory and project ERP","min_tier":"scale","status":"planned","category":"Platform"},
 {"key":"quote_to_cash","name":"Approved deal-to-quote, invoice and fulfilment flow","min_tier":"scale","status":"planned","category":"Platform"},
 {"key":"headless_api","name":"Scoped headless API and MCP agent access","min_tier":"scale","status":"planned","category":"Developer"},
 {"key":"offline_sync","name":"Encrypted local-first offline workspace sync","min_tier":"enterprise","status":"planned","category":"Platform"},
 {"key":"self_hosted","name":"Documented self-hosted deployment option","min_tier":"enterprise","status":"planned","category":"Platform"},
]

FEATURE_BY_KEY = {item["key"]: item for item in FEATURES}


def tier_includes(plan_key, feature_key):
    """Whether a paid tier includes a capability; unknown keys fail closed."""
    plan = str(plan_key or "").strip().lower()
    feature = FEATURE_BY_KEY.get(str(feature_key or "").strip())
    if plan not in TIER_ORDER or feature is None:
        return False
    return TIER_ORDER.index(plan) >= TIER_ORDER.index(feature["min_tier"])


def features_for_tier(plan_key):
    """Return safe copies with an explicit included/locked state."""
    return [
        {**deepcopy(item), "included": tier_includes(plan_key, item["key"])}
        for item in FEATURES
    ]
