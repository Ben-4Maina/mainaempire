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
    if product_key == "propertyconnect" and record_type == "property_listing":
        if Decimal(result.get("property_listing_price_kes", "0")) <= 0:
            raise ValueError("The asking price or rent must be greater than zero.")
        bedrooms = result.get("property_listing_bedrooms")
        if bedrooms is not None and Decimal(bedrooms) != Decimal(bedrooms).to_integral_value():
            raise ValueError("Bedrooms must be a whole number.")
    return result
