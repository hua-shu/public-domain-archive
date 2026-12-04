-- 009: allow Wikimedia Commons ('commons') as a source, for the type specimen
-- pages imported from Commons categories. Safe to re-run.
alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga', 'cma', 'wellcome', 'rijks', 'loc', 'si', 'nypl', 'ia', 'commons'));
