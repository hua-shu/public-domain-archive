"""Write each art row's movement chips (groups.py slugs) to items.movements. Needs migration 011.
  python3 -I movements/apply.py dry    -> counts only (movement_rows.json, {id: [slugs]}, is saved after a write)
  python3 -I movements/apply.py write [all] -> PATCHes rows whose chips changed since the last
                                         movement_rows.json (all: every tagged row), and clears rows that lost all chips
Rows are tagged by artist (artist_matches.json from match.py). Re-running after a new import or a
re-match is safe: it sets the column again for every matched row."""
import json, os, sys, time, urllib.error, collections, urllib.request, urllib.parse, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent
sys.path.insert(0, str(D))
from groups import GROUPS, WINDOWS, OVERRIDES
mvs = json.load(open(D / "wd_movements.json"))
by_label = collections.defaultdict(set)
for q, m in mvs.items():
    if m["label"]: by_label[m["label"]].add(q)
q2g = {q: slug for slug, _, labels in GROUPS for l in labels for q in by_label[l]}
order = {slug: i for i, (slug, _, _) in enumerate(GROUPS)}
M = json.load(open(D / "artist_matches.json"))


def fits(m, g):
    if g in OVERRIDES.get(m["qid"], ()): return False
    if m["b"] is None: return True
    lo, hi = WINDOWS[g]
    return m["b"] + 18 <= hi and (m["d"] or m["b"] + 80) >= lo


old = json.load(open(D / "movement_rows.json")) if (D / "movement_rows.json").exists() else {}
tags = {}
for l in open(D / "art_rows.jsonl"):
    r = json.loads(l); m = M.get(r["artist"])
    g = sorted({q2g[q] for q in m["movements"] if q in q2g and fits(m, q2g[q])}, key=order.get) if m else []
    if g: tags[r["id"]] = g
cleared = [i for i in old if i not in tags]  # rows that had chips before and now have none
print("rows tagged", len(tags), "| cleared", len(cleared), "| changed", sum(old.get(i) != g for i, g in tags.items()))
if sys.argv[1] == "write":
    spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
    im.load_env(IMP.parent / ".env")
    U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    H = {"apikey": K, "Authorization": "Bearer " + K, "Content-Type": "application/json", "Prefer": "return=minimal"}
    groups = collections.defaultdict(list)
    for i, g in tags.items():
        if old.get(i) != g or sys.argv[2:] == ["all"]: groups[tuple(g)].append(i)
    groups[None] = cleared
    done = 0
    for g, ids in groups.items():
        for k in range(0, len(ids), 150):
            part = ids[k:k + 150]
            q = "id=in.(" + ",".join(urllib.parse.quote('"%s"' % x, safe="") for x in part) + ")"
            for a in range(6):  # a cold database can time out (HTTP 500/503/504): retry
                try:
                    urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", method="PATCH",
                        data=json.dumps({"movements": list(g) if g else None}).encode(), headers=H), timeout=120).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code < 500 or a == 5: raise
                    print("  retry", e.code, flush=True); time.sleep(5 * (a + 1))
            done += len(part)
        print(" ", done, flush=True) if done % 5000 < 150 else None
    print("written", done)
    json.dump(tags, open(D / "movement_rows.json", "w"))  # saved only after a write, so the next run diffs against the database
