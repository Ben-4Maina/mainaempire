-- Human-in-the-loop gate for sensitive automation.
-- Server-side database access only; no browser role can read or mutate approvals.
create table if not exists public.v2_approval_requests (
    id uuid primary key default gen_random_uuid(),
    workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
    action_type text not null check (action_type = any (array[
        'payment_refund','payout','production_migration','customer_bulk_message',
        'account_suspend','data_export','destructive_delete','publish_campaign',
        'marketplace_listing_publish'
    ]::text[])),
    payload jsonb not null check (jsonb_typeof(payload) = 'object'),
    requested_by text not null check (length(trim(requested_by)) between 1 and 160),
    idempotency_key text not null check (length(trim(idempotency_key)) between 1 and 180),
    status text not null default 'pending'
        check (status in ('pending','approved','rejected')),
    reviewed_by text,
    reviewed_at timestamptz,
    expires_at timestamptz not null,
    created_at timestamptz not null default now(),
    constraint v2_approval_requests_review_consistency check (
        (status = 'pending' and reviewed_by is null and reviewed_at is null)
        or (status in ('approved','rejected') and reviewed_by is not null and reviewed_at is not null)
    ),
    unique (workspace_id, idempotency_key)
);
create index if not exists v2_approval_requests_workspace_status_idx
    on public.v2_approval_requests(workspace_id, status, created_at desc);
alter table public.v2_approval_requests enable row level security;
revoke all on table public.v2_approval_requests from anon, authenticated, service_role;
