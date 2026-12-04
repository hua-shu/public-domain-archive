"""Collect every art (non-typography) row's id, source, artist and year from Supabase.
  python3 -I movements/collect.py -> movements/art_rows.jsonl"""
import json, os, urllib.request, urllib.parse, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": K, "Authorization": "Bearer " + K}
last, n = "", 0
with open(D / "art_rows.jsonl", "w") as f:
    while True:
        q = {"select": "id,source,artist,year_start,classification", "classification": "neq.typography",
             "order": "id", "limit": "1000"}
        if last: q["id"] = f"gt.{last}"
        rows = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{U}/rest/v1/items?{urllib.parse.urlencode(q)}", headers=H), timeout=120).read())
        if not rows: break
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
        last = rows[-1]["id"]; n += len(rows)
        if n % 20000 < 1000: print(n, flush=True)
print("rows", n)
