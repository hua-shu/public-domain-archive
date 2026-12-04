"""Rule-based classes for Bodoni's Manuale vol. 1 specimen pages (queue numbers after the preface),
from the size/style name OCR finds on each page; garbled pages carry forward the last name seen.
Prints proposals; with --write records them via judge.py's format into results.json."""
import json, re, sys
from pathlib import Path
D = Path(__file__).parent; S = D.parent
q = json.load(open(D / "queue.json")); tx = json.load(open(S / "loc_text" / "02018918_1.json"))
TEXT = "LATINI PARMIGIANINA NOMPARIGLIA MIGNONA TESTINO GARAMONCINO GARAMONE FILOSOFIA LETTURA SILVIO SOPRASILVIO TESTO PARANGONE ASCENDONICA".split()
DISP = "PALESTINA CANONCINO SOPRACANON CANONE CORALE DUCALE SERENA REALE AQUINO TIVOLI IMPERIAL PAPALE MAJUSCOLE".split()
SCRIPT = "INGLESE FINANZIERA".split()
ITAL = ["CANCELLERESCO"]
def norm(w):
    w = w.replace("C", "G") if w.startswith("GARAMONC") or w.startswith("CARAMON") else w
    for name in TEXT + DISP + SCRIPT + ITAL:
        if len(w) >= 5 and (w == name or (abs(len(w) - len(name)) <= 1 and sum(a != b for a, b in zip(w, name)) <= 2)) or (len(w) >= 7 and name.startswith(w)): return name
    return None
cur = None; out = {}
for n, p in enumerate(q, 1):
    if "/02018918/1/" not in p["id"] or n <= 191: continue
    t = tx.get(p["id"].rsplit("/", 1)[1], "")
    names = [norm(w) for w in re.findall(r"\b[A-Z]{5,}\b", t)]; names = [x for x in names if x]
    if names: cur = names[0]
    if cur in TEXT or cur in ITAL: j = ("text", ["modern"])
    elif cur in DISP: j = ("display", ["modern"])
    elif cur in SCRIPT: j = ("text", ["script"])
    else: j = None
    out[n] = (cur, j)
for n, (cur, j) in out.items(): print(n, cur, j)
if "--write" in sys.argv:
    f = D / "results.json"; r = json.load(open(f))
    for n, (cur, j) in out.items():
        if j: r[q[n - 1]["id"]] = {"kind": j[0], "classes": j[1]}
    json.dump(r, open(f, "w"), indent=0); print(len(r), "recorded")
