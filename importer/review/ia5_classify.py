"""Judge every page of the fifth Internet Archive batch (9 books) by eye, 30 per sheet, before they are inserted.
  python3 -I ia5_classify.py queue           -> wc_queue.json (book+page order)
  python3 -I ia5_classify.py thumbs          -> fetch 200px thumbs into ia_thumbs200/ (slow, resumable)
  python3 -I ia5_classify.py sheet K [K ...] -> scratchpad pl/cKKK.jpg   (items 30(K-1)+1 .. 30K)
  python3 -I ia5_classify.py accept K [n:kind[:class] ...]   record sheet K: OCR guesses plus overrides
  python3 -I ia5_classify.py apply           insert the kept pages with their classes (removed pages and repeats are never inserted)
kinds: display|text|ornament|images|remove. Class: blackletter oldstyle transitional modern slab grotesque
geometric humanist engraved script display ornament other. Codes F01-F09 follow FIFTH_IA_BOOKS in import_museums.py."""
import json, re, sys, ast, glob, subprocess, collections
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
S = Path(__file__).parent; SC = Path("/private/tmp/claude-501/-Users-huashu-Documents-Personal-portfolio/638988f8-eb98-4fbf-9f8a-7471d9c6873b/scratchpad/ia5")
QF, JF, PER = S / "ia5_queue.json", S / "ia5_judgments.json", 30
src = ast.parse((S / "classify" / "ia_fast.py").read_text())
NS = {}
for node in src.body:
    if isinstance(node, ast.Assign) and node.targets[0].id in ("FACES", "DROP"):
        NS[node.targets[0].id] = ast.literal_eval(node.value)
FACES, DROP = NS["FACES"], NS["DROP"]
import importlib.util as _u
_sp = _u.spec_from_file_location("im", S.parent / "import_museums.py"); _im = _u.module_from_spec(_sp); _sp.loader.exec_module(_im)
BOOKS = list(_im.FIFTH_IA_BOOKS)
CODE = {b: f"F{i:02d}" for i, b in enumerate(BOOKS, 1)}

def guess(s):
    u = s.upper(); words = len(s.split())
    if re.search(DROP, u) and not re.search(r"POINT|SERIES|FONT", u[:200]): return "remove?"
    cls = next((c for p, c in FACES if re.search(p, u)), None)
    if cls == "ornament": return "ornament:ornament"
    if cls is None: return "?"
    return ("text:" if words > 70 else "display:") + cls

cmd = sys.argv[1]
if cmd == "queue":
    rows = [json.loads(l) for l in open(S / "dry_ia5.jsonl")]
    gone = set()
    for g in glob.glob(str(S / "deleted_*.json")): gone |= set(json.load(open(g)))
    done = set()
    q = [r for r in sorted(rows, key=lambda r: (BOOKS.index(r["book_id"][3:]), r["page_no"])) if r["id"] not in gone and r["id"] not in done]
    out = [{"id": r["id"], "code": CODE[r["book_id"][3:]], "page": r["page_no"], "guess": guess(" ".join((r.get("description") or "").split())),
            "snip": " ".join((r.get("description") or "").split())[:40]} for r in q]
    json.dump(out, open(QF, "w")); print("queue", len(out), "sheets", (len(out) + PER - 1) // PER)
    print(collections.Counter(x["guess"] for x in out).most_common())
elif cmd == "thumbs":
    import time, urllib.request
    rows = [json.loads(l) for l in open(S / "dry_ia5.jsonl")]; n = 0
    for r in rows:
        f = S / "ia_thumbs200" / (r["id"].replace(":", "_").replace("/", "_") + ".jpg")
        if f.exists(): continue
        url = r["thumb_url"].replace("/full/!400,400/", "/full/!200,200/")
        for a in range(5):
            try:
                f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pda-review/1.0"}), timeout=60).read()); break
            except Exception as e: print("retry", e, r["id"], flush=True); time.sleep(10 * (a + 1))
        n += 1
        if n % 100 == 0: print(n, "fetched", flush=True)
        time.sleep(0.3)
    print("done", n, flush=True)
elif cmd == "sheet":
    q = json.load(open(QF)); SC.mkdir(exist_ok=True)
    f1 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15); f2 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 11)
    W, H, BAR, C = 240, 300, 34, 6
    for K in map(int, sys.argv[2:]):
        part = range(PER * (K - 1) + 1, min(PER * K, len(q)) + 1)
        im = Image.new("RGB", (C * W, 5 * (H + BAR)), "white"); d = ImageDraw.Draw(im)
        for k, n in enumerate(part):
            x, y = (k % C) * W, (k // C) * (H + BAR); it = q[n - 1]; fn = it["id"].replace(":", "_").replace("/", "_") + ".jpg"
            p = S / "ia_thumbs_bold" / fn
            if not p.exists(): p = S / "ia_thumbs200" / fn
            t = Image.open(p).convert("RGB"); r = min((W - 6) / t.width, (H - 4) / t.height)
            t = t.resize((int(t.width * r), int(t.height * r))); im.paste(t, (x + 3, y + BAR))
            d.rectangle([x + 1, y + 1, x + W - 2, y + BAR - 2], fill="#222")
            d.text((x + 4, y + 2), f"#{n} {it['guess']}", fill="#ffd24d" if "?" in it["guess"] else "white", font=f1)
            d.text((x + 4, y + 19), f"{it['code']} p{it['page']} {it['snip'][:24]}", fill="#bbb", font=f2)
        im.save(SC / f"c{K:03d}.jpg", quality=80); print("sheet", K, "items", part.start, "-", part.stop - 1)
elif cmd == "accept":
    q = json.load(open(QF)); K = int(sys.argv[2]); ov = {}
    for a in sys.argv[3:]:
        k, v = a.split(":", 1); lo, hi = (k.split("-") + [k])[:2]
        for n in range(int(lo), int(hi) + 1): ov[n] = v
    part = range(PER * (K - 1) + 1, min(PER * K, len(q)) + 1)
    off = [n for n in ov if n not in part]
    if off: sys.exit(f"sheet {K}: {off} are not on this sheet (use global numbers {part.start}-{part.stop - 1})")
    bad = [n for n in part if n not in ov and "?" in q[n - 1]["guess"]]
    if bad: sys.exit(f"sheet {K}: no decision for {bad}")
    J = json.loads(JF.read_text()) if JF.exists() else {}
    for n in part:
        v = ov.get(n, q[n - 1]["guess"]); kind = v.split(":")[0]
        assert kind in ("display", "text", "ornament", "images", "remove"), v
        if kind in ("display", "text"): assert len(v.split(":")) == 2, v
        J[q[n - 1]["id"]] = v
    JF.write_text(json.dumps(J)); print("sheet", K, "recorded; total judged", len(J))
elif cmd == "apply":
    import os, importlib.util
    spec = importlib.util.spec_from_file_location("im", S.parent / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
    im.load_env(S.parent.parent / ".env")
    J = json.loads(JF.read_text()); dup = set(json.load(open(S / "ia5_repeats.json"))) if (S / "ia5_repeats.json").exists() else set()
    rows = [r for r in map(json.loads, open(S / "dry_ia5.jsonl")) if r["id"] not in dup]  # repeats are never inserted
    miss = [r["id"] for r in rows if r["id"] not in J]
    if miss: sys.exit(f"{len(miss)} pages not judged, e.g. {miss[:3]}")
    sink = im.SupabaseSink(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"], 300); kept = 0
    for r in rows:
        k = J[r["id"]].split(":")
        if k[0] == "remove": continue
        sink.add({**r, "type_classes": ["images"] if k[0] == "images" else ["ornament"] if k[0] == "ornament" else [k[1]]}); kept += 1
    sink.flush()
    json.dump(sorted(dup) + [i for i, v in J.items() if v.startswith("remove")], open(S / "removed_ia5.json", "w"))
    print("inserted", sink.written, "of", kept, "kept;", len(rows) - kept, "removed (never inserted)")
