"""Offline tests for 1.7.3, Classic theme (web/app.js): the audit fixes.

Static checks on the page file, and node runs the Sea tab's freshness note against stub data (no DOM library, no network).

Run: python3 -I tests/test_173_classic.py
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


with open(os.path.join(PROJ, "web", "app.js"), encoding="utf-8") as fh:
    APP = fh.read()

# ---------- one malformed reply does not stop the load ----------
i0, i1 = APP.index("function loadAll()"), APP.index("function loadExt(")
LOAD = APP[i0:i1]
check('const step = (what, fn) => { try { fn(); } catch (err) { console.error("loadAll: " + what, err); } };' in LOAD, "loadAll applies each reply inside its own try/catch")
for name in ("setShips", "setThermal", "setGdelt", "setGfw", "setPw", "setUkmto"):
    check(re.search(r'step\("[a-z]+", \(\) => (\{ [^;]+; )?%s\(' % name, LOAD) is not None, "loadAll guards " + name)
check('step("render", render);' in LOAD and LOAD.index('step("render", render);') < LOAD.index("Object.keys(EXT.feeds).forEach"), "the redraw is guarded and the extension feeds load after it either way")
for src in ("ships", "thermal", "gdelt"):
    check('map.getSource("%s").setData({ type: "FeatureCollection", features: (d.points || []).map(' % src in APP, src + ": a reply with no points draws nothing instead of throwing")

# ---------- push stream: tried again after it was closed ----------
check("const PUSH_RETRY = 2 * 60000;" in APP and "{ es.close(); setTimeout(startPush, PUSH_RETRY); }" in APP, "a closed push stream is opened again")
check("if (PUBLIC || !window.EventSource) return;" in APP, "the public copy still opens no stream")

# ---------- Sea tab ----------
i0, i1 = APP.index("function shipFreshNote()"), APP.index("function pwTable()")
SEA = APP[i0:i1]
check("el.innerHTML = shipFreshNote() + pwTable() + militaryCard()" in SEA, "the Sea tab opens with how fresh the ships are")
check('st.ok === false || st.stale' in SEA and 'class="stale"' in SEA, "a failed or overdue ship feed is said in plain words")
check('details[open] > summary' in SEA and "x.parentNode.open = true" in SEA, "an opened list stays open over a redraw")
check("(d.items || []).map(" in SEA and "#${esc(i.num)}" in SEA, "UKMTO cards: no items is fine, the number is escaped")
check("if (!a || !a.ring) return;" in SEA, "a traffic card whose area has gone does nothing")
check('data-ship="${esc(c.mmsi)}"' in APP and 'data-ship="${c.mmsi}"' not in APP, "ship rows escape the MMSI")

# ---------- escaping and links ----------
check(re.search(r'target="_blank"(?! rel="noopener")', APP) is None, 'every target="_blank" link has rel="noopener"')
for raw in ("#${p.num}", "${p.frp} MW", "${p.mentions} mentions", "${p.thermal.n} VIIRS", "`#${u.num} ", "#${s.ukmto_latest.num}", "<b>${t.count}</b>", "(${c.n})", "(${h.n})"):
    check(raw not in APP, "feed value no longer written raw: " + raw)
check('String(emU[0].title || "").slice(0, 90)' in APP, "an embassy alert with no title cannot stop the banner")
check('Math.round(p.track) + "°" : "–"' in APP, "an aircraft with no track shows a dash, not NaN")

# ---------- Brief and Sources: a failed call is handled ----------
i0, i1 = APP.index("function renderBrief()"), APP.index("function briefCoverage(")
BRIEF = APP[i0:i1]
check(".catch((err) => {" in BRIEF and "The brief did not load." in BRIEF and "if (!Array.isArray(b.theatres)) b.theatres = [];" in BRIEF, "Brief: a failed or malformed reply leaves a plain line, not a blank tab")
check("const u = linkUrl(h.url)" in BRIEF, "Brief headlines link only http(s) addresses")
i0, i1 = APP.index("function renderSources()"), APP.index("// ---------- 1.0: push ----------")
SRC = APP[i0:i1]
check("The source list did not load." in SRC and SRC.count(".catch(") >= 2, "Sources: both calls are caught")
check("—" not in "".join(re.findall(r"The [a-z' ]+ (?:did not load|feed's last refresh)[^`]*", APP)), "no em dash in the new reader text")

# ---------- node: the freshness note ----------
node = shutil.which("node")
if node:
    fn = APP[APP.index("  let shipNewest = [null, null];"):APP.index("  function renderSea() {")]
    js = r"""
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const nf = (n) => (n == null ? "–" : Number(n).toLocaleString("en-US"));
const isoMs = (s) => (s ? Date.parse(s) : null);
const when = (t) => "T" + t;
const S = { feeds: {}, status: {} };
""" + fn + r"""
const out = {};
out.none = shipFreshNote();
S.feeds.ships = { count: 3, points: [[0, 0, 0, 0, "x", "A", 1, "2026-11-26T05:00:00Z"], [0, 0, 0, 0, "x", "B", 2, "2026-11-26T05:07:00Z"], [0, 0, 0, 0, "x", "C", 3, null]] };
S.status = { ships: { ok: true, stale: false } };
out.ok = shipFreshNote();
S.status = { ships: { ok: false } };
out.failed = shipFreshNote();
S.status = { ships: { ok: true, stale: true } };
out.late = shipFreshNote();
S.feeds.ships = { count: 0 };
S.status = {};
out.empty = shipFreshNote();
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, "node runs the freshness note: " + r.stderr[-300:])
    o = json.loads(r.stdout)
    newest = str(int(__import__("datetime").datetime(2026, 11, 26, 5, 7, tzinfo=__import__("datetime").timezone.utc).timestamp() * 1000))
    check(o["none"] == "" and o["empty"] == "", "no ships feed, or one with no positions and no fault: no note")
    check("3 ships on the map" in o["ok"] and "T" + newest in o["ok"] and "stale" not in o["ok"], "healthy feed: the count and the newest position time")
    check('class="stale"' in o["failed"] and "last refresh failed" in o["failed"] and "T" + newest in o["failed"], "failed feed: a warning with the newest position time")
    check("is overdue" in o["late"], "overdue feed: said as overdue")

# ---------- 1.11.0: video attachments (media.js) reach every place the page draws an item ----------
check("const vid = (o, opts)" in APP and "window.GTMedia.html(o, opts)" in APP, "app.js wraps GTMedia.html in a guarded helper")
check(APP.count("vid(p") >= 2 and "vid(i, { compact: true })" in APP and "vid(h, { compact: true })" in APP, "app.js draws video in the event popup, Feed rows and Brief headlines")
check("${vid(p, { compact: true })}</li>`" in APP and "${vid(i, { compact: true })}</li>`" in APP, "pin rows and stream rows both draw the player")
check("▶ Video" in APP and "VID_BADGE" in APP, "video rows carry a text label, not colour only")
check('data-fv="1"' in APP and "feedVideo" in APP and "Has video" in APP, "the Feed has a Has video chip")
check('class="tk-v"' in APP, "the ticker marks a video item with a small marker")
_tk = APP[APP.index("function tickItem"):APP.index("function renderTicker")]
check("flag(k.a3)" in _tk and 'class="tk-c"' in _tk and "SHORT[k.a3] || k.name" in _tk, "the ticker item prints the first country's flag and name from the Feed's helpers")
check('class="fl" aria-hidden="true"' in APP[APP.index("const flag = "):APP.index("const flag2")], "the flag emoji is hidden from assistive technology")
check("TK_SR_COMMA" in _tk and "tickCc(r)" in APP[APP.index("function renderTicker"):APP.index("function tickMeasure")], "the ticker reads 'Country, headline' and its change key includes the country")
_ep = APP[APP.index("function eventPopup"):APP.index("const html = `<div class=\"pop${ic(p)}\"")]
check("flag(pk.a3)" in _ep and "SHORT[pk.a3] || pk.name" in _ep, "the map popup names the country with its flag and the same short name as the ticker")
check('SHORT = { USA: "United States", COD: "DR Congo" }' in APP, "Classic's short country names are the table the other themes copy")
check('i.media' in APP and "media: i.media" in APP, "stream items carry media through the normalisation")
for ext, needle in (("wire.js", "media: x.media"), ("signals.js", "media: i.media"), ("cyber.js", "media: i.media"), ("hazards.js", "media: p.media")):
    with open(os.path.join(PROJ, "web", "ext", ext), encoding="utf-8") as fh:
        T = fh.read()
    check(needle in T and (ext == "hazards.js" or "GTMedia" in T), "ext/%s carries media (and draws it through GTMedia where it lists items)" % ext)
with open(os.path.join(PROJ, "web", "ext", "wire.js"), encoding="utf-8") as fh:
    W = fh.read()
check(W.count("vid(x, { compact: true })") >= 3, "Wire list rows, Telegram rows and the country popup draw video")
with open(os.path.join(PROJ, "web", "index.html"), encoding="utf-8") as fh:
    check('src="media.js' in fh.read(), "index.html loads media.js")

# ---------- 1.13.0: video-only posts, the Classic theme marks the container and the post text ----------
check("GTMedia.itemClass(o)" in APP and "GTMedia.textClass(o)" in APP, "app.js has guarded itemClass/textClass helpers")
check(APP.count("${ic(") >= 4 and APP.count("${tc(") >= 4, "app.js marks the popup, pin row, stream row and Brief headline")
check("GTMedia.itemClass(o)" in W and "GTMedia.textClass(o)" in W, "ext/wire.js uses GTMedia.itemClass and textClass")
check(W.count("ic(x)") >= 3 and W.count("tc(x)") >= 4, "Wire rows, Telegram rows and the country popup are marked")


# 1.16.0: translated news keeps lang/translated and says it is a translation
check("lang: x.lang, translated: !!x.translated" in W, "ext/wire.js Feed stream items keep lang and translated (boolean)")
_app = open(os.path.join(PROJ, "web/app.js"), encoding="utf-8").read()
check(">Translated from ${esc(langName(i.tr.from))}</span>" in _app and ">Translated from ${esc(langName(x.translated.from))}</span>" in W, "Classic Feed rows and the Wire and Telegram rows say Translated from <language>")
check("trBadge(x)" in W and "i.tr ?" in _app, "the label is drawn only for translated items")

print("ok: %d checks" % ok)
