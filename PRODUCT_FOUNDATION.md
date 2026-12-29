# Raktasetu product foundation — phase 1

This is an additive migration for the existing Supabase schema. It does not drop tables or delete user records.

## Apply safely
1. Back up the Supabase project before applying schema changes.
2. Open Supabase SQL Editor and run `supabase/migrations/20261229_product_foundation.sql`.
3. Review the output for errors. Do not disable Row Level Security to work around policy errors.
4. Assign the admin role only through trusted Supabase Auth server-side app_metadata. Never set admin role from user_metadata or browser code.

## What this migration adds
- Tightens profile reads to owner/admin; donor names are surfaced only through the existing purpose-built donor directory.
- Prevents users from changing their own account role.
- Adds opt-in coarse donor map coordinates, location-sharing consent, profile visibility and verification metadata.
- Adds a map-safe donor view with rounded coordinates; donors who revoke consent disappear from the view.
- Adds a verified healthcare facility directory. No facility records are seeded.
- Adds private donation history, recipient-only in-app notifications and preferences.
- Adds server-owned request-match records and admin-readable audit events.
- Adds indexes for common donor, facility, notification and matching queries.

## Important implementation boundaries
- This migration establishes database primitives; it does not yet implement a trusted matching worker, email/SMS delivery, AI chat backend, map UI, or admin console.
- Only verified facilities should be listed as verified. Admin verification must be performed by trusted operators after checking authoritative sources.
- Donor verification and military/service-personnel verification are distinct. A self-declared status is not a verified badge.
- Approximate map points are rounded to about kilometre-scale precision. Do not collect or publish exact home addresses.
- Donor eligibility, component compatibility, donation intervals and transfusion decisions must be reviewed by qualified blood-bank professionals.
- The current GitHub Pages client cannot safely host privileged admin operations or AI provider secrets. Those require a trusted server/edge function and server-side authorization.
