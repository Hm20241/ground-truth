"""Offline tests for web/media.js (1.11.0 video attachments): the pure helpers and the html string, run under node
with a tiny stub of window/document (no browser, no network).

Run: python3 -I tests/test_media.py
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "web", "media.js")
ok = 0


def check(cond, what):
    global ok
    if not cond:
        print("FAIL:", what)
        sys.exit(1)
    ok += 1


node = shutil.which("node")
check(node is not None, "node is installed")

JS = r"""
const styles = []; let clickHandlers = 0;
global.window = {};
global.document = {
  getElementById: () => null,
  createElement: () => ({ set textContent(v) { styles.push(v); } }),
  head: { appendChild: () => {} },
  addEventListener: (t, f, c) => { if (t === "click") clickHandlers++; },
};
require(process.argv[1]);
const M = window.GTMedia, L = M.logic, YT = "dQw4w9WgXcQ";
const out = {};
out.api = [typeof M.html, typeof M.list, typeof M.has, typeof L.ytId];
out.clicks = clickHandlers;
out.yt = [
  "https://www.youtube.com/watch?v=" + YT, "https://youtube.com/watch?v=" + YT + "&t=5", "https://m.youtube.com/watch?feature=share&v=" + YT,
  "https://www.youtube.com/embed/" + YT, "https://www.youtube-nocookie.com/embed/" + YT, "https://youtu.be/" + YT + "?t=3",
  "https://www.youtube.com/shorts/" + YT, "https://www.youtube.com/live/" + YT,
].map(L.ytId);
out.ytBad = [
  "https://www.youtube.com/watch?v=short", "https://www.youtube.com/watch?v=" + YT + "X", "https://youtu.be/abc", "https://example.com/watch?v=" + YT,
  "https://evil.com/?u=youtube.com/watch?v=" + YT, "https://youtube.com.evil.com/watch?v=" + YT, "", null, undefined, 42, "javascript:alert(1)//youtube.com/watch?v=" + YT,
].map(L.ytId);
const one = (m) => M.list({ media: [m] })[0] || null;
out.kinds = {
  mp4: one({ url: "https://cdn.example.com/a.mp4?x=1" }), webm: one({ url: "https://cdn.example.com/a.webm" }), hls: one({ url: "https://cdn.example.com/live/a.m3u8" }),
  mime: one({ url: "https://cdn.example.com/stream/12345", mime: "video/mp4" }), page: one({ url: "https://x.com/user/status/1" }),
  ytAuto: one({ url: "https://youtu.be/" + YT }), ytId: one({ kind: "youtube", id: YT }), ytBadId: one({ kind: "youtube", id: "nope", url: "https://x.com/v/1" }),
  ytBadNoUrl: one({ kind: "youtube", id: "nope" }), link: one({ kind: "link", url: "https://t.me/chan/5" }), fileKind: one({ kind: "file", url: "https://a.example/v" }),
  noType: one({ url: "https://a.example/v.mp4", type: "image" }),
};
out.unsafe = ["javascript:alert(1)", "data:video/mp4;base64,AAAA", "ftp://a.example/v.mp4", "//a.example/v.mp4", "vbscript:x", " JAVASCRIPT:alert(1)", "file:///etc/passwd", "blob:https://a.example/1", ""]
  .map((u) => M.list({ media: [{ type: "video", kind: "file", url: u }, { type: "video", kind: "link", url: u }] }).length);
out.upper = M.list({ media: [{ url: "HTTPS://A.EXAMPLE/v.MP4" }] }).map((m) => m.kind);
out.dupes = M.list({ media: [{ url: "https://a.example/1.mp4" }, { url: "https://a.example/1.mp4" }, { kind: "youtube", id: YT }, { url: "https://youtu.be/" + YT }] }).length;
out.cap = M.list({ media: [1, 2, 3, 4, 5, 6].map((n) => ({ url: "https://a.example/" + n + ".mp4" })) }).length;
out.malformed = [null, undefined, 5, "x", [], {}, { media: "x" }, { media: {} }, { media: [null, 1, "a", [], {}, { type: "video" }, { url: 7 }, { url: {} , kind: 3 }] }].map((i) => M.list(i).length);
out.has = [M.has({ media: [{ url: "https://a.example/v.mp4" }] }), M.has({ media: [] }), M.has({}), M.has(null)];
out.empty = [M.html(null), M.html({}), M.html({ media: [] }), M.html({ media: [{ url: "javascript:1" }] })];
const t = '<img src=x onerror=alert(1)>"\'&';
out.esc = M.html({ media: [{ kind: "file", url: 'https://a.example/v.mp4?a="b"&c=<d>', title: t, source: t }, { kind: "link", url: "https://a.example/p?q='1'&x=<2>", title: t, source: t }] });
out.escYt = M.html({ media: [{ kind: "youtube", id: YT, title: t }] });
out.compact = [M.html({ media: [{ url: "https://a.example/v.mp4" }] }, { compact: true }), M.html({ media: [{ url: "https://a.example/v.mp4" }] })];
out.titleType = one({ url: "https://a.example/v.mp4", title: { x: 1 }, source: ["a"], mime: 5 });
out.hostOf = [L.host("https://www.example.com:8080/a?b"), L.host("https://user:pw" + String.fromCharCode(64) + "example.org/x"), L.host("nope")];
out.styleOnce = [(M.html({ media: [{ url: "https://a.example/v.mp4" }] }), styles.length)];
const src = JSON.stringify(out);
process.stdout.write(src);
"""

if node:
    r = subprocess.run([node, "-e", JS, SRC], capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, "node runs media.js under a stub DOM: " + r.stderr[-400:])
    o = json.loads(r.stdout)
    YT = "dQw4w9WgXcQ"

    check(o["api"] == ["function"] * 4, "GTMedia.html, list, has and logic.ytId exist")
    check(o["clicks"] == 1, "one page-wide click handler is wired")

    # YouTube URL forms
    check(o["yt"] == [YT] * 8, "YouTube: watch, extra params, mobile, embed, nocookie, youtu.be, shorts and live all give the id")
    check(all(x == "" for x in o["ytBad"]), "YouTube: short or long ids, other hosts, lookalike hosts, non-strings give no id: %s" % o["ytBad"])

    # kinds
    K = o["kinds"]
    check(K["mp4"]["kind"] == "file" and K["webm"]["kind"] == "file", "mp4 and webm urls are files")
    check(K["hls"]["kind"] == "file", "an m3u8 url is a file (HLS)")
    check(K["mime"]["kind"] == "file" and K["mime"]["mime"] == "video/mp4", "a video/* mime makes a file of an extensionless url")
    check(K["page"]["kind"] == "link" and K["page"]["source"] == "x.com", "a page url is a link, source = its host")
    check(K["ytAuto"]["kind"] == "youtube" and K["ytAuto"]["id"] == YT, "kind inferred as youtube from a youtu.be url")
    check(K["ytId"]["kind"] == "youtube" and K["ytId"]["url"] == "https://www.youtube.com/watch?v=" + YT, "an id alone builds the watch url")
    check(K["ytBadId"]["kind"] == "link", "a youtube entry with a bad id and a url degrades to a link")
    check(K["ytBadNoUrl"] is None, "a youtube entry with a bad id and no url is dropped")
    check(K["link"]["kind"] == "link", "kind link is kept")
    check(K["fileKind"]["kind"] == "file", "an explicit kind file is kept")
    check(K["noType"] is None, "a non-video type is dropped")

    # http/https only
    check(all(n == 0 for n in o["unsafe"]), "javascript:, data:, ftp:, //, vbscript:, file:, blob: and empty urls are all dropped: %s" % o["unsafe"])
    check(o["upper"] == ["file"], "an upper-case HTTPS url and .MP4 are accepted")

    # dupes, cap, malformed
    check(o["dupes"] == 2, "duplicates (same url, same youtube id by id or url) collapse: %s" % o["dupes"])
    check(o["cap"] == 4, "the list is capped at 4")
    check(all(n == 0 for n in o["malformed"]), "malformed input gives an empty list without throwing: %s" % o["malformed"])
    check(o["has"] == [True, False, False, False], "has() follows list()")
    check(o["empty"] == ["", "", "", ""], "html is the empty string when there is nothing usable")
    check(o["titleType"]["title"] == "" and o["titleType"]["mime"] == "" and o["titleType"]["source"] == "a.example", "non-string title, mime and source are ignored")
    check(o["hostOf"] == ["example.com", "example.org", ""], "host(): www and port and userinfo are stripped")

    # html output
    H = o["esc"]
    check("<img" not in H and "onerror=alert(1)>" not in H, "titles and sources are escaped in the html")
    check("&lt;img src=x onerror=alert(1)&gt;" in H and "&quot;" in H and "&#39;" in H, "escapes <, >, quote and apostrophe")
    check('data-gtm-url="https://a.example/v.mp4?a=&quot;b&quot;&amp;c=&lt;d&gt;"' in H, "a file url is escaped inside its attribute")
    check('href="https://a.example/p?q=&#39;1&#39;&amp;x=&lt;2&gt;"' in H, "a link url is escaped inside href")
    check('rel="noopener noreferrer"' in H and 'target="_blank"' in H, "links open in a new tab with noopener noreferrer")
    check(H.count("<button") == 1 and H.count("<a ") == 1 and H.startswith('<div class="gtm">'), "a file is a <button>, a link is an <a>, in one .gtm block")
    check("<iframe" not in H and "<video" not in H and "<img" not in H and ' src="' not in H, "nothing is loaded before a click: no iframe, video, img or src attribute in the html")
    Y = o["escYt"]
    check('data-gtm-kind="youtube"' in Y and 'data-gtm-id="%s"' % YT in Y and "<iframe" not in Y and "youtube-nocookie" not in Y, "a youtube item is a button with the id only (no frame until the click)")
    check("gtm-compact" in o["compact"][0] and "gtm-compact" not in o["compact"][1], "opts.compact adds the compact class")
    check("Play video" in o["compact"][1] and "aria-label=" in o["compact"][1] and 'type="button"' in o["compact"][1], "the button has text, an aria-label and type=button")
    check(o["styleOnce"] == [1], "the stylesheet is injected once")

print("%d checks, 0 failed" % ok)
