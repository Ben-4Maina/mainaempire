"""Customer-facing catalogue and structured order forms for Vanman Maina-AI services."""
from io import BytesIO
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for, send_file
from app import (
    db, ServiceRequest, ServiceRequestEvent, CustomerNotification,
    current_customer, money, utcnow, ServiceQuote, AutomaticDeliveryJob,
)

automatic_services = Blueprint("automatic_services", __name__)

SERVICE_CATALOGUE = {
    "business-profile": {
        "name": "Business Profile",
        "price_kes": 2500,
        "summary": "A professionally structured, downloadable business profile draft, scoped for up to 3 pages after final formatting.",
        "delivery_mode": "automatic_draft",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("industry", "Industry and main products or services", True, 500),
            ("location", "Business location", True, 160),
            ("about", "Business background, history and strengths", True, 2000),
            ("audience", "Target customers", True, 800),
            ("contact", "Official contact details and website", False, 500),
        ],
    },
    "social-content": {
        "name": "Social Media Content",
        "price_kes": 3000,
        "summary": "12 captions and post ideas for one platform, arranged into a two-week content plan.",
        "delivery_mode": "automatic_draft",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("industry", "What does your business sell or provide?", True, 500),
            ("platform", "One platform (Instagram, Facebook, TikTok, etc.)", True, 120),
            ("audience", "Target customers", True, 500),
            ("offers", "Current offers, prices or calls to action (only verified details)", False, 1000),
            ("brand_tone", "Preferred brand tone", False, 160),
        ],
    },
    "marketing-strategy": {
        "name": "Marketing Strategy",
        "price_kes": 5000,
        "summary": "Target audience, recommended channels, a practical marketing plan and a 30-day action calendar.",
        "delivery_mode": "automatic_draft",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("industry", "Products or services and industry", True, 600),
            ("location", "Target location or market", True, 240),
            ("audience", "Current and desired customers", True, 800),
            ("goals", "Marketing goals and current challenges", True, 1600),
            ("budget", "Marketing budget, if known", False, 300),
            ("channels", "Current marketing channels", False, 500),
        ],
    },
    "automation-consultation": {
        "name": "Business Automation Consultation",
        "price_kes": 7500,
        "summary": "One consultation, workflow assessment and written recommendations. Implementation is separately quoted.",
        "delivery_mode": "human_consultation",
        "fields": [
            ("business_name", "Business name", True, 160),
            ("process", "Process you want to improve", True, 1200),
            ("current_steps", "How the process works today", True, 2000),
            ("tools", "Tools or software you currently use", False, 500),
            ("desired_result", "What should improve or become faster?", True, 1000),
            ("availability", "Preferred consultation days and times", True, 500),
        ],
    },
    "proposal-writing": {
        "name": "Proposal / Quotation Writing",
        "price_kes": 2500,
        "summary": "One formatted proposal or quotation document of up to 5 pages, prepared from customer-supplied information.",
        "delivery_mode": "automatic_draft",
        "fields": [
            ("business_name", "Business or organisation name", True, 160),
            ("recipient", "Who will receive the proposal or quotation?", True, 500),
            ("purpose", "Purpose and requested outcome", True, 1200),
            ("scope", "Products, services or work to include", True, 2000),
            ("pricing", "Prices and payment terms to include (provide confirmed figures)", False, 1200),
            ("timeline", "Proposed timeline", False, 500),
            ("contact", "Official contact details", False, 500),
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
            budget_kes=service["price_kes"],
        )
        item.reference_code = "VM-" + utcnow().strftime("%y%m%d") + "-" + __import__("secrets").token_hex(3).upper()
        db.session.add(item)
        db.session.flush()
        db.session.add(ServiceRequestEvent(
            request_id=item.id, actor_type="SYSTEM", visibility="CUSTOMER",
            message="Your " + service["name"] + " request was received. Listed price: KSh " + str(service["price_kes"]) + ". Vanman will confirm scope and the 50% deposit instructions before work begins.",
            new_status="RECEIVED",
        ))
        db.session.add(CustomerNotification(
            customer_id=account.id, request_id=item.id,
            event_key="catalogue-request-" + str(item.id),
            title="Service request received",
            message="We received your " + service["name"] + " request (" + item.reference_code + "). Listed price: KSh " + format(service["price_kes"]) + ". Check your dashboard for confirmation and payment instructions.",
        ))
        db.session.commit()
        flash("Your " + service["name"] + " request was submitted at the listed price of KSh " + format(service["price_kes"]) + ". Reference: " + item.reference_code, "success")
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
