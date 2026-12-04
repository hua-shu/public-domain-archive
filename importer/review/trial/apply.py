"""Write trial results: classes for kept pages (only where type_classes is empty), delete 'remove' pages.
  python3 -I trial/apply.py [--go]"""
import json, sys, urllib.request, urllib.parse
from pathlib import Path
S = Path(__file__).parent.parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
H = {"apikey": K, "Authorization": "Bearer " + K, "Prefer": "return=representation", "Content-Type": "application/json"}
s = json.load(open(S / "trial_sample.json")); r = json.load(open(S / "trial" / "results.json"))
upd, rem = {}, []
for n, j in r.items():
    pid = s[int(n) - 1]["id"]
    if j["kind"] == "remove": rem.append(pid); continue
    c = j["classes"] or (["ornament"] if j["kind"] == "ornament" else ["other"])
    upd[pid] = c
print(len(upd), "to classify,", len(rem), "to delete")
if "--go" not in sys.argv: sys.exit()
def call(method, q, body=None):
    req = urllib.request.Request(f"{U}/rest/v1/items?{q}", method=method, headers=H,
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=60) as x: return json.loads(x.read() or "[]")
n = 0
for pid, c in upd.items():
    q = "id=eq." + urllib.parse.quote(pid) + "&or=" + urllib.parse.quote("(type_classes.is.null,type_classes.eq.{})")
    n += len(call("PATCH", q, {"type_classes": c}))
print("classified", n)
json.dump(rem, open(S / "deleted_trial_remove.json", "w"))
q = "id=" + urllib.parse.quote("in.(" + ",".join('"%s"' % x for x in rem) + ")")
print("deleted", len(call("DELETE", q)))
