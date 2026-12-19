create table public.customers (
  id uuid primary key,
  user_id uuid not null,
  email text not null
);

create table public.bookings (
  id uuid primary key,
  user_id uuid not null,
  starts_at timestamptz not null
);
alter table public.bookings enable row level security;
create policy "own bookings" on public.bookings
  for select to authenticated using ((select auth.uid()) = user_id);

create table public.invoices (
  id uuid primary key,
  user_id uuid not null,
  total_cents integer not null
);
alter table public.invoices enable row level security;
create policy "manage invoices" on public.invoices
  for all using (true);

create table public.announcements (
  id uuid primary key,
  body text not null
);
alter table public.announcements enable row level security;
create policy "everyone can read announcements" on public.announcements
  for select using (true);

create table public.notes (
  id uuid primary key,
  user_id uuid not null,
  body text not null
);
alter table public.notes enable row level security;
create policy "read notes" on public.notes
  for select using (user_id is not null);

create table public.settings (
  id uuid primary key,
  value text not null
);
alter table public.settings enable row level security;
create policy "admins change settings" on public.settings
  for update using ((auth.jwt() -> 'user_metadata' ->> 'role') = 'admin');

create view public.booking_totals as
  select user_id, count(*) from public.bookings group by user_id;

create view public.my_bookings with (security_invoker = true) as
  select id, starts_at from public.bookings;
