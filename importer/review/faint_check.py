"""Second test for empty / show-through pages: count truly dark pixels (more than 90 below the median grey)
over most of the page (10-90% wide, 8-92% high). Show-through and blank pages have ~none; real print has many.
  python3 -I faint_check.py out.jpg <item>_<vol> ...   # sheet of pages with centre<5 AND dark<1, plus the rest flagged
Writes faint_picks.json (the ids on the sheet)."""
import json, sys, glob, warnings
from pathlib import Path
from PIL import Image, ImageDraw
warnings.filterwarnings("ignore")
S = Path(__file__).parent
T = Path("/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/loc_thumbs200")
if not T.exists(): T = S / "loc_thumbs200"
cen = json.load(open(S / "center_scores.json"))
gone = set()
for f in glob.glob(str(S / "deleted_*.json")): gone |= set(json.load(open(f)))
live = json.load(open(S / "loc_live_ids.json"))
def dark(i):
    im = Image.open(T / (i.replace(":", "_").replace("/", "_") + ".jpg")).convert("L"); w, h = im.size
    px = list(im.crop((int(w * .1), int(h * .08), int(w * .9), int(h * .92))).getdata()); m = sorted(px)[len(px) // 2]
    return 1000 * sum(1 for p in px if p < m - 90) / len(px)
sel = []
for n, key in enumerate(sys.argv[2:]):
    item, vol = key.rsplit("_", 1)
    for i in live[f"loc:type/{item}/{vol}"]:
        if i in gone or cen.get(i, 99) >= 5: continue
        d = dark(i)
        if d < 1: sel.append((chr(65 + n), i, d))
    print(chr(65 + n), key)
W, H, cols = 80, 104, 15
im = Image.new("RGB", (cols * W, max(1, (len(sel) + cols - 1) // cols) * (H + 11)), "white"); dr = ImageDraw.Draw(im)
for k, (L, i, d) in enumerate(sel):
    x, y = (k % cols) * W, (k // cols) * (H + 11)
    t = Image.open(T / (i.replace(":", "_").replace("/", "_") + ".jpg")); t.thumbnail((W - 3, H - 3)); im.paste(t, (x + 1, y))
    dr.text((x + 1, y + H - 1), f"{L}{i.rsplit('/', 1)[1]} {d:.1f}", fill="red")
im.save(S / sys.argv[1], quality=75); json.dump([i for _, i, _ in sel], open(S / "faint_picks.json", "w")); print(len(sel), "pages")
