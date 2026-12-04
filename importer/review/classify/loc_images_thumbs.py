"""Fetch 200px thumbs of removed LoC pages (images-class candidates) one at a time, slowly.
Candidates: LoC ids in deleted_classify_remove, deleted_cuts_1, deleted_trial_remove, deleted_held_1
that have a row in dry_loc.jsonl. Writes classify/loc_images_cands.json and loc_thumbs200/<id>.jpg.
Re-running skips what is done.   python3 -I classify/loc_images_thumbs.py"""
import json, time, urllib.request, urllib.error
from pathlib import Path
D = Path(__file__).parent; S = D.parent; TH = S / "loc_thumbs200"; TH.mkdir(exist_ok=True)
cand = set()
for f in ["deleted_classify_remove.json", "deleted_cuts_1.json", "deleted_trial_remove.json", "deleted_held_1.json"]:
    cand |= {i for i in json.load(open(S / f)) if i.startswith("loc:")}
dry = {}
for l in open(S / "dry_loc.jsonl"):
    r = json.loads(l)
    if r["id"] in cand: dry[r["id"]] = r
key = lambda i: (i.rsplit("/", 2)[0], int(i.rsplit("/", 2)[1]), int(i.rsplit("/", 1)[1]))
ids = sorted(dry, key=key)
json.dump(ids, open(D / "loc_images_cands.json", "w"))
print("candidates", len(ids), "missing from dry", sorted(cand - set(dry)), flush=True)
done = 0
for i in ids:
    f = TH / (i.replace(":", "_").replace("/", "_") + ".jpg")
    if f.exists(): continue
    url = dry[i]["thumb_url"].replace("/full/!400,400/", "/full/!200,200/")
    for a in range(5):
        try:
            f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pda-review/1.0"}), timeout=60).read()); break
        except urllib.error.HTTPError as e:
            if e.code == 429: print("429, waiting", 60 * (a + 1), flush=True); time.sleep(60 * (a + 1))
            else: print("http", e.code, i, flush=True); time.sleep(5)
        except Exception as e:
            print("err", e, i, flush=True); time.sleep(5)
    done += 1
    if done % 100 == 0: print(done, "fetched", flush=True)
    time.sleep(0.7)
print("done", sum(1 for i in ids if (TH / (i.replace(":", "_").replace("/", "_") + ".jpg")).exists()), "of", len(ids), flush=True)
