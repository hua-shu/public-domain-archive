"""Fast IA classification: guess each queue page's kind:class from its OCR face name, then show
30 local 200px thumbs per sheet (importer/review/ia_thumbs200/) labelled '#n guess | OCR snippet'.
  python3 -I classify/ia_fast.py guess            -> classify/ia_guess.json {n: [guess, snippet]}
  python3 -I classify/ia_fast.py sheet K [K ...]  -> classify/fast/fKKK.jpg (queue items 30(K-1)+1 .. 30K)
  python3 -I classify/ia_fast.py accept K [n:kind[:class] ...]
        records every guess on sheet K through judge.py, with the listed overrides.
        A sheet with any '?' guess left un-overridden is refused."""
import json, re, sys, subprocess, importlib.util
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; S = D.parent; IMP = S.parent
q = json.load(open(D / "queue.json")); GF = D / "ia_guess.json"; PER = 30

FACES = [  # first match wins; checked against the upper-cased OCR text
    (r"ORNAMENT|BORDER|BRASS RULE|DASHES|CORNERS|ROSETTE|DINGBAT|MORTISE|BRACKETS|BRACES|FLOURISH", "ornament"),
    (r"SCRIPT|CHIRO|BANK ?SCRIPT|STYLUS", "script"),
    (r"OLD ENGLISH|CLOISTER BLACK|BLACK ?LETTER|ENGRAVERS.? TEXT|CHURCH TEXT|GERMAN TEXT|TEXT NO|WEDDING TEXT|MISSAL", "blackletter"),
    (r"GOTHIC|GOTHIe|\bSANS\b|FRANKLIN GOTH|SPARTAN|FUTURA|KABEL|LINING GOTH|TWENTIETH CENTURY|NEWS GOTH|ALTERNATE GOTH|LIGHTLINE", "grotesque"),
    (r"ANTIQUE|CLARENDON|IONIC|DORIC|TYPEWRITER|EGYPTIAN|STYMIE|MEMPHIS|BETON|ROCKWELL|FRENCH CLAREN|DE ?VINNE", "slab"),
    (r"OLD ?STYLE|CASLON|JENSON|CLOISTER|KENNERLEY|GARAMOND|CENTAUR|ELZEVIR|CHELTENHAM|GOUDY|BOOKMAN|ALDINE|RONALDSON|MONTAIGNE|BRUCE OLD|HUXLEY|POST OLD|KENSINGTON", "oldstyle"),
    (r"BASKERVILLE|SCOTCH|CENTURY|BULMER|BELL ", "transitional"),
    (r"BODONI|ROMAN|DIDOT|MODERN|NO\. ?\d|LAW ITALIC", "modern"),
]
DROP = r"PRICE LIST|INDEX TO|CONTENTS|ORDER BLANK|TERMS|DISCOUNT|PER POUND|IMPOSITION|PAGES WITH|CUTS\b|ELECTROTYPE|CABINET|PRESS\b|MACHINE|STANDS?\b|GALLEYS?|CHASES?|QUOINS|LEADS AND SLUGS"

def text_of():
    spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im); cache = {}
    def t(pid):
        ident, l = pid[3:].rsplit("/", 1)
        if ident not in cache:
            f = IMP / ".cache" / "ia" / f"{ident}_djvu.xml"; cache[ident] = im.ia_page_text(f) if f.exists() else {}
        return " ".join(cache[ident].get(int(l), "").split())
    return t

def guess(s):
    u = re.sub(r"FRANKLIN TYPE FOUNDRY|ALLISON & SMITH", "", s.upper()); words = len(s.split())
    if re.search(DROP, u) and not re.search(r"POINT|SERIES|FONT", u[:200]): return "remove?"
    cls = next((c for p, c in FACES if re.search(p, u)), None)
    if cls == "ornament": return "ornament:ornament"
    if cls is None: return "?"
    return ("text:" if words > 70 else "display:") + cls

if sys.argv[1] == "guess":
    t = text_of(); out = {}
    for n, p in enumerate(q, 1):
        s = t(p["id"]); out[n] = [guess(s), re.sub(r"AMERICAN TYPE FOUNDERS CO(MPANY)?|KEYSTONE TYPE FOUNDRY|PHILADELPHIA", "", s)[:60].strip()]
    json.dump(out, open(GF, "w"))
    from collections import Counter; print(Counter(v[0] for v in out.values()).most_common())
elif sys.argv[1] == "sheet":
    g = json.load(open(GF)); (D / "fast").mkdir(exist_ok=True)
    f1 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15); f2 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 11)
    W, H, BAR, C = 240, 300, 34, 6
    for K in map(int, sys.argv[2:]):
        part = range(PER * (K - 1) + 1, min(PER * K, len(q)) + 1)
        im = Image.new("RGB", (C * W, 5 * (H + BAR)), "white"); d = ImageDraw.Draw(im)
        for k, n in enumerate(part):
            x, y = (k % C) * W, (k // C) * (H + BAR); pid = q[n - 1]["id"]
            try:
                t = Image.open(S / "ia_thumbs200" / (pid.replace(":", "_").replace("/", "_") + ".jpg")).convert("RGB")
                t = t.resize((int(t.width * min((W - 6) / t.width, (H - 4) / t.height)), int(t.height * min((W - 6) / t.width, (H - 4) / t.height))))
                im.paste(t, (x + 3, y + BAR))
            except FileNotFoundError: d.text((x + 10, y + 100), "no thumb", fill="red", font=f1)
            gs, sn = g[str(n)]
            d.rectangle([x + 1, y + 1, x + W - 2, y + BAR - 2], fill="#222")
            d.text((x + 4, y + 2), f"#{n} {gs}", fill="#ffd24d" if "?" in gs else "white", font=f1)
            d.text((x + 4, y + 19), f"{pid[3:].rsplit('/',1)[0][:14]}/{pid.rsplit('/',1)[1]} {sn[:22]}", fill="#bbb", font=f2)
        im.save(D / "fast" / f"f{K:03d}.jpg", quality=80); print("sheet", K, "items", part.start, "-", part.stop - 1)
elif sys.argv[1] == "accept":
    g = json.load(open(GF)); K = int(sys.argv[2]); ov = {int(a.split(":", 1)[0]): a.split(":", 1)[1] for a in sys.argv[3:]}
    part = range(PER * (K - 1) + 1, min(PER * K, len(q)) + 1); args = []
    bad = [n for n in part if n not in ov and "?" in g[str(n)][0]]
    if bad: sys.exit(f"sheet {K}: no decision for {bad}")
    for n in part: args.append(f"{n}:{ov.get(n, g[str(n)][0])}")
    subprocess.run(["python3", "-I", str(D / "judge.py")] + args, check=True)
