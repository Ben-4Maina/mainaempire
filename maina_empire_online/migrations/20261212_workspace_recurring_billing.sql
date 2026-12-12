-- Workspace-level recurring subscription billing, separate from per-product entitlements.
create table if not exists public.v2_workspace_billing_subscriptions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null unique references public.v2_workspaces(id) on delete cascade,
  plan_key text not null check (plan_key in ('starter','growth','scale')),
  status text not null default 'pending' check (status in ('pending','active','past_due','non_renewing','cancelled','expired')),
  amount_kes numeric(12,2) not null check (amount_kes > 0),
  currency text not null default 'KES' check (currency='KES'),
  customer_email text not null,
  paystack_customer_code text,
  paystack_subscription_code text,
  current_period_start timestamptz,
  current_period_end timestamptz,
  grace_ends_at timestamptz,
  cancel_at_period_end boolean not null default false,
  last_invoice_code text,
  last_payment_reference text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists v2_workspace_billing_subscription_code_uq
  on public.v2_workspace_billing_subscriptions(paystack_subscription_code)
  where paystack_subscription_code is not null;
create index if not exists v2_workspace_billing_status_end_idx
  on public.v2_workspace_billing_subscriptions(status,current_period_end);

create table if not exists public.v2_workspace_billing_checkouts (
  id uuid primary key default gen_random_uuid(),
  provider_reference text not null unique,
  workspace_id uuid not null references public.v2_workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  plan_key text not null check (plan_key in ('starter','growth','scale')),
  amount_kes numeric(12,2) not null check (amount_kes > 0),
  currency text not null default 'KES' check (currency='KES'),
  status text not null default 'initiated' check (status in ('initiated','pending','paid','failed','expired')),
  customer_email text not null,
  paystack_plan_code text not null,
  authorization_url text,
  paid_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists v2_workspace_billing_checkouts_workspace_created_idx
  on public.v2_workspace_billing_checkouts(workspace_id,created_at desc);

alter table public.v2_workspace_billing_subscriptions enable row level security;
alter table public.v2_workspace_billing_checkouts enable row level security;
revoke all on public.v2_workspace_billing_subscriptions from anon, authenticated;
revoke all on public.v2_workspace_billing_checkouts from anon, authenticated;
