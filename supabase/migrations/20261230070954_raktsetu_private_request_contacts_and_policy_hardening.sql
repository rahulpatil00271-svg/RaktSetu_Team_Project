-- Store patient contact details separately from the public request feed.
create table if not exists public.blood_request_private (
  request_id uuid primary key references public.blood_requests(id) on delete cascade,
  owner_id uuid not null references public.profiles(id) on delete cascade,
  patient_name text,
  contact_phone text,
  private_notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.blood_request_private enable row level security;
drop policy if exists "Owners and accepted donors read request contact" on public.blood_request_private;
create policy "Owners and accepted donors read request contact" on public.blood_request_private
  for select to authenticated using (
    owner_id = (select auth.uid())
    or exists (select 1 from public.request_responses rr
      where rr.request_id = blood_request_private.request_id
        and rr.donor_id = (select auth.uid()) and rr.status = 'accepted')
  );
drop policy if exists "Owners update request contact" on public.blood_request_private;
create policy "Owners update request contact" on public.blood_request_private
  for update to authenticated using (owner_id = (select auth.uid()))
  with check (owner_id = (select auth.uid()));
grant select, update on public.blood_request_private to authenticated;

create or replace function public.capture_blood_request_private()
returns trigger language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.blood_request_private
    (request_id, owner_id, patient_name, contact_phone, private_notes)
  values (new.id, new.created_by, new.patient_name, new.contact_phone, new.notes)
  on conflict (request_id) do update set
    owner_id = excluded.owner_id,
    patient_name = excluded.patient_name,
    contact_phone = excluded.contact_phone,
    private_notes = excluded.private_notes,
    updated_at = now();
  return new;
end;
$$;
revoke execute on function public.capture_blood_request_private() from public, anon, authenticated;
drop trigger if exists blood_requests_capture_private on public.blood_requests;
create trigger blood_requests_capture_private
after insert or update of patient_name, contact_phone, notes, created_by on public.blood_requests
for each row execute function public.capture_blood_request_private();

insert into public.blood_request_private (request_id, owner_id, patient_name, contact_phone, private_notes)
select id, created_by, patient_name, contact_phone, notes from public.blood_requests
on conflict (request_id) do update set
  owner_id = excluded.owner_id, patient_name = excluded.patient_name,
  contact_phone = excluded.contact_phone, private_notes = excluded.private_notes,
  updated_at = now();

revoke select on public.blood_requests from authenticated;
grant select (id, created_by, blood_group, units, hospital, city, area, needed_by,
              status, created_at, urgency, fulfilled_at, updated_at)
  on public.blood_requests to authenticated;
grant insert (created_by, patient_name, blood_group, units, hospital, city, area,
              needed_by, contact_phone, notes)
  on public.blood_requests to authenticated;
grant update (blood_group, units, hospital, city, area, needed_by, status, urgency, fulfilled_at)
  on public.blood_requests to authenticated;

drop policy if exists "Donors update own responses" on public.request_responses;
drop policy if exists "donors own profile read" on public.donor_profiles;
drop policy if exists "available donors visible in directory" on public.donor_profiles;
drop policy if exists "donors read own or available profiles" on public.donor_profiles;
create policy "donors read own or available profiles" on public.donor_profiles
  for select to authenticated using ((select auth.uid()) = user_id or available = true);

drop policy if exists "owners delete own requests" on public.blood_requests;
create policy "owners delete own requests" on public.blood_requests
  for delete to authenticated using (created_by = (select auth.uid()));
drop policy if exists "owners update own requests" on public.blood_requests;
create policy "owners update own requests" on public.blood_requests
  for update to authenticated using (created_by = (select auth.uid()))
  with check (created_by = (select auth.uid()));
drop policy if exists "patients create own requests" on public.blood_requests;
create policy "patients create own requests" on public.blood_requests
  for insert to authenticated with check (created_by = (select auth.uid()));
drop policy if exists "requests visible to signed in users" on public.blood_requests;
create policy "requests visible to signed in users" on public.blood_requests
  for select to authenticated using (status = 'open' or created_by = (select auth.uid()));

drop policy if exists "donors delete own" on public.donor_profiles;
create policy "donors delete own" on public.donor_profiles
  for delete to authenticated using (user_id = (select auth.uid()));
drop policy if exists "donors insert own" on public.donor_profiles;
create policy "donors insert own" on public.donor_profiles
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists "donors update own" on public.donor_profiles;
create policy "donors update own" on public.donor_profiles
  for update to authenticated using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists "profiles insert own" on public.profiles;
create policy "profiles insert own" on public.profiles
  for insert to authenticated with check (id = (select auth.uid()));
drop policy if exists "profiles update own" on public.profiles;
create policy "profiles update own" on public.profiles
  for update to authenticated using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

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
create index if not exists blood_request_private_owner_idx on public.blood_request_private (owner_id);
