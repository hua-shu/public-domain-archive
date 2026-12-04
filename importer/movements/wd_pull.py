"""Pull from Wikidata every human with a movement (P135): person, movement, English label, birth/death year.
  python3 -I movements/wd_pull.py -> movements/wd_people.json, movements/wd_movements.json"""
import json, time, urllib.request, urllib.parse
from pathlib import Path
D = Path(__file__).parent
EP = "https://query.wikidata.org/sparql"
UA = "public-domain-archive-importer/1.0 (art movement tagging)"
import hashlib
CACHE = D / "wd_cache"; CACHE.mkdir(exist_ok=True)
def sparql(q):
    f = CACHE / (hashlib.md5(q.encode()).hexdigest() + ".json")
    if f.exists(): return json.loads(f.read_text())
    r = _sparql(q); f.write_text(json.dumps(r)); time.sleep(65); return r
def _sparql(q):
    for a in range(5):
        try:
            req = urllib.request.Request(EP, data=urllib.parse.urlencode({"query": q, "format": "json"}).encode(),
                                         headers={"User-Agent": UA, "Accept": "application/sparql-results+json",
                                                  "Content-Type": "application/x-www-form-urlencoded"})
            return json.loads(urllib.request.urlopen(req, timeout=300).read())["results"]["bindings"]
        except Exception as e:
            print("retry", a, e, flush=True); time.sleep(70 * (a + 1))
    raise SystemExit("sparql failed")
qid = lambda u: u.rsplit("/", 1)[-1]
pairs = sparql("SELECT ?p ?m WHERE { ?p wdt:P135 ?m . ?p wdt:P31 wd:Q5 . }")
print("pairs", len(pairs), flush=True)
people = {}
for b in pairs: people.setdefault(qid(b["p"]["value"]), {"m": []})["m"].append(qid(b["m"]["value"]))
mv = sparql("""SELECT ?m ?l (COUNT(?p) AS ?n) WHERE { ?p wdt:P135 ?m . ?p wdt:P31 wd:Q5 .
  OPTIONAL { ?m rdfs:label ?l FILTER(lang(?l)="en") } } GROUP BY ?m ?l""")
movements = {qid(b["m"]["value"]): {"label": b.get("l", {}).get("value"), "n": int(b["n"]["value"])} for b in mv}
print("movements", len(movements), flush=True)
# labels, aliases (any Latin-script language helps: en, fr, de, nl, it, es) and life years, in chunks
ids = sorted(people); CH = 3000
for i in range(0, len(ids), CH):
    vals = " ".join("wd:" + x for x in ids[i:i + CH])
    rows = sparql(f"""SELECT ?p ?name ?b ?d WHERE {{ VALUES ?p {{ {vals} }}
      {{ ?p rdfs:label ?name FILTER(lang(?name) IN ("en","fr","de","nl","it","es","ja")) }} UNION
      {{ ?p skos:altLabel ?name FILTER(lang(?name) IN ("en","fr","de","nl","it","es")) }}
      OPTIONAL {{ ?p wdt:P569 ?b }} OPTIONAL {{ ?p wdt:P570 ?d }} }}""")
    for b in rows:
        p = people[qid(b["p"]["value"])]
        p.setdefault("names", set()).add(b["name"]["value"])
        for k in ("b", "d"):
            if k in b and b[k]["value"][:5].lstrip("-")[:4].isdigit() and k not in p:
                v = b[k]["value"]; p[k] = -int(v[1:5]) if v.startswith("-") else int(v[:4])
    print(i + CH, "of", len(ids), flush=True)
for p in people.values(): p["names"] = sorted(p.get("names", ()))
json.dump(people, open(D / "wd_people.json", "w"), ensure_ascii=False)
json.dump(movements, open(D / "wd_movements.json", "w"), ensure_ascii=False)
print("people", len(people))
