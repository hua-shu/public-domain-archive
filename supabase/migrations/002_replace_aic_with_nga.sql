-- Replace the Art Institute of Chicago (its IIIF images block hotlinking behind a
-- Cloudflare challenge) with the National Gallery of Art.
-- Run in the Supabase SQL editor after 001_items.sql. Safe to re-run.

delete from public.items where source = 'aic';

alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check check (source in ('nga', 'cma'));
