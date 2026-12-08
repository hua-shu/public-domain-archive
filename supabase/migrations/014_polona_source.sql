-- 014: allow Polona (Biblioteka Narodowa, Warsaw) ('polona') as a source, for the type specimen
-- books imported from polona.pl. Safe to re-run.
alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga', 'cma', 'wellcome', 'rijks', 'loc', 'si', 'nypl', 'ia', 'commons', 'mdz', 'polona'));
