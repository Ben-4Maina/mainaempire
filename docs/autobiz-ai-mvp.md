# AutoBiz AI MVP

AutoBiz AI is the first Maina-AI product being piloted inside the existing Vanman V2 Flask application. It follows the uploaded AutoBiz brief: SME operations for shops, salons, agencies and service providers.

## First-release scope

- Reuse Vanman's workspace CRM contacts; do not duplicate customer records.
- Schedule appointments with optional contact, start/end time and reminder interval.
- Create follow-up tasks with optional due time, contact and priority.
- Show in-app reminders for appointment reminder windows and tasks due within 24 hours or overdue.
- Mark appointments complete/cancelled and tasks complete.
- Record important create/update actions in the workspace audit log.
- Display appointment/task counts and reminder counts.

## Deliberate exclusions

- No full accounting or tax system.
- No invoice creation or payment reconciliation in this first slice.
- No automatic email, SMS or WhatsApp delivery; reminders are shown inside AutoBiz AI only.
- No subscription price is published or activated.
- No AI-generated customer communication is sent automatically.
- No background worker or paid Render service is required.

## Security and data isolation

- Appointment and task rows carry a workspace_id.
- PostgreSQL RLS permits only authenticated workspace members to access their workspace rows.
- Optional contact links use a composite foreign key to ensure the contact belongs to the same workspace.
- Create and status-change actions write workspace audit events.
- Forms use the application's CSRF protection and validate dates, status, priority and field lengths.

## Time handling

The first release presents and accepts local appointment times in Africa/Nairobi (EAT, UTC+3) and stores them as timezone-aware UTC timestamps.

## Pilot acceptance checks

1. A workspace member can create a customer in CRM and see it in AutoBiz AI.
2. A workspace member can create an appointment linked to a same-workspace contact.
3. An appointment reminder appears during the configured reminder window.
4. A task due within 24 hours appears in reminders; overdue tasks are labelled.
5. A user can complete a task or appointment and the status persists.
6. A member of another workspace cannot read or mutate these records.
7. Audit rows are created for appointment/task creation and completion/status changes.
8. Existing Vanman CRM, login, dashboard and CyberShield routes continue to work.

## Release state

Database tables and RLS policies have been applied to the connected Supabase project. The application code is in the AutoBiz MVP pull request. Live route testing remains blocked until the existing Render-to-Supabase database password/connection problem is resolved. Do not describe the MVP as production-ready until the acceptance checks pass.
