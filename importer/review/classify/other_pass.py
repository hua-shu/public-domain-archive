"""Re-sort specimen pages whose only class is `other` (2026-12-09).
Early IA/LoC passes put Victorian novelty faces and wood type in `other`; later passes used `display`.
Non-Latin scripts, signs, music, figures and character tables stay `other`.
  python3 -I classify/other_pass.py queue        -> classify/other_queue.json (from Supabase, book/page order, with guesses)
  python3 -I classify/other_pass.py thumbs       -> fetch thumbs missing locally into classify/other_thumbs/
  python3 -I classify/other_pass.py sheet K ...  -> classify/other_sheets/oKKK.jpg (40 per sheet, '#n guess')
  python3 -I classify/other_pass.py accept K [n:class ...]   every guess on sheet K, with overrides
  python3 -I classify/other_pass.py apply        -> sets type_classes=[class] where the class is not `other`
Classes: the site's type classes (display, modern, slab, grotesque, oldstyle, transitional, blackletter,
script, engraved, geometric, humanist, ornament, initials, images, other)."""
import json, os, sys, urllib.request, urllib.parse, concurrent.futures as cf
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; R = D.parent; IMP = R.parent
sys.path.insert(0, str(IMP)); import import_museums as im
im.load_env(IMP.parent / ".env")
U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": K, "Authorization": f"Bearer {K}"}
QF, JF, PER = D / "other_queue.json", D / "other_judgments.json", 40
TH = D / "other_thumbs"; SH = D / "other_sheets"
CLASSES = set(im.TYPE_CLASSES) | {"images", "other"}
ABBR = {"display": "D", "other": "O"}

def get(q):
    return json.load(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers=H), timeout=120))

def queue():
    rows, last = [], ""
    while True:
        b = get("classification=eq.typography&collection=neq.lettering&type_classes=eq.%7Bother%7D"
                f"&select=id,source,book_id,page_no,description,thumb_url&id=gt.{urllib.parse.quote(last, safe='')}&order=id&limit=1000")
        rows += b
        if len(b) < 1000: break
        last = b[-1]["id"]
    rows.sort(key=lambda r: (r["book_id"] or "", r["page_no"] or 0))
    out = []
    for r in rows:
        g = (im.type_classes(r["description"] or "") or ["display"])[0]
        out.append({"id": r["id"], "src": r["source"], "thumb": r["thumb_url"], "guess": g})
    json.dump(out, open(QF, "w")); print(len(out), "pages,", (len(out) + PER - 1) // PER, "sheets")

def local(it):
    if it["src"] == "ia":
        ident, leaf = it["id"][3:].rsplit("/", 1)
        p = R / "ia_thumbs200" / f"ia_{ident}_{leaf}.jpg"
        if p.exists(): return p
    return TH / (urllib.parse.quote(it["id"], safe="") + ".jpg")

def thumbs():
    q = json.load(open(QF)); TH.mkdir(exist_ok=True)
    def one(it):
        p = local(it)
        if p.exists(): return "ok"
        try:
            p.write_bytes(urllib.request.urlopen(urllib.request.Request(it["thumb"], headers={"User-Agent": "pda-review/1.0"}), timeout=60).read()); return "got"
        except Exception as e: return str(e)[:30]
    from collections import Counter
    with cf.ThreadPoolExecutor(8) as ex: print(Counter(ex.map(one, q)))

def sheet(k):
    q = json.load(open(QF)); SH.mkdir(exist_ok=True)
    part = q[PER * (k - 1): PER * k]; W, Hh, B, C = 250, 300, 22, 8
    f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
    img = Image.new("RGB", (C * W, ((len(part) + C - 1) // C) * (Hh + B)), "white"); d = ImageDraw.Draw(img)
    for i, it in enumerate(part):
        n = PER * (k - 1) + i + 1; X, Y = (i % C) * W, (i // C) * (Hh + B)
        try: t = Image.open(local(it)).convert("RGB"); t.thumbnail((W - 6, Hh - 4)); img.paste(t, (X + 3, Y + B))
        except Exception: pass
        d.rectangle([X + 1, Y + 1, X + W - 2, Y + B - 2], fill="#222")
        d.text((X + 4, Y + 3), f"#{n} {it['guess']}", fill="white", font=f)
    img.save(SH / f"o{k:03d}.jpg", quality=80); print(SH / f"o{k:03d}.jpg")

def accept(k, overrides):
    q = json.load(open(QF)); j = json.load(open(JF)) if JF.exists() else {}
    ov = {}
    for o in overrides:
        n, c = o.split(":")
        assert c in CLASSES, c
        for m in (range(int(n.split("-")[0]), int(n.split("-")[1]) + 1) if "-" in n else [int(n)]): ov[m] = c
    for i, it in enumerate(q[PER * (k - 1): PER * k]):
        n = PER * (k - 1) + i + 1; j[it["id"]] = ov.get(n, it["guess"])
    json.dump(j, open(JF, "w"), indent=0); print("sheet", k, "recorded;", len(j), "judged")

def apply():
    j = json.load(open(JF)); done_f = D / "other_applied.json"
    done = set(json.load(open(done_f))) if done_f.exists() else set()
    todo = [(i, c) for i, c in j.items() if c != "other" and i not in done]
    def patch(ic):
        i, c = ic
        req = urllib.request.Request(f"{U}/rest/v1/items?id=eq.{urllib.parse.quote(i, safe='')}", method="PATCH",
              data=json.dumps({"type_classes": [c]}).encode(), headers=H | {"Content-Type": "application/json", "Prefer": "return=minimal"})
        try: return i, urllib.request.urlopen(req, timeout=60).status
        except Exception as e: return i, str(e)[:40]
    with cf.ThreadPoolExecutor(6) as ex:
        for i, s in ex.map(patch, todo):
            if s == 204: done.add(i)
            else: print("fail", i, s)
    json.dump(sorted(done), open(done_f, "w")); print("applied", len(done))

if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "queue": queue()
    elif cmd == "thumbs": thumbs()
    elif cmd == "sheet": [sheet(int(x)) for x in a]
    elif cmd == "accept": accept(int(a[0]), a[1:])
    elif cmd == "apply": apply()
