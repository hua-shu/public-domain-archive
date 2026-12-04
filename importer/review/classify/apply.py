"""Write classify/results.json to the database: classes for kept pages (only where type_classes is still empty),
delete 'remove' pages (recorded in deleted_classify_remove.json). Skips ids already in classify/applied.json.
  python3 -I classify/apply.py"""
import json, time, urllib.request, urllib.parse, urllib.error
from pathlib import Path
D = Path(__file__).parent; S = D.parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
H = {"apikey": K, "Authorization": "Bearer " + K, "Prefer": "return=representation", "Content-Type": "application/json"}
r = json.load(open(D / "results.json")); af = D / "applied.json"; done = set(json.load(open(af))) if af.exists() else set()
def call(method, q, body=None):
    req = urllib.request.Request(f"{U}/rest/v1/items?{q}", method=method, headers=H, data=json.dumps(body).encode() if body is not None else None)
    for a in range(6):  # retry server errors and timeouts
        try:
            with urllib.request.urlopen(req, timeout=60) as x: return json.loads(x.read() or "[]")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 or a == 5: raise
            time.sleep(5 * (a + 1))
n = 0; rem = []
for pid, j in r.items():
    if pid in done: continue
    if j["kind"] == "remove": rem.append(pid); continue
    c = j["classes"] or (["ornament"] if j["kind"] == "ornament" else ["other"])
    n += len(call("PATCH", "id=eq." + urllib.parse.quote(pid) + "&or=" + urllib.parse.quote("(type_classes.is.null,type_classes.eq.{})"), {"type_classes": c}))
    done.add(pid)
rf = S / "deleted_classify_remove.json"; old = json.load(open(rf)) if rf.exists() else []
m = 0
for i in range(0, len(rem), 50):
    q = "id=" + urllib.parse.quote("in.(" + ",".join('"%s"' % x for x in rem[i:i + 50]) + ")"); m += len(call("DELETE", q))
json.dump(old + rem, open(rf, "w")); done |= set(rem); json.dump(sorted(done), open(af, "w"))
print("classified", n, "deleted", m)
