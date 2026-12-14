-- Extend workspace role values for the Vanman team permission model.
-- Existing memberships and invitations are preserved.
begin;

alter table public.v2_workspace_members
    drop constraint if exists v2_workspace_members_role_check;
alter table public.v2_workspace_members
    add constraint v2_workspace_members_role_check
    check (role = any (array[
        'owner','admin','manager','accountant','sales','support','employee',
        'developer','agent','member','viewer'
    ]::text[]));

alter table public.v2_workspace_invites
    drop constraint if exists v2_workspace_invites_role_check;
alter table public.v2_workspace_invites
    add constraint v2_workspace_invites_role_check
    check (role = any (array[
        'admin','manager','accountant','sales','support','employee','viewer','member'
    ]::text[]));

commit;
