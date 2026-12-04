"""List (and with --delete, remove) blank LoC pages: ink score < 0.05 AND OCR text is noise.
Ink alone is not enough: small dense text blurs to score 0 at 200px (checked on book 01026424,
pp. 105 and 121). Books without OCR text are skipped: check those by eye.
Only books whose every live page has a score are processed.
  python3 -I loc_blanks.py            # dry run, prints counts per book
  python3 -I loc_blanks.py --delete   # deletes, writes deleted_blank_<item>.json"""
import json, sys, urllib.request, urllib.parse
from pathlib import Path

S = Path(__file__).parent
ROOT = S.parent.parent
CACHE = ROOT / "importer" / ".cache" / "ia"
books = json.load(open(S / "loc_live_ids.json"))
HELD = set(json.load(open(S / "held_blank.json"))) if (S / "held_blank.json").exists() else set()  # looked printed: check at full size
env = dict(l.strip().split("=", 1) for l in open(ROOT / ".env") if "=" in l and not l.startswith("#"))
U, K = env["SUPABASE_URL"].strip('"'), env["SUPABASE_SERVICE_ROLE_KEY"].strip('"')

def noise(text):
    w = text.split(); lw = [x for x in w if len(x) >= 4]
    return len(lw) < 3 or len(lw) < 0.25 * len(w)

def delete(ids):
    n = 0
    for i in range(0, len(ids), 50):
        q = "in.(" + ",".join('"%s"' % x for x in ids[i:i + 50]) + ")"
        req = urllib.request.Request(f"{U}/rest/v1/items?id={urllib.parse.quote(q)}", method="DELETE",
              headers={"apikey": K, "Authorization": "Bearer " + K, "Prefer": "return=representation"})
        with urllib.request.urlopen(req, timeout=60) as r: n += len(json.loads(r.read()))
    return n

for book, ids in books.items():
    _, item, vol = book.split("/")
    done_file = S / f"deleted_blank_{item}{'' if vol == '1' else '_' + vol}.json"
    tf, sf = S / "loc_text" / f"{item}_{vol}.json", CACHE / f"loc_{item}_{vol}_ink2.json"
    if done_file.exists() or not sf.exists(): continue
    sc = json.loads(sf.read_text())
    if not tf.exists(): print(book, "no OCR: check by eye"); continue
    if any(str(int(i.rsplit("/", 1)[1]) - 1) not in sc for i in ids): print(book, "not fully scored yet"); continue
    tx = json.loads(tf.read_text())
    dele = [i for i in ids if sc[str(int(i.rsplit("/", 1)[1]) - 1)] < 0.05 and noise(tx.get(i.rsplit("/", 1)[1], "")) and i not in HELD]
    print(book, len(ids), "pages,", len(dele), "blank")
    if "--delete" in sys.argv and dele:
        json.dump(dele, open(done_file, "w")); print("  deleted", delete(dele))
