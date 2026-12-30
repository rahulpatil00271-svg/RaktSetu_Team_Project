-- Add the real-time event tables used by the authenticated dashboard.
grant insert (urgency) on public.blood_requests to authenticated;

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    if not exists (select 1 from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename='blood_requests') then
      alter publication supabase_realtime add table public.blood_requests;
    end if;
    if not exists (select 1 from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename='request_responses') then
      alter publication supabase_realtime add table public.request_responses;
    end if;
  end if;
end;
$$;
