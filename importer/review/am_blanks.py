"""Blank / show-through candidates in the American books: centre score < 5 and edge energy < 18
(mean of PIL FIND_EDGES on the margin-cropped 200px thumb), minus pages already picked.
Edge energy is cached in ia_edge_scores.json.   python3 -I am_blanks.py  -> am_blank_cands.json"""
import json
from pathlib import Path
from PIL import Image, ImageFilter, ImageStat
S = Path(__file__).parent; TH = S / "ia_thumbs200"
rows = [json.loads(l) for l in open(S / "dry_ia_american.jsonl")]
sc = json.load(open(S / "ia_scores.json"))
EF = S / "ia_edge_scores.json"; edge = json.loads(EF.read_text()) if EF.exists() else {}
picked = {i for v in json.load(open(S / "am_picks.json")).values() for x in v.values() for i in x}
for r in rows:
    i = r["id"]
    if i in edge: continue
    im = Image.open(TH / (i.replace(":", "_").replace("/", "_") + ".jpg")).convert("L"); w, h = im.size
    edge[i] = round(ImageStat.Stat(im.crop((int(w*.1), int(h*.08), int(w*.9), int(h*.92))).filter(ImageFilter.FIND_EDGES)).mean[0], 2)
EF.write_text(json.dumps(edge))
c = [r["id"] for r in sorted(rows, key=lambda r: (r["book_id"], r["page_no"]))
     if r["id"] not in picked and sc[r["id"]][1] < 5 and edge[r["id"]] < 18]
json.dump(c, open(S / "am_blank_cands.json", "w")); print("candidates", len(c))
