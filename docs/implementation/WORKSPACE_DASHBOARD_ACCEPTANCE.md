# Central workspace dashboard — acceptance contract

## Customer experience
- After sign-in, show a workspace overview with business identity, current workspace, useful shortcuts, recent activity and actionable tasks.
- Keep primary navigation in a collapsible left sidebar on desktop and an accessible drawer/menu on small screens.
- Every navigation item opens its own page/dashboard, not a dead link or generic placeholder.
- Show active navigation, breadcrumbs, page title, help text and a clear route back to workspace home.
- Support keyboard navigation, visible focus, semantic headings and accessible labels.

## Dashboard data
- Metrics and activity must come from the authenticated workspace's persisted records.
- If a data source is unavailable or empty, show an explicit empty/unavailable state; never fabricate numbers, customers, revenue or charts.
- Loading, error, permission-denied and empty states must be visually distinct.
- Keep private pages out of public navigation and enforce access on the server, not only in the UI.

## Acceptance tests
- Every registered customer page resolves to its own dashboard route.
- Sidebar links preserve the selected workspace and enforce role permissions.
- Direct URL access receives the same authorization checks as navigation clicks.
- Unknown and unauthorized routes return safe responses.
- Responsive tests cover narrow phone, tablet and desktop widths.
- Dashboard queries are workspace-scoped and do not leak cross-tenant data.

## Out of scope
This document defines expected behaviour; it does not add live metrics or claim every catalogue page is a complete business workflow.