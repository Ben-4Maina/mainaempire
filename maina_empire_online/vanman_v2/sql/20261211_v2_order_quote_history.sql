-- Auditable history for administrator-issued order quotations.
-- Apply in staging first after confirming v2_service_orders exists.
create table if not exists public.v2_order_quote_history (
    id uuid primary key default gen_random_uuid(),
    order_id uuid not null references public.v2_service_orders(id) on delete restrict,
    previous_amount_kes numeric(14,2),
    quoted_amount_kes numeric(14,2) not null check (quoted_amount_kes > 0),
    quoted_by uuid not null,
    created_at timestamptz not null default now()
);
create index if not exists v2_order_quote_history_order_created_idx
    on public.v2_order_quote_history(order_id, created_at desc);
alter table public.v2_order_quote_history enable row level security;
revoke all on table public.v2_order_quote_history from anon, authenticated, service_role;
