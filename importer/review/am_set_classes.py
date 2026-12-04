"""Set type_classes on American-book pages. Input: JSON {id: [classes]}; groups identical lists into one PATCH.
  python3 -I am_set_classes.py file.json"""
import json, sys, urllib.request, urllib.parse, collections, time
from pathlib import Path
S = Path(__file__).parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
m = json.load(open(sys.argv[1])); groups = collections.defaultdict(list)
for i, c in m.items(): groups[tuple(c)].append(i)
n = 0
for cls, ids in groups.items():
    for k in range(0, len(ids), 50):
        q = "in.(" + ",".join('"%s"' % x for x in ids[k:k + 50]) + ")"
        for a in range(5):
            try:
                req = urllib.request.Request(f"{U}/rest/v1/items?id={urllib.parse.quote(q)}", method="PATCH",
                      data=json.dumps({"type_classes": list(cls)}).encode(),
                      headers={"apikey": K, "Authorization": "Bearer " + K, "Content-Type": "application/json", "Prefer": "return=representation"})
                with urllib.request.urlopen(req, timeout=60) as r: n += len(json.loads(r.read())); break
            except Exception as e: print("retry", e); time.sleep(5 * (a + 1))
print("updated", n, "of", len(m))
