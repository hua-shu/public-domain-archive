"""Rules for 16004767 (Specimen Book of Type Styles, 1915), queue #1885-2219. --write saves."""
import json, re, sys, subprocess
from pathlib import Path
D = Path(__file__).parent; q = json.load(open(D / "queue.json"))
t = json.load(open(D.parent / "loc_text" / "16004767_1.json"))
REMOVE = {*range(1885, 1892), 1895, 1913, 1914, 1931, 2005, 2016, 2017, 2019, 2053, 2054, 2071, 2072,
          2086, 2087, 2091, 2092, 2101, 2102, 2122, 2124, 2125, 2011}
SEEN = {1893: "text:oldstyle", 1894: "text:oldstyle", 1911: "text:oldstyle", 1912: "display:oldstyle",
        1916: "text:modern", 1917: "text:modern", 1923: "text:oldstyle", 1929: "text:oldstyle",
        1937: "display:oldstyle", 1958: "text:modern", 1975: "display:oldstyle", 1976: "display:modern",
        1986: "display:oldstyle", 1987: "display:oldstyle", 1988: "display:oldstyle", 1995: "text:modern",
        1996: "display:oldstyle", 1997: "display:oldstyle", 1998: "display:oldstyle", 2004: "display:oldstyle",
        2010: "text:oldstyle", 2022: "text:modern", 2023: "display:modern", 2049: "display:oldstyle",
        2050: "display:oldstyle", 2060: "text:oldstyle", 2073: "text:modern", 2074: "text:modern",
        2080: "text:modern", 2088: "text:oldstyle", 2089: "text:oldstyle", 2099: "text:modern",
        2100: "text:modern", 2105: "text:oldstyle", 2132: "text:oldstyle", 2140: "text:oldstyle",
        2141: "text:blackletter", 2173: "display:oldstyle", 2174: "text:oldstyle"}
FACES = [(r"Arabic|Armenian|Greek|Hebrew|Russian", "other"), (r"Gothi[ce]|Uniline|Caption", "grotesque"),
         (r"Antique|Clarendon|Ionic|Typewriter|Doric", "slab"), (r"Caslon|Cheltenham|Elzevir|Aldine|Classic|Cambridge", "oldstyle"),
         (r"Title|Bold|Roman|Condensed|Law Italic|De Vinne|Point No|Congressional|Encore|Latin", "modern")]
out = {}
for n in range(1885, 2220):
    s = " ".join(t.get(q[n - 1]["id"].rsplit("/", 1)[1], "").split())
    if n in REMOVE: v = "remove"
    elif n in SEEN: v = SEEN[n]
    else:
        m = re.search(r"(\d+)\S* Point ([A-Za-z ]+)", s)
        if re.search(r"Char\. ?No|CHARACTERS|FRACTIONS|FIGURES|REFERENCE MARKS|LEADERS|DASHES|BRACES|NUMERALS|LOGOTYPES|Alignment|Face Size|Face Char|BASEBALL", s) or not m:
            v = "text:other"  # character tables, figures, fractions, signs
        else:
            name = m.group(2); size = int(m.group(1)) if m.group(1).isdigit() else 10
            cls = next((c for p, c in FACES if re.search(p, name)), "modern")
            if re.search(r"Alignment|Face Size|Face Char|Cap Fonts", s[:60]): cls = "other"
            v = ("display:" if size >= 18 and cls != "other" else "text:") + cls
    out[n] = v
from collections import Counter; print(Counter(out.values()))
if "--write" in sys.argv:
    subprocess.run(["python3", "-I", str(D / "judge.py")] + [f"{n}:{v}" for n, v in out.items()], check=True)
else:
    for n in (1892, 1919, 1927, 1968, 1984, 2018, 2033, 2047, 2052, 2075, 2078, 2085, 2103, 2147, 2151, 2191, 2218):
        print(n, out[n])
