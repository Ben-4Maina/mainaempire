# AI assistant, team management and responsive experience — acceptance contract

## AI assistance
- Use Gemini as the configured AI provider; do not add OpenAI or alternate provider dependencies.
- AI tools assist with drafting, summarising, classifying and proposing actions.
- Require explicit human confirmation before sending external messages, changing billing, deleting records or triggering consequential workflows.
- Clearly label generated suggestions and preserve the source records used for summaries.
- Handle provider timeouts/rate limits safely; do not fabricate successful output.

## Team management
- Workspace owner/admin can invite, suspend and remove members subject to role policy.
- Roles include owner, admin, member and viewer with least-privilege permissions.
- Invitation tokens are single-use, expiring and bound to the intended workspace and email.
- Revoked members lose access immediately; sessions and API credentials are checked against current membership.
- Every role or membership change is audited.

## Responsive and accessible experience
- Design for phone, tablet, laptop and desktop widths.
- Sidebar collapses to an accessible menu on small screens.
- Tables scroll or reflow without hiding critical actions.
- Forms use readable labels, helpful validation and touch-friendly controls.
- Maintain consistent dark Vanman styling, contrast, focus indicators and semantic structure.

## Acceptance tests
- Gemini provider configuration is respected; no alternate provider is silently selected.
- AI actions that affect external systems require approval.
- Team role matrix is tested for every protected route and API.
- Removed members cannot continue using stale sessions or tokens.
- UI smoke tests cover common mobile/tablet/desktop breakpoints.
- No secrets, private workspace data or hidden admin controls are exposed to customers.

## Out of scope
This specification does not enable new AI actions, change production permissions or claim all product screens are fully responsive.