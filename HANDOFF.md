# Handoff: where the work stopped (2026-12-08)

Read this first when picking the project back up. **Current status is in "Status now" just below.** Everything after it is history, in date order; the newest sections are at the end of the file.

## Status now (2026-12-11)
- **Live site:** https://hua-shu.github.io/public-domain-archive/ (GitHub Pages; every push to `main` publishes `web/`). Assets at `?v=29`. Locally, `python3 -m http.server -d web 8000`.
- **Database:** Supabase project `cmkrwyeospoqgycdglch`; migrations 001–016 applied. Credentials are in `.env` (never commit it; it holds the service role key).
- **Sources in:** LoC, Wikimedia Commons, Internet Archive (first 55 books, 21 American, 11 European, 154 St Bride, 37 more, 23 in the fourth batch, 9 in the fifth batch), MDZ (21), Polona (48), Newberry/BPL (19), a lettering collection from the Met (235) and Cooper Hewitt (319, including 176 samplers), Harvard's Houghton Library (12 books, 617 pages), the Wellcome Collection (9 specimen books, 175 pages), plus the art museums. Every live typography page has been judged by eye and classed.
- **Latest work (2026-12-11):** Fifth IA batch: 9 books, all 1,000 pages judged by eye, 662 inserted (see the last section). Before that, Wellcome Collection specimen books: 9 books, all 393 pages judged by eye, 175 inserted (see the last section). Before that, Harvard Houghton Library type specimens: 13 books, all 1,146 pages judged by eye, 617 inserted (see the last section). Before that, the 4,129 "other" specimen pages were sorted by eye and then double-checked at a larger size (all 4,129 pages, LoC included; see the last section). Before that, new "Alphabets & writing books" collection: 235 Met and 319 Cooper Hewitt images (176 of them embroidered samplers) judged by eye and inserted (see the last section). Before that, a search of about 30 more libraries; 19 Newberry and Boston Public Library images judged by eye and inserted (2026-12-09, see the last section). Before that, Polona (Biblioteka Narodowa): 48 specimen books, every page judged by eye, 2,932 pages inserted (see the last section). Before that, fourth IA batch: 23 more specimen books, every page judged by eye, 2,764 pages inserted, then 2 racist silhouettes deleted (see the last section). Before that (2026-12-07): oldstyle audit (40 pages reclassed), Fry specimen dedup (360 pages deleted), Caslon specimen dedup (241), Figgins specimen dedup (175), Thorowgood specimen dedup (239), Wilson specimen dedup (85), Miller specimen dedup (11), same-year copies dedup (529: Enschedé, Montreal, Thompson vignettes, Caslon & Livermore), later-editions dedup (447: Enschedé, Blake & Garnett, later Fry, Caslon & Catherwood/Livermore), smaller-pairs dedup (30: Stephenson, Bessemer), ATF catalogue dedup (638), Fry & Caslon second pass (163), other families order-free pass (28), cross-source dedup (322), within-book dedup (92). Details in the last sections.
- **Dedup tools** (in `importer/review/`): `dedup_getbooks.py` fetches a book's live rows; `dedup_pairalign.py` aligns two editions and lists candidate repeats; `delete_ids.py deleted_<name>.json` deletes (and skips ids already in other `deleted_*.json`, unless they are live again). Candidates must still be checked by eye; side-by-side sheets were built ad hoc in the scratchpad.
- **Open items:**
  - Fry and Caslon had a second, order-free pass (see the last section). The other families had one too (28 more); all specimen families have now been run order-free. Cross-source copies (LoC/IA/Commons) are done too (see the last section).
  - Edition dedup is done for the Fry, Caslon, Figgins, Thorowgood, Wilson and Miller families, and for the same-year copies (Enschedé 1768, Bodoni 1788, Montreal 1865, Thompson 1828, Caslon & Livermore 1830). Later editions of Fry (to 1828), Caslon & Catherwood/Livermore (1805–1830), Blake & Garnett (1819–1830) and Enschedé (1743–1825) are done too. The smaller pairs (Gillé, Mozet, Stephenson, Lindauer, Rosart, Bessemer, Didot) are done too. The ATF catalogues are done too (order-free matching, top 1000 candidates).
  - Staatsbibliothek zu Berlin's ~1,900 specimens are blocked by robots.txt and bot checks (see the last section); asking Berlin for permission is the user's call.
  - Gallica (BnF), e-rara and Europeana stay out: their bot checks block automated access, and we don't bypass them.
- **Working rules from the user:** store IIIF URLs only, never copy images; stay within the paid Claude plan (no paid API; judge by eye in-session); ask before deleting outside the agreed cleanup categories; commit messages end with the Co-Authored-By line.

## Done and live (as of 2026-12-03; see "Status now" for current state)

- Migrations 001–012 are applied in Supabase (011 art movements, 012 painting colors; both run from the dashboard SQL Editor on 2026-12-03). Migration 010 added book grouping: the `book_id` and `page_no` columns, plus the `book` filter and the `page` sort.
- Sources: Library of Congress specimen books and Wikimedia Commons are imported.
- Site features:
  - "From this book" strip.
  - Favorites, renamed from "Saved". Pressing Save shows the message "Saved to your Favorites" with a link. Favorites live in browser localStorage under the key `pda.saved.v1`, and old `?section=saved` links still work.
  - Notes, Download (zip) and Copy.
- Web assets are at `?v=18`. Checked on localhost:8000 but **not deployed** to Netlify. Download through the Netlify image CDN is still untested.

## Library of Congress cleanup (history; finished in Session 4)

**Problem.** During the LoC import, tile.loc.gov rate-limited us (HTTP 429). So the blank-page check never ran: the ink-score caches were empty, and unscored pages count as "keep". The 11,162 live `loc:type/...` pages therefore still include:

1. **Blank pages:** many of them, including backs of leaves where only show-through from the other side is visible.
2. **Covers and endpapers:** usually the first and last pages of each book.
3. **Equipment ads:** presses, tools and machinery.
4. **Prose pages:** prefaces, indexes, price lists and instructions.

**Decisions made with the user:**

- Keep only pages that **show typography or fonts**:
  - display specimens
  - text specimens (paragraphs set to show a face, usually labelled with its name or size)
  - ornaments, borders, rules and initials
- Remove:
  - blank pages
  - plain covers, flyleaves, bookplates and endpapers (marbled ones too)
  - equipment pages
  - prose pages that don't show off a face
- Keep a cover only if its typography is prominent or it's aesthetically striking. Examples: the "Types of the Job Room" gilt cover (06006853), the "Specimen Book of Type Styles" label (16004767) and the Russian title cover (64051497).
- **Decided 2026-12-02: remove pictorial stock cuts** (eagles, ships, animals, seals, emblems, society badges, buildings, scenes).
  - **Keep** typographic ornaments: borders, corners, fleurons and vignettes (for example Fournier 06018136), rules and brass-rule shapes, frames, dingbats and initials. A mixed page stays if it's mostly ornament.
  - **Cut sections in finished books are removed** (`deleted_cuts_1.json`, 215 pages):
    - 01026424 pp. 305–447
    - 06006853 pp. 95–141
    - 09024437 pp. 158–289, except type and frame pages
    - 10003444 pp. 189–219
    - 09031566 pp. 560–591
    - 09024486 pp. 291–294
  - **For the other books**, look for cut sections with `range_sheet.py out.jpg <item>_<vol>:<from>-<to> ...`. The classification pass marks any scattered cut page "remove".

**Tooling** lives in `importer/review/`. The scripts read files next to themselves; run them with `python3 -I <script>` from that folder.

| File | What it is |
|---|---|
| `loc_live_ids.json` | All live LoC type page ids, grouped by book (`loc:type/<item>/<vol>`) |
| `dry_loc.jsonl` | LoC rows with `thumb_url` (IIIF service = everything before `/full/`) |
| `loc_ink.py` | Ink-scores every page **one request at a time**: 0.4s pause, backs off on 429. Writes scores to `importer/.cache/ia/loc_<item>_<vol>_ink2.json`, keyed by leaf = `sp - 1`. Saves each 200px image to `loc_thumbs200/`. Re-running skips pages already scored. At the end it writes `loc_blank_ids.json` (score < 0.05). |
| `loc_calibrate.txt` | Pages checked by eye as blank vs lightly printed. Use them to check or tune the 0.05 threshold before deleting. Heavy show-through pages (book 78311239) may score above 0.05. |
| `loc_text/` | OCR text per volume, keyed by `sp`. Six books have no OCR: 13021009, 41030868, 67047794, ltf89008894, rbpe.04602000, unk83007128. |
| `loc_equip.py` → `loc_equip_cands.json` | 232 pages whose OCR matches 2+ equipment words. **Many are false positives:** check each by eye before deleting. |
| `loc_review.py` | Built the 24-pages-per-book sample sheets (they were in the temporary scratchpad and may be gone; rebuild if needed). |

**State when stopped.** `loc_ink.py` was running in the background. It had finished 1 of 47 books (450 pages, 246 below 0.05). If it's no longer running, start it again from `importer/review/`; it resumes where it left off. Its images will then go to `importer/review/loc_thumbs200/`.

**Known by eye** (all page numbers are `sp`):

- `ltf89008894` (1892 Russian price list): about pp. 14–62 are presses and tools; remove them. Pp. 67 onward are ornaments and type; keep them.
- `09024486` (1894): about pp. 309–363 are equipment (binder, stereotyping outfit).

**Blank rule, checked and in use (later the same evening):**

- **What I checked:** on book 01026424, 58 of 60 random pages with ink < 0.05 were truly blank or a cover. The other 2 (pp. 105 and 121) were real pages of small, dense text that scored 0 at 200px.
- **The rule:** a page is blank only if **ink < 0.05 AND its OCR text is noise**. `importer/review/loc_blanks.py` applies this rule.
- **Book 01026424 is done:** 189 blank pages deleted, ids in `importer/review/deleted_blank_01026424.json`. Its remaining 57 pages with ink 0 but real OCR text were kept and still need a look by eye (some are show-through pages that the OCR read).
- **Books without OCR** need a visual check; the script skips them.
- **The ink job copies:** the running ink job wrote its images to the scratchpad copy of the scripts, not to `importer/review/`. If the scratchpad is gone, re-run `loc_ink.py` from `importer/review/`.

- **Done for `ltf89008894` (Russian price list):** checked every page by eye from full sheets. Deleted 66 pages: pp. 3–8, 10–29 except 30 and 31, 32–64, and 120–126. These were blanks, intro, tools, machines, marbled paper samples, the price table and the index. Kept: p. 9 (typographic title), pp. 30–31 and pp. 65–119. Ids are in `importer/review/deleted_nonspecimen_ltf89008894.json`. Its ink-based blank check is no longer needed.

- **Done for `02018918` vol. 1 (Bodoni *Manuale*):** checked all 52 flagged pages by eye; all were blank backs of leaves or tissue guards. Deleted with `loc_blanks.py --delete`. This book still has many more blank backs whose OCR misread the bleed-through as text; catch those in the visual pass.
- **Done for `09024486` (1894 catalogue):** checked pp. 286–378 by eye. Deleted pp. 295–378 (57 pages: equipment, index, blanks). Kept pp. 286–294 (ornaments, initials, alphabet, calendar figures, stock cuts). Ids are in `deleted_nonspecimen_09024486.json`. Its blank check via `loc_blanks.py` still applies to the earlier pages.
- **Blanks done for `02018918` vol. 2 (136 pages) and `06006853` (48 pages):** all checked by eye on one sheet.

### Session 2 (2026-12-02, about 11:30 PM): progress

**Total deleted: 1,360 pages** (including 215 stock cuts). Every id is in `importer/review/deleted_*.json`. Count them with `cat deleted_*.json`.

- **Blanks:** done for every book that was fully scored at the time (16 books, plus 13021009 by eye). Each batch was checked by eye on a sheet made with `blank_sheet.py out.jpg <item>_<vol> ...`. Pages that looked faintly printed are in `held_blank.json`, which `loc_blanks.py` skips. Check those at full size later.
- **Covers and endpapers:** done for the 15 books listed in `edges_reviewed.json`; the deleted ids are in `deleted_edges_1.json`. Make the sheet for the next books with `edge_sheet.py out.jpg 4` (it skips books already reviewed). After deciding, add the books to `edges_reviewed.json`.
- **Equipment:** done for the candidates in finished books (`deleted_equipment_1.json`), mainly *Compact Specimens* (09031566) pp. 592–647, plus a few pages in 13010564, 16004767 and 23008855. Most OCR candidates were false alarms. For the remaining books, sheet their candidates and look at any catalogue section at the back.
- **No-OCR books:** 13021009 is done (131 blank). 41030868, unk83007128 and the rest of 67047794 are waiting on ink scores; for these, check every ink < 0.05 page on a sheet.
- **Ink scoring** (scratchpad copy of `loc_ink.py`) was still running at 11:30 PM, about 6,000 of 11,162 pages done. When it finishes, repeat: `loc_blanks.py` dry run → `blank_sheet.py` → check → `loc_blanks.py --delete` → `edge_sheet.py` → equipment sheet.
- Prose, index and contents pages are left for the classification pass.

### Session 2, continued (about 11:45 PM)

**Total deleted: 1,422 pages.**

- **Covers and endpapers:** also done for 06018136 vol. 2, 13021009 and 23008855 (`deleted_edges_2.json`).
- **Held-back pages reviewed** (`deleted_held_1.json`):
  - 37 show-through pages in 01026424, plus 11 pages in 10003444 and 21003580.
  - The 18 real text-specimen pages in 01026424 were kept.
  - `held_blank.json` now lists only pages to **keep**, which `loc_blanks.py` skips.
- **Books with zero blanks** get an empty `deleted_blank_<item>.json`, so `edge_sheet.py` includes them.
- **Mobile fixes** (web assets `?v=19`):
  - The detail panel was 696 px wide on phones; the single grid column is now `minmax(0, 1fr)`.
  - Favorites on phones no longer leaves an empty row where the search box was.
- **Netlify: the user said not to deploy yet** (2026-12-02). There's no deploy link on this machine (no CLI, no `.netlify/`, not a git repo). Wait until they ask, then ask how the site should be hosted.
- **Total deleted so far:** 548 pages. Books whose blanks are done have a `deleted_blank_*.json` file; `loc_blanks.py` skips them.

**Next steps:**

1. Let ink scoring finish. Then run `python3 -I loc_blanks.py` (dry run) and spot-check a sheet of its picks for 2–3 more books. Then run it with `--delete`.
2. Make sheets of each book's first and last ~5 pages, and decide on covers and endpapers.
3. Make sheets of the equipment candidates (the Russian price list is already done), then decide which pages go.
4. Delete the confirmed ids from `items`. Delete in id batches with the service role key from `.env`, and record the deleted ids in a file.
5. Tell the user the LoC review is done. They asked to be told when both jobs are done; the Commons import already is.

## After that: classify the unclassified pages

- **The numbers:** about 16,900 typography pages have empty `type_classes` (LoC 8,088, IA 8,042, Commons 739), before the cleanup above.
- **The plan the user agreed to:**
  - Do it **within the user's Claude plan**, with no API key and no API billing.
  - Build contact sheets of about 12 pages each, large enough to read the type, with each page labelled by id.
  - Claude looks at each sheet, optionally with cheaper Haiku subagents and samples checked by hand, and records for each page:
    - its **kind**: display specimen / text specimen / ornament / remove (remove covers blank pages, prose, equipment and **pictorial stock cuts**)
    - its **class**, for the main face: blackletter, oldstyle, transitional, modern, slab, grotesque, geometric, humanist, engraved, script, display, ornament
  - Delete the "remove" pages.
  - Only fill classes where `type_classes` is empty. Never overwrite classes derived from the text.
- **Start with a trial:** about 10 sheets (120 pages), so the user can judge the accuracy and how much usage it takes before running the rest, ideally just after a usage reset.

## Housekeeping

- Background processes from the earlier session (they die when the session ends): `python3 -m http.server -d web 8000` and an old mock database `node server.mjs` that is no longer needed.
- `.env` holds the Supabase credentials. Never commit it, and never expose the service role key.

### Session 3 (2026-12-03, just after midnight): classification trial written

- **Trial done and approved by the user:** 120 random unclassified pages from the cleaned books. The judgments are in `importer/review/trial/results.json` and `trial/review.md`; the sheets are `trial/sheet01–10.jpg`, plus `trial/unsure.jpg` for the 12 uncertain calls.
- **Written with `trial/apply.py --go`:** classes set on 84 pages (only where `type_classes` was empty), and 36 "remove" pages deleted (`deleted_trial_remove.json`). **Total deleted: 1,458.**
- **New class `other`:** for non-Latin and other pages that fit no class (for example the Bengali and Zulu text pages), and for music type. The site has an "Other" chip (`web/index.html`, `TYPE_CLASS_LABELS` in `web/app.js`); assets are now `?v=20`.
- **User decisions from the review:** the Linotype "Tariff characters" page stays (transitional, Century-style). Typographic title pages stay as display. Prose and preface pages go, even when set in a good face.
- **The sheet labels sit under each page**, which confused the reading. Next sheets should put the number above the page, as `unsure_sheet.py` (in the scratchpad) did.
- **Cost:** one image read plus one short command per 12 pages. About 2,700 unclassified pages remain in the cleaned books, roughly 230 sheets.

### Session 3, continued (about 12:30 AM)

- **Ink scoring** was at about 7,500 of 11,162 pages, still running (scratchpad copy).
- **Cleaned 5 more books** (23009649, 23010825, 23017391, 24025344, 26017331): 66 blanks, 22 covers/endpapers (`deleted_edges_3.json`), book 23009649's prose back matter pp. 384–471 (78 pages: bookmaking, paper tables, copyright, glossary, index), and one equipment ad (24025344 p. 146). **Total deleted: 1,625.**
- Kept, by judgment: typographic title pages 23017391 p. 7 and 24025344 p. 5, and the Rouse Rotary Miterer ad (24025344 p. 144) for its rule-frame composition. The equipment candidates in 23009649 were false alarms (sample book pages).
- **New helper `delete_ids.py`:** write a `deleted_<name>.json` list first, then run `python3 -I delete_ids.py deleted_<name>.json`. It skips ids already recorded in other deleted files.

### Session 3, continued (about 1 AM): show-through sweep

**Total deleted: 2,377.**

- **Oratio Dominica (41030868), no OCR:** 12 blanks, plus 162 pages in `deleted_nonspecimen_41030868.json`. Every even page is an empty red frame showing only the print from the other side, apart from 7 even pages that carry prayers. Also deleted: the index, part titles and half-title.
- **Linotype border book (23010825):** 19 back pages deleted (indexes, price lists, back cover).
- **The whole-page ink score misses show-through on books photographed open,** because the dark book edges add ink. New `center_blanks.py` scores only the page centre and caches results in `center_scores.json`.
  - Run with no arguments for counts. Run `center_blanks.py out.jpg <item>_<vol>` for a sheet.
  - **Check every sheet by eye.** On books photographed flat, two-column, landscape and light-ink pages also score 0 in the centre.
  - Deleted with it: Manuale vol. 1 (212) and vol. 2 (141), 26017331 (138), plus 61 and 7 more picked by eye from mixed sheets (`deleted_showthrough_*.json`).
- `faint_check.py` (dark-pixel test) is not reliable: it fails on books printed in light grey.
- **Site:** the "Other" class button is checked in the browser on localhost and works (4 pages).
- **Ink scoring** was at about 8,000 of 11,162 pages.

## Session 4 (2026-12-03, daytime): first classification round done, all LoC books cleaned

**Status:** every LoC book is cleaned. The first classification queue (2,868 pages) is fully classified and written. A second queue of **1,539 pages** from the newly cleaned books is waiting. **Total deleted: 4,057** (all ids are in `importer/review/deleted_*.json`).

### Classification workflow (in `importer/review/classify/`)

- **`fetch.py`:** builds `queue.json` with the unclassified pages of every book listed in `../edges_reviewed.json`. Pages are numbered globally from 1, in book and page order.
  - The first queue is saved as `queue_round1.json`. The numbers in older notes and sheets refer to that file.
- **`sheet.py N ...`:** builds `sheets/sNNN.jpg`, with 12 pages per sheet (sheet N covers items 12(N−1)+1 to 12N) and the number in a bar above each page. Run it in the background; it takes about a minute per sheet.
- **`spot.py out.jpg n ...`:** a sheet of any items you choose. **`spotwide.py`:** the same, 2 across, for landscape books.
- **`judge.py n:kind[:class] ...`:** records judgments by page id in `results.json`. The kinds are display, text, ornament and remove.
  - In zsh, wrap calls built from a variable in `bash -c "..."`, because zsh does not split the words.
- **`apply.py`:** fills empty `type_classes` only, deletes "remove" pages, appends them to `deleted_classify_remove.json` and tracks progress in `applied.json`. Run it after every few sheets.
- **Rules scripts for uniform books with OCR:**
  - `linotype1915_rules.py` (16004767).
  - `little1923_rules.py` (23009649).
  - `manuale1_rules.py` (the Bodoni *Manuale*).
  - Each reads `../loc_text/<item>_<vol>.json` and writes through `judge.py`.

### Class conventions used

| Typeface or page type | Class |
|---|---|
| Fat face, Didone, Bodoni, Century, Didot (1805 Imprimerie impériale) | modern |
| Antique, Clarendon, Ionic, Typewriter, Egyptian | slab |
| Gothic, Doric, Uniline, Caption | grotesque |
| Caslon, Cheltenham, Goudy, Cloister, Garamond, Kennerley, Forum, Elzevir | oldstyle |
| Fournier, Ibarra (Madrid 1799) | transitional |
| Non-Latin scripts, signs, music, character tables (the user said: keep the 1915 Linotype tables as Other) | other |
| Fraktur | blackletter |
| Victorian novelty faces | display:other |

- **Typographic ads and job pages:** text or display, classed by their face.
- **Display or text:** size 18 pt and up is display.
- **Earlier user calls:** 69 and 107 go to other, 116 is transitional, 98 is display:modern. These numbers are from `queue_round1.json`.

### Cleanup of the last 21 books (this session)

- **Blank pages:** 524 deleted with `loc_blanks.py --delete`, after checks by eye on `blank_sheet.py` sheets.
- **Show-through:** 731 deleted with the centre score (`center_blanks.py`).
  - Records: `deleted_showthrough_4a.json`, `4b.json`, `4c.json` and `deleted_showthrough_67047794.json`.
  - In 64051497, 67047798, 65059804, 78311239 and 67047794, nearly every back of a leaf is show-through.
  - The centre score is also 0 on dense real text (42046772) and on some big black display letters (78311239 pp. 87–93, 65058729 pp. 214–221). Those pages were kept. **Always check by eye.**
- **Edges:** 30 deleted (marbled endpapers, bookplates, flyleaves, a photo frontispiece, a chart). Records: `deleted_edges_4.json` and `deleted_edges_5.json`.
- **Equipment and other non-specimen pages:** 4 deleted (price lists, a prose ad, pictorial cuts). Record: `deleted_equipment_4.json`.
  - The ca27000223 candidates were Monotype specimens, so they were kept.
- **67047794 had no 200px thumbs.** They are now fetched into the scratchpad `loc_thumbs200/`.
- **Every LoC book is now in `edges_reviewed.json`.** Prose and index pages still in the queue are removed during classification.

### Next

1. Classify the 1,539 pages in `classify/queue.json`, about 129 sheets. Use rules scripts where a book is uniform and has OCR.
2. Then the IA (about 8,000) and Commons (about 740) unclassified pages. They need their own fetch step.
3. **Netlify:** still on hold until the user asks.

### Session 4, later: LoC classification finished (2026-12-03)
- Round 2 is done: all 1,539 queued pages are judged and applied. Re-running `classify/fetch.py` now returns 0 unclassified pages in the reviewed LoC books.
- Totals in `classify/results.json` (rounds 1 and 2): 1,905 text, 1,277 display, 527 ornament, 698 removed.
- Round-2 conventions: Cyrillic faces are classed by style, like Latin ones. Pictorial stock cuts are removed (Russian book, Boston 1832). Bookbinders' brass ornaments (Franz Mark 1892) are ornament. Plainchant and music are text:other. The job-work sample pages in Inland 1910 are display; its prose letters and notice were removed.
- Next: classify the IA (~8,000) and Commons (~740) unclassified pages. Each needs its own fetch step, because `fetch.py` only reads the LoC books in `edges_reviewed.json`. Netlify deploy is still on hold.
- After classification, I cross-checked the ink scores for all live LoC pages and looked at the 90 near-blank pages nobody had checked by eye. Most are faint text specimens and stay. Deleted 35 pages (approved by the user): the 09031566 price list and front matter, the 21015500 p. 31 divider and the unk83018990 p. 2 dealer list. Ids are in `importer/review/deleted_pricelist_5.json`.
- LoC ink scoring finished on 2026-12-03 at about 1:20 AM. The only unscored LoC page is single-sheet `rbpe.04602000`.

### Session 4, later: IA and Commons cleaning before classification (2026-12-03)
- **Commons and leftover IA ink scores:** done with `importer/review/other_ink.py` (817 pages, scores in `other_ink_scores.json`). The 21 pages under 0.05 are mostly faint printed pages or lettered covers, so they were kept.
- **IA blanks:** 13 deleted. Record: `deleted_blank_ia_1.json`.
- **IA edges:** reviewed the first and last 5 pages of all 55 IA books, with sheets of 5 books each. Deleted 330 pages: covers without designs, endpapers, bookplates, library cards, digitizing notices, prose, price lists, indexes, equipment ads and pictorial cuts. The picks by book are in `ia_edge_picks.json`, and the ids are in `deleted_edges_ia_1.json`.
  - Kept: covers with typographic designs, title pages and specimen pages.
  - Mixed sheets of vignettes and stock cuts inside the books were left for classification.
- **IA thumbnails and scores:** `ia_thumbs.py` is running. It writes a 200px thumbnail of every live IA page (16,767 pages) to `ia_thumbs200/`, and `[ink, centre]` scores to `ia_scores.json`. It is safe to re-run.
- **IA non-specimen sections:** `ia_section_cands.json` lists 985 candidate pages in 36 books. They were picked from OCR: over 150 words and many `$` signs or trade words. Many will be specimen pages that print prices, so check every candidate by eye.
- **Next:**
  1. When the thumbnails are done, run the show-through pass (centre score under 5, checked by eye).
  2. Review the section candidates on sheets.
  3. Classify Commons, then IA. `fetch.py` needs a source option for this.
- **IA cleaning finished (2026-12-03).** All 16,767 IA pages have thumbnails and scores (`ia_scores.json`, plus edge energy in `ia_edge_scores.json`). 14,917 IA pages are now live.
  - **Show-through and blanks: 194 deleted** (`deleted_showthrough_ia_1.json`). The centre score alone flags dense text, so pages were narrowed by edge energy, the mean of PIL FIND_EDGES on the cropped 200px thumb. Show-through and blank pages score under 18, and text scores 30 or more. Every page was checked by eye. 161 of them were in specimensofprint00geor.
  - **Placeholders and dividers: 79 deleted** (`deleted_dividers_ia_1.json`). This is 37 "Missing Page" images in cu31924014559730, plus the "Part" divider leaves of the Desk Books and other section dividers.
  - **Non-specimen sections: 1,234 deleted** (`deleted_sections_ia_1.json` with 835, `deleted_sections_ia_2.json` with 399). Every page was checked on sheets. The 835 were OCR candidates. The 399 were picture-only equipment pages inside the deleted runs, and a second pass found no more.
  - **Kept within those sections:** character charts (accents, fractions, signs, time-table and point-set figures), brass rule, dash and circle specimens, music type, Cheltenham calendars, typographic job ads, typewriter-face letters and newspaper-heading text specimens.
  - **Next:** classify Commons, then IA. `fetch.py` needs a source option, and the 200px IA thumbnails are already in `ia_thumbs200/`.

### Session 4, later: Commons classification finished (2026-12-03)
- All 739 unclassified Commons pages were judged on 47 sheets of 16 (`classify/sheets/`; the queue is saved as `classify/queue_commons.json`). Supabase was updated: 689 classified and 50 removed. A re-check finds 0 unclassified Commons pages.
  - Totals: 295 display, 192 text, 202 ornament, 50 removed.
  - Removed: pictorial stock-cut pages (Kurjer Warszawski 1882 trade cuts, Związkowa 1896 coats of arms, medals and saints, the 1828 and 1841 vignettes), blank and divider leaves, a notes page, a price table and two ready-reckoner tables.
- `classify/sheet.py` now takes `PDA_PER=16` for 16-page sheets. For non-IIIF sources it uses the stored `thumb_url` (Wikimedia 500px).
- The round-2 LoC queue and sheets were moved to `queue_round2_loc.json` and `sheets_round2_loc/`.
- Conventions: Cyrillic and Polish faces are classed by style. Greek, figures, maths signs and accents are text:other. Initials with ornamental grounds are ornament. Rule, brace and border pages are ornament.
- **Next:** classify the IA pages (about 8,000 unclassified among the 14,917 live), book by book.

### Session 4, later: IA classification finished (2026-12-03)
- All 6,585 unclassified IA pages were judged (`classify/queue.json`, also saved as `classify/queue_ia.json`, in book and leaf order). Totals: 3,039 display, 1,384 text, 781 ornament, 1,381 removed.
- **Workflow: `classify/ia_fast.py`.** It uses the local 200px thumbnails in `importer/review/ia_thumbs200/`, so nothing is fetched.
  - `guess` writes `classify/ia_guess.json`: a kind:class guess for each page from the OCR face names. `FRANKLIN TYPE FOUNDRY` and `ALLISON & SMITH` are stripped first, so those books don't all guess as grotesque.
  - `sheet K` builds `classify/fast/fKKK.jpg`: 30 pages per sheet, labelled with the guess and an OCR snippet.
  - `accept K n:kind[:class] …` records the sheet through `judge.py` with overrides. It refuses a sheet that still has `?` guesses.
- Writes to Supabase went through `classify/apply.py`: the first batch is in `classify/apply_ia_1.log` and the rest in `classify/apply_ia_2.log`. Removed pages go to `deleted_classify_remove.json`.
- Conventions:
  - Wood type is display:other, unless the style is clear.
  - Character charts, signs, Greek, Hebrew, Armenian, music, calendars and logotype calendars are text:other.
  - Borders, rules, brass circles, dashes, index hands and combination ornaments are ornament.
  - Removed: stock picture cuts (people, animals, ships, emblems, society badges, seals), equipment and supplies pages, price lists, indexes, plain covers, part dividers and imposition diagrams.
  - In `specimensofpri`, the history-of-printing pages set as body-type samples were kept as text:modern, even where they carry woodcut facsimiles.
- **Next:** check that no unclassified IA pages remain. Netlify deploy is still on hold.

### `images` class for pictorial pages (decided 2026-12-03; IA, LoC, Commons and web all done 2026-12-03)
- Keep pictorial pages under a new `type_classes` value, `images`, instead of deleting them. They show only when the Images filter is on, never in the default browse.
- **Goes in `images`:** stock cuts and vignettes, emblems, seals and society badges, woodcut copies of early printed pages, and small decorative pictures that aren't ornament.
- **Still removed:** equipment and supply ads, price lists, indexes, plain covers and endpapers, dividers, blank and show-through pages, and prose.
- **Restoring deleted pages:** the deletion records (`importer/review/deleted_*.json`, `deleted_classify_remove.json`) hold page ids only, not full rows, and don't say why a page was removed.
  1. Review the removed pages on sheets and pick out the pictures.
  2. Rebuild their rows and re-insert them with `type_classes = ['images']`.
- **IA first:** rows can be rebuilt from book id and leaf (IIIF URL), and the thumbnails are in `ia_thumbs200/`. That covers about 1,381 removals from classification plus the section deletions (835 + 399), many of which are cuts.
- **Then LoC (~700) and Commons (50):** each needs its own row-rebuild step.
- **Web:** add the Images option to the filter in `web/app.js` (`TYPE_CLASS_LABELS`), and exclude `images` from the default query.

### Resume here (2026-12-03, end of session 4)
1. **Final IA write: done.** The log `importer/review/classify/apply_ia_2.log` reports 1,763 classified and 1,078 deleted.
2. **Verify: done (2026-12-03, after the usage reset).** All 55 IA books were checked one at a time. They hold 13,536 live pages, and 0 are unclassified. Cleaning and classification are now complete for every source: LoC, Commons and IA.
3. **`images` class, IA part: done (2026-12-03).**
   - Reviewed all 2,615 removed IA pages (classification removals plus the section deletions) on 55 sheets with `importer/review/classify/images_review.py`.
   - Picked 760 pictorial pages: stock cuts, silhouettes, emblems, seals, flags, portraits, medals and woodcut facsimiles. Picks are in `classify/images_picks.json`, keyed by sheet.
   - Left out: equipment, price lists, indexes, covers and section titles, foundry building photos, and type-in-use adverts.
   - `classify/images_restore.py dry|insert` rebuilt the rows from IA metadata and the IIIF manifest, with `type_classes=['images']` and no typeface in the title. The rebuilt rows are in `classify/images_rows.jsonl`.
   - It upserted 760 rows (ids in `classify/images_restored.json`). Spot checks matched the reviewed thumbnails.
   - Web: `images` was added to `TYPE_CLASS_LABELS` along with an Images chip in `index.html`. With no chip selected, `app.js` sends every class except `images` (`DEFAULT_TYPE_CLASSES`). The RPC filter matches any overlap, so no migration was needed.
   - Checked: book `cu31924032183760` shows 421 pages by default and 93 with Images on, out of 514 in all.
   - Side effect: a typography row with an empty `type_classes` would now be hidden by default. None exist today.
4. **`images` class, LoC part: done (2026-12-03).**
   - Candidates: the LoC ids in `deleted_classify_remove`, `deleted_cuts_1`, `deleted_trial_remove` and `deleted_held_1` that have a row in `dry_loc.jsonl`. That is 993 pages (`classify/loc_images_cands.json`).
   - `classify/loc_images_thumbs.py` fetched 200px thumbnails one at a time into `loc_thumbs200/`. Reviewed them on 21 sheets with `classify/loc_images_review.py`.
   - Picked 424 pages (`classify/loc_images_picks.json`). Most are stock-cut plates from 64051497 (100), 78311239 (88), 01026424 (74) and 09024437 (62), plus seals from 21003580 and ca27000223, and ornament plates from 49036655.
   - `classify/loc_images_restore.py dry|insert` took page fields from `dry_loc.jsonl` and book fields (license, artist, date, collection, title label) from a live page in the same book. It upserted 424 rows (`classify/loc_images_rows.jsonl`, ids in `classify/loc_images_restored.json`). None of the ids were live before.
   - Checked: 424 LoC plus 760 IA gives 1,184 live `images` rows, and the site shows 1,184 works with the Images chip on.
5. **`images` class, Commons part: done (2026-12-03).**
   - Reviewed the 50 removed Commons pages on one sheet (`classify/commons_images_sheet.py`, thumbnails from `other_thumbs200/`). Picked 34 vignette and stock-cut plates (`classify/commons_images_picks.json`): 1841 Drukarnia Uniwersytecka 6, 1882 Kurjer Warszawski 17, 1896 Związkowa 8, 1828 Bank Polski 2, 1884 Anczyc 1.
   - `classify/commons_images_restore.py dry|insert` reran `fetch_commons_typography` over just those 6 categories, so page numbers match the live rows. It kept the picks with `type_classes=['images']` and upserted 34 rows (`classify/commons_images_rows.jsonl`). Titles, license and book ids match live pages from the same books.
   - Totals: 1,218 live `images` rows (IA 760, LoC 424, Commons 34).
6. **Next:** the `images` class is finished for all sources. Netlify deploy is still on hold until the user says so.

### Art movements for the art collections (done 2026-12-03)
- **Approach (user chose Wikidata):** no art source records a movement, so works are tagged by their artist's Wikidata movements (P135). Anonymous, workshop-only and culture-only credits ("Japan, Edo period") stay untagged; nothing is guessed from date or place.
- **Scripts** in `importer/movements/`, run from `importer/`:
  1. `collect.py`: all 150,393 art rows (id, source, artist, year) into `art_rows.jsonl`.
  2. `wd_pull.py`: 24,861 Wikidata people with a movement, plus their names, aliases and life years (`wd_people.json`, `wd_movements.json`). Query results are cached in `wd_cache/`. The query service was limited to one request a minute, so the script waits 65 s between queries.
  3. `match.py`: cleans artist strings (drops "after …", "attributed to", "workshop of" and similar; flips Wellcome "Last, First"; tries swapped word order for Japanese names) and matches them to Wikidata labels and aliases. When several people share a name, it keeps those whose life fits the works' median year, and skips names that are still ambiguous. Result: 2,107 artists matched, 12 skipped as ambiguous (`artist_matches.json`).
  4. `groups.py`: 26 filter chips, each grouping fine-grained Wikidata movements (Gothic, Renaissance, Mannerism, Baroque, Dutch Golden Age, Rococo, Neoclassicism, Romanticism, Academic art, Realism, Barbizon, Hague School, Hudson River School, Pre-Raphaelites, Orientalism, Aestheticism, Impressionism, Post-Impressionism, Symbolism, Japonisme, Ukiyo-e, Art Nouveau, Ashcan School, Expressionism, Pictorialism, Modernism). Movements not listed there, such as architecture and music, are ignored.
  5. `apply.py dry|write`: 28,199 rows tagged (`movement_rows.json`). `write` PATCHes `items.movements`, grouped by identical tag lists.
- A random 45-artist spot check looked right. One known Wikidata oddity: Laura Alma-Tadema is tagged Dutch Golden Age.
- **Migration `supabase/migrations/011_movements.sql`:** adds `items.movements text[]` with a GIN index, adds a `movements` filter to `search_items` (any overlap), and returns the column. Applied 2026-12-03 from the dashboard SQL Editor. The editor warns about "destructive operations" because of the `drop function` lines; confirm with Run query. The run takes about 30 s.
- **Web (done):** Movement chip group in the Collections sidebar (hidden in Typography), `?movement=` in the URL, an active-filter pill, and a Movement line in the detail view. `app.js` only sends `movements` when a chip is on, so the site works before 011 is run.
- **Written 2026-12-03:** `apply.py write` tagged all 28,199 rows; it retries the 500s a cold database gives. A 300-row sample read back exactly.
- **Checked:** the RPC gives Impressionism 2,090, Baroque 4,001, Ukiyo-e 2,015 and Pictorialism 81. The site shows 2,090 works for `?movement=impressionism`, and the detail view's Movement line works (Lovis Corinth: Impressionism, Expressionism).
- **Wikidata oddities seen:** Edward L. Loper under Impressionism and Laura Alma-Tadema under Dutch Golden Age. Fixed by the date-window rule below.
- **Date-window fix (2026-12-07):** `groups.py` now has `WINDOWS` (years each chip's movement was active) and `OVERRIDES` (qid → chips to drop, empty for now). `apply.py` drops a chip when the artist's working life (birth + 18 to death) never overlaps its window. That removed 1,096 bad tags: Hokusai under Japonisme (314 rows), Hogarth, Copley and Kneller under Realism, Claude, Poussin, Le Brun and other 17th-century French classicists under Neoclassicism (Wikidata "Classicism"), Edward L. Loper under Impressionism (108), Laura Alma-Tadema under Dutch Golden Age, Baur and Rotari under Renaissance, Beccafumi, Vanni and Salimbeni under Gothic (via "Sienese school"), and Van Gogh under Expressionism. 654 rows lost all chips; 442 kept others. `apply.py write` now patches only rows that changed since the saved `movement_rows.json` (add `all` to rewrite every row) and clears rows that lost every chip. Checked: 60 changed rows read back exactly; Loper + Impressionism shows 0 works on the site.
- **After new art imports:** rerun `collect.py`, `match.py` and `apply.py write`. `wd_pull.py` only needs rerunning to pick up new Wikidata data; its queries are cached in `wd_cache/`, so delete that folder to fetch fresh data.
- Netlify deploy is still on hold.

### Color filter for paintings (done 2026-12-04)
- **What users get:** in Collections, a Color group (always shown, with the note "Paintings only"; changed 2026-12-04 at the user's request) has 10 chips: Red, Orange, Yellow, Green, Blue, Pink & purple, Brown, Black, White & cream, Gray. Choosing several colors means all of them must be present. Results are sorted with the most of the chosen colors first (unless another sort or search words are used). The detail view shows a 5-color palette. `?color=` is kept in the URL. Choosing a color without the Painting chip still shows only paintings, because only paintings have color data.
- **Data:** all 13,149 paintings were measured (2 Rijksmuseum images return 404). Images were read in memory from 128 px IIIF or Cleveland web images and never saved, per the "don't copy images" rule.
  - `items.colors` = `{"shares": {color: fraction}, "palette": [[hex, fraction] x5]}`.
  - `items.color_tags` = the colors that pass the thresholds.
- **Scripts** (`importer/colors/`, run from `importer/`):
  - `analyze.py`: two workers per museum; resumable. It writes `painting_colors.jsonl` with a compact HSL histogram per painting (hue 15°, 5 saturation and 6 lightness bands), so the rules can be retuned without fetching images again. A full run takes about 40 minutes; Rijksmuseum is the slowest server.
  - `apply.py stats | preview OUT.html | write`: the naming rules (`name_of`) and per-color thresholds (`THRESH`) live here. `preview` builds a page of the strongest and weakest-passing paintings per color, with images loaded from the museums. `write` uses the `set_item_colors` RPC in 500-row batches.
- **Tuning done after viewing previews:**
  - Light warm tones (aged paper, silk, peach manuscripts) count as "white & cream", and muted warm tones as brown. Only saturated mid-tone warm colors count as orange or yellow.
  - Olive tones count as green.
  - Purple is too rare in this collection (22 paintings), so it is merged into "Pink & purple".
- **Tag counts:** red 1,233, orange 530, yellow 304, green 1,331, blue 968, pink & purple 165, brown 6,295, black 1,900, white & cream 1,590, gray 1,048. About 750 paintings have no tag.
- **Migration 012:** adds `color_tags` (GIN index), the `color_tags` filter (`@>`) and the share-based ordering in `search_items`, plus `set_item_colors(jsonb)`, which only `service_role` can call (checked: the public key gets permission denied).
- **After new painting imports:** run `analyze.py` (it skips done ids), then `apply.py write`.
- **Asset version:** `web/index.html` loads `styles.css`, `config.js`, `zip.js` and `app.js` with `?v=N` (now 22). Raise it whenever these files change, or browsers keep the old script; this happened once with the Color group.
- **Color chips are swatch-only:** each chip shows just a round swatch; the color name sits in a visually hidden `.color-name` span (read by screen readers, shown as plain text if the stylesheet fails to load) and in the `title` tooltip. The selected chip gets an accent ring.

## Hosting: GitHub Pages (2026-12-04) — supersedes the Netlify notes above
- **Repo:** https://github.com/hua-shu/public-domain-archive (public, branch `main`). Commits use author hua-shu with the GitHub noreply email (set in this repo's local git config only). `.gitignore` keeps out `.env`, `*.jsonl`, all `.jpg/.png` review images, `importer/.cache/` and the Wikidata cache.
- **Live site:** https://hua-shu.github.io/public-domain-archive/ — `.github/workflows/pages.yml` publishes `web/` on every push to `main` (about a minute). Checked live: v=23 assets, Blue filter → 968 works, thumbnails load from museum IIIF servers.
- **Why not Netlify:** the free plan is now a hard credit cap (sites pause when used up) and Image CDN traffic counts against it; on Pages the images never touch the host. The user chose GitHub Pages.
- `USE_IMAGE_CDN` in `web/app.js` is now true only on `*.netlify.app`, so Pages and localhost load thumbnails directly. `netlify.toml` is kept in case Netlify is used later.
- `gh` is signed in as hua-shu with the `workflow` scope (needed to push workflow files). The old Typogram login in gh is still invalid.
- **Sections (2026-12-04):** the top tabs are now Typography (first, and the landing page), Art (was "Collections") and Favorites. Internally `state.section` is `typography` | `art` | `favorites`; the URL omits `section` for Typography and uses `?section=art` for Art (old art links with no `section` now land on Typography). Assets at `?v=24`.

## New American specimen books (started 2026-12-04)
- **Picked 21 American books** from an Internet Archive search (candidates in the scratchpad `ia_cands.json`; St Bride's 178-item `early-type-specimens` collection and ~15 European books are the next groups the user may want). Left out as near-duplicates of books already in: BBSSpecimenNo9_1907, abridgedspecimen00keys, 1923 ATF catalogue, deskbookofprinti00amer, americanspecimen00amer, eleventhbookofsp00mack, and IA copies of LoC books (GPO, Carey, Little, Gildea, Jahn, Redfield, Scotch, Davis, McQueen, Ryan, Phillips).
- **Importer:** the 21 are in `TYPE_BOOKS` and `BOOK_COLLECTION` (foundries 15, linotype 2, printers 4). New `--books id,id,...` option fetches only those books; **always use it** when adding books, or every book is re-imported and deleted pages come back. The ids are in `importer/review/american_books.txt`.
- **Imported hidden:** `review/american_insert.py` upserted all 6,070 pages from `review/dry_ia_american.jsonl` with `type_classes = []`, so they don't show in the default browse yet. The OCR-derived classes (2,224 pages) are saved in `review/american_ocr_classes.json`, to be restored after cleanup (only onto pages still live, and only where nobody set a class by eye).
- **Pipeline, as for the first 55 IA books:** `ia_thumbs.py` (the 21 books were added to `other_books.json`) → edges sheets → show-through/blank pass by centre score + edge energy, checked by eye → non-specimen sections (price lists, equipment, indexes) → classification with `classify/ia_fast.py` (needs a queue of just these books) → restore OCR classes → `images` class for pictorial pages among the removals.
- **Done 2026-12-04: the 21 American books are cleaned and classified.** The last 3,274 unclassed pages were judged by eye on 110 contact sheets with `review/am_classify.py` (`queue` / `sheet K` / `accept K n:kind[:class]…` / `apply`). Judgments are in `review/am_judgments.json`. `apply` set classes on 2,793 pages (`review/am_classes_judged.json`) and deleted 481 (`review/deleted_classify_am.json`: blanks, covers, dividers, prose, indexes, code-word tables, press-room photos, Norwood/Cushing bookwork samples and style manual). The 21 books now have 4,927 live pages, all with a class. Conventions follow the first IA books: the Monotype and Linotype character-chart pages are `modern`; German sections are `blackletter`; Greek, Hebrew and other scripts, figures, signs, accents and tabular matrices are `other`; matrix slides and rules are `ornament`; Plate Gothic, Blair and Tiffany are `engraved`.

## New European specimen books (done 2026-12-04)
- **11 books added** to `TYPE_BOOKS` (tuple `EUROPEAN_IA_BOOKS`, collection `european`); ids in `importer/review/european_books.txt`, codes E01–E11 in that order: Enschedé 1768, Orell 1782, Unger 1790, Brussels 1827, Deberny *Le livret typographique* 1886, H. Caslon 1841, V. Figgins 1834, V. & J. Figgins 1845, Klinkhardt 1883, Schelter & Giesecke *Schneidler-Werk-Latein* 1921, Gebr. Butter *Neues Schmuck-Material* 1920.
- **Imported hidden** with `review/european_insert.py` (2,317 pages from `review/dry_ia_european.jsonl`), then every page judged by eye on 78 contact sheets with `review/eu_classify.py` (same commands as `am_classify.py`, plus `thumbs`). Judgments in `review/eu_judgments.json`. `apply` set classes on 2,040 pages and deleted 277 (`review/deleted_classify_eu.json`: blanks, show-through, covers, titles, prefaces, price lists, section dividers, Google/library notices, the Klinkhardt foundry picture). All 2,040 live pages have a class.
- **Conventions:** Caslon 1841 and Figgins fat faces, romans and Albions are `modern`; Antiques are `slab`, Sans-serifs/condensed `grotesque`; shaded, ornamented, Tuscan, outline, perspective and Klinkhardt Zierschriften/Polytypen are `display`; Klinkhardt Fraktur/Schwabacher/Gotisch `blackletter`, its Antiqua/Kartenschriften `modern`; Schneidler-Werk-Latein `oldstyle`; music, chessmen, Greek/Hebrew/Syriac/Arabic `other`; rules, borders, vignettes and labels `ornament`; stock cuts, coats of arms, medals, pointing hands and Holzfuss fold-outs `images`.

## St Bride specimen books (done 2026-12-05)
- **154 books** from St Bride Library's `early-type-specimens` collection on Internet Archive are in `ST_BRIDE_BOOKS` in `importer/import_museums.py`, under collection `european`. Their ids are in `importer/review/stbride_books.txt`, coded S001–S154 in that order.
- **Imported hidden** with `review/stbride_insert.py`: 13,176 pages from `review/dry_ia_stbride.jsonl`, all with empty `type_classes`. The classes guessed from OCR were kept in `review/stbride_ocr_classes.json` (551 pages) and used only as guesses.
- **Every page was judged by eye** on 440 contact sheets with `review/sb_classify.py`, which has the same commands as `am_classify.py` plus `thumbs`. Judgments are in `review/sb_judgments.json`. `apply` classed 9,740 pages and deleted 3,436 (listed in `review/deleted_classify_sb.json`). The deleted pages were show-through, blanks, covers, titles, prefaces, letters, price lists, indexes, case tables, section dividers and library stamps. A check on 2026-12-05 found all 9,740 live pages classed. Counts: modern 2,834, ornament 1,474, oldstyle 1,342, transitional 1,034, images 890, other 793, blackletter 514, display 431, slab 218, script 184, grotesque 26.
- **Conventions**, the same as for the European books:
  - Fat faces, Didot/Bodoni and roman text from about 1800–1830 (Caslon, Figgins, Thorowgood, Wilson, Fry 1820s, Hartung, Gando) → `modern`.
  - Earlier Caslon, Fry/Steele (S075–S078) and Enschedé/Haarlem (S085–S086) → `oldstyle`.
  - Baskerville-genre faces and the Imprimerie Royale 1819 Grandjean (S102) → `transitional`.
  - Antiques/Egyptians → `slab`.
  - Shaded, open, ornamented, Tuscan and Italian letters → `display`.
  - Black, Fraktur and open black → `blackletter`. Script, ronde and bâtarde → `script`.
  - Greek, Hebrew, Syriac, Arabic, Javanese, Cyrillic and other exotic scripts, plus music and signs → `other`.
  - Flowers, rules and borders → `ornament`. Cuts, vignettes, arms and wood engravings → `images`.

## More IA specimen books (done 2026-12-07)
- **37 books** found by further Internet Archive searches (McGill, Columbia, Getty, Google scans and others) are at the end of `TYPE_BOOKS` in `importer/import_museums.py`, with their collections in `MORE_IA_COLLECTION`. Their ids are in `importer/review/more_books.txt`, coded M01–M37 in that order. They were imported hidden from `review/dry_ia_more.jsonl` (5,117 pages) with `review/more_insert.py`. The OCR-guessed classes are kept in `review/more_ocr_classes.json` and were used only as guesses.
- **Book-level dedup.** Before import, 45 candidates were cut to 37. The perceptual-hash check (`review/dedup_hash.py`: 16×16 dHash of the printed area, compared with every live IA page) found three whole-book reprints of books already in: `copperalloytypeb00pett` (= the ATF desk books), `americanlinetype00daysrich` (= `americanlinetyp00compgoog`) and `newspecimenbook00palmrich` (= `thirdrevisedspec00palmrich`). Also left out: `McGillLibrary-rbsc_frankfort_folio…`, `bim_eighteenth-century_…_bell-stephenson_1789`, `bub_gb_LVsJAAAAQAAJ`, `bub_gb_MRACAAAAQAAJ` and `typefaceswithwhi00mase`. **Hashes miss copies across different scans** (lighting, cropping and paper tone differ), so repeats were also checked by eye on the contact sheets.
- **Within-book repeats removed:** the M01 Caslon copies, M05 #218, M13 #1045–1046, and the M23 Farmer, Little pages that repeat Bradford Old Style and Eleven Point No. 4 (#2392, 2393, 2401, 2425, 2502, 2503).
- **M36 was dropped entirely.** IA catalogues `reportonlegaled00educgoog` as "Fred Farrar's type book", but the scan is an 1893 *Report on Legal Education*. All 210 pages were deleted, and the id was taken out of `TYPE_BOOKS`/`MORE_IA_COLLECTION` (a comment marks where) so a re-import won't bring it back. It stays in `more_books.txt` only to keep the M codes stable.
- **Every page was judged by eye** on 171 contact sheets with `review/mo_classify.py`, using the same commands as `sb_classify.py`. Judgments are in `review/mo_judgments.json`. `apply` classed 3,996 pages and deleted 1,121 (listed in `review/deleted_classify_mo.json`: covers, titles, prefaces, prose, indexes, price lists, Miller & Richard's machinery catalogue, timetables, blanks, library notices and all of M36). A check on 2026-12-07 found all 3,996 live pages classed. Counts: ornament 833, modern 644, oldstyle 490, images 410, display 347, grotesque 282, slab 265, blackletter 261, other 231, script 150, transitional 43, geometric 32, engraved 4, humanist 4.
- **Conventions** follow the St Bride books, plus:
  - Miller & Richard "Old Antique" and Jacobite → `oldstyle`; their Antique/Egyptian/Ionic → `slab`; Edina, Grange, Poynder, Olivian and Bohemian → `display`; Pretorian → `blackletter`.
  - Bauer Hauptprobe: Fraktur → `blackletter`; German Antiqua → `modern`, except Romana, Florentiner and Kleukens → `oldstyle`; Haiduk → `display`; Venus → `grotesque`; card scripts → `script`; Fahrplan figures and signs → `other`.
  - Linotype newspaper heads → `grotesque`, or `oldstyle` for Cheltenham-like heads; foreign-language heads → `other`.
  - Berthold Hebrew showpieces → `other`; Monotype Fournier → `transitional`.

## MDZ (Bayerische Staatsbibliothek) specimen books (2026-12-07)
- **21 books** from the Munich Digitization Center (digitale-sammlungen.de) are in `MDZ_BOOKS` in `importer/import_museums.py` (`fetch_mdz_typography`, source `mdz`, collection `european`). Row ids are `mdz:{bsb}/{page}`. Only IIIF URLs are stored: thumbs `{service}/full/400,/0/default.jpg`, images `{service}/full/1200,/0/default.jpg`. MDZ answers `!w,h` sizes with a 301 redirect, so ask for the canonical `w,` form directly. Book ids are in `importer/review/mdz_books.txt`, coded D01–D21 in that order:
  - D01 Unger 1793; D02–D05 Lindauer/Reindl 1813–1825; D06 Pfnor *Polytypen* 1825; D07 *Schriftmuster* 1830; D08 Humann 1832; D09 Kranzbühler 1843; D10 Heucke 1844; D11 Hirschfeld 1848; D12 Beck 1854.
  - D13 Imprimerie impériale 1861; D14 Theinhardt hieroglyphs 1875; D15 Bauer *Schriftproben 63*; D16 Bauer *Schriftproben 65*; D17 Stürtz 1880; D18 Bauer *Fortsetzungsheft 7*; D19 Kreysing *Orientalische Schriftproben* 1889; D20 Genzsch & Heyse 1900; D21 Ullstein 1900.
- **Licenses (user decision 2026-12-07: "import all").** The importer keeps each book's own rights statement: D01 `PDM-1.0`; D02–D20 `NoC-NC-1.0` (rightsstatements.org "No Copyright – Non-Commercial Use Only"); D21 `CC-BY-NC-SA-4.0`. `web/app.js` labels both NC licenses. A book with unclear rights would be skipped.
- **Left out:** the MDZ copies of Tauchnitz, Wolf and Seidel, which repeat books already in from IA. Gallica (BnF) was not used, because its Cloudflare bot check blocks automated access.
- **Every page was judged by eye** on 109 contact sheets with `review/md_classify.py` (`queue`, `sheet`, `accept`, `apply`; every guess starts as "?", so every page has an explicit decision). Judgments are in `review/md_judgments.json`. Of 3,242 pages, 1,531 are kept and 1,711 are never inserted (listed in `review/removed_mdz.json`): covers, blanks, show-through versos (all of D21's versos), titles, prose, indexes, price lists, colour targets, the backs of pasted-in slips, and repeats.
  - D07 is mostly "image not available" placeholders.
  - D13 is a 600-page prose history. Only its foreign-type specimens (16 pages, `other`) are kept.
  - **D18 reprints D16.** Nearly every D18 page repeats a D16 page and was removed; 5 pages are kept. Earlier dedup notes said MDZ had "no real repeats", which was wrong for D18: framed pages fool both dHash and thumbnail diffs, so check them by eye.
  - Other repeats removed: D03 165, 169; D05 261, 275, 283; D09 394, 395, 402, 403, 408, 418, 419; D20 p617 (a second copy of p615, Fette Richard Wagner-Fraktur).
  - A one-off thumbnail-correlation pass over D19–D21 found no further repeats among display, ornament or image pages. Same-layout text pages score high but show different text.
- **Counts of kept pages:** blackletter 434, modern 239, oldstyle 204, ornament 183, images 129, display 117, grotesque 78, other 65, script 43, slab 39. By license: NoC-NC 1,341, CC-BY-NC-SA 166, PDM 24.
- **Conventions:**
  - Fraktur, Schwabacher and Gotisch → `blackletter`.
  - German Antiqua, Französische/Englische Antiqua and fat faces (Gigant, Basalt, Fridericus) → `modern`. Mediaeval, Romanisch, Renaissance, Elzevir, Aldine, Plantin, Grasset, Genzsch-, Römische-, Heyse- and Germanische Antiqua, and Stürtz "Antike" → `oldstyle`.
  - Egyptienne, Ionisch, Holsatia and typewriter faces → `slab`. Grotesk, Steinschrift, Longina and Monument → `grotesque`.
  - Zier-, shaded, outline and Jugendstil faces (Czeschka, Glass-Antiqua, Ege, Rex, Sirius and so on) → `display`. Schreibschrift, Kurrent, Rosenberg-Kursiv and Ronde → `script`.
  - Hebrew, Greek, oriental scripts, hieroglyphs and signs → `other`. Initials, borders, rules and Ullstein's Jugendstil ornaments → `ornament`. Cuts, vignettes, polytypes and figure silhouettes → `images`.
- **Migration 013** (`supabase/migrations/013_mdz_source.sql`) adds `mdz` to `items_source_check`. It was run in the Supabase SQL Editor on 2026-12-07, then `python3 -I md_classify.py apply` inserted the 1,531 kept pages. A check that day found all 1,531 live `mdz:` rows classed, none of them a removed page, and every class matching its judgment. On a fresh database, run 013 before `apply`, or the insert fails with error 23514.

## Oldstyle audit (2026-12-07)
The user found `ia:20235_202209/8` (a Rosart/Fleischman-era transitional face) classed oldstyle. Cause: during bulk classification some books were classed by convention (Enschedé/Haarlem or 18th-century English → oldstyle) instead of by the face on each page. All 6,674 live oldstyle pages from the 1740–1800 Dutch, French, English and German books were re-checked by eye (thumb grids, then 1200px crops of suspects).
- 40 pages fixed (`importer/review/reclass_oldstyle_audit.json`, applied with `am_set_classes.py`): 37 → transitional (S047 `20235_202209` high-contrast romans; Dutch opgeslagen/houten capitals in 33171, 20234-1, 20234-2, 20277, 20257-pdf; Fournier *Manuel* 1764 `loc:type/06018136/2`; Luce 1771 `loc:type/49036655/1/224`; Caslon III 1795 "new" display faces `ia:bim_…_1795` p18–32), 3 → modern (`ia:ldpd_13098084_000` p8, 9, 11 — 19th-century Caslon faces despite the 1792 date).
- Kept as oldstyle (judged correct): Enschedé/Ploos/Ruyter 1743–68 romans, Lamesle/Mozet French old faces, all Caslon I/II and Fry 1785–1800 Caslon-copy pages, Wilson Glasgow, German 20226-b/20230 Antiquas.
- Borderline, left oldstyle: 20234-1/12, 20277/16 (cursive capitals), Orell 1782 text romans (`ia:ldpd_13600570_000`).
- Followed up 2026-12-07: `ldpd_13600570_000` *is* E02 (Orell 1782), the only copy, so no duplicate. `loc:type/67047794/1/10` is Lamesle's 1742 red-and-black title page set in his own old-face capitals; kept as oldstyle under the rule that striking typographic title pages stay. (The Fry copies and `31383041405831/64,66,68` were handled in the Fry dedup below.)

## Fry specimen dedup (2026-12-07)
Nine Fry editions were in the archive: 20267 (1785), 20266 (1786), 33018-1 (1787, bound with Caslon and Whittingham), 20292 (1788), 31383041405831 (1794), 20294 (1795), 1193_20220629 (1798), 6949_20220704 (1799), 20295 (1800). Later editions reprint most earlier pages from the same standing type.
- **Method:** each later edition was aligned page-by-page with every earlier one (monotone DP on a low-res image correlation), then each candidate pair was scored by row-ink-profile correlation. Every pair with profile ≥ 0.5 was checked by eye on 400px side-by-side sheets except the 102 with both scores ≥ 0.8 (spot-checked). 35 lookalikes were rejected (different numbers, e.g. English Roman No. 2 vs No. 4; reset ornament rows; re-dated script invoices).
- **Gotcha:** the 1795 scans (20294) have dark page edges, so a plain ink bounding box covers the whole page; crop ~8% of the border first. The first pass missed the 1794 ↔ 1795 repeats because of this.
- **Rule:** the earliest edition keeps each page; later copies were deleted (357 pages, pairs in `importer/review/dedup_fry_pairs.json`). Also deleted: `31383041405831/64, 66, 68`, Small Pica pages scanned too faint to read (the 1795 copies are kept). All 360 ids are in `importer/review/deleted_dedup_fry.json`.
- **Left:** pages under profile 0.5 were not checked, so a few cross-scan repeats may remain. The Caslon specimens were deduped next (below).

## Caslon specimen dedup (2026-12-07)
Thirteen William Caslon books were aligned against each other the same way as Fry (border-trimmed row-profile DP, gain threshold 0.7), then every candidate pair (262) was checked by eye on 400px sheets, with 1200px heading crops for all non-identical text pages.
- **Same scan twice:** 33018-1 (the bound volume) and 33018-3 (1796 types) / 33018-4 (1795 cast ornaments) are the same scan (profile 1.00). The standalone books keep their pages, because they carry the right maker and year; the 88 copies inside 33018-1 were deleted. 33018-1 keeps its Fry, Whittingham and unmatched pages (47 left).
- **Rule:** otherwise the earliest edition keeps each page (6073 1764 → 7518 1766; 33018-3/-4 → 20236 1796 → 5313 1798). The 1798 edition (5313) is revised: circumflexes dropped, "(New)" removed, some text runs longer, some pages regrouped. A 1798 page counts as a repeat only when the setting and specimens match; pages with longer text, a different No., regrouped lines or the re-dated 1798 letter were kept.
- **Not repeats:** 5729_20220627 (titled 1716, a later reprint with pencil notes and its own headings), bim 1795, ldpd 1792, 6249 (1786 ornaments, renumbered), 20298, McGill. 26 lookalikes rejected.
- **Result:** 241 pages deleted: 7518 37→16, 33018-1 135→47, 20236 83→14, 5313 103→40. Ids in `importer/review/deleted_dedup_caslon.json`, [deleted, kept] pairs in `importer/review/dedup_caslon_pairs.json`.
- **Tools:** `importer/review/dedup_getbooks.py` and `dedup_pairalign.py` (copied from the scratchpad on 2026-12-07 so the method can be rerun).

## Figgins specimen dedup (2026-12-07)
Seven Vincent Figgins books: 31554 (1793), 20238 (1821), 22226 (1824), 23496 (1827), 6012_20220629 (1828), b2874231x (1834), SpecimenOfPlainOrnamentalTypes (V. & J. Figgins 1845). Aligned with `dedup_pairalign.py`; all 206 candidate pairs checked by eye, with 1200px heading crops for text pages.
- **Rule** as for Caslon: the earliest edition keeps the page; a later page counts as a repeat when the setting and specimens match, even if a heading was reset or an imprint date dropped. Kept as different: a different number (Pica No. 1 vs No. 2, Small Pica No. 1 vs No. 5), added lines (the 1828 "Auction;", "Munition" and "OPEN … Freehold" pages), regrouped or replaced specimens (1834 Tuscans, MINORE vs MINOR), and every 1845 page (different book: all candidates were lookalikes).
- 31 lookalikes rejected. **175 pages deleted:** 22226 126→50, 6012 144→80, b2874231x 146→111. 1793, 1821, 1827 and 1845 lost nothing. Ids in `importer/review/deleted_dedup_fig.json`, [deleted, kept] pairs in `importer/review/dedup_fig_pairs.json`.
- The 1834 copy (b2874231x) is a dark-toned scan and largely reset, so it matched less than its page count suggests.

## Thorowgood specimen dedup (2026-12-07)
Six Thorne / Thorowgood (Fann Street) books: 20239_202207 (Thorne 1803), 20264 (1821), 6408-pdf (1821), 5987_20220711 (1825), 6405-pdf (1828), 22217 (1830). Aligned with `dedup_pairalign.py`; all 251 candidate pairs checked by eye, with 1200px heading crops for 17 text pages.
- **Rule** as for Caslon and Figgins. Counted as repeats: the 1828 pages that only add a "Thorowgood, late Thorne, London" imprint line, "W. Thorowgood" swapped for "R. Thorne" under the same cuts, and small resets of a heading or figure line. Kept as different: a different number (Brevier No. 3 vs No. 8, Long Primer No. 3 vs No. 4, Brevier Roman vs Minion Roman), added specimen lines or a new border, and the 1828 "T. THORN" page, which has a changed line.
- 12 lookalikes rejected. **239 pages deleted:** 6408-pdf 119→66, 5987_20220711 167→86, 6405-pdf 172→70, 22217 19→16. 1803 and 20264 lost nothing. Ids in `importer/review/deleted_dedup_tho.json`, [deleted, kept] pairs in `importer/review/dedup_tho_pairs.json`.

## Wilson specimen dedup (2026-12-07)
Six Alexander Wilson (Glasgow) books: 20271 (1786), 20274 (1789), 22229 (1812), 31573 (1814), 22230 (1823), 32951 (1826). Aligned with `dedup_pairalign.py`; all 106 candidate pairs checked by eye, with 1200px heading crops for 12 text pages.
- **Rule** as for Caslon, Figgins and Thorowgood. Counted as repeats: the 1789 copy (nearly all of it is the 1786 setting), and headings renamed with the setting unchanged ("Double Pica No. 2" vs "New Double Pica", "Great Primer No. 3" vs "New Great Primer"). Kept as different: a different number (Pica Roman No. 4 vs No. 6, Brevier Roman No. 5 vs No. 8), "New" faces that are actually reset, the bordered Nonpareil and Pearl pages, and pages with an added figure row or block.
- 21 lookalikes rejected. **85 pages deleted:** 20274 51→19, 22229 33→16, 22230 86→69, 32951 84→65. 1786 and 1814 lost nothing. Ids in `importer/review/deleted_dedup_wil.json`, [deleted, kept] pairs in `importer/review/dedup_wil_pairs.json`.

## Miller specimen dedup (2026-12-07)
William Miller (Edinburgh) 20263_202207 (1813), 30890 (1814) and 47468 (1822), plus Miller & Richard printingtypespec00millrich (1921). Aligned with `dedup_pairalign.py`; all 40 candidate pairs checked by eye, with 1200px heading crops for 18 text pages.
- Most candidates were lookalikes: the Miller faces were renumbered and recut often, so same-sized text pages differ in number or setting (Minion Roman No. 1/2/3, Brevier Roman No. 3/4). Every 1921 candidate was a lookalike.
- 29 rejected. **11 pages deleted:** 30890 28→19 (repeats of the 1813 setting), 47468 68→66. Ids in `importer/review/deleted_dedup_mil.json`, [deleted, kept] pairs in `importer/review/dedup_mil_pairs.json`.

## Same-year copies dedup (2026-12-07)
Books that are copies (or near-copies) of the same year's specimen. Aligned with `dedup_pairalign.py` and checked by eye. Rule as for the edition passes: a renamed, added or missing heading, an added imprint line or a trivial digit change counts as a repeat; reset lines, rearranged borders or cuts, pasted-in cuts and an open face vs. solid are kept.
- **Enschedé 1768** (Proef van Letteren): b30530398 kept whole (83). 20248_202208 79→2 and the French-titled 6266_20220920 (Epreuve des caractères) 75→5. All 147 candidates were repeats.
- **Bodoni 1788:** 20771_202210 (Manuale tipografico) and 6178_20220802 (Serie di majuscole e caratteri cancellereschi) are different works; all 9 candidates rejected, nothing deleted.
- **Montreal Type Foundry 1865** (Specimens of printing types plain & ornamental): the McGill colour scan is kept (112). cihm_91523 is a black-and-white microfilm with rotated two-up spreads and shuffled order around pp. 100–140, so the aligner did poorly; pairs came from a best-match search plus neighbour offsets, all checked by eye. cihm_91523 107→4 (103 deleted).
- **Thompson, Recueil de vignettes 1828:** 6129_20220905 kept (49). 6128_20220905 is a working copy with pasted-in cuts; 10 such pages kept. 6128 44→15 (29 deleted).
- **Caslon & Livermore 1830:** 62241 kept (263). 22213 184→87, 2743-pdf_202409 194→41 (250 deleted). 10 lookalikes rejected (reset lines, rearranged pages, paste-ins, an open face).
- **529 pages deleted.** Ids in `importer/review/deleted_dedup_{ens,mtf,vig,cl}.json`, [deleted, kept] pairs in `importer/review/dedup_{ens,mtf,vig,cl}_pairs.json`.

## Later-editions dedup (2026-12-07)
Four families, each aligned with `dedup_pairalign.py` across all editions (earliest edition keeps each page), and all 571 candidate pairs checked by eye on 400px sheets, with 1200px crops for doubtful text pages. Same rule as before; also kept as different: the same type in a different ornament border.
- **Enschedé** (20251 1743, 22241 1744, 20246 1748, 20249 1757, b30530398 1768, 20277 1806, 21709 1825): the 1744 Epreuve is the 1743 setting; from 1748 on the pages were reset or re-bordered, so almost nothing else repeats. 34 rejected. **21 deleted:** 22241 27→9, 20246 32→31, 20249 52→50.
- **Blake, Garnett** (6027 1819, 22212/22219/22220/22221 1826–28, Stephenson Blake 22227 1830): 6027 carries a "Wm. Caslon, Salisbury Square" imprint (Blake, Garnett bought that foundry); the 1827 book and the 1830 Stephenson, Blake select specimen reprint most display pages. 7 rejected. **65 deleted:** 22219 115→98, 22220 6→1, 22227 72→29.
- **Later Fry** (20294 1795, 6949 1799, 20295 1800 as anchors; 31553 1805 ornaments, 31572-pdf 1814, 22232 1816, 6339 1824, 43321-pdf 1828): the cut pages repeat from 1799 on (the 1800 pass had missed 8 of them); the 1824 and 1828 display pages reuse the 1816 settings under new headings or a "Edmund Fry and Son" imprint. 35 rejected. **126 deleted:** 20295 30→22, 31553 24→6, 22232 125→101, 6339 112→100, 43321-pdf 167→103.
- **Caslon & Catherwood → Livermore** (33018-3/-4 1795–96 as anchors; 37051-1 1805, 37953 1820, 19505 1821, 20270 Bessemer/Catherwood 1825, 11136-pdf 1825, 62241 1830): 1820, 1821, 1825 and 1830 share most display, black-letter, flower and cut pages. 48 rejected. **235 deleted:** 37953 90→86, 19505 123→68, 11136-pdf 158→61, 62241 263→184. Note: 62241 was the keeper in the same-year pass, so some of those 1830 pages are now gone too; the 1825 or earlier copy is kept.
- Ids in `importer/review/deleted_dedup_{ensl,bg,fryl,cc}.json`, [deleted, kept] pairs in `importer/review/dedup_{ensl,bg,fryl,cc}_pairs.json`.

## Smaller-pairs dedup (2026-12-07)
Same method as the later-editions pass (runalign → famcheck sheets → zooms by eye → famfinal → delete_ids). 30 pages deleted.
- **Stephenson** (1796 `20288_202207`, 1797 `20269`; `bub_gb_4-pbAAAAQAAJ` first in priority): 6 pairs, all the same setting → 6 deleted from 20269. `deleted_dedup_ste.json`, `dedup_ste_pairs.json`.
- **Bessemer** (1821 `22222_202208`, 1825 `20270_202208`, 1830 `6235_20211124`): 26 candidate pairs, 24 accepted (same borders and text; a renamed heading counted as a repeat). Rejected #7 (Metal Dashes: different dashes) and #10 (display page: "HITCHIN Charlton Herts" vs "HITCHIN Charlton"). 24 deleted: 14 from 1825, 8 from 1830 (as listed in `deleted_dedup_bes.json`). The 1821 book keeps every page.
- **Gillé** (9 pairs), **Mozet** (9), **Rosart** (3): every candidate was a lookalike (different border, text or setting), nothing deleted.
- **Didot** (four books, different founders) and **Lindauer** (`mdz:bsb10636595`, `bsb10710856`, `bsb10710857`; the 1825 book is entirely reset): no candidates, nothing deleted.
- `dedup_getbooks.py` now takes non-IA ids as `mdz:id`.

## ATF catalogue dedup (2026-12-07)
37 American Type Founders books (1893 Cleveland specimen to the 1976 handy index; priority by year, list in the scratchpad `atf_pri.txt`). ATF reused electrotyped pages across catalogues out of order, so `dedup_pairalign.py` (monotone alignment) doesn't fit.
- **`importer/review/dedup_anyorder.py`** (new): order-free matcher. Crops each 200px thumb to its printed area, hashes a 64-row ink profile (4 bands × 16 bits; bands with more than 400 pages skipped), and scores candidate pairs in different books by row-profile correlation × best 24×32 miniature correlation (±1 px shift). The ATF run: 9282 pages, 114424 candidates, 1765 pairs ≥0.8 by the product threshold; the best earlier match for each later page gave 1000 candidates (scores 0.95 down to 0.64), checked by eye on 63 4×4 sheets.
- **Rules:** accepted the same setting with a renamed or added heading, a changed imprint or footnote, or trivial digit/price changes. Rejected reset or reordered lines, changed lines (e.g. "Hound NETS" vs "Beaver NETS"), different faces, calendars for different years, front matter, different border grids, and plain text pages that could not be confirmed as the same setting. Precision fell fast below 0.72: only 24 of the last 232 candidates were accepted.
- **638 accepted** (531 clusters, earliest book keeps). **638 deleted**, mostly from the three IA desk-book scans (`deskbookoftypesp00/01/02amer`) and `specimensofborde00ameriala`. Ids in `deleted_dedup_atf.json`, [deleted, kept] pairs in `dedup_atf_pairs.json`.
- **62 of them were deleted separately** (with the user's OK): `delete_ids.py` skips ids already in another deletion record, and these were listed in `deleted_classify_remove.json` but were still live, because they are pictorial pages (cuts, borders) restored later with `type_classes = ['images']`. Checked: 949 of the 2128 ids in `deleted_classify_remove.json` are live, all `images`, so that file is not a record of what is gone. `deleted_dedup_atf.json` now holds all 638.
- `dedup_getbooks.py` now pages past PostgREST's 1000-row cap (`americanspecimen00amerrich` has 1100 pages).

## Fry & Caslon second pass (2026-12-07)
The first Fry and Caslon passes used monotone alignment, which misses pages that moved within a book. Both families were rerun with `dedup_anyorder.py` (min score 0.6; best earlier match for each later page).
- **Fry** (14 books, 1785–1828, priority by year with 33018-1 as 1787): 211 candidates, **119 accepted and deleted**. Mostly cut, ornament, flower and border pages (1798 and 1799 reuse the 1794 cuts; 1800 and 1805 reuse 1798/99), plus some display and text pages with identical headings and line breaks. 30 of the 50 Fry-side pages in 33018-1 duplicated the 1786 book. Rejected: different body or No. (e.g. English Roman No. 2 vs No. 4), re-dated script invoices, rearranged cut pages, framed 1824/1828 pages with different headings, and dense text pages that could not be confirmed at sheet size.
- **Caslon** (15 books, 1764–1830; 33018-3/-4 ahead of 33018-1; 62241 ahead of the other 1830 copies): 131 candidates, **44 accepted and deleted**, mostly 1830 (22213) and 1821–25 display pages, cuts and borders that repeat 1820–25 pages, plus 7518/4 (= 6073/4, Five Lines Pica). Rejected the same kinds of lookalikes, plus open vs solid versions of a face.
- Ids in `importer/review/deleted_dedup_{fry2,cas2}.json`. Candidate and priority lists stayed in the session scratchpad (`fry2_sel.json`, `cas2_sel.json`).

## Other families, order-free pass (2026-12-07)
The remaining specimen families were rerun with `dedup_anyorder.py` (min score 0.6, best earlier match per later page, same priority orders as their first passes). Far fewer misses than Fry/Caslon: 235 candidates, **28 accepted and deleted**.
- Figgins 2 of 55, Thorowgood 5 of 25, Wilson 3 of 56, Miller 3 of 51, Enschedé 5 of 14, Blake & Garnett 7 of 22, Bessemer 2 of 4, Thompson vignettes (6128 vs 6129) 1 of 4. Stephenson and Montreal had no candidates.
- Accepted: same setting with identical line breaks (incl. Enschedé sheets reprinted with a different ornament frame, and a renamed heading, Kleine Paragon → Paragon); Blake & Garnett display pages (MER mount, MASBRO, HAMBURGH SALE, HAMBLETONIAN).
- Rejected: different body or No.; reset lines; cut/vignette pages with some cuts swapped; flowers pages with different rows; dense text pages not confirmable at sheet size (most Wilson and Miller candidates).
- Ids in `importer/review/deleted_dedup_{fig3,tho3,wil3,mil3,ens3,bg3,bes3,vig3}.json`, pairs in `dedup_*3_pairs.json`.

## Cross-source dedup (2026-12-07)
Earlier dedup only compared books within one source. All live books (IA 275, LoC 47, MDZ 21, Commons 18) were grouped by title, maker and year (±3) to find the same book held by two sources; 200px thumbs were fetched for the LoC and Commons pages involved (into `ia_thumbs200/`), then matched with `dedup_anyorder.py` and checked by eye. **322 pages deleted.**
- **Bruce 1848:** LoC `01026424/1` is the very same IA scan (`specimensofprint00bruc`); all 217 LoC pages were pixel-identical to the IA page of the same number. Kept the IA copy, deleted the LoC copy. Also one 1848 cut page that repeats 1828 (`bub_gb_C41QAAAAYAAJ/382`).
- **Luce 1771 (Essai d'une nouvelle typographie):** the IA copy `20284_202208` (78 pages) is wholly contained in the fuller LoC copy `49036655/1` (109 pages): IA page n = LoC n+6 (n+10 from p.102, n+34 from p.184), all 78 checked by eye. Kept LoC, deleted the IA pages. The LoC photos have dark surrounds, so the standard matcher missed most pairs; matching needed a paper-then-ink crop.
- **Henry Caslon 1841** (`SpecimenOfPrintingTypes`, not in the earlier Caslon passes): 24 display, text and cut pages that repeat the 1820s Caslon books deleted.
- **Commons Figgins:** 2 single-page crops of pages already in IA Figgins books deleted.
- Checked and kept (different settings): Fournier 1742/1745/1764 (LoC 1764 *Les caractères* vs *Manuel* vol. 2 look alike but differ), Bodoni 1818 vol. 1 vs vol. 2 and the IA fragments, Didot, Levrault, the Bruce 1828/1869/1882 cut pages (rearranged), most Bruce cross-edition pairs.
- `delete_ids.py` now skips an id recorded in another `deleted_*.json` only if it is really gone: 74 of the LoC Bruce pages were listed in `deleted_cuts_1.json`/`deleted_classify_remove.json` but live again. A check of all 3,268 ids in earlier dedup lists found none still live.
- Ids in `importer/review/deleted_dedup_xsrc.json`, pairs (deleted → kept) in `dedup_xsrc_pairs.json`.

## Within-book dedup (2026-12-07)
Earlier passes only compared different books. `dedup_anyorder.py ... --within` now compares pages of the same book (thumbs looked up in `ia_thumbs200/`, `loc_thumbs200/` and `$EXTRA_THUMBS`). Run over all 359 live typography books (40,316 pages; 903 missing LoC/Commons 200px thumbs were fetched first). **92 pages deleted.**
- **Method:** the 200px matcher gives ~32,000 same-book pairs, because pages in one book share frames and layouts. A second score (`wb_fine.py` in the scratchpad: 64x96 high-pass correlation) ranked them; the 759 pairs scoring 0.8+ (outside Bodoni's *Manuale*) were fetched at 800px, scored again with an FFT correlation, and the top ~250 checked by eye on sheets with a readable crop of the top of each page. A random sample of the low scorers held no repeats.
- **Where the repeats were:** the IA *Fragments of specimen books* (`6166-pdf`, 42: one Garamone leaf appears 18 times, plus repeated Canoncino, Petit-Canon, Corale, Lettura and Silvio leaves), a doubled section of the *American Line Type Book* (10), Bruce 1828 border and cut pages (7), *Le livret typographique* (4), Farmer's *Typographic specimens* (rescanned pp. 113/117/119), Wm. H. Page wood type, the *One-Line Specimens* character list, and single pages in 14 other books.
- **Rejected (look alike, differ):** numbered border series (Keystone "No. 3/4/5/6/7"), Monotype job arrangements, Plimpton and Norwood pages that set the same text in different faces (only the footer or header names the face), Caslon "No. 1/No. 2" and Montreal "Bourgeois No. 1/No. 2" (same line breaks!), Linotype 7- vs 8-point spreads, the LoC polyglot and Spanish reading pages, and a page shown with and without a pasted slip.
- **Bodoni *Manuale tipografico* 1818 (LoC `02018918/1` and `/2`), checked 2026-12-07, no repeats found:** all 562 pages fetched at 800px and every pair within a volume scored (~78k pairs) with an FFT correlation of a 120x200 box at the text centre (400px-tall high-pass). The 84 top pairs (0.79+, all in vol. 1) were checked by eye; every one has a different page number and city label (same Cicero text set in neighbouring sizes). Limit: a simulated rescan only scored ~0.8, the same range as these distinct specimens, so a rescanned leaf in the lower range could have been missed. No identical images (max 0.935). Nothing deleted.
- Ids in `importer/review/deleted_dedup_within.json`, pairs (deleted → kept) in `dedup_within_pairs.json`.

## Fourth IA batch: 23 more specimen books (2026-12-08)
- **23 books** found by further Internet Archive searches (Google Books scans of Italian, French and German specimens, plus English, American and Japanese ones) are at the end of `TYPE_BOOKS` in `importer/import_museums.py`, with their collections in `NEW_IA_COLLECTION` (European unless noted). Ids are in `importer/review/new_books.txt`, coded N01–N23 in that order:
  - N01 Paroni 1802; N02 Conti 1818; N03 Cataneo 1828; N04 Fonderia Reale, Turin 1830; N05 Cartallier 1838; N06 Antonelli 1845; N07 Solazzo 1858; N08 Reali 1872; N09 Priulla 1910.
  - N10 Decker 1861; N11 Haenel 1847; N12 Haenel *Polytypen*; N13 Krebs 1899; N14 Haas *Neuheiten* 1917; N15 Enschedé/Gando 1917; N16 Warnery 1875.
  - N17 Austin 1838; N18 Reed & Pardon; N19 Mowbray 1883; N20 Boston Type & Stereotype Foundry 1857 (foundries); N21 New England Type Foundry 1875 (foundries); N22 Pacific Press electrotypes 1885; N23 Seibundo 1903.
- **Left out:** Bruce `bub_gb_-PdBAAAAYAAJ` (c. 1870) prints from the same plates as `bub_gb_sPFBAAAAYAAJ`, which is already in (111 of 248 pages match). A comment in `TYPE_BOOKS` marks it.
- **Dry run** `review/dry_ia_new.jsonl` (3,374 pages; not committed, like the earlier dry files). Before judging, the matcher found 44 repeats inside the books (`review/new_dups.json`, pairs in `new_dup_pairs.json`): Haenel *Polytypen* 17, Krebs 13, Haenel 9, Cartallier 3, Cataneo 1, Austin 1. They were never inserted.
- **Every page was judged by eye** on 111 contact sheets with `review/nw_classify.py` (`queue`, `sheet`, `accept`, `apply`; same commands as `md_classify.py`). Judgments are in `review/nw_judgments.json`. Of 3,330 pages, 2,764 are kept and 566 are never inserted (together with the 44 repeats, listed in `review/removed_new.json`): covers, titles, prefaces, price lists, contents, section dividers, blanks, show-through, library slips, Austin's tissue interleaves, the Hullmandel lithography pamphlet bound into Reed & Pardon, the presses and tools in New England's catalogue, and these repeats found by eye:
  - Decker p58; Haenel pp. 231, 233, 234, 236, 276–278 (runs scanned two or three times); Krebs pp. 40, 50, 208, 212, 433, 509; Haas p14 (a spread scanned twice); Seibundo pp. 176–177.
  - The 0.95+ thumbnail-correlation check (each page against the next 4) misses repeats whose scan is shifted (Krebs 1545/1566 scored 0.2), so suspicious pairs were compared enlarged.
- **Inserted 2026-12-08** with `python3 -I nw_classify.py apply`. A check that day found 2,764 live rows across the 23 books, all classed. Counts: modern 754, ornament 611, images 595, blackletter 244, display 217, other 99, script 90, slab 64, grotesque 49, oldstyle 41.
- **Conventions** follow the earlier batches, plus:
  - **Enschedé/Gando 1917 (N15)** shows Gando's 18th-century-style romans as recut in the 19th century. They are classed `modern`, not `transitional` (all 44 first judgments were changed).
  - Italian/French 19th-century romans → `modern`; Italienne, Tuscan, Memorial, Runic, Gallican, Latin (wedge-serif) and ornamented or shaded faces → `display`. US "Gothic" = sans → `grotesque`; Antique/Ionic/Clarendon → `slab`; Old Style (Mowbray "O.S.") → `oldstyle`.
  - Japanese, Greek, Russian, Hebrew, Sanskrit, fractions and maths/Go signs → `other`.
  - Pages mixing several faces get the dominant one, or `display` when no face dominates (New England's catalogue).
  - Pacific Press (N22) is an electrotype catalogue: all its cut pages → `images`; Seibundo's frame, rule and border pages → `ornament`.
- **Racist silhouettes deleted (user decision 2026-12-08):** Krebs pp. 549 and 603 (`ia:schriftproben00benj/548`, `/602`) are caricature silhouettes ("Nigger-Silhouetten"). The user chose to delete them. They are marked `remove` in `nw_judgments.json`, so a re-`apply` won't bring them back, and are recorded in `review/deleted_krebs_silhouettes.json`. 2,762 pages of the batch stay live; images 593.

## Polona (Biblioteka Narodowa) specimen books (2026-12-08)
- **Why Polona:** e-rara (ETH Zürich) and Europeana block automated access the same way Gallica does, so they stay out. Polona (polona.pl, National Library of Poland) has no robots restrictions and a JSON API.
- **API notes:** search `POST /api/search-service/search/simple`; item metadata `GET /api/search-service/search/{oid}`; pages `GET /api/library-object-query/digital-objects/{oid}/contents` (each page has a IIIF Image API 3 `info.json`). Only IIIF URLs are stored. Item pages are `https://polona.pl/preview/{oid}`. Row ids are `polona:{oid}/{page}`.
- **48 books** are in `POLONA_BOOKS` in `importer/import_museums.py` (`fetch_polona_typography`, source `polona`, collection `european`), coded P01–P48 in that order; ids are in `importer/review/polona_books.txt`. They run from a 1671 *Specimen characterum* through Pinard, Tauchnitz, Breitkopf, the Imprimerie royale, Krebs, Theinhardt, Stempel and Brockhaus to some 30 Polish printers' and foundries' *Wzory pism* / *Wzory czcionek* (Czech, Jeżyński, Idźkowski, Koziański/Orgelbrand, Mazowiecka, Zorza, Drukarnia Uniwersytetu Jagiellońskiego and others, up to 1948).
- **Rights:** a book is imported only if Polona marks it not copyright-protected with license "Domena Publiczna" → `PDM-1.0`.
- **Left out (10):** Bank Polski 1828, Drukarnia Uniwersytecka 1841, Kurjer Warszawski 1882, Anczyc 1884, Związkowa 1896, *Wzory czcionek* 1903, *Wzory pism* 1912, Wierzbicki 1914 and Drukarnia Państwowa 1925 are already live from Wikimedia Commons (uploads of the same Polona scans); Tauchnitz 1825 is the same edition as IA `6170_20220802`. A comment in `POLONA_BOOKS` lists them.
- **Duplicate books:** P02 is a second copy of P01 (1671), P31 of P30 (Mazowiecka 1929) and P48 of P47 (1948). All 84 of their pages are in `review/polona_dups.json` (pairs in `polona_dup_pairs.json`) and are never inserted.
- **Every page was judged by eye** on contact sheets with `review/pl_classify.py` (`queue`, `sheet`, `accept`, `apply`; same commands as `md_classify.py`). Judgments are in `review/pl_judgments.json`. Of 4,237 queued pages, 2,932 are kept and 1,305 are never inserted (listed with the duplicate books in `review/removed_polona.json`, 1,389 ids): covers, titles, prefaces, blanks, show-through, contents and price lists, photos of equipment and staff, and in-book repeats. P34 (Koziański 1930) was scanned twice per page: the second copy of each pair and the spreads were removed. P37 and P47 have blank versos, removed.
- **Counts of kept pages:** modern 560, grotesque 348, display 346, ornament 344, oldstyle 323, images 280, other 198, blackletter 190, geometric 126, script 102, slab 95, transitional 12, engraved 8.
- **Conventions** follow the earlier batches, plus:
  - Romański, Lessing, Excelsior, Sejmowa, Naudin, Półtawski and Mediaeval → `oldstyle`. Seculum, Amerykański, Bodoni, Didot, Walbaum and Polish "Antykwa" → `modern`.
  - Paneuropa, Baccarat, Nil, Futurum and the geometric Afiszowe (poster) faces → `geometric`.
  - Cyrillic, Greek, Hebrew and Arabic, plus signs, music and maths → `other`. Typewriter faces → `other` (as text).
- **Migration 014** (`supabase/migrations/014_polona_source.sql`) adds `polona` to `items_source_check`. `web/app.js` labels the source; assets bumped to `?v=26`.
- **Inserted 2026-12-08.** Migration 014 was run in the Supabase SQL Editor, then `python3 -I pl_classify.py apply` inserted the 2,932 kept pages. A check that day found 2,932 live `polona:` rows, all `PDM-1.0`, all classed, none of them a removed page, and every class matching its judgment. On a fresh database, run 014 before `apply`, or the insert fails with error 23514. `review/dry_polona.jsonl` (4,321 rows) is the dry run `apply` reads; like the other dry files it is not committed.

## Source search; Newberry and Boston Public Library images (2026-12-08)
- **Searched about 30 digital libraries** for more specimen books. Blocked to automated access, so left out (we don't bypass robots rules or bot checks):
  - **Staatsbibliothek zu Berlin:** it scanned about 1,900 public-domain foundry specimens in 2021–2026 (Decker, Woellmer, Stempel, Bauer, Berthold, Schelter & Giesecke, Ludwig & Mayer and many more), found through the SLUB Dresden catalogue. Its image server `content.staatsbibliothek-berlin.de` has `Disallow: /` for all agents. The same scans are mirrored by SLUB (`digital.slub-dresden.de` → sachsen.digital) and ZLB Berlin, both behind an Anubis bot check. The only way in would be to ask Berlin for permission.
  - Also blocked: Rostock (Anubis), Yale (robots blocks `/manifests/`), Princeton (manifests on `figgy.princeton.edu`, `Disallow: /`), Cornell, Cologne, e-rara, Europeana.
  - Little or nothing relevant: Heidelberg, Göttingen, the Czech national library (Kramerius).
- **Newberry Library** (`source` `newberry`, license `NoC-US`): of the 44 items in its "Type specimens" format, 34 are "No Copyright - United States" and 10 "Copyright Not Evaluated" (Morgan Press, Tempo, Eden, Stymie, Phillips; left out). Manifests are IIIF 3 at `collections.newberry.org/IIIF3/Presentation/Manifest/{id}`; images are level0 but answer `full/400,` and `full/1200,`. The manifests carry no dates or rights, so dates were read from the images and some are estimates ("c."). The 9 multi-page objects (Firmin Didot sheets, *A specimen of printing types*, *Kleine Buchstaben* and others) have manifests with no pages, so they are left out.
- **Boston Public Library** via Digital Commonwealth (`source` `bpl`, license `NKC`): *Type specimens* (c. 1834–1857), sheet 1; sheet 2 is blank. Wrightson's 1922 Linotype book (Historic New England) is left out: reuse "contact host".
- **Judged by eye** on one contact sheet. Kept 19 images, listed with their classes in `SMALL_ITEMS` in `importer/import_museums.py` (`fetch_small_typography`, sources `small_typography`): Bernhard Brushscript (Bauer 1928), an ATF cuts spread, *Alphabetum arabicum* (Rome 1592), Roman Scherer wood type (4 folios), H. W. Caslon wood letter (4 spreads), an *Encyclopédie* plate, Monotype *Alphabets for students of typography* (2), Enschedé Lutetia (2), Cooper Black, and the BPL sheet. Left out: two covers, two title pages, the Roman Scherer spread 10v–11r (repeats folios 10v and 11r), and Thorowgood's Four line pica Egyptian and Five line pica No. 5, which are already live as `ia:5987_20220711/220` and `ia:20264/48`.
- **Migration 015** (`supabase/migrations/015_newberry_bpl_sources.sql`) adds `newberry` and `bpl` to `items_source_check`. `web/app.js` labels both sources and the `NoC-US` and `NKC` licenses; assets bumped to `?v=27`.
- **Insert status (2026-12-09): inserted and verified.** Migration 015 run in the SQL Editor, then `python3 -I import_museums.py --sources small_typography` upserted 19 rows. Live: 18 `newberry:` (NoC-US; 11 display, 2 script, 2 images, 2 oldstyle, 1 other) and 1 `bpl:` (NKC, modern); thumbnails load. `review/dry_small.jsonl` is the dry run (not committed).

## Where similar sites get their images (2026-12-09)
- **Public Domain Image Archive** (pdimagearchive.org, from The Public Domain Review): about 150 sources on its /sources page. Biggest: Internet Archive (3,383), Library of Congress (1,273), Smithsonian Libraries (1,171), Biodiversity Heritage Library (1,051), Rijksmuseum (748), Flickr Commons (743), Getty (657), California Digital Library (577), Met (547), Wellcome (496), NYPL (437), British Library (429), Toronto (446), BPL (286). Hand-picked images, not bulk imports.
- **Openverse** (openverse.org/sources): bulk API sources: Met (500k), Cooper Hewitt (92k), Brooklyn Museum, Cleveland, SMK Denmark, Rijksmuseum, Wellcome, BHL, Europeana, Flickr, Commons, rawpixel.
- **Old Book Illustrations:** its own scans plus other online collections (none named).
- **Checked for us (type and lettering):**
  - **Met** (collectionapi.metmuseum.org, CC0, no key; `/v1/search` retired 2026-10-01, use `/v1.1/search` with `limit`/`offset`). Drawings and Prints (departmentId 9) has writing books and calligraphy manuals (e.g. 354468, 1538–41, 105 images), decorated alphabets (700315–700322) and lettering books. No type-foundry specimens found.
  - **Cooper Hewitt** (via Smithsonian Open Access, `api.si.edu`, CC0): "lettering" 6,492 hits, "alphabet" 445 (letter designs, 1680s–1910s). Needs a free api.data.gov key (DEMO_KEY rate-limits after a few calls).
  - **Out:** Art Institute of Chicago API (Cloudflare check), Delpher (robots `Disallow: /`), Toronto (robots disallows `/api/`), Yale Center for British Art and Cornell (403).

## Alphabets & writing books: the Met and Cooper Hewitt (2026-12-09)
- **New collection** `lettering` (chip "Alphabets & writing books" in `web/index.html`; label in `web/app.js`; assets `?v=29`). Rows are `classification = typography`, `medium = lettering`, one row per image, grouped into books by `book_id`.
- **Migration 016** (`supabase/migrations/016_met_source.sql`) adds `met` to `items_source_check`. Applied.
- **Importer:** `python3 -I import_museums.py --sources lettering` reads `importer/lettering_items.json` (the judged list; edit it to add or drop items). Met ids are `met:{object}` or `met:{object}/{page}` for multi-image objects (source_id carries the page too, because `(source, source_id)` is unique). Cooper Hewitt ids are `si:{idsId}`, IIIF from `ids.si.edu`.
- **Cooper Hewitt (120):** Smithsonian Open Access API (`SI_API_KEY` in `.env`, an api.data.gov key), `unit_code:CHNDM`. 139 candidates judged by eye; dropped album covers, blank versos and duplicate views. Series: Newes ABC panels, decorated capitals, ciphers, pictorial alphabet, designs for letters, Mitelli's Alfabeto in Sogno, monogram album, others one book each.
- **The Met (235):** Open Access API (CC0, no key). `/v1/search` is retired; use `/public/collection/v1.1/search?title=true&hasImages=true&isPublicDomain=true&departmentId=9|16&q=...` (limit/offset). 3,345 objects fetched, 154 title candidates, 295 images judged by eye. Kept: Neudörffer's writing book (1538–41, 99 pages; 6 blank/offset pages dropped), an early-17th-c. calligraphy album (26), woodcut initial series (1490s–1530s), decorated Roman alphabets, Louis XIV letters, Newes ABC, 1830s illuminated initials, blackwork and pendant alphabets, monogram designs. Dropped: the separately catalogued "Calligraphic Exercise" sheets (same images as the album pages), devotional IHS prints, bank-note and glassware "specimens", book-form objects, faint or duplicate drawings. The Met sometimes answers 403 (Incapsula); retrying after a pause works.
- **Classes:** writing books and calligraphy are `script`; everything else `ornament` (two Cooper Hewitt dedications are `engraved`).
- **Cooper Hewitt second pass (23 more, 143 in all):** re-filtered the 7,040 saved search rows (queries were capped at 1,500 results each) and ran 18 more targeted searches ("capital letter", "chiffres", "initials", "illuminated", "sign", "type" and others; almost nothing new). Kept: Ranson's hand-coloured floral monograms (c. 1780, 10), Jakob Frey's decorated capitals A–C (1715), Oppenord's ornamental B designs (3) and illuminated F, Beham's *Genius with Alphabet* (1545), two more Mitelli *Alfabeto in Sogno* proofs, Sara Ker's illuminated B (c. 1893) and Colby's two initial frames (c. 1910). Dropped album covers, bookplates and faint pencil sketches.
- **Embroidered samplers (176, added 2026-12-09 at the user's request):** 339 Cooper Hewitt samplers (1600s–1890s, CC0) judged by eye on the first image of each; kept 176 where stitched alphabets or lettered verses are a main part of the design, dropped mostly pictorial ones, band samplers with only a stray letter row, whitework and faded pieces. `book_id` `si:samplers`, ordered by decade; class `other`; title "Sampler by {maker} ({country})" where the maker is known. The Typography intro now mentions them (1480s–1890s).
- **Initials class (2026-12-09):** new type class `initials` ("Initials & decorated letters"); `ornament` is now "Ornaments & borders". The 245 lettering items that were `ornament` (drop caps, decorated alphabets, monograms, ciphers) moved to `initials` in `lettering_items.json`. Specimen pages: the classifier's "Initials" keywords now map to `initials`; re-run over the OCR stored in `description` found 564 pages naming an initials face, all 564 judged by eye on contact sheets, and 263 that actually show decorated initials got `initials` added (existing tags kept). Dropped mostly display-face pages whose OCR says "with 12 Point Initials" (large capitals, not decorated initials), indexes, covers and price lists.
- **Cooper Hewitt full-size images:** ids.si.edu refuses to upscale, so `!1200,1200` returned HTTP 400 for the 40 scans under 1,200 px. Those items carry `max_px` in `lettering_items.json` and use `full/full` instead; all 319 full-size URLs checked 200. (The server sends no Content-Type header; images still load.)
- **Checks (2026-12-09):** sampled 40 image URLs per source (IA, LoC, Commons, MDZ, Polona, Met, Newberry, BPL): all load. No typography page lacks a class; no year outside 1450–1980 and no book with pages of different years; the only rows without a year are 32 undated samplers. 4,130 specimen pages are class `other` only: a 48-page sample was about 40% non-Latin scripts, signs, music and calendars (correct) and the rest Latin display and wood-type faces the name list does not know — a possible future pass.


## "Other" specimen pages sorted by eye (2026-12-09)
- `importer/review/classify/other_pass.py` queues the 4,129 specimen pages tagged only `other` (`queue`), builds 40-up contact sheets (`thumbs`, `sheet K`), records judgments per sheet (`accept K n:class n1-n2:class`; unlisted pages take their guess, mostly `display`) and PATCHes the non-`other` ones (`apply`, resumable via `other_applied.json`). Sheets go to `classify/other_sheets/` (not committed).
- 3,409 pages judged: 1,500 moved (1,477 display, 15 grotesque, a few oldstyle/engraved/transitional/ornament), 1,909 confirmed other (non-Latin scripts, signs, music, figures, calendars, chess, text pages, typewriter faces).
- Not done: ~720 LoC pages (sheets 80–97, ids 3161–3880). tile.loc.gov returned 429 for their thumbs. When `thumbs` can fetch them, run `sheet 80`…`sheet 97`, `accept`, then `apply`.

## "Other" pass double-checked (2026-12-09)
- `importer/review/classify/other_verify.py` re-checks the same 4,129 pages at a larger size (15-up sheets with titles): `build` writes `verify_list.json` (id, src, guess, DB class at build time), `thumbs [src]` fetches thumbs, `sheet K` renders `classify/verify_sheets/vK.jpg` (not committed), `set K n:cls[+cls] n1-n2:cls` records every page on a sheet into `verify_judgments.json` (unlisted pages keep their current class; `n` may be the sheet position 1–15 or the global #), and `apply` PATCHes pages whose judgment differs from the build-time snapshot.
- All 4,129 pages judged, including the ~520 LoC pages whose thumbs were blocked by a Cloudflare challenge earlier the same day (tile.loc.gov served them normally again later). Corrections: typewriter faces to `slab`, newspaper heads to `display+blackletter`, Civilité to `script`, Fournier prose to `oldstyle`, decorated initials (Revillon, St Petersburg) to `initials`, and first-pass `display` guesses that are really figures, signs, music or non-Latin scripts back to `other`.
- Bug found and fixed: `set` used to take only global page numbers, so overrides typed as sheet positions (66 sheets, 158–276) were silently dropped. They were re-recorded from the session transcript, and the DB was then diffed against the **live** `type_classes` (not the snapshot) and patched: 625 pages. Afterwards 0 of 4,129 pages differ from the judgments.
- Live counts after the fix: other 2,581, display 5,989, slab 2,497, initials 526.

## New source search (2026-12-10)
Candidates are in `importer/review/source_candidates_2026-12-10.json`. Harvard has since been imported (next section). Each library's robots.txt was checked first, and only APIs and image servers that allow automated access are listed.
- **Harvard, Houghton Library (best find, ~14 new books):** the open LibraryCloud API (`api.lib.harvard.edu/v2/items.json?shelfLocator=TypTS&inDRS=true`) lists its digitized type specimens (call number TypTS). IIIF 3 manifests are at `mps.lib.harvard.edu/iiif/3/URN-3:FHCL.HOUGH:{id}` and images at `ids.lib.harvard.edu`; neither has robots rules. Don't use `nrs.harvard.edu` or `viewer.lib.harvard.edu`, which disallow bots. New: a c. 1529 alphabet specimen sheet, Garamond's Grecs du roi alphabet (1550), Medici *Kāfiyah* (1592), Vienna court press (1759), Bodoni *Fregi e majuscole* (1771), Dieterich, Göttingen (1773), *Epreuves des caractères* (1790), Gädicke (1799), New England Type Foundry (1851), Vanderburgh, Wells wood type (1872), Fundição Typographica Portuense (1878), Ploquin wood type (1883), and wood-type books (1885). Harvard's terms put no restriction on public-domain items; check them once more before import.
- **Wellcome Collection (~10):** open catalogue API, IIIF, every item marked PDM. New: Wilson 1783, Stewart & Hutchison, Glasgow 1833, De Vinne Press black letter 1887, the Propaganda Fide alphabets (Greek, Hebrew, Armenian, Ethiopic, Etruscan), a facsimiles-of-early-types book (1840), and Snellen's 1862 eye-test types (optional). Fry 1785, Figgins 1834, Enschedé 1768, Fournier and the Vatican *Indice* are already live.
- **Internet Archive leftovers (~13):** an IA re-search turned up 177 open pre-1930 hits not in the importer. After matching by maker and year against live books, most are copies of books we have. New: W. Hay 1780 and Wilson 1772 (b/w microfilm), Johnson's Caxton memorial specimen 1826, Rodi's *Caratteri stranieri* 1836, Haddon 1902, Inland 1907, Goudy Italian Old Style 1924, Lister's Hebrew types, Toronto Type Foundry brass type, the Universal Type-Making Machine book, two Indian specimens (book and newspaper types 1838; a Tamil specimen), and Savage's *Practical hints on decorative printing* 1822.
- **Rijksmuseum:** 5 "letterproef" objects (CC0, Linked Art API); small.
- **No use or blocked:** Smithsonian Libraries (none in the Open Access API; its books are on IA), Cambridge Digital Library (403), National Library of Scotland (405), HathiTrust (403), Stanford (no open search API), Bodleian (no hits found). NYPL Digital Collections needs a free API token, which the user would have to request.

## Harvard Houghton Library specimen books (2026-12-11)
- **Importer:** `fetch_harvard_typography` in `importer/import_museums.py` (source key `harvard_typography`; 13 books, codes H01–H13 in `HARVARD_BOOKS`). It reads the IIIF 3 manifests at `mps.lib.harvard.edu/iiif/3/URN-3:{urn}` and stores image-service URLs only (`mps.lib.harvard.edu/assets/images/drs:{n}`). `source_url` points at `nrs.harvard.edu` for people to click; the importer never fetches that host (its robots.txt disallows bots).
- **Rights:** Harvard's policy on reproductions of public-domain works places no restriction on them, so every row is `PDM-1.0`.
- **Migration:** `supabase/migrations/017_harvard_source.sql` adds `harvard` to `items_source_check`. Applied in the SQL Editor on 2026-12-11.
- **Judging:** `importer/review/hv_classify.py` (same workflow as `pl_classify.py`, 30 pages per sheet, 39 sheets); judgments are in `hv_judgments.json` and removed ids in `removed_harvard.json`. All 1,146 pages were judged by eye: 617 kept (display 296, text 126, images 104, ornament 91) and 529 removed (covers, blanks, show-through, title pages, price lists, prose, and the printers'-furniture catalogue at the back of H12).
- **Live per book:** H01 Trissino sheet 1, H03 Medici *Kāfiyah* 4, H04 Trattner 81, H05 Bodoni miscellany 4, H06 Dieterich 18, H07 Gädicke 24, H08 New England Type Foundry 161 (many stock cuts), H09 Vanderburgh, Wells 42, H10 Fundição Typographica Portuense 116, H11 Ploquin 127, H12 ATF wood type 36, H13 Cheltenham 3. **H02** (Estienne Greek alphabet, 1550) has **no live pages**: both scans are title pages.
- **Left out on purpose:** Caslon 1764, Fournier 1742, Bodoni *Fregi* 1771, Bodoni *Manuale* 1788 and Haas 1790 (already live from other sources), plus three items that aren't specimens or have no content (*Depositio Cornuti* 1655, the Field & Tuer cover, *Estimating for printers* 1927).
- The site now labels the source "Houghton Library, Harvard" (`web/app.js`), the intro credits it, and assets are at `?v=30`.
- **Still open from the source search:** IA leftovers (~13) and Rijksmuseum (5); Wellcome was imported next (section below), listed in `importer/review/source_candidates_2026-12-10.json`.

## Wellcome Collection specimen books (2026-12-11)
- **Importer:** `fetch_wellcome_typography` in `importer/import_museums.py` (source key `wellcome_typography`, books in `WELLCOME_BOOKS`). It reads each work from the Wellcome catalogue API, takes its IIIF 3 manifest (`iiif.wellcomecollection.org/presentation/v3/{bnumber}`) and stores image-service URLs only. Every item is marked PDM by Wellcome, so rows are `PDM-1.0`. No migration was needed (`wellcome` was already an allowed source). Row ids are `wellcome:{work}/{image}`, so they don't clash with the art rows (`wellcome:{work}`).
- **Judging:** `importer/review/wc_classify.py` (same workflow as `hv_classify.py`); judgments in `wc_judgments.json`, removed ids in `removed_wellcome.json`. All 393 pages judged by eye: 175 kept and 218 removed (covers, blanks, title pages, Latin prefaces and the eye-test stripe charts).
- **Live per book:** Wilson, Glasgow 1783 broadside 1; Stewart & Hutchison, Glasgow 1833: 34 (text faces plus cuts); De Vinne black letter 1887: 29 (incl. its Louis Quatorze script pages); Snellen's test-types 1862: 12 (slab optotypes); *Collection of facsimiles of early printers' types* 1840: 42 (incunabula, classed blackletter or oldstyle by face); Propaganda Fide: Greek 1771: 11, Georgian 1629: 21, Armenian 1784: 20, Etruscan 1771: 5.
- **Catalogue mismatch:** Wellcome work `p9ydtkvx` is catalogued as *Alphabetum Hebraicum* (1771), but its scans are the *Alphabetum Ibericum sive Georgianum* (1629). The rows use the title and date on the scanned title page.
- **Left out:** *Alphabetum Aethiopicum* 1631 (`cwrqbp65`): its images need a Wellcome sign-in (the image server answers 401), so it wasn't imported.
- The site intro now credits the Wellcome Collection.

## Fifth Internet Archive batch (2026-12-11)
- **Books:** the IA leftovers from `importer/review/source_candidates_2026-12-10.json`, in `TYPE_BOOKS` after the fourth batch; ids in `FIFTH_IA_BOOKS` in `importer/import_museums.py`, coded F01–F09 in that order.
- **Left out of the 13 candidates:** `tdl.31401-a-specimen-of-printing-types` (catalogued as a Tamil specimen; the scan is Caslon's 1796 specimen, already in), `cihm_80801` (catalogued as Toronto Type Foundry brass type; the microfilm is a 1901 Laval University visitor guide), `dli.bengal.10689.13643` (1838 Calcutta specimen; IA's image server returns blank pages for it), `gri_33125009575107` (the same 1924 Goudy Italian Old Style booklet as `italianoldstylen00roge`).
- **Judging:** `importer/review/ia5_classify.py` (same workflow as `wc_classify.py`, with OCR guesses); judgments in `ia5_judgments.json`, removed ids in `removed_ia5.json`. The Universal book's faces were judged from larger 400px sheets. `dedup_hash.py` found no repeats against the 34,621 cached live IA pages (Inland 1907 included, against the 1897 and 1902 Inland books).
- **Live per book (662):** Hay, London 1780: 14; Wilson, Glasgow 1772: 22; J. Johnson's Caxton memorial broadside 1826: 1 (ornament); Rodi, *Caratteri stranieri* 1836: 12 (engraved alphabets, mostly `other`); Haddon's Types and Borders 1902: 178 (PDM); Inland Type Foundry 1907: 209; James Lister's Hebrew broadside: 1; Universal Type Caster faces: 182 (PDM); Savage, *Practical hints on decorative printing* 1822: 43 (its colour wood-engraved plates and progressive proofs as `images`; prose, presses and ink swatches removed).
- **Dates set by hand** (`TYPE_BOOK_DATES`): Lister broadside "early 19th century" (1815); Universal book "c. 1910s" (1915). Both are estimates; the Universal book is PDM-marked on IA either way.
- **Importer changes:** a one-page item (a broadside) is no longer skipped as a cover when it has no OCR text. `NO_FACE_TITLES` stops face-name title prefixes for the Universal book (its OCR gave junk like "Maker Series").
- **Titles fixed live:** 108 Universal titles lost their junk prefixes, 13 Inland titles lost junk prefixes ("Complete Series", "Useful Series"…), and "Kenil Worth"/"Mcnally" became Kenilworth/McNally. A re-import of Inland would bring the 13 junk prefixes back.
- **Rijksmuseum** (5 *letterproef* objects in the candidates file) was checked and **not imported** (2026-12-11): the records are CC0, but the images of all five are marked In Copyright (rightsstatements.org InC) and none has a digital image in the API. Four are by André van der Vossen (1893–1963) for Enschedé, 1903–1957; one is anonymous, 1950. Van der Vossen's work stays in copyright until 2034. All candidate sources from 2026-12-10 are now done.

