-- Keep the customer order catalogue aligned with the five approved Vanman products.
-- Historical orders remain intact; only catalogue visibility and display names change.
update public.v2_products
set
    active = slug in ('crm', 'workflowgenius-ai', 'commercepilot-ai', 'supportbot-ai', 'profitpilot-ai'),
    name = case slug
        when 'crm' then 'Vanman CRM'
        when 'workflowgenius-ai' then 'WorkflowGenius'
        when 'commercepilot-ai' then 'CommercePilot'
        when 'supportbot-ai' then 'SupportBot'
        when 'profitpilot-ai' then 'ProfitPilot'
        else name
    end,
    category = case
        when slug in ('crm', 'workflowgenius-ai', 'commercepilot-ai', 'supportbot-ai', 'profitpilot-ai') then 'SaaS'
        else category
    end,
    display_order = case slug
        when 'crm' then 10
        when 'workflowgenius-ai' then 20
        when 'commercepilot-ai' then 30
        when 'supportbot-ai' then 40
        when 'profitpilot-ai' then 50
        else display_order
    end
where active = true
   or slug in ('crm', 'workflowgenius-ai', 'commercepilot-ai', 'supportbot-ai', 'profitpilot-ai');
