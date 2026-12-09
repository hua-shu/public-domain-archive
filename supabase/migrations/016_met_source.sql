-- 016: allow The Met as a source (lettering: writing books and alphabets, 2026-12-09).
-- Cooper Hewitt items use the existing 'si' source.
alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga','cma','wellcome','rijks','loc','si','nypl','ia','commons','mdz','polona','newberry','bpl','met'));
