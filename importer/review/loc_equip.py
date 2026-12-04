import json, re, collections
from pathlib import Path
S = Path(__file__).parent
books = json.load(open(S / "loc_live_ids.json"))
EQ = re.compile(r"\b(binders?|stereotyp\w*|outfits?|stitchers?|galleys?|cabinets?|cutters?|presses|press(?=\W+(?:no|with|complete|for))|"
                r"quoins?|composing sticks?|imposing|mitering|perforators?|motors?|machines?|machinery|trimmers?|mallets?|tweezers|"
                r"racks?|chases|ink fountain|rollers?|platen|treadle|fly.?wheel|horse.?power|boxed|shipping weight|weight,? \d+|"
                r"steam power|hand power|saws?|routers?|planer|benches?|stands?|frames?|furniture|reglets?|brass rule|lead and slug)\b", re.I)
hits = []
for book, ids in books.items():
    _, item, vol = book.split("/")
    f = S / "loc_text" / f"{item}_{vol}.json"
    if not f.exists(): continue
    t = json.load(open(f))
    for id_ in ids:
        sp = id_.rsplit("/", 1)[1]
        text = t.get(sp, "")
        words = {m.group(0).lower() for m in EQ.finditer(text)}
        if len(words) >= 2:
            hits.append((id_, len(words), sorted(words)[:8]))
json.dump([h[0] for h in hits], open(S / "loc_equip_cands.json", "w"))
print(len(hits))
c = collections.Counter(h[0].rsplit("/", 1)[0] for h in hits)
for b, n in c.most_common(): print(b, n)
