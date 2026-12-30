-- Limit profile discovery to consenting donors and users involved in a request.
drop policy if exists "profiles select authenticated" on public.profiles;
drop policy if exists "profiles select own or directory participants" on public.profiles;
create policy "profiles select own or directory participants"
on public.profiles for select to authenticated
using (
  id = (select auth.uid())
  or exists (
    select 1 from public.donor_profiles dp
    where dp.user_id = profiles.id and dp.available = true and dp.profile_visibility = true
  )
  or exists (
    select 1 from public.request_responses rr
    join public.blood_requests br on br.id = rr.request_id
    where rr.donor_id = profiles.id and br.created_by = (select auth.uid())
  )
);

-- Consolidate donor withdrawal and request-owner decisions into one UPDATE policy.
drop policy if exists "Donors withdraw own pending responses" on public.request_responses;
drop policy if exists "Request owners decide responses" on public.request_responses;
drop policy if exists "Participants update request responses" on public.request_responses;
create policy "Participants update request responses"
on public.request_responses for update to authenticated
using (
  (donor_id = (select auth.uid()) and status = 'pending')
  or exists (
    select 1 from public.blood_requests br
    where br.id = request_id and br.created_by = (select auth.uid())
  )
)
with check (
  (donor_id = (select auth.uid()) and status in ('pending','withdrawn'))
  or (
    exists (
      select 1 from public.blood_requests br
      where br.id = request_id and br.created_by = (select auth.uid())
    )
    and status in ('accepted','declined')
  )
);

-- Recipients may acknowledge an alert but cannot rewrite its title or body.
revoke update on public.notifications from authenticated;
grant update (read_at) on public.notifications to authenticated;
