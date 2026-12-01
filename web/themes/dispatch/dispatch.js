/* Ground Truth 1.7.0, theme "Dispatch": data, routing, the lead and the feed.
   Read-only: GET requests to relative api/ URLs only. Nothing here writes to the server.
   The page is web/dispatch.html; this folder holds only the theme's own CSS and JS. */
(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nf = (n) => (n == null || isNaN(n) ? "–" : Number(n).toLocaleString("en-US"));
  const httpUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);

  // Theatres in plain words: key -> [name, [lon, lat, zoom]]
  const THEATRES = {
    "ukraine-russia": ["Ukraine and Russia", [36.5, 49.2, 4.6]],
    "middle-east": ["Middle East and Gulf", [50.5, 27.5, 4.1]],
    "europe-nato": ["Europe and NATO", [15, 54, 3.4]],
    "americas": ["Americas", [-85, 33, 2.8]],
    "indo-pacific": ["Indo-Pacific", [125, 27, 3.3]],
    "south-asia": ["South and Central Asia", [70, 30, 3.6]],
    "africa": ["Africa", [20, 8, 2.7]],
  };
  // Colour is saved for meaning: five families, not fourteen category colours.
  const FAMILY = {
    violent: ["Attacks", "#b3261e"], military: ["Forces and alerts", "#37474f"], sea: ["At sea", "#1f5f8b"],
    infra: ["Power and networks", "#8a5a00"], words: ["Statements and reports", "#6b7078"],
  };
  const CATS = {
    strike: ["Strike or explosion", "violent"], missile: ["Missile or air defence", "violent"], drone: ["Drone", "violent"],
    casualty: ["Casualties", "violent"], alert: ["Alert or force posture", "military"], forces: ["Forces and equipment", "military"],
    security: ["Security incident", "military"], aviation: ["Aviation", "military"], maritime: ["At sea", "sea"],
    energy: ["Energy and infrastructure", "infra"], cyber: ["Communications or outage", "infra"],
    political: ["Political statement", "words"], report: ["Report", "words"], other: ["Other news", "words"],
  };
  const cat = (k) => CATS[k] || CATS.other;
  const fam = (k) => cat(k)[1];
  const thName = (k) => (THEATRES[k] ? THEATRES[k][0] : "");

  const store = {
    get(k) { try { return localStorage.getItem("gt.dispatch." + k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem("gt.dispatch." + k, v); } catch (e) { /* private mode: the page still works */ } },
  };

  const S = { tz: store.get("tz") === "utc" ? "utc" : "et", events: null, eventsBase: null, summary: null, status: null, analysis: null, alerts: null,
    feeds: {}, entries: [], filter: { theatre: "all", src: "all", kind: "all", video: false }, shown: 60, loadedAt: 0, failed: {},
    lastSeen: Number(store.get("seen")) || 0, route: { view: "home", name: "home", q: {} } };

  // ---------- time ----------
  const zone = () => (S.tz === "utc" ? "UTC" : "America/New_York");
  const zlabel = () => (S.tz === "utc" ? "UTC" : "Eastern");
  // 1.7.1: Eastern times read am/pm ("9:05 PM"); UTC, when chosen, stays on the 24-hour clock.
  const fmtTime = (ms) => (S.tz === "utc" ? new Date(ms).toLocaleTimeString("en-GB", { timeZone: "UTC", hour: "2-digit", minute: "2-digit" })
    : new Date(ms).toLocaleTimeString("en-US", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" }));
  // The analyst writes times in UTC ("05:38Z"). In Eastern mode each gets its Eastern time beside it (as Classic does).
  const zText = (s, ref) => (S.tz === "utc" || !s ? s || "" : String(s).replace(/(^|[^\d:])([01]\d|2[0-3]):([0-5]\d)Z\b(?! \()/g, (m, pre, h, mi) => {
    const d = new Date(Number.isFinite(ref) ? ref : Date.now());
    return `${pre}${h}:${mi}Z (${fmtTime(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), +h, +mi))})`; }));
  const fmtDay = (ms) => new Date(ms).toLocaleDateString("en-GB", { timeZone: zone(), weekday: "long", day: "numeric", month: "long" });
  const fmtDate = (d) => (/^\d{4}-\d{2}-\d{2}$/.test(d || "") ? new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short" }) : String(d || ""));  // a date with no time
  const plural = (n, one, many) => `${nf(n)} ${Number(n) === 1 ? one : many || one + "s"}`;
  const fmtShort = (ms) => new Date(ms).toLocaleDateString("en-GB", { timeZone: zone(), day: "numeric", month: "short" });
  const dayKey = (ms) => new Date(ms).toLocaleDateString("en-CA", { timeZone: zone() });
  const when = (ms) => (dayKey(ms) === dayKey(Date.now()) ? fmtTime(ms) : fmtShort(ms) + ", " + fmtTime(ms));
  // A date-only pin (ts_source "date") names a UTC day and has no clock time. It is shown as a date and sits at the start
  // of that day in the page's zone (dayStart in web/app.js). Where the Classic theme caps that at now, this page caps it
  // an hour back, so a pin with no clock time never sits under "In the last hour". The two "Latest" lists leave these
  // pins out, as the Classic theme's ticker does; the Feed and the map have them.
  function dayStart(ts) {
    const d0 = Math.floor(ts / 864e5) * 864e5;
    if (S.tz === "utc") return d0;
    for (const h of [5, 4]) if (new Date(d0 + h * 36e5).toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit" }) === "00:00") return d0 + h * 36e5;
    return d0 + 5 * 36e5;
  }
  const dayAt = (ts) => Math.min(dayStart(ts), Date.now() - 3600001);
  const dayOnly = (ts) => fmtDate(new Date(ts).toISOString().slice(0, 10));
  const isoMs = (s) => (s ? Date.parse(/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(s) ? s.replace(" ", "T") + "Z" : s) : null);
  function ago(ms) {
    const m = Math.max(0, Math.round((Date.now() - ms) / 60000));
    if (m < 1) return "just now";
    if (m < 60) return m + " min ago";
    if (m < 48 * 60) return Math.round(m / 60) + " h ago";
    return Math.round(m / 1440) + " days ago";
  }

  // ---------- data ----------
  const api = (p) => fetch("api/" + p, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : Promise.reject(new Error(p + " " + r.status))));
  const listeners = {};
  const on = (ev, fn) => (listeners[ev] = listeners[ev] || []).push(fn);
  const emit = (ev, a) => (listeners[ev] || []).forEach((fn) => { try { fn(a); } catch (e) { console.error(e); } });

  // ---------- which feeds this copy carries (1.7.1) ----------
  // api/status lists the feeds a copy carries; the public mirror has fewer than the server. Once status has answered,
  // a feed it does not list is never asked for, and its place on the page says "Not on this copy." (the Classic
  // theme's rule: loadExt in web/app.js). Nothing that depends on the list is asked for before status has answered.
  // If status itself fails, every feed is asked for as before. The core endpoints are always asked for.
  const CORE_KEYS = ["events", "summary", "analysis", "alerts", "status"], NOT_HERE = "Not on this copy.";
  let statusDone; const statusKnown = new Promise((res) => { statusDone = res; });
  const absent = (name) => { const known = (S.status || {}).feeds; return !!known && !CORE_KEYS.includes(name) && !(name in known); };

  // Feeds a section or a map topic needs, fetched on first use and kept for two and a half minutes: a little under
  // the three-minute reload, so each reload gets a new copy (1.7.3; at three minutes exactly every other reload was
  // answered from the copy in hand). due() says a feed should be asked for again: never tried, or last tried that long
  // ago, whether that try worked or failed. The open section and map topic ask again for what is due at each reload,
  // so a feed that failed once comes back and a long-open page does not keep old figures (1.7.3).
  const FEED_TTL = 150000, feedAt = {}, feedWait = {}, feedTry = {};
  const due = (name) => !absent(name) && !feedWait[name] && Date.now() - (feedTry[name] || 0) >= FEED_TTL;
  const need = (name) => statusKnown.then(() => (absent(name) ? Promise.reject(new Error(name + " is not on this copy")) : fetchFeed(name)));
  function fetchFeed(name) {
    if (S.feeds[name] && Date.now() - feedAt[name] < FEED_TTL) return Promise.resolve(S.feeds[name]);
    if (feedWait[name]) return feedWait[name];
    feedWait[name] = api("feed/" + name).then((j) => { S.feeds[name] = j.data || {}; S.feeds[name]._ok = j.ok; S.feeds[name]._at = j.at; feedAt[name] = feedTry[name] = Date.now(); delete feedWait[name]; delete S.failed[name]; emit("feed", name); return S.feeds[name]; },
      (e) => { delete feedWait[name]; feedTry[name] = Date.now(); S.failed[name] = true; if (S.feeds[name]) return S.feeds[name]; throw e; });
    return feedWait[name];
  }

  // ---------- one rule for pins, the same as the Classic theme (web/app.js mergeEvents and postKey, web/ext/curated.js) ----------
  // Three more pin sources join the source map's pins. The source map wins: an extra pin is dropped when the map already
  // has its id or the same post. A source the server does not run (the public mirror has none of them) is not asked for.
  // key -> [name, note shown with a pin, credit as web/ext/curated.js words it]
  const PINSRC = {
    geoconfirmed: ["GeoConfirmed", "Geolocated by GeoConfirmed volunteers; the geolocation usually lands days after the event.", "GeoConfirmed verified geolocations (14 days)"],
    cir: ["CIR Eyes on Russia", "CIR publishes about a week after the event, on purpose.", "CIR Eyes on Russia: civilian harm, infrastructure (~1 week lag)"],
    kinetic: ["S2 Underground", "Licensed CC BY-NC-SA 4.0; Ground Truth changed the layout and categories.", "S2 Underground Iran kinetic events (CC BY-NC-SA 4.0)"],
  };
  const extraPins = {};
  const creditText = (a) => (Array.isArray(a) ? a : a ? [{ text: String(a) }] : []).map((x) => (typeof x === "string" ? x : x.text)).filter(Boolean).join("; ");
  const pinSource = (p) => (p.source && p.source !== "map" ? p.source_label || (PINSRC[p.source] || [p.source])[0] : "");   // "" means the source map
  // One key per post, whatever the spelling: x.com / twitter.com and handle case, t.me/s/ previews, query strings.
  function postKey(u) {
    if (!u) return null;
    const s = String(u).trim();
    let m = s.match(/(?:twitter|x)\.com\/[^/?#]+\/status(?:es)?\/(\d+)/i);
    if (m) return "x:" + m[1];
    m = s.match(/t\.me\/(?:s\/)?([^/?#]+)\/(\d+)/i);
    if (m) return "tg:" + m[1].toLowerCase() + "/" + m[2];
    return s.replace(/^https?:\/\/(www\.)?/i, "").replace(/[?#].*$/, "").replace(/\/$/, "").toLowerCase();
  }
  function mergeEvents() {
    if (!S.eventsBase) return;
    const base = S.eventsBase.features || [], seen = new Set(base.map((f) => f.properties.id)), add = [];
    const posts = new Set(base.map((f) => postKey(f.properties.url)).filter(Boolean));
    Object.keys(PINSRC).forEach((name) => (extraPins[name] || []).forEach((f) => {
      const p = f.properties;
      if (seen.has(p.id) || posts.has(postKey(p.url))) return;
      seen.add(p.id); add.push(f);
    }));
    S.events = add.length ? { ...S.eventsBase, features: base.concat(add) } : S.eventsBase;
    const now = Date.now();   // no pin dated after now (pinNotAhead in web/app.js)
    S.events.features.forEach((f) => { const p = f.properties; if (p && p.ts_source !== "date" && Number.isFinite(p.ts_ms) && p.ts_ms > now) { p.ts_ahead = p.ts_ms; p.ts_ms = now; } });
  }
  function loadExtraPins() {
    const known = (S.status || {}).feeds;
    const names = known ? Object.keys(PINSRC).filter((n) => n in known) : [];
    if (!names.length) return Promise.resolve(false);
    return Promise.all(names.map((name) => api("feed/" + name).then((r) => {
      const d = r && r.data; if (!d) return;
      const att = creditText(d.attribution);
      extraPins[name] = ((d.geojson || {}).features || []).filter((f) => f && f.properties && f.properties.kind === "event");
      extraPins[name].forEach((f) => { const p = f.properties; p.attribution = p.attribution || att; p.source_note = PINSRC[name][1]; });
    }).catch(() => { /* a missing or failing extra source leaves the page as it was */ }))).then(() => true);
  }
  // How many event pins the map holds, and from where ("map" is the source map).
  function pinStats() {
    const now = Date.now(), out = { total: 0, h24: 0, by: {} };
    ((S.events || {}).features || []).forEach((f) => {
      const p = f.properties; if (p.kind !== "event") return;
      const k = p.source || "map"; out.total++; out.by[k] = (out.by[k] || 0) + 1;
      if (p.ts_ms && now - p.ts_ms < 864e5) out.h24++;
    });
    return out;
  }

  // ---------- country names and flags (for the Latest strip) ----------
  // geo/theatres.json is the same static table the Classic theme reads (country -> name; ISO-2 -> ISO-3; names -> ISO-3). An entry's
  // cc is an ISO-3 or ISO-2 code, a name, or a list of them (a pin gives [code, name]); the first one that is known is the country.
  // No country, or a table that has not arrived: no prefix. The flag is built from the ISO-2 code (regional indicator letters).
  let TH = { a3: {}, a2: {}, names: {} }, a2of = null;
  const SHORTNAME = { USA: "United States", COD: "DR Congo" };
  const countryOf = (e) => {
    const list = [].concat(e && e.cc != null ? e.cc : []);
    for (const k of list) {
      const s = String(k == null ? "" : k).trim(); if (!s) continue;
      const u0 = s.toUpperCase(), u = ({ SSD: "SDS", PSE: "PSX", XKX: "KOS", ESH: "SAH", ALA: "ALD" })[u0] || u0;
      const a3 = s.length === 3 && TH.a3[u] ? u : s.length === 2 ? TH.a2[u0] : TH.names[s.toLowerCase().replace(/[’`]/g, "'").replace(/\s+travel advisory$/, "")];
      const r = a3 && TH.a3[a3];
      if (r && r[3]) {
        if (!a2of) { a2of = {}; Object.entries(TH.a2 || {}).forEach(([c2, c3]) => { a2of[c3] = c2; }); }
        return { a3, a2: a2of[a3] || "", name: SHORTNAME[a3] || r[3] };
      }
    }
    return null;
  };
  const FLAGS = (() => { try { const g = document.createElement("canvas").getContext("2d"); g.font = "32px sans-serif";
    return g.measureText("\u{1F1FA}").width > 0 && g.measureText("\u{1F1FA}\u{1F1E6}").width < g.measureText("\u{1F1FA}").width * 1.5; } catch (e) { return false; } })();   // a flag is one glyph where the system draws them
  const flagOf = (a2) => (!/^[A-Z]{2}$/.test(a2 || "") ? "" : FLAGS ? String.fromCodePoint(...[...a2].map((ch) => 0x1f1a5 + ch.charCodeAt(0))) : a2);
  // "🇺🇦 Ukraine" as HTML for a kicker line: the flag is aria-hidden, the name is text; no country, no output
  const ctryHtml = (e) => { const c = countryOf(e); return c ? (c.a2 && flagOf(c.a2) ? `<span class="fl" aria-hidden="true">${esc(flagOf(c.a2))}</span> ` : "") + esc(c.name) : ""; };
  fetch("geo/theatres.json?v=1.16.0", { cache: "force-cache" }).then((r) => (r.ok ? r.json() : Promise.reject(new Error("theatres " + r.status)))).then((t) => { TH = t; a2of = null; if (S.loadedAt) emit("data"); }).catch(() => {});

  function buildEntries() {
    const out = [];
    ((S.events || {}).features || []).forEach((f) => {
      const p = f.properties;
      if (p.kind !== "event" || !p.ts_ms || !Number.isFinite(p.ts_ms)) return;
      const day = p.ts_source === "date";
      out.push({ id: "p" + p.id, pid: p.id, ts: day ? dayAt(p.ts_ms) : p.ts_ms, day: day ? p.ts_ms : 0, title: p.title, url: httpUrl(p.url), src: "pin", srcLabel: p.handle ? (/^r\//.test(p.handle) ? "" : "@") + p.handle : pinSource(p) ? "" : "Source map", from: pinSource(p),
        place: p.sea && !["offshore", "open ocean"].includes(p.sea) ? p.sea : p.country_name, theatre: p.theatre, cat: p.category, media: p.media, cc: [p.country, p.country_name], ll: f.geometry && f.geometry.coordinates });
    });
    [["wire", "w"], ["telegram", "t"]].forEach(([name, k]) => ((S.feeds[name] || {}).items || []).forEach((i) => {
      if (!Number.isFinite(i.ts_ms) || !i.ts_ms || !i.title) return;   // 1.7.3: a time that is not a number would stop the whole list drawing
      out.push({ id: k + i.id, ts: i.ts_ms, title: i.title, url: httpUrl(i.url), src: name, srcLabel: i.source_label || (name === "wire" ? "News wire" : "Telegram"),
        theatre: i.theatre && THEATRES[i.theatre] ? i.theatre : "", cat: i.category, media: i.media, cc: i.cc || i.countries, summary: name === "wire" ? i.summary : "", lang: i.lang, translated: !!i.translated });
    }));
    out.sort((a, b) => b.ts - a.ts);
    S.entries = out;
  }

  const CORE = [["events", "events"], ["summary", "summary"], ["analysis", "analysis"], ["alerts", "alerts"], ["status", "status"]];
  function loadCore() {
    const jobs = CORE.map(([key, path]) => api(path).then((j) => { S[key === "events" ? "eventsBase" : key] = j; delete S.failed[key]; }, () => { S.failed[key] = true; }));
    // status first: the wire and Telegram are asked for only once this copy is known to carry them
    const status = jobs[CORE.findIndex(([key]) => key === "status")].then(statusDone);
    jobs.push(status.then(() => Promise.all([need("wire").catch(() => {}), need("telegram").catch(() => {})])));
    const show = () => { mergeEvents(); buildEntries(); emit("data"); render(); };
    // The page is drawn from the source map first; the other pin sources join it when they arrive.
    return Promise.all(jobs).then(() => { S.loadedAt = Date.now(); show(); return loadExtraPins(); }).then((got) => { if (got) show(); });
  }

  // ---------- routing ----------
  const NAV = [["home", "Front page"], ["map", "Map"], ["feed", "Feed"], ["conflict", "Conflict"], ["air", "Air"], ["sea", "Sea"],
    ["outages", "Outages and cyber"], ["hazards", "Hazards"], ["official", "Official"], ["analysis", "Analysis"], ["sources", "Sources"], ["wall", "Wall view"]];
  const EXTRA = [];   // extra pages registered by GTPrivate.onViews (below): [route name "p/<id>", title]
  const SECTIONS = ["conflict", "air", "sea", "outages", "hazards", "official", "analysis", "sources"];
  function parseHash() {
    const h = location.hash.replace(/^#\/?/, ""), [name, qs] = h.split("?"), q = {};
    (qs || "").split("&").forEach((kv) => { const [k, v] = kv.split("="); if (k) { try { q[k] = decodeURIComponent(v || ""); } catch (e) { q[k] = ""; } } });   // 1.7.3: a broken %-code in the address no longer stops the page
    let n = name || "";
    if (!n) n = "home";   // the wall view never starts by itself: it opens from #/wall or the "Wall view" link
    if (!NAV.some(([k]) => k === n) && !EXTRA.some(([k]) => k === n)) n = "home";
    return { name: n, view: SECTIONS.includes(n) ? "section" : EXTRA.some(([k]) => k === n) ? "extra" : n, q };
  }
  function route() {
    S.route = parseHash();
    const r = S.route;
    document.querySelectorAll(".view").forEach((v) => { v.hidden = v.dataset.view !== r.view; });
    document.body.dataset.view = r.view; document.body.dataset.name = r.name;
    document.querySelectorAll("[data-nav]").forEach((a) => (a.dataset.nav === r.name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    document.querySelectorAll("#tabbar [data-tab]").forEach((a) => (a.dataset.tab === r.name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    closeSheet();
    window.scrollTo(0, 0);
    emit("route", r);
    render();
    showExtra();
  }
  function navHtml() {
    const all = [...NAV]; const at = all.findIndex(([k]) => k === "sources"); all.splice(at < 0 ? all.length : at, 0, ...EXTRA);
    const link = ([k, n]) => `<a href="#/${k === "home" ? "" : k}" data-nav="${k}"${k === "wall" ? ' class="aside"' : ""}>${esc(n)}</a>`;
    $("nav").innerHTML = all.map(link).join("");
    $("sheetlist").innerHTML = all.map(([k, n]) => `<a href="#/${k === "home" ? "" : k}" data-nav="${k}">${esc(n)}</a>`).join("");
  }
  // Extra pages: any view a private script registers with GTPrivate gets a masthead link and a route "#/p/<id>". The page
  // fills one host element; leaving the page runs the view's cleanup. Where nothing is registered none of this runs.
  const extraViews = {}; let extraOpen = "";
  function showExtra() {
    const r = S.route, host = document.getElementById("extrahost"), view = extraViews[r.name];
    if (extraOpen && (extraOpen !== r.name || !view)) { const old = extraViews[extraOpen]; extraOpen = ""; try { if (old && old.cleanup) old.cleanup(); } catch (e) { console.error("extra page", e); } if (host) host.innerHTML = ""; }
    if (!view || !host || extraOpen === r.name) return;
    extraOpen = r.name;
    // the page's own clock is passed in, so the Eastern / UTC switch applies
    try { view.render.dispatch(host, Object.assign({}, window.GTPrivate.ctx, { when: (ms) => when(ms) + " " + (S.tz === "utc" ? "UTC" : "ET") })); } catch (e) { console.error("extra page", e); host.innerHTML = '<p class="none">This page could not be drawn.</p>'; }
  }
  if (window.GTPrivate && window.GTPrivate.onViews) window.GTPrivate.onViews((views) => {
    if (!views || !views.length) return;
    const main = document.getElementById("main");
    if (!document.getElementById("v-extra")) { const sec = document.createElement("section"); sec.className = "view"; sec.id = "v-extra"; sec.dataset.view = "extra"; sec.hidden = true; sec.innerHTML = '<div class="wrap" id="extrahost"></div>'; main.insertBefore(sec, document.getElementById("v-wall")); }
    views.forEach((w) => { const k = "p/" + w.id; if (!extraViews[k]) { extraViews[k] = w; EXTRA.push([k, w.title || w.id]); } });
    navHtml();
    if (/^#\/p\//.test(location.hash)) route(); else document.querySelectorAll("[data-nav]").forEach((a) => (a.dataset.nav === S.route.name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  });
  function closeSheet() { $("sheet").hidden = true; $("tabsections").setAttribute("aria-expanded", "false"); }

  // ---------- pieces of text ----------
  // The first n sentences of a paragraph (the brief's "bottom line in two or three sentences").
  function sentences(text, n) {
    const parts = String(text || "").split(/(?<=[.!?])\s+(?=[A-Z0-9“"])/), out = [];
    for (const p of parts) {
      if (out.length && /(\b[A-Z]\.|\b(?:Gen|Col|Lt|Mr|Ms|Dr|St|No|vs)\.)$/.test(out[out.length - 1])) out[out.length - 1] += " " + p; else out.push(p);
    }
    return { head: out.slice(0, n).join(" "), rest: out.slice(n).join(" ") };
  }
  const level = (n) => (n >= 8 ? "high" : n >= 5 ? "mid" : "low");
  const levelWord = (n) => (n >= 8 ? "Severe" : n >= 6 ? "High" : n >= 4 ? "Elevated" : "Low");
  function tensionHtml(pic) {
    if (!pic || pic.overall_tension == null) return `<p class="none">The tension figure is not available.</p>`;
    const n = Number(pic.overall_tension), cells = Array.from({ length: 10 }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("");
    return `<div class="t-fig lv-${level(n)}"><span class="t-num">${esc(n)}</span><span class="t-of">of 10</span></div>
      <div class="t-txt"><b>Tension: ${levelWord(n).toLowerCase()}${pic.trend ? ", " + esc(pic.trend) : ""}</b><span class="t-scale lv-${level(n)}" role="img" aria-label="${esc(n)} out of 10">${cells}</span><span class="t-note">The analyst’s reading of all theatres together</span></div>`;
  }

  // ---------- feed ----------
  // An entry "tagged with a topic": an event-map pin, or a wire or Telegram entry the server gave a category.
  // The front page and the wall show only these; the Feed page shows everything unless asked.
  const tagged = (e) => e.src === "pin" || (e.cat && e.cat !== "other");
  const SRC = { pin: "Event map", wire: "News wire", telegram: "Telegram" };
  function groupOf(ts, now) {
    if (ts > now - 3600000) return "In the last hour";
    const d = dayKey(ts);
    if (d === dayKey(now)) return "Earlier today";
    if (d === dayKey(now - 86400000)) return "Yesterday";
    return fmtDay(ts);
  }
  // 1.11.0: a video the entry carries (web/media.js). The wall is a screen nobody touches: it gets the label, never a player.
  // 1.16.0: " · Translated from Russian" for a machine-translated item (GTMedia escapes it); nothing otherwise
  const tlab = (e) => { try { const t = e && e.translated && window.GTMedia && window.GTMedia.translatedLabel ? window.GTMedia.translatedLabel(e) : ""; return t ? ` · <span class="e-tl">${t}</span>` : ""; } catch (err) { return ""; } };
  const hasVideo = (e) => !!(e && window.GTMedia && window.GTMedia.has(e));
  // a list that is redrawn on every data refresh keeps a video that is playing in it
  const setHtml = (el, html) => { if (el && !el.querySelector(".gtm-live")) el.innerHTML = html; };
  function entryHtml(e, opt) {
    const o = opt || {}, cty = ctryHtml(e), vid = hasVideo(e), [cname, family] = cat(e.cat), th = thName(e.theatre), isNew = S.lastSeen && e.ts > S.lastSeen;
    const kick = [e.cat && e.cat !== "other" ? cname : "", th].filter(Boolean).join(" · ");
    const text = !o.full && e.title.length > 150 ? e.title.slice(0, 140).replace(/\s+\S*$/, "") + "…" : e.title;   // short lists keep long posts short
    const title = e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text);
    const from = [e.from, e.srcLabel].filter(Boolean).map(esc).join(" · ");   // a pin from another source names it; none means the source map
    const src = e.src === "pin" ? (o.full ? `Event map${e.place ? ", " + esc(e.place) : ""} · ${from}` : esc(e.place || "Event map") + (e.from ? " · " + esc(e.from) : "")) + (e.day ? " · date only" : "") : `${SRC[e.src]} · ${esc(e.srcLabel)}`;
    const time = e.day ? `<time class="e-time day" datetime="${new Date(e.day).toISOString().slice(0, 10)}">${esc(dayOnly(e.day))}</time>`
      : `<time class="e-time" datetime="${new Date(e.ts).toISOString()}">${o.date && dayKey(e.ts) !== dayKey(Date.now()) ? `<span>${esc(fmtShort(e.ts))}</span> ` : ""}${fmtTime(e.ts)}</time>`;
    return `<article class="entry${isNew ? " isnew" : ""}${window.GTMedia ? window.GTMedia.itemClass(e) : ""}" data-id="${esc(e.id)}">
      ${time}
      <div class="e-body">
        <p class="e-kick"><i class="dot f-${family}" aria-hidden="true"></i>${cty ? cty + " · " : ""}${esc(kick || SRC[e.src])}${tlab(e)}${vid ? ` · <span class="e-vid">${o.wall ? "▶ video" : "▶ Video"}</span>` : ""}${isNew ? ' <span class="newtag">New</span>' : ""}</p>
        <h3 class="e-title${window.GTMedia ? window.GTMedia.textClass(e) : ""}">${title}</h3>
        ${o.full && e.summary ? `<p class="e-sum${window.GTMedia ? window.GTMedia.textClass(e) : ""}">${esc(e.summary)}</p>` : ""}
        ${vid && !o.wall ? window.GTMedia.html(e, o.full ? null : { compact: true }) : ""}
        <p class="e-src">${src}${e.ll ? ` · <button type="button" class="linkbtn" data-show="${esc(e.pid)}">Show on the map</button>` : ""}</p>
      </div></article>`;
  }
  function groupedHtml(list, opt) {
    const now = Date.now(); let last = "", html = "";
    list.forEach((e) => {
      const g = groupOf(e.ts, now);
      if (g !== last) { html += `<h3 class="grp"><span>${esc(g)}</span></h3>`; last = g; }
      html += entryHtml(e, opt);
    });
    return html;
  }
  const kindOk = (e) => S.filter.kind === "all" || tagged(e);
  const filtered = () => S.entries.filter((e) => (S.filter.theatre === "all" || e.theatre === S.filter.theatre) && (S.filter.src === "all" || e.src === S.filter.src) && kindOk(e) && (!S.filter.video || hasVideo(e)));
  function renderFeed() {
    const all = filtered(), now = Date.now(), list = all.slice(0, S.shown);
    setHtml($("feed"), list.length ? groupedHtml(list, { full: true }) : `<p class="none">${S.entries.length ? "Nothing matches these filters." : "The feed has not loaded yet."}</p>`);
    $("feedmore").parentNode.hidden = all.length <= S.shown;
    $("feedmore").textContent = `Show older entries (${nf(all.length - list.length)} more)`;
    const bySrc = S.entries.filter((e) => (S.filter.src === "all" || e.src === S.filter.src) && kindOk(e)), day = (e) => e.ts > now - 86400000;
    const n24 = (k) => bySrc.filter((e) => day(e) && (k === "all" || e.theatre === k)).length;
    const ths = [["all", "All theatres"], ...Object.entries(THEATRES).map(([k, v]) => [k, v[0]])];
    $("thchips").innerHTML = ths.map(([k, n]) => `<button type="button" class="chip" data-th="${k}" aria-pressed="${S.filter.theatre === k}"><span>${esc(n)}</span><b>${nf(n24(k))}</b></button>`).join("");
    $("thsel").innerHTML = ths.map(([k, n]) => `<option value="${k}"${S.filter.theatre === k ? " selected" : ""}>${esc(n)} (${nf(n24(k))} in 24 h)</option>`).join("");
    const inTh = S.entries.filter((e) => S.filter.theatre === "all" || e.theatre === S.filter.theatre), byTh = inTh.filter(kindOk);
    const inBoth = inTh.filter((e) => S.filter.src === "all" || e.src === S.filter.src);
    $("kindchips").innerHTML = [["all", "Everything"], ["tagged", "Tagged with a topic"]].map(([k, n]) => `<button type="button" class="chip" data-kind="${k}" aria-pressed="${S.filter.kind === k}"><span>${n}</span><b>${nf(inBoth.filter((e) => day(e) && (k === "all" || tagged(e))).length)}</b></button>`).join("");
    $("vidchips").innerHTML = `<button type="button" class="chip" data-video="1" aria-pressed="${S.filter.video}"><span>Has video</span><b>${nf(inBoth.filter((e) => day(e) && hasVideo(e)).length)}</b></button>`;
    // a source this copy does not carry gets no chip; with the event map alone, the Source and Show filters would change nothing
    const others = ["wire", "telegram"].filter((k) => !absent(k)), gone = ["wire", "telegram"].filter(absent);
    const srcs = [["all", "All sources"], ["pin", "Event map"], ["wire", "News wire"], ["telegram", "Telegram"]].filter(([k]) => !gone.includes(k));
    $("srcchips").parentNode.hidden = $("kindchips").parentNode.hidden = !others.length;
    $("srcchips").innerHTML = srcs.map(([k, n]) => `<button type="button" class="chip" data-src="${k}" aria-pressed="${S.filter.src === k}"><span>${n}</span><b>${nf(byTh.filter((e) => day(e) && (k === "all" || e.src === k)).length)}</b></button>`).join("");
    const miss = ["wire", "telegram"].filter((k) => S.failed[k]).map((k) => SRC[k]);
    const from = ["the event map", ...others.map((k) => (k === "wire" ? "the news wire" : "Telegram"))];
    $("feedstand").textContent = `Every dated entry from ${from.length > 1 ? from.slice(0, -1).join(", ") + " and " + from[from.length - 1] : from[0]}, newest first. Counts are for the last 24 hours. Times are ${zlabel()}.`
      + (gone.length ? ` ${gone.map((k) => SRC[k]).join(" and ")}: not on this copy.` : "") + (miss.length ? ` Could not load: ${miss.join(", ")}.` : "");
  }

  // ---------- last 24 hours: the pure part ----------
  // Built only from the entries the page already holds. "Overnight" is always 8 PM to 8 AM Eastern, whichever clock the
  // reader chose (the Eastern/UTC switch only changes how times are written). Date-only pins have no clock time and are left out.
  const L24_RANK = { strike: 0, missile: 1, casualty: 2, energy: 3, maritime: 4, drone: 5, forces: 6, alert: 7 };
  const L24_FMT = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric", hourCycle: "h23" });
  const etHour = (ms) => Number(L24_FMT.format(ms)) % 24;
  const isNight = (h) => h >= 20 || h < 8;
  const l24Norm = (t) => String(t || "").toLowerCase().replace(/[^a-z0-9À-￿]+/g, " ").trim().slice(0, 60);
  function last24(entries, now) {
    const H = 36e5, all = (entries || []).filter((e) => e && !e.day && Number.isFinite(e.ts) && e.ts <= now);
    const cur = all.filter((e) => e.ts > now - 24 * H);   // no comparison with the day before: the sources are not equally deep and the map is updated in bursts
    const keys = Object.keys(THEATRES), count = (list, k) => list.filter((e) => e.theatre === k).length;
    const night = cur.filter((e) => isNight(etHour(e.ts)));
    const byTheatre = keys.map((k) => ({ key: k, name: thName(k), n: count(cur, k), night: count(night, k) })).filter((t) => t.n).sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
    const hours = []; for (let i = 0; i < 24; i++) { const start = now - (24 - i) * H; hours.push({ start, n: 0, overnight: isNight(etHour(start + H / 2)) }); }
    cur.forEach((e) => { hours[23 - Math.min(23, Math.floor((now - e.ts) / H))].n++; });
    // the top list: significance by category, newest first inside a rank, one per place and category, no near-duplicate titles
    const rank = (e) => (e.cat in L24_RANK ? L24_RANK[e.cat] : 8);
    const seenT = {}, seenP = {}, top = [];
    cur.slice().sort((a, b) => rank(a) - rank(b) || b.ts - a.ts).forEach((e) => {
      if (top.length >= 6) return;
      const t = (e.theatre || "") + "|" + l24Norm(e.title), pl = e.place || thName(e.theatre), pk = pl ? pl + "|" + (e.cat || "other") : "";
      if (seenT[t] || (pk && seenP[pk])) return;
      seenT[t] = 1; if (pk) seenP[pk] = 1; top.push(e);
    });
    const total = cur.length, n1 = (n) => nf(n) + " " + (n === 1 ? "entry" : "entries");
    let sentence = "Nothing recorded in the last 24 hours.";
    if (total) {
      sentence = "In the last 24 hours: " + n1(total);
      sentence += ".";
      if (night.length) {
        const nt = byTheatre.filter((t) => t.night).sort((a, b) => b.night - a.night || b.n - a.n).slice(0, 2);
        sentence += " Overnight (8 PM to 8 AM Eastern) saw " + nf(night.length) + (total === night.length ? "" : " of them")
          + (nt.length ? ", most in " + nt.map((t) => t.name + " (" + nf(t.night) + ")").join(", then ") : "") + ".";
      }
    }
    return { total, prev: null, pct: null, kinds: [], reach: false, overnight: night.length, byTheatre, top, hours, sentence };
  }
  // ---------- end of the pure part ----------

  // ---------- front page ----------
  function renderLead() {
    const pic = (S.analysis || {}).picture, sum = S.summary || {};
    if (!pic) {
      $("headline").textContent = S.failed.analysis ? "The analyst picture could not be loaded" : "Loading the picture";
      $("bluf").textContent = S.failed.analysis ? "The map and the feed below still work." : "";
      $("tension").innerHTML = ""; $("changes").innerHTML = ""; return;
    }
    const gen = isoMs(pic.generated_at), b = sentences(zText(pic.bluf, isoMs(pic.generated_at)), 3);
    $("leadmeta").textContent = `The analyst picture, written ${gen ? when(gen) + " " + zlabel() + " (" + ago(gen) + ")" : "at an unknown time"}${pic.confidence ? " · confidence " + pic.confidence : ""}`;
    $("headline").textContent = zText(pic.headline, gen) || "No headline";
    $("bluf").textContent = b.head;
    $("tension").innerHTML = tensionHtml(pic);
    const ch = pic.changes_since_last || [];
    $("changes").innerHTML = ch.length ? ch.slice(0, 4).map((c) => `<li>${esc(zText(c, gen))}</li>`).join("") : `<li class="none">No changes listed in this picture.</li>`;
    const fresh = S.lastSeen ? S.entries.filter((e) => e.ts > S.lastSeen).length : 0;
    $("since").innerHTML = S.lastSeen
      ? `<b>Since you last looked</b> (${esc(ago(S.lastSeen))}): ${fresh ? `<a href="#/feed">${nf(fresh)} new ${fresh === 1 ? "entry" : "entries"}</a>, marked New in the feed.` : "nothing new in the feed."}`
      : `<b>${nf(sum.events_6h)}</b> events pinned in the last 6 hours, <b>${nf(sum.events_24h)}</b> in 24.`;
    // wall view
    $("wheadline").textContent = zText(pic.headline, gen) || "";
    $("wbluf").textContent = sentences(zText(pic.bluf, gen), 2).head;
    $("wtension").innerHTML = tensionHtml(pic);
    const al = sum.regional_alerts || {}, ua = al.ukraine || {}, il = al.israel || {};
    $("wfacts").innerHTML = [
      `<b>${nf(sum.events_24h)}</b> events pinned in 24 hours`,
      ua.n != null ? `<b>${nf(ua.n)}</b> regions of Ukraine under air-raid alert${ua.red ? ` (${nf(ua.red)} red)` : ""}` : "",
      il.sirens_now != null ? (il.sirens_now ? `<b>${nf(il.sirens_now)}</b> sirens sounding in Israel` : "No sirens in Israel now") : "",
    ].filter(Boolean).map((t) => `<li>${t}</li>`).join("");
  }
  function renderLatest() {
    const none = `<p class="none">${S.loadedAt ? "No entries could be loaded." : "Loading"}</p>`;
    const pins = S.entries.filter((e) => e.src === "pin" && !e.day).slice(0, 5), wire = S.entries.filter((e) => e.src !== "pin" && tagged(e)).slice(0, 9);
    setHtml($("latestpins"), pins.length ? pins.map((e) => entryHtml(e, { date: true, compact: true })).join("") : none);
    const noWire = absent("wire") && absent("telegram");
    setHtml($("latest"), noWire ? `<p class="none">${NOT_HERE}</p>` : wire.length ? groupedHtml(wire, { compact: true }) : none);
    $("latesthint").hidden = noWire;
    $("wlatest").innerHTML = S.entries.filter((e) => tagged(e) && !e.day).slice(0, 8).map((e) => entryHtml(e, { wall: true })).join("");
    $("wzone").textContent = zlabel();
    // the wall list never shows a half-cut entry: drop the ones that do not fit
    requestAnimationFrame(() => { const box = $("wlatest"), max = box.getBoundingClientRect().bottom; [...box.children].forEach((c) => { c.hidden = c.getBoundingClientRect().bottom > max + 1; }); });
  }
  // The "Last 24 hours" block under the lead. Painted with the front page; a playing video is left alone (setHtml).
  function renderLast24() {
    const host = $("last24-body"); if (!host) return;
    if (!S.loadedAt) { setHtml(host, `<p class="none">Loading</p>`); return; }
    const r = last24(S.entries, Date.now());
    if (!r.total) { setHtml(host, `<p class="last24-line none">Nothing recorded yet in the last 24 hours.</p>`); return; }
    const th = r.byTheatre.map((t) => `<li><b>${esc(t.name)}</b> <span class="l24-n">${nf(t.n)}</span></li>`).join("");
    const top = r.top.map((e) => {
      const [cname, family] = cat(e.cat), place = e.place || thName(e.theatre) || "", vid = hasVideo(e), post = !!(window.GTMedia && window.GTMedia.isPost && window.GTMedia.isPost(e));
      const label = post ? [cname, place].filter(Boolean).join(", ") : e.title.length > 150 ? e.title.slice(0, 140).replace(/\s+\S*$/, "") + "…" : e.title;
      const line = e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>` : esc(label);
      const hid = post ? ` <span class="gtm-text">${esc(e.title)}</span>` : "";   // the post's own words come back only when the reader turns the text on
      return `<li class="l24-item${window.GTMedia ? window.GTMedia.itemClass(e) : ""}"><time class="e-time" datetime="${new Date(e.ts).toISOString()}">${esc(when(e.ts))}</time>
        <div class="e-body"><p class="e-kick"><i class="dot f-${family}" aria-hidden="true"></i>${ctryHtml(e) ? ctryHtml(e) + " · " : ""}${esc([cname, place].filter(Boolean).join(" · "))}${tlab(e)}${vid ? ` · <span class="e-vid">▶ Video</span>` : ""}</p>
        <p class="l24-text">${line}${hid}</p>
        ${vid ? window.GTMedia.html(e, { compact: true }) : ""}
        <p class="e-src">${e.src === "pin" ? "Event map" : esc(SRC[e.src] + " · " + e.srcLabel)}${e.ll ? ` · <button type="button" class="linkbtn" data-show="${esc(e.pid)}">Show on the map</button>` : ` · <a href="#/feed">Open the feed</a>`}</p></div></li>`;
    }).join("");
    const mx = Math.max(1, ...r.hours.map((h) => h.n));
    const bars = r.hours.map((h) => `<i class="${h.overnight ? "ov" : "dy"}" style="height:${h.n ? Math.max(6, Math.round(h.n / mx * 100)) : 0}%" title="${esc(fmtTime(h.start) + ": " + plural(h.n, "entry", "entries"))}"></i>`).join("");
    const runs = []; r.hours.forEach((h) => { const l = runs[runs.length - 1]; if (l && l.ov === h.overnight) l.n++; else runs.push({ ov: h.overnight, n: 1 }); });
    const bands = runs.map((b) => `<span class="${b.ov ? "ov" : "dy"}" style="flex-grow:${b.n}">${b.n >= 3 ? (b.ov ? "Overnight" : "Daytime") : ""}</span>`).join("");
    const ovN = r.hours.filter((h) => h.overnight).reduce((a, h) => a + h.n, 0), peak = r.hours.reduce((a, h) => (h.n > a.n ? h : a), r.hours[0]);
    const alt = `Entries per hour, oldest to newest: ${r.hours.map((h) => h.n).join(", ")}.`;
    const sum = S.summary || {}, sea = sum.ukmto_incidents_7d != null ? `<p class="l24-more">At sea: ${esc(plural(sum.ukmto_incidents_7d, "maritime incident"))} reported in 7 days.</p>` : "";
    setHtml(host, `<p class="last24-line">${esc(r.sentence)}</p>
      <ul class="l24-th" aria-label="Entries by theatre in the last 24 hours">${th || `<li class="none">No entries are tied to a theatre.</li>`}</ul>
      <h3 class="l24-sub">The strip, hour by hour</h3>
      <div class="l24-strip" role="img" aria-label="${esc(alt)}"><div class="l24-bars" aria-hidden="true">${bars}</div><div class="l24-bands" aria-hidden="true">${bands}</div>
        <p class="l24-axis" aria-hidden="true"><span>24 hours ago</span><span>Now</span></p></div>
      <ul class="l24-alt"><li>Overnight (8 PM to 8 AM Eastern): ${esc(plural(ovN, "entry", "entries"))} across ${nf(r.hours.filter((h) => h.overnight).length)} of the last 24 hours.</li>
        <li>Daytime: ${esc(plural(r.total - ovN, "entry", "entries"))}.</li><li>Busiest hour: ${esc(fmtTime(peak.start))} ${esc(zlabel())}, ${esc(plural(peak.n, "entry", "entries"))}.</li></ul>
      <h3 class="l24-sub">Most significant, overnight and since</h3>
      <ul class="l24-top">${top}</ul>
      <p class="hint">Ranked by kind: strikes and explosions first, then missiles and air defence, casualties, energy, attacks at sea, drones, forces and alerts. One per place and kind. Times are ${esc(zlabel())}.</p>${sea}`);
  }
  function renderWorld() {
    const pic = (S.analysis || {}).picture, by = (S.summary || {}).events_24h_by_theatre || {};
    if (!pic || !pic.theatres) { $("world").innerHTML = `<p class="none">Theatre notes come with the analyst picture, which has not loaded.</p>`; return; }
    $("world").innerHTML = pic.theatres.map((t) => {
      const n = Number(t.status), dev = zText((t.key_developments || [])[0] || sentences(String(t.summary || "").replace(/^Evidence:\s*/, ""), 1).head, isoMs(pic.generated_at));
      return `<article class="th"><h3><a href="#/conflict?t=${esc(t.theatre)}">${esc(thName(t.theatre) || t.theatre)}</a></h3>
        <p class="th-lv lv-${level(n)}"><b>${esc(n)}</b>/10 <span>${esc(t.trend || "")}</span><em>${plural(by[t.theatre] || 0, "event")} in 24 h</em></p>
        <p class="th-txt">${esc(dev)}</p></article>`;
    }).join("");
  }
  function renderBriefs() {
    const s = S.summary;
    if (!s) { $("briefs").innerHTML = `<p class="none">The summary has not loaded.</p>`; return; }
    const al = s.regional_alerts || {}, ua = al.ukraine || {}, ru = al.russia || {}, il = al.israel || {}, out = s.internet_outages || {}, adv = s.travel_advisories || {};
    const pw = ((s.chokepoint_transits_portwatch || {}).chokepoints || []), uk = s.ukmto_latest;
    const items = [
      ["conflict", "Air-raid alerts", ua.n != null ? `${nf(ua.n)} regions of Ukraine are under alert${ua.red ? `, ${nf(ua.red)} of them red` : ""}${ru.n ? `; ${nf(ru.n)} in Russia` : ""}. ${il.sirens_now ? nf(il.sirens_now) + " sirens are sounding in Israel." : "No sirens in Israel now."}` : "Alert counts are not in the summary."],
      ["sea", "Sea", `${nf(s.ukmto_incidents_7d)} maritime incidents reported in 7 days${uk ? `; the latest, ${esc(String(uk.type || "").toLowerCase())}, ${esc(uk.where || "")} on ${esc(fmtDate(uk.date))}` : ""}.${pw.length ? " Chokepoint traffic against a year ago is in the Sea section." : ""}`],
      ["air", "Air", `${nf(s.mil_aircraft)} military aircraft are being tracked. ${s.airspace_czib_active != null ? nf(s.airspace_czib_active) + " conflict-zone airspace warnings are in force." : ""}`],
      ["outages", "Outages and cyber", out.countries_with_outages != null ? `${nf(out.countries_with_outages)} countries had internet outages in the last ${nf(out.window_h)} hours${(out.watched_countries || []).filter((c) => c.ongoing).length ? `; ongoing in ${(out.watched_countries || []).filter((c) => c.ongoing).slice(0, 3).map((c) => esc(c.country)).join(", ")}` : ""}.` : "Outage counts are not in the summary."],
      ["hazards", "Hazards", `${Object.values(s.firms_hotspots_by_theatre || {}).length ? nf(Object.values(s.firms_hotspots_by_theatre).reduce((a, b) => a + b, 0)) + " satellite fire detections in the watched theatres. " : ""}Earthquakes and disaster alerts are in the Hazards section.`],
      ["official", "Official", adv.level4 != null ? `${nf(adv.level4)} countries are at “Do not travel”, ${nf(adv.level3)} at “Reconsider travel”${(adv.level_changes || []).length ? `; ${nf(adv.level_changes.length)} level changes since the watch began` : ""}.` : "Advisory counts are not in the summary."],
    ];
    $("briefs").innerHTML = items.map(([k, h, t]) => `<article class="brief"><h3><a href="#/${k}">${h}</a></h3><p>${t}</p></article>`).join("");
  }
  function renderMast() {
    const now = Date.now(), st = S.status;
    $("today").textContent = fmtDay(now);
    $("clock").textContent = fmtTime(now) + " " + (S.tz === "utc" ? "UTC" : "ET");
    $("wclock").textContent = new Date(now).toLocaleDateString("en-GB", { timeZone: zone(), weekday: "short", day: "numeric", month: "short" }) + ", " + fmtTime(now) + " " + (S.tz === "utc" ? "UTC" : "ET");
    document.querySelectorAll(".zone button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tz === S.tz)));
    const live = $("live"); let txt = "Loading", cls = "";
    if (S.loadedAt) {
      const feeds = Object.values((st || {}).feeds || {}), bad = feeds.filter((f) => !f.ok || f.stale).length;
      const failed = Object.keys(S.failed).length;
      if (failed && !S.events) { txt = "Offline"; cls = "down"; }
      else if (failed) { txt = "Partly loaded"; cls = "warn"; }
      else if (feeds.length) { txt = bad ? `Live · ${bad} of ${feeds.length} sources late` : `Live · all ${feeds.length} sources reporting`; cls = bad ? "warn" : "ok"; }
      else { txt = "Live"; cls = "ok"; }
    }
    live.className = "live " + cls; $("livet").textContent = txt;
  }

  function render() {
    renderMast();
    const v = S.route.view;
    if (v === "home" || v === "wall") { renderLead(); renderLatest(); }
    if (v === "home") { renderLast24(); renderWorld(); renderBriefs(); }
    if (v === "feed") renderFeed();
    emit("render", S.route);
  }

  // ---------- events ----------
  document.addEventListener("click", (e) => {
    const t = e.target.closest ? e.target : null; if (!t) return;
    const tz = t.closest(".zone button");
    if (tz) { S.tz = tz.dataset.tz; store.set("tz", S.tz); buildEntries(); render(); return; }
    const th = t.closest("[data-th]"); if (th) { S.filter.theatre = th.dataset.th; S.shown = 60; renderFeed(); return; }
    const kd = t.closest("[data-kind]"); if (kd) { S.filter.kind = kd.dataset.kind; S.shown = 60; renderFeed(); return; }
    const vd = t.closest("[data-video]"); if (vd) { S.filter.video = !S.filter.video; S.shown = 60; renderFeed(); return; }
    const sr = t.closest("[data-src]"); if (sr) { S.filter.src = sr.dataset.src; S.shown = 60; renderFeed(); return; }
    const sh = t.closest("[data-show]");
    if (sh) { e.preventDefault(); emit("show", sh.dataset.show); return; }
    if (t.closest("#feedmore")) { S.shown += 80; renderFeed(); return; }
    if (t.closest("#tabsections")) { const open = $("sheet").hidden; $("sheet").hidden = !open; $("tabsections").setAttribute("aria-expanded", String(open)); if (open) $("sheetclose").focus(); return; }
    if (t.closest("#sheetclose")) { closeSheet(); $("tabsections").focus(); return; }
    if (t.closest("[data-classic]")) { if (window.GTTheme) window.GTTheme.go("classic"); else location.href = "index.html?theme=classic"; }
  });
  $("thsel").addEventListener("change", (e) => { S.filter.theatre = e.target.value; S.shown = 60; renderFeed(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("sheet").hidden) { closeSheet(); $("tabsections").focus(); } });
  window.addEventListener("hashchange", route);

  window.GT2 = { S, $, esc, nf, api, need, on, emit, THEATRES, FAMILY, CATS, cat, fam, thName, fmtTime, fmtDay, fmtShort, fmtDate, plural, when, ago, isoMs, zlabel, zText,
    entryHtml, groupedHtml, hasVideo, setHtml, sentences, level, levelWord, tensionHtml, httpUrl, render, store, absent, due, statusKnown, NOT_HERE, PINSRC, pinSource, pinStats, dayOnly, last24, countryOf, flagOf, ctryHtml };

  // The version beside the live light, the theme button directly under it (themes/switch.js draws the button).
  if (window.GTTheme) { $("ver").textContent = window.GTTheme.version ? "v" + window.GTTheme.version : ""; window.GTTheme.mount($("themeslot")); }
  navHtml();
  route();
  loadCore().then(() => {
    // "Since you last looked": remember this visit once the reader has had the page open for a while.
    setTimeout(() => store.set("seen", String(Date.now())), 30000);
  });
  setInterval(() => { if (!document.hidden) loadCore(); }, 180000);
  // 1.7.3: a tab that was hidden skips its reloads; when it is shown again it reloads at once, not up to 3 minutes later
  document.addEventListener("visibilitychange", () => { if (!document.hidden && S.loadedAt && Date.now() - S.loadedAt >= 180000) loadCore(); });
  setInterval(renderMast, 15000);
})();
