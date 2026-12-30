-- Additive Raktasetu platform foundation.
-- Safe after supabase/schema.sql; preserves existing records.
alter view public.donor_directory set (security_invoker = true);
revoke execute on function public.handle_new_user() from public, anon, authenticated;

alter table public.donor_profiles
  add column if not exists donation_count integer not null default 0 check (donation_count >= 0),
  add column if not exists total_lives_impacted integer not null default 0 check (total_lives_impacted >= 0),
  add column if not exists availability_updated_at timestamptz not null default now();

alter table public.blood_requests
  add column if not exists urgency text not null default 'normal' check (urgency in ('normal','urgent','critical')),
  add column if not exists fulfilled_at timestamptz,
  add column if not exists updated_at timestamptz not null default now();

create index if not exists blood_requests_open_city_group_idx
  on public.blood_requests (city, blood_group, urgency, needed_by)
  where status = 'open';
create index if not exists blood_requests_created_by_idx on public.blood_requests (created_by);
create index if not exists donor_profiles_search_idx
  on public.donor_profiles (city, blood_group, available)
  where available = true;

create table if not exists public.hospitals (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  address text not null,
  city text not null,
  area text,
  phone text,
  emergency_phone text,
  website text,
  latitude double precision,
  longitude double precision,
  verified boolean not null default false,
  published boolean not null default false,
  created_at timestamptz not null default now(),
  constraint hospitals_latitude_range check (latitude is null or latitude between -90 and 90),
  constraint hospitals_longitude_range check (longitude is null or longitude between -180 and 180),
  constraint hospitals_website_https check (website is null or website ~ '^https://')
);
alter table public.hospitals enable row level security;
drop policy if exists "Published hospitals are visible" on public.hospitals;
create policy "Published hospitals are visible" on public.hospitals
  for select to anon, authenticated using (published = true and verified = true);

create table if not exists public.donation_history (
  id uuid primary key default gen_random_uuid(),
  donor_id uuid not null references public.profiles(id) on delete cascade,
  donation_date date not null,
  blood_bank_or_hospital text,
  city text,
  units integer not null default 1 check (units between 1 and 3),
  notes text,
  created_at timestamptz not null default now()
);
alter table public.donation_history enable row level security;
drop policy if exists "Donors read own donation history" on public.donation_history;
create policy "Donors read own donation history" on public.donation_history
  for select to authenticated using ((select auth.uid()) = donor_id);
drop policy if exists "Donors add own donation history" on public.donation_history;
create policy "Donors add own donation history" on public.donation_history
  for insert to authenticated with check ((select auth.uid()) = donor_id);
drop policy if exists "Donors update own donation history" on public.donation_history;
create policy "Donors update own donation history" on public.donation_history
  for update to authenticated using ((select auth.uid()) = donor_id)
  with check ((select auth.uid()) = donor_id);
drop policy if exists "Donors delete own donation history" on public.donation_history;
create policy "Donors delete own donation history" on public.donation_history
  for delete to authenticated using ((select auth.uid()) = donor_id);

create table if not exists public.notifications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  title text not null,
  body text not null,
  kind text not null default 'general' check (kind in ('general','request','donation','system')),
  link text,
  read_at timestamptz,
  created_at timestamptz not null default now()
);
alter table public.notifications enable row level security;
drop policy if exists "Users read own notifications" on public.notifications;
create policy "Users read own notifications" on public.notifications
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists "Users update own notifications" on public.notifications;
create policy "Users update own notifications" on public.notifications
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create or replace function public.set_updated_at()
returns trigger language plpgsql set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
drop trigger if exists blood_requests_set_updated_at on public.blood_requests;
create trigger blood_requests_set_updated_at before update on public.blood_requests
for each row execute function public.set_updated_at();
