create table if not exists public.v2_email_outbox (
    id uuid primary key default gen_random_uuid(),
    workspace_id uuid references public.v2_workspaces(id) on delete set null,
    dedupe_key text not null unique,
    recipient_email text not null check (length(trim(recipient_email)) between 3 and 254),
    subject text not null check (length(subject) between 1 and 250),
    html_content text not null,
    text_content text not null,
    status text not null default 'queued'
        check (status in ('queued','processing','sent','failed')),
    attempts integer not null default 0 check (attempts >= 0),
    available_at timestamptz not null default now(),
    locked_at timestamptz,
    provider_message_id text,
    last_error text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    sent_at timestamptz
);
create index if not exists v2_email_outbox_ready_idx
    on public.v2_email_outbox(status,available_at,created_at)
    where status in ('queued','processing');
alter table public.v2_email_outbox enable row level security;
revoke all on table public.v2_email_outbox from anon, authenticated, service_role;
