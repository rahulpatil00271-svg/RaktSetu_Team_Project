-- Allow a signed-in user to choose the donor/patient role on their own profile.
-- This is used after first-time Google OAuth, where role selection is collected
-- before redirect and applied after the OAuth callback. RLS still limits rows to auth.uid().
grant update (role) on public.profiles to authenticated;
