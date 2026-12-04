"""Fetch a 200px thumb of every live IA page and score it, for the IA cleaning pass.
Edge pages (first and last 5 of each book) go first so edge sheets can be made early.
Scores: ia_scores.json {id: [whole-page ink (import metric), centre score (center_blanks metric)]}.
Thumbs: ia_thumbs200/<id with : and / as _>.jpg. Live ids per book: ia_live_ids.json.
3 workers, short pause; re-running skips what is done.   python3 -I ia_thumbs.py"""
import json, time, io, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

S = Path(__file__).parent; ROOT = S.parent.parent
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
H = {"apikey": K, "Authorization": "Bearer " + K}
TH = S / "ia_thumbs200"; TH.mkdir(exist_ok=True)
OUT = S / "ia_scores.json"; scores = json.loads(OUT.read_text()) if OUT.exists() else {}
lock = threading.Lock()

books = sorted({b for b, src, _ in json.load(open(S / "other_books.json")) if src == "ia"})
live = {}
for b in books:
    rows, off = [], 0
    while True:  # the API returns at most 1000 rows per request
        q = f"book_id=eq.{urllib.parse.quote(b)}&select=id,thumb_url&order=id&limit=1000&offset={off}"
        got = json.loads(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers=H), timeout=120).read())
        rows += got; off += 1000
        if len(got) < 1000: break
    live[b] = sorted(rows, key=lambda r: int(r["id"].rsplit("/", 1)[1]))
json.dump({b: [r["id"] for r in v] for b, v in live.items()}, open(S / "ia_live_ids.json", "w"))
edge = [r for v in live.values() for r in (v if len(v) <= 10 else v[:5] + v[-5:])]
rest = [r for v in live.values() if len(v) > 10 for r in v[5:-5]]
todo = [r for r in edge + rest if r["id"] not in scores]
print("books", len(books), "pages", sum(map(len, live.values())), "to fetch", len(todo), flush=True)

def ink(im):
    w, h = im.size; c = im.crop((int(w * .1), int(h * .08), int(w * .9), int(h * .92)))
    hist = c.histogram(); total = sum(hist); acc, paper = 0, 255
    for v, n in enumerate(hist):
        acc += n
        if acc >= total / 2: paper = v; break
    return (sum(hist[:max(paper - 55, 0)]) + sum(hist[min(paper + 55, 256):])) / total * 1000

def centre(im):
    w, h = im.size; px = list(im.crop((int(w * .3), int(h * .2), int(w * .7), int(h * .8))).getdata())
    m = sorted(px)[len(px) // 2]; return 1000 * sum(1 for p in px if p < m - 40) / len(px)

def work(r):
    url = r["thumb_url"].replace("/full/!400,400/", "/full/!200,200/")
    for a in range(5):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pda-review/1.0"}), timeout=90).read()
            im = Image.open(io.BytesIO(data)); im.save(TH / (r["id"].replace(":", "_").replace("/", "_") + ".jpg"), quality=80)
            g = im.convert("L")
            with lock: scores[r["id"]] = [round(ink(g), 3), round(centre(g), 2)]
            break
        except Exception as e:
            time.sleep(15 * (a + 1) if "429" in str(e) else 4)
    time.sleep(0.3)

done = 0
with ThreadPoolExecutor(3) as pool:
    for _ in pool.map(work, todo):
        done += 1
        if done % 200 == 0:
            with lock: OUT.write_text(json.dumps(scores))
            print(done, "fetched", flush=True)
OUT.write_text(json.dumps(scores)); print("done", len(scores), flush=True)
