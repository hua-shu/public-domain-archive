"""Delete the LoC item ids listed in a JSON file (a list), skipping ones already recorded as deleted.
  python3 -I delete_ids.py deleted_<name>.json   (write the file first; it is the record)"""
import json, sys, glob, urllib.request, urllib.parse
from pathlib import Path
S = Path(__file__).parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
f = S / sys.argv[1]; ids = json.load(open(f))
gone = set()
for g in glob.glob(str(S / "deleted_*.json")):
    if Path(g) != f: gone |= set(json.load(open(g)))
ids = list(dict.fromkeys(ids))
# Some ids recorded in other deleted_*.json files were restored later (e.g. deleted_classify_remove.json),
# so only skip a recorded id if it is really gone from the table.
rec = [i for i in ids if i in gone]; live = set()
for i in range(0, len(rec), 40):
    q = "in.(" + ",".join('"%s"' % x for x in rec[i:i + 40]) + ")"
    live |= {r["id"] for r in json.loads(urllib.request.urlopen(urllib.request.Request(
        f"{U}/rest/v1/items?select=id&id={urllib.parse.quote(q)}", headers={"apikey": K, "Authorization": "Bearer " + K}), timeout=60).read())}
ids = [i for i in ids if i not in gone or i in live]; json.dump(ids, open(f, "w"))
n = 0
for i in range(0, len(ids), 50):
    q = "in.(" + ",".join('"%s"' % x for x in ids[i:i + 50]) + ")"
    req = urllib.request.Request(f"{U}/rest/v1/items?id={urllib.parse.quote(q)}", method="DELETE",
          headers={"apikey": K, "Authorization": "Bearer " + K, "Prefer": "return=representation"})
    with urllib.request.urlopen(req, timeout=60) as r: n += len(json.loads(r.read()))
print(f.name, "deleted", n, "of", len(ids))
