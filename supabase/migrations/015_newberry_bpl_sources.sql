-- Allow the Newberry Library and Boston Public Library (Digital Commonwealth) specimen images (2026-12-08).
alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga','cma','wellcome','rijks','loc','si','nypl','ia','commons','mdz','polona','newberry','bpl'));
