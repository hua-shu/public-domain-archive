"""Sample pages of every Library of Congress book live in the DB, fetch small
thumbnails slowly (one at a time), and build one labelled contact sheet per book."""
import io, json, re, sys, time, urllib.request, urllib.error
from pathlib import Path
from PIL import Image, ImageDraw

S = Path(__file__).parent
OUT = S / "loc_sheets"; OUT.mkdir(exist_ok=True)
CACHE = S / "loc_thumbs"; CACHE.mkdir(exist_ok=True)
cfg = (Path("/Users/huashu/Documents/Personal/portfolio/public-domain-archive/web/config.js")).read_text()
URL = re.search(r'SUPABASE_URL\s*:\s*"([^"]+)"', cfg).group(1)
KEY = re.search(r'SUPABASE_ANON_KEY\s*:\s*"([^"]+)"', cfg).group(1)
PER_BOOK = int(sys.argv[1]) if len(sys.argv) > 1 else 24
UA = "pd-archive-review/1.0"

def get(url, headers=None, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("429, waiting", 60 * (i + 1), flush=True); time.sleep(60 * (i + 1)); continue
            if e.code >= 500 and i < tries - 1: time.sleep(5); continue
            raise
    raise RuntimeError("gave up " + url)

from urllib.parse import quote
rows, last = [], "loc:type/"
while True:
    q = (f"{URL}/rest/v1/items?select=id,title,thumb_url,page_no"
         f"&id=gt.{quote(last, safe='')}&id=lt.{quote('loc:type0', safe='')}&order=id&limit=1000")
    page = json.loads(get(q, {"apikey": KEY, "Authorization": f"Bearer {KEY}"}))
    rows += page
    if len(page) < 1000: break
    last = page[-1]["id"]
print("live loc rows", len(rows), flush=True)

books = {}
for r in rows: books.setdefault(r["id"].rsplit("/", 1)[0], []).append(r)
for b in books.values(): b.sort(key=lambda r: (r["page_no"] or 0, r["id"]))

TW, TH = 180, 220
for bi, (book, items) in enumerate(sorted(books.items())):
    n = len(items)
    pick = items if n <= PER_BOOK else [items[round(i * (n - 1) / (PER_BOOK - 1))] for i in range(PER_BOOK)]
    cols = 6; rws = (len(pick) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * TW, rws * (TH + 16) + 24), "white")
    d = ImageDraw.Draw(sheet)
    d.text((4, 4), f"{book}  ({n} pages)  {items[0]['title'][:80]}", fill="black")
    for k, r in enumerate(pick):
        f = CACHE / (re.sub(r"[^\w]", "_", r["id"]) + ".jpg")
        if not f.exists():
            url = r["thumb_url"].replace("!400,400", "!180,200")
            try:
                f.write_bytes(get(url)); time.sleep(1.0)
            except Exception as e:
                print("fail", r["id"], e, flush=True); continue
        try:
            im = Image.open(f).convert("RGB"); im.thumbnail((TW - 6, TH - 6))
        except Exception:
            continue
        x, y = (k % cols) * TW, 24 + (k // cols) * (TH + 16)
        sheet.paste(im, (x + 3, y))
        d.text((x + 3, y + TH - 2), r["id"].rsplit("/", 1)[1], fill="red")
    sheet.save(OUT / f"{bi:02d}_{book.replace('/', '_').replace(':', '_')}.jpg", quality=80)
    print("sheet", bi, book, n, flush=True)
json.dump({k: [r["id"] for r in v] for k, v in books.items()}, open(S / "loc_live_ids.json", "w"))
print("done", flush=True)
