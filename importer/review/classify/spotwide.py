"""Build classify/sheets/sNNN.jpg: 12 pages of classify/queue.json (sheet N = items 12(N-1)+1 .. 12N),
4 across, the global number and title in a dark bar ABOVE each page. Images come from IIIF at 400x520,
one at a time, with backoff on errors.  python3 -I classify/sheet.py N [N ...]"""
import json, sys, time, io, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; (D / "sheets").mkdir(exist_ok=True)
q = json.load(open(D / "queue.json"))
font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20); small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
W, H, BAR, cols = 800, 560, 50, 2
for N in [0]:
    nums = [int(x) for x in sys.argv[2:]]; part = [q[n - 1] for n in nums]
    im = Image.new("RGB", (cols * W, ((len(nums) + 1) // 2) * (H + BAR)), "white"); d = ImageDraw.Draw(im)
    for k, p in enumerate(part):
        n = nums[k]; x, y = (k % cols) * W, (k // cols) * (H + BAR)
        url = p["image_url"].replace("/full/!1200,1200/", "/full/!800,560/"); data = None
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
    im.save(D / "sheets" / sys.argv[1], quality=78); print("ok")
