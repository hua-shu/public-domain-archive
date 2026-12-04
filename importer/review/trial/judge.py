"""Record trial judgments: python3 -I judge.py "<n>:<kind>:<class>[,<class2>]" ...  kinds: display,text,ornament,remove"""
import json, sys
from pathlib import Path
P = Path(__file__).parent / "results.json"
res = json.loads(P.read_text()) if P.exists() else {}
for a in sys.argv[1:]:
    n, kind, cls = (a.split(":") + [""])[:3]
    res[n] = {"kind": kind, "classes": [c for c in cls.split(",") if c]}
P.write_text(json.dumps(res, indent=0)); print(len(res), "recorded")
