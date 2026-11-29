# PR #32 — Vanman rebrand and application review

## Completed in this change

- Rebranded visible application copy, page titles, navigation, customer-facing messages, and sales outreach copy from Maina Empire to Vanman.
- Added a Vanman-branded SVG emblem and switched the public homepage to it.
- Removed the Staff / Admin sign-in button from the public homepage navigation.
- Added a dedicated administrator entry URL at `/admin/login`; the homepage footer exposes a discreet Team access link.
- Changed the root homepage routing so authenticated customers return to their own customer workspace and authenticated staff return to the staff dashboard.
- Improved the customer workspace with request summary counts, notifications, service request creation, progress/messages, quote/payment information, and profile editing.
- Added regression tests for public branding, the dedicated admin URL, and customer homepage routing.
- Updated the platform README and production launch gate naming.

## Review scope

This is a focused source-level review of the Flask entry routes, customer account flow, admin sign-in entry point, public and customer templates, shared operations navigation, sales outreach copy, and the related regression tests. It does not certify every business rule or external integration in the whole platform.

## Still requires verification after merge and deployment

- Run the full automated test suite and resolve any failures.
- Confirm Render deploys the merged commit successfully.
- Test customer login, homepage redirect, service request submission, notifications, profile editing, and sign-out in the live site.
- Test administrator sign-in through `/admin/login` and verify non-admin accounts cannot access admin-only routes.
- Confirm Gmail OAuth, Gemini AI, and M-Pesa sandbox/production workflows independently.
- Complete database backup/restore, privacy, security, and production-readiness checks from the launch gate.

No customer records, administrator accounts, passwords, API credentials, or payment data are changed by this rebrand.
