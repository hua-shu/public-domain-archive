"""Second, closer check of the `other` pass (2026-12-09).
Every page judged by other_pass.py is shown again at 400px with its OCR'd title, 15 per sheet,
pages that moved first (grouped by class), then the pages kept as `other`.
  python3 -I classify/other_verify.py build         -> classify/verify_list.json (titles from Supabase)
  python3 -I classify/other_verify.py thumbs        -> 400px thumbs into classify/verify_thumbs/
  python3 -I classify/other_verify.py sheet K ...   -> classify/verify_sheets/vKKK.jpg
  python3 -I classify/other_verify.py set K [n:cls[+cls] ...]  confirm sheet K, with corrections
  python3 -I classify/other_verify.py apply         -> PATCH pages whose verified classes differ from the DB"""
import json, os, sys, time, urllib.request, urllib.parse, concurrent.futures as cf
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; R = D.parent; IMP = R.parent
sys.path.insert(0, str(IMP)); import import_museums as im
im.load_env(IMP.parent / ".env")
U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
H = {"apikey": K, "Authorization": f"Bearer {K}"}
LF, VF, PER = D / "verify_list.json", D / "verify_judgments.json", 15
TH, SH = D / "verify_thumbs", D / "verify_sheets"
CLASSES = set(im.TYPE_CLASSES) | {"images", "other"}
ORDER = ["display", "grotesque", "slab", "modern", "oldstyle", "transitional", "script", "blackletter",
         "engraved", "geometric", "humanist", "ornament", "initials", "images", "other"]

def get(q):
    return json.load(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers=H), timeout=120))

def build():
    q = json.load(open(D / "other_queue.json")); j = json.load(open(D / "other_judgments.json"))
    items = [dict(it, cls=[j.get(it["id"], it["guess"])], new=it["id"] not in j) for it in q]
    meta = {}
    for s in range(0, len(items), 80):
        ids = ",".join('"' + it["id"].replace('"', '') + '"' for it in items[s:s + 80])
        for r in get("select=id,title,type_classes&id=in.(" + urllib.parse.quote(ids, safe=',"') + ")"):
            meta[r["id"]] = r
    for it in items:
        m = meta.get(it["id"], {}); it["title"] = (m.get("title") or "").split(" — ")[0]; it["db"] = m.get("type_classes")
    items.sort(key=lambda it: (it["new"], ORDER.index(it["cls"][0])))  # stable: book/page order within a class
    json.dump(items, open(LF, "w")); print(len(items), "pages,", (len(items) + PER - 1) // PER, "sheets")
    from collections import Counter; print(Counter(it["cls"][0] for it in items))

def local(it):
    name = urllib.parse.quote(it["id"], safe="") + ".jpg"
    alt = D / "other_thumbs" / name  # same !400 URL, fetched by other_pass.py
    return alt if alt.exists() else TH / name

def thumbs(src=None):
    items = [it for it in json.load(open(LF)) if not src or it["src"] == src]; TH.mkdir(exist_ok=True)
    def one(it):
        p = local(it)
        if p.exists(): return "ok"
        for t in range(4):
            try:
                p.write_bytes(urllib.request.urlopen(urllib.request.Request(it["thumb"], headers={"User-Agent": "pda-review/1.0"}), timeout=60).read()); return "got"
            except Exception as e:
                if "429" in str(e) or "503" in str(e): time.sleep(20 * (t + 1)); continue
                return str(e)[:30]
        return "429"
    from collections import Counter
    with cf.ThreadPoolExecutor(2 if src == "loc" else 6) as ex: print(Counter(ex.map(one, items)))

def sheet(k):
    items = json.load(open(LF)); SH.mkdir(exist_ok=True)
    part = items[PER * (k - 1): PER * k]; W, Hh, B, C = 400, 520, 44, 5
    f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 17)
    img = Image.new("RGB", (C * W, ((len(part) + C - 1) // C) * (Hh + B)), "white"); d = ImageDraw.Draw(img)
    for i, it in enumerate(part):
        n = PER * (k - 1) + i + 1; X, Y = (i % C) * W, (i // C) * (Hh + B)
        try: t = Image.open(local(it)).convert("RGB"); t.thumbnail((W - 6, Hh - 4)); img.paste(t, (X + 3, Y + B))
        except Exception: d.text((X + 20, Y + B + 40), "no image", fill="red", font=f)
        d.rectangle([X + 1, Y + 1, X + W - 2, Y + B - 2], fill="#222")
        d.text((X + 4, Y + 2), f"#{n} {'+'.join(it['cls'])}{' (unjudged)' if it['new'] else ''}", fill="#ffd34d", font=f)
        d.text((X + 4, Y + 22), it["title"][:42], fill="white", font=f)
    img.save(SH / f"v{k:03d}.jpg", quality=82); print(SH / f"v{k:03d}.jpg")

def set_(k, overrides):
    items = json.load(open(LF)); v = json.load(open(VF)) if VF.exists() else {}
    ov = {}
    for o in overrides:
        n, c = o.split(":"); cs = c.split("+")
        assert all(x in CLASSES for x in cs), c
        for m in (range(int(n.split("-")[0]), int(n.split("-")[1]) + 1) if "-" in n else [int(n)]):
            if k > 1 and 1 <= m <= PER: m += PER * (k - 1)  # sheet position 1-15 -> global page number
            assert PER * (k - 1) < m <= PER * k, f"page {m} is not on sheet {k}"
            ov[m] = cs
    ch = 0
    for i, it in enumerate(items[PER * (k - 1): PER * k]):
        n = PER * (k - 1) + i + 1; v[it["id"]] = ov.get(n, it["cls"]); ch += v[it["id"]] != it["cls"]
    json.dump(v, open(VF, "w"), indent=0); print("sheet", k, "verified;", ch, "changed;", len(v), "total")

def apply():
    items = {it["id"]: it for it in json.load(open(LF))}; v = json.load(open(VF))
    todo = [(i, c) for i, c in v.items() if c != (items[i]["db"] or [])]
    print(len(todo), "to write")
    def patch(ic):
        i, c = ic
        req = urllib.request.Request(f"{U}/rest/v1/items?id=eq.{urllib.parse.quote(i, safe='')}", method="PATCH",
              data=json.dumps({"type_classes": c}).encode(), headers=H | {"Content-Type": "application/json", "Prefer": "return=minimal"})
        for t in range(3):
            try: return i, urllib.request.urlopen(req, timeout=60).status
            except Exception as e: err = str(e)[:40]; time.sleep(3)
        return i, err
    ok = 0
    with cf.ThreadPoolExecutor(6) as ex:
        for i, s in ex.map(patch, todo):
            if s == 204: ok += 1; items[i]["db"] = v[i]
            else: print("fail", i, s)
    json.dump(list(items.values()), open(LF, "w")); print("written", ok)

if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "build": build()
    elif cmd == "thumbs": thumbs(a[0] if a else None)
    elif cmd == "sheet": [sheet(int(x)) for x in a]
    elif cmd == "set": set_(int(a[0]), a[1:])
    elif cmd == "apply": apply()
