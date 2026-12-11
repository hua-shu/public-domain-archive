#!/usr/bin/env python3
"""
Import public domain images into Supabase `public.items` from:
  nga       National Gallery of Art (CC0, IIIF, CSV dumps on GitHub)
  cma       Cleveland Museum of Art (CC0, open access API)
  wellcome  Wellcome Collection (Public Domain Mark / CC0, IIIF)
  rijks     Rijksmuseum (Public Domain Mark, IIIF; copyrighted images skipped)
  loc       Library of Congress (curated "no known restrictions" collections)
  typography  Type specimen books on the Internet Archive (source code "ia"),
              one item per page, with OCR text for search

Only image URLs are stored; no images are downloaded.

Usage:
  python importer/import_museums.py                       # 2,000 per museum (IMPORT_LIMIT)
  python importer/import_museums.py --limit 15000
  python importer/import_museums.py --sources nga --limit 500
  python importer/import_museums.py --sources wellcome,rijks,loc --limit 15000
  python importer/import_museums.py --refresh            # re-download NGA CSVs
  python importer/import_museums.py --dry-run out.jsonl   # no Supabase needed

Env (.env in the project root):
  SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, IMPORT_LIMIT (optional)

Standard library only.
"""
from __future__ import annotations

import argparse
from http.client import HTTPException
import csv
import hashlib
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

USER_AGENT = "pd-archive-importer/1.0 (public domain image search)"
ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- utils


def load_env(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines); does not override real env vars."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def http(method: str, url: str, body=None, headers=None, retries: int = 5):
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            if (e.code == 429 or e.code >= 500) and attempt < retries - 1:
                wait = 2 ** attempt * 2
                print(f"  HTTP {e.code}, retrying in {wait}s…", file=sys.stderr)
                time.sleep(wait)
                continue
            raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, HTTPException, json.JSONDecodeError) as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"{method} {url} failed: {e}") from None


def clean(s) -> str | None:
    if s is None:
        return None
    s = " ".join(str(s).split())
    return s or None


# Ordered: first match wins. Each keyword matches at the start of a word
# (regex fragment after \b), so "print" matches "prints" but not "imprint".
CATEGORY_RULES = [
    ("poster", ["poster"]),
    ("map", [r"maps?\b", "atlas", "cartograph"]),
    ("photograph", ["photograph", "daguerreotype", "albumen", "gelatin silver", "photochrom", "glass negative"]),
    ("painting", ["painting"]),
    ("drawing", ["drawing", "watercolor", "pastel"]),
    ("print", ["print", "etching", "engraving", "woodcut", "woodblock", "lithograph"]),
    ("book", ["book", "manuscript", "illumination", "album", "folio", "volume"]),
    ("textile", ["textile", "costume", "lace", "embroider", "tapestry", "garment", "velvet"]),
    ("sculpture", ["sculpture", "relief", "statue", "figurine"]),
    ("ceramics", ["ceramic", "porcelain", "earthenware", "stoneware", "pottery", "vessel"]),
    ("glass", ["glass"]),
    ("jewelry", ["jewelry", "jewellery"]),
    ("metalwork", ["metal", "silver", "arms", "armor", "coin", "medal", "enamel"]),
    ("furniture", ["furniture"]),
]


def normalize_category(*hints) -> str:
    text = " ".join(h.lower() for h in hints if h)
    for category, keywords in CATEGORY_RULES:
        if any(re.search(r"\b" + k, text) for k in keywords):
            return category
    return "other"


def first_year(*texts) -> int | None:
    """First plausible year (3–4 digits) in free-text dates like 'c. 1765' or '1890-01-01'."""
    for t in texts:
        if t:
            m = re.search(r"(?<!\d)(\d{3,4})(?!\d)", str(t))
            if m:
                return int(m.group(1))
    return None


def interleave(*generators: Iterator) -> Iterator:
    """Round-robin over generators so a capped import samples every query evenly."""
    active = list(generators)
    while active:
        for g in list(active):
            try:
                yield next(g)
            except StopIteration:
                active.remove(g)


def iiif_sizes(base: str) -> tuple[str, str]:
    base = base.rstrip("/")
    return f"{base}/full/!400,400/0/default.jpg", f"{base}/full/!1200,1200/0/default.jpg"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- NGA
# The National Gallery of Art has no search API; it publishes its collection as
# CSV files on GitHub. We download two of them once (~175 MB, cached) and join
# objects to their primary open-access (CC0) image.

NGA_DATA = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data"
NGA_CACHE = ROOT / "importer" / ".cache" / "nga"


def nga_file(name: str, refresh: bool) -> Path:
    path = NGA_CACHE / name
    if path.exists() and not refresh:
        return path
    NGA_CACHE.mkdir(parents=True, exist_ok=True)
    print(f"  downloading {name}…")
    tmp = path.with_suffix(".part")
    req = urllib.request.Request(f"{NGA_DATA}/{name}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as f:
        while chunk := resp.read(1 << 20):
            f.write(chunk)
    tmp.replace(path)
    return path


def fetch_nga(limit: int, refresh: bool = False) -> Iterator[dict]:
    csv.field_size_limit(sys.maxsize)
    images: dict[str, dict] = {}
    with open(nga_file("published_images.csv", refresh), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["viewtype"] == "primary" and r["openaccess"] == "1" and r["iiifurl"]:
                images.setdefault(r["depictstmsobjectid"], r)

    objects = []
    with open(nga_file("objects.csv", refresh), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["accessioned"] == "1" and r["objectid"] in images:
                objects.append(r)

    # ~85% of NGA's open-access works are prints and drawings, so a plain sample
    # misses most paintings. Take paintings first, then other 3D/photo work, then
    # the rest; within each group use a deterministic spread across the collection.
    priority = {"painting": 0, "sculpture": 1, "photograph": 2, "decorative art": 3}
    objects.sort(key=lambda r: (
        priority.get(r["visualbrowserclassification"], 9),
        hashlib.md5(r["objectid"].encode()).hexdigest(),
    ))
    for r in objects[:limit]:
        yield normalize_nga(r, images[r["objectid"]])


def to_int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def normalize_nga(r: dict, img: dict) -> dict:
    iiif = img["iiifurl"].rstrip("/")
    return {
        "id": f"nga:{r['objectid']}",
        "source": "nga",
        "source_id": r["objectid"],
        "source_url": f"https://www.nga.gov/collection/art-object-page.{r['objectid']}.html",
        "license": "CC0-1.0",
        "title": clean(r.get("title")) or "Untitled",
        "artist": clean(r.get("attribution")),
        "date_text": clean(r.get("displaydate")),
        "year_start": to_int(r.get("beginyear")),
        "medium": clean(r.get("medium")),
        "classification": normalize_category(
            r.get("visualbrowserclassification"), r.get("classification"), r.get("medium")),
        "thumb_url": f"{iiif}/full/!400,400/0/default.jpg",
        "image_url": f"{iiif}/full/!1200,1200/0/default.jpg",
        "colors": None,
    }


# --------------------------------------------------------------------------- CMA

CMA_API = "https://openaccess-api.clevelandart.org/api/artworks/"
CMA_FIELDS = "id,accession_number,title,creators,culture,creation_date,creation_date_earliest,technique,type,url,images,share_license_status"


def fetch_cma(limit: int, page_size: int = 500) -> Iterator[dict]:
    skip, got = 0, 0
    while got < limit:
        qs = urllib.parse.urlencode({
            "cc0": 1, "has_image": 1, "limit": page_size, "skip": skip, "fields": CMA_FIELDS,
        })
        resp = http("GET", f"{CMA_API}?{qs}")
        rows = resp.get("data") or []
        if not rows:
            return
        skip += len(rows)
        for r in rows:
            item = normalize_cma(r)
            if item:
                got += 1
                yield item
                if got >= limit:
                    return
        time.sleep(0.3)


def normalize_cma(r: dict) -> dict | None:
    web = ((r.get("images") or {}).get("web") or {}).get("url")
    if not web or r.get("share_license_status") != "CC0":
        return None
    creators = r.get("creators") or []
    artist = creators[0].get("description", "").split(" (")[0] if creators else None
    if not artist and r.get("culture"):
        artist = r["culture"][0]
    return {
        "id": f"cma:{r['id']}",
        "source": "cma",
        "source_id": str(r["id"]),
        "source_url": r.get("url") or f"https://clevelandart.org/art/{r.get('accession_number')}",
        "license": "CC0-1.0",
        "title": clean(r.get("title")) or "Untitled",
        "artist": clean(artist),
        "date_text": clean(r.get("creation_date")),
        "year_start": r.get("creation_date_earliest"),
        "medium": clean(r.get("technique")),
        "classification": normalize_category(r.get("type"), r.get("technique")),
        # CMA has no IIIF; these are its open-access CDN URLs (~750px web JPEGs).
        "thumb_url": web,
        "image_url": web,
        "colors": None,
    }


# --------------------------------------------------------------------------- Wellcome
# Works API, filtered to Public Domain Mark / CC0 images served over IIIF. The API
# only pages through the first 10,000 hits of a query, so we split by century.

WELLCOME_WORKS = "https://api.wellcomecollection.org/catalogue/v2/works"
WELLCOME_PERIODS = [
    ("1000-01-01", "1499-12-31"), ("1500-01-01", "1599-12-31"), ("1600-01-01", "1699-12-31"),
    ("1700-01-01", "1799-12-31"), ("1800-01-01", "1849-12-31"), ("1850-01-01", "1899-12-31"),
    ("1900-01-01", "1949-12-31"),
]
WELLCOME_LICENSES = {"pdm": "PDM-1.0", "cc-0": "CC0-1.0"}


def wellcome_pages(date_from: str, date_to: str) -> Iterator[list[dict]]:
    for page in range(1, 101):  # 100 pages x 100 = the API's 10k cap
        qs = urllib.parse.urlencode({
            "items.locations.license": "pdm,cc-0",
            "items.locations.locationType": "iiif-image",
            "production.dates.from": date_from,
            "production.dates.to": date_to,
            "include": "items,contributors,production,genres",
            "pageSize": 100,
            "page": page,
        })
        resp = http("GET", f"{WELLCOME_WORKS}?{qs}")
        rows = resp.get("results") or []
        if not rows:
            return
        yield rows
        if page >= (resp.get("totalPages") or 0):
            return
        time.sleep(0.2)


def fetch_wellcome(limit: int) -> Iterator[dict]:
    got = 0
    for rows in interleave(*(wellcome_pages(a, b) for a, b in WELLCOME_PERIODS)):
        for w in rows:
            item = normalize_wellcome(w)
            if item:
                got += 1
                yield item
                if got >= limit:
                    return


def _wellcome_name(name: str | None) -> str | None:
    """'White, T., 1730-1775.' -> 'White, T.'"""
    if not name:
        return None
    name = re.sub(r",\s*[a-z][a-z ]*\.?$", "", name.strip())  # trailing role: ", artist."
    name = re.sub(r",?\s*(active |fl\. |approximately |born |died )?\d{3,4}\??(-\d{0,4}\??)?\.?$", "", name)
    return name.rstrip(",. ") + ("." if re.search(r"\b[A-Z]$", name.rstrip(",. ")) else "")


def normalize_wellcome(w: dict) -> dict | None:
    loc = next((l for it in w.get("items") or [] for l in it.get("locations") or []
                if (l.get("locationType") or {}).get("id") == "iiif-image"
                and (l.get("license") or {}).get("id") in WELLCOME_LICENSES), None)
    if not loc or not loc.get("url"):
        return None
    thumb, image = iiif_sizes(loc["url"].removesuffix("/info.json"))
    contributors = w.get("contributors") or []
    primary = next((c for c in contributors if c.get("primary")), contributors[0] if contributors else None)
    production = w.get("production") or []
    date_text = next((d.get("label") for p in production for d in p.get("dates") or [] if d.get("label")), None)
    physical = clean(w.get("physicalDescription"))
    medium = None
    if physical:
        medium = physical.split(";")[0].strip()                      # drop "; image 13.9 x 9.8 cm"
        medium = re.sub(r"^\d+\s+[\w ]+?\s*:\s*", "", medium)      # "1 print : etching" -> "etching"
        if re.fullmatch(r"\d+\s+\w+", medium):                     # bare "1 print" says nothing
            medium = None
    genres = " ".join(g.get("label", "") for g in w.get("genres") or [])
    return {
        "id": f"wellcome:{w['id']}",
        "source": "wellcome",
        "source_id": w["id"],
        "source_url": f"https://wellcomecollection.org/works/{w['id']}",
        "license": WELLCOME_LICENSES[loc["license"]["id"]],
        "title": clean(w.get("title")) or "Untitled",
        "artist": clean(_wellcome_name(((primary or {}).get("agent") or {}).get("label"))),
        "date_text": clean(date_text),
        "year_start": first_year(date_text),
        "medium": medium or None,
        "classification": normalize_category(genres, physical, (w.get("workType") or {}).get("label")),
        "thumb_url": thumb,
        "image_url": image,
        "colors": None,
    }


# --------------------------------------------------------------------------- Rijksmuseum
# Linked Art search API (no key). Search returns object ids only; each object is
# fetched for its metadata and image licence. Images of works still in copyright
# are marked "Copyright" and skipped. Searches are split by type and century so a
# capped import mixes paintings, drawings, prints and photographs.

RIJKS_SEARCH = "https://data.rijksmuseum.nl/search/collection"
RIJKS_EN = "http://vocab.getty.edu/aat/300388277"
RIJKS_QUERIES = [  # (share of the limit, type, creationDate wildcards)
    (0.35, "painting", [None]),
    (0.25, "drawing", ["15*", "16*", "17*", "18*"]),
    (0.25, "print", ["15*", "16*", "17*", "18*"]),
    (0.15, "photograph", ["18*", "190*", "191*"]),
]


def rijks_ids(type_: str, date: str | None) -> Iterator[list[str]]:
    params = {"type": type_, "imageAvailable": "true"}
    if date:
        params["creationDate"] = date
    url = f"{RIJKS_SEARCH}?{urllib.parse.urlencode(params)}"
    while url:
        resp = http("GET", url, headers={"Accept": "application/ld+json"})
        ids = [i["id"] for i in resp.get("orderedItems") or []]
        if not ids:
            return
        yield ids
        url = (resp.get("next") or {}).get("id")


def rijks_object(obj_id: str) -> dict | None:
    try:
        return http("GET", obj_id, headers={"Accept": "application/ld+json"}, retries=3)
    except RuntimeError as e:
        print(f"  skip {obj_id}: {e}", file=sys.stderr)
        return None


def fetch_rijks(limit: int) -> Iterator[dict]:
    seen: set[str] = set()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for share, type_, dates in RIJKS_QUERIES:
            cap, got = round(limit * share), 0
            for ids in interleave(*(rijks_ids(type_, d) for d in dates)):
                ids = [i for i in ids if i not in seen]
                seen.update(ids)
                for obj in pool.map(rijks_object, ids):
                    item = normalize_rijks(obj, type_) if obj else None
                    if item:
                        got += 1
                        yield item
                        if got >= cap:
                            break
                if got >= cap:
                    break
            print(f"  rijks {type_}: {got}")


def _lang(entry: dict) -> str | None:
    return _one(entry.get("language")).get("id")


def _en_first(entries: list[dict]) -> str | None:
    texts = [(e.get("content"), _lang(e)) for e in _many(entries) if isinstance(e.get("content"), str)]
    for text, lang in texts:
        if lang == RIJKS_EN:
            return text
    return texts[0][0] if texts else None


def _notation_en(entries: list[dict]) -> list[str]:
    out = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        for n in e.get("notation") or []:
            if isinstance(n, dict) and n.get("@language") == "en" and n.get("@value"):
                value = re.sub(r"\s*\([^)]*\)", "", n["@value"]).strip()  # "oil paint (paint)" -> "oil paint"
                if value and value not in out:
                    out.append(value)
    return out


RIJKS_ROLES = {"printmaker", "painter", "draughtsman", "draftsman", "photographer", "publisher",
               "maker", "artist", "sculptor", "engraver", "etcher", "designer", "printer", "vendor"}


def _one(x) -> dict:
    """Linked Art fields may be a dict or a list of dicts."""
    if isinstance(x, list):
        x = x[0] if x else {}
    return x if isinstance(x, dict) else {}


def _many(x) -> list[dict]:
    if isinstance(x, dict):
        return [x]
    return [e for e in x or [] if isinstance(e, dict)]


def normalize_rijks(o: dict, type_: str) -> dict | None:
    try:
        return _normalize_rijks(o, type_)
    except Exception as e:  # odd records shouldn't stop a long import
        print(f"  skip {o.get('id')}: {type(e).__name__}: {e}", file=sys.stderr)
        return None


def _normalize_rijks(o: dict, type_: str) -> dict | None:
    image_base, is_public_domain, page = None, False, None
    for so in _many(o.get("subject_of")):
        for do in _many(so.get("digitally_carried_by")):
            points = [a.get("id", "") for a in _many(do.get("access_point"))]
            for ap in points:
                if "iiif.micr.io" in ap:
                    image_base = ap.split("/full/")[0]
                    is_public_domain = any("publicdomain" in str(r.get("content", ""))
                                           for r in _many(do.get("referred_to_by")))
                elif "rijksmuseum.nl" in ap and "/collectie/object/" in ap:
                    page = ap.replace("/nl/collectie/object/", "/en/collection/object/")
    if not image_base or not is_public_domain:
        return None

    names = [i for i in _many(o.get("identified_by")) if i.get("type") == "Name"]
    object_number = next((i.get("content") for i in _many(o.get("identified_by"))
                          if i.get("type") == "Identifier"), None)
    produced = _one(o.get("produced_by"))
    maker = _en_first(_many(produced.get("referred_to_by")))
    if maker:
        maker = re.sub(r"\s*\([^)]*\)\s*$", "", maker)  # drop "(signed by artist)" etc.
    timespan = _one(produced.get("timespan"))
    date_text = _en_first(_many(timespan.get("identified_by")))
    techniques = _notation_en(_many(produced.get("technique")))
    for part in _many(produced.get("part")):
        techniques += [t for t in _notation_en(_many(part.get("technique"))) if t not in techniques]
    materials = _notation_en(_many(o.get("made_of")))
    medium = ", ".join(t for t in techniques
                       if t.lower() not in RIJKS_ROLES and not t.lower().startswith("after "))
    if materials:
        medium = f"{medium} on {', '.join(materials)}" if medium else ", ".join(materials)
    thumb, image = iiif_sizes(image_base)
    obj_id = o["id"].rsplit("/", 1)[-1]
    return {
        "id": f"rijks:{obj_id}",
        "source": "rijks",
        "source_id": obj_id,
        "source_url": page or (f"https://www.rijksmuseum.nl/en/collection/{object_number}" if object_number else o["id"]),
        "license": "PDM-1.0",
        "title": clean(_en_first(names)) or "Untitled",
        "artist": clean(maker),
        "date_text": clean(date_text),
        "year_start": first_year((timespan.get("begin_of_the_begin") or "")[:4], date_text),
        "medium": clean(medium),
        "classification": normalize_category(type_, medium),
        "thumb_url": thumb,
        "image_url": image,
        "colors": None,
    }


# --------------------------------------------------------------------------- Library of Congress
# Not everything at LoC is public domain, so we only take collections that LoC
# lists as "No known restrictions on publication". Pages are interleaved across
# collections so a capped import samples each of them.

LOC_COLLECTIONS = {  # slug: (category, medium) -- LoC's own format field is just "photo, print, drawing"
    "japanese-fine-prints-pre-1915": ("print", "woodblock print"),
    "works-progress-administration-posters": ("poster", "poster"),
    "baseball-cards": ("print", "baseball card, chromolithograph"),
    "prokudin-gorskii": ("photograph", "color photograph, three-color process"),
    "fsa-owi-color-photographs": ("photograph", "color photograph"),
    "photochrom-prints": ("photograph", "photochrom print"),
    "detroit-publishing-company": ("photograph", "photograph"),
}


def loc_pages(slug: str) -> Iterator[list[dict]]:
    page, failures = 1, 0
    while True:
        qs = urllib.parse.urlencode({"fo": "json", "c": 100, "sp": page, "fa": "online-format:image"})
        try:
            resp = http("GET", f"https://www.loc.gov/collections/{slug}/?{qs}", retries=6)
        except RuntimeError as e:  # one bad page shouldn't end a 45-minute import
            failures += 1
            print(f"  loc {slug} page {page} skipped: {str(e)[:120]}", file=sys.stderr)
            if failures >= 5:
                return
            page += 1
            time.sleep(30)
            continue
        rows = resp.get("results") or []
        if not rows:
            return
        yield [(slug, r) for r in rows]
        if not (resp.get("pagination") or {}).get("next"):
            return
        page += 1
        time.sleep(1.5)  # LoC rate limits bursts on collection endpoints


def fetch_loc(limit: int) -> Iterator[dict]:
    got, seen = 0, set()
    for rows in interleave(*(loc_pages(slug) for slug in LOC_COLLECTIONS)):
        for slug, r in rows:
            item = normalize_loc(r, *LOC_COLLECTIONS[slug])
            if item and item["id"] not in seen:
                seen.add(item["id"])
                got += 1
                yield item
                if got >= limit:
                    return


def _loc_sized(urls: list[str]) -> list[tuple[int, str]]:
    out = []
    for u in urls or []:
        base, _, frag = u.partition("#")
        h = re.search(r"h=(\d+)", frag)
        if base.endswith((".jpg", ".jpeg", ".png")):
            out.append((int(h.group(1)) if h else 0, base))
    return sorted(out)


def _loc_name(name: str | None) -> str | None:
    """LoC search results lower-case names: 'delano, jack' -> 'Jack Delano'."""
    if not name:
        return None
    parts = [p.strip() for p in name.split(",")]
    if len(parts) == 2 and all(parts) and not re.search(r"\d", name):
        name = f"{parts[1]} {parts[0]}"
    return name.title() if name.islower() else name


def normalize_loc(r: dict, category: str, medium: str) -> dict | None:
    sized = _loc_sized(r.get("image_url"))
    if not sized or r.get("access_restricted"):
        return None
    thumb = next((u for h, u in sized if h >= 300), sized[-1][1])
    image = sized[-1][1]
    url = (r.get("id") or r.get("url") or "").replace("http://", "https://")
    m = re.search(r"/item/([^/]+)/?", url)
    if not m:
        return None
    date = r.get("date")
    contributors = r.get("contributor") or []
    return {
        "id": f"loc:{m.group(1)}",
        "source": "loc",
        "source_id": m.group(1),
        "source_url": url,
        "license": "NKR",  # LoC: "No known restrictions on publication"
        "title": clean(r.get("title")) or "Untitled",
        "artist": clean(_loc_name(contributors[0] if contributors else None)),
        "date_text": clean(date[:4] if date and re.match(r"\d{4}-01-01", date) else date),
        "year_start": first_year(date),
        "medium": medium,
        "classification": category,
        "thumb_url": thumb,
        "image_url": image,
        "colors": None,
    }


# --------------------------------------------------------------------------- Typography (Internet Archive)
# Type specimen books scanned on the Internet Archive, starting with the American
# Type Founders catalogues listed at https://luc.devroye.org/fonts-73416.html.
# Each page becomes one item. Page images come from the Archive's IIIF server;
# the page's OCR text goes into `description` so typeface names are searchable.

TYPE_BOOKS = [  # (Internet Archive identifier, short title, publisher)
    ("ATF1893ClevelandSpecimen", "Catalogue and Price List (Cleveland Type Foundry)", "American Type Founders"),
    ("pacificcoastblue00amerrich", "Pacific Coast Blue Book", "American Type Founders"),
    ("specimensoftypeb00amer", "Specimens of Type, Borders, Ornaments", "American Type Founders"),
    ("ATF1898DeskBook", "Desk Book of Type Specimens", "American Type Founders"),
    ("deskbookoftypesp00amer", "Desk Book of Type Specimens", "American Type Founders"),
    ("specimensofborde00ameriala", "Specimens of Borders and Ornaments", "American Type Founders"),
    ("americanlinetyp00compgoog", "American Line Type Book", "American Type Founders"),
    ("bookoftypespecim00barnrich", "Book of Type Specimens", "Barnhart Bros. & Spindler"),
    ("ATF1909Supplement", "Supplement to the American Line Type Book", "American Type Founders"),
    ("ATF1911SupplementNo2NYPL", "Supplement No. 2 to the American Line Type Book", "American Type Founders"),
    ("americanspecimen00amerrich", "American Specimen Book of Type Styles", "American Type Founders"),
    ("ATFBookOfAmericanTypes1934", "Book of American Types", "American Type Founders"),
    ("ATFSupplementBookOfAmericanTypes1941", "Supplement to the Book of American Types", "American Type Founders"),
    ("ATF1950DescriptivePriceList", "Foundry Type Descriptive Price List", "American Type Founders"),
    ("ATFDescriptiveIndex1953", "Descriptive Index: ATF Foundry Type", "American Type Founders"),
    ("ATFHandyTypeIndexTY138", "Handy Type Index", "American Type Founders"),
    ("ATFHandyTypeIndexTY154_1969try2", "Handy Type Index", "American Type Founders"),
    ("ATFHandyTypeIndexForm1010Rev1976", "Handy Type Index", "American Type Founders"),
    # Found by searching archive.org (Dec 2026). Rights checked: pre-1931, or no
    # copyright notice in the scan and no renewal in the CCE renewal records.
    ("CentralBoston1892Specimen", "Popular Designs for Artistic Printers", "Central and Boston Type Foundries"),
    ("specimensofprint00amerrich", "Specimens of Printing Types", "American Type Founders"),
    ("cu31924014559730", "Handy Specimen Book", "American Type Founders"),
    ("deskbookoftypesp01amer", "Desk Book of Type Specimens, Vol. 1", "American Type Founders"),
    ("deskbookoftypesp02amer", "Desk Book of Type Specimens, Vol. 2", "American Type Founders"),
    ("specimensandpri00incgoog", "Specimens and Price List of Brass Type", "American Type Founders"),
    ("supplementarycat00daysrich", "Supplementary Catalogue: New Type Faces", "American Type Founders"),
    ("specimenbookcata00amer", "Specimen Book and Catalogue", "American Type Founders"),
    ("atf1941ntf", "New Type Faces", "American Type Founders"),
    ("OrnamentsTypecastByATF1944", "Ornaments Typecast by ATF", "American Type Founders"),
    ("ATF1950HandypacksTry3", "ATF Handypacks", "American Type Founders"),
    ("ATFSectionAScriptFaces", "Script and Semiscript Faces", "American Type Founders"),
    ("ATFSectionBPlainDisplayGothics", "Plain Display Gothics", "American Type Founders"),
    ("ATFSectionCSpartanFamily", "Spartan Family", "American Type Founders"),
    ("ATFHandyTypeIndexTY131", "Handy Type Index and Price List", "American Type Founders"),
    ("ATFTypeFacesIndexTY11160M155LC", "Type Faces: Descriptive Index and Price List", "American Type Founders"),
    ("ATFTypographicAccessoriesTY112AWM", "Typographic Accessories", "American Type Founders"),
    ("ATFTypographicAccessoriesTY137c3", "Typographic Accessories", "American Type Founders"),
    ("ATFTypographicAccessoriesTY142", "Typographic Accessories", "American Type Founders"),
    ("ATFHandyTypeIndexTY154", "Handy Type Index", "American Type Founders"),
    ("ATFFoundryUniversDebernyPeignotIP1968", "Foundry Univers", "American Type Founders"),
    # Wood type: large display letters cut in wood for posters and bills.
    ("ldpd_18607454_000", "Specimens of Wood Type, Borders, Rules", "Wm. H. Page & Co."),
    ("ldpd_10147342_000", "Specimens of Chromatic Wood Type", "Wm. H. Page & Co."),
    ("ldpd_12465515_000", "Specimens of Holly Wood Type", "Hamilton & Katz"),
    ("case_wing_Z250_t884", "Tubbs Wood Type", "Tubbs & Co."),
    # Other American foundries: ATF's predecessors (merged in 1892) and rivals.
    ("ldpd_12198261_000", "Specimen of Printing Types and Ornaments", "Baltimore Type Foundry"),
    ("condensedspecime00bost", "Condensed Specimen Book", "Boston Type Foundry"),
    ("bub_gb_JfRBAAAAYAAJ", "Specimen and Price-List", "Cincinnati Type Foundry"),
    ("printershandyboo00mack", "The Printers' Handy Book of Specimens", "MacKellar, Smiths & Jordan"),
    ("specimensofprint00geor", "Specimens of Printing Types", "George Bruce's Son & Co."),
    ("cu31924032183760", "Eleventh Book of Specimens", "MacKellar, Smiths & Jordan"),
    ("specimenbookfrom00unse", "Specimen Book", "Boston Type Foundry"),
    ("convenientbookof00allirich", "Convenient Book of Specimens", "Allison & Smith (Franklin Type Foundry)"),
    ("specimenofprinti00lind", "Specimen of Printing Types", "Lindsay Type Foundry"),
    ("specimensofprint00mackrich", "Specimens of Printing Types", "MacKellar, Smiths & Jordan"),
    ("specimenbookcata00inlauoft", "Specimen Book and Catalog", "Inland Type Foundry"),
    ("abridgedspecimen00keysrich", "Abridged Specimen Book", "Keystone Type Foundry"),
    # American books added 2026-12-04 (found by searching the Archive for specimen books).
    ("specimenofprinti00binnrich", "Specimen of Printing Types", "Binny & Ronaldson, Philadelphia"),
    ("bub_gb_C41QAAAAYAAJ", "Specimen of Printing Types and Ornaments", "George Bruce & Co., New York"),
    ("specimensofprint00bruc", "Specimens of Printing Types", "George Bruce & Co., New York"),
    ("bub_gb_sPFBAAAAYAAJ", "Abridged Specimen of Printing Types", "Bruce's New York Type Foundry"),
    ("cu31924032199238", "Specimen Book", "Farmer, Little & Co., New York"),
    ("abridgedspecimen00adfa", "Abridged Specimen Book", "A. D. Farmer & Son, New York"),
    ("thirdrevisedspec00palmrich", "Third Revised Specimen Book", "Palmer & Rey, San Francisco"),
    ("specimenbookand00frangoog", "Specimen Book and Price List", "Palmer & Rey, San Francisco"),
    ("pricelistprinter00mard", "Price List and Printers' Purchasing Guide", "Marder, Luse & Co., Chicago"),
    ("cataloguebookofs00clevrich", "Catalogue and Book of Specimens", "Cleveland Type Foundry"),
    ("cihm_47491", "Specimens of Printing Types and Ornaments", "Montreal Type Foundry"),
    ("cihm_91523", "Specimens of Printing Types, Plain & Ornamental", "Montreal Type Foundry"),
    ("InlandTypeFoundrySpecimenBookAndCatalog1902", "Specimen Book and Catalog", "Inland Type Foundry"),
    ("monotypespecimen00lansrich", "The Monotype Specimen Book of Type Faces", "Lanston Monotype Machine Company"),
    ("italianoldstylen00roge", "Italian Old Style", "Lanston Monotype Machine Company"),
    ("linotypefaces00mergrich", "Linotype Faces", "Mergenthaler Linotype Company"),
    ("OneLineSpecimensLinotypeFaces", "One-Line Specimens of Linotype Faces", "Mergenthaler Linotype Company"),
    ("cu31924031473725", "Specimen Book of the Norwood Press", "Norwood Press"),
    ("specimenpagesofp00plimrich", "Specimen Pages of Printing Types", "Plimpton Press"),
    ("OldFacesOfRomanAnd", "Old Faces of Roman and Medieval Types", "De Vinne Press"),
    ("newspecimenpages00hunt", "New Specimen Pages of Printing Types", "Hunter, Rose & Co., Toronto"),
    # European books added 2026-12-04. German books of 1920-21 are pre-1931, so public domain in the US.
    ("b30530398", "Proef van Letteren", "Joh. Enschedé en Zonen, Haarlem"),
    ("ldpd_13600570_000", "Épreuves des caractères de la fonderie", "Orell, Gessner, Füssli & Co., Zürich"),
    ("ldpd_15523561_000", "Schriftproben der Didotschen und gewöhnlichen Lettern", "Unger, Berlin"),
    ("21499", "Recueil des divers caractères, signes, fleurons, vignettes", "Fonderie Typographique Royale, Brussels"),
    ("lelivrettypograp00fond", "Le livret typographique", "Fonderie Deberny & Cie, Paris"),
    ("SpecimenOfPrintingTypes", "Specimen of Printing Types", "Henry Caslon, London"),
    ("b2874231x", "Specimen of Printing Types", "Vincent Figgins, London"),
    ("SpecimenOfPlainOrnamentalTypes", "Specimen of Plain & Ornamental Types", "V. & J. Figgins, London"),
    ("McGillLibrary-108933-462", "Gesamt-Probe der Schriftgiesserei", "Julius Klinkhardt, Leipzig"),
    ("McGillLibrary-119216-1497", "Schneidler Werk-Latein und Auszeichnungsschriften", "J. G. Schelter & Giesecke, Leipzig"),
    ("neues-schmuck-material-bruder-butter", "Neues Schmuck-Material", "Schriftguss Bruder Butter, Dresden"),
    # St Bride Library's early type specimens on the Internet Archive (collection early-type-specimens), added 2026-12-04.
    ("6055_20220817", "Typorum et characterum officinae chalcographicae, G.L.F", "Georg Leopold Fuhrmann"),
    ("6048_20220801", "Indice de caratteri, con l'inventori, e nomi di essi esistenti nella stampa Vati", "Stamperia Vaticana"),
    ("5769-1", "Épreuve d'un nouveau caractère pour l'Imprimerie Royale", "Philippe Grandjean"),
    ("22342_202207", "A specimen of the types in J. Moncur's printing house", "J. Moncur"),
    ("5769-2", "Épreuve d'un nouveau caractère pour l'Imprimerie Royale", "Philippe Grandjean"),
    ("20241", "Proeve der drukkerye van Mr. Abraham Elzevier in sign leven drukker van de Unive", "Abraham Elzevier"),
    ("5729_20220627", "Specimens of the ancient Caslon printing types engraved by W. Caslon, 1716", "William Caslon"),
    ("20226-a", "Schrift-probe", "Bernhard Christoph Breitkopf"),
    ("21151", "Épreuve du premier alphabet droit et penché, ornée de quadres et de cartouches", "Louis Luce"),
    ("23106", "[German type specimens]", "Unknown"),
    ("6024_20220803_202208", "Caractères de l'imprimerie", "Pierre Simon Fournier"),
    ("20247", "Versameling van een party curieuse letteren in allerlei soorten", "Rudolph Wetstein"),
    ("20251_202209", "Epreuve de caracteres", "Isaac Enschedé"),
    ("6028_20220810", "Epreuves des caractères de la fonderie de Claude Mozet", "Claude Mozet"),
    ("22241_202209", "Epreuve des caractères", "Isaac and Jean Enschedé"),
    ("6206-1", "Versameling van een party fraaye letteren in veelderhande soorten [...] op de dr", "Meyndert de Winter"),
    ("6206-2", "Proeve van een fraaye boekdrukkery", "Jacobus van Bosvelt"),
    ("20246", "Proef van letteren", "Johannes Enschedé"),
    ("6206-3", "Proeve der drukkerye van A. van Loo", "Adriaan van Loo"),
    ("20240-pdf", "Epreuves des caractères", "Claude Mozet"),
    ("5440_20220803", "Epreuves des caractères de la fonderie", "J.F. Hemery"),
    ("20249", "Proef van letteren", "Johannes Enschedé"),
    ("12585", "Epreuves des caractères", "Guerin, H. L.;Delatour, L. F"),
    ("6206-4", "Proeve der drukkerye van H. Scheurleer", "H. Scheurleer"),
    ("20227_202210", "Epreuve de caractères", "Jacques François Rosart"),
    ("6073_20220627", "A specimen of printing types", "W. Caslon & Son"),
    ("20289-pdf", "A specimen of printing types", "Thomas Cottrell"),
    ("7518_20220627", "A specimen of printing types", "William Caslon"),
    ("20273", "Proef van letteren, bloemen, tekenen en vedere vereischte voor eene drukkery", "Gebroeders Ploos van Amstel"),
    ("19205", "A specimen of the several sorts of printing-types belonging to the University of", "Oxford University Press"),
    ("20229", "Epreuve des caractères", "Jacques François Rosart"),
    ("20248_202208", "Proef van letteren", "Johannes Enschedé"),
    ("22484", "A specimen of the printing types belonging to J. Reid, printer, Edinburgh", "John Reid"),
    ("6266_20220920", "Epreuve des caractères", "Johannes Enschedé"),
    ("20226-b", "Specimen characterum in neo-erecta typorum fusura Posonii apud J. M. Landerer ty", "Joannem Michaelem Landerer"),
    ("23122_202210", "Épreuve des caractères de l'imprimerie de Philippe-Denis Pierres", "Philippe-Denis Pierres"),
    ("33171", "Letter-proef der drukkerye van C. Plaat te Haarlem", "C. Plaat"),
    ("6022_20220920", "Epreuves des caractères", "Louis Vernange"),
    ("20284_202208", "Essai d'une nouvelle typographie, ornée de vignettes, fleurons, trophées, filets", "Louis Luce"),
    ("8564_20220727", "Fregi e majuscole incise e fuse da Giambattista Bodoni direttore della Stamperia", "Giambattista Bodoni"),
    ("31075", "Épreuves des caractères de le fonderie de Joseph Gillé. / Nouveaux fleurons et v", "Joseph Gaspard Gillé"),
    ("31557", "[Specimen of flowers.]", "Joseph Jackson"),
    ("20230", "Schriften, Rösgen oder Zierarten und Linien", "Johann Heinrich Prentzler"),
    ("20253", "Épreuves des caractères de la fonderie de J.L. Joannis", "Jacques Louis Joannis"),
    ("20261_202209", "Epreuves des caractères", "J. L. de Boubers"),
    ("6056_20220803", "Caractères de la fonderie de J. Gillé, graveur et fondeur du Roi pour les caract", "Joseph Gaspard Gillé"),
    ("20235_202209", "Proeve van letteren", "J. de Groot"),
    ("31556_202208", "A catalogue and specimen of sundry printing materials which will be sold by auct", "William Paterson"),
    ("6198_20220920", "Épreuves des caractères de l'imprimerie", "Henry Vaussy"),
    ("5783-pdf", "Epreuve des caractères de la fonderie de Perrenot et fils", "Perrenot et Fils"),
    ("20267", "A specimen of printing types", "Joseph Fry and Sons"),
    ("20298", "A specimen of printing types", "William Caslon"),
    ("20266", "A specimen of printing types", "Joseph Fry and Sons"),
    ("20271", "A specimen of printing types", "Alexander Wilson and Sons"),
    ("20272_202208", "A specimen of the several sorts of printing types belonging to the University", "Oxford University Press"),
    ("6249_20220627", "A specimen of cast ornaments on a new plan", "William Caslon"),
    ("33018-1", "Four type specimens from Edmund Fry and Company, William Caslon, and Charles Whi", "Edmund Fry and Company"),
    ("20292", "A specimen of modern printing types", "Edmund Fry and Company"),
    ("20771_202210", "Manuale tipografico", "Giambattista Bodoni"),
    ("6178_20220802", "Serie di majuscole e caratteri cancellereschi", "Giambattista Bodoni"),
    ("20274", "A specimen of printing types", "Alexander Wilson and Sons"),
    ("20252", "Enchantillons des caracteres de l'Imprimerie Impériale", "Imprimerie Impériale"),
    ("31077", "Epreuves des caractères d'usage ordinaire dans l'imprimerie", "Guillaume Haas"),
    ("20234-1", "Proeve van letteren", "Herdingh en du Mortier"),
    ("31554", "Specimen of printing types", "Vincent Figgins"),
    ("16307", "Saggi dei caratteri, vignette e fregi della nuova fonderia di Antonio Zatta", "Antonio Zatta e Figli"),
    ("20294", "A specimen of printing types / Specimen of metal cast ornaments curiously adjust", "Fry and Steele"),
    ("33018-4", "A specimen of cast ornaments", "William Caslon"),
    ("20234-2", "Proeve van eenige nieuwe schriften", "Gebroeders Ploos van Amstel"),
    ("20236", "A specimen of printing types. / A specimen of cast ornaments", "William Caslon"),
    ("20288_202207", "First part of a specimen of printing types", "S. and C. Stephenson"),
    ("33018-3", "A specimen of printing types", "William Caslon"),
    ("20269", "A catalogue of the stock in trade of the British Letter Foundry, which will be s", "S. and C. Stephenson"),
    ("10627_202207", "Specimens of types", "Fry and Steele"),
    ("1193_20220629", "A specimen of printing types", "Fry, Steele and Company"),
    ("5313_20220628", "A specimen of printing types. / A specimen of cast ornaments", "William Caslon"),
    ("6949_20220704", "A specimen of printing types", "Fry, Steele and Company"),
    ("20295", "A specimen of printing types", "Fry, Steele and Company"),
    ("22701", "[Epreuves des caractères]", "Louis Vernange"),
    ("37051-2", "Épreuves des caractères da la fonderie des frères Levrault à Strasbourg", "Levrault Frères"),
    ("6166-pdf", "[Fragments of specimen books]", "Giambattista Bodoni"),
    ("20239_202207", "[Type specimen book]", "Robert Thorne"),
    ("31553", "Specimen of ornaments", "Fry, Steele and Company"),
    ("37051-1", "Specimen of printing types", "Caslon and Catherwood"),
    ("20277", "Proeve van letteren", "Johannes Enschedé"),
    ("20257-pdf", "Proef van letteren, bloemen, enz. der boekdrukkery", "J. Oomkens"),
    ("14205_202208", "Specimens of oriental types", "Unknown"),
    ("17658", "Epreuves des caractères de la fonderie d'Henri Delemer neveu", "Henri Delemer"),
    ("14680_PDF", "Epreuves des vignettes et fleurons polytypés, gravés sur cuivre en tailles de re", "J. Besnard"),
    ("22229", "A specimen of modern cut printing types", "Alexander Wilson and Sons"),
    ("5769-3", "Épreuve d'un nouveau caractère pour l'Imprimerie Impériale", "Firmin Didot"),
    ("20263_202207", "Specimen of printing types", "William Miller and Company"),
    ("8172_20260205", "Saggio de' caratteri e fregi della tipografia de G.M", "Marenigh, G"),
    ("30890", "Specimen of printing types", "William Miller and Company"),
    ("31573", "Specimen of printing types, by Alexander Wilson & Sons", "Alexander Wilson and Sons"),
    ("21050_202208", "Epreuves de la fonderie de F. G. Levrault", "F. G. Levrault"),
    ("22232_202207", "Specimen of printing types", "Edmund Fry"),
    ("6282_20220802", "A specimen of the printing types of Thomas Rogerson, Manchester", "Thomas Rogerson"),
    ("20300", "Epreuves des caractères, vignettes et polytypages", "Auguste Semen"),
    ("34230", "A specimen of printing types, cast at the letter-foundry of D. and G. Bruce, in", "D. and G. Bruce"),
    ("22214", "Specimens of printing types", "Louis John Pouchée"),
    ("5771_20220804", "Spécimen des caractères, vignettes, armes, trophées et fleurons de l'Imprimerie", "Imprimerie royale"),
    ("6027_20211124", "A specimen of printing types, etc. by Blake, Garnett and Co., successors to Mr W", "Blake, Garnett & Company"),
    ("37953_202603", "New specimen of printing types", "Caslon and Catherwood"),
    ("19505_20211124", "Specimen of printing types", "Caslon and Catherwood"),
    ("20238", "Specimen of printing types", "Vincent Figgins"),
    ("20264", "Thorowgood's new specimen of printing types", "W. Thorowgood and Company"),
    ("21497", "Epreuves des caractères", "C. J. Hartung"),
    ("22222_202208", "Specimen of the last modern cut printing types", "Anthony Bessemer"),
    ("5715_20220803", "Supplément au spécimen des nouveaux caractères de l'imprimerie et de la fonderie", "Pierre and Jules Didot"),
    ("6408-pdf", "A specimen of the printing types in the Fann Street foundry", "W. Thorowgood and Company"),
    ("47468", "Specimen of printing types by William Miller", "William Miller and Company"),
    ("22230", "Specimen of modern printing types", "A. Wilson and Sons"),
    ("5366_20220801", "Reference book of James Hedderwick and Son, exhibiting the various sizes of type", "James Hedderwick and Son"),
    ("20301-pdf", "Epreuves d'une première imprimerie Javanaise", "Johannes Enschedé en Zonen"),
    ("22226", "Specimen of printing types", "Vincent Figgins"),
    ("6339_20220711", "Specimen of modern printing types", "Edmund Fry"),
    ("907_20220818", "Proben aus der Schriftgiesserey", "Koniglichen Ungarischen Universitats Buchdruckerey"),
    ("11136-pdf", "Specimen of printing types", "Caslon, Son, & Livermore"),
    ("20232_202208", "Schriftproben der Buchdruckerey von Carl Wolf", "Carl Wolf"),
    ("20270_202208", "Specimen of the last modern cut printing types", "Anthony Bessemer / J.J. Catherwood"),
    ("21709", "Proeve van letteren", "Johannes Enschedé"),
    ("5987_20220711", "New specimen of printing types from the Fann Street letter foundry, London", "W. Thorowgood and Company"),
    ("6170_20220802", "Proben aus der Schriftgiesserei", "Karl Tauchnitz"),
    ("22212_202206", "Supplement to specimen, 182[6]", "Blake, Garnett & Company"),
    ("22817", "Specimens of the types commonly used in the Temple Printing Office, Bouverie Str", "James Moyes"),
    ("32951", "Specimen of modern printing types by Alexander Wilson and Sons", "Alexander Wilson and Sons"),
    ("20283-pdf", "Abdruck der Schriften in der Buchdruckery des A.E. von Schmid", "Anton Edlen von Schmid"),
    ("22219_202206", "Specimen of printing types", "Blake, Garnett & Company"),
    ("22220_202206", "Supplement to specimen, 182[7]", "Blake, Garnett & Company"),
    ("22223_202111", "Specimen of printing types", "Austin's Imperial Letter Foundry"),
    ("23496", "Specimen of printing types", "Vincent Figgins"),
    ("16583", "Spécimen des caractères de la Fonderie Polyamatype", "Henri Didot, Legrand et Cie"),
    ("22221_202206", "Supplement to specimen, 182[8]", "Blake, Garnett & Company"),
    ("41447", "Spécimen des caractères de la Fonderie de Gando Frères", "Fonderie de Gando Frères"),
    ("43321-pdf", "Specimen of modern printing types by Edmund Fry, Letter Founder to the King, Typ", "Fry, Edmund"),
    ("5988_20220803", "Fonderie de Firmin Didot père et fils", "Firmin Didot"),
    ("6012_20220629", "Specimen of printing types", "Vincent Figgins"),
    ("6128_20220905", "Recueil de vignettes gravées sur bois", "Charles Thompson"),
    ("6129_20220905", "Recueil de vignettes gravées sur bois", "Charles Thompson"),
    ("6405-pdf", "[Specimen book of the Fann Street letter foundry]", "W. Thorowgood and Company"),
    ("6075-pdf", "A specimen of printing types", "O. Wells and Company"),
    ("19233_202206", "Bower and Bacon's improved specimen of printing types", "Bower and Bacon"),
    ("22213", "Specimen of printing types", "Caslon, Son & Livermore"),
    ("22217", "Additions to the specimen of the Fann Street letter foundry", "W. Thorowgood and Company"),
    ("22227", "Select specimen of printing types", "Stephenson, Blake and Company"),
    ("22228", "A specimen of book and newspaper printing types", "Hugh Hughes"),
    ("2743-pdf_202409", "[Specimen of printing types]", "Caslon & Livermore"),
    ("31078", "Caractères gravés et fondus par Molé jeune", "Joseph Molé"),
    ("31091", "A specimen of the types used by B. Bensley, printer", "Benjamin Bensley"),
    ("62241", "Specimen of printing types by Caslon & Livermore, letter-founders, Chiswell Stre", "Caslon & Livermore"),
    ("6235_20211124", "Specimen of printing types", "Anthony Bessemer"),
    ("20226-c", "Schriftproben der Hof-Buchdruckerei", "C. Macklot"),
    ("31151_202208", "[Specimens of printing types]", "Charles Whittingham"),
    # More IA books (added 2026-12-05; see HANDOFF). Ids also in review/more_books.txt.
    ('McGillLibrary-rbsc_caslon-william-speciman-colgate3-C377C377S51734-17593', 'A specimen', 'William Caslon'),
    ('bub_gb_4-pbAAAAQAAJ', 'A specimen of printing types', 'Bell & Stephenson'),
    ('ldpd_13098084_000', 'Specimens of printing types', 'William Caslon III'),
    ('31383041405831', 'A specimen of printing types', 'Fry and Steele'),
    ('bim_eighteenth-century_a-specimen-of-printing-t_caslon-william-third-o_1795', 'A specimen of printing types', 'William Caslon III'),
    ('ldpd_13600575_000', 'Schriftprobe der Göpferdtschen Officin', 'Göpferdtsche Officin, Jena'),
    ('ldpd_11520007_000', 'A specimen of the improved types of G.F. Harris', 'G. F. Harris, Liverpool'),
    ('gri_33125012250623', 'Recueil des divers caractères, vignettes et ornemens', 'Joseph-Gaspard Gillé, Paris'),
    ('31572-pdf', "Fry and Steele's specimen of printing types", 'Fry, Steele and Company'),
    ('10727614bsb', "Schriftproben der J. C. v. Seidel'schen Buchdruckerei", 'J. C. v. Seidel, Sulzbach'),
    ('b29302870', 'Specimen of printing types', 'Stewart & Hutchison, Glasgow'),
    ('McGillLibrary-rbsc_specimen_printing_types_lovell-gibson_Colgate3L68L68S631846-20940', 'Specimen of printing types and ornaments', 'Lovell and Gibson, Toronto'),
    ('SocieteTypographiqueBelge1846', 'Spécimen des caractères, lettres de fantaisie, vignettes', 'Société Typographique Belge'),
    ('notenundschriftp00cgro', "Noten- und Schriftproben der Röder'schen Officin", 'C. G. Röder, Leipzig'),
    ('rspecimens00rand', 'R & A specimens', 'Rand, Avery & Co., Boston'),
    ('McGillLibrary-rbsc_specimens-printing-types-ornamental_folioColgate3M668M6S61865-20939', 'Specimens of printing types plain & ornamental', 'Montreal Type Foundry'),
    ('selectionsfromsp00fann', 'Selections from the specimen book of the Fann Street Foundry', 'Reed and Fox, London'),
    ('specimensinprint02fran', 'Specimens in the printing office of Francis Hart & Co.', 'Francis Hart & Co., New York'),
    ('ldpd_19766336_000', 'Barnāmij al-ḥurūf (specimen of types)', 'al-Maṭbaʻah al-Adabīyah, Beirut'),
    ('specimensoftypei00swgr', "Specimens of type in use by S.W. Green's Son", "S. W. Green's Son, New York"),
    ('specimensoftypef00john', 'Specimens of type faces, stock cuts, initials', 'John Polhemus Printing Company'),
    ('hauptprobeingedr00baue', 'Hauptprobe in gedrängter Form', 'Bauersche Giesserei, Frankfurt'),
    ('typographicspec00cogoog', 'Typographic specimens', 'Farmer, Little & Co., New York'),
    ('typespecimens00kehl', 'Type specimens', 'Kehl & Brame'),
    ('behrensantiquaun00behr', 'Behrens-Antiqua und Schmuck', 'Gebr. Klingspor, Offenbach'),
    ('typesofdevinnepr00devirich', 'Types of the De Vinne Press', 'De Vinne Press'),
    ('specimensofpoint00step', 'Specimens of point line type', 'Stephenson, Blake & Co., Sheffield'),
    ('spcimendescaract00johe', 'Spécimen des caractères de la fonderie normale', 'Fonderie normale, Brussels'),
    ('newspaperheadin00compgoog', 'Newspaper headings composed direct from the keyboard', 'Mergenthaler Linotype Company'),
    ('printingtypespec00millrich', 'Printing type specimens', 'Miller & Richard, Edinburgh'),
    ('McGillLibrary-rbsc_broadside-frederic-goudy_elfColgate3M36G68B71921-20497', 'A broadside showing types designed by Frederic W. Goudy', 'Frederic W. Goudy'),
    ('bauersche-giesserei-1923', 'Hauptprobe in gedrängter Form', 'Bauersche Giesserei, Frankfurt'),
    ('nybc210956', 'Berthold: Schriftgiesserei und Messinglinienfabrik (Yiddish)', 'H. Berthold AG, Berlin'),
    ('specimenoftypefa01unse', 'Specimen of type faces', 'Farm and Trades School Press, Boston'),
    ('b1860921', 'Bodoni: Schriften', 'Bauersche Giesserei, Frankfurt'),
    # reportonlegaled00educgoog (catalogued on IA as "Fred Farrar's type book") was dropped: the scan is an 1893 report on legal education.
    ('McGillLibrary-rbsc_fournier-specimen_colgate-III-monotype-19142', 'Fournier, a specimen of a classic old face', 'Lanston Monotype Corporation'),
    # Fourth IA batch (2026-12-07), codes N01–N23 in importer/review/new_books.txt.
    ('bub_gb_6_ZPPRsYGnwC', 'Saggio dei nuovi caratteri', 'Tipografia Paroni'),
    ('bub_gb_DFJFNmN7TToC', 'Saggio dei caratteri esistenti nella stamperia', 'Niccolò Conti, Florence'),
    ('bub_gb_dM_06KiC1SYC', 'Saggio di caratteri, ornati, e vignette', 'Carlo Cataneo'),
    ('TO0E061566', 'Saggio di caratteri', 'Fonderia Reale, Turin'),
    ('bub_gb_q9XS5uqfmaEC', 'Saggio dei caratteri, fregi, ed altri ornamenti tipografici', 'Francesco Cartallier, Padua'),
    ('b29312942', 'Saggio di caratteri e fregi', 'Giuseppe Antonelli, Venice'),
    ('bub_gb_0yhZN4ALPQ0C', 'Saggio di nuovi caratteri', 'Francesco Solazzo e compagni'),
    ('bub_gb_NdVBRQVdtRgC', 'Saggio di caratteri e fregi', 'Stamperia G. Reali'),
    ('TO00772949', 'Campionario: caratteri e fregi', 'Tipografia Priulla, Palermo'),
    ('bub_gb_FA8_AAAAcAAJ', 'Proben von Buchdruck-Lettern', 'R. Decker, Berlin'),
    ('bub_gb_OkU-AAAAcAAJ', 'Schriftgiesserei, Schriftschneiderei und Graviranstalt', 'Eduard Haenel, Berlin'),
    ('bub_gb_SUU-AAAAcAAJ', 'Neue Polytypen', 'Eduard Haenel, Berlin'),
    ('schriftproben00benj', 'Schrift-Proben', 'Benjamin Krebs Nachfolger, Frankfurt'),
    ('neuheiten-haassche-schriftgiesserei', 'Neuheiten', 'Haassche Schriftgiesserei, Münchenstein'),
    ('specimendescarac00johe', 'Specimen des caractères de la fonderie de N. P. Gando', 'Joh. Enschedé en Zonen, Haarlem'),
    ('WarneryFreresDigney1875SpecimenNYP', 'Specimen', 'Fonderie Warnery Frères, Paris'),
    ('bub_gb_tZSwzg6-nnsC', 'The Specimen Book of Types', 'Austin Letter Foundry, London'),
    ('specimenssomepr00pardgoog', 'Specimens of some of the printing types for book-work', 'Reed and Pardon, London'),
    ('specimensprinti00ltdgoog', 'Specimens of printing types, Michaelmas 1883', 'A. R. Mowbray & Co., Oxford'),
    ('specimenscontain00bost', 'Specimens', 'Boston Type and Stereotype Foundry'),
    ('ldpd_17347909_000', 'Catalogue of printing types for amateur printers', 'New England Type Foundry, Boston'),
    # bub_gb_-PdBAAAAYAAJ (Bruce, c. 1870) left out: same plates as bub_gb_sPFBAAAAYAAJ (111 of 248 pages match).
    ('specimenbookofel00paci', 'Specimen book of electrotypes', 'Pacific Press Publishing Co., Oakland'),
    ('seibundo1903specimen', 'Type specimens (活版見本帖)', 'Seibundo, Tokyo'),
    # Fifth IA batch (2026-12-11), codes F01–F09 in this order. Left out of the 13 candidates:
    # tdl.31401-a-specimen-of-printing-types (catalogued as Tamil; the scan is Caslon's 1796 specimen, already in),
    # cihm_80801 (catalogued as Toronto Type Foundry brass type; the film is a 1901 Laval University guide),
    # dli.bengal.10689.13643 (Archive's image server returns blank pages), gri_33125009575107 (same Goudy
    # booklet as italianoldstylen00roge).
    ('bim_eighteenth-century_a-specimen-of-some-of-th_hay-w-william_1780', 'A specimen of some of the printing types', 'W. Hay, printer, London'),
    ('bim_eighteenth-century_a-specimen-of-some-of-th_alexander-wilson-and-son_1772', 'A specimen of some of the printing types', 'Alexander Wilson and Sons, St Andrews'),
    ('McGillLibrary-rbsc_typographic-speciman-william-caxton_elfColgate6J646T551826-20498', 'Typographic specimen to the memory of William Caxton', 'J. Johnson, Apollo Press, London'),
    ('gri_33125013896069', 'Caratteri stranieri', 'Antonio Rodi'),
    ('haddons-types-and-borders', "Haddon's Types and Borders", 'John Haddon & Co., London'),
    ('specimenbookcata00inla', 'Specimen Book and Catalog', 'Inland Type Foundry'),
    ('33018-2', 'A specimen of the Hebrew printing types', 'James Lister, London'),
    ('nuernberger-rettig-specimen-book', 'Specimen Book of Universal Type Caster Faces', 'Universal Type-Making Machine Co., Chicago'),
    ('McGillLibrary-rbsc_hints-decorative-printing_colgate9S28P731823-17631', 'Practical hints on decorative printing', 'William Savage'),
]
FIFTH_IA_BOOKS = tuple(b for b, _, _ in TYPE_BOOKS[-9:])
# Books whose OCR gives no usable face names (the Universal book heads every page "Universal Type-Maker").
NO_FACE_TITLES = {"nuernberger-rettig-specimen-book"}
NEW_IA_COLLECTION = {
    **{i: "european" for i in ("bub_gb_6_ZPPRsYGnwC", "bub_gb_DFJFNmN7TToC", "bub_gb_dM_06KiC1SYC", "TO0E061566",
                               "bub_gb_q9XS5uqfmaEC", "b29312942", "bub_gb_0yhZN4ALPQ0C", "bub_gb_NdVBRQVdtRgC",
                               "TO00772949", "bub_gb_FA8_AAAAcAAJ", "bub_gb_OkU-AAAAcAAJ", "bub_gb_SUU-AAAAcAAJ",
                               "schriftproben00benj", "neuheiten-haassche-schriftgiesserei", "specimendescarac00johe",
                               "WarneryFreresDigney1875SpecimenNYP", "bub_gb_tZSwzg6-nnsC", "specimenssomepr00pardgoog",
                               "specimensprinti00ltdgoog")},
    **{i: "foundries" for i in ("specimenscontain00bost", "ldpd_17347909_000")},
    **{i: "printers" for i in ("specimenbookofel00paci", "seibundo1903specimen")},
}
EUROPEAN_IA_BOOKS = ("b30530398", "ldpd_13600570_000", "ldpd_15523561_000", "21499", "lelivrettypograp00fond",
                     "SpecimenOfPrintingTypes", "b2874231x", "SpecimenOfPlainOrnamentalTypes",
                     "McGillLibrary-108933-462", "McGillLibrary-119216-1497", "neues-schmuck-material-bruder-butter")
ST_BRIDE_BOOKS = tuple("6055_20220817,6048_20220801,5769-1,22342_202207,5769-2,20241,5729_20220627,20226-a,21151,23106,6024_20220803_202208,20247,20251_202209,6028_20220810,22241_202209,6206-1,6206-2,20246,6206-3,20240-pdf,5440_20220803,20249,12585,6206-4,20227_202210,6073_20220627,20289-pdf,7518_20220627,20273,19205,20229,20248_202208,22484,6266_20220920,20226-b,23122_202210,33171,6022_20220920,20284_202208,8564_20220727,31075,31557,20230,20253,20261_202209,6056_20220803,20235_202209,31556_202208,6198_20220920,5783-pdf,20267,20298,20266,20271,20272_202208,6249_20220627,33018-1,20292,20771_202210,6178_20220802,20274,20252,31077,20234-1,31554,16307,20294,33018-4,20234-2,20236,20288_202207,33018-3,20269,10627_202207,1193_20220629,5313_20220628,6949_20220704,20295,22701,37051-2,6166-pdf,20239_202207,31553,37051-1,20277,20257-pdf,14205_202208,17658,14680_PDF,22229,5769-3,20263_202207,8172_20260205,30890,31573,21050_202208,22232_202207,6282_20220802,20300,34230,22214,5771_20220804,6027_20211124,37953_202603,19505_20211124,20238,20264,21497,22222_202208,5715_20220803,6408-pdf,47468,22230,5366_20220801,20301-pdf,22226,6339_20220711,907_20220818,11136-pdf,20232_202208,20270_202208,21709,5987_20220711,6170_20220802,22212_202206,22817,32951,20283-pdf,22219_202206,22220_202206,22223_202111,23496,16583,22221_202206,41447,43321-pdf,5988_20220803,6012_20220629,6128_20220905,6129_20220905,6405-pdf,6075-pdf,19233_202206,22213,22217,22227,22228,2743-pdf_202409,31078,31091,62241,6235_20211124,20226-c,31151_202208".split(","))
MORE_IA_COLLECTION = {
    'McGillLibrary-rbsc_caslon-william-speciman-colgate3-C377C377S51734-17593': 'european',
    'bub_gb_4-pbAAAAQAAJ': 'european',
    'ldpd_13098084_000': 'european',
    '31383041405831': 'european',
    'bim_eighteenth-century_a-specimen-of-printing-t_caslon-william-third-o_1795': 'european',
    'ldpd_13600575_000': 'european',
    'ldpd_11520007_000': 'european',
    'gri_33125012250623': 'european',
    '31572-pdf': 'european',
    '10727614bsb': 'european',
    'b29302870': 'european',
    'McGillLibrary-rbsc_specimen_printing_types_lovell-gibson_Colgate3L68L68S631846-20940': 'printers',
    'SocieteTypographiqueBelge1846': 'european',
    'notenundschriftp00cgro': 'european',
    'rspecimens00rand': 'printers',
    'McGillLibrary-rbsc_specimens-printing-types-ornamental_folioColgate3M668M6S61865-20939': 'foundries',
    'selectionsfromsp00fann': 'european',
    'specimensinprint02fran': 'printers',
    'ldpd_19766336_000': 'printers',
    'specimensoftypei00swgr': 'printers',
    'specimensoftypef00john': 'printers',
    'hauptprobeingedr00baue': 'european',
    'typographicspec00cogoog': 'foundries',
    'typespecimens00kehl': 'printers',
    'behrensantiquaun00behr': 'european',
    'typesofdevinnepr00devirich': 'printers',
    'specimensofpoint00step': 'european',
    'spcimendescaract00johe': 'european',
    'newspaperheadin00compgoog': 'linotype',
    'printingtypespec00millrich': 'european',
    'McGillLibrary-rbsc_broadside-frederic-goudy_elfColgate3M36G68B71921-20497': 'printers',
    'bauersche-giesserei-1923': 'european',
    'nybc210956': 'european',
    'specimenoftypefa01unse': 'printers',
    'b1860921': 'european',
    'McGillLibrary-rbsc_fournier-specimen_colgate-III-monotype-19142': 'linotype',
}
# Which collection each book belongs to (shown as a filter); anything not
# listed is "atf".
TYPE_COLLECTIONS = {"atf": "American Type Founders", "wood": "Wood type", "foundries": "Other American foundries",
                    "linotype": "Linotype", "printers": "Printers' type books", "european": "European foundries & printers"}
BOOK_COLLECTION = {
    **{i: "wood" for i in ("ldpd_18607454_000", "ldpd_10147342_000", "ldpd_12465515_000", "case_wing_Z250_t884")},
    **{i: "foundries" for i in (
        "ldpd_12198261_000", "condensedspecime00bost", "bub_gb_JfRBAAAAYAAJ", "printershandyboo00mack",
        "specimensofprint00geor", "cu31924032183760", "specimenbookfrom00unse", "convenientbookof00allirich",
        "specimenofprinti00lind", "specimensofprint00mackrich", "specimenbookcata00inlauoft",
        "abridgedspecimen00keysrich", "bookoftypespecim00barnrich", "CentralBoston1892Specimen",
        "specimenofprinti00binnrich", "bub_gb_C41QAAAAYAAJ", "specimensofprint00bruc", "bub_gb_sPFBAAAAYAAJ",
        "cu31924032199238", "abridgedspecimen00adfa", "thirdrevisedspec00palmrich", "specimenbookand00frangoog",
        "pricelistprinter00mard", "cataloguebookofs00clevrich", "cihm_47491", "cihm_91523",
        "InlandTypeFoundrySpecimenBookAndCatalog1902", "monotypespecimen00lansrich", "italianoldstylen00roge")},
    **{i: "linotype" for i in ("linotypefaces00mergrich", "OneLineSpecimensLinotypeFaces")},
    **{i: "printers" for i in ("cu31924031473725", "specimenpagesofp00plimrich", "OldFacesOfRomanAnd",
                               "newspecimenpages00hunt")},
    **{i: "european" for i in EUROPEAN_IA_BOOKS},
    **{i: "european" for i in ST_BRIDE_BOOKS},
    **MORE_IA_COLLECTION,
    **NEW_IA_COLLECTION,
    **{i: "european" for i in FIFTH_IA_BOOKS[:5] + FIFTH_IA_BOOKS[6:7]},
    **{i: "foundries" for i in FIFTH_IA_BOOKS[5:6] + FIFTH_IA_BOOKS[7:8]},
    FIFTH_IA_BOOKS[8]: "printers",
}
# Type specimen books scanned by the Library of Congress (found by searching
# loc.gov/books, Dec 2026). Books already imported from the Internet Archive are
# left out. All are pre-1931, or US Government Printing Office works (never
# copyrighted). (LoC item id, short title, publisher, collection, (year, date) or None)
# Volumes that aren't specimens: Fournier's Manuel typographique vol. 1 is his
# treatise on punch-cutting and casting (the specimens are in vol. 2).
LOC_SKIP_VOLUMES = {("06018136", 1)}
LOC_TYPE_BOOKS = [
    # European foundries and printers, 1742-1913
    ("67047794", "Épreuves générales des caractères", "Claude Lamesle, Paris", "european", None),
    ("49036654", "Modèles des caractères de l'imprimerie", "Pierre-Simon Fournier, Paris", "european", None),
    ("67047798", "Les caractères de l'imprimerie", "Pierre-Simon Fournier, Paris", "european", None),
    ("06018136", "Manuel typographique", "Pierre-Simon Fournier, Paris", "european", None),
    ("49036655", "Essai d'une nouvelle typographie", "Louis Luce, Paris", "european", None),
    ("65059804", "Les caractères et les vignettes de la fonderie", "Louis Delacolonge, Lyon", "european", None),
    ("65058941", "Pel battesimo di S.A.R. Lodovico", "Giambattista Bodoni, Parma", "european", None),
    ("65059025", "Épreuves des caractères de la fonderie", "F. G. Levrault, Strasbourg", "european", None),
    ("26017331", "Muestras de los punzones y matrices", "Imprenta Real, Madrid", "european", None),
    ("2021659720", "Spécimen des caractères", "Firmin Didot, Jules Didot et Molé, Paris", "european", None),
    ("41030868", "Oratio Dominica in 150 languages", "Imprimerie Impériale, Paris", "european", None),
    ("2021659719", "Caractères d'écriture de la fonderie", "Léger, Paris", "european", None),
    ("02018918", "Manuale tipografico", "Giambattista Bodoni, Parma", "european", None),
    ("65035050", "Spécimen des nouveaux caractères", "Pierre Didot, Paris", "european", None),
    ("2020775269", "Fonderie en caractères de Léger", "Léger, Paris", "european", (1831, "c. 1831")),
    ("65058729", "Type specimens", "Firmin-Didot, Paris", "european", (1850, "1800s")),
    ("13021009", "Obraztsy shriftov tipografii", "Imperial Academy of Sciences, St. Petersburg", "european", None),
    ("ltf89008894", "Illustrated price list of type and printing supplies", "Franz Mark & Co., St. Petersburg", "european", None),
    # The catalogue's date (1943) is wrong: the title is in pre-1918 Russian spelling.
    ("64051497", "Novye obraztsy tipov", "Revillon & Co. type foundry, St. Petersburg", "european", (1913, "before 1914")),
    # American type foundries
    ("rbpe.04602000", "New-England Specimen of Printing Types", "Mein and Fleeming, Boston", "foundries", (1766, "c. 1766")),
    ("09024437", "Specimen of Printing Types and Ornaments", "J. Howe & Co., Philadelphia", "foundries", None),
    ("78311239", "Specimen of Printing Types", "Boston Type & Stereotype Foundry", "foundries", None),
    ("01026424", "Specimens of Printing Types", "George Bruce's Son & Co.", "foundries", None),
    ("unk83007128", "Specimens of Book and Newspaper Faces", "James Conner's Sons", "foundries", (1880, "1880s")),
    ("09031566", "Compact Specimens", "James Conner's Sons", "foundries", None),
    ("09024486", "Latest and Standard Faces in Type", "John Ryan Foundry, Baltimore", "foundries", None),
    ("unk83018990", "To Increase Your Business, Buy These Faces", "Inland Type Foundry", "foundries", None),
    # Linotype: typefaces for Mergenthaler's line-casting machine
    ("09021827", "Specimen Faces, Linotype Composition", "Walter B. Davis", "linotype", None),
    ("13010564", "Linotype Matrices", "Mergenthaler Linotype Company", "linotype", None),
    ("16004767", "Specimen Book of Type Styles", "Mergenthaler Linotype Company", "linotype", None),
    ("unk82109051", "The Scotch Series", "Mergenthaler Linotype Company", "linotype", None),
    ("23010825", "Linotype Decorative Material", "Mergenthaler Linotype Company", "linotype", None),
    # Printers' and typesetters' type books, showing the faces they had in stock
    ("06006853", "Specimens of the Job Room Types", "Government Printing Office", "printers", None),
    ("10003444", "Specimens of the Job Division Type", "Government Printing Office", "printers", None),
    ("unk83008096", "Specimens of Type Faces, Brass Rule", "Government Printing Office", "printers", None),
    ("21003580", "Specimen Book of Type", "Government Printing Office", "printers", None),
    ("ca27000223", "Specimen Book of Type Faces", "Government Printing Office", "printers", None),
    ("51060623", "Specimens of Type Faces", "Government Printing Office", "printers", (1951, "1951")),
    ("09024502", "Specimens of Book and Job Types", "McQueen & Wallace, Washington", "printers", None),
    ("42046772", "The Carey Type Book", "Carey Printing Company, New York", "printers", None),
    ("23008855", "Type Book", "Phillips & Wienes, New York", "printers", None),
    ("21015500", "A Printed Specimen of Caslon Old Style", "Redfield-Kendrick-Odell Co., New York", "printers", None),
    ("21016063", "A Book of Type Sheets for Advertising Layout Men", "Hugo Jahn, Wentworth Institute", "printers", None),
    ("23017391", "Specimen Book of Type Faces and Decorative Material", "David Gildea & Co., New York", "printers", None),
    ("23009649", "The J. J. Little Book of Types", "J. J. Little & Ives Company, New York", "printers", None),
    ("24025344", "Type Faces", "Frederic Nelson Phillips, New York", "printers", None),
]

# Dates for scans whose Archive record has none: (year to sort by, date as shown).
TYPE_BOOK_DATES = {
    # Undated leaflets from ATF's "Specimen Selections of ATF Leading Type Faces"
    # folder. Section C (Spartan Family) has printing code 50M1053SP, October 1953.
    "ATFSectionAScriptFaces": (1953, "c. 1953"),
    "ATFSectionBPlainDisplayGothics": (1953, "c. 1953"),
    # The Archive record says "188-?".
    "case_wing_Z250_t884": (1885, "1880s"),
    # Undated broadside. Lister printed Hebrew at St John's Gate, Clerkenwell, in the early 1800s.
    "33018-2": (1815, "early 19th century"),
    # Undated; a rough date for the Universal Type-Making Machine Co.'s catalogues. The uploader marked it Public Domain.
    "nuernberger-rettig-specimen-book": (1915, "c. 1910s"),
}
IA_CACHE = ROOT / "importer" / ".cache" / "ia"
FACE_STOPWORDS = {"AMERICAN", "TYPE", "FOUNDERS", "COMPANY", "POINT", "THE", "AND", "OF", "NO", "BOTH",
                  "PER", "SET", "EACH", "FONT", "FONTS", "LINE", "SIZES", "ALL", "THIS", "OUR"}


def ia_download(url: str, dest: Path) -> Path | None:
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as f:
                while chunk := resp.read(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
            return dest
        except (urllib.error.URLError, TimeoutError, ConnectionError, HTTPException) as e:
            print(f"  download failed ({e}), retrying…", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    return None


def ia_page_text(djvu_xml: Path | None) -> dict[int, str]:
    """leaf number -> cleaned OCR words, streamed so 20+ MB files stay cheap."""
    import xml.etree.ElementTree as ET
    out: dict[int, str] = {}
    if not djvu_xml:
        return out
    for _, el in ET.iterparse(djvu_xml):
        if el.tag != "OBJECT":
            continue
        m = re.search(r"_(\d{4,})\.djvu", el.get("usemap") or "")
        if m:
            words = [w.text.strip() for w in el.iter("WORD") if w.text]
            words = [w.strip(".,;:!?()[]\"'") for w in words]
            words = [w for w in words if len(w) >= 2 and re.fullmatch(r"[A-Za-z][A-Za-z'&-]*", w)]
            out[int(m.group(1))] = " ".join(words)
        el.clear()
    return out


# Typeface classification for specimen pages. Each page's OCR text is matched
# against typeface names from ATF-era catalogues; each name maps to one class.
# Longer names are matched first and then blanked out, so "Cloister Black" counts
# as blackletter and not also as Cloister (oldstyle). Generic catalogue words
# ("Gothic", "Antique", "Script", "Border") are matched last.
TYPE_CLASSES = {  # slug -> label shown on the site
    "blackletter": "Blackletter",
    "oldstyle": "Oldstyle serif",
    "transitional": "Transitional serif",
    "modern": "Modern serif (Didone)",
    "slab": "Slab serif",
    "grotesque": "Grotesque sans",
    "geometric": "Geometric sans",
    "humanist": "Humanist sans",
    "engraved": "Copperplate & engravers",
    "script": "Script",
    "display": "Display & decorative",
    "ornament": "Ornaments & borders",
    "initials": "Initials & decorated letters",
}
TYPEFACE_CLASS_NAMES = {
    "blackletter": [
        "Old English", "Engravers Old English", "Cloister Black", "Wedding Text", "Goudy Text",
        "Goudy Lombardic", "Lombardic", "Caxton Black", "Tudor Black", "Flemish Black", "Priory Text",
        "Priory Black", "Church Text", "Black Text", "Abbey Text", "Satanick", "Bradley", "Fraktur",
        "Schwabacher", "German+", "Text Black", "Card Text", "Missal", "Pen Text",
    ],
    "oldstyle": [
        "Caslon", "Garamond", "Garamont", "Cloister", "Jenson", "Kennerley", "Goudy", "Bookman",
        "French Old Style", "Old Style", "Oldstyle", "Elzevir", "Ronaldson", "Cheltenham", "Della Robbia", "Delia Robbia",
        "Bembo", "Centaur", "Poliphilus", "Plantin", "Janson", "Italian Old Style", "Venetian",
        "Cushing", "Bulfinch", "Deepdene", "Truesdell", "Cochin", "Lutetia", "Antique Old Style",
        "Post Old Style", "Lining Old Style", "Binny", "Cooper", "Heritage+", "Benedictine",
        "Century Old Style", "Original Old Style", "Light Old Style", "Kenilworth", "Mazarin", "Old Roman",
    ],
    "transitional": [
        "Baskerville", "Bulmer", "Century+", "Century Expanded", "Century Schoolbook", "Scotch Roman",
        "Scotch", "Bell+", "Fournier", "Caledonia", "Monticello", "Electra", "Whittier", "Roycroft",
    ],
    "modern": [
        "Bodoni", "Didot", "Torino", "Modern Roman", "Craw Modern", "Onyx", "Corvinus", "Falstaff",
        "Fat Face", "Normande", "Thorne", "Modern+",
    ],
    "slab": [
        "Clarendon", "Craw Clarendon", "Stymie", "Memphis", "Rockwell", "Beton", "Karnak", "Cairo",
        "Girder", "Egyptian", "Egyptienne", "Antique+", "Ionic", "Tower+", "City+", "Modern Antique",
        "Lining Antique", "Contact+", "Excelsior",
    ],
    "grotesque": [
        "Gothic", "Franklin Gothic", "News Gothic", "Alternate Gothic", "Lightline Gothic",
        "Monotone Gothic", "Lining Gothic", "Trade Gothic", "Record Gothic", "Globe Gothic",
        "Railroad Gothic", "Headline Gothic", "Commerce Gothic", "Bank Gothic", "Standard+",
        "Akzidenz", "Helvetica", "Univers", "Folio+", "Venus+", "Grotesque", "Grotesk", "Sans Serif",
        "Gothic Condensed", "Gothic Extended",
    ],
    "geometric": [
        "Futura", "Spartan", "Kabel", "Tempo+", "Vogue+", "Metro+", "Erbar",
        "Nobel", "Bernhard Gothic", "Topic+", "Avant Garde", "Twentieth Century+",
    ],
    "humanist": [
        "Gill Sans", "Optima", "Stellar", "Lydian", "Syntax", "Frutiger", "Goudy Sans", "Radiant",
    ],
    "engraved": [
        "Copperplate Gothic", "Copperplate", "Engravers Roman", "Engravers Bold", "Engravers Shaded",
        "Engravers Litho", "Engravers Gothic", "Engravers", "Plate Gothic", "Lining Plate Gothic",
        "Steelplate Gothic", "Card Mercantile", "Bank Gothic Engravers",
    ],
    "script": [
        "Script", "Semiscript", "Spencerian", "Bank Script", "Typo Script", "Commercial Script",
        "Royal Script", "Kaufmann", "Coronet", "Park Avenue", "Hauser", "Mistral", "Murray Hill",
        "Lydian Cursive", "Grayda", "Signal+", "Bernhard Tango", "Bernhard Cursive", "Liberty+",
        "Brush+", "Repro Script", "Stationers Semiscript", "Cursive", "Palace Script", "Legend+",
        "Thompson Quillscript", "Quillscript", "Dom Casual", "Flash+", "Balloon+", "Freehand",
        "Trafton", "Ondine", "Ribbon+", "Raleigh Cursive", "Gillies Gothic", "Artscript",
        "Typo Upright", "Kuenstler", "Snell Roundhand", "Roundhand",
    ],
    "display": [
        "Broadway", "Hobo", "Stencil", "Neuland", "Barnum", "Ultra Modern", "Gallia", "Lexington",
        "Cooper Black", "Pabst", "Tuscan", "Rustic", "Shaded", "Outline", "Openface", "Inline",
        "Ornamented", "Cameo+", "Huxley", "Fantail", "Bernhard Fashion", "Parisian", "Modernique",
        "Novel Gothic", "Agency Gothic", "Chic+", "Greco", "Rugged Roman", "Robur", "Eagle+",
        "Playbill", "Old Bowery", "Tea Chest", "Thunderbird", "Umbra", "Cartoon", "Hadriano",
        "De Vinne", "Packard", "Windsor", "French Antique", "Jim Crow", "Gothic Outline",
        "Card Gothic", "Hess Neobold", "Saint Clair", "Pericles", "Civilite", "Caslon Antique",
        "Goudy Antique", "Gold Rush", "Dynamic+", "Bodoni Open", "Caslon Openface", "Cloister Initials",
        # Victorian and Art Nouveau display faces of the 1880s–1900s catalogues
        "Binner", "Howland", "Arlington", "Eastman", "Iroquois", "Skjald", "Quentell", "Rubens",
        "McCullagh", "Rimpled", "Archaic", "Runic", "Virile", "Houghton", "Dynamo+", "Columbian",
        "Mortised+", "Alaskan", "Outing", "Laclede", "Alfereta", "Raphael", "Parthenian", "Broadgauge",
        "Romanesque", "Duerer", "Erebus", "Longfellow", "Typewriter+", "Boston Breton", "Breton+",
        "Lafayette+", "Jefferson+", "Lincoln+", "Webster+", "Atlanta+", "Plymouth+", "Club+", "Navy+",
        "Signet+", "University+", "Quaint+", "Facade+", "Pastel+", "Celtic", "Tudor+", "Victoria+",
        "Grecian", "Ronaldson Gothic", "Ringlet", "Mikado", "Taylor Gothic", "Bradley Outline", "Jenson Heavy",
    ],
    "ornament": [
        "Border", "Ornament", "Dingbats", "Flourishes", "Vignettes", "Corners+",
        "Brass Rule", "Rule Border", "Typecast Ornaments", "Decorative Material", "Florets", "Collins Florets",
        "Combination Border", "Combination Ornaments", "Baseball+", "Geometrical Border",
    ],
    "initials": ["Initials", "Initial Letters", "Initialen", "Initiales", "Lettres ornées", "Inicjały"],
}
# Generic words: only count when no specific name on the page claims the class.
_GENERIC_FACES = {"gothic", "antique", "script", "old style", "oldstyle", "modern", "cursive", "brush",
                  "standard", "century", "bell", "city", "tower", "flash", "signal", "legend", "liberty",
                  "german", "contact", "eagle", "venus", "metro", "topic", "tempo", "chic", "dynamic"}
# Pages about presses, cabinets and other equipment are not type specimens.
_EQUIPMENT = re.compile(r"\b(stitchers?|galleys?|cabinets?|cutters?|presses|quoins?|composing sticks?|"
                        r"imposing|mitering|perforators?|motors?|machines?|trimmers?|mallets?|tweezers|"
                        r"racks?|chases|ink fountain|paper cutter|lever|wire)\b", re.I)
# Names ending in "+" are ordinary words; they count only before a type word.
_STYLE_WORD = r"\s+(?:series|italic|bold|condensed|extended|expanded|schoolbook|open|shaded|light|outline|extra|no|point|title|text|gothic|roman)\b"
_FACE_PATTERNS = sorted(
    ((name, cls) for cls, names in TYPEFACE_CLASS_NAMES.items() for name in names),
    key=lambda nc: -len(nc[0]),
)
def _face_rx(name: str) -> re.Pattern:
    needs_style = name.endswith("+")
    words = name.rstrip("+").split()
    body = r"\b" + r"\s*".join(map(re.escape, words)) + r"s?\b"
    return re.compile(body + (f"(?={_STYLE_WORD})" if needs_style else ""), re.I)


_FACE_REGEX = [(name.rstrip("+"), cls, _face_rx(name)) for name, cls in _FACE_PATTERNS]


def is_equipment_page(text: str) -> bool:
    """Catalogue pages selling presses, cabinets, galleys and other tools, not type."""
    return len({m.group(1).lower() for m in _EQUIPMENT.finditer(text or "")}) >= 3


def type_classes(text: str) -> list[str]:
    """Classes of the typefaces named on a page, most-mentioned first. Index,
    contents and price-list pages (many classes at once) return []."""
    if not text or len({m.group(1).lower() for m in _EQUIPMENT.finditer(text)}) >= 3:
        return []
    counts: dict[str, int] = {}
    generic: dict[str, int] = {}
    for name, cls, rx in _FACE_REGEX:
        text, n = rx.subn(" ", text)
        if n:
            target = generic if name.lower() in _GENERIC_FACES else counts
            target[cls] = target.get(cls, 0) + n
    if not counts:
        counts = generic
    if len(counts) > 3:
        return []
    return sorted(counts, key=lambda c: -counts[c])


def typeface_name(text: str) -> str | None:
    """Best-effort typeface from OCR, e.g. '... OUTING SERIES 12 POINT ...' -> 'Outing Series'."""
    for m in re.finditer(r"\b((?:[A-Z]{3,} ){1,3})SERIES\b", text):
        words = [w for w in m.group(1).split() if w not in FACE_STOPWORDS]
        if words:
            return " ".join(w.title() for w in words) + " Series"
    return None


def ia_license(meta: dict, year: int | None) -> str | None:
    lic = (meta.get("licenseurl") or "").lower()
    rights = str(meta.get("rights") or meta.get("possible-copyright-status") or "").lower()
    if "publicdomain/mark" in lic:
        return "PDM-1.0"
    if "publicdomain/zero" in lic:
        return "CC0-1.0"
    if "not_in_copyright" in rights or "without copyright notice" in rights or (year and year <= 1930):
        return "PD-US"
    return None  # unclear rights: skip the book


def _page_service(canvas: dict) -> tuple[int | None, str | None]:
    """(leaf number, IIIF image service URL) for a manifest canvas."""
    try:
        service = canvas["items"][0]["items"][0]["body"]["service"][0]["id"]
    except (KeyError, IndexError, TypeError):
        return None, None
    m = re.search(r"_(\d{4,})\.(?:jp2|tif|jpg)", urllib.parse.unquote(service))
    return (int(m.group(1)) if m else None), service


def _ink(service: str) -> float | None:
    """Pixels per thousand that differ sharply from the page's main tone, on a
    small render with margins cropped. Blank paper (even with faint show-through)
    scores 0; print scores above 0, whether dark on light or light on dark."""
    from io import BytesIO
    from PIL import Image  # optional dependency, see ia_blank_leaves
    try:
        req = urllib.request.Request(f"{service}/full/!200,200/0/default.jpg", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            im = Image.open(BytesIO(resp.read())).convert("L")
    except Exception:
        return None
    w, h = im.size
    im = im.crop((int(w * .1), int(h * .08), int(w * .9), int(h * .92)))
    hist = im.histogram()
    total = sum(hist)
    half, acc, paper = total / 2, 0, 255
    for value, count in enumerate(hist):  # median grey = the page's main tone
        acc += count
        if acc >= half:
            paper = value
            break
    off_tone = sum(hist[: max(paper - 55, 0)]) + sum(hist[min(paper + 55, 256):])
    return off_tone / total * 1000


def _ocr_is_noise(text: str) -> bool:
    """True for empty OCR or the gibberish OCR makes of show-through on a blank
    page ("ay oy aad ao ee Se ee"): hardly any words of four letters or more."""
    words = text.split()
    long_words = [w for w in words if len(w) >= 4]
    return len(long_words) < 3 or len(long_words) < 0.25 * len(words)


def ia_blank_leaves(identifier: str, candidates: dict[int, str]) -> set[int]:
    """Leaves among `candidates` (pages with no real OCR text) that are blank paper.
    Some catalogues are printed on one side only, so half their scans are blank.
    Text-less pages can also be real specimens the OCR couldn't read (huge wood
    type), so each one is checked for ink. Needs Pillow; without it nothing is
    dropped. Results are cached next to the OCR files."""
    if not candidates:
        return set()
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("  (install Pillow to drop blank pages)", file=sys.stderr)
        return set()
    cache = IA_CACHE / f"{identifier}_ink2.json"
    scores = {int(k): v for k, v in json.loads(cache.read_text()).items()} if cache.exists() else {}
    todo = [leaf for leaf in candidates if leaf not in scores]
    if todo:
        with ThreadPoolExecutor(8) as pool:
            for leaf, score in zip(todo, pool.map(lambda lf: _ink(candidates[lf]), todo)):
                if score is not None:
                    scores[leaf] = score
        cache.write_text(json.dumps(scores))
    # Blank paper scores exactly 0. Lightly printed pages (thin rules, faint text)
    # can score 0.1–0.5, so only true zeros are dropped.
    return {leaf for leaf in candidates if scores.get(leaf, 1.0) < 0.05}


def fetch_typography(limit: int) -> Iterator[dict]:
    got = 0
    only = {b for b in os.environ.get("TYPE_BOOKS_ONLY", "").split(",") if b}
    for identifier, short, publisher in TYPE_BOOKS:
        if only and identifier not in only:
            continue
        try:
            data = http("GET", f"https://archive.org/metadata/{identifier}")
            meta = (data or {}).get("metadata") or {}
            if not meta:
                print(f"  skip {identifier}: no metadata (item unavailable)", file=sys.stderr)
                continue
            year = first_year(meta.get("date"), meta.get("year"))
            date_label = str(year) if year else clean(meta.get("date"))
            if identifier in TYPE_BOOK_DATES:
                year, date_label = TYPE_BOOK_DATES[identifier]
            license_ = ia_license(meta, year)
            if not license_:
                print(f"  skip {identifier}: rights unclear", file=sys.stderr)
                continue
            manifest = http("GET", f"https://iiif.archive.org/iiif/3/{identifier}/manifest.json")
        except RuntimeError as e:
            print(f"  skip {identifier}: {e}", file=sys.stderr)
            continue
        djvu_name = next((f["name"] for f in data.get("files", []) if f["name"].endswith("_djvu.xml")), None)
        djvu = ia_download(f"https://archive.org/download/{identifier}/{urllib.parse.quote(djvu_name)}",
                           IA_CACHE / f"{identifier}_djvu.xml") if djvu_name else None
        text_by_leaf = ia_page_text(djvu)
        canvases = manifest.get("items") or []
        pages = [(i, *_page_service(c)) for i, c in enumerate(canvases)]
        blank = ia_blank_leaves(identifier, {
            leaf: service for i, leaf, service in pages
            if service and leaf is not None and _ocr_is_noise(text_by_leaf.get(leaf, "")) and 2 <= i < len(canvases) - 2})
        n = 0
        for i, leaf, service in pages:
            if not service:
                continue
            leaf = i if leaf is None else leaf
            text = text_by_leaf.get(leaf, "")
            if not text and (i < 2 or i >= len(canvases) - 2) and len(canvases) > 1:
                continue  # blank covers / endpapers (a one-page broadside is kept)
            if leaf in blank:
                continue  # unprinted back of a one-sided page
            if is_equipment_page(text):
                continue  # presses, cabinets and tools for sale: not a type specimen
            face = None if identifier in NO_FACE_TITLES else typeface_name(text)
            book = f"{short} ({date_label})" if date_label else short
            thumb, image = iiif_sizes(service)
            yield {
                "id": f"ia:{identifier}/{leaf}",
                "source": "ia",
                "source_id": f"{identifier}/{leaf}",
                "source_url": f"https://archive.org/details/{identifier}/page/n{i}/mode/1up",
                "license": license_,
                "title": f"{face} — {book}, p. {i + 1}" if face else f"{book}, p. {i + 1}",
                "artist": publisher,
                "date_text": date_label,
                "year_start": year,
                "medium": "wood type specimen book" if BOOK_COLLECTION.get(identifier) == "wood" else "type specimen book",
                "collection": BOOK_COLLECTION.get(identifier, "atf"),
                "book_id": f"ia:{identifier}",
                "page_no": i + 1,
                "classification": "typography",
                "thumb_url": thumb,
                "image_url": image,
                "colors": None,
                "description": text[:2000] or None,
                "type_classes": type_classes(text),
            }
            n += 1
            got += 1
            if got >= limit:
                print(f"  {identifier}: {n} pages")
                return
        print(f"  {identifier}: {n} pages")


def fetch_loc_typography(limit: int) -> Iterator[dict]:
    """Pages of the Library of Congress specimen books in LOC_TYPE_BOOKS."""
    got = 0
    have = {b[0] for b in TYPE_BOOKS}
    for item_id, short, publisher, collection, date in LOC_TYPE_BOOKS:
        try:
            data = http("GET", f"https://www.loc.gov/item/{item_id}/?fo=json")
        except RuntimeError as e:
            print(f"  skip {item_id}: {e}", file=sys.stderr)
            continue
        item = data.get("item") or {}
        year, date_label = date or (first_year(item.get("date")), clean(item.get("date")))
        if not (year and year <= 1930) and "Government Printing Office" not in publisher:
            print(f"  skip {item_id}: not clearly public domain ({date_label})", file=sys.stderr)
            continue
        resources = [r for r in data.get("resources") or [] if r.get("files")]
        n = 0
        for vol, res in enumerate(resources, 1):
            if (item_id, vol) in LOC_SKIP_VOLUMES:
                continue
            resource_url = res.get("url") or f"https://www.loc.gov/item/{item_id}/"
            pages = []
            for i, files in enumerate(res["files"]):
                info = next((f["info"] for f in files if f.get("info")), None)
                if info:
                    pages.append((i, info.removesuffix("/info.json")))
                elif jpg := next((f["url"] for f in files if f.get("mimetype") == "image/jpeg"), None):
                    pages.append((i, jpg))  # older scans without an image service: a plain JPEG
            if not pages:
                continue
            # Books LoC had the Internet Archive scan are already on the site.
            ia_id = re.search(r"gdcmassbookdig:([^:]+):", pages[0][1])
            jpeg_only = all(p[1].endswith(".jpg") for p in pages)
            if ia_id and ia_id.group(1) in have:
                print(f"  skip {item_id}: already imported as {ia_id.group(1)}", file=sys.stderr)
                break
            text_by_page: dict[int, str] = {}
            if res.get("fulltext_derivative"):
                try:
                    texts = http("GET", res["fulltext_derivative"], retries=3) or {}
                    text_by_page = {int(k) - 1: clean(v.get("fulltext")) or "" for k, v in texts.items()
                                    if k.isdigit() and isinstance(v, dict)}
                except RuntimeError as e:
                    print(f"  {item_id}: no text ({e})", file=sys.stderr)
            cache_id = f"loc_{item_id}_{vol}"
            blank = set() if jpeg_only else ia_blank_leaves(cache_id, {
                i: service for i, service in pages
                if _ocr_is_noise(text_by_page.get(i, "")) and 2 <= i < len(res["files"]) - 2})
            vol_label = f", vol. {vol}" if len(resources) > 1 else ""
            book = f"{short}{vol_label} ({date_label})" if date_label else f"{short}{vol_label}"
            for i, service in pages:
                text = text_by_page.get(i, "")
                short_book = len(res["files"]) <= 4  # single sheets and leaflets have no covers
                if i in blank or (not short_book and _ocr_is_noise(text) and (i < 2 or i >= len(res["files"]) - 2)):
                    continue  # unprinted page, cover or endpaper
                if is_equipment_page(text):
                    continue  # presses, cabinets and tools for sale: not a type specimen
                face = typeface_name(text)
                thumb, image = (service, service) if service.endswith(".jpg") else iiif_sizes(service)
                yield {
                    "id": f"loc:type/{item_id}/{vol}/{i + 1}",
                    "source": "loc",
                    "source_id": f"type/{item_id}/{vol}/{i + 1}",
                    "source_url": f"{resource_url.rstrip('/')}/?sp={i + 1}",
                    "license": "PD-US",
                    "title": f"{face} — {book}, p. {i + 1}" if face else f"{book}, p. {i + 1}",
                    "artist": publisher,
                    "date_text": date_label,
                    "year_start": year,
                    "medium": "type specimen book",
                    "collection": collection,
                    "book_id": f"loc:{item_id}/{vol}",
                    "page_no": i + 1,
                    "classification": "typography",
                    "thumb_url": thumb,
                    "image_url": image,
                    "colors": None,
                    "description": text[:2000] or None,
                    "type_classes": type_classes(text),
                }
                n += 1
                got += 1
                if got >= limit:
                    print(f"  {item_id}: {n} pages")
                    return
        print(f"  {item_id} {short}: {n} pages")


# Wikimedia Commons categories of scanned specimen books and specimen leaves.
# (category, publisher, collection, (year, date) or None to read each file's date,
#  keep: regex a file title must match, or None for all files)
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_SKIP_PAGES = {"Wzory pism (1912)": set(range(40, 48))}  # 1-based, in title order
COMMONS_TYPE_CATEGORIES = [
    ("Christophe Plantin type specimen, 1567", "Christophe Plantin, Antwerp", "european", (1567, "1567"), r"spread \d+\.tif$"),
    ("Christophe Plantin type specimen, c. 1585", "Christophe Plantin, Antwerp", "european", (1585, "c. 1585"), r"^Plantin specimen c\. 1585 page \d+\.jpg$"),
    ("Wzory pism rozmaitych znajdujących się w drukarni Banku Polskiego (1828)", "Drukarnia Banku Polskiego, Warsaw", "european", (1828, "1828"), None),
    ("Wzory pism, winiet i obwódek Drukarni Uniwersyteckiéj (1841)", "Drukarnia Uniwersytecka, Kraków", "european", (1841, "1841"), None),
    ("Wzory pism, winiet i obwódek drukarni \"Kurjera Warszawskiego\" (1882)", "Kurjer Warszawski, Warsaw", "european", (1882, "1882"), None),
    ("Wzory pism Drukarni Wł. L. Anczyca (1884)", "Drukarnia Wł. L. Anczyca, Kraków", "european", (1884, "1884"), None),
    ("Wzory pism Drukarni Związkowej w Krakowie (1896)", "Drukarnia Związkowa, Kraków", "european", (1896, "1896"), None),
    ("Wzory czcionek (1903)", "Polish printing house", "european", (1903, "1903"), None),
    # The 1912 book ends with photographs, paintings and colour plates printed as
    # samples of the printer's work (pages 40-47): left out, they aren't type.
    ("Wzory pism (1912)", "Polish printing house", "european", (1912, "1912"), None),
    ("Wzory pism Zakładów Graficznych B. Wierzbicki i S-ka (1914)", "B. Wierzbicki i S-ka, Warsaw", "european", (1914, "1914"), None),
    ("Wzory pism Drukarni Państwowej w Warszawie (1925)", "Drukarnia Państwowa, Warsaw", "european", (1925, "1925"), None),
    # British foundries: single specimen leaves (photos of buildings and presses left out)
    ("Caslon type foundry", "Caslon foundry, London", "european", None, r"specimen|canon|double pica|caslon old face"),
    ("Figgins foundry", "Vincent Figgins, London", "european", None, r"figgins (?!.*geograph)"),
    ("Fann Street Foundry", "Fann Street Foundry (Thorowgood), London", "european", None, r"specimen|slab|fat face"),
    ("Miller & Richard", "Miller & Richard, Edinburgh", "european", None, r"type specimen|ornaments|borders|series"),
]
_PD_LICENSES = re.compile(r"^(public domain|pd|cc0|pdm)", re.I)


def commons_api(params: dict) -> dict:
    """Wikimedia rate-limits anonymous API clients, so calls are spaced out."""
    time.sleep(3)
    return http("GET", f"{COMMONS_API}?{urllib.parse.urlencode({'format': 'json', 'maxlag': 5, **params})}",
                retries=8) or {}


def commons_files(category: str) -> list[str]:
    titles, cont = [], {}
    while True:
        r = commons_api({"action": "query", "list": "categorymembers", "cmtitle": f"Category:{category}",
                         "cmtype": "file", "cmlimit": 500, **cont})
        titles += [m["title"] for m in r.get("query", {}).get("categorymembers", [])]
        if "continue" not in r:
            return titles
        cont = r["continue"]
        time.sleep(1)


def commons_info(titles: list[str], width: int) -> dict[str, dict]:
    out = {}
    for i in range(0, len(titles), 50):
        r = commons_api({"action": "query", "titles": "|".join(titles[i:i + 50]), "prop": "imageinfo",
                         "iiprop": "url|size|extmetadata", "iiurlwidth": width})
        for page in r.get("query", {}).get("pages", {}).values():
            if page.get("imageinfo"):
                out[page["title"]] = page["imageinfo"][0]
        time.sleep(1)
    return out


def _strip_html(s) -> str | None:
    return clean(re.sub(r"<[^>]+>", " ", html.unescape(s))) if s else None


def fetch_commons_typography(limit: int) -> Iterator[dict]:
    got = 0
    for category, publisher, collection, date, keep in COMMONS_TYPE_CATEGORIES:
        titles = sorted(t for t in commons_files(category)
                        if not keep or re.search(keep, t.removeprefix("File:"), re.I))
        titles = [t for t in titles if "(cropped)" not in t and " crop." not in t]
        small, large = commons_info(titles, 400), commons_info(titles, 1200)
        n = 0
        for page_no, title in enumerate(titles, 1):
            if page_no in COMMONS_SKIP_PAGES.get(category, ()):
                continue
            info, big = small.get(title), large.get(title)
            if not info or not big:
                continue
            meta = info.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName") or {}).get("value", "")
            if not _PD_LICENSES.search(lic):
                continue  # only public domain / CC0 files
            year, date_label = date or (first_year(_strip_html((meta.get("DateTimeOriginal") or {}).get("value"))), None)
            if not year or year > 1930:
                continue
            date_label = date_label or str(year)
            name = re.sub(r"\.(jpe?g|png|tiff?)$", "", title.removeprefix("File:"), flags=re.I)
            name = re.sub(r"\s*\(\d{6,}\)$", "", name)  # trailing Flickr / library ids
            desc = _strip_html((meta.get("ImageDescription") or {}).get("value"))
            text = " ".join(filter(None, [name, desc]))
            title_out = (f"{re.sub(r'\s*\(.*?\)$', '', category)} ({date_label}), p. {page_no}" if date and not keep
                         else name if date else f"{name} ({date_label})")
            page_m = re.search(r"p\. (\d+)$", title_out) or re.search(r"(?:page|spread) (\d+)", title_out)
            yield {
                "book_id": f"commons:{publisher}|{year}",
                "page_no": int(page_m.group(1)) if page_m else None,
                "id": f"commons:{info['descriptionurl'].rsplit('/', 1)[-1]}"[:300],
                "source": "commons",
                "source_id": title.removeprefix("File:"),
                "source_url": info["descriptionurl"],
                "license": "CC0-1.0" if "cc0" in lic.lower() else "PDM-1.0",
                # Book categories: files are pages, so title them by book and page.
                "title": title_out,
                "artist": publisher,
                "date_text": date_label,
                "year_start": year,
                "medium": "type specimen book",
                "collection": collection,
                "classification": "typography",
                # Drop the tracking parameters Wikimedia adds to thumbnail URLs.
                "thumb_url": (info.get("thumburl") or info["url"]).split("?")[0],
                "image_url": (big.get("thumburl") or info["url"]).split("?")[0],
                "colors": None,
                "description": (desc or "")[:2000] or None,
                "type_classes": type_classes(text),
            }
            n += 1
            got += 1
            if got >= limit:
                return
        print(f"  {category[:60]}: {n} of {len(titles)} files")


# --------------------------------------------------------------------------- sinks


class SupabaseSink:
    def __init__(self, url: str, key: str, batch_size: int):
        self.endpoint = f"{url.rstrip('/')}/rest/v1/items?on_conflict=id"
        self.headers = {"apikey": key, "Prefer": "resolution=merge-duplicates,return=minimal"}
        if not key.startswith("sb_"):  # legacy JWT keys also go in Authorization
            self.headers["Authorization"] = f"Bearer {key}"
        self.batch_size = batch_size
        self.buf: list[dict] = []
        self.written = 0

    def add(self, item: dict) -> None:
        self.buf.append(item)
        if len(self.buf) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        if not self.buf:
            return
        ts = now_iso()
        for it in self.buf:
            it["updated_at"] = ts
        http("POST", self.endpoint, self.buf, headers=self.headers)
        self.written += len(self.buf)
        print(f"  upserted {self.written}")
        self.buf = []


class JsonlSink:
    def __init__(self, path: str):
        self.f = open(path, "w")
        self.written = 0

    def add(self, item: dict) -> None:
        self.f.write(json.dumps(item, ensure_ascii=False) + "\n")
        self.written += 1

    def flush(self) -> None:
        self.f.flush()



# --------------------------------------------------------------------------- MDZ
# Type specimen books digitized by the Bayerische Staatsbibliothek (Munich Digitization
# Center, digitale-sammlungen.de), read from their IIIF v2 manifests. The books are
# public domain; most scans carry BSB's "No Copyright - Non-Commercial Use Only"
# statement, which the license field keeps (approved by the user 2026-12-07).
MDZ_LICENSES = {"rightsstatements.org/vocab/NoC-NC": "NoC-NC-1.0", "publicdomain/mark": "PDM-1.0",
                "licenses/by-nc-sa/4.0": "CC-BY-NC-SA-4.0", "publicdomain/zero": "CC0-1.0"}
MDZ_BOOKS = [  # (BSB id, short title, publisher, year)
    ("bsb00073539", "Probe einer neuen Art deutscher Lettern", "J. F. Unger, Berlin", 1793),
    ("bsb10636595", "Holzschnitt-Sammlung", "Lindauer'sche Buchdruckerei, München", 1813),
    ("bsb10710856", "Schrift-Proben", "Lindauer'sche Buchdruckerei, München", 1814),
    ("bsb11769013", "Schrift-Proben", "Reindl'sche Buchdruckerei, Bamberg", 1820),
    ("bsb10710857", "Druck- und Schrift-Proben", "Michael Lindauer, München", 1825),
    ("bsb11708100", "Polytypen der Holzschnitte", "J. W. G. Pfnor", 1825),
    ("bsb10677580", "Schriftmuster", "unknown German printer", 1830),
    ("bsb11361677", "Proben aus der Buchdruckerey", "Friedrich Humann, Bamberg", 1832),
    ("bsb10787500", "Schriften der Daniel Kranzbühler'schen Buchdruckerei", "Daniel Kranzbühler, Speyer", 1843),
    ("bsb11348662", "Proben aus der Schrift- und Stereotypen-Giesserei", "Ch. G. Heucke, München", 1844),
    ("bsb10637711", "Proben der Buchdruckerei", "J. B. Hirschfeld, Leipzig", 1848),
    ("bsb11835366", "Schrift-Proben", "C. H. Beck'sche Buchdruckerei, Nördlingen", 1854),
    ("bsb10787377", "Histoire de l'Imprimerie impériale, suivie des spécimens", "Imprimerie impériale, Paris", 1861),
    ("bsb11311872", "Liste der hieroglyphischen Typen", "F. Theinhardt, Berlin", 1875),
    ("bsb11529171", "Schriftproben 63", "Bauersche Giesserei, Frankfurt", 1880),
    ("bsb11529172", "Schriftproben 65", "Bauersche Giesserei, Frankfurt", 1880),
    ("bsb11466192", "Schrift-Proben", "H. Stürtz, Würzburg", 1880),
    ("bsb11529178", "Fortsetzungsheft 7", "Bauersche Giesserei, Frankfurt", 1882),
    ("bsb11890669", "Orientalische Schriftproben", "G. Kreysing, Leipzig", 1889),
    ("bsb12076186", "Proben von Schriften und Initialen", "Genzsch & Heyse, Hamburg", 1900),
    ("bsb00072185", "Fraktur, Antiqua, Einfassungen, Vignetten", "Ullstein & Co, Berlin", 1900),
]


def fetch_mdz_typography(limit: int) -> Iterator[dict]:
    got = 0
    only = {b for b in os.environ.get("TYPE_BOOKS_ONLY", "").split(",") if b}
    for bsb, short, publisher, year in MDZ_BOOKS:
        if only and bsb not in only:
            continue
        try:
            m = http("GET", f"https://api.digitale-sammlungen.de/iiif/presentation/v2/{bsb}/manifest")
        except RuntimeError as e:
            print(f"  skip {bsb}: {e}", file=sys.stderr)
            continue
        lic_url = str(m.get("license") or "")
        license_ = next((v for k, v in MDZ_LICENSES.items() if k in lic_url), None)
        if not license_:
            print(f"  skip {bsb}: rights unclear ({lic_url})", file=sys.stderr)
            continue
        canvases = m["sequences"][0]["canvases"]
        book = f"{short} ({year})"
        for i, c in enumerate(canvases):
            try:
                service = c["images"][0]["resource"]["service"]["@id"]
            except (KeyError, IndexError, TypeError):
                continue
            # MDZ answers "!w,h" sizes with a 301 to its canonical "w," form, so ask for that directly.
            thumb, image = f"{service}/full/400,/0/default.jpg", f"{service}/full/1200,/0/default.jpg"
            yield {
                "id": f"mdz:{bsb}/{i + 1}",
                "source": "mdz",
                "source_id": f"{bsb}/{i + 1}",
                "source_url": f"https://www.digitale-sammlungen.de/en/view/{bsb}?page={i + 1}",
                "license": license_,
                "title": f"{book}, p. {i + 1}",
                "artist": publisher,
                "date_text": str(year),
                "year_start": year,
                "medium": "type specimen book",
                "collection": "european",
                "book_id": f"mdz:{bsb}",
                "page_no": i + 1,
                "classification": "typography",
                "thumb_url": thumb,
                "image_url": image,
                "colors": None,
                "description": None,
                "type_classes": [],
            }
            got += 1
            if got >= limit:
                return
        print(f"  {bsb}: {len(canvases)} pages")


# ------------------------------------------------------------------ Polona (Biblioteka Narodowa, Warsaw)
# Polona (polona.pl) has no robots.txt restrictions. Each page has a IIIF Image API 3 service; only those
# URLs are stored. A book is imported only if Polona marks it not copyright-protected with license
# "Domena Publiczna" (public domain) -> PDM-1.0. Found by searches on 2026-12-08; see HANDOFF.
POLONA_BOOKS = [  # (Polona object id, short title, publisher, year); codes P01–P48 in this order
    # Left out (2026-12-08): Bank Polski 1828, Drukarnia Uniwersytecka 1841, Kurjer Warszawski 1882, Anczyc 1884,
    # Związkowa 1896, Wzory czcionek 1903, Wzory pism 1912, Wierzbicki 1914 and Drukarnia Państwowa 1925 are already
    # live from Wikimedia Commons (page uploads of these same Polona scans); Tauchnitz 1825 is the same edition as IA 6170_20220802.
    ('5192529f-d216-4e49-9678-463f686887ef', 'Specimen characterum seu typorum Latinorum', 'unknown printer', 1671),
    ('4169c7b6-ec71-407b-90c7-0fb381110054', 'Specimen characterum seu typorum Latinorum (second copy)', 'unknown printer', 1671),
    ('adf37e5d-76c3-44a3-b948-899cfca054b4', "Feuille d'épreuve No. 8", 'Fonderie J. Pinard, Paris', 1826),
    ('ff48b9f4-6116-47b6-8cba-e094a9837f82', "Feuille d'épreuve No. 7", 'Fonderie J. Pinard, Paris', 1826),
    ('047baf7c-c3a8-4714-913d-4ed2ce671656', 'Proben von englischen Antiqua- und Cursiv-Schriften', 'Karl Tauchnitz, Leipzig', 1827),
    ('b40dea40-976f-4f3e-a750-3b87f9f60df1', 'Schriftproben', 'Breitkopf & Härtel, Leipzig', 1830),
    ('88a0a446-14e9-4589-b6a7-53f4135bb27b', 'Wzory pism polskich i niemieckich oraz winiet', 'Drukarnia Józefa Czecha, Kraków', 1840),
    ('36f9b590-46fc-4656-864a-126c6df39f07', "Notice sur les types étrangers du spécimen de l'Imprimerie royale", 'Imprimerie royale, Paris', 1847),
    ('4b23c753-983d-4f4f-906b-40c7ca66273e', 'Wzory pism polskich i niemieckich oraz drzeworytów', 'Drukarnia Józefa Czecha, Kraków', 1850),
    ('00fa19ee-95c5-4912-8cd8-0adb5f2b1333', 'Wzory pism', 'Drukarnia J. Bensdorfa, Warszawa', 1861),
    ('8ccd51ee-ce43-41d5-99df-4a7f23673e0e', 'Wzory pism', 'Drukarnia Uniwersytetu Jagiellońskiego, Kraków', 1869),
    ('e26424be-f710-49f3-bcbc-b18ce32fa866', 'Spécimen des caractères', 'Imprimerie parisienne Dufour et Cie, Paris', 1870),
    ('700aeb6c-1099-4556-af66-2da06bba4d90', 'Dopełnienie wzorów pism: litery afiszowe', 'Drukarnia Józefa Czecha, Kraków', 1876),
    ('1689a114-ee16-471f-ae3e-62f9207fe0eb', 'Schriftproben', 'Schriftgiesserei A. Numrich & Co, Leipzig', 1887),
    ('a97bac6b-86c9-4c1d-a3da-d32620b38605', 'Orientalia: spécimens des caractères', 'Imprimerie catholique, Beyrouth', 1890),
    ('620af6bf-739c-4c9e-a645-c7f5b9dfe5c3', 'Die Schriftgiesserei Benjamin Krebs Nachfolger', 'Benjamin Krebs Nachfolger, Frankfurt', 1893),
    ('7b811ae0-a32d-40f8-954a-7b6954d0bc2d', 'Wzory pism drukarni', 'unknown Polish printer', 1895),
    ('f75b3f2f-a0e1-4193-921c-aca8d619a5dd', 'Musterbuch', 'Ferd. Theinhardt Schriftgiesserei, Berlin', 1896),
    ('76c47d89-fd04-4a8d-83b1-cdae78bc7641', 'Wzory pism', 'Drukarnia Narodowa, Kraków', 1900),
    ('2c1bca8d-4606-4620-a486-4b3eb3c3c780', 'Odlewnia czcionek', 'Jan Jeżyński, Warszawa', 1900),
    ('20758c56-b287-4574-9bc9-9aaa7fe77aec', 'Vignetten, 2. Folge', 'Schriftgiesserei F. A. Brockhaus, Leipzig', 1900),
    ('67ae3b63-dde4-4d96-91b7-d57dbee193c2', 'Wzory pism niemieckich (Liturgisch, Unger-Fraktur, Kleukens-Fraktur …)', 'unknown printer', 1900),
    ('e954048c-d77e-4714-84cd-144ac33f9083', 'Schriftgiesserei und Messinglinienfabrik', 'D. Stempel AG, Frankfurt', 1910),
    ('be623a95-deb1-4346-bfe1-252f3ce89e60', 'Glass-Antiqua', 'unknown German foundry', 1913),
    ('463ade17-6dab-4c75-b58a-7e083ad6c9e4', 'Wzory pism', 'Warszawska Drukarnia Wydawnicza, Warszawa', 1919),
    ('4e66ab82-09b1-4d70-a812-5e97e964089f', 'Wzory czcionek', 'Pomorska Drukarnia Rolnicza, Toruń', 1923),
    ('6e4c66e1-ec42-4317-a575-a7e5a478f52f', 'Wzory pism', 'Drukarnia Ziemi Kaliskiej, Kalisz', 1925),
    ('49664492-8125-4db9-97c3-486b46a30197', 'Wzory pism i ornamentów', 'unknown Polish printer', 1925),
    ('b52dbbd0-61b6-442e-a0b6-62a5bb6744a0', 'Wzory czcionek maszynowych', 'unknown Polish printer', 1926),
    ('17d6cea9-cc2a-4c98-bd87-ebc2c29b2d22', 'Wzory pism', 'Drukarnia Mazowiecka, Warszawa', 1929),
    ('9f560136-f3b6-4e8c-9325-7950a96640b3', 'Wzory czcionek', 'Drukarnia Mazowiecka, Warszawa', 1929),
    ('6ebdbba9-6a1f-49fe-9f81-0b1aa61ff17a', 'Wzory pism i ornamentów', 'Drukarnia Zorza, Wilno', 1929),
    ('a6c3bc9e-d2e6-4944-8808-2ae3621de9d7', 'Odlewnia czcionek, fabryka linij mosiężnych', 'Jan Idźkowski i S-ka, Warszawa', 1930),
    ('c10ae43b-28c9-4026-9d98-8f5aaf064a28', 'Katalog Odlewni Czcionek', 'E. i Dr. K. Koziańscy (dawniej S. Orgelbrand Synowie), Warszawa', 1930),
    ('3d40b30d-e8d7-4e90-88a0-ea2268895259', 'Wzory czcionek', 'Drukarnia Techniczna, Warszawa', 1933),
    ('69f9379b-090a-402f-a61d-645956b7a61a', 'Wzory pism drukarni', 'unknown Polish printer', 1933),
    ('b1bef7b7-c4fb-498d-a981-0f5746328944', 'Wzory czcionek i ornamentów', 'Drukarnia Współczesna, Warszawa', 1934),
    ('09d44a39-58d5-4b9b-ac8d-f807866f4e3d', 'Pisma, linje, ornamenty', 'Odlewnia Czcionek Stanisława Jeżyńskiego, Warszawa', 1935),
    ('f6e27cb4-15fb-45a6-9df1-2c1008468313', 'Wzory czcionek ręcznych i maszynowych', 'F. Wyszyński, Warszawa', 1936),
    ('aa80f183-176a-440f-87e0-effbb12c720f', 'Wzory czcionek', 'Drukarnia Uniwersytetu Jagiellońskiego, Kraków', 1936),
    ('1ac7cbe3-3a5e-4bed-97f3-5e4f78e169b5', 'Wzory czcionek', 'Drukarnia Uniwersytetu Jagiellońskiego, Kraków', 1937),
    ('37f2eee7-41a9-422c-bf41-a8699a75a178', 'Wzory czcionek', 'Jan Idźkowski i S-ka, Warszawa', 1937),
    ('357e1beb-5731-45e3-94cf-714d63fee3d8', 'Wzory czcionek', 'Drukarnia Przemysłowa, Warszawa', 1938),
    ('46d87492-6a19-41c1-bf57-23198c3704d6', 'Wzory czcionek', 'unknown Polish printer', 1941),
    ('ebe8a626-8b11-4a8c-905a-7e50f1d5905d', 'Wzory pism', 'Drukarnia Naukowa TNW, Warszawa', 1947),
    ('3673cb0c-4af9-4b05-a364-d48a89af9163', 'Wzory pism, linii, obwódek, ornamentów i różnych znaków', 'unknown Polish printer', 1948),
    ('0a9b6a7b-31f7-4a61-afe5-b7192ef3d4cc', 'Wzory pism', 'unknown Polish printer', 1948),
    ('20a48d53-0033-44b3-9a09-f861d3165fa1', 'Wzory pism', 'Spółdzielnia Wydawnicza Wiedza', 1948),
]


def fetch_polona_typography(limit: int) -> Iterator[dict]:
    got = 0
    only = {b for b in os.environ.get("TYPE_BOOKS_ONLY", "").split(",") if b}
    api = "https://polona.pl/api"
    for oid, short, publisher, year in POLONA_BOOKS:
        if only and oid not in only:
            continue
        try:
            meta = http("GET", f"{api}/search-service/search/{oid}")
            contents = http("GET", f"{api}/library-object-query/digital-objects/{oid}/contents")
        except RuntimeError as e:
            print(f"  skip {oid}: {e}", file=sys.stderr)
            continue
        attrs = meta.get("attributes") or {}
        lic = ((attrs.get("licenseName") or {}).get("stringValue") or "")
        if contents.get("copyrightProtected") or (attrs.get("copyrightProtected") or {}).get("boolValue") \
                or lic != "Domena Publiczna":
            print(f"  skip {oid}: rights unclear ({lic!r})", file=sys.stderr)
            continue
        pages = [c for pg in contents.get("pages") or [] if pg.get("isDefault")
                 for c in pg.get("content") or [] if c.get("iiifImageAPIManifest")]
        book = f"{short} ({year})"
        for i, c in enumerate(pages):
            service = c["iiifImageAPIManifest"].rsplit("/info.json", 1)[0]
            yield {
                "id": f"polona:{oid}/{i + 1}",
                "source": "polona",
                "source_id": f"{oid}/{i + 1}",
                "source_url": f"https://polona.pl/preview/{oid}",
                "license": "PDM-1.0",
                "title": f"{book}, p. {i + 1}",
                "artist": publisher,
                "date_text": str(year),
                "year_start": year,
                "medium": "type specimen book",
                "collection": "european",
                "book_id": f"polona:{oid}",
                "page_no": i + 1,
                "classification": "typography",
                "thumb_url": f"{service}/full/!400,400/0/default.jpg",
                "image_url": f"{service}/full/!1200,1200/0/default.jpg",
                "colors": None,
                "description": None,
                "type_classes": [],
            }
            got += 1
            if got >= limit:
                return
        print(f"  {oid}: {len(pages)} pages")
        time.sleep(0.5)


# ------------------------------------------------------------------ Harvard, Houghton Library (TypTS type specimens)
# Found 2026-12-10 through the open LibraryCloud API (api.lib.harvard.edu/v2/items.json?shelfLocator=TypTS&inDRS=true).
# IIIF 3 manifests at mps.lib.harvard.edu/iiif/3/URN-3:{urn}; images from the mps.lib.harvard.edu image service. Neither
# host has robots rules; nrs.harvard.edu and viewer.lib.harvard.edu disallow bots, so they are only used as the
# human-facing source_url. Harvard waives any copyright in its scans of public-domain works -> PDM-1.0.
# Left out as already live: Caslon 1764, Fournier 1742, Bodoni Fregi 1771 and Manuale 1788, Haas Epreuves 1790.
# Also left out: Depositio Cornuti 1655 (a play, not a specimen), Field & Tuer c. 1885 (cover only), Estimating for printers 1927.
HARVARD_BOOKS = [  # (URNs, short title, maker, date_text, year, collection); codes H01-H13 in this order
    (["FHCL.HOUGH:4737692", "FHCL.HOUGH:4737693"], "Type-specimen sheet of alphabets", "Giovanni Giorgio Trissino, Vicenza", "c. 1529", 1529, "european"),
    (["FHCL.HOUGH:9889012", "FHCL.HOUGH:10085970"], "Alphabetum graecum regiis trium generum characteribus", "Robert Estienne, Paris", "1550", 1550, "european"),
    (["FHCL.HOUGH:2913255"], "Kāfiyah (Arabic grammar)", "Typographia Medicea, Rome", "1592", 1592, "european"),
    (["FHCL.HOUGH:37622312"], "Specimen characterum latinorum", "Johann Thomas Trattner, Vienna", "1759", 1759, "european"),
    (["FHCL.HOUGH:11213551", "FHCL.HOUGH:11213552", "FHCL.HOUGH:11213553", "FHCL.HOUGH:11213554"], "Miscellanea Bodoniana", "Giambattista Bodoni, Parma", "c. 1771-1818", 1771, "european"),
    (["FHCL.HOUGH:37622594"], "Specimen typorum Latinorum", "Johann Christian Dieterich, Göttingen", "1773", 1773, "european"),
    (["FHCL.HOUGH:37622303"], "Schriftproben", "Gebrüder Gädicke, Weimar", "1799", 1799, "european"),
    (["FHCL.HOUGH:27850047"], "Specimens of printing types and ornaments", "New England Type and Stereotype Foundry, Boston", "1851", 1851, "foundries"),
    (["FHCL.HOUGH:11306303"], "Specimens of wood type, borders, rules", "Vanderburgh, Wells & Co., New York", "1872", 1872, "wood"),
    (["FHCL.HOUGH:34850842"], "Specimen da Fundição Typographica Portuense", "Fundição Typographica Portuense, Porto", "1878", 1878, "european"),
    (["FHCL.HOUGH:38475935"], "Album-spécimens des caractères en bois", "E. Ploquin, Bressuire", "c. 1883", 1883, "wood"),
    (["FHCL.HOUGH:11306304"], "Specimens of wood type", "American Wood Type Co., South Windham, Conn.", "c. 1885", 1885, "wood"),
    (["FHCL.HOUGH:4846228"], "The designing of this face of type (Cheltenham)", "Cheltenham Press, New York", "1905", 1905, "printers"),
]


def fetch_harvard_typography(limit: int) -> Iterator[dict]:
    got = 0
    for n, (urns, short, maker, date_text, year, coll) in enumerate(HARVARD_BOOKS, 1):
        code = f"H{n:02d}"; services = []
        for urn in urns:
            try:
                man = http("GET", f"https://mps.lib.harvard.edu/iiif/3/URN-3:{urn}")
            except RuntimeError as e:
                print(f"  skip {urn}: {e}", file=sys.stderr)
                continue
            for c in man.get("items") or []:
                body = c["items"][0]["items"][0]["body"]
                services.append((urn, (body.get("service") or [{}])[0].get("id") or body["id"].rsplit("/full/", 1)[0]))
        book = f"{short} ({date_text})"
        for i, (urn, service) in enumerate(services):
            drs = service.rsplit(":", 1)[-1]
            yield {
                "id": f"harvard:{code}/{drs}",
                "source": "harvard",
                "source_id": f"{urns[0]}/{drs}",
                "source_url": f"https://nrs.harvard.edu/urn-3:{urn}",
                "license": "PDM-1.0",
                "title": f"{book}, p. {i + 1}",
                "artist": maker,
                "date_text": date_text,
                "year_start": year,
                "medium": "type specimen book",
                "collection": coll,
                "book_id": f"harvard:{code}",
                "page_no": i + 1,
                "classification": "typography",
                "thumb_url": f"{service}/full/!400,400/0/default.jpg",
                "image_url": f"{service}/full/!1200,1200/0/default.jpg",
                "colors": None,
                "description": None,
                "type_classes": [],
            }
            got += 1
            if got >= limit:
                return
        print(f"  {code}: {len(services)} pages")
        time.sleep(0.5)


# ------------------------------------------------------------------ Wellcome Collection specimen books
# Found in the 2026-12-10 source search (review/source_candidates_2026-12-10.json). Every item is marked PDM by
# Wellcome. IIIF 3 manifests at iiif.wellcomecollection.org/presentation/v3/{bnumber}; only image-service URLs are
# stored. Already live from other sources and left out: Fry 1785, Figgins 1834, Enschede 1768, Fournier's Manuel and
# the Vatican Indice 1628. Left out because its images need a Wellcome sign-in (the image server answers 401):
# Alphabetum Aethiopicum 1631 (cwrqbp65).
WELLCOME_BOOKS = [  # (work id, short title, maker, date_text, year, collection)
    ("jgbqykxe", "A specimen of printing types", "Alexander Wilson & Sons, Glasgow", "1783", 1783, "european"),
    ("fs7bk7f6", "Specimen of printing types", "Stewart & Hutchison, Glasgow", "1833", 1833, "european"),
    ("safjhvsj", "Specimens of black letter", "De Vinne Press, New York", "1887", 1887, "printers"),
    ("jecv3wp9", "Test-types for the determination of the acuteness of vision", "H. Snellen; P. W. van de Weijer, Utrecht", "1862", 1862, "printers"),
    ("bxdr8rbt", "A collection of facsimiles of the types, woodcuts and capital letters used by early printers", "London", "1840", 1840, "printers"),
    ("zkruebta", "Alphabetum Graecum", "Typographia Sacrae Congregationis de Propaganda Fide, Rome", "1771", 1771, "european"),
    ("p9ydtkvx", "Alphabetum Ibericum sive Georgianum", "Typographia Sacrae Congregationis de Propaganda Fide, Rome", "1629", 1629, "european"),  # catalogued as Alphabetum Hebraicum 1771, but the scans are the Georgian alphabet of 1629 (title page, p. 1)
    ("pdjtszeg", "Alphabetum Armenum", "Typographia Sacrae Congregationis de Propaganda Fide, Rome", "1784", 1784, "european"),
    ("axzxz2ua", "Alphabetum veterum Etruscorum", "Typographia Sacrae Congregationis de Propaganda Fide, Rome", "1771", 1771, "european"),
]


def fetch_wellcome_typography(limit: int) -> Iterator[dict]:
    got = 0
    for work, short, maker, date_text, year, coll in WELLCOME_BOOKS:
        w = http("GET", f"{WELLCOME_WORKS}/{work}?include=items")
        locs = [l for it in w.get("items") or [] for l in it.get("locations") or []
                if (l.get("locationType") or {}).get("id") == "iiif-presentation"]
        if not locs or (locs[0].get("license") or {}).get("id") not in ("pdm", "cc-0"):
            print(f"  skip {work}: no open IIIF manifest", file=sys.stderr)
            continue
        man = http("GET", locs[0]["url"].replace("/presentation/v2/", "/presentation/v3/"))
        book = f"{short} ({date_text})"; n = 0
        for c in man.get("items") or []:
            body = c["items"][0]["items"][0]["body"]
            service = (body.get("service") or [{}])[0].get("id") or body["id"].rsplit("/full/", 1)[0]
            n += 1
            key = service.rsplit("/", 1)[-1].split(".")[0].lower()
            yield {
                "id": f"wellcome:{work}/{key}",
                "source": "wellcome",
                "source_id": f"{work}/{key}",
                "source_url": f"https://wellcomecollection.org/works/{work}",
                "license": "PDM-1.0",
                "title": f"{book}, p. {n}",
                "artist": maker,
                "date_text": date_text,
                "year_start": year,
                "medium": "type specimen book",
                "collection": coll,
                "book_id": f"wellcome:{work}",
                "page_no": n,
                "classification": "typography",
                "thumb_url": f"{service}/full/!400,400/0/default.jpg",
                "image_url": f"{service}/full/!1200,1200/0/default.jpg",
                "colors": None,
                "description": None,
                "type_classes": [],
            }
            got += 1
            if got >= limit:
                return
        print(f"  {work}: {n} pages")
        time.sleep(0.5)


# ------------------------------------------------------------------ Newberry Library and Boston Public Library
# Single specimen images, picked and judged by eye on 2026-12-08 (see HANDOFF). Only IIIF URLs are stored.
# Newberry: items in its "Type specimens" format marked "No Copyright - United States" (NoC-US); manifests at
# collections.newberry.org/IIIF3/Presentation/Manifest/{id}. The 10 marked "Copyright Not Evaluated" (Morgan Press,
# Tempo, Eden, Stymie, Phillips) and the 9 multi-page objects (their manifests list no pages) are left out.
# Left out after review: the covers of A Book of Cuts and Roman Scherer, the Alphabetum arabicum and Lutetia title
# pages, the Roman Scherer spread 10v-11r (repeats folios 10v and 11r), and Thorowgood's Four line pica Egyptian and
# Five line pica No. 5 (already live as ia:5987_20220711/220 and ia:20264/48).
# BPL (Digital Commonwealth, "No known copyright restrictions"): image 2 of commonwealth:6h444389x is blank.
SMALL_ITEMS = [  # (source, image id, book key, page, title, artist, date_text, year, collection, type class)
    ("newberry", "2KXJ8ZS8P88QQ", "bernhard", 1, "The Bernhard brushscript, cover", "Bauer Type Foundry, New York", "1928", 1928, "foundries", "script"),
    ("newberry", "2KXJ8ZS8PJKCD", "bernhard", 2, "The Bernhard brushscript, spread", "Bauer Type Foundry, New York", "1928", 1928, "foundries", "script"),
    ("newberry", "2KXJ8ZS8PJ4Z8", "atf-cuts", 1, "Catalogue of electrotyped cuts for various printing purposes, spread", "American Type Founders Company", "c. 1910s", 1910, "atf", "images"),
    ("newberry", "2KXJ8ZS8PT561", "alphabetum-arabicum", 1, "Alphabetum arabicum, spread", "Typographia Medicea, Rome", "1592", 1592, "european", "other"),
    ("newberry", "2KXJ8ZS8X4HE8", "roman-scherer", 1, "S.A. fabrique de caractères en bois, folio 6v", "Roman Scherer, Lucerne", "early 20th century", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8XV9SR", "roman-scherer", 2, "S.A. fabrique de caractères en bois, folio 10v", "Roman Scherer, Lucerne", "early 20th century", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8X4GMQ", "roman-scherer", 3, "S.A. fabrique de caractères en bois, folio 11r", "Roman Scherer, Lucerne", "early 20th century", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8W4SED", "roman-scherer", 4, "S.A. fabrique de caractères en bois, folio 12r", "Roman Scherer, Lucerne", "early 20th century", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8XDVYK", "caslon-wood", 1, "Specimens of wood letter, pp. 22-23", "H. W. Caslon & Co., London", "c. 1900", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8X8247", "caslon-wood", 2, "Specimens of wood letter, pp. 24-25", "H. W. Caslon & Co., London", "c. 1900", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8XVWEI", "caslon-wood", 3, "Specimens of wood letter, pp. 64-65", "H. W. Caslon & Co., London", "c. 1900", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZS8X71Q4", "caslon-wood", 4, "Specimens of wood letter, pp. 136-137", "H. W. Caslon & Co., London", "c. 1900", 1900, "wood", "display"),
    ("newberry", "2KXJ8ZSS1UXQD", "encyclopedie", 1, "Encyclopédie, Imprimerie en lettres, pl. 1 (detail)", "Diderot and d'Alembert, Paris", "1769", 1769, "european", "images"),
    ("newberry", "2KXJ8ZSSI3311", "monotype-alphabets", 1, "Alphabets for students of typography", "Monotype Corporation, London", "c. 1930s", 1930, "european", "display"),
    ("newberry", "2KXJ8ZSSIZL9Q", "monotype-alphabets", 2, "Alphabets for students of typography", "Monotype Corporation, London", "c. 1930s", 1930, "european", "display"),
    ("newberry", "2KXJ8ZSSI3HK2", "lutetia", 1, "Lutetia Romein & Cursief Serie 163, spread", "Joh. Enschedé en Zonen, Haarlem", "c. 1930", 1930, "european", "oldstyle"),
    ("newberry", "2KXJ8ZSSI3LBQ", "lutetia", 2, "Lutetia Romein & Cursief Serie 163, spread", "Joh. Enschedé en Zonen, Haarlem", "c. 1930", 1930, "european", "oldstyle"),
    ("newberry", "2KXJ8ZSSIOBDW", "cooper-black", 1, "Cooper Black type", "Barnhart Brothers & Spindler, Chicago", "c. 1922", 1922, "foundries", "display"),
    ("bpl", "commonwealth:6h444390p", "6h444389x", 1, "Type specimens, sheet", "unknown printer", "c. 1834–1857", 1834, "printers", "modern"),
]


def fetch_small_typography(limit: int) -> Iterator[dict]:
    for n, (src, img, book, page, title, artist, date_text, year, coll, cls) in enumerate(SMALL_ITEMS):
        if n >= limit:
            return
        if src == "newberry":
            service = f"https://collections.newberry.org/IIIF3/Image/{img}"
            row_id, url, lic = f"newberry:{img}", f"https://collections.newberry.org/IIIF3/Presentation/Manifest/{img}", "NoC-US"
            thumb, full = f"{service}/full/400,/0/default.jpg", f"{service}/full/1200,/0/default.jpg"  # level0: width-only sizes
        else:
            service = f"https://iiif.digitalcommonwealth.org/iiif/2/{img}"
            row_id, url, lic = f"bpl:{img.split(':', 1)[1]}", f"https://www.digitalcommonwealth.org/search/commonwealth:{book}", "NKC"
            thumb, full = f"{service}/full/!400,400/0/default.jpg", f"{service}/full/!1200,1200/0/default.jpg"
        yield {
            "id": row_id, "source": src, "source_id": img, "source_url": url, "license": lic,
            "title": title, "artist": artist, "date_text": date_text, "year_start": year,
            "medium": "type specimen", "collection": coll, "book_id": f"{src}:{book}", "page_no": page,
            "classification": "typography", "thumb_url": thumb, "image_url": full,
            "colors": None, "description": None,
            "type_classes": ["images"] if cls == "images" else [cls],
        }


# ------------------------------------------------------------------ Writing books, alphabets and lettering
# Cooper Hewitt (Smithsonian Open Access, CC0) and the Met (Open Access, CC0); picked and judged by eye on 2026-12-09
# (see HANDOFF). The kept items, with their classes, are in lettering_items.json. Cooper Hewitt images are served by
# the Smithsonian IIIF server (ids.si.edu); Met images are the Met's own web-large JPEGs. Nothing is copied.
def fetch_lettering(limit: int) -> Iterator[dict]:
    items = json.load(open(Path(__file__).parent / "lettering_items.json"))
    for n, it in enumerate(items):
        if n >= limit:
            return
        src, img = it["source"], it["image"]
        if src == "si":
            service = f"https://ids.si.edu/ids/iiif/{img}"
            # ids.si.edu will not upscale: scans smaller than 1200 px (max_px) are served at full size.
            big = "full" if it.get("max_px", 9999) < 1200 else "!1200,1200"
            row_id, thumb, full = f"si:{img}", f"{service}/full/!400,400/0/default.jpg", f"{service}/full/{big}/0/default.jpg"
        else:
            row_id, thumb, full = f"met:{it['object']}/{it['page']}" if it.get("multi") else f"met:{it['object']}", img, img
        yield {
            "id": row_id, "source": src, "source_id": img if src == "si" else row_id[4:], "source_url": it["url"],
            "license": "CC0-1.0", "title": it["title"], "artist": it["artist"], "date_text": it["date_text"],
            "year_start": it["year"], "medium": "lettering", "collection": "lettering",
            "book_id": f"{src}:{it['book']}", "page_no": it["page"], "classification": "typography",
            "thumb_url": thumb, "image_url": full, "colors": None, "description": None,
            "type_classes": ["images"] if it["cls"] == "images" else [it["cls"]],
        }


# --------------------------------------------------------------------------- main

FETCHERS = {
    "nga": lambda limit, refresh: fetch_nga(limit, refresh),
    "cma": lambda limit, refresh: fetch_cma(limit),
    "wellcome": lambda limit, refresh: fetch_wellcome(limit),
    "rijks": lambda limit, refresh: fetch_rijks(limit),
    "loc": lambda limit, refresh: fetch_loc(limit),
    "typography": lambda limit, refresh: fetch_typography(limit),
    "loc_typography": lambda limit, refresh: fetch_loc_typography(limit),
    "commons_typography": lambda limit, refresh: fetch_commons_typography(limit),
    "mdz_typography": lambda limit, refresh: fetch_mdz_typography(limit),
    "polona_typography": lambda limit, refresh: fetch_polona_typography(limit),
    "harvard_typography": lambda limit, refresh: fetch_harvard_typography(limit),
    "wellcome_typography": lambda limit, refresh: fetch_wellcome_typography(limit),
    "small_typography": lambda limit, refresh: fetch_small_typography(limit),
    "lettering": lambda limit, refresh: fetch_lettering(limit),
}


def main() -> int:
    load_env(ROOT / ".env")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=int(os.environ.get("IMPORT_LIMIT", 2000)),
                    help="max items per museum (default 2000, env IMPORT_LIMIT)")
    ap.add_argument("--sources", default="nga,cma", help="comma list: nga,cma,wellcome,rijks,loc,typography,loc_typography,commons_typography,mdz_typography,polona_typography,harvard_typography,wellcome_typography,small_typography,lettering")
    ap.add_argument("--refresh", action="store_true", help="re-download cached NGA data files")
    ap.add_argument("--batch", type=int, default=500, help="upsert batch size")
    ap.add_argument("--dry-run", metavar="FILE", help="write JSONL to FILE instead of Supabase")
    ap.add_argument("--books", help="typography / mdz_typography / polona_typography: only these Internet Archive, BSB or Polona ids (comma list). Use it when adding\n"
                    "books: re-importing every book would bring back pages deleted in review.")
    args = ap.parse_args()
    if args.books:
        os.environ["TYPE_BOOKS_ONLY"] = args.books

    if args.dry_run:
        sink = JsonlSink(args.dry_run)
    else:
        url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            print("Missing SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY (set them in .env) "
                  "or use --dry-run FILE.", file=sys.stderr)
            return 1
        sink = SupabaseSink(url, key, args.batch)

    for src in [s.strip() for s in args.sources.split(",") if s.strip()]:
        if src not in FETCHERS:
            print(f"Unknown source {src!r}", file=sys.stderr)
            return 1
        print(f"[{src}] fetching up to {args.limit} items…")
        start, n = time.time(), 0
        for item in FETCHERS[src](args.limit, args.refresh):
            sink.add(item)
            n += 1
        sink.flush()
        print(f"[{src}] {n} items in {time.time() - start:.0f}s")

    print(f"Done. {sink.written} items written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
