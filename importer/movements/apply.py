"""Write each art row's movement chips (groups.py slugs) to items.movements. Needs migration 011.
  python3 -I movements/apply.py dry    -> movements/movement_rows.json ({id: [slugs]}), counts only
  python3 -I movements/apply.py write  -> PATCHes rows, grouped by identical movement lists
Rows are tagged by artist (artist_matches.json from match.py). Re-running after a new import or a
re-match is safe: it sets the column again for every matched row."""
import json, os, sys, time, urllib.error, collections, urllib.request, urllib.parse, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent
sys.path.insert(0, str(D))
from groups import GROUPS
mvs = json.load(open(D / "wd_movements.json"))
by_label = collections.defaultdict(set)
for q, m in mvs.items():
    if m["label"]: by_label[m["label"]].add(q)
q2g = {q: slug for slug, _, labels in GROUPS for l in labels for q in by_label[l]}
order = {slug: i for i, (slug, _, _) in enumerate(GROUPS)}
M = json.load(open(D / "artist_matches.json"))
tags = {}
for l in open(D / "art_rows.jsonl"):
    r = json.loads(l); m = M.get(r["artist"])
    g = sorted({q2g[q] for q in m["movements"] if q in q2g}, key=order.get) if m else []
    if g: tags[r["id"]] = g
json.dump(tags, open(D / "movement_rows.json", "w"))
print("rows tagged", len(tags))
if sys.argv[1] == "write":
    spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
    im.load_env(IMP.parent / ".env")
    U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    H = {"apikey": K, "Authorization": "Bearer " + K, "Content-Type": "application/json", "Prefer": "return=minimal"}
    groups = collections.defaultdict(list)
    for i, g in tags.items(): groups[tuple(g)].append(i)
    done = 0
    for g, ids in groups.items():
        for k in range(0, len(ids), 150):
            part = ids[k:k + 150]
            q = "id=in.(" + ",".join(urllib.parse.quote('"%s"' % x, safe="") for x in part) + ")"
            for a in range(6):  # a cold database can time out (HTTP 500/503/504): retry
                try:
                    urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", method="PATCH",
                        data=json.dumps({"movements": list(g)}).encode(), headers=H), timeout=120).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code < 500 or a == 5: raise
                    print("  retry", e.code, flush=True); time.sleep(5 * (a + 1))
            done += len(part)
        print(" ", done, flush=True) if done % 5000 < 150 else None
    print("written", done)
