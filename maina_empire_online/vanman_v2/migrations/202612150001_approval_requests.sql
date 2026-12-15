-- Workspace-scoped approval queue required by /app/approvals.
-- Additive only: this creates the missing table and does not alter existing business records.
begin;

create table if not exists public.v2_approval_requests (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
  action_type text not null check (action_type = any (array[
    'payment_refund','payout','production_migration','customer_bulk_message',
    'account_suspend','data_export','destructive_delete','publish_campaign',
    'marketplace_listing_publish'
  ]::text[])),
  payload jsonb not null default '{}'::jsonb
    check (jsonb_typeof(payload) = 'object' and octet_length(payload::text) <= 16384),
  requested_by text not null check (length(btrim(requested_by)) between 1 and 160),
  idempotency_key text not null check (length(btrim(idempotency_key)) between 1 and 180),
  status text not null default 'pending'
    check (status = any (array['pending','approved','rejected','expired']::text[])),
  expires_at timestamptz not null default (now() + interval '24 hours'),
  reviewed_by text,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint v2_approval_requests_review_state_check check (
    (status = 'pending' and reviewed_at is null and reviewed_by is null)
    or (status <> 'pending' and reviewed_at is not null and reviewed_by is not null)
  ),
  constraint v2_approval_requests_workspace_idempotency_key
    unique (workspace_id, idempotency_key)
);

create index if not exists v2_approval_requests_workspace_status_created_idx
  on public.v2_approval_requests(workspace_id, status, created_at desc);
create index if not exists v2_approval_requests_expiry_pending_idx
  on public.v2_approval_requests(expires_at)
  where status = 'pending';

alter table public.v2_approval_requests enable row level security;

drop policy if exists v2_approval_requests_member_select
  on public.v2_approval_requests;
create policy v2_approval_requests_member_select
  on public.v2_approval_requests for select to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_approval_requests.workspace_id
      and m.user_id = (select auth.uid())
  ));

drop policy if exists v2_approval_requests_member_insert
  on public.v2_approval_requests;
create policy v2_approval_requests_member_insert
  on public.v2_approval_requests for insert to authenticated
  with check (
    status = 'pending'
    and reviewed_by is null
    and reviewed_at is null
    and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id = v2_approval_requests.workspace_id
        and m.user_id = (select auth.uid())
    )
    and requested_by = (select auth.uid())::text
  );

drop policy if exists v2_approval_requests_admin_update
  on public.v2_approval_requests;
create policy v2_approval_requests_admin_update
  on public.v2_approval_requests for update to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_approval_requests.workspace_id
      and m.user_id = (select auth.uid())
      and m.role in ('owner','admin')
  ))
  with check (
    status in ('approved','rejected')
    and reviewed_by = (select auth.uid())::text
    and reviewed_at is not null
    and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id = v2_approval_requests.workspace_id
        and m.user_id = (select auth.uid())
        and m.role in ('owner','admin')
    )
  );

revoke all on public.v2_approval_requests from anon;
revoke delete, truncate, references, trigger on public.v2_approval_requests from authenticated;
grant select, insert on public.v2_approval_requests to authenticated;
grant update (status, reviewed_by, reviewed_at) on public.v2_approval_requests to authenticated;

commit;
