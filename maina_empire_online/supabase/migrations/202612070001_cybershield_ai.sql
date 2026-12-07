-- CyberShield AI: workspace-isolated records in the existing Vanman Supabase project.
create table if not exists public.v2_cybershield_domains (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
 created_by uuid not null references auth.users(id) on delete cascade,
 domain text not null, verification_token text not null,
 verified boolean not null default false, verified_at timestamptz,
 created_at timestamptz not null default now(),
 unique(workspace_id,domain), unique(id,workspace_id)
);
create table if not exists public.v2_cybershield_scans (
 id uuid primary key default gen_random_uuid(),
 workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
 domain_id uuid not null, score integer not null check(score between 0 and 100),
 findings jsonb not null default '[]'::jsonb, created_at timestamptz not null default now(),
 foreign key(domain_id,workspace_id) references public.v2_cybershield_domains(id,workspace_id) on delete cascade
);
create index if not exists v2_cybershield_domains_workspace_created on public.v2_cybershield_domains(workspace_id,created_at desc);
create index if not exists v2_cybershield_scans_workspace_created on public.v2_cybershield_scans(workspace_id,created_at desc);
alter table public.v2_cybershield_domains enable row level security;
alter table public.v2_cybershield_scans enable row level security;
grant select,insert,update,delete on public.v2_cybershield_domains to authenticated;
grant select,insert,update,delete on public.v2_cybershield_scans to authenticated;
drop policy if exists cybershield_domains_workspace_member on public.v2_cybershield_domains;
create policy cybershield_domains_workspace_member on public.v2_cybershield_domains for all to authenticated
using (exists(select 1 from public.v2_workspace_members m where m.workspace_id=v2_cybershield_domains.workspace_id and m.user_id=(select auth.uid())))
with check (exists(select 1 from public.v2_workspace_members m where m.workspace_id=v2_cybershield_domains.workspace_id and m.user_id=(select auth.uid())));
drop policy if exists cybershield_scans_workspace_member on public.v2_cybershield_scans;
create policy cybershield_scans_workspace_member on public.v2_cybershield_scans for all to authenticated
using (exists(select 1 from public.v2_workspace_members m where m.workspace_id=v2_cybershield_scans.workspace_id and m.user_id=(select auth.uid())))
with check (exists(select 1 from public.v2_workspace_members m where m.workspace_id=v2_cybershield_scans.workspace_id and m.user_id=(select auth.uid())));
