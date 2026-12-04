"""Record judgments: python3 -I classify/judge.py n:kind[:class1,class2] ...   (n = global queue number)
kind = display | text | ornament | remove. Saved by page id in classify/results.json."""
import json, sys
from pathlib import Path
D = Path(__file__).parent; q = json.load(open(D / "queue.json"))
f = D / "results.json"; r = json.load(open(f)) if f.exists() else {}
for a in sys.argv[1:]:
    n, kind, *c = a.split(":")
    r[q[int(n) - 1]["id"]] = {"kind": kind, "classes": c[0].split(",") if c and c[0] else []}
json.dump(r, open(f, "w"), indent=0); print(len(r), "recorded")
