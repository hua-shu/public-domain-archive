"""Contact sheet of local 200px IA thumbs for the American books, label above each page.
  python3 -I am_sheet.py out.jpg COLS id [id ...]     (label: book code + page no)
  python3 -I am_sheet.py --edges out.jpg BOOK [BOOK ...]  (first and last 5 pages, one row per book)
Book codes: A01..A21 in american_books.txt order."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
S = Path(__file__).parent; TH = S / "ia_thumbs200"
BOOKS = open(S / "american_books.txt").read().strip().split(",")
CODE = {b: f"A{i+1:02d}" for i, b in enumerate(BOOKS)}
rows = {json.loads(l)["id"]: json.loads(l) for l in open(S / "dry_ia_american.jsonl")}
try: F = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
except Exception: F = ImageFont.load_default()
def label(i): r = rows[i]; return f"{CODE[r['book_id'][3:]]} p{r['page_no']}"
def sheet(out, cols, cells):  # cells: list of id or None
    W, H, LB = 200, 200, 20
    n = len(cells); rws = (n + cols - 1) // cols
    im = Image.new("RGB", (cols * (W + 6), rws * (H + LB + 6)), "white"); d = ImageDraw.Draw(im)
    for k, i in enumerate(cells):
        if not i: continue
        x, y = (k % cols) * (W + 6), (k // cols) * (H + LB + 6)
        d.rectangle([x, y, x + W, y + LB], fill="#222"); d.text((x + 4, y + 2), label(i), fill="yellow", font=F)
        f = TH / (i.replace(":", "_").replace("/", "_") + ".jpg")
        if f.exists():
            t = Image.open(f); t.thumbnail((W, H)); im.paste(t, (x + (W - t.width) // 2, y + LB))
    im.save(out, quality=82); print(out, n)
if sys.argv[1] == "--edges":
    out, books = sys.argv[2], sys.argv[3:]; cells = []
    for b in books:
        ids = sorted((i for i, r in rows.items() if r["book_id"] == "ia:" + b), key=lambda i: rows[i]["page_no"])
        e = ids[:5] + ids[-5:] if len(ids) > 10 else ids + [None] * (10 - len(ids))
        cells += e
    sheet(out, 10, cells)
else:
    sheet(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
