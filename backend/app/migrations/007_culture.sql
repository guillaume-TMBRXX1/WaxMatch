-- Onglet Culture : réponses Discogs et Wikipedia mises en cache, et textes rédigés.
create table culture_cache (
    key        text primary key,
    data       jsonb not null,
    fetched_at timestamptz not null default now()
);
alter table culture_cache enable row level security;
