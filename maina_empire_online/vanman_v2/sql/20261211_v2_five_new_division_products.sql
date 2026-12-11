-- Extend the existing workspace-scoped suite record store for five new Vanman divisions.
-- Existing records, tenant policies and grants remain unchanged.
alter table public.v2_suite_records
  drop constraint if exists v2_suite_records_product_key_check;

alter table public.v2_suite_records
  add constraint v2_suite_records_product_key_check
  check (product_key = any (array[
    'supportbot','leadgenius','profitpilot','hireflow','estateflow',
    'commercepilot','marketflow','eduflow','workflowgenius',
    'deliveryflow','learninghub','tradeconnect','propertyconnect','solarconnect',
    'vanman-software','vanman-saas','vanman-apps','vanman-web','vanman-digital',
    'vanman-search','vanman-media','vanman-advertising','vanman-commerce','vanman-market'
  ]::text[]));
