"""Ink-score every live Library of Congress type page, one request at a time,
writing into the importer's cache (.cache/ia/loc_<item>_<vol>_ink2.json, keyed
by 0-based leaf = sp - 1). Prints blank candidates (score < 0.05) at the end."""
import json, re, sys, time, urllib.request, urllib.error
from io import BytesIO
from pathlib import Path
from PIL import Image

S = Path(__file__).parent
CACHE = Path("/Users/huashu/Documents/Personal/portfolio/public-domain-archive/importer/.cache/ia")
UA = "pd-archive-importer/1.0"
books = json.load(open(S / "loc_live_ids.json"))
rows = {}
for l in open(S / "dry_loc.jsonl"):
    r = json.loads(l); rows[r["id"]] = r["thumb_url"]

THUMBS = S / "loc_thumbs200"; THUMBS.mkdir(exist_ok=True)

def score(service, save=None):
    for i in range(8):
        try:
            req = urllib.request.Request(f"{service}/full/!200,200/0/default.jpg", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
            if save: save.write_bytes(raw)
            im = Image.open(BytesIO(raw)).convert("L")
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("429, waiting", 120 * (i + 1), flush=True); time.sleep(120 * (i + 1)); continue
            if e.code >= 500: time.sleep(10); continue
            return None
        except Exception:
            time.sleep(10)
    else:
        return None
    w, h = im.size
    im = im.crop((int(w * .1), int(h * .08), int(w * .9), int(h * .92)))
    hist = im.histogram(); total = sum(hist); half, acc, paper = total / 2, 0, 255
    for v, c in enumerate(hist):
        acc += c
        if acc >= half: paper = v; break
    return (sum(hist[: max(paper - 55, 0)]) + sum(hist[min(paper + 55, 256):])) / total * 1000

done = 0
blanks = []
for book, ids in books.items():
    _, item, vol = book.split("/")
    f = CACHE / f"loc_{item}_{vol}_ink2.json"
    scores = json.loads(f.read_text()) if f.exists() else {}
    for id_ in ids:
        leaf = str(int(id_.rsplit("/", 1)[1]) - 1)
        if leaf not in scores:
            thumb = rows.get(id_)
            if not thumb: continue
            s = score(thumb.split("/full/")[0], THUMBS / (id_.replace(":", "_").replace("/", "_") + ".jpg"))
            if s is not None:
                scores[leaf] = s
                if len(scores) % 25 == 0: f.write_text(json.dumps(scores))
            time.sleep(0.4)
        if leaf in scores and scores[leaf] < 0.05: blanks.append(id_)
        done += 1
    f.write_text(json.dumps(scores))
    print(f"book {book} scored, total {done}, blanks so far {len(blanks)}", flush=True)
json.dump(blanks, open(S / "loc_blank_ids.json", "w"))
print("done", done, "blank", len(blanks), flush=True)
