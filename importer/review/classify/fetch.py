"""List unclassified live pages (type_classes null or empty) in books whose cleanup is done
(listed in edges_reviewed.json), in book/page order. Writes classify/queue.json: [{id,title,image_url}]."""
import json, urllib.request, urllib.parse
from pathlib import Path
S = Path(__file__).parent.parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
books = json.load(open(S / "edges_reviewed.json"))
out = []
for b in books:
    q = (f"book_id=eq.{urllib.parse.quote(b.replace('loc:type/', 'loc:'))}"
         "&or=" + urllib.parse.quote("(type_classes.is.null,type_classes.eq.{})") + "&select=id,title,image_url&limit=2000")
    req = urllib.request.Request(f"{U}/rest/v1/items?{q}", headers={"apikey": K, "Authorization": "Bearer " + K})
    rows = json.loads(urllib.request.urlopen(req, timeout=90).read())
    rows.sort(key=lambda r: int(r["id"].rsplit("/", 1)[1])); out += rows
    print(b, len(rows))
json.dump(out, open(Path(__file__).parent / "queue.json", "w")); print("total", len(out))
