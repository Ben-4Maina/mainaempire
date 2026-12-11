"""Structured, validated workflow fields for Vanman's five priority products.

This module deliberately keeps partner verification, payment settlement, stock
reservation and third-party fulfilment as manual/externally verified steps.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re

SKU_RE = re.compile(r"^[A-Z0-9][A-Z0-9._/-]{0,39}$")

WORKFLOW_FIELDS = {
    "commercepilot": {
        "store_order": [
            {"name": "order_sku", "label": "SKU", "type": "text"},
            {"name": "order_quantity", "label": "Order quantity", "type": "number"},
            {"name": "order_customer_reference", "label": "Customer reference", "type": "text"},
            {"name": "order_fulfilment_method", "label": "Fulfilment method", "type": "select", "options": ["pickup", "delivery", "digital"]},
        ],
    },
    "deliveryflow": {
        "delivery_request": [
            {"name": "pickup_location", "label": "Pickup location", "type": "text", "required": True},
            {"name": "dropoff_location", "label": "Drop-off location", "type": "text", "required": True},
            {"name": "cargo_description", "label": "Cargo description", "type": "text", "required": True},
            {"name": "delivery_customer_contact", "label": "Customer contact", "type": "text"},
            {"name": "requested_pickup_date", "label": "Requested pickup date", "type": "date"},
        ],
        "operator": [
            {"name": "operator_name", "label": "Operator / company name", "type": "text", "required": True},
            {"name": "operator_contact", "label": "Operator contact", "type": "text", "required": True},
            {"name": "operator_service_area", "label": "Service area", "type": "text", "required": True},
            {"name": "operator_vehicle_type", "label": "Vehicle / service type", "type": "text"},
            {"name": "operator_verification", "label": "Verification status", "type": "select", "options": ["pending"]},
        ],
        "dispatch": [
            {"name": "dispatch_request_reference", "label": "Delivery request reference", "type": "text", "required": True},
            {"name": "dispatch_operator_reference", "label": "Operator reference", "type": "text", "required": True},
            {"name": "dispatch_reference", "label": "Dispatch reference", "type": "text", "required": True},
            {"name": "dispatch_status", "label": "Dispatch stage", "type": "select", "options": ["planned", "assigned", "picked_up", "delivered", "cancelled"]},
        ],
        "tracking_update": [
            {"name": "tracking_dispatch_reference", "label": "Dispatch reference", "type": "text", "required": True},
            {"name": "tracking_stage", "label": "Tracking stage", "type": "select", "options": ["planned", "assigned", "picked_up", "in_transit", "delivered", "exception"]},
            {"name": "tracking_location", "label": "Reported location", "type": "text"},
            {"name": "tracking_note", "label": "Update / exception note", "type": "text"},
        ],
    },
    "learninghub": {
        "course": [
            {"name": "course_title", "label": "Course title", "type": "text", "required": True},
            {"name": "course_subject", "label": "Subject / category", "type": "text", "required": True},
            {"name": "course_level", "label": "Learning level", "type": "select", "options": ["beginner", "intermediate", "advanced", "all_levels"], "required": True},
            {"name": "course_language", "label": "Language", "type": "text"},
            {"name": "course_price_kes", "label": "Course price (KSh)", "type": "number", "required": True},
            {"name": "course_tutor_reference", "label": "Tutor reference", "type": "text", "required": True},
            {"name": "course_outline", "label": "Course outline / learning outcomes", "type": "text", "required": True},
        ],
        "lesson": [
            {"name": "lesson_course_reference", "label": "Course reference", "type": "text", "required": True},
            {"name": "lesson_title", "label": "Lesson title", "type": "text", "required": True},
            {"name": "lesson_sequence", "label": "Lesson number", "type": "number", "required": True},
            {"name": "lesson_content_reference", "label": "Content / resource reference", "type": "text", "required": True},
            {"name": "lesson_duration_minutes", "label": "Duration (minutes)", "type": "number"},
        ],
        "tutoring_session": [
            {"name": "tutoring_course_reference", "label": "Course / subject reference", "type": "text", "required": True},
            {"name": "tutoring_tutor_reference", "label": "Tutor reference", "type": "text", "required": True},
            {"name": "tutoring_datetime", "label": "Requested session date and time", "type": "datetime-local", "required": True},
            {"name": "tutoring_duration_minutes", "label": "Session duration (minutes)", "type": "number", "required": True},
            {"name": "tutoring_learner_reference", "label": "Learner reference (use a non-identifying ID)", "type": "text", "required": True},
            {"name": "tutoring_guardian_consent", "label": "Guardian consent recorded where learner is a minor", "type": "checkbox"},
        ],
    },
    "tradeconnect": {
        "sourcing_request": [
            {"name": "sourcing_product_description", "label": "Product / service description", "type": "text", "required": True},
            {"name": "sourcing_origin_country", "label": "Preferred origin country", "type": "text"},
            {"name": "sourcing_destination_country", "label": "Destination country", "type": "text", "required": True},
            {"name": "sourcing_quantity", "label": "Required quantity", "type": "number", "required": True},
            {"name": "sourcing_unit", "label": "Quantity unit", "type": "select", "options": ["pieces", "kg", "tonnes", "litres", "pallets", "containers", "services", "other"], "required": True},
            {"name": "sourcing_budget_kes", "label": "Indicative budget (KSh)", "type": "number"},
            {"name": "sourcing_incoterm", "label": "Preferred trade term", "type": "select", "options": ["EXW", "FCA", "FOB", "CFR", "CIF", "DAP", "DPU", "DDP", "not_decided"]},
            {"name": "sourcing_target_date", "label": "Target delivery date", "type": "date"},
        ],
        "supplier": [
            {"name": "supplier_legal_name", "label": "Supplier legal / trading name", "type": "text", "required": True},
            {"name": "supplier_country", "label": "Country of registration / operation", "type": "text", "required": True},
            {"name": "supplier_product_categories", "label": "Products / services supplied", "type": "text", "required": True},
            {"name": "supplier_registration_reference", "label": "Business registration reference", "type": "text", "required": True},
            {"name": "supplier_contact_reference", "label": "Business contact reference", "type": "text", "required": True},
            {"name": "supplier_due_diligence_status", "label": "Due diligence status", "type": "select", "options": ["pending"], "required": True},
            {"name": "supplier_documents_reference", "label": "Documents received reference", "type": "text"},
        ],
        "buyer_lead": [
            {"name": "buyer_company_name", "label": "Buyer company / organisation", "type": "text", "required": True},
            {"name": "buyer_country", "label": "Buyer country", "type": "text", "required": True},
            {"name": "buyer_product_interest", "label": "Product / service required", "type": "text", "required": True},
            {"name": "buyer_quantity", "label": "Indicative quantity", "type": "number"},
            {"name": "buyer_destination", "label": "Delivery destination", "type": "text", "required": True},
            {"name": "buyer_contact_reference", "label": "Business contact reference", "type": "text", "required": True},
            {"name": "buyer_contact_consent", "label": "Consent to receive sourcing follow-up", "type": "checkbox", "required": True},
        ],
    },
    "propertyconnect": {
        "property_listing": [
            {"name": "property_listing_location", "label": "Listing location", "type": "text", "required": True},
            {"name": "property_listing_type", "label": "Property type", "type": "select", "options": ["residential", "commercial", "land", "industrial", "other"], "required": True},
            {"name": "property_listing_price_kes", "label": "Asking price / rent (KSh)", "type": "number", "required": True},
            {"name": "property_listing_bedrooms", "label": "Bedrooms (if applicable)", "type": "number"},
            {"name": "property_listing_contact", "label": "Listing contact", "type": "text", "required": True},
            {"name": "property_listing_authority_reference", "label": "Owner / agency authorisation reference", "type": "text", "required": True},
        ],
        "property_lead": [
            {"name": "property_location", "label": "Property location", "type": "text", "required": True},
            {"name": "property_type", "label": "Property type", "type": "select", "options": ["residential", "commercial", "land", "industrial", "other"]},
            {"name": "property_budget_kes", "label": "Budget (KSh)", "type": "number"},
            {"name": "property_requirement", "label": "Buyer / tenant requirements", "type": "text"},
            {"name": "property_consent", "label": "Customer consent to be contacted", "type": "checkbox", "required": True},
        ],
        "viewing": [
            {"name": "viewing_property_reference", "label": "Property reference", "type": "text", "required": True},
            {"name": "viewing_datetime", "label": "Viewing date and time", "type": "datetime-local", "required": True},
            {"name": "viewing_contact_reference", "label": "Customer contact reference", "type": "text", "required": True},
            {"name": "viewing_access_notes", "label": "Access / viewing notes", "type": "text"},
        ],
        "referral": [
            {"name": "referral_partner", "label": "Partner / agency", "type": "text", "required": True},
            {"name": "referral_agreement", "label": "Written agreement reference", "type": "text"},
            {"name": "referral_fee_kes", "label": "Agreed referral fee (KSh)", "type": "number"},
        ],
    },
    "solarconnect": {
        "solar_lead": [
            {"name": "solar_site_location", "label": "Installation site location", "type": "text", "required": True},
            {"name": "solar_property_type", "label": "Property type", "type": "select", "options": ["residential", "commercial", "industrial", "institutional", "other"]},
            {"name": "solar_monthly_bill_kes", "label": "Average monthly electricity bill (KSh)", "type": "number"},
            {"name": "solar_energy_need", "label": "Energy needs / equipment", "type": "text", "required": True},
            {"name": "solar_consent", "label": "Customer consent to be contacted", "type": "checkbox", "required": True},
        ],
        "assessment": [
            {"name": "assessment_site_reference", "label": "Site reference / location", "type": "text", "required": True},
            {"name": "assessment_roof_type", "label": "Roof / mounting type", "type": "text"},
            {"name": "assessment_monthly_kwh", "label": "Estimated monthly consumption (kWh)", "type": "number"},
            {"name": "assessment_date", "label": "Assessment date", "type": "date", "required": True},
            {"name": "assessment_installer_reference", "label": "Qualified installer reference", "type": "text"},
        ],
        "quotation": [
            {"name": "quote_installer_reference", "label": "Installer company / contact reference", "type": "text", "required": True},
            {"name": "quote_reference", "label": "Installer-provided quotation reference", "type": "text", "required": True},
            {"name": "quote_amount_kes", "label": "Quoted amount (KSh)", "type": "number", "required": True},
            {"name": "quote_valid_until", "label": "Quote valid until", "type": "date"},
        ],
        "installation": [
            {"name": "installation_partner", "label": "Installer company / partner", "type": "text", "required": True},
            {"name": "installation_system_kw", "label": "System size (kW)", "type": "number"},
            {"name": "installation_date", "label": "Installation date", "type": "date"},
            {"name": "installation_verification", "label": "Completion verification", "type": "select", "options": ["pending"]},
        ],
    },

    "vanman-software": {
        "project": [
            {"name": "software_project_scope", "label": "Project scope", "type": "text", "required": True},
            {"name": "software_client_reference", "label": "Client reference", "type": "text", "required": True},
            {"name": "software_delivery_date", "label": "Target delivery date", "type": "date"},
            {"name": "software_budget_kes", "label": "Approved project budget (KSh)", "type": "number"},
        ],
        "change_request": [
            {"name": "software_change_project_reference", "label": "Project reference", "type": "text", "required": True},
            {"name": "software_change_description", "label": "Requested change", "type": "text", "required": True},
            {"name": "software_change_impact", "label": "Impact assessment", "type": "text", "required": True},
        ],
        "support_request": [
            {"name": "software_support_project_reference", "label": "Project reference", "type": "text", "required": True},
            {"name": "software_support_issue", "label": "Issue description", "type": "text", "required": True},
            {"name": "software_support_severity", "label": "Severity", "type": "select", "options": ["low", "normal", "high", "critical"], "required": True},
        ],
    },
    "vanman-saas": {
        "subscription_request": [
            {"name": "saas_plan_reference", "label": "Plan reference", "type": "text", "required": True},
            {"name": "saas_billing_cycle", "label": "Billing cycle", "type": "select", "options": ["monthly", "annual"], "required": True},
            {"name": "saas_workspace_reference", "label": "Workspace reference", "type": "text", "required": True},
        ],
        "feature_request": [
            {"name": "saas_feature_name", "label": "Feature requested", "type": "text", "required": True},
            {"name": "saas_feature_problem", "label": "Problem it solves", "type": "text", "required": True},
            {"name": "saas_feature_priority", "label": "Priority", "type": "select", "options": ["low", "normal", "high"], "required": True},
        ],
        "support_ticket": [
            {"name": "saas_ticket_subject", "label": "Issue subject", "type": "text", "required": True},
            {"name": "saas_ticket_description", "label": "Issue description", "type": "text", "required": True},
            {"name": "saas_ticket_reference", "label": "Affected product / reference", "type": "text"},
        ],
    },
    "vanman-apps": {
        "app_project": [
            {"name": "apps_project_scope", "label": "App requirements", "type": "text", "required": True},
            {"name": "apps_platform", "label": "Target platform", "type": "select", "options": ["android", "ios", "web", "cross_platform"], "required": True},
            {"name": "apps_client_reference", "label": "Client reference", "type": "text", "required": True},
        ],
        "release": [
            {"name": "apps_release_version", "label": "Release version", "type": "text", "required": True},
            {"name": "apps_release_platform", "label": "Release platform", "type": "select", "options": ["android", "ios", "web"], "required": True},
            {"name": "apps_release_notes", "label": "Release notes", "type": "text", "required": True},
        ],
        "bug_report": [
            {"name": "apps_bug_title", "label": "Bug title", "type": "text", "required": True},
            {"name": "apps_bug_steps", "label": "Reproduction steps", "type": "text", "required": True},
            {"name": "apps_bug_severity", "label": "Severity", "type": "select", "options": ["low", "normal", "high", "critical"], "required": True},
        ],
    },
    "vanman-web": {
        "website_project": [
            {"name": "web_project_business", "label": "Business / website name", "type": "text", "required": True},
            {"name": "web_project_scope", "label": "Website requirements", "type": "text", "required": True},
            {"name": "web_project_domain", "label": "Requested domain", "type": "text"},
        ],
        "domain_request": [
            {"name": "web_domain_name", "label": "Requested domain name", "type": "text", "required": True},
            {"name": "web_domain_owner_reference", "label": "Registrant / owner reference", "type": "text", "required": True},
            {"name": "web_domain_consent", "label": "Registrant authorisation confirmed", "type": "checkbox", "required": True},
        ],
        "content_update": [
            {"name": "web_content_page", "label": "Page / section", "type": "text", "required": True},
            {"name": "web_content_change", "label": "Requested content change", "type": "text", "required": True},
            {"name": "web_content_approval_reference", "label": "Content approval reference", "type": "text", "required": True},
        ],
    },
    "vanman-digital": {
        "automation_project": [
            {"name": "digital_process_name", "label": "Business process", "type": "text", "required": True},
            {"name": "digital_process_current_state", "label": "Current process", "type": "text", "required": True},
            {"name": "digital_process_desired_state", "label": "Desired outcome", "type": "text", "required": True},
        ],
        "assessment": [
            {"name": "digital_assessment_area", "label": "Assessment area", "type": "select", "options": ["operations", "sales", "marketing", "finance", "customer_service", "technology"], "required": True},
            {"name": "digital_assessment_findings", "label": "Findings", "type": "text", "required": True},
            {"name": "digital_assessment_recommendations", "label": "Recommendations", "type": "text", "required": True},
        ],
        "training_session": [
            {"name": "digital_training_topic", "label": "Training topic", "type": "text", "required": True},
            {"name": "digital_training_datetime", "label": "Training date and time", "type": "datetime-local", "required": True},
            {"name": "digital_training_attendees", "label": "Attendee count", "type": "number", "required": True},
        ],
    },
    "vanman-search": {
        "business_listing": [
            {"name": "search_business_name", "label": "Business name", "type": "text", "required": True},
            {"name": "search_business_category", "label": "Business category", "type": "text", "required": True},
            {"name": "search_business_location", "label": "Business location", "type": "text", "required": True},
            {"name": "search_listing_consent", "label": "Authorisation to publish listing", "type": "checkbox", "required": True},
        ],
        "listing_claim": [
            {"name": "search_claim_listing_reference", "label": "Listing reference", "type": "text", "required": True},
            {"name": "search_claim_authority_reference", "label": "Business authority reference", "type": "text", "required": True},
        ],
        "search_feedback": [
            {"name": "search_feedback_query", "label": "Search query", "type": "text", "required": True},
            {"name": "search_feedback_issue", "label": "Issue / feedback", "type": "text", "required": True},
        ],
    },
    "vanman-media": {
        "media_project": [
            {"name": "media_project_brief", "label": "Production brief", "type": "text", "required": True},
            {"name": "media_project_format", "label": "Format", "type": "select", "options": ["video", "audio", "article", "podcast", "photography", "other"], "required": True},
            {"name": "media_client_reference", "label": "Client reference", "type": "text", "required": True},
        ],
        "publication": [
            {"name": "media_publication_title", "label": "Publication title", "type": "text", "required": True},
            {"name": "media_publication_owner", "label": "Author / rights holder reference", "type": "text", "required": True},
            {"name": "media_publication_permission", "label": "Publication rights / permission confirmed", "type": "checkbox", "required": True},
        ],
        "content_asset": [
            {"name": "media_asset_reference", "label": "Asset reference", "type": "text", "required": True},
            {"name": "media_asset_type", "label": "Asset type", "type": "select", "options": ["image", "video", "audio", "document"], "required": True},
            {"name": "media_asset_rights_reference", "label": "Rights / licence reference", "type": "text", "required": True},
        ],
    },
    "vanman-advertising": {
        "campaign": [
            {"name": "advertising_campaign_objective", "label": "Campaign objective", "type": "text", "required": True},
            {"name": "advertising_campaign_channel", "label": "Channel", "type": "select", "options": ["search", "social", "display", "email", "other"], "required": True},
            {"name": "advertising_campaign_budget_kes", "label": "Approved campaign budget (KSh)", "type": "number", "required": True},
            {"name": "advertising_campaign_approval", "label": "Client approval reference", "type": "text", "required": True},
        ],
        "campaign_report": [
            {"name": "advertising_report_campaign_reference", "label": "Campaign reference", "type": "text", "required": True},
            {"name": "advertising_report_period", "label": "Reporting period", "type": "text", "required": True},
            {"name": "advertising_report_results", "label": "Results / metrics", "type": "text", "required": True},
        ],
        "ad_creative": [
            {"name": "advertising_creative_campaign_reference", "label": "Campaign reference", "type": "text", "required": True},
            {"name": "advertising_creative_asset_reference", "label": "Creative asset reference", "type": "text", "required": True},
            {"name": "advertising_creative_approval", "label": "Publication approval reference", "type": "text", "required": True},
        ],
    },
    "vanman-commerce": {
        "store_setup": [
            {"name": "commerce_store_name", "label": "Store name", "type": "text", "required": True},
            {"name": "commerce_store_owner_reference", "label": "Store owner reference", "type": "text", "required": True},
            {"name": "commerce_store_terms_accepted", "label": "Store terms accepted", "type": "checkbox", "required": True},
        ],
        "catalogue_item": [
            {"name": "commerce_item_name", "label": "Item name", "type": "text", "required": True},
            {"name": "commerce_item_sku", "label": "SKU / item reference", "type": "text", "required": True},
            {"name": "commerce_item_price_kes", "label": "Item price (KSh)", "type": "number", "required": True},
        ],
        "order_handoff": [
            {"name": "commerce_order_reference", "label": "Order reference", "type": "text", "required": True},
            {"name": "commerce_fulfilment_partner_reference", "label": "Fulfilment partner reference", "type": "text", "required": True},
            {"name": "commerce_handoff_status", "label": "Handoff stage", "type": "select", "options": ["pending", "accepted", "fulfilled", "exception"], "required": True},
        ],
    },
    "vanman-market": {
        "seller_application": [
            {"name": "market_seller_name", "label": "Seller / business name", "type": "text", "required": True},
            {"name": "market_seller_registration_reference", "label": "Business registration reference", "type": "text", "required": True},
            {"name": "market_seller_contact_reference", "label": "Business contact reference", "type": "text", "required": True},
        ],
        "marketplace_listing": [
            {"name": "market_listing_title", "label": "Listing title", "type": "text", "required": True},
            {"name": "market_listing_description", "label": "Listing description", "type": "text", "required": True},
            {"name": "market_listing_price_kes", "label": "Listing price (KSh)", "type": "number", "required": True},
            {"name": "market_listing_authority", "label": "Seller authority reference", "type": "text", "required": True},
        ],
        "buyer_enquiry": [
            {"name": "market_buyer_listing_reference", "label": "Listing reference", "type": "text", "required": True},
            {"name": "market_buyer_requirements", "label": "Buyer requirements", "type": "text", "required": True},
            {"name": "market_buyer_contact_consent", "label": "Consent to buyer follow-up", "type": "checkbox", "required": True},
        ],
    },


    "supportbot": {
        "knowledge": [
            {"name": "support_knowledge_source", "label": "Approved source / policy reference", "type": "text", "required": True},
            {"name": "support_knowledge_owner", "label": "Knowledge owner / reviewer reference", "type": "text", "required": True},
            {"name": "support_knowledge_review", "label": "Review state", "type": "select", "options": ["pending", "approved", "rejected"], "required": True},
        ],
        "support_ticket": [
            {"name": "support_ticket_category", "label": "Issue category", "type": "select", "options": ["account", "billing", "technical", "service", "other"], "required": True},
            {"name": "support_ticket_priority", "label": "Priority", "type": "select", "options": ["low", "normal", "high", "urgent"], "required": True},
            {"name": "support_ticket_contact_reference", "label": "Customer / contact reference", "type": "text"},
        ],
        "handoff": [
            {"name": "support_handoff_reason", "label": "Reason for human handoff", "type": "text", "required": True},
            {"name": "support_handoff_preferred_channel", "label": "Preferred contact channel", "type": "select", "options": ["email", "phone", "workspace"], "required": True},
        ],
    },
    "profitpilot": {
        "income": [
            {"name": "profit_income_category", "label": "Income category", "type": "select", "options": ["sales", "subscription", "service", "commission", "other"], "required": True},
            {"name": "profit_income_date", "label": "Received date", "type": "date", "required": True},
            {"name": "profit_income_reference", "label": "Invoice / receipt / source reference", "type": "text", "required": True},
        ],
        "expense": [
            {"name": "profit_expense_category", "label": "Expense category", "type": "select", "options": ["operations", "marketing", "payroll", "hosting", "equipment", "tax", "other"], "required": True},
            {"name": "profit_expense_date", "label": "Paid date", "type": "date", "required": True},
            {"name": "profit_expense_reference", "label": "Receipt / supplier reference", "type": "text", "required": True},
        ],
        "forecast": [
            {"name": "profit_forecast_period", "label": "Forecast period", "type": "text", "required": True},
            {"name": "profit_forecast_assumptions", "label": "Forecast assumptions", "type": "text", "required": True},
            {"name": "profit_forecast_confidence", "label": "Confidence level", "type": "select", "options": ["low", "medium", "high"], "required": True},
        ],
    },
    "workflowgenius": {
        "workflow": [
            {"name": "workflow_trigger", "label": "Trigger / starting condition", "type": "text", "required": True},
            {"name": "workflow_steps", "label": "Workflow steps / actions", "type": "text", "required": True},
            {"name": "workflow_owner", "label": "Workflow owner reference", "type": "text", "required": True},
            {"name": "workflow_approval_required", "label": "Human approval required", "type": "checkbox", "required": True},
        ],
        "run": [
            {"name": "workflow_run_reference", "label": "Workflow template reference", "type": "text", "required": True},
            {"name": "workflow_run_mode", "label": "Run mode", "type": "select", "options": ["manual_review"], "required": True},
            {"name": "workflow_run_result", "label": "Run result / notes", "type": "text", "required": True},
        ],
        "approval": [
            {"name": "workflow_approval_reference", "label": "Workflow / run reference", "type": "text", "required": True},
            {"name": "workflow_approval_decision", "label": "Decision", "type": "select", "options": ["pending", "approved", "rejected"], "required": True},
            {"name": "workflow_approval_reviewer", "label": "Reviewer reference", "type": "text", "required": True},
        ],
    },

}


def workflow_form_fields(product_key):
    """Flatten a product's fields for the shared form without duplicate names."""
    seen = set()
    fields = []
    for record_fields in WORKFLOW_FIELDS.get(product_key, {}).values():
        for field in record_fields:
            if field["name"] not in seen:
                fields.append(field)
                seen.add(field["name"])
    return fields


def workflow_form_groups(product_key):
    """Return fields grouped by record type for a clearer product-specific form."""
    return [
        {"record_type": record_type, "fields": fields}
        for record_type, fields in WORKFLOW_FIELDS.get(product_key, {}).items()
    ]


def validate_product_workflow(product_key, record_type, form):
    """Validate and normalize only fields relevant to this product record type."""
    definitions = WORKFLOW_FIELDS.get(product_key, {}).get(record_type, [])
    if not definitions:
        return {}
    result = {}
    for field in definitions:
        name = field["name"]
        raw = form.get(name)
        value = str(raw or "").strip()
        kind = field["type"]
        if kind == "checkbox":
            checked = value.lower() in ("1", "true", "yes", "on")
            if field.get("required") and not checked:
                raise ValueError(field["label"] + " is required.")
            result[name] = checked
            continue
        if field.get("required") and not value:
            raise ValueError(field["label"] + " is required.")
        if len(value) > 500:
            raise ValueError(field["label"] + " must be 500 characters or fewer.")
        if not value:
            continue
        if kind == "select":
            if value not in field.get("options", []):
                raise ValueError("Choose a valid " + field["label"].lower() + ".")
            result[name] = value
        elif kind == "number":
            try:
                number = Decimal(value)
                if not number.is_finite() or number < 0 or number > Decimal("999999999999"):
                    raise InvalidOperation()
            except (InvalidOperation, ValueError):
                raise ValueError("Enter a valid non-negative value for " + field["label"].lower() + ".")
            result[name] = str(number)
        elif kind == "date":
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                raise ValueError("Enter a valid date for " + field["label"].lower() + ".")
            result[name] = value
        elif kind == "datetime-local":
            try:
                datetime.strptime(value, "%Y-%m-%dT%H:%M")
            except ValueError:
                raise ValueError("Enter a valid date and time for " + field["label"].lower() + ".")
            result[name] = value
        else:
            result[name] = value
    if product_key == "profitpilot" and record_type in ("income", "expense"):
        try:
            amount = Decimal(str(form.get("amount_kes", "")))
            if not amount.is_finite() or amount <= 0 or amount > Decimal("999999999999"):
                raise InvalidOperation()
        except (InvalidOperation, ValueError):
            raise ValueError("Income and expense entries require a positive KSh amount.")
    if product_key == "profitpilot" and record_type == "forecast":
        raw_forecast = str(form.get("amount_kes", "") or "").strip()
        if raw_forecast:
            try:
                forecast_amount = Decimal(raw_forecast)
                if not forecast_amount.is_finite() or forecast_amount <= 0 or forecast_amount > Decimal("999999999999"):
                    raise InvalidOperation()
            except (InvalidOperation, ValueError):
                raise ValueError("A forecast amount must be a positive KSh amount.")
    if product_key == "commercepilot" and record_type == "store_order":
        sku = str(result.get("order_sku", "")).strip().upper()
        if not SKU_RE.fullmatch(sku):
            raise ValueError("Enter a valid SKU for this store order.")
        result["order_sku"] = sku
        try:
            quantity = Decimal(result.get("order_quantity", ""))
            if not quantity.is_finite() or quantity <= 0 or quantity > Decimal("1000000000"):
                raise InvalidOperation()
        except (InvalidOperation, ValueError):
            raise ValueError("Order quantity must be greater than zero.")
        result["order_quantity"] = str(quantity)
    if product_key == "learninghub":
        if record_type == "course":
            if Decimal(result.get("course_price_kes", "0")) <= 0:
                raise ValueError("The course price must be greater than zero.")
        if record_type == "lesson":
            for key, label in (("lesson_sequence", "Lesson number"), ("lesson_duration_minutes", "Lesson duration")):
                if key in result:
                    number = Decimal(result[key])
                    if number <= 0 or number != number.to_integral_value():
                        raise ValueError(label + " must be a positive whole number.")
        if record_type == "tutoring_session":
            duration = Decimal(result.get("tutoring_duration_minutes", "0"))
            if duration <= 0 or duration != duration.to_integral_value():
                raise ValueError("Tutoring session duration must be a positive whole number of minutes.")
    if product_key == "tradeconnect":
        if record_type == "sourcing_request":
            quantity = Decimal(result.get("sourcing_quantity", "0"))
            if quantity <= 0:
                raise ValueError("Sourcing quantity must be greater than zero.")
            if "sourcing_budget_kes" in result and Decimal(result["sourcing_budget_kes"]) <= 0:
                raise ValueError("The sourcing budget must be greater than zero when supplied.")
        if record_type == "buyer_lead" and not result.get("buyer_contact_consent"):
            raise ValueError("Consent to receive sourcing follow-up is required.")
    if product_key == "propertyconnect":
        if record_type == "property_lead" and "property_budget_kes" in result:
            if Decimal(result["property_budget_kes"]) <= 0:
                raise ValueError("The property budget must be greater than zero when supplied.")
        if record_type == "referral" and "referral_fee_kes" in result:
            if Decimal(result["referral_fee_kes"]) <= 0:
                raise ValueError("The agreed referral fee must be greater than zero when supplied.")
        if record_type == "viewing":
            try:
                datetime.strptime(result.get("viewing_datetime", ""), "%Y-%m-%dT%H:%M")
            except ValueError:
                raise ValueError("Enter a valid viewing date and time.")
    if product_key == "solarconnect":
        positive_fields = {
            "solar_lead": ("solar_monthly_bill_kes", "Average monthly electricity bill"),
            "assessment": ("assessment_monthly_kwh", "Estimated monthly consumption"),
            "quotation": ("quote_amount_kes", "Installer quotation amount"),
            "installation": ("installation_system_kw", "Solar system size"),
        }
        if record_type in positive_fields:
            key, label = positive_fields[record_type]
            if key in result and Decimal(result[key]) <= 0:
                raise ValueError(label + " must be greater than zero when supplied.")
        if record_type == "assessment" and "assessment_date" in result:
            try:
                datetime.strptime(result["assessment_date"], "%Y-%m-%d")
            except ValueError:
                raise ValueError("Enter a valid site assessment date.")
        if record_type == "installation" and "installation_date" in result:
            try:
                datetime.strptime(result["installation_date"], "%Y-%m-%d")
            except ValueError:
                raise ValueError("Enter a valid installation date.")
    if product_key == "vanman-software" and record_type == "project" and "software_budget_kes" in result:
        if Decimal(result["software_budget_kes"]) <= 0:
            raise ValueError("The project budget must be greater than zero when supplied.")
    if product_key == "vanman-apps" and record_type == "bug_report" and not result.get("apps_bug_steps"):
        raise ValueError("Reproduction steps are required.")
    if product_key == "vanman-digital" and record_type == "training_session":
        attendees = Decimal(result.get("digital_training_attendees", "0"))
        if attendees <= 0 or attendees != attendees.to_integral_value():
            raise ValueError("Attendee count must be a positive whole number.")
    if product_key == "vanman-search" and record_type == "business_listing" and not result.get("search_listing_consent"):
        raise ValueError("Authorisation to publish the listing is required.")
    if product_key == "vanman-media" and record_type == "publication" and not result.get("media_publication_permission"):
        raise ValueError("Publication rights / permission must be confirmed.")
    if product_key == "vanman-advertising" and record_type == "campaign":
        if Decimal(result.get("advertising_campaign_budget_kes", "0")) <= 0:
            raise ValueError("The approved campaign budget must be greater than zero.")
    if product_key == "vanman-commerce" and record_type == "catalogue_item":
        if Decimal(result.get("commerce_item_price_kes", "0")) <= 0:
            raise ValueError("The catalogue item price must be greater than zero.")
    if product_key == "vanman-market" and record_type == "marketplace_listing":
        if Decimal(result.get("market_listing_price_kes", "0")) <= 0:
            raise ValueError("The marketplace listing price must be greater than zero.")
    if product_key == "propertyconnect" and record_type == "property_listing":
        if Decimal(result.get("property_listing_price_kes", "0")) <= 0:
            raise ValueError("The asking price or rent must be greater than zero.")
        bedrooms = result.get("property_listing_bedrooms")
        if bedrooms is not None and Decimal(bedrooms) != Decimal(bedrooms).to_integral_value():
            raise ValueError("Bedrooms must be a whole number.")
    return result
