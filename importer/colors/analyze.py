"""Measure the colors of every painting from a small copy of its image (read in memory, never saved).
  python3 -I colors/analyze.py [limit]  -> colors/painting_colors.jsonl, one line per painting:
     {"id", "shares": {color: fraction of pixels}, "palette": [[hex, fraction], ...5]}
Resumable: ids already in the output are skipped. One worker per museum, with a short pause per image."""
import io, json, urllib.error, os, sys, time, colorsys, threading, urllib.request, urllib.parse, importlib.util
from pathlib import Path
from PIL import Image
D = Path(__file__).parent; IMP = D.parent
spec = importlib.util.spec_from_file_location("im", IMP / "import_museums.py")
im = importlib.util.module_from_spec(spec); spec.loader.exec_module(im)
im.load_env(IMP.parent / ".env")
U, K = os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"]
OUT = D / "painting_colors.jsonl"
NAMES = ["red", "orange", "yellow", "green", "blue", "purple", "pink", "brown", "black", "white", "gray"]

def name_of(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255); h *= 360
    if l < 0.13: return "black"
    if l > 0.86 and s < 0.35: return "white"
    if s < 0.13 or (s < 0.22 and 0.2 < l < 0.8 and not 15 <= h <= 60): return "gray"
    if 12 <= h < 60 and s < 0.45 and l >= 0.62: return "white"       # cream, paper, light beige
    if 12 <= h < 50 and (l < 0.42 or s < 0.38): return "brown"       # dark or muted warm tones
    if h < 12 or h >= 340: return "pink" if l > 0.72 else "red"
    if h < 40: return "orange"
    if h < 68: return "yellow"
    if h < 175: return "green"
    if h < 255: return "blue"
    if h < 295: return "purple"
    return "pink"

SB = (0.1, 0.2, 0.35, 0.55)            # saturation band edges
LB = (0.13, 0.3, 0.5, 0.7, 0.86)       # lightness band edges

def analyze(img):
    img = img.convert("RGB"); img.thumbnail((96, 96))
    px = list(img.get_flattened_data() if hasattr(img, 'get_flattened_data') else img.getdata()); n = len(px)
    shares = {}
    for p in px:
        k = name_of(*p); shares[k] = shares.get(k, 0) + 1
    # Compact HSL histogram (hue 15°, 5 saturation and 6 lightness bands) so the color rules
    # can be retuned offline without fetching the images again: key "h,s,l" -> fraction.
    hist = {}
    for r, g, b in px:
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        key = f"{int(h * 24) % 24},{sum(s >= t for t in SB)},{sum(l >= t for t in LB)}"
        hist[key] = hist.get(key, 0) + 1
    hist = {k: round(v / n, 4) for k, v in hist.items() if v / n >= 0.0005}
    q = img.quantize(colors=5, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:15]; counts = sorted(q.getcolors(), reverse=True)
    palette = [["#%02x%02x%02x" % tuple(pal[i * 3:i * 3 + 3]), round(c / n, 3)] for c, i in counts]
    return {k: round(v / n, 3) for k, v in sorted(shares.items(), key=lambda x: -x[1])}, palette, hist

def small_url(u):
    return u.replace("/full/!400,400/", "/full/!128,128/")

def rows():
    H = {"apikey": K, "Authorization": "Bearer " + K}; last, out = "", []
    while True:
        q = {"select": "id,source,thumb_url", "classification": "eq.painting", "order": "id", "limit": "1000"}
        if last: q["id"] = f"gt.{last}"
        for a in range(6):  # a cold database can time out: retry
            try:
                r = json.loads(urllib.request.urlopen(urllib.request.Request(
                    f"{U}/rest/v1/items?{urllib.parse.urlencode(q)}", headers=H), timeout=120).read()); break
            except urllib.error.HTTPError as e:
                if e.code < 500 or a == 5: raise
                time.sleep(5 * (a + 1))
        if not r: return out
        out += r; last = r[-1]["id"]

if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    done = {json.loads(l)["id"] for l in open(OUT)} if OUT.exists() else set()
    todo = [r for r in rows() if r["id"] not in done]
    if limit: todo = [r for s in {r["source"] for r in todo} for r in [x for x in todo if x["source"] == s][:limit]]
    print("to do", len(todo), "done", len(done), flush=True)
    lock = threading.Lock(); f = open(OUT, "a"); stats = {"ok": 0, "err": 0}
    def work(items):
        for r in items:
            for a in range(4):
                try:
                    data = urllib.request.urlopen(urllib.request.Request(small_url(r["thumb_url"]),
                        headers={"User-Agent": im.USER_AGENT}), timeout=60).read()
                    shares, palette, hist = analyze(Image.open(io.BytesIO(data)))
                    with lock:
                        f.write(json.dumps({"id": r["id"], "shares": shares, "palette": palette, "hist": hist}) + "\n"); f.flush()
                        stats["ok"] += 1
                        if stats["ok"] % 500 == 0: print(stats, flush=True)
                    break
                except Exception as e:
                    if a == 3:
                        with lock: stats["err"] += 1; print("err", r["id"], e, flush=True)
                    time.sleep(5 * (a + 1))
            time.sleep(0.25)
    ts = [threading.Thread(target=work, args=([r for r in todo if r["source"] == s][k::2],))
          for s in sorted({r["source"] for r in todo}) for k in range(2)]
    for t in ts: t.start()
    for t in ts: t.join()
    print("finished", stats)
