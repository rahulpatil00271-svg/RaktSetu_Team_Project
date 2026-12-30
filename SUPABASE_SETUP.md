# Raktasetu — connect a real shared database

This build uses **Supabase Auth + PostgreSQL**. Unlike the old browser demo, accounts, donor availability and blood requests are stored in a shared hosted database and can be accessed from different devices after setup.

## One-time setup (no Render required)

1. Create a project at https://supabase.com/dashboard (the free tier is suitable for an initial student prototype; check current limits).
2. Wait until the database is ready.
3. Open **SQL Editor → New query**.
4. Open `supabase/schema.sql` in this repository, copy the complete contents, paste it into the SQL Editor and click **Run**. This creates the baseline profile, donor and blood-request tables. Then run every timestamped `.sql` file in `supabase/migrations/` in ascending filename order. Those additive migrations add the live dashboard features, access controls and real-time workflows; run each only once and in order.
5. In Supabase, open **Project Settings → API**. Copy the **Project URL** and the **anon / publishable public key**. Never use the `service_role` or secret key in browser code.
6. Edit `supabase-config.js` in GitHub. Replace `https://YOUR-PROJECT-REF.supabase.co` and `YOUR_SUPABASE_ANON_PUBLIC_KEY` with your values, then commit.
7. In Supabase, open **Authentication → URL Configuration**. Add the published GitHub Pages URL to **Site URL** and **Redirect URLs**, e.g. `https://rahulpatil00271-svg.github.io/raktasetu/**`.
8. In **Authentication → Providers → Email**, enable email/password sign-in and email confirmations. Configure the email provider before inviting real users; the default provider may have sending limits.
9. Merge the pull request in GitHub. Then go to **Settings → Pages** and publish the branch containing these changes (the PR base is `github-pages-frontend`).

## What works after setup

- Email/password account creation with Supabase email confirmation, sign-in and sign-out.
- Donor profiles with blood group, city, approximate area, private contact number, last donation date and voluntary availability.
- Searchable donor directory and an opt-in map that displays only rounded, approximate donor locations.
- Blood requests with normal, urgent and critical priority levels.
- Donors can offer help; request owners can accept or decline offers. Both sides receive in-app notifications.
- Patient name, phone number and private notes are revealed only to the request owner and donors whose offers are accepted.
- Personal donation history with self-reported records and live donation counts.
- Verified hospital and blood-bank directory. Only entries explicitly verified and published by an administrator are shown.
- Live dashboard statistics, request updates and notification refresh through Supabase Realtime.
- Data persists in PostgreSQL and is shared between signed-in users/devices.

## Privacy and safety boundaries

- Only donors who switch availability on and keep their profile visible appear in the donor directory.
- Map sharing is optional. Donors must explicitly consent; map coordinates are rounded to approximate-area precision and never show a home address.
- Donor phone numbers are stored separately and are readable only by the donor who owns the profile.
- The public blood-request feed shows coordination details only. Patient names, contact numbers and private notes are stored separately and are readable only by the request owner and donors with an accepted offer.
- Donation history is private to the donor and is labelled self-reported; it is not proof of medical eligibility or a verified donation.
- Only facilities marked both verified and published appear in the hospital directory. Do not mark a facility verified without checking authoritative information.
- This is a community coordination tool, not a licensed blood bank, medical triage service or emergency response system. Blood compatibility, donor eligibility, screening and final arrangements must be handled by authorized medical professionals.
- Do not upload medical reports, government IDs, diagnoses or other sensitive records.
- Before public launch, arrange a security/privacy review, abuse reporting, data deletion/export workflow, audit logging, rate limiting, and a verified hospital/blood-bank process. The donor directory is not proof of medical eligibility.
- Enable Supabase leaked-password protection in Auth settings using the [Supabase password-security guide](https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection).

## Troubleshooting

- **"Database is not configured"**: check the URL/key in `supabase-config.js`.
- **Email confirmation link returns to the wrong page**: add the exact GitHub Pages site URL and dashboard redirect path in Supabase Auth URL Configuration.
- **"relation does not exist"**: confirm that `supabase/schema.sql` and every timestamped SQL file in `supabase/migrations/` have been applied to the correct Supabase project, in ascending filename order.
- **Permission / RLS errors**: rerun the SQL schema and confirm the user is signed in. Do not disable RLS to fix an error.
- **Website still shows the old demo message**: the pull request is not merged or GitHub Pages is publishing a different branch. Confirm the Pages source after merging.
