"""Find new pages that repeat pages already in the archive (or each other), by perceptual hash.
  python3 -I dedup_hash.py dry_new.jsonl out.json
Hashes 200px thumbs in ia_thumbs200/ (fetch the new books' thumbs first with pthumbs). Each page is
cropped to its printed area, then dHashed at 16x16 (256 bits). Compares every new page with every
live IA page whose thumb is cached, and with the other new pages, using 8 bands of 32 bits as a
pre-filter. Near-blank pages are skipped (they are removed by eye anyway).
Writes {"pairs": [[new_id, other_id, distance], ...], "book_pairs": {...}}."""
import json, sys, os, collections, urllib.request
from pathlib import Path
from PIL import Image, ImageOps
S = Path(__file__).parent; ROOT = S.parent.parent; TH = S / "ia_thumbs200"
MAXD = 40  # of 256 bits


def fname(i): return TH / (i.replace(":", "_").replace("/", "_") + ".jpg")


def dhash(p):
    try: im = ImageOps.autocontrast(Image.open(p).convert("L"))
    except Exception: return None
    box = im.point(lambda v: 255 if v < 150 else 0).getbbox()
    if not box or (box[2] - box[0]) * (box[3] - box[1]) < 0.02 * im.width * im.height: return None
    im = im.crop(box).resize((17, 16), Image.LANCZOS); px = list(im.getdata()); h = 0
    for r in range(16):
        for c in range(16): h = (h << 1) | (px[r * 17 + c] > px[r * 17 + c + 1])
    return h


def live_ia_ids():
    import time, urllib.parse
    env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
    U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"'); out = []; last = ""
    while True:
        q = f"{U}/rest/v1/items?select=id&source=eq.ia&order=id&limit=1000" + (f"&id=gt.{urllib.parse.quote(last, safe='')}" if last else "")
        for a in range(5):
            try:
                r = json.loads(urllib.request.urlopen(urllib.request.Request(q, headers={"apikey": K, "Authorization": "Bearer " + K}), timeout=60).read()); break
            except Exception as e: print("retry", e, flush=True); time.sleep(5 * (a + 1))
        else: raise SystemExit("supabase failed")
        out += [x["id"] for x in r]
        if len(r) < 1000: return out
        last = r[-1]["id"]


new = [json.loads(l)["id"] for l in open(sys.argv[1])]
newset = set(new)
old = [i for i in live_ia_ids() if i not in newset and fname(i).exists()]
print("new", len(new), "old cached live", len(old), flush=True)
H = {}
for k, i in enumerate(new + old):
    h = dhash(fname(i)) if fname(i).exists() else None
    if h is not None: H[i] = h
    if k % 5000 == 0: print("hashed", k, flush=True)
bk = lambda i: i.split("/")[0]
byb = collections.defaultdict(list)
for i in H: byb[bk(i)].append(i)
newbooks = sorted({bk(i) for i in new if i in H})
# Stage 1: up to 30 pages per new book against every hashed page -> books that share pages.
items = list(H.items()); flagged = set()
for b in newbooks:
    smp = byb[b][:: max(1, len(byb[b]) // 30)][:30]; hits = collections.Counter()
    for i in smp:
        hi = H[i]
        for j, hj in items:
            if bk(j) != b and (hi ^ hj).bit_count() <= MAXD: hits[bk(j)] += 1
    for o, n in hits.items():
        if n >= 2: flagged.add(tuple(sorted((b, o))))
    print("stage1", b, dict(hits.most_common(4)), flush=True)
# Stage 2: every page of each flagged book pair, plus exact-ish repeats inside a new book.
pairs = {}
for a, o in flagged:
    for i in byb[a]:
        for j in byb[o]:
            d = (H[i] ^ H[j]).bit_count()
            if d <= MAXD: pairs[(i, j)] = d
for b in newbooks:
    L = byb[b]
    for x in range(len(L)):
        for y in range(x + 1, len(L)):
            d = (H[L[x]] ^ H[L[y]]).bit_count()
            if d <= 12: pairs[(L[x], L[y])] = d
book_pairs = collections.Counter((bk(a), bk(b)) for a, b in pairs)
json.dump({"pairs": [[a, b, d] for (a, b), d in sorted(pairs.items(), key=lambda x: x[1])],
           "book_pairs": {f"{a} | {b}": n for (a, b), n in book_pairs.most_common()}}, open(sys.argv[2], "w"), indent=0)
print("pairs", len(pairs)); [print(n, ab) for ab, n in book_pairs.most_common(40)]
