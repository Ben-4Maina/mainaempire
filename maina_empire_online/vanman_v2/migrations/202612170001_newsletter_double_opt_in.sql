-- Public marketing subscribers are isolated from workspace/customer records.
create table if not exists public.v2_newsletter_subscribers (
  id uuid primary key default gen_random_uuid(),
  email text not null unique check (email = lower(btrim(email))),
  business_name varchar(160) not null,
  industry varchar(100) not null,
  status varchar(20) not null default 'pending'
    check (status in ('pending','confirmed','unsubscribed')),
  consent_at timestamptz not null,
  consent_version varchar(80) not null,
  consent_copy text not null,
  signup_source varchar(120) not null,
  consent_ip_hash char(64),
  token_hash char(64),
  token_expires_at timestamptz,
  confirmed_at timestamptz,
  unsubscribed_at timestamptz,
  brevo_synced_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists v2_newsletter_subscribers_status_idx
  on public.v2_newsletter_subscribers(status, created_at desc);
create index if not exists v2_newsletter_subscribers_sync_idx
  on public.v2_newsletter_subscribers(status, brevo_synced_at)
  where status='confirmed' and brevo_synced_at is null;

create table if not exists public.v2_newsletter_rate_limits (
  ip_hash char(64) primary key,
  window_started_at timestamptz not null default now(),
  request_count integer not null default 0 check (request_count >= 0)
);

create table if not exists public.v2_newsletter_settings (
  setting_key varchar(100) primary key,
  setting_value text not null,
  updated_at timestamptz not null default now()
);

alter table public.v2_newsletter_subscribers enable row level security;
alter table public.v2_newsletter_rate_limits enable row level security;
alter table public.v2_newsletter_settings enable row level security;
revoke all on public.v2_newsletter_subscribers from anon, authenticated;
revoke all on public.v2_newsletter_rate_limits from anon, authenticated;
revoke all on public.v2_newsletter_settings from anon, authenticated;
