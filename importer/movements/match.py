"""Match art rows' artists to Wikidata people with a movement (P135).
Reads art_rows.jsonl, wd_people.json, wd_movements.json.
  python3 -I movements/match.py -> artist_matches.json ({artist string: {qid, name, movements}}),
                                   movement_counts.json (art rows per movement), match_report.txt
A name matches when a cleaned form of the artist string equals a cleaned Wikidata label or alias
(also tried with the two words swapped, for "Hiroshige Andō"-style family-name order).
Several people with that name: keep those whose life fits the works' dates; if they still disagree, skip."""
import json, re, unicodedata, collections
from pathlib import Path
D = Path(__file__).parent

PREFIX = re.compile(r"^(attributed to|workshop of|studio of|circle of|follower of|followers of|school of|manner of|"
                    r"style of|possibly|probably|perhaps|and workshop|and studio|sir|dame|after)\s+", re.I)
SKIP = re.compile(r"^(anonymous|anoniem|unknown|copy after|imitator of|master of|monogrammist)\b", re.I)
def clean(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s.replace("-", " "))
    return re.sub(r"\s+", " ", s).strip()
def keys(artist, source):
    if not artist or SKIP.search(artist.strip()): return []
    a = re.sub(r"\([^)]*\)", " ", artist)                       # "(mentioned on object)", "(French, 1840-1926)"
    a = re.split(r",?\s+(?:after|and|&|with|published by|printed by|engraved by)\s+|;|\|", a, flags=re.I)[0]
    a = re.sub(r"[\d\-–]+\s*$", "", a).strip(" ,.")
    while PREFIX.search(a): a = PREFIX.sub("", a)
    parts = [p.strip() for p in a.split(",") if p.strip()]
    out = []
    if len(parts) >= 2 and source == "wellcome": out.append(clean(parts[1] + " " + parts[0]))
    else: out.append(clean(parts[0] if parts else a))
    out = [k for k in out if len(k.split()) >= 2]
    out += [" ".join(k.split()[::-1]) for k in out if len(k.split()) == 2]
    return list(dict.fromkeys(out))

if __name__ == "__main__":
    people = json.load(open(D / "wd_people.json")); mvs = json.load(open(D / "wd_movements.json"))
    index = collections.defaultdict(set)
    for q, p in people.items():
        for n in p["names"]:
            k = clean(re.sub(r"\([^)]*\)", " ", n))
            if len(k.split()) >= 2: index[k].add(q)
    rows = [json.loads(l) for l in open(D / "art_rows.jsonl")]
    years = collections.defaultdict(list); src = {}
    for r in rows:
        if r["artist"]:
            src[r["artist"]] = r["source"]
            if r["year_start"] is not None: years[r["artist"]].append(r["year_start"])
    def fits(p, ys):
        b, d = p.get("b"), p.get("d")
        if not ys or b is None: return True
        y = sorted(ys)[len(ys) // 2]                                 # median work year
        return b + 8 <= y <= (d if d is not None else b + 90) + 40
    matches, amb = {}, 0
    for artist, s in src.items():
        cand = set()
        for k in keys(artist, s): cand |= index.get(k, set())
        cand = [q for q in cand if fits(people[q], years[artist])]
        ms = {tuple(sorted(people[q]["m"])) for q in cand}
        if len(ms) == 1:
            q = cand[0]
            matches[artist] = {"qid": q, "name": people[q]["names"][0] if people[q]["names"] else q,
                               "b": people[q].get("b"), "d": people[q].get("d"),
                               "movements": [m for m in people[q]["m"]]}
        elif len(ms) > 1: amb += 1
    cnt = collections.Counter(); per_src = collections.Counter(); hit = 0
    for r in rows:
        m = matches.get(r["artist"])
        if m:
            hit += 1; per_src[r["source"]] += 1
            for x in m["movements"]: cnt[x] += 1
    json.dump(matches, open(D / "artist_matches.json", "w"), ensure_ascii=False, indent=0)
    mc = [{"qid": q, "label": (mvs.get(q) or {}).get("label"), "rows": n} for q, n in cnt.most_common()]
    json.dump(mc, open(D / "movement_counts.json", "w"), ensure_ascii=False, indent=0)
    print("artists", len(src), "matched", len(matches), "ambiguous", amb)
    print("rows tagged", hit, "of", len(rows), dict(per_src))
    for m in mc[:60]: print(f"{m['rows']:6d}  {m['qid']:10s} {m['label']}")
