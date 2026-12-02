-- LeadChecker multi-tenant foundation (PostgreSQL / Supabase)
create extension if not exists pgcrypto;

create table if not exists tenants (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  industry_key text not null default 'general',
  timezone text not null default 'Asia/Kolkata',
  created_at timestamptz not null default now()
);

create table if not exists tenant_members (
  tenant_id uuid not null references tenants(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('owner','admin','staff','viewer')),
  created_at timestamptz not null default now(),
  primary key (tenant_id, user_id)
);

create table if not exists business_profiles (
  tenant_id uuid primary key references tenants(id) on delete cascade,
  display_name text not null,
  website_url text,
  city text,
  country_code char(2) not null default 'IN',
  settings jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  full_name text,
  email text,
  phone text,
  source text not null default 'manual',
  source_reference text,
  lead_kind text not null default 'inbound' check (lead_kind in ('inbound','referral','discovered','partner')),
  stage text not null default 'new',
  status text not null default 'open' check (status in ('open','won','lost','archived')),
  score integer not null default 0 check (score between 0 and 100),
  score_reasons jsonb not null default '[]'::jsonb,
  custom_fields jsonb not null default '{}'::jsonb,
  assigned_to uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists leads_tenant_created_idx on leads(tenant_id, created_at desc);
create index if not exists leads_tenant_stage_idx on leads(tenant_id, stage);

create table if not exists consent_records (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  lead_id uuid not null references leads(id) on delete cascade,
  channel text not null check (channel in ('whatsapp','email','sms','phone','other')),
  purpose text not null,
  status text not null check (status in ('granted','denied','withdrawn','unknown')),
  evidence text,
  captured_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists consent_lookup_idx on consent_records(tenant_id, lead_id, channel, purpose);

create table if not exists lead_activities (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  lead_id uuid not null references leads(id) on delete cascade,
  actor_user_id uuid references auth.users(id) on delete set null,
  activity_type text not null,
  summary text not null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists activity_lead_time_idx on lead_activities(tenant_id, lead_id, created_at desc);

create table if not exists follow_up_tasks (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  lead_id uuid not null references leads(id) on delete cascade,
  due_at timestamptz not null,
  channel text not null default 'manual',
  draft text,
  status text not null default 'pending' check (status in ('pending','approved','sent','done','cancelled','failed')),
  approved_by uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now()
);
create index if not exists tasks_due_idx on follow_up_tasks(tenant_id, status, due_at);

create table if not exists appointments (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  lead_id uuid not null references leads(id) on delete cascade,
  starts_at timestamptz not null,
  appointment_type text,
  status text not null default 'booked' check (status in ('booked','attended','cancelled','no_show')),
  notes text,
  created_at timestamptz not null default now()
);

create table if not exists integration_connections (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references tenants(id) on delete cascade,
  provider text not null,
  status text not null default 'pending',
  secret_reference text, -- reference to server-side secret store; never store raw credentials here
  config jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (tenant_id, provider)
);

create table if not exists audit_events (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade,
  actor_user_id uuid references auth.users(id) on delete set null,
  event_type text not null,
  target_type text,
  target_id uuid,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- RLS: app requests must set a trusted tenant context after membership verification.
alter table tenants enable row level security;
alter table tenant_members enable row level security;
alter table business_profiles enable row level security;
alter table leads enable row level security;
alter table consent_records enable row level security;
alter table lead_activities enable row level security;
alter table follow_up_tasks enable row level security;
alter table appointments enable row level security;
alter table integration_connections enable row level security;
alter table audit_events enable row level security;

-- Supabase helper checks membership using auth.uid().
create or replace function public.is_tenant_member(target_tenant uuid)
returns boolean language sql stable security definer set search_path = public
as $$
  select exists (
    select 1 from public.tenant_members tm
    where tm.tenant_id = target_tenant and tm.user_id = auth.uid()
  );
$$;

create policy "members can read own tenant" on tenants
  for select using (public.is_tenant_member(id));
create policy "members can read tenant membership" on tenant_members
  for select using (public.is_tenant_member(tenant_id));
create policy "members manage business profile" on business_profiles
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage leads" on leads
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage consent" on consent_records
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage activities" on lead_activities
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage tasks" on follow_up_tasks
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage appointments" on appointments
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members manage integrations" on integration_connections
  for all using (public.is_tenant_member(tenant_id))
  with check (public.is_tenant_member(tenant_id));
create policy "members read audit events" on audit_events
  for select using (public.is_tenant_member(tenant_id));

-- Production deployment must review function ownership, grants and Supabase RLS behavior.
