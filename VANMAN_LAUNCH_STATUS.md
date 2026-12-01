# Vanman Launch Status

**Status:** Soft launch / enquiry-led launch  
**Last updated:** 1 December 2026

## Public launch

Vanman is opening for enquiries through its live website:

- Website: https://mainaepire.onrender.com
- Contact email: vanmanltd052@gmail.com

This is an enquiry-led soft launch. It is not a declaration that every integration or automated workflow is production-ready.

## Services announced for the initial launch

The initial service offer is focused on work that can be scoped, quoted, and delivered with human oversight:

1. AI-powered business solutions and business automation.
2. AI-assisted customer support workflows.
3. Business research and marketing support.

Each engagement must be reviewed and agreed with the customer before work begins. Do not advertise unverified outcomes, fabricated testimonials, or capabilities that cannot currently be delivered.

## Operating process during the soft launch

1. Receive enquiries through the website or published contact channels.
2. Record the prospect's contact details and stated business need.
3. Confirm scope, deliverables, timeline, and price in writing.
4. Accept payment only through a payment method that has been independently verified as received.
5. Deliver the agreed work with human review of AI-generated output.
6. Ask for feedback and permission before publishing any testimonial or case study.

Until production payment integration is verified, payment and fulfilment must be handled manually and carefully. A payment screenshot alone is not proof of receipt.

## Features and integrations requiring further verification

The following must not be represented as fully production-ready until end-to-end checks pass:

- **Gmail OAuth and email delivery:** Google OAuth redirect/client configuration remains unresolved. Customer verification emails and automated email campaigns must not be assumed to work.
- **M-Pesa production payments:** Confirm live credentials, Safaricom approval, transaction receipt, callbacks, reconciliation, and refunds before relying on production payments. Sandbox success is not production verification.
- **Automated service fulfilment:** Verify the complete order-to-delivery flow with real test cases, failure handling, and audit records before promising one-click automatic fulfilment.
- **Database backup and restore:** Complete and document a successful backup and restore test.
- **Monitoring and reliability:** Verify production health, error reporting, resource use, and admin-only access to operational monitoring.
- **Customer account verification:** Keep email verification and access controls enabled; verify registration, verification, resend, login, and admin-session isolation after email delivery is configured.

## Launch safeguards

- Keep admin access separate from customer access.
- Do not expose secrets, OAuth tokens, payment credentials, or private customer data in logs or public pages.
- Respect consent and opt-out requests; avoid unsolicited bulk email.
- Collect only customer information needed to provide the requested service.
- Manually review AI-generated material before delivering it to customers.
- Pause any workflow that cannot safely complete or be verified.

## Planned follow-up work

The soft launch can proceed for enquiries and manually deliverable work while the remaining production checks are completed. The follow-up work should prioritize:

1. Resolve Google OAuth and verify email delivery.
2. Complete M-Pesa production verification.
3. Test service fulfilment end to end.
4. Test database backup and restore.
5. Complete security, customer-journey, monitoring, and performance checks.

## Acceptance criteria for declaring full production readiness

Full production readiness should be declared only when the above integrations and safeguards have passing, repeatable end-to-end tests in the deployed environment, with no unresolved critical failures. Merging code or seeing a success message in the interface alone is not sufficient evidence.
