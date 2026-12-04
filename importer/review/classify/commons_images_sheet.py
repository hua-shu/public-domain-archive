"""Render the 50 Commons pages removed in classification on one review sheet (images-class review).
  python3 -I classify/commons_images_sheet.py -> classify/commons_images_cands.json, classify/commons_images_sheet.jpg"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
D = Path(__file__).parent; S = D.parent
cands = sorted(i for i in json.load(open(S / "deleted_classify_remove.json")) if i.startswith("commons:"))
json.dump(cands, open(D / "commons_images_cands.json", "w"))
f1 = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 13)
C, W, H, BAR = 10, 180, 230, 34
rows = -(-len(cands) // C)
img = Image.new("RGB", (C * W, rows * (H + BAR)), "white"); d = ImageDraw.Draw(img)
for k, pid in enumerate(cands):
    x, y = (k % C) * W, (k // C) * (H + BAR)
    f = S / "other_thumbs200" / (pid.replace(":", "_").replace("/", "_") + ".jpg")
    try:
        t = Image.open(f).convert("RGB"); r = min((W - 6) / t.width, (H - 4) / t.height)
        t = t.resize((int(t.width * r), int(t.height * r))); img.paste(t, (x + 3, y + BAR))
    except FileNotFoundError: d.text((x + 20, y + 100), "NO THUMB", fill="red", font=f1)
    d.rectangle([x + 1, y + 1, x + W - 2, y + BAR - 2], fill="#222")
    name = pid[13:]
    d.text((x + 4, y + 2), f"#{k + 1}  {name[:20]}", fill="white", font=f1)
    d.text((x + 4, y + 17), name[20:42], fill="white", font=f1)
img.save(D / "commons_images_sheet.jpg", quality=80); print(len(cands), "on sheet")
