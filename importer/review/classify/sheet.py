"""Build classify/sheets/sNNN.jpg: PER pages of classify/queue.json (sheet N = items PER(N-1)+1 .. PER*N),
4 across (PER=12 at 400x520, or PER=16 at 360x470 if PDA_PER=16), the global number and title in a dark bar ABOVE each page. Images come from IIIF at 400x520,
one at a time, with backoff on errors.  python3 -I classify/sheet.py N [N ...]"""
import json, sys, time, io, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import os
PER = int(os.environ.get("PDA_PER", "12"))
D = Path(__file__).parent; (D / "sheets").mkdir(exist_ok=True)
q = json.load(open(D / "queue.json"))
font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20); small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
W, H, BAR, cols = (400, 520, 50, 4) if PER == 12 else (360, 470, 46, 4)
for N in map(int, sys.argv[1:]):
    part = q[PER * (N - 1): PER * N]
    im = Image.new("RGB", (cols * W, (PER // cols) * (H + BAR)), "white"); d = ImageDraw.Draw(im)
    for k, p in enumerate(part):
        n = PER * (N - 1) + k + 1; x, y = (k % cols) * W, (k // cols) * (H + BAR)
        # IIIF pages are cut to size; Wikimedia Commons pages use the stored 500px thumb
        url = p["image_url"].replace("/full/!1200,1200/", "/full/!400,520/") if "/iiif" in p["image_url"] or "/full/" in p["image_url"] else p.get("thumb_url") or p["image_url"]; data = None
        for a in range(5):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pda-review"}), timeout=60).read(); break
            except Exception: time.sleep(5 * (a + 1))
        if data:
            t = Image.open(io.BytesIO(data)).convert("RGB"); t.thumbnail((W - 8, H - 4)); im.paste(t, (x + 4, y + BAR))
        d.rectangle([x + 2, y + 2, x + W - 3, y + BAR - 4], fill="#222")
        d.text((x + 8, y + 5), f"#{n}", fill="white", font=font)
        d.text((x + 8, y + 28), p["title"][:50], fill="#ccc", font=small)
        time.sleep(0.4)
    im.save(D / "sheets" / f"s{N:03d}.jpg", quality=78); print("sheet", N)
