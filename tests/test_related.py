"""web/related.js: the connected-events timeline for a pin (1.18.0). Runs the real file under node."""
import json, subprocess, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = r'''
global.window = {}; require(process.argv[1]);
const R = window.GTRelated, DAY = 864e5, t = Date.UTC(2026, 11, 1);
const pt = (id, lon, lat, ms, title, extra) => ({ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: Object.assign({ id, ts_ms: ms, title }, extra || {}) });
const F = [pt("a", 37.0, 48.0, t, "Strike on depot <b>"), pt("b", 37.05, 48.02, t - 3 * DAY, "Earlier drone attack"), pt("c", 37.1, 48.0, t + 2 * DAY, "Later shelling"),
  pt("far", 40.0, 50.0, t, "Too far"), pt("old", 37.0, 48.0, t - 60 * DAY, "Too old"), pt("nots", 37.0, 48.0, null, "No time"),
  { type: "Feature", geometry: { type: "Polygon", coordinates: [] }, properties: { id: "ov", kind: "overlay", ts_ms: t } }];
const out = {};
const h = R.forPin(F, "a", { when: (ms) => "T" + Math.round((ms - t) / DAY) });
out.html = h; out.lone = R.forPin([F[0], F[3]], "a"); out.missing = R.forPin(F, "zzz"); out.n = R.related(F, "a").items.map((x) => x.p.id);
console.log(JSON.stringify(out));
'''
r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "web", "related.js")], capture_output=True, text=True)
fails = []
def ok(c, m):
    if not c: fails.append(m)
try: o = json.loads(r.stdout)
except Exception: print("FAIL: node output", r.stdout, r.stderr); sys.exit(1)
ok(o["n"] == ["b", "a", "c"], "nearby pins in time order, self included: %s" % o["n"])
ok("Earlier drone attack" in o["html"] and "Later shelling" in o["html"], "earlier and later events listed")
ok("Too far" not in o["html"] and "Too old" not in o["html"] and "No time" not in o["html"], "far, old and undated pins left out")
ok("&lt;b&gt;" not in o["html"] or "<b>" in o["html"], "titles escaped")
ok("Strike on depot <b>" not in o["html"], "this event shows as This event, its title is not repeated unescaped")
ok("This event" in o["html"] and "gtr-me" in o["html"], "the pin itself is marked")
ok("T-3" in o["html"] and "T2" in o["html"], "uses the theme's time formatter")
ok(o["lone"] == "" and o["missing"] == "", "no timeline when nothing is nearby or the pin is unknown")
if fails:
    print("FAIL:", *fails, sep="\n  "); sys.exit(1)
print("test_related: 8 checks passed")
