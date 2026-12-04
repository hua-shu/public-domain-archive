-- Typography section: type specimen books from the Internet Archive (source 'ia'),
-- one row per page. Adds a `description` column (page OCR text) and includes it
-- in full-text search so typeface names printed on a page are findable.
-- Run after 003, once no import is running (rebuilding search_text locks the table
-- for up to a minute or two). Safe to re-run.

alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga', 'cma', 'wellcome', 'rijks', 'loc', 'si', 'nypl', 'ia'));

alter table public.items add column if not exists description text;

-- Rebuild the generated search column with description (lowest weight).
drop index if exists public.items_search_text_idx;
alter table public.items drop column if exists search_text;
alter table public.items add column search_text tsvector generated always as (
  setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
  setweight(to_tsvector('english', coalesce(artist, '')), 'B') ||
  setweight(to_tsvector('english', coalesce(classification, '') || ' ' || coalesce(medium, '')), 'C') ||
  setweight(to_tsvector('english', coalesce(date_text, '') || ' ' || coalesce(description, '')), 'D')
) stored;
create index if not exists items_search_text_idx on public.items using gin (search_text);

-- search_items gains exclude_medium so the main Collections view can leave out
-- the typography pages (they have their own section). Drop the old signature
-- first: PostgREST can't choose between overloaded functions.
drop function if exists public.search_items(text, text[], int, int, text, int, int);
create or replace function public.search_items(
  q              text    default null,
  sources        text[]  default null,
  year_min       int     default null,
  year_max       int     default null,
  medium         text    default null,
  result_limit   int     default 60,
  result_offset  int     default 0,
  exclude_medium text    default null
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
    and (nullif(search_items.exclude_medium, '') is null
         or i.classification is distinct from search_items.exclude_medium)
  order by rank desc, i.browse_key
  limit  least(greatest(coalesce(search_items.result_limit, 60), 1), 200)
  offset greatest(coalesce(search_items.result_offset, 0), 0);
$$;

grant execute on function public.search_items(text, text[], int, int, text, int, int, text) to anon, authenticated;
