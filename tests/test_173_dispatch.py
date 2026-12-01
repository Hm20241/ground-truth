"""Offline tests for 1.7.3, the Dispatch theme: feeds are asked for again at each reload, and smaller fixes.

Static checks on web/themes/dispatch/*.js, and node runs the feed cache (fetchFeed and due, cut out of dispatch.js)
against a stub clock and a stub api (no DOM library, no network).

Run: python3 -I tests/test_173_dispatch.py
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
ok = 0


def check(cond, what):
    global ok
    if not cond:
        print("FAIL:", what)
        sys.exit(1)
    ok += 1


def read(rel):
    with open(os.path.join(PROJ, rel), encoding="utf-8") as fh:
        return fh.read()


CORE, MAP, SEC, TICK = (read("web/themes/dispatch/" + n) for n in ("dispatch.js", "dispatch-map.js", "dispatch-sections.js", "dispatch-ticker.js"))

# ---------- 1.11.0: video ----------
check("media: p.media" in CORE and "media: i.media" in CORE, "pins, wire and Telegram entries keep their media when entries are built")
check("window.GTMedia.html(e, o.full ? null : { compact: true })" in CORE and "o.wall" in CORE, "entries draw the player through GTMedia (compact in lists), and the wall list gets none")
check("▶ Video" in CORE and "▶ video" in CORE, "a video entry is marked with a text label")
check('data-video="1"' in CORE and 'id="vidchips"' in read("web/dispatch.html") and "S.filter.video" in CORE, "the feed has a Has video filter")
check("GTMedia.html(p)" in MAP and "compact: true" in MAP, "the map popup and the In view list show the video")
check("tick-vid" in read("web/themes/dispatch/dispatch-ticker.js") and "GTMedia.html" not in read("web/themes/dispatch/dispatch-ticker.js"), "the ticker has a marker only")
check("GTMedia.html(i, { compact: true })" in SEC, "the Official section shows a statement's video")
check("setHtml" in CORE and "G.setHtml($(\"inview\")" in MAP, "a refresh leaves a playing video alone")
check('el.querySelector(".gtm-live")' in CORE and ".gtm-frame" not in CORE, "the repaint guard tests .gtm-live (a playing embed), not the old .gtm-frame that every mounted embed would now carry")
check("media.js" in read("web/dispatch.html"), "the page loads media.js")

# ---------- the feed cache: shorter than the reload, and a feed is asked for again when it is due ----------
m = re.search(r"const FEED_TTL = (\d+)", CORE)
check(m is not None and 60000 <= int(m.group(1)) < 180000, "a feed is kept for less than the 3-minute reload, so each reload gets a new copy")
check("setInterval(() => { if (!document.hidden) loadCore(); }, 180000)" in CORE, "the page still reloads every 3 minutes")
check("< 180000) return Promise.resolve(S.feeds[name])" not in CORE, "the old 3-minute cache test is gone")
check("due, statusKnown" in CORE, "due() is handed to the other Dispatch files")
check("const missing = page.feeds.filter(G.due);" in SEC, "a section asks again for its feeds that are due (not only the ones never loaded)")
check('topicFeeds().some(G.due)) loadTopicFeeds()' in MAP and 'G.on("data"' in MAP, "the open map topic asks again for its feeds at each reload")
check('["home", "map", "wall"].includes(S.route.view)' in MAP, "a map that is not on the page does not refresh its topic feeds")
check('G.on("feed", () => { drawTopicFeeds(); });' in MAP and 'emit("feed", name)' in CORE, "the map redraws a source as soon as a new copy of its feed arrives (popups look entries up by position)")
check('document.addEventListener("visibilitychange"' in CORE and "Date.now() - S.loadedAt >= 180000" in CORE, "a tab shown again after being hidden reloads at once")

# ---------- a source is rebuilt only for a new copy of its feed ----------
for name in ("front", "mil", "gpsjam", "ukmto", "portwatch", "ships", "quakes", "hazards"):
    check('fresh("%s")' % name in MAP, "the %s source is rebuilt only when its feed is a new copy" % name)
check("window.h3 && fresh(\"gpsjam\")" in MAP, "GPS interference is not marked drawn before its hexagon decoder has loaded")

# ---------- ships: the reader is told how old the positions are ----------
check("G.shipsAt = (sh) =>" in MAP and "Newest position heard" in MAP and "Newest position heard" in SEC, "the Sea caption and the Sea section say when the newest ship position was heard")
check("Heard ${esc(G.when(t))} ${G.zlabel()}" in MAP, "a ship popup says when the ship was heard, in the page's zone")
check("The last refresh of the ship feed failed" in MAP, "the Sea caption says so when the ship feed's last refresh failed")
check("No ship figures have arrived yet." in SEC, "a ships feed with no areas gets a plain line, not an empty table")
check("((F.ships || {}).points || [])[p.n]" in MAP and "((F.ukmto || {}).items || [])" in MAP and "((F.portwatch || {}).chokepoints || [])[p.n]" in MAP, "popups do not throw when a feed is missing")
check("(F.quakes.geojson.features[p.n] || {}).properties; if (q)" in MAP and "(F.hazards.geojson.features[p.n] || {}).properties; if (h)" in MAP, "quake and hazard popups skip an entry that is no longer there")

m = re.search(r'id: "ship-dot"[^\n]*"circle-radius": zoomW\(([\d.]+),', MAP)
check(m is not None and float(m.group(1)) >= 1.8, "ship dots are at least 1.8 px at world zoom (they were 1.2 px and close to invisible)")
check(">Ship heard</span>" in MAP and ">Tanker</span>" in MAP, "the Sea caption has a key for the ship dots")
check('if (topic === "sea" && F.ships) what +=' in MAP, "the In view count names the ships in view")

# ---------- smaller fixes ----------
check("try { q[k] = decodeURIComponent(v || \"\"); } catch (e) { q[k] = \"\"; }" in CORE, "a broken %-code in the address does not stop the page")
check(CORE.count("Number.isFinite(i.ts_ms)") == 1 and "!Number.isFinite(p.ts_ms)" in CORE, "an entry whose time is not a number is left out (it would stop the list drawing)")
check("if (r.q.t && jump)" in SEC and 'G.on("route", () => { jump = true; });' in SEC, "the jump to a theatre happens once per visit, not at every reload")
check("nf((c.avg7 || {}).total)" in SEC, "a chokepoint with no 7-day figure does not stop the Sea page")
check("${nf(c.change_vs_year_pct.total)}%)" in MAP, "the chokepoint popup formats the change figure (no raw feed value in the popup)")

# ---------- house rules for the theme's files ----------
for name, src in (("dispatch.js", CORE), ("dispatch-map.js", MAP), ("dispatch-sections.js", SEC), ("dispatch-ticker.js", TICK)):
    for tag in re.findall(r'<a [^>]*target="_blank"[^>]*>', src):
        check('rel="noopener noreferrer"' in tag, "%s: every link that opens a new tab has rel=noopener" % name)
    check(re.search(r"\bmethod\s*:", src) is None and "XMLHttpRequest" not in src and "sendBeacon" not in src, "%s makes GET requests only" % name)
    for url in re.findall(r'fetch\(\s*"([^"]*)"', src):
        check(not url.startswith(("/", "http")), "%s: fetch URLs are relative (%s)" % (name, url))
css = read("web/themes/dispatch/dispatch.css")
small = [float(x) for x in re.findall(r"font(?:-size)?:[^;{}]*?(\d+(?:\.\d+)?)px", css) if float(x) < 14]
check(not small, "no fixed type size under 14 px in dispatch.css")

# ---------- node: the feed cache ----------
node = shutil.which("node")
if node:
    a, b = CORE.find("  const FEED_TTL ="), CORE.find("  // ---------- one rule for pins")
    check(-1 < a < b, "the feed cache block is where the test expects it")
    js = r"""
let NOW = 1000000; const realNow = Date.now; Date.now = () => NOW;
const S = { feeds: {}, failed: {}, status: { feeds: { ships: {}, wire: {} } } }, sent = [], calls = [];
let fail = false;
const api = (p) => { calls.push(p); return fail ? Promise.reject(new Error("502")) : Promise.resolve({ ok: p !== "feed/ships", at: "t", data: { n: calls.length } }); };
const emit = (ev, a) => sent.push(ev + ":" + a);
const absent = (name) => !(name in S.status.feeds);
const statusKnown = Promise.resolve();
""" + CORE[a:b] + r"""
(async () => {
  const out = {};
  out.due0 = due("ships"); out.dueAbsent = due("gfw");
  const first = await need("ships");
  out.first = [first.n, first._ok, calls.length, sent.join()]; out.dueAfter = due("ships");
  NOW += FEED_TTL - 1; await need("ships"); out.cached = calls.length; out.dueJustUnder = due("ships");
  NOW += 1; out.dueAtTtl = due("ships"); const second = await need("ships"); out.second = [second.n, calls.length, second !== first];
  // a failed refresh keeps the copy in hand, marks the failure, and is not due again until the wait is over
  NOW += 180000; fail = true; const third = await need("ships"); out.failKeeps = [third === second, S.failed.ships === true, due("ships")];
  NOW += 180000; fail = false; out.dueAfterFail = due("ships"); const fourth = await need("ships"); out.recovered = [fourth.n, S.failed.ships === undefined];
  // a feed that has never loaded and fails: rejected, marked, retried later
  fail = true; out.neverLoaded = await need("wire").then(() => "resolved", () => "rejected"); out.wireDue = due("wire");
  NOW += FEED_TTL; fail = false; out.wireDueLater = due("wire"); out.wireBack = (await need("wire")).n > 0;
  out.absentAsk = await need("gfw").then(() => "resolved", () => "rejected"); out.calls = calls.join();
  // two askers at once share one request
  NOW += 180000; const before = calls.length; await Promise.all([need("ships"), need("ships")]); out.shared = calls.length - before;
  console.log(JSON.stringify(out));
})();
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    check(r.returncode == 0, "node ran the feed cache: " + r.stderr[-300:])
    o = json.loads(r.stdout)
    check(o["due0"] is True and o["dueAbsent"] is False, "a feed never asked for is due; a feed this copy lacks never is")
    check(o["first"] == [1, False, 1, "feed:ships"] and o["dueAfter"] is False, "the first ask fetches, keeps the envelope's ok flag, announces the new copy, and the feed is then not due")
    check(o["cached"] == 1 and o["dueJustUnder"] is False, "inside the keep time the copy in hand answers")
    check(o["dueAtTtl"] is True and o["second"] == [2, 2, True], "at the keep time the feed is due and a new copy is fetched")
    check(o["failKeeps"] == [True, True, False], "a failed refresh keeps the copy in hand, marks the failure, and does not ask again at once")
    check(o["dueAfterFail"] is True and o["recovered"][0] > 2 and o["recovered"][1] is True, "after the wait a failed feed is asked for again and the failure mark is cleared")
    check(o["neverLoaded"] == "rejected" and o["wireDue"] is False and o["wireDueLater"] is True and o["wireBack"] is True, "a feed that failed with nothing in hand is retried later and comes back")
    check(o["absentAsk"] == "rejected" and "gfw" not in o["calls"], "a feed this copy lacks is never requested")
    check(o["shared"] == 1, "two askers at once share one request")
else:
    print("node not found: skipped the feed cache run")


# video-only posts: the marks that let web/media.js hide a post's own words
_d = read("web/themes/dispatch/dispatch.js"); _s = read("web/themes/dispatch/dispatch-sections.js"); _m = read("web/themes/dispatch/dispatch-map.js")
check("GTMedia.itemClass(e)" in _d and 'class="e-title${window.GTMedia ? window.GTMedia.textClass(e)' in _d and 'class="e-sum${window.GTMedia' in _d, "dispatch entry, title and summary carry the media marks")
check('<p class="e-src">${src}' in _d and "e-kick" in _d, "dispatch source and kicker lines stay unmarked")
check("GTMedia.itemClass(i)" in _s and 'r-t${window.GTMedia ? window.GTMedia.textClass(i)' in _s, "dispatch official rows carry the media marks")
check("GTMedia.itemClass(item)" in _m and "GTMedia.textClass(item)" in _m and ", p) };" in _m, "dispatch map popup carries the media marks")


# ---------- the "Last 24 hours" block under the lead ----------
_h = read("web/dispatch.html")
check('<section class="last24" aria-labelledby="last24-h">' in _h and '<h2 id="last24-h">Last 24 hours</h2>' in _h and 'id="last24-body"' in _h, "the front page has a Last 24 hours section with its own h2 (say.js adds a Listen button)")
check(_h.index('id="bluf"') < _h.index('class="last24"') < _h.index('class="rail"'), "the block sits under the bluf and above the rail")
check("function renderLast24()" in _d and 'renderLast24(); renderWorld()' in _d and 'if (v === "home") { renderLast24()' in _d, "renderLast24 is called with the other home renders (not on the wall)")
check('setHtml(host,' in _d.split("function renderLast24()")[1].split("function renderWorld")[0] and "last24, countryOf" in _d, "the block repaints through setHtml and last24 is on the GT2 export")
_r = _d.split("function renderLast24()")[1].split("function renderWorld")[0]
check('class="last24-line"' in _r and "GTMedia.itemClass(e)" in _r and "GTMedia.html(e, { compact: true })" in _r and "▶ Video" in _r and "data-show" in _r and 'rel="noopener noreferrer"' in _r, "summary line, video marks, player, map link and safe external links are in the block")
check("ico[" not in _r and "t.word" not in _r and "r.reach" not in _r and "Up and down" not in _r and "L24_REACH" not in _d and 'class="l24-alt"' in _r and 'Overnight' in _r and 'Daytime' in _r, "the block carries no comparison code, and the strip has a text alternative list with Overnight and Daytime named in words")
check("${t.name}" not in _r and "${e.title}" not in _r and "${r.sentence}" not in _r, "dynamic strings go through esc()")
check(".last24 " in css and 'body[data-view="wall"] .last24 { display: none; }' in css and ".l24-item" in css, "the block has its CSS and is hidden in the wall view")

if node:
    a, b = CORE.find("  // ---------- last 24 hours: the pure part"), CORE.find("  // ---------- end of the pure part")
    check(-1 < a < b, "the last24 pure block is where the test expects it")
    js = r"""
const THEATRES = { "ukraine-russia": ["Ukraine and Russia"], "middle-east": ["Middle East and Gulf"], "europe-nato": ["Europe and NATO"] };
const thName = (k) => (THEATRES[k] ? THEATRES[k][0] : ""), nf = (n) => String(n);
""" + CORE[a:b] + r"""
const H = 36e5, out = {};
// 2026-11-01 15:00 UTC = 10:00 EST (clocks went back at 06:00 UTC that morning)
const NOW = Date.UTC(2026, 10, 1, 15, 0);
let id = 0; const E = (hoursAgo, o) => Object.assign({ id: "e" + (++id), ts: NOW - hoursAgo * H, title: "t" + id, theatre: "ukraine-russia", cat: "other", src: "wire", place: "" }, o || {});
out.empty = last24([], NOW); out.nullIn = last24(null, NOW).total;
// overnight across the DST change: 04:00Z = 00:00 EDT (night), 12:30Z = 07:30 EST (night), 13:30Z = 08:30 EST (day)
const dst = [ { id: "a", ts: Date.UTC(2026, 10, 1, 4, 0), theatre: "ukraine-russia", title: "a", cat: "other" },
  { id: "b", ts: Date.UTC(2026, 10, 1, 12, 30), theatre: "ukraine-russia", title: "b", cat: "other" },
  { id: "c", ts: Date.UTC(2026, 10, 1, 13, 30), theatre: "middle-east", title: "c", cat: "other" } ];
const rd = last24(dst, NOW); out.dst = [rd.total, rd.overnight];
// spring: 2026-03-08 clocks go forward at 07:00 UTC. now = 16:00Z (12:00 EDT); 06:30Z = 01:30 EST (night); 12:30Z = 08:30 EDT (day); 11:30Z = 07:30 EDT (night)
const SN = Date.UTC(2026, 2, 8, 16, 0), sp = last24([ { ts: Date.UTC(2026, 2, 8, 6, 30), title: "x" }, { ts: Date.UTC(2026, 2, 8, 12, 30), title: "y" }, { ts: Date.UTC(2026, 2, 8, 11, 30), title: "z" } ], SN); out.spring = [sp.total, sp.overnight];
// counts, previous window, comparison and sentence
const list = [];
for (let i = 0; i < 12; i++) list.push(E(1 + i, { title: "cur ua " + i }));          // 12 in ukraine, 1..12 h ago
for (let i = 0; i < 4; i++) list.push(E(13 + i, { theatre: "middle-east", title: "cur me " + i }));
for (let i = 0; i < 10; i++) list.push(E(25 + i, { title: "prev ua " + i }));
for (let i = 0; i < 6; i++) list.push(E(36 + i, { theatre: "middle-east", title: "prev me " + i }));
for (let i = 0; i < 4; i++) list.push(E(27 + i, { title: "prev extra " + i }));   // 20 entries in the previous 24 h
list.push(E(62, { title: "oldest" }));      // the wire reaches back 62 h: deep enough to be compared
list.push(E(0.5, { day: 1, title: "date only" })); list.push(E(-2, { title: "future" }));  // both ignored
const r = last24(list, NOW);
out.counts = [r.total, r.prev, r.reach, r.pct, r.byTheatre.map((t) => t.key + ":" + t.n).join()];
out.hours = [r.hours.length, r.hours.reduce((a, h) => a + h.n, 0), r.hours[22].n, r.hours[23].n, r.hours.filter((h) => h.overnight).length];
out.sentence = r.sentence;
// ranking, one per place and kind, near-duplicates
const rk = [ E(1, { cat: "alert", title: "alert one", place: "Kyiv" }), E(2, { cat: "strike", title: "strike old", place: "Kharkiv" }), E(3, { cat: "strike", title: "strike older same place", place: "Kharkiv" }),
  E(0.5, { cat: "drone", title: "drone", place: "Odesa" }), E(4, { cat: "casualty", title: "casualty", place: "Gaza", theatre: "middle-east" }), E(5, { cat: "missile", title: "missile", place: "Dnipro" }),
  E(6, { cat: "energy", title: "Power plant hit near Zaporizhzhia and a very long tail of words that goes on for ever", place: "Zaporizhzhia" }), E(7, { cat: "energy", title: "Power plant hit near Zaporizhzhia and a very long tail of words that differs later", place: "Enerhodar" }),
  E(8, { cat: "maritime", title: "ship hit", place: "Red Sea", theatre: "middle-east" }), E(0.2, { cat: "other", title: "noise" }), E(9, { cat: "strike", title: "strike new place", place: "Sumy" }), E(0.1, { cat: "strike", title: "Strike NEWEST", place: "Lviv" }) ];
const t = last24(rk, NOW).top; out.top = t.map((e) => e.title);
// sources of different depth (pins deep, wire shallow), the wire and Telegram only, and a thin deep source: the result never carries a comparison
const mix = []; for (let i = 0; i < 10; i++) mix.push(E(1 + i, { src: "pin", title: "p" + i })); for (let i = 0; i < 22; i++) mix.push(E(26 + i, { src: "pin", title: "pp" + i })); mix.push(E(61, { src: "pin", title: "pold" }));
for (let i = 0; i < 40; i++) mix.push(E(0.5 + i / 2, { src: "wire", title: "w" + i, theatre: "europe-nato" })); for (let i = 0; i < 3; i++) mix.push(E(25 + i, { src: "wire", title: "ww" + i, theatre: "europe-nato" })); mix.push(E(30, { src: "wire", title: "wold", theatre: "europe-nato" }));
const w48 = []; for (let i = 0; i < 30; i++) w48.push(E(1 + i * 0.5, { src: i % 2 ? "wire" : "telegram", title: "n" + i })); for (let i = 0; i < 30; i++) w48.push(E(25 + i * 0.7, { src: i % 2 ? "wire" : "telegram", title: "q" + i }));
out.nocmp = [list, mix, w48, mix.filter((e) => e.src === "wire"), []].map((d) => { const x = last24(d, NOW); return [x.prev, x.pct, x.kinds.length, x.reach, JSON.stringify(x.sentence) + JSON.stringify(x.byTheatre) + JSON.stringify(x.hours)]; });
out.mixTotal = last24(mix, NOW).total;
out.topLen = last24(Array.from({ length: 30 }, (_, i) => E(i / 2 + 0.1, { cat: "strike", title: "s" + i, place: "P" + i })), NOW).top.length;
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    check(r.returncode == 0, "node ran last24: " + r.stderr[-400:])
    o = json.loads(r.stdout)
    if os.environ.get("L24_DEBUG"): print(json.dumps(o, indent=1))
    e = o["empty"]
    check(e["total"] == 0 and e["top"] == [] and len(e["hours"]) == 24 and e["byTheatre"] == [] and e["prev"] is None and "Nothing recorded" in e["sentence"] and o["nullIn"] == 0, "empty input gives zero counts, 24 empty hours and a plain sentence")
    check(o["dst"] == [3, 2], "overnight is 8 PM to 8 AM Eastern across the fall DST change (07:30 EST is night, 08:30 EST is day)")
    check(o["spring"] == [3, 2], "overnight across the spring DST change (01:30 EST and 07:30 EDT are night, 08:30 EDT is day)")
    check(o["counts"][:4] == [16, None, False, None], "24 h total 16 (date-only and future entries left out); no previous-day figure, no percentage")
    check(o["counts"][4] == "ukraine-russia:12,middle-east:4", "theatre counts are plain numbers, biggest first: " + o["counts"][4])
    check(o["hours"][:2] == [24, 16] and o["hours"][2] == 1 and o["hours"][3] == 0, "24 hourly buckets, newest last (an entry exactly 1 h old is in the second-newest), every entry in exactly one")
    check(o["sentence"] == "In the last 24 hours: 16 entries. Overnight (8 PM to 8 AM Eastern) saw 13 of them, most in Ukraine and Russia (10), then Middle East and Gulf (3).", "the sentence reads in plain words, with no comparison: " + o["sentence"])
    check(all(x[:4] == [None, None, 0, False] for x in o["nocmp"]) and o["mixTotal"] == 50, "whatever the depth of the sources, the result never carries a comparison, and every entry still counts toward the total")
    bad = re.compile(r"percent more|percent fewer|percent|Compared with|up from none|\bup \d|\bdown \d|\bflat\b|▲|▼|▬|about the same")
    check(not any(bad.search(x[4]) for x in o["nocmp"]) and not bad.search(o["sentence"]), "no output ever holds a comparison word: percent, up/down, flat, arrows")
    check(o["top"] == ["Strike NEWEST", "strike old", "strike new place", "missile", "casualty", "Power plant hit near Zaporizhzhia and a very long tail of words that goes on for ever"], "rank order, one per place and kind, near-duplicate titles dropped, at most 6: " + json.dumps(o["top"]))
    check(o["topLen"] == 6, "the top list stops at 6")

# ---------- every entry row, popup and Official row names its country, with an aria-hidden flag ----------
check("const ctryHtml = (e)" in CORE and 'class="fl" aria-hidden="true"' in CORE.split("const ctryHtml")[1][:260] and "esc(c.name)" in CORE.split("const ctryHtml")[1][:320] and "ctryHtml }" in CORE, "ctryHtml gives an aria-hidden flag and the escaped country name, or nothing, and is on the GT2 export")
_eh = CORE.split("function entryHtml(e, opt)")[1].split("function groupedHtml")[0]
check("cty = ctryHtml(e)" in _eh and '${cty ? cty + " · " : ""}${esc(kick || SRC[e.src])}' in _eh and "window.GTMedia.itemClass(e)" in _eh and "textClass(e)" in _eh and '"▶ Video"' in _eh, "the shared entry row (Latest on the map and wire, Feed, topic/region lists, In view) puts the country first in the kicker and keeps the video label and the media marks")
check("G.ctryHtml({ cc: [p.country, p.country_name] })" in MAP, "the map popup names the country")
check("G.ctryHtml({ cc: [i.cc, i.country] })" in SEC, "Official rows name their country when the item has one")
check("ctryHtml(e) ? ctryHtml(e)" in CORE.split("function renderLast24")[1], "the Last 24 hours items name their country")
check("undefined" not in CORE.split("const ctryHtml")[1].split("fetch(")[0], "the country helper never prints undefined")

# ---------- the real ticker item builder ----------
check("▶" not in TICK.split("function item")[1].split("function build")[0] and "tick-play" in TICK and ".tick-play" in css, "the ticker's video mark is a drawn triangle, not a character that a font may print as a grey page glyph")
if node:
    a, b = CORE.find("  let TH = { a3"), CORE.find("  const FLAGS = ")
    c, d = CORE.find("  const flagOf"), CORE.find("  // \"🇺🇦 Ukraine\" as HTML")
    t0, t1 = TICK.find("  function item(e, copy)"), TICK.find("  function build()")
    check(min(a, b, c, d, t0, t1) > -1, "the ticker builder blocks are where the test expects them")
    js = r"""
const S = {}, emit = () => {}, esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const FLAGS = true;
""" + CORE[a:b] + CORE[c:d] + r"""
const G = { cat: (k) => ["Drone", "violent"], ago: () => "8 min ago", countryOf, flagOf };
const window = { GTMedia: { has: (e) => !!e.media } }, SRC = { pin: "Event map", wire: "News wire", telegram: "Telegram" };
""" + TICK[t0:t1] + r"""
TH = { a3: { UKR: ["ukraine-russia", 0, 0, "Ukraine"], IRN: ["middle-east", 0, 0, "Iran"], ZZZ: ["x", 0, 0, "Nowhere"] }, a2: { UA: "UKR", IR: "IRN" }, names: { ukraine: "UKR" } };
const mk = (src, cc, extra) => Object.assign({ id: src + 1, ts: 1, title: "Headline", cat: "drone", src, cc, url: "https://example.com/x" }, extra || {});
const out = {
  viaCountries: item(mk("wire", ["UKR"]), false), pin: item(mk("pin", ["UKR", "Ukraine"], { pid: 1, ll: [1, 2] }), false), wire: item(mk("wire", "UA"), false), tg: item(mk("telegram", ["IR"], { media: [{}] }), false),
  none: item(mk("wire", undefined), false), unknown: item(mk("wire", ["Atlantis"]), false), noflag: item(mk("wire", "ZZZ"), false), copy: item(mk("wire", "UA"), true),
};
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    check(r.returncode == 0, "node ran the ticker item builder: " + r.stderr[-400:])
    o = json.loads(r.stdout)
    for k, name, flag in (("pin", "Ukraine", "\U0001F1FA\U0001F1E6"), ("wire", "Ukraine", "\U0001F1FA\U0001F1E6"), ("tg", "Iran", "\U0001F1EE\U0001F1F7")):
        check('<span class="tick-c"><span class="fl" aria-hidden="true">%s</span> <span class="tick-cn">%s</span></span><span class="tick-t">Headline' % (flag, name) in o[k], "a %s item shows an aria-hidden flag and the country name just before the headline" % k)
    check('<span class="fl" aria-hidden="true">\U0001F1FA\U0001F1E6</span> <span class="tick-cn">Ukraine</span>' in o["viaCountries"], "a wire entry whose API item has only countries: ['UKR'] gets the flag and name")
    check("cc: i.cc || i.countries" in CORE and "cc: [p.country, p.country_name]" in CORE, "pins keep [country, name]; wire and Telegram entries take cc or the API's countries list")
    check('data-show="1"' in o["pin"] and 'target="_blank"' in o["wire"] and 'tabindex="-1"' in o["copy"], "pins still open on the map, wire items their source, and the second copy stays out of the tab order")
    check('tick-play' in o["tg"] and '▶' not in o["tg"] and 'tick-ago' in o["tg"] and 'tick-tag' in o["tg"], "the video mark, the time and the category stay in the item")
    check("tick-c" not in o["none"] and "tick-c" not in o["unknown"], "no country, or an unknown one: no prefix")
    check('<span class="tick-c"><span class="tick-cn">Nowhere</span></span>' in o["noflag"], "a country with no ISO-2 code prints its name and no flag span")
    check("undefined" not in r.stdout and "null" not in r.stdout, "nothing prints undefined or null")


# 1.16.0: translated news keeps lang/translated and says it is a translation
_dd = read("web/themes/dispatch/dispatch.js")
check("lang: i.lang, translated: !!i.translated" in _dd, "dispatch wire/telegram entries keep lang and translated (boolean)")
check(_dd.count("${tlab(e)}") == 2 and "translatedLabel" in _dd and "e && e.translated" in _dd, "dispatch kickers (entry and last-24 row) carry the Translated-from label only for translated items")
check("GTMedia.itemClass(e)" in _dd and "GTMedia.textClass(e)" in _dd, "dispatch still marks items with itemClass/textClass")

print("ok: %d checks" % ok)
