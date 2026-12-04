"""Rebuild and re-insert the IA pages picked for the `images` class (classify/images_picks.json).
Rows are built the same way import_museums.fetch_typography builds them, from IA metadata and the
IIIF manifest, but with type_classes = ['images'] and no typeface in the title.
  python3 -I classify/images_restore.py dry     -> classify/images_rows.jsonl (no writes)
  python3 -I classify/images_restore.py insert  -> upserts those rows; ids recorded in images_restored.json"""
import json, sys, urllib.parse, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
ROWS = D / "images_rows.jsonl"

if sys.argv[1] == "dry":
    want = {}
    for i in json.load(open(D / "images_picks.json"))["ids"]:
        ident, leaf = i[3:].rsplit("/", 1); want.setdefault(ident, set()).add(int(leaf))
    meta_of = {b: (s, p) for b, s, p in im.TYPE_BOOKS}
    out, missing = [], []
    for ident, leaves in sorted(want.items()):
        short, publisher = meta_of[ident]
        data = im.http("GET", f"https://archive.org/metadata/{ident}"); meta = data["metadata"]
        year = im.first_year(meta.get("date"), meta.get("year"))
        date_label = str(year) if year else im.clean(meta.get("date"))
        if ident in im.TYPE_BOOK_DATES: year, date_label = im.TYPE_BOOK_DATES[ident]
        license_ = im.ia_license(meta, year); assert license_, ident
        canvases = im.http("GET", f"https://iiif.archive.org/iiif/3/{ident}/manifest.json").get("items") or []
        djvu = im.IA_CACHE / f"{ident}_djvu.xml"
        text_by_leaf = im.ia_page_text(djvu if djvu.exists() else None)
        book = f"{short} ({date_label})" if date_label else short
        found = set()
        for i, c in enumerate(canvases):
            leaf, service = im._page_service(c)
            leaf = i if leaf is None else leaf
            if leaf not in leaves or not service: continue
            thumb, image = im.iiif_sizes(service); text = text_by_leaf.get(leaf, "")
            out.append({"id": f"ia:{ident}/{leaf}", "source": "ia", "source_id": f"{ident}/{leaf}",
                        "source_url": f"https://archive.org/details/{ident}/page/n{i}/mode/1up",
                        "license": license_, "title": f"{book}, p. {i + 1}", "artist": publisher,
                        "date_text": date_label, "year_start": year,
                        "medium": "wood type specimen book" if im.BOOK_COLLECTION.get(ident) == "wood" else "type specimen book",
                        "collection": im.BOOK_COLLECTION.get(ident, "atf"), "book_id": f"ia:{ident}", "page_no": i + 1,
                        "classification": "typography", "thumb_url": thumb, "image_url": image, "colors": None,
                        "description": text[:2000] or None, "type_classes": ["images"]})
            found.add(leaf)
        missing += [f"ia:{ident}/{l}" for l in leaves - found]
        print(ident, len(found), "of", len(leaves), flush=True)
    ROWS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
    print("rows", len(out), "missing", missing)
elif sys.argv[1] == "insert":
    import os
    rows = [json.loads(l) for l in ROWS.read_text().splitlines()]
    sink = im.SupabaseSink(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"], 200)
    for r in rows: sink.add(r)
    sink.flush()
    (D / "images_restored.json").write_text(json.dumps([r["id"] for r in rows]))
    print("inserted", sink.written)
