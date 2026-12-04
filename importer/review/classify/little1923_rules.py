"""Rules for 23009649 (J. J. Little Book of Types, 1923), queue #2266-2415. --write saves."""
import json, re, sys, subprocess
from pathlib import Path
D = Path(__file__).parent; q = json.load(open(D / "queue.json"))
t = json.load(open(D.parent / "loc_text" / "23009649_1.json"))
REMOVE = {*range(2266, 2274), *range(2325, 2330), *range(2364, 2372), 2381, *range(2409, 2412)}
FIXED = {2373: "display:blackletter", 2374: "display:other", 2375: "display:other", 2376: "display:script",
         2377: "display:blackletter", 2379: "ornament", 2380: "ornament", 2395: "text:modern", 2295: "text:oldstyle", 2316: "text:oldstyle"}
out = {}
for n in range(2266, 2416):
    s = " ".join(t.get(q[n - 1]["id"].rsplit("/", 1)[1], "").split())
    if n in REMOVE or re.match(r"Pages \d+ ?- ?\d+ printed on", s): v = "remove"
    elif n in FIXED: v = FIXED[n]
    elif n >= 2382: v = "text:modern"   # specimens of book composition, set in modern
    else:
        h = s[:80].lower()
        if re.search(r"old ?st|o ?l ?d ?s|caslon|caston|bruce|oldest", h): v = "text:oldstyle"
        elif re.search(r"doric", h): v = "text:grotesque"
        elif re.search(r"point antique|typewriter", h): v = "text:slab"
        else: v = "text:modern"
    out[n] = v
from collections import Counter; print(Counter(out.values()))
print({n: out[n] for n in (2281, 2283, 2295, 2315, 2316, 2317, 2320, 2322, 2333, 2338, 2351, 2363, 2378)})
if "--write" in sys.argv:
    subprocess.run(["python3", "-I", str(D / "judge.py")] + [f"{n}:{v}" for n, v in out.items()], check=True)
