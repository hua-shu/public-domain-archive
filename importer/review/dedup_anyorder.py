"""Find repeated pages between books whose page order differs (ATF catalogues, 2026-12-07).
  python3 -I dedup_anyorder.py live.json out.json [min_score] [--within]   (live.json from dedup_getbooks.py)
--within compares pages of the same book instead (repeats inside one book). Thumbs are looked up in
ia_thumbs200/, then loc_thumbs200/, then any folders in $EXTRA_THUMBS (colon-separated).
Each 200px thumb in ia_thumbs200/ is cropped to its printed area. Candidates come from a 64-row ink-profile
sign hash (4 bands of 16 bits; pages sharing a band are compared). Each candidate is scored by the
correlation of 24x32 grayscale miniatures (shift +-1) times the row-profile correlation. Writes
[[id_a, id_b, score], ...] for pages in different books (same book with --within), best first. Candidates must be checked by eye."""
import json, sys, collections
from PIL import Image, ImageOps
import os
S = str(__import__("pathlib").Path(__file__).parent) + "/"
TD = [S + "ia_thumbs200/", S + "loc_thumbs200/"] + [d.rstrip("/") + "/" for d in os.environ.get("EXTRA_THUMBS", "").split(":") if d]
WITHIN = "--within" in sys.argv; args = [a for a in sys.argv if a != "--within"]
live = json.load(open(args[1])); MIN = float(args[3]) if len(args) > 3 else 0.8
W, H = 24, 32


def norm(v):
    m = sum(v) / len(v); v = [x - m for x in v]; n = sum(x * x for x in v) ** .5 or 1
    return [x / n for x in v]


def feat(i):
    f = i.replace(":", "_").replace("/", "_") + ".jpg"
    t = next((d + f for d in TD if os.path.exists(d + f)), None)
    if not t: return None
    try: im = Image.open(t).convert("L")
    except Exception: return None
    w, h = im.size
    im = ImageOps.autocontrast(im.crop((int(w * .06), int(h * .04), int(w * .94), int(h * .96))))
    box = im.point(lambda p: 255 if p < 150 else 0).getbbox()
    if not box or (box[2] - box[0]) * (box[3] - box[1]) < 0.03 * im.width * im.height: return None
    im = im.crop(box)
    r = im.resize((40, 64), Image.BILINEAR); px = r.load()
    rows = norm([sum(255 - px[x, y] for x in range(40)) for y in range(64)])
    sm = im.resize((W + 2, H + 2), Image.BILINEAR)
    return rows, list(sm.getdata()), sum(1 << k for k, v in enumerate(rows) if v > 0)


def mini(g, dx, dy):
    return norm([g[(y + 1 + dy) * (W + 2) + x + 1 + dx] for y in range(H) for x in range(W)])


F = {}
for b, rs in live.items():
    for x in rs:
        f = feat(x["id"])
        if f: F[x["id"]] = (b, f[0], mini(f[1], 0, 0), [mini(f[1], dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)], f[2])
print("pages", len(F), flush=True)
bands = collections.defaultdict(list)
for i, (b, *_, h) in F.items():
    for k in range(4): bands[(k, (h >> (16 * k)) & 0xFFFF)].append(i)
cand = set()
for L in bands.values():
    if len(L) > 400: continue  # blank-ish or plain pages
    for x in range(len(L)):
        for y in range(x + 1, len(L)):
            if (F[L[x]][0] == F[L[y]][0]) == WITHIN: cand.add((L[x], L[y]) if L[x] < L[y] else (L[y], L[x]))
print("candidates", len(cand), flush=True)
dot = lambda p, q: sum(a * c for a, c in zip(p, q))
out = []
for a, c in cand:
    rs = dot(F[a][1], F[c][1])
    if rs < MIN: continue
    ms = max(dot(F[a][2], s) for s in F[c][3])
    if ms * rs >= MIN * MIN: out.append([a, c, round(ms * rs, 3)])
out.sort(key=lambda x: -x[2]); json.dump(out, open(args[2], "w"))
bp = collections.Counter(tuple(sorted((F[a][0], F[c][0]))) for a, c, _ in out)
print("pairs", len(out)); [print(n, p) for p, n in bp.most_common(60)]
