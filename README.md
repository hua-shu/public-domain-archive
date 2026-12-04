# Public Domain Archive

Search across public domain images from museums and libraries:

| Source | Code | License | Images | How it's imported |
|---|---|---|---|---|
| National Gallery of Art | `nga` | CC0 | IIIF | CSV dumps on GitHub, paintings first |
| Cleveland Museum of Art | `cma` | CC0 | CDN JPEG | Open Access API |
| Rijksmuseum | `rijks` | Public Domain Mark | IIIF | Linked Art search API; copyrighted images skipped |
| Wellcome Collection | `wellcome` | Public Domain Mark / CC0 | IIIF | Catalogue works API, split by century (10k cap per query) |
| Library of Congress | `loc` | No known restrictions | JPEG | Only collections LoC lists as "no known restrictions on publication" |

Smithsonian (`si`) and NYPL (`nypl`) are allowed by the schema but need API keys and aren't implemented yet.

### Typography section

A separate section of the site (header switch **Collections | Typography**) holds type specimen books scanned by the Internet Archive (source `ia`), starting with the American Type Founders catalogues listed at [luc.devroye.org/fonts-73416.html](https://luc.devroye.org/fonts-73416.html). The four Google Books scans on that page are skipped: Google Books page images can't be reused this way.

- Each **page** is one item. Images come from the Archive's IIIF server.
- The page's OCR text is stored in `description` and searched with the lowest weight, so a search for a typeface name ("Caslon", "Cheltenham") finds the pages that show it. When the OCR contains a "… SERIES" heading, it's used in the title, e.g. *Outing Series — Desk Book of Type Specimens (1898), p. 400*.
- Books are only imported when the Archive marks them public domain (Public Domain Mark, "not in copyright", or published in the US without a copyright notice), or they were published in 1930 or earlier.
- To add more books, append `(identifier, short title, publisher)` to `TYPE_BOOKS` in the importer and run `--sources typography`. The OCR files (~20 MB per book) are cached in `importer/.cache/ia/`.
- More specimen books come from the Library of Congress (`LOC_TYPE_BOOKS`, `--sources loc_typography`) and Wikimedia Commons categories (`COMMONS_TYPE_CATEGORIES`, `--sources commons_typography`, needs migration `009`). Commons rate-limits anonymous clients, so that import pauses between requests. HathiTrust was checked and left out: it blocks automated access.
- Pages are grouped by book (`book_id`, `page_no`, migration `010`). The detail view shows nearby pages from the same book, and "See all pages" opens the book in page order (`search_items(book => ..., sort => 'page')`).
- The main Collections view excludes these pages (`exclude_medium => 'typography'`).

```
importer/import_museums.py  →  Supabase Postgres (items + search_items)  →  web/ (static, Netlify)
```

Images are never copied. The app stores and hotlinks the museums' own image URLs: IIIF for NGA, and the open-access CDN for CMA, which has no IIIF.

The Art Institute of Chicago was the original second source, but its IIIF server now sits behind a Cloudflare challenge that blocks images embedded on other sites, so it was replaced (`002_replace_aic_with_nga.sql`).

## Setup

1. **Database.** In the Supabase dashboard, open SQL Editor, then run the files in `supabase/migrations/` in order (`001` to `010`). All are safe to re-run. Run `004` while no import is running: it rebuilds the search column. They create:
   - `items`, with a weighted generated `search_text` tsvector, a nullable `embedding vector(768)`, and RLS that makes the table public read-only
   - `search_items(q, sources, year_min, year_max, medium, result_limit, result_offset, exclude_medium, media, sort, seed, type_classes)`. `sort` is `relevance` (default), `oldest`, `newest`, `title` or `shuffle`. Each sort has an index, and `total_count` stops at 10,001, so pages stay fast on the full table.

   - `type_classes`: typeface classes for typography pages (blackletter, oldstyle, transitional, modern, slab, grotesque, geometric, humanist, engraved, script, display, ornament). The importer assigns them by matching typeface names printed on each page against `TYPEFACE_CLASS_NAMES`. This is a text match, not image recognition: about half the pages get a class, and some are wrong.

2. **Import.** Copy `.env.example` to `.env`, then fill in `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. Uses the Python standard library only (3.9+).
   ```bash
   python3 importer/import_museums.py                 # 2,000 per museum
   python3 importer/import_museums.py --limit 15000   # full run
   python3 importer/import_museums.py --sources wellcome,rijks,loc --limit 15000
   python3 importer/import_museums.py --sources typography --limit 100000   # every page of every book
   python3 importer/import_museums.py --limit 100 --dry-run sample.jsonl
   ```
   NGA has no search API: the importer downloads two CSVs from github.com/NationalGalleryOfArt/opendata (~175 MB, cached in `importer/.cache/`; `--refresh` re-downloads). NGA works are a deterministic sample across the whole collection, which is mostly prints and drawings.

   The import is an idempotent upsert on `id` (`nga:<id>` / `cma:<id>`), so re-running it refreshes rows.

3. **Frontend.** Put the project URL and the **anon/publishable** key (never the service role key) in `web/config.js`. Deploy by connecting the repo to Netlify (`netlify.toml` publishes `web/` and lets Netlify's image CDN resize and cache thumbnails from the museum hosts it lists). Netlify Drop also works, but without `netlify.toml` the CDN isn't set up and thumbnails fall back to the museums' own URLs. To run it locally:
   ```bash
   python3 -m http.server -d web 8000
   ```

## Search behaviour

- `q` uses `websearch_to_tsquery('english', …)`, so quoted phrases, `or` and `-exclude` work. Matches are ranked with `ts_rank_cd`. The weights are title (A) > artist (B) > type and medium (C) > date (D).
- An empty `q` browses all works in a stable shuffled order (`browse_key = md5(id)`).
- `medium` filters on the normalized `classification`: painting, drawing, print, photograph, book, textile, sculpture, ceramics, glass, metalwork, jewelry, furniture, other.
- `year_start` is the earliest year. Negative values mean BCE.
- Each row also returns `rank` and `total_count`.

## Phase 2 (planned)

Compute CLIP/SigLIP embeddings from `thumb_url` and store them in `embedding`. Then add an HNSW index and a `hybrid_search_items` function that fuses the full-text and vector rankings with reciprocal rank fusion (`1/(k + rank)`).

## Favorites

Visitors can save pages and write a note on each. Saves live only in the visitor's browser (`localStorage`, key `pda.saved.v1`); nothing is sent to Supabase. The Favorites section offers:

- **Download**: a zip (built in the browser by `web/zip.js`) with `notes.md`, `specimens.json` and up to 200 images at 1,600px. On Netlify the images come through the site's image CDN, so museums that block cross-site downloads (Cleveland) still work; locally they're fetched directly and any that fail are listed by link.
- **Copy**: the same notes as Markdown text with image links, on the clipboard.
