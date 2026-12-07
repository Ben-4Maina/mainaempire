-- Harden and catalogue the ten Vanman SaaS products.
-- Keep all new prices unset until the owner approves commercial pricing.

create index if not exists v2_suite_records_created_by_idx
  on public.v2_suite_records(created_by);
create index if not exists v2_autobiz_appointments_contact_workspace_idx
  on public.v2_autobiz_appointments(contact_id, workspace_id);
create index if not exists v2_autobiz_appointments_created_by_idx
  on public.v2_autobiz_appointments(created_by);
create index if not exists v2_autobiz_tasks_contact_workspace_idx
  on public.v2_autobiz_tasks(contact_id, workspace_id);
create index if not exists v2_autobiz_tasks_created_by_idx
  on public.v2_autobiz_tasks(created_by);
create index if not exists v2_cybershield_domains_created_by_idx
  on public.v2_cybershield_domains(created_by);
create index if not exists v2_cybershield_scans_domain_workspace_idx
  on public.v2_cybershield_scans(domain_id, workspace_id);

drop policy if exists v2_suite_records_member_select on public.v2_suite_records;
create policy v2_suite_records_member_select on public.v2_suite_records
  for select to authenticated using (
    exists (select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_suite_records.workspace_id
        and m.user_id=(select auth.uid()))
  );
drop policy if exists v2_suite_records_member_insert on public.v2_suite_records;
create policy v2_suite_records_member_insert on public.v2_suite_records
  for insert to authenticated with check (
    created_by=(select auth.uid()) and exists (
      select 1 from public.v2_workspace_members m
      where m.workspace_id=v2_suite_records.workspace_id
        and m.user_id=(select auth.uid())
    )
  );

insert into public.v2_products
  (slug, name, category, summary, description, price_kes, billing_model, delivery_mode, active, display_order)
values
  ('autobiz-ai','AutoBiz AI','Business Operations','Customers, appointments, tasks and follow-ups for SMEs.','Early MVP: workspace-based customer operations, appointment scheduling and follow-up tracking.',null,'contact_sales','workspace',true,20),
  ('supportbot-ai','SupportBot AI','AI Customer Support','Organise support knowledge, tickets and human handoffs.','Early MVP: private knowledge records and support workflow tracking. AI answers and public chat are not enabled.',null,'contact_sales','workspace',21),
  ('leadgenius-ai','LeadGenius AI','Sales Prospecting','Track prospects, qualification and follow-up actions.','Early MVP: prospect records and sales follow-up tracking. No scraping or unsolicited outreach.',null,'contact_sales','workspace',22),
  ('profitpilot-ai','ProfitPilot AI','Financial Visibility','Record income, expenses and cash-flow assumptions.','Early MVP: management tracking only; not accounting, tax, audit, lending or investment advice.',null,'contact_sales','workspace',23),
  ('hireflow-ai','HireFlow AI','Recruitment Management','Organise vacancies, candidates and interview stages.','Early MVP: recruitment pipeline records; hiring decisions remain with humans.',null,'contact_sales','workspace',24),
  ('estateflow-ai','EstateFlow AI','Property Management','Track properties, tenancies and maintenance requests.','Early MVP: property operations records; no rent custody or transfers.',null,'contact_sales','workspace',25),
  ('commercepilot-ai','CommercePilot AI','E-commerce Operations','Organise products, stock movements and store orders.','Early MVP: record-based stock tracking; no live storefront or transaction-safe inventory reservation.',null,'contact_sales','workspace',26),
  ('marketflow-ai','MarketFlow AI','Marketing Operations','Plan campaigns, content drafts and approvals.','Early MVP: campaign planning and draft records; publishing requires human approval.',null,'contact_sales','workspace',27),
  ('eduflow-ai','EduFlow AI','Education Administration','Organise classes, attendance and fee ledger notes.','Early MVP: administrative records. Minimise learner data and apply strict access controls.',null,'contact_sales','workspace',28),
  ('workflowgenius-ai','WorkflowGenius AI','Workflow Automation','Document workflow templates, runs and approval steps.','Early MVP: workflow documentation only; does not execute arbitrary code or third-party actions.',null,'contact_sales','workspace',29)
on conflict (slug) do nothing;
