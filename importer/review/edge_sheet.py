"""Sheet of the first and last N remaining pages of each book whose blanks are done, for picking covers/endpapers.
  python3 -I edge_sheet.py out.jpg [N]   (one row per book: letter, first N | last N)"""
import json, sys, glob, string
from pathlib import Path
from PIL import Image, ImageDraw

S = Path(__file__).parent
T = Path("/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/loc_thumbs200")
if not T.exists(): T = S / "loc_thumbs200"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 4
allids = json.load(open(S / "loc_live_ids.json"))
gone = set()
for f in glob.glob(str(S / "deleted_*.json")): gone |= set(json.load(open(f)))
reviewed = set(json.load(open(S / "edges_reviewed.json"))) if (S / "edges_reviewed.json").exists() else set()
books = []
for book, ids in allids.items():
    item, vol = book.split("/")[1:]
    if book in reviewed or not (S / f"deleted_blank_{item}{'' if vol == '1' else '_' + vol}.json").exists(): continue
    live = sorted([i for i in ids if i not in gone], key=lambda i: int(i.rsplit("/", 1)[1]))
    if len(live) > 2 * N: books.append((book, live[:N] + live[-N:]))
W, H = 80, 104
im = Image.new("RGB", (2 * N * W + 20, len(books) * (H + 12)), "white"); d = ImageDraw.Draw(im)
for r, (book, pages) in enumerate(books):
    letter = string.ascii_uppercase[r]; print(letter, book)
    for k, i in enumerate(pages):
        x, y = k * W + (20 if k >= N else 0), r * (H + 12)
        f = T / (i.replace(":", "_").replace("/", "_") + ".jpg")
        if f.exists():
            t = Image.open(f); t.thumbnail((W - 4, H - 4)); im.paste(t, (x + 2, y))
        d.text((x + 2, y + H - 1), letter + i.rsplit("/", 1)[1], fill="red")
im.save(S / sys.argv[1], quality=72)
