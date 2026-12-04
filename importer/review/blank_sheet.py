"""Contact sheet of the pages loc_blanks.py would delete, for checking by eye.
  python3 -I blank_sheet.py out.jpg <item>_<vol> [<item>_<vol> ...]
Labels: <book letter><sp>; the legend is printed to stdout."""
import json, sys, string
from pathlib import Path
from PIL import Image, ImageDraw

S = Path(__file__).parent
T = Path("/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/loc_thumbs200")
if not T.exists(): T = S / "loc_thumbs200"
allids = json.load(open(S / "loc_live_ids.json"))

def noise(t):
    w = t.split(); lw = [x for x in w if len(x) >= 4]
    return len(lw) < 3 or len(lw) < 0.25 * len(w)

sel = []
for n, key in enumerate(sys.argv[2:]):
    item, vol = key.rsplit("_", 1)
    sc = json.load(open(S.parent / ".cache" / "ia" / f"loc_{item}_{vol}_ink2.json"))
    tx = json.load(open(S / "loc_text" / f"{item}_{vol}.json"))
    letter = string.ascii_uppercase[n]
    picks = [i for i in allids[f"loc:type/{item}/{vol}"]
             if sc[str(int(i.rsplit("/", 1)[1]) - 1)] < 0.05 and noise(tx.get(i.rsplit("/", 1)[1], ""))]
    print(letter, key, len(picks))
    sel += [(letter, i) for i in picks]
W, H, cols = 60, 78, 20
im = Image.new("RGB", (cols * W, ((len(sel) + cols - 1) // cols) * (H + 11)), "white"); d = ImageDraw.Draw(im)
for k, (letter, i) in enumerate(sel):
    f = T / (i.replace(":", "_").replace("/", "_") + ".jpg")
    x, y = (k % cols) * W, (k // cols) * (H + 11)
    if f.exists():
        t = Image.open(f); t.thumbnail((W - 3, H - 3)); im.paste(t, (x + 1, y))
    d.text((x + 1, y + H - 1), letter + i.rsplit("/", 1)[1], fill="red")
im.save(S / sys.argv[1], quality=70)
print("pages", len(sel))
