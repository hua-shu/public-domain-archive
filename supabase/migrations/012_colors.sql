-- 012: color filter for paintings. Adds items.color_tags (a painting's main named colors,
-- filled in by importer/colors/apply.py; items.colors holds the measured shares and palette)
-- and a `color_tags` filter on search_items: every chosen color must be present. With colors
-- chosen and no other sort or search words, results are ordered by how much of them a work has.
-- Run after 011. Safe to re-run.

alter table public.items add column if not exists color_tags text[];
create index if not exists items_color_tags_idx on public.items using gin (color_tags);

-- Both functions gain a parameter: drop the 011 signatures.
drop function if exists public.search_items(text, text[], int, int, text, int, int, text, text[], text, text, text[], text[], text, text[]);
drop function if exists public.search_items_impl(text, text[], int, int, text, int, int, text, text[], text, text, text[], text[], text, text[]);

create or replace function public.search_items_impl(
  p_q text, p_sources text[], p_year_min int, p_year_max int, p_medium text,
  p_limit int, p_offset int, p_exclude_medium text, p_media text[], p_sort text, p_seed text,
  p_type_classes text[], p_collections text[], p_book text, p_movements text[], p_color_tags text[]
)
returns table (
  id text, source text, source_id text, source_url text, license text,
  title text, artist text, date_text text, year_start int, medium text,
  classification text, thumb_url text, image_url text, colors jsonb,
  type_classes text[], book_id text, page_no int, movements text[], rank real, total_count bigint
)
language plpgsql
stable
set search_path = public, extensions
as $$
declare
  tsq   tsquery := case when nullif(trim(p_q), '') is null then null
                        else websearch_to_tsquery('english', p_q) end;
  srt   text := coalesce(nullif(p_sort, ''), 'relevance');
  lim   int  := least(greatest(coalesce(p_limit, 60), 1), 200);
  off   int  := greatest(coalesce(p_offset, 0), 0);
  start text := md5(coalesce(p_seed, ''));
  cond  text := 'true';
  cols  text;
  ord   text;
  total bigint;
begin
  if tsq is not null then cond := cond || ' and i.search_text @@ $1'; end if;
  if cardinality(p_sources) > 0 then cond := cond || ' and i.source = any ($2)'; end if;
  if p_year_min is not null then cond := cond || ' and i.year_start >= $3'; end if;
  if p_year_max is not null then cond := cond || ' and i.year_start <= $4'; end if;
  if nullif(p_medium, '') is not null then cond := cond || ' and i.classification = $5'; end if;
  if cardinality(p_media) > 0 then cond := cond || ' and i.classification = any ($6)'; end if;
  if nullif(p_exclude_medium, '') is not null then
    cond := cond || ' and i.classification is distinct from $7';
  end if;
  if cardinality(p_type_classes) > 0 then cond := cond || ' and i.type_classes && $12'; end if;
  if cardinality(p_collections) > 0 then cond := cond || ' and i.collection = any ($13)'; end if;
  if nullif(p_book, '') is not null then cond := cond || ' and i.book_id = $14'; end if;
  if cardinality(p_movements) > 0 then cond := cond || ' and i.movements && $15'; end if;
  -- Colors: every chosen color must be one of the painting's main colors.
  if cardinality(p_color_tags) > 0 then cond := cond || ' and i.color_tags @> $16'; end if;

  -- Capped count: exact up to 10,000, otherwise 10,001.
  execute format('select count(*) from (select 1 from public.items i where %s limit 10001) c', cond)
    into total
    using tsq, p_sources, p_year_min, p_year_max, p_medium, p_media, p_exclude_medium,
          null::bigint, null::text, null::int, null::int, p_type_classes, p_collections, p_book, p_movements, p_color_tags;

  cols := 'i.id, i.source, i.source_id, i.source_url, i.license, i.title, i.artist, i.date_text,
           i.year_start, i.medium, i.classification, i.thumb_url, i.image_url, i.colors, i.type_classes,
           i.book_id, i.page_no, i.movements,
           case when $1 is null then 0::real else ts_rank_cd(i.search_text, $1) end as rank,
           $8::bigint as total_count';

  if srt = 'shuffle' then
    -- Start at a seed-chosen point in the stable mixed order and wrap around:
    -- each Shuffle shows a different slice, and paging stays consistent.
    return query execute format(
      'select x.id, x.source, x.source_id, x.source_url, x.license, x.title, x.artist, x.date_text,
              x.year_start, x.medium, x.classification, x.thumb_url, x.image_url, x.colors, x.type_classes,
              x.book_id, x.page_no, x.movements, x.rank, x.total_count
       from (
         (select %1$s, 0 as part, i.browse_key from public.items i
           where %2$s and i.browse_key >= $9 order by i.browse_key limit $10 + $11)
         union all
         (select %1$s, 1 as part, i.browse_key from public.items i
           where %2$s and i.browse_key < $9 order by i.browse_key limit $10 + $11)
       ) x
       order by x.part, x.browse_key
       limit $10 offset $11', cols, cond)
      using tsq, p_sources, p_year_min, p_year_max, p_medium, p_media, p_exclude_medium,
            total, start, lim, off, p_type_classes, p_collections, p_book, p_movements, p_color_tags;
    return;
  end if;

  ord := case srt
    when 'page'   then 'i.page_no asc nulls last, i.id'
    when 'oldest' then 'i.year_start asc nulls last, i.browse_key'
    when 'newest' then 'i.year_start desc nulls last, i.browse_key'
    when 'title'  then $o$lower(regexp_replace(i.title, '^[^[:alnum:]]+', '')) asc nulls last, i.browse_key$o$
    else case when tsq is null then 'i.browse_key' else 'rank desc, i.browse_key' end
  end;
  -- With colors chosen and no other sort, show the works with the most of those colors first.
  if cardinality(p_color_tags) > 0 and srt = 'relevance' and tsq is null then
    ord := $o$(select sum(coalesce((i.colors->'shares'->>c)::real, 0)) from unnest($16) c) desc, i.browse_key$o$;
  end if;

  return query execute format(
    'select %s from public.items i where %s order by %s limit $10 offset $11', cols, cond, ord)
    using tsq, p_sources, p_year_min, p_year_max, p_medium, p_media, p_exclude_medium,
          total, start, lim, off, p_type_classes, p_collections, p_book, p_movements, p_color_tags;
end;
$$;

-- Public entry point.
create or replace function public.search_items(
  q              text    default null,
  sources        text[]  default null,
  year_min       int     default null,
  year_max       int     default null,
  medium         text    default null,
  result_limit   int     default 60,
  result_offset  int     default 0,
  exclude_medium text    default null,
  media          text[]  default null,
  sort           text    default null,
  seed           text    default null,
  type_classes   text[]  default null,
  collections    text[]  default null,
  book           text    default null,
  movements      text[]  default null,
  color_tags     text[]  default null
)
returns table (
  id text, source text, source_id text, source_url text, license text,
  title text, artist text, date_text text, year_start int, medium text,
  classification text, thumb_url text, image_url text, colors jsonb,
  type_classes text[], book_id text, page_no int, movements text[], rank real, total_count bigint
)
language sql
stable
set search_path = public, extensions
as $$
  select * from public.search_items_impl(
    search_items.q, search_items.sources, search_items.year_min, search_items.year_max,
    search_items.medium, search_items.result_limit, search_items.result_offset,
    search_items.exclude_medium, search_items.media, search_items.sort, search_items.seed,
    search_items.type_classes, search_items.collections, search_items.book, search_items.movements, search_items.color_tags);
$$;

revoke all on function public.search_items_impl(text, text[], int, int, text, int, int, text, text[], text, text, text[], text[], text, text[], text[]) from public;
grant execute on function public.search_items_impl(text, text[], int, int, text, int, int, text, text[], text, text, text[], text[], text, text[], text[])
  to anon, authenticated;
grant execute on function public.search_items(text, text[], int, int, text, int, int, text, text[], text, text, text[], text[], text, text[], text[])
  to anon, authenticated;

-- Bulk writer for importer/colors/apply.py: rows = [{"id", "colors", "tags"}, ...].
-- Only the service role may call it.
create or replace function public.set_item_colors(rows jsonb)
returns int
language sql
set search_path = public
as $$
  with u as (
    update public.items i set colors = r.colors, color_tags = r.tags
    from jsonb_to_recordset(rows) as r(id text, colors jsonb, tags text[])
    where i.id = r.id
    returning 1
  )
  select count(*)::int from u;
$$;
revoke all on function public.set_item_colors(jsonb) from public, anon, authenticated;
grant execute on function public.set_item_colors(jsonb) to service_role;
