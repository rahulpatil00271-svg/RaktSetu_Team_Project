-- Raktasetu Supabase schema
-- Run this entire file in Supabase SQL Editor before publishing the frontend.
create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null,
  role text not null check (role in ('donor','patient')),
  created_at timestamptz not null default now()
);
create table if not exists public.donor_profiles (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  city text not null,
  area text,
  contact_phone text,
  available boolean not null default false,
  last_donation_date date,
  updated_at timestamptz not null default now()
);
create table if not exists public.blood_requests (
  id uuid primary key default gen_random_uuid(),
  created_by uuid not null references public.profiles(id) on delete cascade,
  patient_name text not null,
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  units integer not null default 1 check (units between 1 and 10),
  hospital text not null,
  city text not null,
  area text,
  needed_by date not null,
  contact_phone text not null,
  notes text,
  status text not null default 'open' check (status in ('open','fulfilled','cancelled')),
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;
alter table public.donor_profiles enable row level security;
alter table public.blood_requests enable row level security;

drop policy if exists "profiles select authenticated" on public.profiles;
create policy "profiles select authenticated" on public.profiles for select to authenticated using (true);
drop policy if exists "profiles insert own" on public.profiles;
create policy "profiles insert own" on public.profiles for insert to authenticated with check (auth.uid() = id);
drop policy if exists "profiles update own" on public.profiles;
create policy "profiles update own" on public.profiles for update to authenticated using (auth.uid() = id) with check (auth.uid() = id);

drop policy if exists "donors visible to signed in users" on public.donor_profiles;
drop policy if exists "donors own profile read" on public.donor_profiles;
create policy "donors own profile read" on public.donor_profiles for select to authenticated using (user_id = auth.uid());
drop policy if exists "donors insert own" on public.donor_profiles;
create policy "donors insert own" on public.donor_profiles for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "donors update own" on public.donor_profiles;
create policy "donors update own" on public.donor_profiles for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
drop policy if exists "donors delete own" on public.donor_profiles;
create policy "donors delete own" on public.donor_profiles for delete to authenticated using (user_id = auth.uid());

drop policy if exists "requests visible to signed in users" on public.blood_requests;
create policy "requests visible to signed in users" on public.blood_requests for select to authenticated using (status = 'open' or created_by = auth.uid());
drop policy if exists "patients create own requests" on public.blood_requests;
create policy "patients create own requests" on public.blood_requests for insert to authenticated with check (created_by = auth.uid());
drop policy if exists "owners update own requests" on public.blood_requests;
create policy "owners update own requests" on public.blood_requests for update to authenticated using (created_by = auth.uid()) with check (created_by = auth.uid());
drop policy if exists "owners delete own requests" on public.blood_requests;
create policy "owners delete own requests" on public.blood_requests for delete to authenticated using (created_by = auth.uid());

-- Profile row is created from safe signup metadata. Never store passwords here.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, full_name, role)
  values (new.id, coalesce(new.raw_user_meta_data->>'full_name','Raktasetu user'),
          case when new.raw_user_meta_data->>'role' = 'patient' then 'patient' else 'donor' end)
  on conflict (id) do nothing;
  return new;
end; $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
for each row execute procedure public.handle_new_user();


-- Public-to-authenticated donor directory deliberately omits phone numbers.
-- Donors must contact each other through a separately designed consent flow.
create or replace view public.donor_directory with (security_invoker = true) as
select d.user_id, p.full_name, d.blood_group, d.city, d.area, d.available, d.updated_at
from public.donor_profiles d join public.profiles p on p.id = d.user_id
where d.available = true;
grant select on public.donor_directory to authenticated;
