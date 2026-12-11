-- Supports workspace-scoped joins and foreign-key checks for the private email outbox.
-- RLS remains enabled with no client-facing policies; backend access remains service-only.
create index if not exists v2_email_outbox_workspace_id_idx
    on public.v2_email_outbox (workspace_id);
