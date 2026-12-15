"""Vanman Business OS launch catalogue: business-first MVP capabilities."""
from copy import deepcopy
TIER_ORDER = ("starter", "growth", "scale", "enterprise")
FEATURES = [
 {"key":"invoices_receipts","name":"Branded invoices and receipts","min_tier":"starter","status":"available","category":"Money"},
 {"key":"expense_tracking","name":"Daily expense recording","min_tier":"starter","status":"available","category":"Money"},
 {"key":"invoice_balances","name":"Outstanding invoice and customer balances","min_tier":"starter","status":"available","category":"Money"},
 {"key":"money_dashboard","name":"Revenue, expenses, net result and amounts owed","min_tier":"starter","status":"available","category":"Money"},
 {"key":"customer_records","name":"Customer and supplier records","min_tier":"starter","status":"available","category":"Customers"},
 {"key":"csv_import","name":"One-click CSV / Excel import","min_tier":"starter","status":"planned","category":"Import"},
 {"key":"ai_data_entry","name":"Gemini natural-language sales and expense entry","min_tier":"growth","status":"planned","category":"AI"},
 {"key":"receipt_ocr","name":"AI receipt photo extraction","min_tier":"growth","status":"planned","category":"AI"},
 {"key":"mpesa_bank_reconciliation","name":"M-Pesa and bank payment reconciliation","min_tier":"growth","status":"planned","category":"Money"},
 {"key":"email_invoice_delivery","name":"Invoice and receipt email delivery","min_tier":"starter","status":"planned","category":"Sharing"},
 {"key":"whatsapp_invoice_sharing","name":"WhatsApp-ready invoice sharing","min_tier":"starter","status":"planned","category":"Sharing"},
 {"key":"pos_sales","name":"Point of sale with stock deduction","min_tier":"growth","status":"planned","category":"Retail"},
 {"key":"low_stock_alerts","name":"Low-stock alerts and daily cash-up","min_tier":"growth","status":"planned","category":"Retail"},
 {"key":"lead_booking_pipeline","name":"Inquiry, quote, booking and payment pipeline","min_tier":"growth","status":"available","category":"Services"},
 {"key":"appointments_reminders","name":"Appointments and customer reminders","min_tier":"growth","status":"planned","category":"Services"},
 {"key":"order_delivery_tracking","name":"Order taking, packing and delivery tracking","min_tier":"growth","status":"available","category":"Distribution"},
 {"key":"whatsapp_notifications","name":"WhatsApp customer notifications","min_tier":"growth","status":"planned","category":"Sharing"},
 {"key":"ai_voice_entry","name":"Voice-to-business-entry assistant","min_tier":"scale","status":"planned","category":"AI"},
 {"key":"profit_reporting","name":"Plain-English profit and cash summaries","min_tier":"starter","status":"available","category":"Insights"},
]
FEATURE_BY_KEY = {item["key"]: item for item in FEATURES}
def tier_includes(plan_key, feature_key):
    plan = str(plan_key or "").strip().lower()
    feature = FEATURE_BY_KEY.get(str(feature_key or "").strip())
    return bool(plan in TIER_ORDER and feature and TIER_ORDER.index(plan) >= TIER_ORDER.index(feature["min_tier"]))
def features_for_tier(plan_key):
    return [{**deepcopy(item), "included": tier_includes(plan_key, item["key"])} for item in FEATURES]
