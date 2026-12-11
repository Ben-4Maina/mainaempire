-- Restore the intended writer path for the five focus products without
-- allowing read-only viewers to mutate records or tenants to cross boundaries.

-- Product suite records: members may read; owners/admins/members may insert
-- and update; no customer-facing delete permission.
drop policy if exists v2_suite_records_member_insert on public.v2_suite_records;
create policy v2_suite_records_member_insert on public.v2_suite_records
  for insert to authenticated with check (
    created_by=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_suite_records.workspace_id
        and m.user_id=(select auth.uid())
        and m.role in ('owner','admin','member')
    )
  );
drop policy if exists v2_suite_records_member_update on public.v2_suite_records;
create policy v2_suite_records_member_update on public.v2_suite_records
  for update to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_suite_records.workspace_id
      and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ))
  with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_suite_records.workspace_id
      and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_suite_records to authenticated;
revoke delete, truncate, references, trigger on public.v2_suite_records from authenticated;

-- CRM contacts: keep read access for all members, but only writers can create
-- and update their own contact rows.
drop policy if exists v2_contacts_member_all on public.v2_crm_contacts;
drop policy if exists v2_contacts_member_select on public.v2_crm_contacts;
create policy v2_contacts_member_select on public.v2_crm_contacts
  for select to authenticated using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_contacts.workspace_id
      and m.user_id=(select auth.uid())
  ));
create policy v2_contacts_writer_insert on public.v2_crm_contacts
  for insert to authenticated with check (
    owner_id=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_crm_contacts.workspace_id
        and m.user_id=(select auth.uid()) and m.role in ('owner','admin','member')
    )
  );
create policy v2_contacts_writer_update on public.v2_crm_contacts
  for update to authenticated
  using (owner_id=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_contacts.workspace_id
      and m.user_id=(select auth.uid()) and m.role in ('owner','admin','member')
  ))
  with check (owner_id=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_contacts.workspace_id
      and m.user_id=(select auth.uid()) and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_crm_contacts to authenticated;
revoke delete, truncate, references, trigger on public.v2_crm_contacts from authenticated;

-- CRM deals: workspace readers can view; workspace writers can add or change.
drop policy if exists v2_deals_member_all on public.v2_crm_deals;
create policy v2_deals_member_select on public.v2_crm_deals
  for select to authenticated using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_deals.workspace_id and m.user_id=(select auth.uid())
  ));
create policy v2_deals_writer_insert on public.v2_crm_deals
  for insert to authenticated with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_deals.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
create policy v2_deals_writer_update on public.v2_crm_deals
  for update to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_deals.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ))
  with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_crm_deals.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_crm_deals to authenticated;
revoke delete, truncate, references, trigger on public.v2_crm_deals from authenticated;

-- CRM follow-ups and appointments: only workspace writers can create or
-- update them, while viewers retain read-only access.
drop policy if exists v2_autobiz_tasks_member_all on public.v2_autobiz_tasks;
create policy v2_autobiz_tasks_member_select on public.v2_autobiz_tasks
  for select to authenticated using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_tasks.workspace_id and m.user_id=(select auth.uid())
  ));
create policy v2_autobiz_tasks_writer_insert on public.v2_autobiz_tasks
  for insert to authenticated with check (
    created_by=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_autobiz_tasks.workspace_id and m.user_id=(select auth.uid())
        and m.role in ('owner','admin','member')
    )
  );
create policy v2_autobiz_tasks_writer_update on public.v2_autobiz_tasks
  for update to authenticated
  using (created_by=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_tasks.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ))
  with check (created_by=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_tasks.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_autobiz_tasks to authenticated;
revoke delete, truncate, references, trigger on public.v2_autobiz_tasks from authenticated;

drop policy if exists v2_autobiz_appointments_member_all on public.v2_autobiz_appointments;
create policy v2_autobiz_appointments_member_select on public.v2_autobiz_appointments
  for select to authenticated using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_appointments.workspace_id and m.user_id=(select auth.uid())
  ));
create policy v2_autobiz_appointments_writer_insert on public.v2_autobiz_appointments
  for insert to authenticated with check (
    created_by=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_autobiz_appointments.workspace_id and m.user_id=(select auth.uid())
        and m.role in ('owner','admin','member')
    )
  );
create policy v2_autobiz_appointments_writer_update on public.v2_autobiz_appointments
  for update to authenticated
  using (created_by=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_appointments.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ))
  with check (created_by=(select auth.uid()) and exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_autobiz_appointments.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_autobiz_appointments to authenticated;
revoke delete, truncate, references, trigger on public.v2_autobiz_appointments from authenticated;

-- Support tickets: viewers can read; writers can create and update.
drop policy if exists v2_tickets_member_all on public.v2_desk_tickets;
create policy v2_tickets_member_select on public.v2_desk_tickets
  for select to authenticated using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_desk_tickets.workspace_id and m.user_id=(select auth.uid())
  ));
create policy v2_tickets_writer_insert on public.v2_desk_tickets
  for insert to authenticated with check (
    created_by=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_desk_tickets.workspace_id and m.user_id=(select auth.uid())
        and m.role in ('owner','admin','member')
    )
  );
create policy v2_tickets_writer_update on public.v2_desk_tickets
  for update to authenticated
  using (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_desk_tickets.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ))
  with check (exists (
    select 1 from public.v2_workspace_members m
    where m.workspace_id=v2_desk_tickets.workspace_id and m.user_id=(select auth.uid())
      and m.role in ('owner','admin','member')
  ));
grant select, insert, update on public.v2_desk_tickets to authenticated;
revoke delete, truncate, references, trigger on public.v2_desk_tickets from authenticated;

-- Only writers may create audit events; events remain immutable to clients.
drop policy if exists v2_audit_member_insert on public.v2_audit_events;
create policy v2_audit_member_insert on public.v2_audit_events
  for insert to authenticated with check (
    actor_id=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_audit_events.workspace_id
        and m.user_id=(select auth.uid()) and m.role in ('owner','admin','member')
    )
  );
revoke update, delete, truncate, references, trigger on public.v2_audit_events from authenticated;
grant insert on public.v2_audit_events to authenticated;
