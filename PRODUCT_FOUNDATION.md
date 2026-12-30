# Raktasetu product foundation — current schema

The current database release is built on top of `supabase/schema.sql`. The timestamped SQL files in `supabase/migrations/` are the additive release migrations and must be applied in ascending filename order. They preserve existing profiles, donor records and blood requests.

## Apply safely

1. Back up the Supabase project before changing production data.
2. For a new project, run `supabase/schema.sql` first.
3. Run the timestamped migrations in `supabase/migrations/` in ascending filename order.
4. Keep Row Level Security enabled. Do not disable RLS to work around permission errors.
5. Never place a service-role key or other secret in browser code.

## Current capabilities

- Purpose-built donor directory with donor names and approximate areas; donor contact numbers are stored separately and are visible only to their owner.
- Optional donor map sharing with explicit consent and rounded, approximate coordinates. A donor who turns availability or map consent off is removed from the map.
- Blood requests with normal, urgent and critical priority.
- Donor offer workflow: donors can respond to open requests; request owners can accept or decline; decisions generate in-app notifications.
- Patient name, request contact phone and private notes are separated from the public request feed. Only the request owner and accepted donors can read them.
- Private donation history with self-reported entries and automatically refreshed donor donation counts.
- Verified hospital directory. Only facilities explicitly marked both verified and published are visible; no hospital records are fabricated or automatically seeded.
- Recipient-only notifications with Supabase Realtime updates for requests and responses.

## Important boundaries

- The dashboard is a community coordination prototype, not a licensed blood bank, medical triage service or emergency response system.
- Blood compatibility, eligibility, screening, donation intervals and final arrangements must be confirmed by qualified medical professionals.
- A self-reported donation entry is not a verified donation certificate.
- Hospital listings require trusted manual verification. Bed availability and hospital reservations are not connected.
- Donor coordinates are approximate and must never be used to infer or reveal a home address.
- Email/SMS delivery, a verified admin console, rate limiting, abuse reporting, and a complete data export/deletion workflow still require separate implementation and review.
