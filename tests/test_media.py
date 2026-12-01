"""Offline tests for web/media.js (1.12.0 video embeds): the pure helpers and the html string, run under node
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
const styles = [], listeners = []; let clickHandlers = 0;
global.window = {};
global.document = {
  getElementById: () => null,
  createElement: () => ({ set textContent(v) { styles.push(v); } }),
  head: { appendChild: () => {} },
  addEventListener: (t, f, c) => { if (t === "click") clickHandlers++; listeners.push(t); },
  querySelectorAll: () => [],
  readyState: "complete",
  documentElement: null,
};
require(process.argv[1]);
const M = window.GTMedia, L = M.logic, YT = "dQw4w9WgXcQ";
const out = {};
out.api = [typeof M.html, typeof M.list, typeof M.has, typeof L.ytId, typeof L.platform, typeof L.ytThumb];
out.clicks = clickHandlers;
out.listeners = listeners;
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

const X = "1234567890123456789";
out.plat = {
  x: ["https://x.com/user/status/" + X, "https://twitter.com/user_1/status/" + X + "?s=20", "https://www.x.com/u/status/" + X, "https://mobile.twitter.com/u/status/" + X, "https://x.com/i/web/status/" + X].map(L.platform),
  tg: ["https://t.me/durov/123", "https://www.t.me/some_chan/45?single", "http://t.me/news_channel/9"].map(L.platform),
  rd: ["https://www.reddit.com/r/worldnews/comments/1abc2de/some_title/", "https://old.reddit.com/r/test/comments/abcde"].map(L.platform),
  tt: ["https://www.tiktok.com/@some.user/video/7234567890123456789", "https://tiktok.com/@u/video/12345678"].map(L.platform),
  bad: [
    "https://x.com.evil.com/user/status/" + X, "https://evil.com/?u=x.com/user/status/" + X, "https://notx.com/user/status/" + X, "https://x.com/user/status/abc", "https://x.com/user/status/" + X + "abc",
    "https://x.com/user/status/12", "https://x.com/user", "https://xx.com/u/status/" + X, "https://evil.com/twitter.com/u/status/" + X,
    "https://t.me.evil.com/a/1", "https://evil.com/?u=t.me/abcd/1", "https://t.me/c/123456/789", "https://t.me/durov", "https://t.me/durov/abc", "https://t.me/durov/12x", "https://at.me/durov/12",
    "https://reddit.com.evil.com/r/a/comments/abc12", "https://evil.com/?u=reddit.com/r/test/comments/abcde", "https://v.redd.it/abcdef", "https://www.reddit.com/r/test/", "https://www.reddit.com/user/x/comments/abcde",
    "https://tiktok.com.evil.com/@u/video/12345678", "https://evil.com/?u=tiktok.com/@u/video/12345678", "https://www.tiktok.com/@u/video/abc", "https://www.tiktok.com/@u/video/12345678x", "https://vm.tiktok.com/abc/",
    "https://www.facebook.com/x/videos/123", "https://www.instagram.com/reel/abc/", "https://bsky.app/profile/a/post/b", "javascript:1//x.com/u/status/" + X, "", null, undefined, 5,
  ].map(L.platform),
};
out.thumb = [L.ytThumb(YT), L.ytThumb("short"), L.ytThumb("")];
out.poster = [
  one({ url: "https://a.example/v.mp4", poster: "https://a.example/p.jpg" }), one({ url: "https://a.example/v.mp4", poster: "http://a.example/p.jpg" }), one({ url: "https://a.example/v.mp4", poster: "javascript:alert(1)" }),
  one({ url: "https://a.example/v.mp4", poster: "data:image/png;base64,AA" }), one({ url: "https://a.example/v.mp4", poster: 5 }), one({ url: "https://a.example/v.mp4" }),
  one({ kind: "youtube", id: YT, poster: "https://a.example/p.jpg" }), one({ kind: "link", url: "https://a.example/p", poster: "https://a.example/p.jpg" }),
].map((m) => (m.poster === undefined ? null : m.poster));
const H = (m, o) => M.html({ media: [m] }, o);
out.ph = {
  file: H({ url: "https://a.example/v.mp4", poster: "https://a.example/p.jpg", title: "T", mime: "video/mp4" }),
  noposter: H({ url: "https://a.example/v.mp4" }),
  yt: H({ kind: "youtube", id: YT }),
  x: H({ kind: "link", url: "https://x.com/user/status/" + X }),
  tg: H({ kind: "link", url: "https://t.me/durov/123" }),
  rd: H({ kind: "link", url: "https://www.reddit.com/r/worldnews/comments/1abc2de/t/" }),
  tt: H({ kind: "link", url: "https://www.tiktok.com/@u/video/7234567890123456789" }),
  other: [H({ kind: "link", url: "https://v.redd.it/abc" }), H({ kind: "link", url: "https://www.facebook.com/x/videos/1" }), H({ kind: "link", url: "https://www.instagram.com/reel/a/" }), H({ kind: "link", url: "https://bsky.app/profile/a/post/b" }), H({ kind: "link", url: "https://x.com.evil.com/u/status/" + X })],
  compact: H({ url: "https://a.example/v.mp4" }, { compact: true }),
  evilPoster: H({ url: "https://a.example/v.mp4", poster: 'https://a.example/p.jpg" onerror="alert(1)' }),
  evilId: H({ kind: "link", url: "https://x.com/u/status/" + X + '"><script>' }),
};
const src = JSON.stringify(out);
process.stdout.write(src);
"""

if node:
    r = subprocess.run([node, "-e", JS, SRC], capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, "node runs media.js under a stub DOM: " + r.stderr[-400:])
    o = json.loads(r.stdout)
    YT = "dQw4w9WgXcQ"

    check(o["api"] == ["function"] * 6, "GTMedia.html, list, has and logic.ytId, platform, ytThumb exist")
    check(o["clicks"] == 1, "one page-wide click handler is wired")
    check(set(["play", "playing", "pause", "ended", "error"]) <= set(o["listeners"]), "play, playing, pause, ended and error are tracked page-wide (for .gtm-live and one-at-a-time)")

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
    check(H.count("<button") == 0 and H.count("<a ") == 2 and H.startswith('<div class="gtm">'), "html has no button: a file becomes a placeholder with a Watch link, a plain link is just the link")
    check("<iframe" not in H and "<video" not in H and "<img" not in H and ' src="' not in H, "nothing is loaded by html(): no iframe, video, img or src attribute")
    Y = o["escYt"]
    check('data-gtm-kind="youtube"' in Y and 'data-gtm-id="%s"' % YT in Y and "<iframe" not in Y and "youtube-nocookie" not in Y and "ytimg" not in Y and "<button" not in Y, "a youtube item is a placeholder with the id only (facade and frame come at mount time)")
    check("gtm-compact" in o["compact"][0] and "gtm-compact" not in o["compact"][1], "opts.compact adds the compact class")
    check("Video</span>" in o["compact"][1] and "Watch on a.example" in o["compact"][1], "the placeholder has the text label 'Video' and the 'Watch on <host>' link as its no-script fallback")
    check(o["styleOnce"] == [1], "the stylesheet is injected once")

    # 1.12.0: platforms, poster, thumbnail, placeholders
    P = o["plat"]
    check([p["p"] + ":" + p["id"] for p in P["x"]] == ["x:1234567890123456789"] * 5, "X/Twitter status urls (x.com, twitter.com, www, mobile, i/web) give the digit id: %s" % P["x"])
    check([(p["ch"], p["id"]) for p in P["tg"]] == [("durov", "123"), ("some_chan", "45"), ("news_channel", "9")], "Telegram posts give channel and id: %s" % P["tg"])
    check([(p["ch"], p["id"]) for p in P["rd"]] == [("worldnews", "1abc2de"), ("test", "abcde")], "Reddit post urls give sub and id: %s" % P["rd"])
    check([p["id"] for p in P["tt"]] == ["7234567890123456789", "12345678"] and all(p["p"] == "tiktok" for p in P["tt"]), "TikTok video urls give the digit id")
    check(all(p is None for p in P["bad"]), "lookalike hosts, query-string tricks, t.me/c, non-digit ids, other platforms and non-strings do not match: %s" % [u for u in P["bad"] if u])
    check(o["thumb"] == ["https://i.ytimg.com/vi/%s/hqdefault.jpg" % YT, "", ""], "the YouTube thumbnail url is i.ytimg.com/vi/<id>/hqdefault.jpg, and only for a real id")
    check(o["poster"] == ["https://a.example/p.jpg", "http://a.example/p.jpg", None, None, None, None, None, None], "a file keeps an http(s) poster only; javascript:, data:, non-strings and non-file kinds drop it: %s" % o["poster"])
    F = o["ph"]
    check('class="gtm-ph"' in F["file"] and 'data-gtm-kind="file"' in F["file"] and 'data-gtm-url="https://a.example/v.mp4"' in F["file"] and 'data-gtm-poster="https://a.example/p.jpg"' in F["file"] and 'data-gtm-mime="video/mp4"' in F["file"] and 'data-gtm-title="T"' in F["file"], "a file placeholder carries url, poster, mime and title as data attributes")
    check("data-gtm-poster" not in F["noposter"], "no poster attribute when the entry has none")
    check('data-gtm-plat="x"' in F["x"] and 'data-gtm-id="1234567890123456789"' in F["x"] and 'data-gtm-kind="link"' in F["x"], "an X post is a placeholder with platform and digit id")
    check('data-gtm-plat="tg"' in F["tg"] and 'data-gtm-ch="durov"' in F["tg"] and 'data-gtm-id="123"' in F["tg"], "a Telegram post is a placeholder with channel and id")
    check('data-gtm-plat="reddit"' in F["rd"] and 'data-gtm-ch="worldnews"' in F["rd"] and 'data-gtm-id="1abc2de"' in F["rd"], "a Reddit post is a placeholder with sub and id")
    check('data-gtm-plat="tiktok"' in F["tt"] and 'data-gtm-id="7234567890123456789"' in F["tt"], "a TikTok video is a placeholder with the id")
    for k in ("file", "noposter", "x", "tg", "rd", "tt"):
        check("Watch on " in F[k] and 'target="_blank"' in F[k] and 'rel="noopener noreferrer"' in F[k] and "gtm-ph-label" in F[k] and "<iframe" not in F[k] and "<video" not in F[k], "placeholder %s has its label and Watch link and loads nothing" % k)
    check(all("gtm-ph" not in x and "data-gtm-plat" not in x and "Watch on " in x and x.count("<a ") == 1 for x in F["other"]), "v.redd.it, Facebook, Instagram, Bluesky and a lookalike host stay a plain 'Watch on' link with no placeholder")
    check("Watch on v.redd.it" in F["other"][0] and "Watch on x.com.evil.com" in F["other"][4], "the plain link names its host")
    check(' onerror="' not in F["evilPoster"] and "&quot; onerror=&quot;alert(1)" in F["evilPoster"], "a hostile poster url is escaped inside its attribute")
    check("<script>" not in F["evilId"] and 'data-gtm-id="1234567890123456789"' in F["evilId"], "an id is digits only; text after it never reaches an attribute")

print("%d checks, 0 failed" % ok)
