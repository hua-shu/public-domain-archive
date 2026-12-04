"""Record review picks for the American books by book code and page number.
  python3 -I am_picks.py remove|images STEP A01:1,3,4 A02:3,7 ...   -> am_picks.json {step: {remove: [ids], images: [ids]}}
  python3 -I am_picks.py show   -> counts"""
import json, sys
from pathlib import Path
S = Path(__file__).parent; F = S / "am_picks.json"
BOOKS = open(S / "american_books.txt").read().strip().split(",")
rows = [json.loads(l) for l in open(S / "dry_ia_american.jsonl")]
by = {(r["book_id"][3:], r["page_no"]): r["id"] for r in rows}
picks = json.loads(F.read_text()) if F.exists() else {}
if sys.argv[1] == "show":
    for st, v in picks.items(): print(st, {k: len(x) for k, x in v.items()})
    sys.exit()
kind, step = sys.argv[1], sys.argv[2]
ids = []
for arg in sys.argv[3:]:
    code, pages = arg.split(":"); b = BOOKS[int(code[1:]) - 1]
    for p in pages.split(","):
        if "-" in p: a, z = map(int, p.split("-")); ps = range(a, z + 1)
        else: ps = [int(p)]
        for q in ps:
            if (b, q) in by: ids.append(by[(b, q)])
            elif "-" not in p: sys.exit(f"no page {code} p{q}")
d = picks.setdefault(step, {}); d[kind] = sorted(set(d.get(kind, [])) | set(ids))
F.write_text(json.dumps(picks, indent=1)); print(step, kind, len(ids), "added; total", len(d[kind]))
