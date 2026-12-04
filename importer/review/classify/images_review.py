"""Review removed IA pages for the `images` class (pictorial pages kept behind the Images filter).
Candidates: IA ids in deleted_classify_remove.json and deleted_sections_ia_{1,2}.json, ordered by book and leaf.
  python3 -I classify/images_review.py list            -> classify/images_cands.json
  python3 -I classify/images_review.py sheet K [K ...] -> classify/images_sheets/iKKK.jpg (48 per sheet)
  python3 -I classify/images_review.py pick K [n ...]  -> records sheet K as reviewed; listed n go in images_picks.json
Labels show '#n  words' (OCR word count) so prose and price lists stand out."""
import json, sys, importlib.util
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; S = D.parent; IMP = S.parent
CF, PF, PER, C = D / "images_cands.json", D / "images_picks.json", 48, 8

if sys.argv[1] == "list":
    ids = {i for f in ["deleted_classify_remove.json", "deleted_sections_ia_1.json", "deleted_sections_ia_2.json"]
           for i in json.load(open(S / f)) if i.startswith("ia:")}
    ids = sorted(ids, key=lambda i: (i.rsplit("/", 1)[0], int(i.rsplit("/", 1)[1])))
    json.dump(ids, open(CF, "w")); print(len(ids), "candidates,", -(-len(ids) // PER), "sheets"); sys.exit()

cands = json.load(open(CF))
picks = json.loads(PF.read_text()) if PF.exists() else {"sheets": {}, "ids": []}
if sys.argv[1] == "sheet":
    spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im); cache = {}
    def words(pid):
        ident, l = pid[3:].rsplit("/", 1)
        if ident not in cache:
            f = IMP / ".cache" / "ia" / f"{ident}_djvu.xml"; cache[ident] = im.ia_page_text(f) if f.exists() else {}
        return len(cache[ident].get(int(l), "").split())
    (D / "images_sheets").mkdir(exist_ok=True)
    f1 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
    W, H, BAR = 180, 230, 20
    for K in map(int, sys.argv[2:]):
        part = range(PER * (K - 1) + 1, min(PER * K, len(cands)) + 1)
        img = Image.new("RGB", (C * W, 6 * (H + BAR)), "white"); d = ImageDraw.Draw(img)
        for k, n in enumerate(part):
            x, y = (k % C) * W, (k // C) * (H + BAR); pid = cands[n - 1]
            t = Image.open(S / "ia_thumbs200" / (pid.replace(":", "_").replace("/", "_") + ".jpg")).convert("RGB")
            r = min((W - 6) / t.width, (H - 4) / t.height); t = t.resize((int(t.width * r), int(t.height * r)))
            img.paste(t, (x + 3, y + BAR))
            d.rectangle([x + 1, y + 1, x + W - 2, y + BAR - 2], fill="#222")
            d.text((x + 4, y + 2), f"#{n}  {words(pid)}w  {pid[3:13]}", fill="white", font=f1)
        img.save(D / "images_sheets" / f"i{K:03d}.jpg", quality=80); print("sheet", K, "items", part.start, "-", part.stop - 1)
elif sys.argv[1] == "pick":
    K = int(sys.argv[2]); part = range(PER * (K - 1) + 1, min(PER * K, len(cands)) + 1)
    ns = [int(a) for a in sys.argv[3:]]
    assert all(n in part for n in ns), f"numbers outside sheet {K}: {[n for n in ns if n not in part]}"
    picks["sheets"][str(K)] = [cands[n - 1] for n in ns]
    picks["ids"] = sorted({i for v in picks["sheets"].values() for i in v})
    PF.write_text(json.dumps(picks)); print(f"sheet {K}: {len(ns)} picked; total {len(picks['ids'])} from {len(picks['sheets'])} sheets")
