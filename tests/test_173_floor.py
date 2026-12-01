"""Offline tests for 1.7.3, the Watch Floor theme (web/floor.html, web/themes/floor/).

Static checks on the theme's files, and node runs web/themes/floor/core.js against a stub browser (no DOM library,
no network): a reply the page cannot read and a request that never answers must both end as an error and leave the
"loading" set, so the feed is asked for again at the next refresh.

Run: python3 -I tests/test_173_floor.py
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


CORE, MAP, PANELS, BOARD, CSS = (read("web/themes/floor/" + f) for f in ("core.js", "map.js", "panels.js", "board.js", "floor.css"))
JS = CORE + MAP + PANELS + BOARD

# ---------- ships ----------
ships = MAP[MAP.index("    ships() {"):MAP.index("    ukmto() {")]
check('sg = !!l && /[SG]/.test(l.marks || "")' in ships, "a ship is marked only when a list says sanctioned (S) or shadow fleet (G), as Classic's isSG does")
check("listed: sg," in ships and "listed: !!l" not in ships, "the amber mark follows that rule, not 'is on any list' (port detentions are not sanctions)")
check('sg ? " · <b>on a sanctions or shadow-fleet list</b>"' in ships, "only such a ship is worded as sanctioned in its popup")
check('l ? " Lists: "' in ships, "any listed ship still names its lists in the popup")
sea_c = PANELS[PANELS.index("  function seaC()"):PANELS.index("  // ---------- Outages and cyber")]
check("fs && (!fs.ok || fs.stale)" in sea_c and "last good run" in sea_c, "the ships panel says when the ship feed failed or is overdue")
check("a.bbox.map(Number).join" in sea_c, "a sea area's box reaches the page as numbers only")

# ---------- a map view loads what it draws ----------
check("const viewFeeds = (v) => ((WF.VIEWS[v] || {}).feeds || []).map(([f]) => f);" in BOARD, "the feeds behind a map view are read from WF.VIEWS")
check("else if (d.view) { WF.need(viewFeeds(d.view)); WF.setView(d.view);" in BOARD, "picking a map view asks for that view's feeds (Sea on another board drew no ships)")
check("...B[S.board].need, ...viewFeeds(S.view)" in BOARD, "the two-minute refresh covers the view on screen as well as the board")
views = dict(re.findall(r'^    (\w+): \{ name: "[^"]+", pins: .*?, feeds: (\[\[.*?\]\]), legend', MAP, re.M))
check(set(views) == {"conflict", "air", "sea", "outages", "hazards", "advisories"}, "six map views, each naming its feeds (%s)" % sorted(views))
check(all(n in views["sea"] for n in ('"ships"', '"ukmto"', '"portwatch"')), "the Sea view names ships, incidents at sea and chokepoints")

# ---------- the ticker names each entry's country ----------
_tk = BOARD[BOARD.index("const tkCc"):BOARD.index("function tkMeasure")]
check("WF.ccTag(i)" in _tk and 'class="tk-fl" aria-hidden="true"' in _tk and 'class="tk-cn"' in _tk and '<span class="sr">, </span>' in _tk, "the ticker prints the country flag (aria-hidden) and name as text, read 'Country, headline'")
check("${tkCc(i)}" in _tk, "the country opens the headline in the ticker item")
check("WF.ccTag" in CORE and "geo/theatres.json" in BOARD and "cc: p.country" in PANELS and "cc: (i.countries || [])[0]" in PANELS, "the country comes from the log entry (pin country, first wire or Telegram country) and the shared a3 to a2 table")
check("tk-cc" in CSS, "the ticker's country block is styled")
check('SHORT = { USA: "United States", COD: "DR Congo" }' in CORE and "SHORT[a3] ||" in CORE, "Floor uses the same short country names as Classic and Dispatch")
check("WF.ccHtml(i)" in BOARD[BOARD.index("function renderLog"):BOARD.index("function renderLog") + 6000] and "WF.ccHtml({ cc: p.country" in MAP and 'aria-hidden="true"' in CORE[CORE.index("WF.ccHtml"):CORE.index("WF.ccSet")], "log rows and map popups show the country flag (aria-hidden) and name")

# ---------- hardening ----------
check("if (![lon, lat, z].every(Number.isFinite)) return;" in BOARD, "a row with no position does nothing when pressed")
check('data-fly="${+ll[0]},${+ll[1]},${+z || 5}"' in PANELS, "a row's position reaches the page as numbers only")
check('lost ? "amber"' in BOARD and '"No feed status since "' in BOARD, "the feed light says when the status stopped answering")
check("No feed status since ${esc(lostAt)}" in BOARD, "the Systems panel says it too (the wall view shows no light)")
check("dirty.add(name)" in BOARD and "function render() { flushMap();" in BOARD, "map sources are rebuilt once a frame, before the page is drawn")
check(re.search(r"html\.wall \{ font-size: max\(16px, 1\.146vw\); \}", CSS) is not None, "wall view type never drops under the page's 16 px base")
sizes = [float(x) for x in re.findall(r"font(?:-size)?:[^;{}]*?(?<![\d.])(\d*\.\d+|\d+)rem", CSS)]
check(sizes and min(sizes) >= 0.875, "no type under 0.875 rem (14 px) in floor.css (smallest %s rem)" % (min(sizes) if sizes else "?"))
check(re.search(r"font(?:-size)?:[^;{}]*?(?<![\d.])(?:[0-9]|1[0-3])(?:\.\d+)?px", CSS) is None, "no type set under 14 px in floor.css")
blank = JS.count('target="_blank"')
check(blank and blank == JS.count('target="_blank" rel="noopener"'), "every link that opens a new tab has rel=noopener (%d)" % blank)
check("—" not in re.sub(r"/\*.*?\*/|//[^\n]*", "", JS, flags=re.S), "no em dash in text a reader sees")

# ---------- behaviour: node runs core.js against a stub browser ----------
node = shutil.which("node")
check(node is not None, "node is installed (needed for the behaviour checks)")
HARNESS = r"""
const fs = require("fs"), vm = require("vm");
const src = fs.readFileSync(process.argv[process.argv.length - 1], "utf8");
const timers = [];
const replies = {};   // path -> "hang" | {status, body} ; default 200 {}
const asked = [];
const win = { addEventListener() {}, AbortController };
const ctx = { window: win, document: { getElementById: () => null, addEventListener() {}, hidden: false }, localStorage: { getItem: () => null, setItem() {} },
  location: { search: "" }, URLSearchParams, Intl, Date, Math, Number, JSON, Promise, Map, Set, Object, Array, String, Error, TypeError, console, AbortController,
  requestAnimationFrame: () => 1, clearTimeout: (i) => { if (timers[i]) timers[i].off = true; }, setTimeout: (fn, ms) => timers.push({ fn, ms }) - 1,
  fetch: (url, opt) => { asked.push(url); const r = replies[url];
    if (r === "hang") return new Promise((_, rej) => { opt.signal.addEventListener("abort", () => { const e = new Error("aborted"); e.name = "AbortError"; rej(e); }); });
    const rr = r || { status: 200, body: "{}" };
    return Promise.resolve({ ok: rr.status === 200, status: rr.status, json: () => Promise.resolve(JSON.parse(rr.body)) }); } };
vm.runInNewContext(src, ctx);
const WF = win.WF, tick = () => new Promise((r) => setImmediate(r));
const state = (n) => ({ loading: WF.LOADING.has(n), err: WF.ERR[n] || null, have: n in WF.D });
(async () => {
  const out = {};
  replies["api/status"] = { status: 200, body: JSON.stringify({ now: "2026-11-26T05:00:00Z", feeds: { ships: { ok: true }, wire: { ok: true } } }) };
  replies["api/feed/ships"] = { status: 502, body: "{}" };
  WF.load("ships"); out.heldBeforeStatus = asked.length === 0 && WF.held() === 1;
  await WF.load("status"); await tick(); await tick();
  out.askedAfterStatus = asked.slice();
  out.notListed = (await WF.load("telegram"), asked.includes("api/feed/telegram"));
  // a reply the page cannot read
  replies["api/feed/ships"] = { status: 200, body: "null" };
  await WF.load("ships"); out.unreadable = state("ships");
  // an HTTP error
  replies["api/feed/ships"] = { status: 502, body: "{}" };
  await WF.load("ships"); out.http = state("ships");
  // a request that never answers: the page's own 60 s timer gives up on it
  replies["api/feed/ships"] = "hang";
  const p = WF.load("ships"); await tick();
  out.hungLoading = WF.LOADING.has("ships");
  const t = timers.filter((x) => !x.off).pop(); out.timerMs = t.ms; t.fn(); await p;
  out.hung = state("ships");
  // and it recovers
  replies["api/feed/ships"] = { status: 200, body: JSON.stringify({ ok: false, error: "TimeoutError", data: { count: 2, points: [[1, 2], [3, 4]] } }) };
  await WF.load("ships"); out.recovered = state("ships"); out.count = WF.D.ships.count;
  out.liveTimers = timers.filter((x) => !x.off).length;
  // times: Eastern am/pm by default, UTC on request
  out.et = WF.fmtT(Date.UTC(2026, 10, 26, 5, 8, 5)); out.etSecs = WF.fmtT(Date.UTC(2026, 6, 4, 17, 0, 9), true);
  WF.setZone("utc"); out.utc = WF.fmtT(Date.UTC(2026, 10, 26, 5, 8, 5)); WF.setZone("et");
  out.ago = [WF.ago(Date.now() - 17 * 60000), WF.ago(Date.now() - 125 * 60000), WF.ago(NaN)];
  console.log(JSON.stringify(out));
})();
"""
r = subprocess.run([node, "-e", HARNESS, "--", os.path.join(PROJ, "web/themes/floor/core.js")], capture_output=True, text=True, timeout=60)
check(r.returncode == 0, "the node harness runs (%s)" % r.stderr.strip()[-300:])
o = json.loads(r.stdout)
check(o["heldBeforeStatus"], "a feed is not asked for before the status has answered")
check("api/feed/ships" in o["askedAfterStatus"], "a held feed is asked for once the status lists it")
check(o["notListed"] is False, "a feed the status does not list is never asked for")
check(o["unreadable"] == {"loading": False, "err": "the reply could not be read", "have": False}, "a reply the page cannot read is an error in plain words and leaves the loading set (%s)" % o["unreadable"])
check(o["http"] == {"loading": False, "err": "HTTP 502", "have": False}, "an HTTP error is reported and leaves the loading set")
check(o["hungLoading"] is True and o["timerMs"] == 60000, "a request with no answer is given 60 seconds")
check(o["hung"] == {"loading": False, "err": "no answer in 60 s", "have": False}, "after that it is an error and leaves the loading set (%s)" % o["hung"])
check(o["recovered"] == {"loading": False, "err": None, "have": True} and o["count"] == 2, "the next good reply clears the error, and a feed marked failing still gives its last ships")
check(o["liveTimers"] == 0, "every request clears its own timer")
check(o["et"] == "12:08 AM" and o["etSecs"] == "1:00:09 PM", "times show as am/pm Eastern by default, winter and summer (%s, %s)" % (o["et"], o["etSecs"]))
check(o["utc"] == "05:08Z", "UTC on request")
check(o["ago"] == ["17 min ago", "2 h 5 min ago", "–"], "time-since wording (%s)" % o["ago"])

# ---------- video (1.11.0): every place an item is drawn shows its video through GTMedia ----------
HTML = read("web/floor.html")
check("WF.hasVid = (item)" in MAP and "window.GTMedia.has(item)" in MAP and "window.GTMedia.html(item" in MAP, "map.js reads video through window.GTMedia, guarded for when it is absent")
check('"Open the source", p, false)' in MAP and '<p class="vidl">▶ Video</p>${vid(item)}' in MAP, "a map popup shows a '▶ Video' label and the click-to-play block")
check(all(("media: " + v + ".media, kind: \"" + k + "\"") in PANELS for v, k in (("p", "pin"), ("i", "wire"), ("i", "tg"), ("i", "ukmto"), ("i", "cyber"), ("p", "quake"), ("p", "hazard"), ("i", "official"), ("i", "embassy"))) and "media: i.media, kind: n" in PANELS, "every log-entry maker carries `media` through")
check("WF.vid(i, true)" in BOARD and '<span class="vidl">▶ Video</span>' in BOARD, "a Log row labels a video '▶ Video' in words and draws the compact player")
check('data-vid="1"' in BOARD and "▶ Has video" in BOARD and "(!S.vid || WF.hasVid(i))" in BOARD and "d.vid" in BOARD and "vid: false" in CORE, "the Log has a 'Has video' filter chip, shown only when an entry has a video")
check("tk-v" in BOARD and '▶<span class="sr"> Video</span>' in BOARD, "the ticker shows only a small ▶ text marker (with a screen-reader word), no player")
check("WF.vid(i, true)" in PANELS and "▶ Video" in PANELS, "panels listing items (Official statements, embassy alerts, newest pin per theatre) show the video or its label")
check(".le .tx .gtm { position: relative; z-index: 2; }" in CSS, "the player sits above the Log row's whole-row link")
check(re.search(r"youtube|vimeo", JS + CSS, re.I) is None, "the Floor never names a video host: media.js loads nothing until the click")
# ---------- video-only posts (1.13.0) ----------
check("WF.ic = (item)" in MAP and "window.GTMedia.itemClass" in MAP and "WF.tc = (item)" in MAP and "window.GTMedia.textClass" in MAP and "WF.tw = " in MAP, "map.js has guarded helpers over GTMedia.itemClass/textClass (empty when GTMedia is absent)")
check('<div class="pop${WF.ic(item)}"><h3 class="${WF.tc(item).trim()}">' in MAP and "words === false" in MAP and 'p, false); };' in MAP, "a map popup marks its container and its title/summary, never the source line, video label or link")
check('<li class="le s${i.sev}${WF.ic(i)}">' in BOARD and "WF.tc(i)" in BOARD and '<span class="sum${WF.tc(i)}">' in BOARD, "a Log row marks the row and only the title and summary words")
check('class="srcl"' in BOARD and "u && WF.ic(i)" in BOARD, "a video post keeps a link to its source in the meta line when the words are hidden")
check('tk-t${WF.tc(i)}' in BOARD and BOARD.count("${WF.ic(i)}") >= 3, "the ticker marks its entry and its words")
check("WF.tw(n, esc(n.title))" in PANELS and "WF.tw(i, esc(i.title))" in PANELS and PANELS.count("WF.ic(") >= 3 and 'class="tile${t.cls' in PANELS, "panel lists mark the post words and their row or tile")
check(re.search(r"kind: \"tg\"", PANELS) is not None and 'media: i.media, kind: "wire"' in PANELS, "the Telegram and wire log entries keep the kind/url/media fields GTMedia.isPost reads")
check(HTML.index("media.js") < HTML.index("themes/floor/core.js"), "media.js loads before the Floor's own scripts")


# 1.16.0: translated news keeps lang/translated and says it is a translation
check(PANELS.count("lang: i.lang, translated: !!i.translated") >= 3, "floor wire, Telegram and power log entries keep lang and translated (boolean)")
_fm = read("web/themes/floor/map.js"); _fb = read("web/themes/floor/board.js")
check("WF.tlab = " in _fm and "translatedLabel" in _fm and "item.translated" in _fm and "WF.tlab(i)" in _fb, "floor log meta carries the Translated-from label, only for translated entries")

print("test_173_floor: %d checks passed" % ok)
