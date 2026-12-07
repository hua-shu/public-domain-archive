"""Align two editions page by page to find repeated pages (Fry/Caslon dedup, 2026-12-07).
  python3 -I dedup_pairalign.py EARLIER LATER out.json live.json   (live.json from dedup_getbooks.py)
Row-ink profile of each 200px thumb in ia_thumbs200/ (border trimmed 8%/5%, shift +-3), monotone DP
with gain threshold 0.7. Writes [[later_id, earlier_id, score], ...]. Candidates must be checked by eye."""
import json, sys

from PIL import Image, ImageOps
T = str(__import__("pathlib").Path(__file__).parent / "ia_thumbs200") + "/"
live = json.load(open(sys.argv[4])); A, B = sys.argv[1], sys.argv[2]
def prof(i, H=120):
    im = Image.open(T + i.replace(":", "_").replace("/", "_") + ".jpg").convert("L"); w, h = im.size
    im = ImageOps.autocontrast(im.crop((int(w * .08), int(h * .05), int(w * .92), int(h * .95))))
    box = im.point(lambda p: 255 if p < 150 else 0).getbbox()
    if not box: return None
    im = im.crop(box).resize((80, H), Image.BILINEAR); px = im.load()
    r = [sum(255 - px[x, y] for x in range(80)) for y in range(H)]
    m = sum(r) / H; r = [v - m for v in r]; n = sum(v * v for v in r) ** .5 or 1
    return [v / n for v in r]
def sim(p, q):
    if p is None or q is None: return -1
    return max(sum(x * y for x, y in zip(p[max(0, s):len(p) + min(0, s)], q[max(0, -s):len(q) + min(0, -s)])) for s in range(-3, 4))
PA = [(x["id"], prof(x["id"])) for x in sorted(live[A], key=lambda x: int(x["id"].rsplit("/", 1)[1]))]
PB = [(x["id"], prof(x["id"])) for x in sorted(live[B], key=lambda x: int(x["id"].rsplit("/", 1)[1]))]
S = [[sim(pb, pa) for _, pa in PA] for _, pb in PB]
n, m = len(S), len(S[0]); G = [[v - 0.7 for v in r] for r in S]
D = [[0.0] * (m + 1) for _ in range(n + 1)]; P = [[0] * (m + 1) for _ in range(n + 1)]
for i in range(1, n + 1):
    for j in range(1, m + 1):
        c = [D[i-1][j-1] + G[i-1][j-1], D[i-1][j], D[i][j-1]]; P[i][j] = c.index(max(c)); D[i][j] = max(c)
i, j, out = n, m, []
while i and j:
    if P[i][j] == 0:
        if G[i-1][j-1] > 0: out.append([PB[i-1][0], PA[j-1][0], round(S[i-1][j-1], 3)])
        i -= 1; j -= 1
    elif P[i][j] == 1: i -= 1
    else: j -= 1
out.reverse(); json.dump(out, open(sys.argv[3], "w")); print(len(out), "of", n)
