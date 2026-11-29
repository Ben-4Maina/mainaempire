# Vanman rebrand and customer homepage review

## Changes included in PR #32

- Standardise the visible brand as **Vanman** across the public site, customer pages, administration views, customer email copy, sales outreach copy, and operational documentation.
- Remove the Staff / Admin sign-in button from the public homepage navigation.
- Keep a separate administrator entry at `/admin`; the homepage footer and customer sign-in page link to that route.
- Rate-limit administrator sign-in attempts and reject inactive accounts in the Flask-Login user loader.
- Route signed-in customers who visit `/` to their own customer workspace; route signed-in staff to the internal dashboard.
- Improve the customer workspace with request totals, open/completed counts, unread notifications, service requests, request progress/messages, quote/payment information, and profile editing.
- Add regression coverage for the separate admin entry and customer homepage redirect.

## Review scope

This is a focused source review of the Flask authentication and homepage routing, customer portal entry and template, public homepage, shared application templates, sales outreach copy, and related tests. It is not a certification that every module or business process across the entire application is defect-free.

## Required checks after merge and deployment

- Wait for the GitHub Actions test workflow and resolve any failures.
- Confirm the merged build deploys successfully on Render.
- Test a customer account through sign-in, root homepage redirect, request creation, notifications, profile update, and sign-out.
- Test administrator sign-in at `/admin` and verify staff/customer roles cannot access administrator-only pages.
- Separately verify Gemini, Gmail OAuth and M-Pesa with end-to-end tests.
- Complete backup/restore, privacy, security and production-readiness checks in `PRODUCTION_LAUNCH_GATE.md`.

No existing customer records, accounts, passwords, API credentials or payment records are modified by these changes.
