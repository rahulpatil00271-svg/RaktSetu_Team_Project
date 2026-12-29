-- Raktasetu additive product foundation migration
-- Safe to run after the original supabase/schema.sql. No existing rows are deleted.
-- Admin authority is read only from Supabase app_metadata, never user_metadata.

begin;

create or replace function public.is_raktasetu_admin()
returns boolean
language sql
stable
as $$
  select coalesce((auth.jwt() -> 'app_metadata' ->> 'role') = 'admin', false);
$$;

-- Restrict profile discovery: names are exposed only through purpose-built,
-- privacy-reviewed views such as donor_directory.
drop policy if exists "profiles select authenticated" on public.profiles;
drop policy if exists "profiles select own or admin" on public.profiles;
create policy "profiles select own or admin"
  on public.profiles for select to authenticated
  using (id = auth.uid() or public.is_raktasetu_admin());

-- A user may edit their own name, but cannot promote their role from the browser.
create or replace function public.guard_profile_role_changes()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if new.role is distinct from old.role and not public.is_raktasetu_admin() then
    raise exception 'Only an administrator can change account roles';
  end if;
  return new;
end;
$$;
drop trigger if exists guard_profile_role_changes on public.profiles;
create trigger guard_profile_role_changes
before update on public.profiles
for each row execute function public.guard_profile_role_changes();

-- Donor map fields are opt-in and deliberately coarse. Never store home addresses.
alter table public.donor_profiles
  add column if not exists location_sharing_consent boolean not null default false,
  add column if not exists approximate_latitude double precision,
  add column if not exists approximate_longitude double precision,
  add column if not exists verification_status text not null default 'unverified'
    check (verification_status in ('unverified','pending','verified','rejected')),
  add column if not exists declared_service_personnel boolean not null default false,
  add column if not exists service_personnel_verified_at timestamptz,
  add column if not exists profile_visibility boolean not null default true;

do $
begin
  if not exists (select 1 from pg_constraint where conname = 'donor_approx_latitude_range' and conrelid = 'public.donor_profiles'::regclass) then
    alter table public.donor_profiles add constraint donor_approx_latitude_range
      check (approximate_latitude is null or approximate_latitude between -90 and 90);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'donor_approx_longitude_range' and conrelid = 'public.donor_profiles'::regclass) then
    alter table public.donor_profiles add constraint donor_approx_longitude_range
      check (approximate_longitude is null or approximate_longitude between -180 and 180);
  end if;
end $;

create index if not exists donor_profiles_available_group_city_idx
  on public.donor_profiles (blood_group, lower(city))
  where available = true and profile_visibility = true;
create index if not exists donor_profiles_map_consent_idx
  on public.donor_profiles (available, location_sharing_consent)
  where available = true and location_sharing_consent = true;

-- Verification and service-personnel claims are controlled by trusted admins.
create or replace function public.guard_donor_verification_fields()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if not public.is_raktasetu_admin() then
    if new.verification_status is distinct from old.verification_status
       or new.service_personnel_verified_at is distinct from old.service_personnel_verified_at then
      raise exception 'Verification fields can only be changed by an administrator';
    end if;
  end if;
  if not new.location_sharing_consent then
    new.approximate_latitude := null;
    new.approximate_longitude := null;
  end if;
  return new;
end;
$$;
drop trigger if exists guard_donor_verification_fields on public.donor_profiles;
create trigger guard_donor_verification_fields
before update on public.donor_profiles
for each row execute function public.guard_donor_verification_fields();

-- A map-safe projection: coordinates are rounded to roughly kilometre-scale
-- precision and are returned only for donors who explicitly opted in.
create or replace view public.donor_map_directory
with (security_barrier = true) as
select
  d.user_id,
  p.full_name,
  d.blood_group,
  d.city,
  d.area,
  round(d.approximate_latitude::numeric, 2)::double precision as latitude,
  round(d.approximate_longitude::numeric, 2)::double precision as longitude,
  d.verification_status,
  d.updated_at
from public.donor_profiles d
join public.profiles p on p.id = d.user_id
where d.available = true
  and d.profile_visibility = true
  and d.location_sharing_consent = true
  and d.approximate_latitude is not null
  and d.approximate_longitude is not null;
grant select on public.donor_map_directory to authenticated;

-- Verified healthcare directory. Records are not seeded with fabricated data.
create table if not exists public.healthcare_facilities (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(trim(name)) between 2 and 180),
  facility_type text not null check (facility_type in ('hospital','blood_bank','clinic','emergency_service')),
  address text not null,
  city text not null,
  phone text,
  website text,
  opening_hours jsonb not null default '{}'::jsonb,
  latitude double precision,
  longitude double precision,
  source_url text,
  verification_status text not null default 'pending'
    check (verification_status in ('pending','verified','rejected','needs_review')),
  verified_at timestamptz,
  verified_by uuid references public.profiles(id) on delete set null,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (latitude is null or latitude between -90 and 90),
  check (longitude is null or longitude between -180 and 180)
);
create index if not exists healthcare_facilities_city_type_idx
  on public.healthcare_facilities (lower(city), facility_type)
  where is_active = true and verification_status = 'verified';

alter table public.healthcare_facilities enable row level security;
drop policy if exists "verified facilities readable" on public.healthcare_facilities;
create policy "verified facilities readable"
  on public.healthcare_facilities for select to authenticated
  using (is_active = true and verification_status = 'verified');
drop policy if exists "admins manage facilities" on public.healthcare_facilities;
create policy "admins manage facilities"
  on public.healthcare_facilities for all to authenticated
  using (public.is_raktasetu_admin())
  with check (public.is_raktasetu_admin());

-- Private donation history; only the donor and trusted admins can read it.
create table if not exists public.donation_history (
  id uuid primary key default gen_random_uuid(),
  donor_id uuid not null references public.profiles(id) on delete cascade,
  donated_on date not null,
  facility_id uuid references public.healthcare_facilities(id) on delete set null,
  units integer check (units is null or units between 1 and 5),
  notes text,
  verification_status text not null default 'self_reported'
    check (verification_status in ('self_reported','pending','verified','rejected')),
  created_at timestamptz not null default now()
);
create index if not exists donation_history_donor_date_idx
  on public.donation_history (donor_id, donated_on desc);
alter table public.donation_history enable row level security;
drop policy if exists "donors read own donation history" on public.donation_history;
create policy "donors read own donation history"
  on public.donation_history for select to authenticated
  using (donor_id = auth.uid() or public.is_raktasetu_admin());
drop policy if exists "donors add own donation history" on public.donation_history;
create policy "donors add own donation history"
  on public.donation_history for insert to authenticated
  with check (donor_id = auth.uid() and verification_status = 'self_reported');
drop policy if exists "admins manage donation history" on public.donation_history;
create policy "admins manage donation history"
  on public.donation_history for update to authenticated
  using (public.is_raktasetu_admin())
  with check (public.is_raktasetu_admin());

-- In-app notifications are private to their recipient.
create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  notification_type text not null,
  title text not null check (length(title) between 1 and 160),
  body text not null check (length(body) between 1 and 1000),
  action_url text,
  read_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists notifications_user_unread_idx
  on public.notifications (user_id, created_at desc)
  where read_at is null;
alter table public.notifications enable row level security;
drop policy if exists "users read own notifications" on public.notifications;
create policy "users read own notifications"
  on public.notifications for select to authenticated using (user_id = auth.uid());
drop policy if exists "users update own notifications" on public.notifications;
create policy "users update own notifications"
  on public.notifications for update to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
-- Inserts are intentionally reserved for trusted server/service-role workflows.

create table if not exists public.notification_preferences (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  in_app_enabled boolean not null default true,
  email_enabled boolean not null default false,
  sms_enabled boolean not null default false,
  request_alerts boolean not null default true,
  donation_reminders boolean not null default true,
  updated_at timestamptz not null default now()
);
alter table public.notification_preferences enable row level security;
drop policy if exists "users manage own notification preferences" on public.notification_preferences;
create policy "users manage own notification preferences"
  on public.notification_preferences for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Match records are generated by trusted server-side matching, not by browsers.
create table if not exists public.request_matches (
  id uuid primary key default gen_random_uuid(),
  request_id uuid not null references public.blood_requests(id) on delete cascade,
  donor_id uuid not null references public.profiles(id) on delete cascade,
  match_score numeric(5,2) not null check (match_score between 0 and 100),
  match_reasons jsonb not null default '[]'::jsonb,
  status text not null default 'suggested'
    check (status in ('suggested','notified','accepted','declined','expired','completed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (request_id, donor_id)
);
create index if not exists request_matches_donor_status_idx
  on public.request_matches (donor_id, status, created_at desc);
create index if not exists request_matches_request_status_idx
  on public.request_matches (request_id, status, created_at desc);
alter table public.request_matches enable row level security;
drop policy if exists "participants read own matches" on public.request_matches;
create policy "participants read own matches"
  on public.request_matches for select to authenticated
  using (
    donor_id = auth.uid()
    or exists (
      select 1 from public.blood_requests r
      where r.id = request_id and r.created_by = auth.uid()
    )
    or public.is_raktasetu_admin()
  );
drop policy if exists "donors update own match response" on public.request_matches;
create policy "donors update own match response"
  on public.request_matches for update to authenticated
  using (donor_id = auth.uid())
  with check (donor_id = auth.uid() and status in ('accepted','declined'));
drop policy if exists "admins manage matches" on public.request_matches;
create policy "admins manage matches"
  on public.request_matches for all to authenticated
  using (public.is_raktasetu_admin())
  with check (public.is_raktasetu_admin());

-- Minimal audit trail. No passwords, tokens, phone numbers or medical notes are recorded.
create table if not exists public.audit_events (
  id bigint generated always as identity primary key,
  actor_id uuid references public.profiles(id) on delete set null,
  event_type text not null,
  entity_type text not null,
  entity_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists audit_events_created_idx on public.audit_events (created_at desc);
alter table public.audit_events enable row level security;
drop policy if exists "admins read audit events" on public.audit_events;
create policy "admins read audit events"
  on public.audit_events for select to authenticated using (public.is_raktasetu_admin());
-- No client insert/update/delete policies: audit events are server-owned.

commit;
