-- Allow the remaining Assemblage-style sources. Run after 002. Safe to re-run.
--   wellcome  Wellcome Collection
--   rijks     Rijksmuseum
--   loc       Library of Congress
--   si        Smithsonian (incl. Natural History)   -- needs an api.data.gov key
--   nypl      New York Public Library               -- needs an NYPL API token
--
-- license values in use: 'CC0-1.0', 'PDM-1.0' (Public Domain Mark),
-- 'NKR' (Library of Congress: no known restrictions on publication).

alter table public.items drop constraint if exists items_source_check;
alter table public.items add constraint items_source_check
  check (source in ('nga', 'cma', 'wellcome', 'rijks', 'loc', 'si', 'nypl'));
