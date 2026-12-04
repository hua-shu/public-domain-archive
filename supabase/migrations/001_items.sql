-- Public domain image archive: items table + full-text search.
-- Run in the Supabase SQL editor (or `supabase db push`).

create extension if not exists vector with schema extensions;

create table if not exists public.items (
  id             text primary key,               -- '<source>:<source_id>', e.g. 'aic:27992'
  source         text not null check (source in ('aic', 'cma')),
  source_id      text not null,
  source_url     text not null,                  -- object page on the museum site
  license        text not null default 'CC0-1.0',
  title          text not null default 'Untitled',
  artist         text,
  date_text      text,                           -- display date, e.g. 'c. 1765'
  year_start     int,                            -- negative = BCE
  medium         text,                           -- raw medium/technique text
  classification text,                           -- normalized category (painting, print, ...)
  thumb_url      text not null,                  -- remote image URL (IIIF for AIC); never copied
  image_url      text not null,
  colors         jsonb,                          -- e.g. {"dominant": {"h":40,"s":15,"l":34}}
  search_text    tsvector generated always as (
                   setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
                   setweight(to_tsvector('english', coalesce(artist, '')), 'B') ||
                   setweight(to_tsvector('english', coalesce(classification, '') || ' ' || coalesce(medium, '')), 'C') ||
                   setweight(to_tsvector('english', coalesce(date_text, '')), 'D')
                 ) stored,
  browse_key     text generated always as (md5(id)) stored,  -- stable shuffle for browsing w/o a query
  embedding      extensions.vector(768),           -- phase 2 (CLIP/SigLIP)
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),
  unique (source, source_id)
);

create index if not exists items_search_text_idx    on public.items using gin (search_text);
create index if not exists items_year_start_idx     on public.items (year_start);
create index if not exists items_source_idx         on public.items (source);
create index if not exists items_classification_idx on public.items (classification);
create index if not exists items_browse_key_idx     on public.items (browse_key);
-- Phase 2: create index on public.items using hnsw (embedding extensions.vector_cosine_ops);

-- Public read-only access; writes go through the service role key (bypasses RLS).
alter table public.items enable row level security;
drop policy if exists "items are publicly readable" on public.items;
create policy "items are publicly readable" on public.items
  for select to anon, authenticated using (true);

-- Full-text search with filters. Empty q = browse (stable shuffled order).
-- Note: limit/offset are named result_limit/result_offset because `limit` and
-- `offset` are SQL keywords and reserved query params in PostgREST.
create or replace function public.search_items(
  q             text    default null,
  sources       text[]  default null,
  year_min      int     default null,
  year_max      int     default null,
  medium        text    default null,
  result_limit  int     default 60,
  result_offset int     default 0
)
returns table (
  id text, source text, source_id text, source_url text, license text,
  title text, artist text, date_text text, year_start int, medium text,
  classification text, thumb_url text, image_url text, colors jsonb,
  rank real, total_count bigint
)
language sql
stable
set search_path = public, extensions
as $$
  with p as (
    select case
             when nullif(trim(search_items.q), '') is null then null
             else websearch_to_tsquery('english', search_items.q)
           end as tsq
  )
  select i.id, i.source, i.source_id, i.source_url, i.license,
         i.title, i.artist, i.date_text, i.year_start, i.medium,
         i.classification, i.thumb_url, i.image_url, i.colors,
         case when p.tsq is null then 0::real
              else ts_rank_cd(i.search_text, p.tsq) end as rank,
         count(*) over () as total_count
  from public.items i, p
  where (p.tsq is null or i.search_text @@ p.tsq)
    and (search_items.sources is null or cardinality(search_items.sources) = 0
         or i.source = any (search_items.sources))
    and (search_items.year_min is null or i.year_start >= search_items.year_min)
    and (search_items.year_max is null or i.year_start <= search_items.year_max)
    and (nullif(search_items.medium, '') is null or i.classification = search_items.medium)
  order by rank desc, i.browse_key
  limit  least(greatest(coalesce(search_items.result_limit, 60), 1), 200)
  offset greatest(coalesce(search_items.result_offset, 0), 0);
$$;

grant execute on function public.search_items(text, text[], int, int, text, int, int) to anon, authenticated;
