# Raktasetu — connect a real shared database

This build uses **Supabase Auth + PostgreSQL**. Unlike the old browser demo, accounts, donor availability and blood requests are stored in a shared hosted database and can be accessed from different devices after setup.

## One-time setup (no Render required)

1. Create a project at https://supabase.com/dashboard (the free tier is suitable for an initial student prototype; check current limits).
2. Wait until the database is ready.
3. Open **SQL Editor → New query**.
4. Open `supabase/schema.sql` in this repository, copy the complete contents, paste it into the SQL Editor and click **Run**. This creates the baseline profile, donor and blood-request tables. Then run every timestamped `.sql` file in `supabase/migrations/` in ascending filename order. Those additive migrations add the live dashboard features, access controls and real-time workflows; run each only once and in order.
5. In Supabase, open **Project Settings → API**. Copy the **Project URL** and the **anon / publishable public key**. Never use the `service_role` or secret key in browser code.
6. Edit `supabase-config.js` in GitHub. Replace `https://YOUR-PROJECT-REF.supabase.co` and `YOUR_SUPABASE_ANON_PUBLIC_KEY` with your values, then commit.
7. In Supabase, open **Authentication → URL Configuration**. Set **Site URL** to `https://rahulpatil00271-svg.github.io/RaktSetu_Team_Project/` and add `https://rahulpatil00271-svg.github.io/RaktSetu_Team_Project/**` to **Redirect URLs**. The live page redirects back to `index.html#auth-callback` after Google sign-in.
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


## Google and phone OTP authentication

The login page now offers email/password, Google sign-in, and phone OTP. The browser code uses Supabase Auth only; it does not store OTPs or provider secrets.

### Google OAuth

1. In Google Cloud Console, create an OAuth 2.0 **Web application** client.
2. Add this exact authorized redirect URI to the Google OAuth client:
   `https://odwunxkhpuoidawrbhtr.supabase.co/auth/v1/callback`
3. In Supabase Dashboard, open **Authentication → Sign In / Providers → Google**, enable Google, and paste the Google Client ID and Client Secret.
4. Under **Authentication → URL Configuration**, set the Site URL to `https://rahulpatil00271-svg.github.io/RaktSetu_Team_Project/` and add `https://rahulpatil00271-svg.github.io/RaktSetu_Team_Project/**` to **Redirect URLs**. Add your local development URL too if you test locally.
5. First-time Google registration uses the role selected in the Create account tab. Existing Google logins preserve their saved role.

### Phone number OTP

1. In Supabase Dashboard, open **Authentication → Sign In / Providers → Phone** and enable phone authentication.
2. Configure a supported SMS provider (Twilio, MessageBird, Vonage, or another provider supported by Supabase) and enter its credentials.
3. In the Phone provider settings, enable **phone confirmations**. This is required for the signed-in dashboard flow to send an OTP when a Google/email user adds or changes their account phone number. With confirmations disabled, Supabase can update the number without sending a code.
4. Keep the OTP expiry and rate limits restrictive. Configure CAPTCHA and SMS abuse protections before public launch.
5. Enter phone numbers in international E.164 format, e.g. `+919876543210`.
6. New phone registrations collect the user's name and account role before sending the OTP. Existing phone login uses `shouldCreateUser: false`, so it cannot silently create an account.

**Important:** The frontend implementation is committed, but Google OAuth and SMS delivery will not work until the provider credentials are configured in the Supabase Dashboard. SMS delivery may incur charges. Follow India's applicable TRAI/DLT requirements before sending production SMS. Never put Google client secrets or SMS provider credentials in GitHub or browser JavaScript.

### Account verification in the dashboard

- The **Account verification** panel reads email and phone confirmation timestamps directly from the signed-in Supabase Auth user.
- Users can add or change their account mobile number after Google or email sign-in. Supabase sends a phone-change OTP; the frontend verifies it with the `phone_change` OTP type. The account phone is not the same field as the donor's private contact phone.
- Users can resend an email signup confirmation from the panel when their signed-in email is still unconfirmed.
- Donor profile review status is shown separately using `donor_profiles.verification_status`. Only an administrator-managed status can mark a donor profile as reviewed; users cannot self-mark as verified.
- A verified email or phone and an administrator-reviewed profile are identity/workflow checks, **not** medical eligibility, blood-group compatibility, or proof of a completed donation.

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

- **Google error: `provider is not enabled`**: this project has Google OAuth disabled. Go to **Supabase Dashboard → Authentication → Sign In / Providers → Google**, switch Google on, and save a valid Google OAuth Client ID and Client Secret. In Google Cloud Console, the OAuth client's authorized redirect URI must be exactly `https://odwunxkhpuoidawrbhtr.supabase.co/auth/v1/callback`. Then verify the GitHub Pages Site URL and Redirect URLs above.
- **Phone error: `Unsupported phone provider` / `phone_provider_disabled`**: this project has the phone provider disabled. Go to **Supabase Dashboard → Authentication → Sign In / Providers → Phone**, enable Phone, configure a supported SMS provider with its credentials, and enable **phone confirmations**. Without an SMS provider, Supabase cannot deliver OTPs.
- **A ten-digit Indian number is rejected by the form**: enter it in international E.164 format, for example `+919876543210`. But the production logs for this project's current errors show provider-disabled errors, not a phone-number-format error.
- **"Database is not configured"**: check the URL/key in `supabase-config.js`.
- **Email confirmation link returns to the wrong page**: add the exact GitHub Pages site URL and dashboard redirect path in Supabase Auth URL Configuration.
- **"relation does not exist"**: confirm that `supabase/schema.sql` and every timestamped SQL file in `supabase/migrations/` have been applied to the correct Supabase project, in ascending filename order.
- **Permission / RLS errors**: rerun the SQL schema and confirm the user is signed in. Do not disable RLS to fix an error.
- **Website still shows the old demo message**: the pull request is not merged or GitHub Pages is publishing a different branch. Confirm the Pages source after merging.
