"""Find empty / show-through pages by the ink in the page CENTRE (middle 40% x 60% of the 200px image).
The whole-page ink score fails on books photographed open: the dark book edges push empty pages over 0.05.
  python3 -I center_blanks.py                 # counts of centre-score < 5 pages per book
  python3 -I center_blanks.py out.jpg <item>_<vol> ...   # sheet of those pages, lowest first
Scores are cached in center_scores.json."""
import json, sys, glob, warnings
from pathlib import Path
from PIL import Image, ImageDraw
warnings.filterwarnings("ignore")
S = Path(__file__).parent
T = Path("/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/loc_thumbs200")
if not T.exists(): T = S / "loc_thumbs200"
C = S / "center_scores.json"; cache = json.load(open(C)) if C.exists() else {}
gone = set()
for f in glob.glob(str(S / "deleted_*.json")): gone |= set(json.load(open(f)))
live = json.load(open(S / "loc_live_ids.json"))
def score(i):
    if i in cache: return cache[i]
    f = T / (i.replace(":", "_").replace("/", "_") + ".jpg")
    if not f.exists(): return None
    im = Image.open(f).convert("L"); w, h = im.size
    px = list(im.crop((int(w * .3), int(h * .2), int(w * .7), int(h * .8))).getdata()); m = sorted(px)[len(px) // 2]
    cache[i] = 1000 * sum(1 for p in px if p < m - 40) / len(px); return cache[i]
books = sys.argv[2:] if len(sys.argv) > 2 else [b.split("/", 1)[1].replace("/", "_") for b in live]
sel = []
for key in books:
    item, vol = key.rsplit("_", 1)
    ids = [i for i in live.get(f"loc:type/{item}/{vol}", []) if i not in gone]
    sc = {i: score(i) for i in ids}
    if any(v is None for v in sc.values()): continue
    low = sorted([i for i in ids if sc[i] < 5], key=lambda i: sc[i])
    if len(sys.argv) <= 2: print(key, len(ids), "live,", len(low), "centre-empty") if low else None
    sel += [(i, sc[i]) for i in low]
json.dump(cache, open(C, "w"))
if len(sys.argv) > 2:
    W, H, cols = 80, 104, 15
    im = Image.new("RGB", (cols * W, max(1, (len(sel) + cols - 1) // cols) * (H + 11)), "white"); d = ImageDraw.Draw(im)
    for k, (i, v) in enumerate(sel):
        x, y = (k % cols) * W, (k // cols) * (H + 11)
        t = Image.open(T / (i.replace(":", "_").replace("/", "_") + ".jpg")); t.thumbnail((W - 3, H - 3)); im.paste(t, (x + 1, y))
        d.text((x + 1, y + H - 1), i.split("/")[1][-4:] + ":" + i.rsplit("/", 1)[1] + " " + str(round(v, 1)), fill="red")
    im.save(S / sys.argv[1], quality=75); print(len(sel), "pages")
