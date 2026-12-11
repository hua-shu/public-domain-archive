(() => {
  "use strict";

  const { SUPABASE_URL, SUPABASE_ANON_KEY } = window.ARCHIVE_CONFIG || {};
  const PAGE_SIZE = 60;
  const SOURCE_NAMES = {
    nga: "National Gallery of Art",
    cma: "Cleveland Museum of Art",
    rijks: "Rijksmuseum",
    wellcome: "Wellcome Collection",
    loc: "Library of Congress",
    si: "Cooper Hewitt, Smithsonian",
    nypl: "New York Public Library",
    ia: "Internet Archive",
    commons: "Wikimedia Commons",
    mdz: "Bayerische Staatsbibliothek (MDZ)",
    polona: "Polona (Biblioteka Narodowa)",
    newberry: "Newberry Library",
    bpl: "Boston Public Library",
    met: "The Metropolitan Museum of Art",
    harvard: "Houghton Library, Harvard",
  };
  const LICENSES = {
    "CC0-1.0": ["CC0 — public domain", "https://creativecommons.org/publicdomain/zero/1.0/"],
    "PDM-1.0": ["Public Domain Mark", "https://creativecommons.org/publicdomain/mark/1.0/"],
    NKR: ["No known restrictions", "https://www.loc.gov/free-to-use/"],
    "PD-US": ["Public domain in the US", null],
    "NoC-US": ["No copyright in the United States", "https://rightsstatements.org/vocab/NoC-US/1.0/"],
    NKC: ["No known copyright restrictions", "https://rightsstatements.org/vocab/NKC/1.0/"],
    // BSB (MDZ) scans: the books are public domain; BSB asks that its scans not be used commercially.
    "NoC-NC-1.0": ["No copyright, non-commercial use only", "https://rightsstatements.org/vocab/NoC-NC/1.0/"],
    "CC-BY-NC-SA-4.0": ["CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"],
  };
  const PLACEHOLDERS = {
    art: "Search titles, artists, materials…",
    typography: "Search typefaces, e.g. Caslon, Cheltenham, Bodoni…",
  };

  const ERA_LABELS = { ",1699": "Before 1700", "1700,1799": "1700s", "1800,1899": "1800s", "1900,1950": "1900 to 1950", "1951,": "After 1950" };
  const TYPE_CLASS_LABELS = {"blackletter": "Blackletter", "oldstyle": "Oldstyle serif", "transitional": "Transitional serif", "modern": "Modern serif (Didone)", "slab": "Slab serif", "grotesque": "Grotesque sans", "geometric": "Geometric sans", "humanist": "Humanist sans", "engraved": "Copperplate & engravers", "script": "Script", "display": "Display & decorative", "ornament": "Ornaments & borders", "initials": "Initials & decorated letters", "other": "Other", "images": "Images"};
  // Pictorial pages (stock cuts, emblems, seals) carry only "images" and stay hidden until that chip is on.
  const DEFAULT_TYPE_CLASSES = Object.keys(TYPE_CLASS_LABELS).filter((c) => c !== "images");
  const COLLECTION_LABELS = {"atf": "American Type Founders", "wood": "Wood type", "foundries": "Other American foundries", "linotype": "Linotype", "printers": "Printers' type books", "european": "European foundries & printers", "lettering": "Alphabets & writing books"};
  // Art movements (Art section), from the artists' Wikidata movements; see importer/movements/groups.py.
  const MOVEMENT_LABELS = {"gothic": "Gothic", "renaissance": "Renaissance", "mannerism": "Mannerism", "baroque": "Baroque", "dutch-golden-age": "Dutch Golden Age", "rococo": "Rococo", "neoclassicism": "Neoclassicism", "romanticism": "Romanticism", "academic": "Academic art", "realism": "Realism", "barbizon": "Barbizon School", "hague": "Hague School", "hudson-river": "Hudson River School", "pre-raphaelite": "Pre-Raphaelites", "orientalism": "Orientalism", "aestheticism": "Aestheticism", "impressionism": "Impressionism", "post-impressionism": "Post-Impressionism", "symbolism": "Symbolism", "japonisme": "Japonisme", "ukiyo-e": "Ukiyo-e", "art-nouveau": "Art Nouveau", "ashcan": "Ashcan School", "expressionism": "Expressionism", "pictorialism": "Pictorialism", "modernism": "Modernism"};
  // Painting colors (shown when the Painting chip is on); see importer/colors/.
  const COLOR_LABELS = {"red": "Red", "orange": "Orange", "yellow": "Yellow", "green": "Green", "blue": "Blue", "pink": "Pink & purple", "brown": "Brown", "black": "Black", "white": "White & cream", "gray": "Gray"};
  const SORT_LABELS = { shuffle: "Shuffled", oldest: "Oldest first", newest: "Newest first", title: "Title A–Z" };
  const ITEM_FIELDS = "id,source,source_id,source_url,license,title,artist,date_text,year_start,medium,classification,thumb_url,image_url,type_classes,book_id,page_no,colors";

  const $ = (id) => document.getElementById(id);
  const chipsOf = (attr) => [...document.querySelectorAll(`.sidebar .chip[data-${attr}]`)];
  const els = {
    form: $("search-form"), q: $("q"),
    sortChips: chipsOf("sort"), mediumChips: chipsOf("medium"), tclassChips: chipsOf("tclass"), collChips: chipsOf("coll"), movementChips: chipsOf("movement"), colorChips: chipsOf("color"), eraChips: chipsOf("era"), sourceChips: chipsOf("source"),
    sections: [...document.querySelectorAll("[data-section]")],
    sidebar: $("sidebar"), gMedium: $("g-medium"), gTclass: $("g-tclass"), gColl: $("g-coll"), gArchive: $("g-archive"), gMovement: $("g-movement"), gColor: $("g-color"), clear: $("clear"),
    toggle: $("filters-toggle"), sideClose: $("side-close"), sideDone: $("side-done"), active: $("active"),
    intro: $("intro"),
    grid: $("grid"), status: $("status"), count: $("count"), sentinel: $("sentinel"),
    dialog: $("detail"), dImg: $("d-img"), dTitle: $("d-title"), dArtist: $("d-artist"),
    dSource: $("d-source"), dDate: $("d-date"), dMedium: $("d-medium"), dClass: $("d-class"), dMovement: $("d-movement"), dMovementLabel: $("d-movement-label"), dColors: $("d-colors"), dColorsLabel: $("d-colors-label"),
    dLink: $("d-link"), dLicense: $("d-license"), dFull: $("d-full"), dPrev: $("d-prev"), dNext: $("d-next"), dClose: $("d-close"),
    dPos: $("d-pos"), dMedia: $("d-media"),
    dSave: $("d-save"), dSavedNote: $("d-saved-note"), dSavedGo: $("d-saved-go"), dNoteWrap: $("d-note-wrap"), dNote: $("d-note"),
    dBook: $("d-book"), dBookStrip: $("d-book-strip"), dBookAll: $("d-book-all"),
    savedCount: $("saved-count"), savedActions: $("saved-actions"), savedIntro: $("saved-intro"),
    copySaved: $("copy-saved"), downloadSaved: $("download-saved"),
  };

  const state = {
    section: "typography", q: "", sources: [], media: [], typeClasses: [], collections: [], movements: [], colors: [], era: "", sort: "", seed: "",
    book: "", bookLabel: "",
    items: [], total: null, loading: false, done: false, reqId: 0, controller: null,
    openIndex: -1,
  };

  // ---------------------------------------------------------------- API

  function headers() {
    const h = { "Content-Type": "application/json", apikey: SUPABASE_ANON_KEY };
    if (SUPABASE_ANON_KEY && !SUPABASE_ANON_KEY.startsWith("sb_")) h.Authorization = `Bearer ${SUPABASE_ANON_KEY}`;
    return h;
  }

  async function searchItems(offset, signal) {
    const [yMin, yMax] = state.era ? state.era.split(",") : ["", ""];
    const typo = state.section === "typography";
    const body = {
      q: state.q || null,
      sources: !typo && state.sources.length ? state.sources : null,
      year_min: yMin === "" ? null : Number(yMin),
      year_max: yMax === "" || yMax === undefined ? null : Number(yMax),
      medium: typo ? "typography" : null,
      media: !typo && state.media.length ? state.media : null,
      movements: !typo && state.movements.length ? state.movements : null,
      // Only paintings have measured colors, so a color choice shows paintings.
      color_tags: !typo && state.colors.length ? state.colors : null,
      // Typography pages live in their own section, so Art leaves them out.
      exclude_medium: typo ? null : "typography",
      // type_classes matches any overlap, so "no chip" means every class except images.
      type_classes: typo ? (state.typeClasses.length ? state.typeClasses : DEFAULT_TYPE_CLASSES) : null,
      collections: typo && state.collections.length ? state.collections : null,
      // A single book reads in page order unless another sort is chosen.
      book: typo && state.book ? state.book : null,
      sort: state.sort || (typo && state.book ? "page" : null),
      seed: state.sort === "shuffle" ? state.seed : null,
      result_limit: PAGE_SIZE,
      result_offset: offset,
    };
    // Only send `movements` when set, so databases without migration 011 keep working.
    if (!body.movements) delete body.movements;
    if (!body.color_tags) delete body.color_tags;  // likewise for migration 012
    const call = (b) => fetch(`${SUPABASE_URL.replace(/\/$/, "")}/rest/v1/rpc/search_items`, {
      method: "POST", headers: headers(), body: JSON.stringify(b), signal,
    });
    // A cold database can hit the 3-second statement limit on its first query
    // (HTTP 500/503/504); the same query is fast once warm, so retry twice.
    const callRetry = async (b) => {
      for (let attempt = 0; ; attempt++) {
        try {
          const r = await call(b);
          if (r.status < 500 || attempt >= 2) return r;
        } catch (err) {
          if (err.name === "AbortError" || attempt >= 2) throw err;
        }
        await new Promise((ok) => setTimeout(ok, 300 * (attempt + 1)));
        if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
      }
    };
    let res = await callRetry(body);
    // Database without migration 005 (no media/sort/seed): retry with what it understands.
    if (res.status === 404) {
      const { media, sort, seed, type_classes, collections, book, movements, color_tags, ...rest } = body;
      if (!rest.medium && media && media.length === 1) rest.medium = media[0];
      res = await callRetry(rest);
    }
    if (!res.ok) throw new Error(`Search failed (${res.status}): ${await res.text()}`);
    return res.json();
  }

  // ---------------------------------------------------------------- URL state

  function readUrl() {
    const p = new URLSearchParams(location.search);
    const sec = p.get("section") === "saved" ? "favorites" : p.get("section");  // old links used "saved"
    state.section = ["art", "favorites"].includes(sec) ? sec : "typography";  // Typography is the landing section
    state.q = p.get("q") || "";
    const list = (k) => (p.get(k) || "").split(",").filter(Boolean);
    state.sources = list("source");
    state.media = list("medium");
    state.typeClasses = list("class").filter((c) => TYPE_CLASS_LABELS[c]);
    state.collections = list("collection").filter((c) => COLLECTION_LABELS[c]);
    state.movements = list("movement").filter((c) => MOVEMENT_LABELS[c]);
    state.colors = list("color").filter((c) => COLOR_LABELS[c]);
    state.era = p.get("era") || "";
    state.sort = SORT_LABELS[p.get("sort")] ? p.get("sort") : "";
    state.seed = p.get("seed") || newSeed();
    state.book = p.get("book") || "";
    state.bookLabel = "";
    return p.get("item");
  }

  function writeUrl(itemId) {
    const p = new URLSearchParams();
    if (state.section !== "typography") p.set("section", state.section);
    if (state.q) p.set("q", state.q);
    if (state.media.length) p.set("medium", state.media.join(","));
    if (state.collections.length) p.set("collection", state.collections.join(","));
    if (state.movements.length) p.set("movement", state.movements.join(","));
    if (state.colors.length) p.set("color", state.colors.join(","));
    if (state.typeClasses.length) p.set("class", state.typeClasses.join(","));
    if (state.era) p.set("era", state.era);
    if (state.sources.length) p.set("source", state.sources.join(","));
    if (state.book && state.section === "typography") p.set("book", state.book);
    if (state.sort) p.set("sort", state.sort);
    if (state.sort === "shuffle") p.set("seed", state.seed);
    if (itemId) p.set("item", itemId);
    const qs = p.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  }

  function syncControls() {
    els.q.value = state.q;
    const press = (chips, on) => chips.forEach((c) => c.setAttribute("aria-pressed", String(on(c.dataset))));
    press(els.sortChips, (d) => d.sort === state.sort);
    press(els.mediumChips, (d) => state.media.includes(d.medium));
    press(els.tclassChips, (d) => state.typeClasses.includes(d.tclass));
    press(els.collChips, (d) => state.collections.includes(d.coll));
    press(els.movementChips, (d) => state.movements.includes(d.movement));
    press(els.colorChips, (d) => state.colors.includes(d.color));
    press(els.eraChips, (d) => d.era === state.era);
    press(els.sourceChips, (d) => state.sources.includes(d.source));
    // With no search words "Best match" is just the default mixed order.
    els.sortChips[0].textContent = state.q ? "Best match" : "Mixed";
    const typo = state.section === "typography";
    const saved = state.section === "favorites";
    els.savedActions.hidden = !saved;
    els.savedIntro.hidden = !saved;
    els.sections.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.section === state.section)));
    els.gMedium.hidden = typo;
    els.gArchive.hidden = typo;
    els.gMovement.hidden = typo;
    els.gColor.hidden = typo;
    els.gTclass.hidden = !typo;
    els.gColl.hidden = !typo;
    els.intro.hidden = !typo || Boolean(state.book);
    renderActive();
    els.q.placeholder = PLACEHOLDERS[state.section] || PLACEHOLDERS.art;
    document.body.dataset.section = state.section;
    renderSavedCount();
  }

  function newSeed() { return Math.random().toString(36).slice(2, 8); }

  function activeFilters() {
    const typo = state.section === "typography";
    const out = [];
    if (!typo) {
      state.media.forEach((m) => out.push({ label: chipLabel(els.mediumChips, "medium", m), clear: () => { state.media = state.media.filter((x) => x !== m); } }));
      state.colors.forEach((c) => out.push({ label: COLOR_LABELS[c], clear: () => { state.colors = state.colors.filter((x) => x !== c); } }));
      state.movements.forEach((m) => out.push({ label: MOVEMENT_LABELS[m], clear: () => { state.movements = state.movements.filter((x) => x !== m); } }));
      state.sources.forEach((s) => out.push({ label: SOURCE_NAMES[s] || s, clear: () => { state.sources = state.sources.filter((x) => x !== s); } }));
    }
    if (typo && state.book) {
      out.push({ label: `Book: ${state.bookLabel || "loading…"}`, clear: () => { state.book = ""; state.bookLabel = ""; } });
    }
    if (typo) {
      state.collections.forEach((c) => out.push({ label: COLLECTION_LABELS[c], clear: () => { state.collections = state.collections.filter((x) => x !== c); } }));
      state.typeClasses.forEach((c) => out.push({ label: TYPE_CLASS_LABELS[c], clear: () => { state.typeClasses = state.typeClasses.filter((x) => x !== c); } }));
    }
    if (state.era) out.push({ label: ERA_LABELS[state.era] || state.era.replace(",", "–"), clear: () => { state.era = ""; } });
    if (state.sort) out.push({ label: SORT_LABELS[state.sort], clear: () => { state.sort = ""; } });
    return out;
  }

  function chipLabel(chips, attr, value) {
    return chips.find((c) => c.dataset[attr] === value)?.textContent || value;
  }

  function renderActive() {
    const filters = activeFilters();
    els.active.replaceChildren(...filters.map((f) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "pill";
      b.textContent = f.label;
      b.setAttribute("aria-label", `Remove filter: ${f.label}`);
      b.addEventListener("click", () => { f.clear(); update(); });
      return b;
    }));
    els.clear.hidden = filters.length === 0;
    els.toggle.textContent = filters.length ? `Filters (${filters.length})` : "Filters";
  }

  function update() {
    syncControls();
    resetAndLoad();
  }

  // ---------------------------------------------------------------- render

  const fmt = new Intl.NumberFormat();

  // On Netlify, thumbnails go through Netlify's image CDN: it resizes them to the
  // tile size, converts to WebP/AVIF and caches them at the edge, so a slow museum
  // server (Internet Archive renders each page on request) is only hit once.
  // Locally there is no CDN, so the museum URL is used as is.
  // Netlify's image CDN exists only on Netlify; elsewhere (GitHub Pages, localhost) load thumbnails directly.
  const USE_IMAGE_CDN = /\.netlify\.app$/.test(location.hostname);
  function thumbSrc(url) {
    if (!USE_IMAGE_CDN || !url) return url;
    return `/.netlify/images?url=${encodeURIComponent(url)}&w=400&q=72`;
  }

  function cardFor(item, index) {
    const li = document.createElement("li");
    li.className = "card";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.dataset.index = index;
    btn.setAttribute("aria-label", [item.title, item.artist, item.date_text].filter(Boolean).join(", "));

    const frame = document.createElement("div");
    frame.className = "frame";
    const img = document.createElement("img");
    img.loading = "lazy";
    img.decoding = "async";
    img.alt = item.title || "";
    img.addEventListener("load", () => img.classList.add("loaded"));
    // Keep the tile (hiding it collapses the grid and re-triggers infinite scroll in a loop).
    img.addEventListener("error", () => {
      // If the image CDN can't fetch it, try the museum's own URL before giving up.
      if (USE_IMAGE_CDN && img.dataset.direct !== "1") { img.dataset.direct = "1"; img.src = item.thumb_url; return; }
      li.classList.add("broken"); img.remove();
    });
    if (index < 12) img.fetchPriority = "high";
    img.src = thumbSrc(item.thumb_url);
    frame.append(img);

    const cap = document.createElement("div");
    cap.className = "cap";
    const t = document.createElement("div");
    t.className = "t";
    t.textContent = item.title || "Untitled";
    const a = document.createElement("div");
    a.className = "a";
    a.textContent = [item.artist, item.date_text].filter(Boolean).join(" · ");
    cap.append(t, a);

    if (state.section === "favorites") {
      const note = saves.get(item.id)?.note;
      if (note) {
        const n = document.createElement("div");
        n.className = "n";
        n.textContent = note;
        cap.append(n);
      }
    }
    btn.append(frame, cap);
    li.append(btn);
    li.classList.toggle("is-saved", saves.has(item.id));
    li.dataset.id = item.id;
    return li;
  }

  function renderCount() {
    if (state.total === null) { els.count.textContent = ""; return; }
    // The database counts up to 10,001 matches, so anything above 10,000 shows as "10,000+".
    const n = state.total > 10000 ? `${fmt.format(10000)}+` : fmt.format(state.total);
    const noun = state.section === "favorites" ? (state.total === 1 ? "favorite" : "favorites") : state.total === 1 ? "work" : "works";
    els.count.textContent = `${n} ${noun}`;
  }

  function setStatus(text) { els.status.textContent = text; }

  // ---------------------------------------------------------------- loading

  function resetAndLoad() {
    state.controller?.abort();
    state.items = [];
    state.total = null;
    state.done = false;
    state.loading = false;
    els.grid.replaceChildren();
    renderCount();
    writeUrl();
    if (state.section === "favorites") { renderSaved(); return; }
    loadMore();
  }

  // The Favorites section lists the pages saved in this browser, newest first.
  function renderSaved() {
    state.items = [...saves.values()].sort((a, b) => b.saved_at.localeCompare(a.saved_at)).map((s) => s.item);
    state.total = state.items.length;
    state.done = true;
    els.grid.replaceChildren(...state.items.map((it, i) => cardFor(it, i)));
    renderCount();
    els.copySaved.disabled = els.downloadSaved.disabled = state.items.length === 0;
    setStatus(state.items.length ? "" : "No favorites yet. Open any page and press Save.");
  }

  // Returns the in-flight request when one is running, so callers (Next in the
  // detail view, shared links) can wait for it instead of giving up.
  function loadMore() {
    if (state.loading) return state.pending;
    if (state.done) return Promise.resolve();
    state.pending = fetchMore();
    return state.pending;
  }

  async function fetchMore() {
    if (!SUPABASE_URL || SUPABASE_URL.includes("YOUR-PROJECT")) {
      setStatus("Set SUPABASE_URL and SUPABASE_ANON_KEY in config.js.");
      return;
    }
    state.loading = true;
    const reqId = ++state.reqId;
    state.controller = new AbortController();
    setStatus("Loading…");
    try {
      const rows = await searchItems(state.items.length, state.controller.signal);
      if (reqId !== state.reqId) return;
      state.total = rows.length ? Number(rows[0].total_count) : state.items.length ? state.total : 0;
      const frag = document.createDocumentFragment();
      rows.forEach((r, i) => frag.append(cardFor(r, state.items.length + i)));
      state.items.push(...rows);
      els.grid.append(frag);
      if (state.book && !state.bookLabel && rows[0]) { state.bookLabel = bookLabel(rows[0]); renderActive(); }
      state.done = rows.length < PAGE_SIZE;
      renderCount();
      setStatus(state.items.length === 0 ? "No works match. Try fewer words or clear a filter." : "");
    } catch (err) {
      if (err.name === "AbortError") return;
      console.error(err);
      setStatus("Couldn’t load results. Check your connection and try again.");
    } finally {
      if (reqId === state.reqId) state.loading = false;
    }
    // Keep filling if the sentinel is still visible (tall screens).
    if (!state.done && isSentinelVisible()) loadMore();
  }

  function isSentinelVisible() {
    const r = els.sentinel.getBoundingClientRect();
    return r.top < window.innerHeight + 800;
  }

  new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) loadMore();
  }, { rootMargin: "800px 0px" }).observe(els.sentinel);

  // ---------------------------------------------------------------- detail

  function openDetail(index) {
    const item = state.items[index];
    if (!item) return;
    state.openIndex = index;
    els.dImg.removeAttribute("src");
    els.dImg.src = item.image_url;
    els.dImg.alt = item.title || "";
    els.dSource.textContent = SOURCE_NAMES[item.source] || item.source;
    els.dTitle.textContent = item.title || "Untitled";
    els.dArtist.textContent = item.artist || "Unknown artist";
    els.dDate.textContent = item.date_text || "—";
    els.dMedium.textContent = item.medium || "—";
    const tc = (item.type_classes || []).map((c) => TYPE_CLASS_LABELS[c] || c);
    els.dClass.textContent = item.classification === "typography"
      ? (tc.length ? tc.join(", ") : "Not classified")
      : item.classification ? item.classification[0].toUpperCase() + item.classification.slice(1) : "—";
    const mv = (item.movements || []).map((m) => MOVEMENT_LABELS[m] || m);
    els.dMovement.textContent = mv.join(", ");
    els.dMovement.hidden = els.dMovementLabel.hidden = !mv.length;
    const pal = (item.colors && item.colors.palette) || [];
    els.dColors.replaceChildren(...pal.map(([hex, share]) => {
      const sw = document.createElement("span");
      sw.className = "swatch"; sw.style.background = hex; sw.title = `${hex} · ${Math.round(share * 100)}%`;
      return sw;
    }));
    els.dColors.hidden = els.dColorsLabel.hidden = !pal.length;
    els.dLink.href = item.source_url;
    els.dLink.textContent = `View at ${SOURCE_NAMES[item.source] || "museum"} ↗`;
    els.dFull.href = item.image_url;
    const [licLabel, licUrl] = LICENSES[item.license] || [item.license || "Public domain", item.source_url];
    els.dLicense.textContent = licLabel;
    els.dLicense.href = licUrl || item.source_url;
    renderSaveControls(item);
    renderBookStrip(item);
    els.dPrev.disabled = index <= 0;
    els.dNext.disabled = index >= state.items.length - 1 && state.done;
    const total = state.total === null ? null : state.total > 10000 ? `${fmt.format(10000)}+` : fmt.format(state.total);
    els.dPos.textContent = total ? `${fmt.format(index + 1)} of ${total}` : "";
    // Warm the cache so the next and previous images appear without a wait.
    [index + 1, index - 1].forEach((i) => { if (state.items[i]) new Image().src = state.items[i].image_url; });
    if (!els.dialog.open) els.dialog.showModal();
    writeUrl(item.id);
    // Prefetch more results when nearing the end.
    if (index >= state.items.length - 5) loadMore();
  }

  // ---------------------------------------------------------------- books

  // "Desk Book of Type Specimens (1898)" from "Outing Series — Desk Book … (1898), p. 400".
  function bookLabel(item) {
    if (/, p\. \d+$/.test(item.title || "")) return item.title.replace(/^.* — /, "").replace(/, p\. \d+$/, "");
    return [item.artist, item.date_text].filter(Boolean).join(", ") || "This book";
  }

  let stripReq = 0;
  async function renderBookStrip(item) {
    const req = ++stripReq;
    els.dBook.hidden = !item.book_id;
    // Single specimen sheets (no page numbers) are grouped by publisher and year, not by book.
    $("d-book-h").textContent = item.page_no ? "From this book" : "More from this publisher";
    els.dBookAll.textContent = item.page_no ? "See all pages" : "See all";
    els.dBookStrip.replaceChildren();
    if (!item.book_id) return;
    // A few pages either side of this one, in page order.
    const near = item.page_no
      ? `&page_no=gte.${Math.max(1, item.page_no - 4)}&order=page_no.asc,id.asc`
      : `&id=gte.${encodeURIComponent(item.id)}&order=id.asc`;  // single leaves without page numbers
    try {
      const res = await fetch(`${SUPABASE_URL.replace(/\/$/, "")}/rest/v1/items?select=${ITEM_FIELDS}` +
        `&book_id=eq.${encodeURIComponent(item.book_id)}${near}&limit=9`, { headers: headers() });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const rows = await res.json();
      if (req !== stripReq) return;
      if (rows.length <= 1) { els.dBook.hidden = true; return; }
      els.dBookStrip.replaceChildren(...rows.map((r) => {
        const li = document.createElement("li");
        const b = document.createElement("button");
        b.type = "button";
        b.title = r.page_no ? `Page ${r.page_no}` : r.title;
        b.setAttribute("aria-label", r.page_no ? `Page ${r.page_no}` : r.title);
        if (r.id === item.id) b.setAttribute("aria-current", "page");
        const img = document.createElement("img");
        img.loading = "lazy";
        img.alt = "";
        img.src = thumbSrc(r.thumb_url);
        img.addEventListener("error", () => { if (img.src !== r.thumb_url) img.src = r.thumb_url; });
        const n = document.createElement("span");
        n.textContent = r.page_no ? `p. ${r.page_no}` : "";
        b.append(img, n);
        b.addEventListener("click", () => { if (r.id !== item.id) openInBook(r, item); });
        li.append(b);
        return li;
      }));
    } catch (e) {
      console.error(e);
      if (req === stripReq) els.dBook.hidden = true;
    }
  }

  // Switch the grid to one book in page order and open `target` in it, so the
  // arrows then page through the book.
  async function openInBook(target, from = target) {
    state.section = "typography";
    state.q = ""; state.typeClasses = []; state.collections = []; state.era = ""; state.sort = "";
    state.book = target.book_id;
    state.bookLabel = bookLabel(from);
    syncControls();
    resetAndLoad();
    await state.pending;
    // Long books: load further pages until the target is in the grid.
    let idx = state.items.findIndex((i) => i.id === target.id);
    for (let guard = 0; idx < 0 && !state.done && guard < 30; guard++) {
      await loadMore();
      idx = state.items.findIndex((i) => i.id === target.id);
    }
    if (idx >= 0) openDetail(idx);
    else { state.items.unshift(target); els.grid.prepend(cardFor(target, 0)); openDetail(0); }
  }

  els.dBookAll.addEventListener("click", () => {
    const item = state.items[state.openIndex];
    if (item) openInBook(item);
  });

  // ---------------------------------------------------------------- saved pages
  // Saved pages and notes live in this browser (localStorage); nothing is sent anywhere.

  const SAVE_KEY = "pda.saved.v1";
  const SAVE_FIELDS = ITEM_FIELDS.split(",");
  const saves = new Map();
  try {
    for (const s of JSON.parse(localStorage.getItem(SAVE_KEY) || "[]")) if (s?.item?.id) saves.set(s.item.id, s);
  } catch (e) { console.error("Couldn't read saved pages", e); }

  function persistSaves() {
    try {
      localStorage.setItem(SAVE_KEY, JSON.stringify([...saves.values()]));
    } catch (e) {
      console.error(e);
      setStatus("Couldn't save in this browser (storage full or blocked).");
    }
  }

  function renderSavedCount() {
    els.savedCount.textContent = saves.size ? ` ${fmt.format(saves.size)}` : "";
  }

  function toggleSave(item) {
    if (saves.has(item.id)) {
      saves.delete(item.id);
    } else {
      const snapshot = Object.fromEntries(SAVE_FIELDS.map((k) => [k, item[k] ?? null]));
      saves.set(item.id, { item: snapshot, note: "", saved_at: new Date().toISOString() });
    }
    persistSaves();
    renderSavedCount();
    els.grid.querySelector(`li[data-id="${CSS.escape(item.id)}"]`)?.classList.toggle("is-saved", saves.has(item.id));
    renderSaveControls(item);
    if (saves.has(item.id)) {
      els.dSavedNote.hidden = false;
      clearTimeout(savedNoteTimer);
      savedNoteTimer = setTimeout(() => { els.dSavedNote.hidden = true; }, 6000);
      els.dNote.focus({ preventScroll: true });
    }
  }
  let savedNoteTimer = 0;

  els.dSavedGo.addEventListener("click", () => {
    els.dSavedNote.hidden = true;
    state.section = "favorites";
    closeDetail();
    update();
  });

  function renderSaveControls(item) {
    const saved = saves.has(item.id);
    els.dSave.setAttribute("aria-pressed", String(saved));
    els.dSave.textContent = saved ? "Saved ✓" : "Save";
    els.dSavedNote.hidden = true;
    els.dNoteWrap.hidden = !saved;
    els.dNote.value = saved ? saves.get(item.id).note : "";
  }

  els.dSave.addEventListener("click", () => {
    const item = state.items[state.openIndex];
    if (item) toggleSave(item);
  });
  let noteTimer;
  els.dNote.addEventListener("input", () => {
    const item = state.items[state.openIndex];
    const entry = item && saves.get(item.id);
    if (!entry) return;
    entry.note = els.dNote.value;
    clearTimeout(noteTimer);
    noteTimer = setTimeout(persistSaves, 300);
  });

  // ---------------------------------------------------------------- export

  function savedList() {
    return [...saves.values()].sort((a, b) => b.saved_at.localeCompare(a.saved_at));
  }

  function slug(s) {
    return (s || "untitled").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
      .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "untitled";
  }

  // One entry as Markdown; `image` is the embedded file path (Download) or null (Copy).
  function entryMarkdown(entry, n, image) {
    const it = entry.item;
    const classes = (it.type_classes || []).map((c) => TYPE_CLASS_LABELS[c] || c).join(", ");
    const [licLabel] = LICENSES[it.license] || [it.license || "Public domain"];
    const lines = [`## ${n}. ${it.title || "Untitled"}`, ""];
    if (image) lines.push(`![${(it.title || "").replace(/[\[\]]/g, "")}](${image})`, "");
    if (it.artist) lines.push(`- By: ${it.artist}`);
    if (it.date_text) lines.push(`- Date: ${it.date_text}`);
    if (it.book_id && it.page_no) lines.push(`- Book: ${bookLabel(it)}, page ${it.page_no}`);
    if (classes) lines.push(`- Type: ${classes}`);
    lines.push(`- Source: ${SOURCE_NAMES[it.source] || it.source}, ${it.source_url}`);
    lines.push(`- Image: ${it.image_url}`);
    lines.push(`- License: ${licLabel}`);
    if (entry.note.trim()) lines.push("", `Note: ${entry.note.trim()}`);
    return lines.join("\n");
  }

  function exportHeader(count) {
    const day = new Date().toISOString().slice(0, 10);
    return `# Favorites\n\n${count} ${count === 1 ? "page" : "pages"} saved from Public Domain Archive, ${day}.`;
  }

  async function copySaved() {
    const list = savedList();
    const text = [exportHeader(list.length), ...list.map((e, i) => entryMarkdown(e, i + 1, null))].join("\n\n") + "\n";
    try {
      await navigator.clipboard.writeText(text);
      flash(els.copySaved, "Copied ✓");
    } catch (e) {
      console.error(e);
      setStatus("Couldn't copy. Your browser blocked clipboard access.");
    }
  }

  function flash(btn, text) {
    const old = btn.textContent;
    btn.textContent = text;
    setTimeout(() => { btn.textContent = old; }, 1600);
  }

  const MAX_EXPORT_IMAGES = 200;

  // Fetch one image for the zip. On Netlify it comes through the site's own image
  // CDN (same origin, so museums that block cross-site downloads still work).
  async function fetchImage(url) {
    const tries = USE_IMAGE_CDN ? [`/.netlify/images?url=${encodeURIComponent(url)}&w=1600&fm=jpg&q=85`, url] : [url];
    for (const u of tries) {
      try {
        const res = await fetch(u, { mode: "cors" });
        if (!res.ok) continue;
        const type = res.headers.get("content-type") || "";
        const ext = type.includes("png") ? "png" : type.includes("webp") ? "webp" : "jpg";
        return { data: new Uint8Array(await res.arrayBuffer()), ext };
      } catch (e) { /* try the next URL */ }
    }
    return null;
  }

  let exporting = false;
  async function downloadSaved() {
    if (exporting) return;
    const list = savedList();
    if (!list.length) return;
    exporting = true;
    els.downloadSaved.disabled = true;
    const files = [], sections = [], missing = [];
    let done = 0;
    const withImages = list.slice(0, MAX_EXPORT_IMAGES);
    const results = new Array(withImages.length);
    // A few downloads at a time keeps museum servers happy.
    let next = 0;
    async function worker() {
      while (next < withImages.length) {
        const i = next++;
        results[i] = await fetchImage(withImages[i].item.image_url);
        done++;
        setStatus(`Preparing download… ${done} of ${withImages.length} images`);
      }
    }
    await Promise.all(Array.from({ length: 4 }, worker));
    list.forEach((entry, i) => {
      const r = results[i];
      let path = null;
      if (r) {
        path = `images/${String(i + 1).padStart(3, "0")}-${slug(entry.item.title)}.${r.ext}`;
        files.push({ name: path, data: r.data });
      } else {
        missing.push(entry.item.title || entry.item.id);
      }
      sections.push(entryMarkdown(entry, i + 1, path));
    });
    let head = exportHeader(list.length);
    if (missing.length) head += `\n\n${missing.length} image${missing.length === 1 ? "" : "s"} couldn't be downloaded; ${missing.length === 1 ? "its" : "their"} links are listed below.`;
    const enc = new TextEncoder();
    const json = list.map((e, i) => ({ ...e.item, note: e.note, saved_at: e.saved_at, file: files.find((f) => f.name.startsWith(`images/${String(i + 1).padStart(3, "0")}-`))?.name || null }));
    files.unshift(
      { name: "notes.md", data: enc.encode([head, ...sections].join("\n\n") + "\n") },
      { name: "specimens.json", data: enc.encode(JSON.stringify(json, null, 2) + "\n") },
    );
    const blob = window.makeZip(files);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `favorites-${new Date().toISOString().slice(0, 10)}.zip`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    setStatus(missing.length ? `Downloaded. ${missing.length} image${missing.length === 1 ? "" : "s"} couldn't be fetched; their links are in notes.md.` : "");
    exporting = false;
    els.downloadSaved.disabled = false;
  }

  els.copySaved.addEventListener("click", copySaved);
  els.downloadSaved.addEventListener("click", downloadSaved);

  function closeDetail() {
    if (els.dialog.open) els.dialog.close();
  }

  async function step(delta) {
    const next = state.openIndex + delta;
    if (next < 0) return;
    if (next >= state.items.length) {
      if (state.done) return;
      await loadMore();
    }
    openDetail(next);
  }

  // Open an item from a shared link (?item=nga:123) even if it isn't in the first page.
  async function openFromUrl(itemId) {
    await state.pending;  // look in the first page of results before fetching the item
    const idx = state.items.findIndex((i) => i.id === itemId);
    if (idx >= 0) return openDetail(idx);
    try {
      const res = await fetch(
        `${SUPABASE_URL.replace(/\/$/, "")}/rest/v1/items?id=eq.${encodeURIComponent(itemId)}` +
          `&select=${ITEM_FIELDS}`,
        { headers: headers() },
      );
      const [item] = await res.json();
      if (!item) return;
      state.items.unshift(item);
      els.grid.replaceChildren(...state.items.map((it, i) => cardFor(it, i)));
      openDetail(0);
    } catch (e) { console.error(e); }
  }

  // ---------------------------------------------------------------- events

  let debounce;
  els.q.addEventListener("input", () => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      const v = els.q.value.trim();
      if (v === state.q) return;
      state.q = v;
      update();
    }, 300);
  });
  els.form.addEventListener("submit", (e) => {
    e.preventDefault();
    clearTimeout(debounce);
    state.q = els.q.value.trim();
    update();
  });
  const toggleIn = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  els.sortChips.forEach((c) => c.addEventListener("click", () => {
    // Pressing Shuffle again deals a new order.
    if (c.dataset.sort === "shuffle") state.seed = newSeed();
    state.sort = c.dataset.sort;
    update();
  }));
  els.mediumChips.forEach((c) => c.addEventListener("click", () => { state.media = toggleIn(state.media, c.dataset.medium); update(); }));
  els.collChips.forEach((c) => c.addEventListener("click", () => { state.collections = toggleIn(state.collections, c.dataset.coll); update(); }));
  els.movementChips.forEach((c) => c.addEventListener("click", () => { state.movements = toggleIn(state.movements, c.dataset.movement); update(); }));
  els.colorChips.forEach((c) => c.addEventListener("click", () => { state.colors = toggleIn(state.colors, c.dataset.color); update(); }));
  els.tclassChips.forEach((c) => c.addEventListener("click", () => { state.typeClasses = toggleIn(state.typeClasses, c.dataset.tclass); update(); }));
  els.sourceChips.forEach((c) => c.addEventListener("click", () => { state.sources = toggleIn(state.sources, c.dataset.source); update(); }));
  els.eraChips.forEach((c) => c.addEventListener("click", () => { state.era = state.era === c.dataset.era ? "" : c.dataset.era; update(); }));
  els.clear.addEventListener("click", () => {
    state.media = []; state.sources = []; state.typeClasses = []; state.collections = []; state.movements = []; state.colors = []; state.era = ""; state.sort = "";
    state.book = ""; state.bookLabel = "";
    update();
  });

  // Small screens: the sidebar is a sheet opened from the toolbar.
  function setSheet(open) {
    els.sidebar.classList.toggle("open", open);
    els.toggle.setAttribute("aria-expanded", String(open));
    document.body.classList.toggle("sheet-open", open);
  }
  els.toggle.addEventListener("click", () => setSheet(true));
  els.sideClose.addEventListener("click", () => setSheet(false));
  els.sideDone.addEventListener("click", () => setSheet(false));
  els.sections.forEach((btn) => btn.addEventListener("click", () => {
    if (btn.dataset.section === state.section) return;
    state.section = btn.dataset.section;
    update();
  }));

  els.grid.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-index]");
    if (btn) openDetail(Number(btn.dataset.index));
  });

  els.dClose.addEventListener("click", closeDetail);
  els.dPrev.addEventListener("click", () => step(-1));
  els.dNext.addEventListener("click", () => step(1));
  // Swipe left/right on the image to move through results (touch screens).
  let touchX = null, touchY = null;
  els.dMedia.addEventListener("touchstart", (e) => {
    touchX = e.touches[0].clientX; touchY = e.touches[0].clientY;
  }, { passive: true });
  els.dMedia.addEventListener("touchend", (e) => {
    if (touchX === null) return;
    const dx = e.changedTouches[0].clientX - touchX, dy = e.changedTouches[0].clientY - touchY;
    touchX = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) step(dx < 0 ? 1 : -1);
  });
  els.dialog.addEventListener("click", (e) => { if (e.target === els.dialog) closeDetail(); });
  els.dialog.addEventListener("close", () => {
    if (els.dialog.open) return;  // reopened before this (async) event fired
    const btn = els.grid.querySelector(`button[data-index="${state.openIndex}"]`);
    state.openIndex = -1;
    if (state.section === "favorites") renderSaved();  // reflect unsaves and edited notes
    writeUrl();
    btn?.focus({ preventScroll: true });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && els.sidebar.classList.contains("open")) setSheet(false);
    const typing = e.target.closest?.("textarea, input");
    if (els.dialog.open) {
      if (typing) return;
      if (e.key === "ArrowRight") step(1);
      else if (e.key === "ArrowLeft") step(-1);
    } else if (e.key === "/" && document.activeElement !== els.q) {
      e.preventDefault();
      els.q.focus();
    }
  });

  // ---------------------------------------------------------------- init

  const header = document.querySelector(".top");
  new ResizeObserver(() => {
    document.documentElement.style.setProperty("--header-h", `${header.offsetHeight}px`);
  }).observe(header);

  const initialItem = readUrl();
  syncControls();
  resetAndLoad();
  if (initialItem) openFromUrl(initialItem);
})();
