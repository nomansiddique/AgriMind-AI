-- AgriMind AI feedback table. Run this once in Supabase SQL Editor.
create table if not exists public.feedback (
  id bigint generated always as identity primary key,
  tool text not null,
  input_text text,
  result text,
  correct boolean not null,
  correct_label text,
  city text,
  created_at timestamptz not null default now()
);

alter table public.feedback enable row level security;

-- App (anon key) sirf feedback BHEJ sakti hai, parh nahi sakti.
-- Data sirf tum Supabase dashboard se dekho ge.
drop policy if exists "anon can insert feedback" on public.feedback;
create policy "anon can insert feedback"
  on public.feedback
  for insert
  to anon
  with check (true);

-- Data API ko sirf insert ki ijazat (select/update/delete nahi).
grant usage on schema public to anon;
grant insert on public.feedback to anon;
grant usage, select on sequence public.feedback_id_seq to anon;

-- Harvest weather alerts: farmers register email + city + harvest date.
create table if not exists public.alerts (
  id bigint generated always as identity primary key,
  email text not null,
  city text not null,
  crop text not null default 'Wheat',
  harvest_date date not null,
  created_at timestamptz not null default now()
);
alter table public.alerts enable row level security;
drop policy if exists "anon can insert alerts" on public.alerts;
create policy "anon can insert alerts"
  on public.alerts for insert to anon with check (true);
grant usage on schema public to anon;
grant insert on public.alerts to anon;
grant usage, select on sequence public.alerts_id_seq to anon;
