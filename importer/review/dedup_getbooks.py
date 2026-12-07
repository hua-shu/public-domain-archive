"""Fetch the live rows of IA books (id-range filter; like/ilike time out).
  python3 -I dedup_getbooks.py out.json "book1 book2 ..."   (ids without the ia: prefix; other sources as mdz:id)"""
import json, urllib.request, urllib.parse, collections
env = dict(l.strip().split("=", 1) for l in open(__import__("pathlib").Path(__file__).resolve().parents[2] / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
books = __import__("sys").argv[2].split()
out = {}
for b in books:
    p, b = b.split(":", 1) if ":" in b else ("ia", b)
    q = f"{U}/rest/v1/items?select=*&id=gte.{urllib.parse.quote(p+':'+b+'/')}&id=lt.{urllib.parse.quote(p+':'+b+'0')}&order=id&limit=1000"
    r = []
    while True:  # page past the 1000-row cap
        got = json.loads(urllib.request.urlopen(urllib.request.Request(q + f"&offset={len(r)}", headers={"apikey": K, "Authorization": "Bearer " + K})).read())
        r += got
        if len(got) < 1000: break
    r.sort(key=lambda x: int(x["id"].rsplit("/",1)[1]))
    out[b] = r
    x = r[0] if r else {}
    print(b, len(r), "|", (x.get("title") or "")[:60], "|", x.get("date") or x.get("year"), "|", (x.get("creator") or x.get("maker") or "")[:50])
json.dump(out, open(__import__("sys").argv[1], "w"))
print(sorted(r[0].keys()) if r else "")
