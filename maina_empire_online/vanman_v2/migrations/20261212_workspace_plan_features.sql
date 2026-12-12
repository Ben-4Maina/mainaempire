-- Owner-managed workspace-specific feature additions.
-- RLS is enabled with no client policies: only the authenticated application server
-- may read or modify these records after checking the Vanman platform owner identity.
create table if not exists public.v2_workspace_plan_features (
    id uuid primary key default gen_random_uuid(),
    workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
    product_key text not null check (product_key in ('crm','workflowgenius','commercepilot','supportbot','profitpilot')),
    feature_name text not null check (char_length(feature_name) between 3 and 180),
    granted_by uuid references auth.users(id) on delete set null,
    created_at timestamptz not null default now(),
    revoked_at timestamptz
);
create unique index if not exists v2_workspace_plan_features_active_unique
    on public.v2_workspace_plan_features(workspace_id, product_key, feature_name)
    where revoked_at is null;
create index if not exists v2_workspace_plan_features_workspace_idx
    on public.v2_workspace_plan_features(workspace_id, created_at desc);
alter table public.v2_workspace_plan_features enable row level security;
