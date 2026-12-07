-- Shared workspace-isolated records for the nine new Vanman SaaS MVPs.
create table if not exists public.v2_suite_records (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id) on delete restrict,
  product_key text not null check (product_key in (
    'supportbot','leadgenius','profitpilot','hireflow','estateflow',
    'commercepilot','marketflow','eduflow','workflowgenius'
  )),
  record_type text not null,
  title text not null check (char_length(title) between 2 and 180),
  details text not null default '',
  amount_kes numeric(14,2),
  due_at date,
  status text not null default 'open' check (status in ('open','in_progress','completed','cancelled')),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists v2_suite_records_workspace_product_created_idx
  on public.v2_suite_records(workspace_id, product_key, created_at desc);
create index if not exists v2_suite_records_workspace_due_idx
  on public.v2_suite_records(workspace_id, due_at) where due_at is not null;
alter table public.v2_suite_records enable row level security;
drop policy if exists v2_suite_records_member_select on public.v2_suite_records;
create policy v2_suite_records_member_select on public.v2_suite_records
  for select to authenticated using (
    exists (select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_suite_records.workspace_id and m.user_id=auth.uid())
  );
drop policy if exists v2_suite_records_member_insert on public.v2_suite_records;
create policy v2_suite_records_member_insert on public.v2_suite_records
  for insert to authenticated with check (
    created_by=auth.uid() and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_suite_records.workspace_id and m.user_id=auth.uid()
    )
  );
grant select, insert on public.v2_suite_records to authenticated;
revoke update, delete, truncate, references, trigger on public.v2_suite_records from authenticated;
