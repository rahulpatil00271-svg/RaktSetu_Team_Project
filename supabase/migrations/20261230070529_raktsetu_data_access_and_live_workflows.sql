-- Explicit Data API access; RLS remains the row-level gate.
grant select on public.profiles to authenticated;
grant insert (id, full_name, role) on public.profiles to authenticated;
grant update (full_name) on public.profiles to authenticated;

grant select (user_id, blood_group, city, area, available, updated_at,
              availability_updated_at, donation_count, total_lives_impacted)
  on public.donor_profiles to authenticated;
grant insert (user_id, blood_group, city, area, contact_phone, available, last_donation_date)
  on public.donor_profiles to authenticated;
grant update (blood_group, city, area, contact_phone, available, last_donation_date)
  on public.donor_profiles to authenticated;

drop policy if exists "available donors visible in directory" on public.donor_profiles;
create policy "available donors visible in directory" on public.donor_profiles
  for select to authenticated using ((select auth.uid()) = user_id or available = true);

grant select, insert, update, delete on public.blood_requests to authenticated;
grant select on public.hospitals to anon, authenticated;
grant select, insert, update, delete on public.donation_history to authenticated;
grant select, update on public.notifications to authenticated;

create table if not exists public.request_responses (
  id uuid primary key default gen_random_uuid(),
  request_id uuid not null references public.blood_requests(id) on delete cascade,
  donor_id uuid not null references public.profiles(id) on delete cascade,
  status text not null default 'pending' check (status in ('pending','accepted','declined','withdrawn')),
  message text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (request_id, donor_id)
);
alter table public.request_responses enable row level security;
drop policy if exists "Donors respond to open requests" on public.request_responses;
create policy "Donors respond to open requests" on public.request_responses
  for insert to authenticated with check (
    (select auth.uid()) = donor_id
    and exists (select 1 from public.blood_requests br where br.id = request_id and br.status = 'open')
    and exists (select 1 from public.donor_profiles dp where dp.user_id = (select auth.uid()))
  );
drop policy if exists "Donors and request owners read responses" on public.request_responses;
create policy "Donors and request owners read responses" on public.request_responses
  for select to authenticated using (
    (select auth.uid()) = donor_id
    or exists (select 1 from public.blood_requests br where br.id = request_id and br.created_by = (select auth.uid()))
  );
drop policy if exists "Donors update own responses" on public.request_responses;
create policy "Donors update own responses" on public.request_responses
  for update to authenticated using ((select auth.uid()) = donor_id)
  with check ((select auth.uid()) = donor_id);
drop policy if exists "Donors withdraw own responses" on public.request_responses;
create policy "Donors withdraw own responses" on public.request_responses
  for delete to authenticated using ((select auth.uid()) = donor_id);
grant select, insert, update, delete on public.request_responses to authenticated;
create index if not exists request_responses_request_idx
  on public.request_responses (request_id, created_at desc);
create index if not exists request_responses_donor_idx
  on public.request_responses (donor_id, created_at desc);
drop trigger if exists request_responses_set_updated_at on public.request_responses;
create trigger request_responses_set_updated_at before update on public.request_responses
for each row execute function public.set_updated_at();

create or replace function public.notify_request_owner_on_response()
returns trigger language plpgsql security definer set search_path = ''
as $$
declare
  request_owner uuid;
  request_group text;
begin
  select br.created_by, br.blood_group into request_owner, request_group
  from public.blood_requests br where br.id = new.request_id;
  if request_owner is not null then
    insert into public.notifications (user_id, title, body, kind, link)
    values (request_owner, 'A donor responded',
      'A donor has expressed interest in your ' || coalesce(request_group, 'blood') || ' request.',
      'request', '/requests/' || new.request_id::text);
  end if;
  return new;
end;
$$;
revoke execute on function public.notify_request_owner_on_response() from public, anon, authenticated;
drop trigger if exists request_response_notify_owner on public.request_responses;
create trigger request_response_notify_owner after insert on public.request_responses
for each row execute function public.notify_request_owner_on_response();

create or replace function public.notify_matching_donors_on_request()
returns trigger language plpgsql security definer set search_path = ''
as $$
begin
  if new.status = 'open' then
    insert into public.notifications (user_id, title, body, kind, link)
    select dp.user_id,
      case when new.urgency = 'critical' then 'Critical blood request nearby'
           when new.urgency = 'urgent' then 'Urgent blood request nearby'
           else 'New blood request nearby' end,
      'A ' || new.blood_group || ' blood request was posted in ' || new.city || '.',
      'request', '/requests/' || new.id::text
    from public.donor_profiles dp
    where dp.available = true and dp.blood_group = new.blood_group
      and lower(dp.city) = lower(new.city) and dp.user_id <> new.created_by;
  end if;
  return new;
end;
$$;
revoke execute on function public.notify_matching_donors_on_request() from public, anon, authenticated;
drop trigger if exists blood_request_notify_matching_donors on public.blood_requests;
create trigger blood_request_notify_matching_donors after insert on public.blood_requests
for each row execute function public.notify_matching_donors_on_request();

create or replace function public.set_donor_availability_timestamp()
returns trigger language plpgsql set search_path = ''
as $$
begin
  if new.available is distinct from old.available then
    new.availability_updated_at = now();
  end if;
  new.updated_at = now();
  return new;
end;
$$;
drop trigger if exists donor_profiles_set_availability_timestamp on public.donor_profiles;
create trigger donor_profiles_set_availability_timestamp before update on public.donor_profiles
for each row execute function public.set_donor_availability_timestamp();

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (select 1 from pg_publication_tables
       where pubname='supabase_realtime' and schemaname='public' and tablename='notifications') then
    alter publication supabase_realtime add table public.notifications;
  end if;
end;
$$;
