"""Fetch the OCR text of every live LoC type book (one request at a time) into loc_text/<item>_<vol>.json,
keyed by sp (the page number used in our ids)."""
import json, time, urllib.request, urllib.error
from pathlib import Path

S = Path(__file__).parent
OUT = S / "loc_text"; OUT.mkdir(exist_ok=True)
UA = "pd-archive-importer/1.0"
books = json.load(open(S / "loc_live_ids.json"))

def get(url):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429: print("429", flush=True); time.sleep(120 * (i + 1)); continue
            if e.code >= 500: time.sleep(10); continue
            raise
    raise RuntimeError(url)

items = sorted({b.split("/")[1] for b in books})
for item in items:
    data = get(f"https://www.loc.gov/item/{item}/?fo=json"); time.sleep(2)
    resources = [r for r in data.get("resources") or [] if r.get("files")]
    for vol, res in enumerate(resources, 1):
        f = OUT / f"{item}_{vol}.json"
        if f.exists() or f"loc:type/{item}/{vol}" not in books: continue
        if not res.get("fulltext_derivative"): print("no text", item, vol, flush=True); continue
        texts = get(res["fulltext_derivative"]); time.sleep(2)
        f.write_text(json.dumps({k: (v.get("fulltext") or "") for k, v in texts.items() if isinstance(v, dict)}))
        print("text", item, vol, len(texts), flush=True)
print("done", flush=True)
