"""Rebuild and re-insert the Commons pages picked for the `images` class (classify/commons_images_picks.json).
Rows come from import_museums.fetch_commons_typography, run only over the categories that hold the picks
(whole categories, so page numbers match the live rows), with type_classes = ['images'].
  python3 -I classify/commons_images_restore.py dry     -> classify/commons_images_rows.jsonl (no writes)
  python3 -I classify/commons_images_restore.py insert  -> upserts those rows; ids in commons_images_restored.json"""
import json, sys, os, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
ROWS = D / "commons_images_rows.jsonl"
if sys.argv[1] == "dry":
    want = set(json.load(open(D / "commons_images_picks.json"))["ids"])
    keys = ("Wzory czcionek (1903)", "Drukarni Uniwersyteckiéj (1841)", "Kurjera Warszawskiego", "Anczyca (1884)",
            "Związkowej w Krakowie (1896)", "Banku Polskiego (1828)")
    im.COMMONS_TYPE_CATEGORIES = [c for c in im.COMMONS_TYPE_CATEGORIES if any(k in c[0] for k in keys)]
    out = []
    for r in im.fetch_commons_typography(10 ** 6):
        if r["id"] in want: r["type_classes"] = ["images"]; out.append(r)
    ROWS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
    print("rows", len(out), "missing", sorted(want - {r["id"] for r in out}))
elif sys.argv[1] == "insert":
    rows = [json.loads(l) for l in ROWS.read_text().splitlines()]
    sink = im.SupabaseSink(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"], 200)
    for r in rows: sink.add(r)
    sink.flush()
    (D / "commons_images_restored.json").write_text(json.dumps([r["id"] for r in rows]))
    print("inserted", sink.written)
