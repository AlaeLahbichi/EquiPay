-- Catégories du budget personnalisées par l'utilisateur (structure uniquement, aucune donnée).
-- Une ligne par catégorie modifiée :
--   * catégorie de l'app (key = 'logement', 'courses'…) : renommée (name) et/ou masquée (hidden) ;
--   * catégorie créée par l'utilisateur (key = 'c_…') : nom, icône et couleur choisis dans l'app.
-- Les catégories de l'app restent définies dans le code ; sans ligne, elles s'affichent telles quelles.
create table public.budget_categories (
  user_id     uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  key         text not null check (key ~ '^[a-zA-Z0-9_]{1,30}$'),
  kind        text not null check (kind in ('income', 'expense')),
  name        text check (name is null or length(trim(name)) between 1 and 40),
  icon        text check (icon is null or char_length(icon) <= 30),
  color       text check (color is null or color ~ '^[0-9A-F]{6}$'),
  hidden      boolean not null default false,
  created_at  timestamptz not null default now(),
  primary key (user_id, key)
);

alter table public.budget_categories enable row level security;

-- Chacun ne lit et ne modifie que ses propres catégories
create policy budget_categories_own on public.budget_categories for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
