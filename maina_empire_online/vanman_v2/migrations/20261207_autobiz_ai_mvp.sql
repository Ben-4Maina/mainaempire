-- AutoBiz AI MVP schema for Vanman V2
-- Workspace-owned appointments and follow-up tasks. RLS is mandatory.

create unique index if not exists v2_crm_contacts_id_workspace_uidx
  on public.v2_crm_contacts(id, workspace_id);

create table if not exists public.v2_autobiz_appointments (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
  contact_id uuid,
  created_by uuid not null references auth.users(id) on delete restrict,
  title text not null check (length(btrim(title)) between 2 and 180),
  description text not null default '' check (length(description) <= 3000),
  starts_at timestamptz not null,
  ends_at timestamptz,
  status text not null default 'scheduled'
    check (status in ('scheduled','completed','cancelled','no_show')),
  reminder_minutes integer not null default 30
    check (reminder_minutes between 0 and 10080),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint v2_autobiz_appointments_time_check
    check (ends_at is null or ends_at > starts_at),
  constraint v2_autobiz_appointments_contact_workspace_fkey
    foreign key (contact_id, workspace_id)
    references public.v2_crm_contacts(id, workspace_id)
);

create table if not exists public.v2_autobiz_tasks (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
  contact_id uuid,
  created_by uuid not null references auth.users(id) on delete restrict,
  title text not null check (length(btrim(title)) between 2 and 180),
  description text not null default '' check (length(description) <= 3000),
  due_at timestamptz,
  priority text not null default 'normal'
    check (priority in ('low','normal','high')),
  status text not null default 'open'
    check (status in ('open','completed','cancelled')),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint v2_autobiz_tasks_contact_workspace_fkey
    foreign key (contact_id, workspace_id)
    references public.v2_crm_contacts(id, workspace_id)
);

create index if not exists v2_autobiz_appointments_workspace_start_idx
  on public.v2_autobiz_appointments(workspace_id, starts_at);
create index if not exists v2_autobiz_appointments_workspace_status_start_idx
  on public.v2_autobiz_appointments(workspace_id, status, starts_at);
create index if not exists v2_autobiz_tasks_workspace_due_idx
  on public.v2_autobiz_tasks(workspace_id, due_at) where status='open';
create index if not exists v2_autobiz_tasks_workspace_status_idx
  on public.v2_autobiz_tasks(workspace_id, status);

alter table public.v2_autobiz_appointments enable row level security;
alter table public.v2_autobiz_tasks enable row level security;

drop policy if exists v2_autobiz_appointments_member_all
  on public.v2_autobiz_appointments;
create policy v2_autobiz_appointments_member_all
  on public.v2_autobiz_appointments for all to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_autobiz_appointments.workspace_id
      and m.user_id = (select auth.uid())
  ))
  with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_autobiz_appointments.workspace_id
      and m.user_id = (select auth.uid())
  ));

drop policy if exists v2_autobiz_tasks_member_all on public.v2_autobiz_tasks;
create policy v2_autobiz_tasks_member_all
  on public.v2_autobiz_tasks for all to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_autobiz_tasks.workspace_id
      and m.user_id = (select auth.uid())
  ))
  with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id = v2_autobiz_tasks.workspace_id
      and m.user_id = (select auth.uid())
  ));

revoke delete, truncate, references, trigger on public.v2_autobiz_appointments from authenticated;
revoke delete, truncate, references, trigger on public.v2_autobiz_tasks from authenticated;
grant select, insert, update on public.v2_autobiz_appointments to authenticated;
grant select, insert, update on public.v2_autobiz_tasks to authenticated;

drop policy if exists v2_audit_member_insert on public.v2_audit_events;
create policy v2_audit_member_insert on public.v2_audit_events
  for insert to authenticated
  with check (
    actor_id = (select auth.uid())
    and workspace_id is not null
    and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id = v2_audit_events.workspace_id
        and m.user_id = (select auth.uid())
    )
  );
revoke update, delete, truncate, references, trigger on public.v2_audit_events from authenticated;
grant insert on public.v2_audit_events to authenticated;
