-- Title A–Z ignores leading punctuation, so "_Roses de Nice_" sorts under R and
-- "[Untitled]" under U instead of all coming before A.
-- Run after 005. Safe to re-run. Building the index takes ~10–30 s.

create index if not exists items_title_sort_idx
  on public.items (lower(regexp_replace(title, '^[^[:alnum:]]+', '')), browse_key);
drop index if exists public.items_title_browse_idx;  -- replaced by items_title_sort_idx

-- Same as 005 except the 'title' sort expression, which must match the index above.
create or replace function public.search_items_impl(
  p_q text, p_sources text[], p_year_min int, p_year_max int, p_medium text,
  p_limit int, p_offset int, p_exclude_medium text, p_media text[], p_sort text, p_seed text
)
returns table (
  id text, source text, source_id text, source_url text, license text,
  title text, artist text, date_text text, year_start int, medium text,
  classification text, thumb_url text, image_url text, colors jsonb,
  rank real, total_count bigint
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

  -- Capped count: exact up to 10,000, otherwise 10,001.
  execute format('select count(*) from (select 1 from public.items i where %s limit 10001) c', cond)
    into total
    using tsq, p_sources, p_year_min, p_year_max, p_medium, p_media, p_exclude_medium;

  cols := 'i.id, i.source, i.source_id, i.source_url, i.license, i.title, i.artist, i.date_text,
           i.year_start, i.medium, i.classification, i.thumb_url, i.image_url, i.colors,
           case when $1 is null then 0::real else ts_rank_cd(i.search_text, $1) end as rank,
           $8::bigint as total_count';

  if srt = 'shuffle' then
    -- Start at a seed-chosen point in the stable mixed order and wrap around:
    -- each Shuffle shows a different slice, and paging stays consistent.
    return query execute format(
      'select x.id, x.source, x.source_id, x.source_url, x.license, x.title, x.artist, x.date_text,
              x.year_start, x.medium, x.classification, x.thumb_url, x.image_url, x.colors,
              x.rank, x.total_count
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
            total, start, lim, off;
    return;
  end if;

  ord := case srt
    when 'oldest' then 'i.year_start asc nulls last, i.browse_key'
    when 'newest' then 'i.year_start desc nulls last, i.browse_key'
    when 'title'  then $o$lower(regexp_replace(i.title, '^[^[:alnum:]]+', '')) asc nulls last, i.browse_key$o$
    else case when tsq is null then 'i.browse_key' else 'rank desc, i.browse_key' end
  end;

  return query execute format(
    'select %s from public.items i where %s order by %s limit $10 offset $11', cols, cond, ord)
    using tsq, p_sources, p_year_min, p_year_max, p_medium, p_media, p_exclude_medium,
          total, start, lim, off;
end;
$$;
