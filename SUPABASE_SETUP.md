# Raktasetu — connect a real shared database

This build uses **Supabase Auth + PostgreSQL**. Unlike the old browser demo, accounts, donor availability and blood requests are stored in a shared hosted database and can be accessed from different devices after setup.

## One-time setup (no Render required)

1. Create a project at https://supabase.com/dashboard (the free tier is suitable for an initial student prototype; check current limits).
2. Wait until the database is ready.
3. Open **SQL Editor → New query**.
4. Open `supabase/schema.sql` in this repository, copy the complete contents, paste it into the SQL Editor and click **Run**. This creates the profile, donor and blood-request tables, row-level security policies and a limited donor directory view.
5. In Supabase, open **Project Settings → API**. Copy the **Project URL** and the **anon / publishable public key**. Never use the `service_role` or secret key in browser code.
6. Edit `supabase-config.js` in GitHub. Replace `https://YOUR-PROJECT-REF.supabase.co` and `YOUR_SUPABASE_ANON_PUBLIC_KEY` with your values, then commit.
7. In Supabase, open **Authentication → URL Configuration**. Add the published GitHub Pages URL to **Site URL** and **Redirect URLs**, e.g. `https://rahulpatil00271-svg.github.io/raktasetu/**`.
8. In **Authentication → Providers → Email**, enable email/password sign-in and email confirmations. Configure the email provider before inviting real users; the default provider may have sending limits.
9. Merge the pull request in GitHub. Then go to **Settings → Pages** and publish the branch containing these changes (the PR base is `github-pages-frontend`).

## What works after setup

- Email/password account creation with Supabase email confirmation.
- Secure sign-in and sign-out.
- Donor profile: blood group, city, approximate area, private phone number, last donation date and voluntary availability toggle.
- Authenticated donor directory filtered by blood group and city.
- Blood requests: patient name, blood group, units, hospital, city/area, needed-by date and contact number.
- Request owners can mark their requests fulfilled.
- Data persists in PostgreSQL and is shared between signed-in users/devices.

## Privacy and safety boundaries

- Only donors who switch availability on appear in the donor directory.
- The directory view intentionally does not include donor phone numbers or exact coordinates.
- Donor phone number is readable only by its owner through the donor profile table.
- Open blood requests show the request contact number to authenticated users so the community can coordinate. Do not post without patient/guardian consent.
- This is an early community coordination prototype, not a licensed blood bank, medical triage service or emergency response system. Blood compatibility, eligibility, screening and final arrangements must be handled by authorized medical professionals.
- Do not upload medical reports, government IDs, diagnoses or other sensitive records.
- Before public launch, arrange a security/privacy review, abuse reporting, data deletion/export workflow, audit logging, rate limiting, and a verified hospital/blood-bank process. The donor directory is not proof of medical eligibility.

## Troubleshooting

- **"Database is not configured"**: check the URL/key in `supabase-config.js`.
- **Email confirmation link returns to the wrong page**: add the exact GitHub Pages site URL and dashboard redirect path in Supabase Auth URL Configuration.
- **"relation does not exist"**: run `supabase/schema.sql` in the correct Supabase project.
- **Permission / RLS errors**: rerun the SQL schema and confirm the user is signed in. Do not disable RLS to fix an error.
- **Website still shows the old demo message**: the pull request is not merged or GitHub Pages is publishing a different branch. Confirm the Pages source after merging.
