"""Rebuild and re-insert the LoC pages picked for the `images` class (classify/loc_images_picks.json).
Page fields (source_url, thumb_url, image_url, description) come from the dry run dry_loc.jsonl;
book fields (license, artist, date, collection, book label) are copied from a live page of the same book,
so they match whatever later fixes were applied to that book.
  python3 -I classify/loc_images_restore.py dry     -> classify/loc_images_rows.jsonl (no writes)
  python3 -I classify/loc_images_restore.py insert  -> upserts those rows; ids in loc_images_restored.json"""
import json, re, sys, urllib.parse, urllib.request, importlib.util, os
from pathlib import Path
D = Path(__file__).parent; S = D.parent; IMP = S.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
ROWS = D / "loc_images_rows.jsonl"

if sys.argv[1] == "dry":
    picks = json.load(open(D / "loc_images_picks.json"))["ids"]
    dry = {}
    for l in open(S / "dry_loc.jsonl"):
        r = json.loads(l)
        if r["id"] in set(picks): dry[r["id"]] = r
    book_of = lambda i: "loc:" + i[9:].rsplit("/", 1)[0]          # loc:type/ITEM/VOL/P -> loc:ITEM/VOL
    sib = {}
    for b in sorted({book_of(i) for i in picks}):
        q = f"book_id=eq.{urllib.parse.quote(b)}&select=license,artist,date_text,year_start,medium,collection,title&limit=1"
        got = json.loads(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers={"apikey": K, "Authorization": "Bearer " + K}), timeout=60).read())
        assert got, f"no live page in {b}"
        sib[b] = got[0]
    out = []
    for i in picks:
        d, b = dry[i], book_of(i); s = sib[b]; p = int(i.rsplit("/", 1)[1])
        label = re.sub(r", p\. \d+$", "", s["title"].split(" — ", 1)[-1])
        out.append({"id": i, "source": "loc", "source_id": i[4:], "source_url": d["source_url"],
                    "license": s["license"], "title": f"{label}, p. {p}", "artist": s["artist"],
                    "date_text": s["date_text"], "year_start": s["year_start"], "medium": s["medium"],
                    "collection": s["collection"], "book_id": b, "page_no": p, "classification": "typography",
                    "thumb_url": d["thumb_url"], "image_url": d["image_url"], "colors": None,
                    "description": d.get("description"), "type_classes": ["images"]})
    ROWS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
    print("rows", len(out), "books", len(sib)); print(out[0])
elif sys.argv[1] == "insert":
    rows = [json.loads(l) for l in ROWS.read_text().splitlines()]
    sink = im.SupabaseSink(U, K, 200)
    for r in rows: sink.add(r)
    sink.flush()
    (D / "loc_images_restored.json").write_text(json.dumps([r["id"] for r in rows]))
    print("inserted", sink.written)
