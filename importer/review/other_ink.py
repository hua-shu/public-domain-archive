"""Ink-score the pages the import never scored: every Wikimedia Commons page, and IA pages
whose OCR is noise but have no score in .cache/ia/<id>_ink2.json (mostly covers).
Same metric as import_museums._ink, on the stored thumb_url shrunk to 200px.
One request at a time with a pause; re-running skips pages already scored.
Writes other_ink_scores.json {id: score} and 200px thumbs to other_thumbs200/.
  python3 -I other_ink.py"""
import json, time, io, sys, importlib.util, urllib.request, urllib.parse
from pathlib import Path
from PIL import Image

S = Path(__file__).parent; ROOT = S.parent.parent; C = ROOT / "importer" / ".cache" / "ia"
spec = importlib.util.spec_from_file_location("im", ROOT / "importer" / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')
H = {"apikey": K, "Authorization": "Bearer " + K}
OUT = S / "other_ink_scores.json"; TH = S / "other_thumbs200"; TH.mkdir(exist_ok=True)
scores = json.loads(OUT.read_text()) if OUT.exists() else {}

def rows(book):
    q = f"book_id=eq.{urllib.parse.quote(book)}&select=id,thumb_url&limit=3000"
    return json.loads(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers=H), timeout=120).read())

def score(img):
    w, h = img.size; img = img.crop((int(w * .1), int(h * .08), int(w * .9), int(h * .92)))
    hist = img.histogram(); total = sum(hist); acc, paper = 0, 255
    for v, c in enumerate(hist):
        acc += c
        if acc >= total / 2: paper = v; break
    return (sum(hist[:max(paper - 55, 0)]) + sum(hist[min(paper + 55, 256):])) / total * 1000

books = json.load(open(sys.argv[1]))  # [[book_id, source, n], ...]
todo = []
for b, src, _ in books:
    if src == "commons":
        todo += rows(b)
    elif src == "ia":
        ident = b.split(":", 1)[1]; f = C / f"{ident}_ink2.json"
        sc = {int(k) for k in json.loads(f.read_text())} if f.exists() else set()
        text = im.ia_page_text(C / f"{ident}_djvu.xml")
        todo += [r for r in rows(b) if (l := int(r["id"].rsplit("/", 1)[1])) not in sc and im._ocr_is_noise(text.get(l, ""))]
todo = [r for r in todo if r["id"] not in scores]
print("to score", len(todo), flush=True)
for k, r in enumerate(todo):
    data = None
    for a in range(5):
        try:
            data = urllib.request.urlopen(urllib.request.Request(r["thumb_url"], headers={"User-Agent": "pda-review/1.0"}), timeout=60).read(); break
        except Exception as e:
            time.sleep(10 * (a + 1) if "429" in str(e) else 3)
    if data:
        img = Image.open(io.BytesIO(data)).convert("L"); img.thumbnail((200, 200))
        scores[r["id"]] = round(score(img), 3)
        img.save(TH / (r["id"].replace("/", "_").replace(":", "_")[:150] + ".jpg"), quality=80)
    if k % 25 == 0:
        OUT.write_text(json.dumps(scores)); print(k, "scored", flush=True)
    time.sleep(0.4)
OUT.write_text(json.dumps(scores))
print("done", len(scores), "low", sum(v < 0.05 for v in scores.values()), flush=True)
