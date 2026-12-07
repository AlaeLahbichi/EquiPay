-- Avis 👍 / 👎 sur les réponses de l'assistant (structure uniquement, aucune donnée).
-- Les avis négatifs servent à compléter la base de connaissances et le prochain entraînement.
create table public.chat_feedback (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  question    text not null check (length(question) between 1 and 1000),
  answer      text not null check (length(answer) between 1 and 4000),
  rating      smallint not null check (rating in (-1, 1)),
  comment     text check (comment is null or length(comment) <= 500),
  created_at  timestamptz not null default now()
);

create index chat_feedback_rating on public.chat_feedback (rating, created_at desc);

alter table public.chat_feedback enable row level security;

-- Chacun ajoute et relit seulement ses propres avis
create policy chat_feedback_insert on public.chat_feedback for insert to authenticated
  with check (user_id = (select auth.uid()));
create policy chat_feedback_select on public.chat_feedback for select to authenticated
  using (user_id = (select auth.uid()));
