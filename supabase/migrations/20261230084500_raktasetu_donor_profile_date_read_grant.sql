-- The dashboard reads last_donation_date when loading a donor profile.
-- Earlier column-level grants omitted this field, causing profile loading to fail.
grant select (last_donation_date) on table public.donor_profiles to authenticated;
