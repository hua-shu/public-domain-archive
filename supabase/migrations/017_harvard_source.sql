-- 017: allow Harvard Library (Houghton TypTS type specimens, 2026-12-11) as a source.
alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga','cma','wellcome','rijks','loc','si','nypl','ia','commons','mdz','polona','newberry','bpl','met','harvard'));
