"""Customer-facing catalogue and structured order forms for Vanman Maina-AI services."""
from io import BytesIO
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for, send_file
from app import (
    db, ServiceRequest, ServiceRequestEvent, CustomerNotification,
    current_customer, money, utcnow, ServiceQuote, AutomaticDeliveryJob,
)

automatic_services = Blueprint("automatic_services", __name__)

SERVICE_CATALOGUE = {
    "business-assessment": {
        "name": "AI Business Assessment",
        "summary": "A structured assessment of your business, opportunities and practical improvement priorities.",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("industry", "Industry", True, 120),
            ("location", "Business location", False, 160),
            ("business_stage", "Business stage and size", True, 240),
            ("challenges", "Main business challenges and goals", True, 2000),
        ],
    },
    "social-content": {
        "name": "Social Media Content Package",
        "summary": "A seven-day content plan with platform-specific ideas, captions and promotional messages.",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("industry", "What does your business sell or provide?", True, 500),
            ("platforms", "Platforms (e.g. Instagram, Facebook, TikTok)", True, 240),
            ("audience", "Target customers", True, 500),
            ("promotion", "Current offer, campaign or call to action", False, 1000),
            ("brand_tone", "Preferred brand tone", False, 160),
        ],
    },
    "business-research": {
        "name": "Business Research Report",
        "summary": "A structured research report that distinguishes sourced facts from assumptions and information needing verification.",
        "fields": [
            ("research_topic", "Research question or topic", True, 1000),
            ("market", "Country, town or market to cover", True, 240),
            ("purpose", "How will you use this research?", True, 500),
            ("scope", "Specific questions to answer", True, 2000),
            ("sources", "Any preferred sources or links", False, 1000),
        ],
    },
    "customer-faq": {
        "name": "Customer Support FAQ Package",
        "summary": "Frequently asked questions and ready-to-use customer response templates based on your business information.",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("products", "Products or services", True, 1200),
            ("policies", "Prices, opening hours, delivery and return policies", True, 2000),
            ("questions", "Common customer questions", True, 2000),
            ("contact", "Official customer contact details to include", False, 500),
        ],
    },
    "automation-plan": {
        "name": "Business Automation Plan",
        "summary": "A practical workflow and implementation plan for a repetitive business process.",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("process", "Process you want to improve", True, 1200),
            ("current_steps", "How the process works today", True, 2000),
            ("tools", "Tools or software you currently use", False, 500),
            ("desired_result", "What should improve or become faster?", True, 1000),
        ],
    },
}


@automatic_services.get("/portal/services")
def service_catalogue():
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    return render_template("service_catalogue.html", services=SERVICE_CATALOGUE)


@automatic_services.route("/portal/services/<slug>", methods=["GET", "POST"])
def service_order_form(slug):
    account = current_customer()
    if not account:
        return redirect(url_for("portal_login"))
    service = SERVICE_CATALOGUE.get(slug)
    if service is None:
        abort(404)

    if request.method == "POST":
        answers = []
        missing = []
        for key, label, required, max_length in service["fields"]:
            value = request.form.get(key, "").strip()
            if required and not value:
                missing.append(label)
            if len(value) > max_length:
                flash(label + " is too long.", "error")
                return render_template("service_order_form.html", service=service, slug=slug)
            if value:
                answers.append(label + ": " + value)
        if missing:
            flash("Please complete: " + ", ".join(missing), "error")
            return render_template("service_order_form.html", service=service, slug=slug)

        description = "CUSTOMER REQUIREMENTS\n" + "\n\n".join(answers)
        item = ServiceRequest(
            customer_id=account.id,
            division="Maina-AI",
            service=service["name"],
            description=description,
            budget_kes=0,
        )
        item.reference_code = "VM-" + utcnow().strftime("%y%m%d") + "-" + __import__("secrets").token_hex(3).upper()
        db.session.add(item)
        db.session.flush()
        db.session.add(ServiceRequestEvent(
            request_id=item.id, actor_type="SYSTEM", visibility="CUSTOMER",
            message="Your " + service["name"] + " request was received. Vanman will confirm the price and payment instructions before paid work begins.",
            new_status="RECEIVED",
        ))
        db.session.add(CustomerNotification(
            customer_id=account.id, request_id=item.id,
            event_key="catalogue-request-" + str(item.id),
            title="Service request received",
            message="We received your " + service["name"] + " request (" + item.reference_code + "). Check your dashboard for the quotation and next steps.",
        ))
        db.session.commit()
        flash("Your " + service["name"] + " request was submitted. Reference: " + item.reference_code, "success")
        return redirect(url_for("customer_portal"))

    return render_template("service_order_form.html", service=service, slug=slug)



@automatic_services.get("/portal/requests/<int:request_id>/download")
def download_deliverable(request_id):
    """Stream a generated deliverable only to its owning customer or an admin."""
    account = current_customer()
    from flask_login import current_user
    from app import ServiceRequest, User

    item = db.get_or_404(ServiceRequest, request_id)
    is_admin = bool(current_user.is_authenticated and current_user.role == "admin")
    if not is_admin and (not account or item.customer_id != account.id):
        abort(404)
    quote = ServiceQuote.query.filter_by(request_id=item.id).first()
    job = AutomaticDeliveryJob.query.filter_by(request_id=item.id).first()
    if not quote or quote.status != "PAID" or not job or job.status != "GENERATED" or not job.output_text:
        abort(404)
    content = ("# " + item.service + "\n\nOrder reference: " + (item.reference_code or str(item.id))
               + "\n\n" + job.output_text).encode("utf-8")
    return send_file(
        BytesIO(content),
        mimetype="text/markdown; charset=utf-8",
        as_attachment=True,
        download_name="vanman-" + str(item.id) + "-deliverable.md",
        max_age=0,
    )
