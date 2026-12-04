"""Turn painting_colors.jsonl histograms into named-color shares and tags, then write them.
  python3 -I colors/apply.py stats            -> share distribution per color
  python3 -I colors/apply.py preview OUT.html -> page of the top paintings per color (images load from the museums)
  python3 -I colors/apply.py write            -> items.colors = {"shares", "palette"}, items.color_tags (needs migration 012)
The rules below work on the HSL histogram, so they can be retuned without fetching images again."""
import json, os, sys, html, urllib.error, urllib.request, urllib.parse, importlib.util
from pathlib import Path
D = Path(__file__).parent; IMP = D.parent
NAMES = ["red", "orange", "yellow", "green", "blue", "pink", "brown", "black", "white", "gray"]
S_MID = [0.05, 0.15, 0.275, 0.45, 0.775]           # saturation band centres (edges .1 .2 .35 .55)
L_MID = [0.065, 0.215, 0.4, 0.6, 0.78, 0.93]       # lightness band centres (edges .13 .3 .5 .7 .86)
# A painting is tagged with a color when that color covers at least this share of it.
THRESH = {"red": 0.10, "orange": 0.08, "yellow": 0.08, "green": 0.10, "blue": 0.10, "pink": 0.06,
          "brown": 0.55, "black": 0.35, "white": 0.35, "gray": 0.40}

def name_of(hb, sb, lb):
    h, s, l = (hb + 0.5) * 15, S_MID[sb], L_MID[lb]
    if lb == 0: return "black"
    if sb == 0: return "white" if lb == 5 else "gray"
    warm = 15 <= h < 65
    if lb == 5 and sb <= 2: return "white"
    if warm:
        if hb == 3 and ((sb >= 3 and 2 <= lb <= 3) or (sb == 4 and lb == 4)): return "yellow"  # gold, lemon
        if lb >= 4: return "white"                          # cream, paper, light peach and beige              # cream, paper, light peach and beige
        if lb <= 1 or sb <= 2: return "brown"               # dark or muted warm tones
        if sb == 3: return "brown"                          # tan, ochre, aged silk and paper
        return "orange" if h < 42 else "yellow"
    if sb == 1 and lb <= 1: return "gray" if not (180 <= h < 300) else ("blue" if h < 255 else "purple")
    if h < 15 or h >= 345: return "pink" if lb >= 4 else "red"
    if h < 75: return "yellow" if sb == 4 and lb >= 3 else "green"   # olive tones read as green
    if h < 170: return "green"
    if h < 255: return "blue"
    if h < 290: return "purple"
    return "purple" if lb <= 1 else "pink"

def shares_of(hist):
    out = {}
    for k, v in hist.items():
        hb, sb, lb = map(int, k.split(",")); n = name_of(hb, sb, lb)
        n = "pink" if n == "purple" else n          # one chip: "Pink & purple"
        out[n] = out.get(n, 0) + v
    tot = sum(out.values()) or 1
    return {k: round(v / tot, 3) for k, v in sorted(out.items(), key=lambda x: -x[1])}

def tags_of(sh):
    return [c for c in NAMES if sh.get(c, 0) >= THRESH[c]]

rows = [json.loads(l) for l in open(D / "painting_colors.jsonl")]
for r in rows: r["sh"] = shares_of(r["hist"]); r["tags"] = tags_of(r["sh"])
cmd = sys.argv[1]
if cmd == "stats":
    print("paintings", len(rows), "untagged", sum(not r["tags"] for r in rows))
    for c in NAMES:
        v = sorted((r["sh"].get(c, 0) for r in rows), reverse=True); q = lambda p: v[int(len(v) * p)]
        print(f"{c:7s} tagged={sum(c in r['tags'] for r in rows):5d}  top1%={q(.01):.2f} top5%={q(.05):.2f} top10%={q(.10):.2f} median={q(.5):.2f}")
elif cmd in ("preview", "write"):
    spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
    im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
    im.load_env(IMP.parent / ".env")
    U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    H = {"apikey": K, "Authorization": "Bearer " + K, "Content-Type": "application/json"}
    if cmd == "preview":
        pick = {}
        for c in NAMES:
            ranked = sorted((r for r in rows if c in r["tags"]), key=lambda r: -r["sh"][c])
            n = len(ranked); pick[c] = ranked[:24] + ranked[max(24, n - 12):]   # strongest, then weakest that still pass
        ids = sorted({r["id"] for v in pick.values() for r in v}); thumb = {}
        for i in range(0, len(ids), 150):
            q = "id=in.(" + ",".join(urllib.parse.quote('"%s"' % x, safe="") for x in ids[i:i + 150]) + ")&select=id,thumb_url"
            for x in json.loads(urllib.request.urlopen(urllib.request.Request(f"{U}/rest/v1/items?{q}", headers=H)).read()):
                thumb[x["id"]] = x["thumb_url"]
        parts = ["<!doctype html><meta charset=utf-8><title>Color tags preview</title><style>body{font:13px system-ui;background:#222;color:#eee;margin:16px}"
                 "h2{margin:24px 0 6px}.g{display:flex;flex-wrap:wrap;gap:6px}.c{width:120px}.c img{width:120px;height:120px;object-fit:contain;background:#111}"
                 ".c span{display:block;font-size:11px;color:#aaa}.weak{outline:2px dashed #c33}</style>"]
        for c in NAMES:
            n = sum(c in r["tags"] for r in rows)
            parts.append(f"<h2>{c} — {n} tagged (dashed = weakest that still pass)</h2><div class=g>")
            for k, r in enumerate(pick[c]):
                cls = "c weak" if k >= 24 else "c"
                parts.append(f"<div class='{cls}'><img loading=lazy src='{html.escape(thumb.get(r['id'], ''))}'><span>{r['sh'][c]:.0%} · {html.escape(r['id'])}</span></div>")
            parts.append("</div>")
        Path(sys.argv[2]).write_text("".join(parts)); print("wrote", sys.argv[2])
    else:
        payload = [{"id": r["id"], "colors": {"shares": r["sh"], "palette": r["palette"]}, "tags": r["tags"]} for r in rows]
        done = 0
        for i in range(0, len(payload), 500):
            body = json.dumps({"rows": payload[i:i + 500]}).encode()
            for a in range(6):
                try:
                    done += json.loads(urllib.request.urlopen(urllib.request.Request(
                        f"{U}/rest/v1/rpc/set_item_colors", data=body, headers=H), timeout=120).read()); break
                except urllib.error.HTTPError as e:
                    if e.code < 500 or a == 5: raise
                    import time; time.sleep(5 * (a + 1))
        print("written", done, "of", len(payload))
