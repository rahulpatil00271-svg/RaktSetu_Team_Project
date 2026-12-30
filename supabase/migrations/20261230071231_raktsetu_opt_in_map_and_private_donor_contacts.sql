-- Consent-based approximate donor map and private donor contact details.
alter table public.donor_profiles
  add column if not exists location_sharing_consent boolean not null default false,
  add column if not exists approximate_latitude double precision,
  add column if not exists approximate_longitude double precision,
  add column if not exists verification_status text not null default 'unverified'
    check (verification_status in ('unverified','pending','verified','rejected')),
  add column if not exists profile_visibility boolean not null default true;

alter table public.donor_profiles
  drop constraint if exists donor_approx_latitude_range,
  drop constraint if exists donor_approx_longitude_range;
alter table public.donor_profiles
  add constraint donor_approx_latitude_range
    check (approximate_latitude is null or approximate_latitude between -90 and 90),
  add constraint donor_approx_longitude_range
    check (approximate_longitude is null or approximate_longitude between -180 and 180);

create table if not exists public.donor_private (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  contact_phone text,
  updated_at timestamptz not null default now()
);
alter table public.donor_private enable row level security;
drop policy if exists "Donors read own private contact" on public.donor_private;
create policy "Donors read own private contact" on public.donor_private
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "Donors insert own private contact" on public.donor_private;
create policy "Donors insert own private contact" on public.donor_private
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists "Donors update own private contact" on public.donor_private;
create policy "Donors update own private contact" on public.donor_private
  for update to authenticated using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));
grant select, insert, update on public.donor_private to authenticated;

revoke select (contact_phone) on public.donor_profiles from authenticated;
revoke insert (contact_phone), update (contact_phone) on public.donor_profiles from authenticated;
grant select (location_sharing_consent, approximate_latitude, approximate_longitude,
              verification_status, profile_visibility)
  on public.donor_profiles to authenticated;
grant insert (location_sharing_consent, approximate_latitude, approximate_longitude, profile_visibility)
  on public.donor_profiles to authenticated;
grant update (location_sharing_consent, approximate_latitude, approximate_longitude, profile_visibility)
  on public.donor_profiles to authenticated;

create or replace view public.donor_map_directory
with (security_invoker = true, security_barrier = true) as
select d.user_id, p.full_name, d.blood_group, d.city, d.area,
  round(d.approximate_latitude::numeric, 2)::double precision as latitude,
  round(d.approximate_longitude::numeric, 2)::double precision as longitude,
  d.verification_status, d.updated_at
from public.donor_profiles d
join public.profiles p on p.id = d.user_id
where d.available = true and d.profile_visibility = true
  and d.location_sharing_consent = true
  and d.approximate_latitude is not null and d.approximate_longitude is not null;
grant select on public.donor_map_directory to authenticated;

create or replace function public.notify_donor_when_response_decided()
returns trigger language plpgsql security definer set search_path = ''
as $$
begin
  if old.status is distinct from new.status and new.status in ('accepted','declined') then
    insert into public.notifications (user_id, title, body, kind, link)
    values (
      new.donor_id,
      case when new.status = 'accepted' then 'Your donor response was accepted'
           else 'Your donor response was declined' end,
      case when new.status = 'accepted'
           then 'The request owner accepted your offer. Contact details are now available in the request.'
           else 'The request owner has closed your offer for this request.' end,
      'request', '/requests/' || new.request_id::text
    );
  end if;
  return new;
end;
$$;
revoke execute on function public.notify_donor_when_response_decided() from public, anon, authenticated;
drop trigger if exists request_response_notify_donor_decision on public.request_responses;
create trigger request_response_notify_donor_decision after update on public.request_responses
for each row execute function public.notify_donor_when_response_decided();

create or replace function public.refresh_donor_donation_totals()
returns trigger language plpgsql security definer set search_path = ''
as $$
declare target_donor uuid;
begin
  if tg_op = 'DELETE' then target_donor := old.donor_id;
  else target_donor := new.donor_id;
  end if;
  update public.donor_profiles dp
  set donation_count = (select count(*)::integer from public.donation_history dh where dh.donor_id = target_donor),
      last_donation_date = (select max(donation_date) from public.donation_history dh where dh.donor_id = target_donor),
      updated_at = now()
  where dp.user_id = target_donor;
  if tg_op = 'UPDATE' and old.donor_id is distinct from new.donor_id then
    update public.donor_profiles dp
    set donation_count = (select count(*)::integer from public.donation_history dh where dh.donor_id = old.donor_id),
        last_donation_date = (select max(donation_date) from public.donation_history dh where dh.donor_id = old.donor_id),
        updated_at = now()
    where dp.user_id = old.donor_id;
  end if;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end;
$$;
revoke execute on function public.refresh_donor_donation_totals() from public, anon, authenticated;
drop trigger if exists donation_history_refresh_totals on public.donation_history;
create trigger donation_history_refresh_totals after insert or update or delete on public.donation_history
for each row execute function public.refresh_donor_donation_totals();

create index if not exists donor_profiles_available_group_city_idx
  on public.donor_profiles (blood_group, lower(city))
  where available = true and profile_visibility = true;
