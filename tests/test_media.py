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
const M = window.GTMedia, L = M.logic, YT = "Zk3pL9vQw2A";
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
// 1.13.1: quiet fallbacks, Telegram video lookup, de-duplication
out.tgUrl = [L.tgPostUrl("durov", "123"), L.tgPostUrl("a b", "1&x=2"), L.xPostUrl("123")];
out.tgPriv = ["https://t.me/c/123456/789", "https://t.me/s/durov/5", "https://t.me/durov/77"].map(L.platform);
out.collapse = {
  dedupe: L.collapseLinks(["https://x.com/a/status/11111", "https://x.com/b/status/22222", "https://twitter.com/c/status/33333", "https://t.me/chan1/1", "https://t.me/chan2/2"]).map((r) => r.label),
  firstUrl: L.collapseLinks([{ url: "https://t.me/chan1/1" }, { url: "https://t.me/chan2/2" }])[0].url,
  hosts: L.collapseLinks(["https://v.redd.it/a", "https://www.v.redd.it/b", "https://www.facebook.com/x/1", "https://mobile.twitter.com/u/status/12345"]).map((r) => r.label),
  bad: L.collapseLinks(["javascript:1", "", null, 5, {}, { url: "ftp://a/b" }, "https://a.example/x"]).map((r) => r.host),
  notList: [L.collapseLinks(null), L.collapseLinks("x"), L.collapseLinks({})].map((r) => r.length),
};
out.interp = [
  L.interpret({ found: true, videos: [{ type: "video", kind: "file", url: "https://v.example/a.mp4", mime: "video/mp4" }] }),
  L.interpret({ found: true, videos: [] }), L.interpret({ found: false }), L.interpret({ retry: true, found: false, videos: [] }),
  L.interpret({ retry: true, videos: [{ kind: "file", url: "https://v.example/a.mp4" }] }), L.interpret(null), L.interpret("x"),
  L.interpret({ videos: [{ kind: "link", url: "https://t.me/a/1" }, { kind: "file", url: "javascript:1" }] }),
].map((r) => [r.v && r.v.url, r.cache]);
out.fresh = [L.fresh({ v: { url: "u" } }, 5), L.fresh({ v: null, t: 1000 }, 1000 + 599000), L.fresh({ v: null, t: 1000 }, 1000 + 600000), L.fresh({ v: null }, 5), L.fresh({ v: null, t: 9000 }, 5), L.fresh(null, 5), L.fresh({}, 5)];
const G = (list) => M.html({ media: list });
out.quiet = {
  onlyPlain: G([{ kind: "link", url: "https://v.redd.it/a" }, { kind: "link", url: "https://www.facebook.com/x/videos/1" }, { kind: "link", url: "https://v.redd.it/b" }]),
  mixed: G([{ kind: "link", url: "https://x.com/u/status/1234567890" }, { kind: "link", url: "https://t.me/durov/5" }, { kind: "link", url: "https://v.redd.it/z" }]),
  cands: G([1, 2, 3].map((n) => ({ kind: "link", url: "https://x.com/u/status/12345678" + n })).concat([{ kind: "link", url: "https://t.me/durov/5" }])),
  tg: G([{ kind: "link", url: "https://t.me/durov/5" }]),
  file: G([{ kind: "file", url: "https://a.example/v.mp4" }]),
  reddit: G([{ kind: "link", url: "https://www.reddit.com/r/test/comments/abcde/t/" }]),
};
out.itemApi = [typeof M.itemClass, typeof M.textClass, typeof M.isPost, typeof L.isPost, typeof L.fmt, typeof M.setHideText];
var V = [{ kind: "file", url: "https://a.example/v.mp4" }], TG = "https://t.me/a/1";
out.post = [M.isPost({ url: TG, lang: "ru", media: V }), M.isPost({ url: TG, lang: "ru" }), M.itemClass({ url: "https://x.com/u/status/1", lang: "ar", media: [{ url: "https://a.example/v.mp4" }] }), M.textClass({ url: "https://example.org/", lang: "ru", media: [{ url: "https://a.example/v.mp4" }] })];
out.lang = {
  ruUntranslated: [M.isPost({ url: TG, lang: "ru", media: V }), M.textClass({ url: TG, lang: "ru", media: V }), M.itemClass({ url: TG, lang: "ru", media: V })],
  ruTranslated: [M.isPost({ url: TG, lang: "ru", translated: true, media: V }), M.textClass({ url: TG, lang: "ru", translated: { from: "ru", by: "m" }, media: V }), M.itemClass({ url: TG, lang: "ru", translated: true, media: V })],
  en: [M.isPost({ url: TG, lang: "en", media: V }), M.textClass({ url: TG, lang: "en", media: V })],
  noLang: [M.isPost({ url: TG, media: V }), M.textClass({ url: TG, media: V }), M.itemClass({ url: "https://x.com/u/status/1", media: V })],
  ukTranslated: [M.isPost({ url: TG, lang: "uk", translated: true, media: V }), M.foreignText({ lang: "uk", translated: true })],
  enGB: [M.isPost({ url: TG, lang: "en-GB", media: V }), M.foreignText({ lang: "en-GB" }), M.foreignText({ lang: "EN" })],
  foreign: [M.foreignText({ lang: "ru" }), M.foreignText({ lang: "uk" }), M.foreignText({}), M.foreignText(null)],
  label: [M.translatedLabel({ translated: { from: "ru" } }), M.translatedLabel({ translated: true, lang: "uk" }), M.translatedLabel({ lang: "ru" }), M.translatedLabel({ translated: true }), M.translatedLabel({ translated: { from: "<img>" } }), M.translatedLabel(null)]
};
// 1.13.2: video.twimg.com plays only through the same-origin relay
const TW = "https://video.twimg.com/ext_tw_video/1/pu/vid/avc1/640x360/a.mp4?tag=12", XP = "1234567890123456789", RL = "api/xv?id=" + XP + "&i=0";
const cf = (m) => L.clean(Object.assign({ type: "video", kind: "file" }, m));
out.relay = {
  keep: cf({ url: TW, relay: RL }).relay, dropAbs: cf({ url: TW, relay: "https://evil.example/api/xv?id=1" }).relay, dropOther: cf({ url: TW, relay: "api/other?x=1" }).relay,
  dropNum: cf({ url: TW, relay: 5 }).relay, dropQuote: cf({ url: TW, relay: 'api/xv?id=1"onerror=' }).relay, dropSlash: cf({ url: TW, relay: "//evil.example/api/xv?" }).relay,
  linkNo: L.clean({ kind: "link", url: "https://x.com/u/status/12345", relay: RL }).relay,
};
out.src = [
  L.videoSrc({ url: TW, relay: RL }), L.videoSrc({ url: TW }), L.videoSrc({ url: "https://cdn.example/a.mp4" }), L.videoSrc({ url: "https://cdn.example/a.mp4", relay: RL }),
  L.videoSrc({ url: "https://video.twimg.com.evil.example/a.mp4" }), L.videoSrc({ url: "https://VIDEO.TWIMG.COM/a.mp4" }), L.videoSrc({ url: "https://pbs.twimg.com/a.mp4" }),
  L.videoSrc({ url: TW, relay: "https://x.example/api/xv?a=1" }), L.videoSrc(null), L.videoSrc({}),
];
out.relayFor = [L.relayFor(XP, 0), L.relayFor(XP, 2), L.relayFor("abc", 0), L.relayFor(XP, -1), L.relayFor("", 0)];
const itw = (d, id) => L.interpret(d, id);
out.twInterp = [
  itw({ found: true, videos: [{ type: "video", kind: "file", url: TW, mime: "video/mp4" }] }, XP),
  itw({ found: true, videos: [{ kind: "link", url: "https://x.com/u/status/12345" }, { type: "video", kind: "file", url: TW }] }, XP),
  itw({ found: true, videos: [{ type: "video", kind: "file", url: TW, relay: "api/xv?id=" + XP + "&i=3" }] }, XP),
  itw({ found: true, videos: [{ type: "video", kind: "file", url: TW }] }),
  itw({ found: true, videos: [{ type: "video", kind: "file", url: TW, relay: "https://evil.example/x" }] }, "abc"),
].map((r) => [r.v && r.v.relay, r.v && r.v.url, r.cache]);
const PRE = { url: "https://example.org/geo/1", media: [{ type: "video", kind: "file", url: TW, relay: RL, poster: "https://pbs.twimg.com/p.jpg" }] };
const hp = M.html(PRE);
const NOREL = M.html({ url: "https://x.com/u/status/" + XP, media: [{ type: "video", kind: "file", url: TW }] });
const NOPOST = M.html({ url: "https://example.org/geo/1", media: [{ type: "video", kind: "file", url: TW }] });
out.pre = { withRelay: hp, noRelayPost: NOREL, noRelayNoPost: NOPOST, kinds: M.list({ url: "https://x.com/u/status/" + XP, media: [{ type: "video", kind: "file", url: TW }, { kind: "link", url: "https://x.com/u/status/" + XP }] }).map((m) => m.kind + ":" + m.url) };
const src = JSON.stringify(out);
process.stdout.write(src);
"""

if node:
    r = subprocess.run([node, "-e", JS, SRC], capture_output=True, text=True, timeout=60)
    check(r.returncode == 0, "node runs media.js under a stub DOM: " + r.stderr[-400:])
    o = json.loads(r.stdout)
    YT = "Zk3pL9vQw2A"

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
    check(all("gtm-ph" not in x and "data-gtm-plat" not in x and "Watch on: " in x and x.count("<a ") == 1 and 'class="gtm-links"' in x for x in F["other"]), "v.redd.it, Facebook, Instagram, Bluesky and a lookalike host stay a plain 'Watch on:' link line with no placeholder")
    check(">v.redd.it</a>" in F["other"][0] and ">x.com.evil.com</a>" in F["other"][4], "the plain link names its host")
    check(' onerror="' not in F["evilPoster"] and "&quot; onerror=&quot;alert(1)" in F["evilPoster"], "a hostile poster url is escaped inside its attribute")
    check("<script>" not in F["evilId"] and 'data-gtm-id="1234567890123456789"' in F["evilId"], "an id is digits only; text after it never reaches an attribute")

    # 1.13.1
    check(o["tgUrl"] == ["api/tgpost?c=durov&id=123", "api/tgpost?c=a%20b&id=1%26x%3D2", "api/xpost?id=123"], "tgpost and xpost lookup urls are relative and encoded: %s" % o["tgUrl"])
    check(o["tgPriv"][0] is None and o["tgPriv"][1] is None and o["tgPriv"][2] == {"p": "tg", "ch": "durov", "id": "77"}, "a public t.me/<channel>/<id> post is Telegram; t.me/c/ (private) and t.me/s/ are not: %s" % o["tgPriv"])
    C = o["collapse"]
    check(C["dedupe"] == ["X", "Telegram"], "collapseLinks: 3 X posts and 2 Telegram posts become X, Telegram (one per site, x.com = twitter.com): %s" % C["dedupe"])
    check(C["firstUrl"] == "https://t.me/chan1/1", "collapseLinks keeps the first url of a site")
    check(C["hosts"] == ["v.redd.it", "facebook.com", "X"], "collapseLinks de-duplicates other hosts without www, and mobile.twitter.com is X: %s" % C["hosts"])
    check(C["bad"] == ["a.example"] and C["notList"] == [0, 0, 0], "collapseLinks drops unsafe and non-string entries and tolerates non-lists: %s" % C)
    check(o["interp"] == [["https://v.example/a.mp4", "keep"], [None, "miss"], [None, "miss"], [None, "none"], [None, "none"], [None, "miss"], [None, "miss"], [None, "miss"]], "an answer is read as found (kept), no video (miss, 10 minutes) or retry (never cached; a video in a retry answer is ignored): %s" % o["interp"])
    check(o["fresh"] == [True, True, False, False, False, False, False], "cache freshness: found always; a miss for under 10 minutes; old/untimed/future/empty entries are stale: %s" % o["fresh"])
    Q = o["quiet"]
    check(Q["onlyPlain"].count("<a ") == 2 and Q["onlyPlain"].count("gtm-links") == 1 and "Watch on: " in Q["onlyPlain"] and " \u00b7 " in Q["onlyPlain"] and "could not be played" not in Q["onlyPlain"], "an item of unknown-platform links is one line, de-duplicated by host (3 links, 2 hosts)")
    check(Q["mixed"].count('class="gtm-links"') == 1 and Q["mixed"].count("data-gtm-plat") == 2 and Q["mixed"].count("gtm-cand") == 2, "X and Telegram entries are small candidate placeholders; a plain link joins the item's single link line")
    check(Q["cands"].count("gtm-cand") == 4 and "gtm-links" not in Q["cands"] and "could not be played" not in Q["cands"], "four candidates print no error and no link line before they are resolved")
    check('gtm-cand' in Q["tg"] and 'data-gtm-plat="tg"' in Q["tg"] and "<iframe" not in Q["tg"], "a Telegram post is a candidate placeholder and loads no iframe from html()")
    check("gtm-cand" not in Q["file"] and "gtm-cand" not in Q["reddit"], "file and Reddit placeholders are not candidates (Reddit, TikTok and file embeds are unchanged)")
    check("could not be played" not in "".join(Q.values()), "html() never contains the error message")
    check(o["itemApi"] == ["function"] * 6, "itemClass, textClass, isPost, logic.isPost, logic.fmt and setHideText still exist")
    check(o["post"] == [True, False, " gtm-vid-item", ""], "isPost, itemClass and textClass still work (foreign untranslated Telegram/X post with video): %s" % o["post"])
    La = o["lang"]
    check(La["ruUntranslated"] == [True, " gtm-text", " gtm-vid-item"], "lang ru, not translated, with video: hidden (post, text class, item class): %s" % La["ruUntranslated"])
    check(La["ruTranslated"] == [False, "", ""], "lang ru, translated: words always show: %s" % La["ruTranslated"])
    check(La["en"] == [False, ""], "lang en shows")
    check(La["noLang"] == [False, "", ""], "no lang (map pins carry the curator's English title) shows")
    check(La["ukTranslated"] == [False, False], "lang uk, translated shows")
    check(La["enGB"] == [False, False, False], "lang en-GB (and EN) shows")
    check(La["foreign"] == [True, True, False, False], "foreignText: ru and uk true; no lang and null false: %s" % La["foreign"])
    check(La["label"][0] == "Translated from Russian" and La["label"][1] == "Translated from Ukrainian" and La["label"][2] == "" and La["label"][3] == "Translated to English" and La["label"][4] == "Translated to English" and La["label"][5] == "", "translatedLabel: language name from translated.from or lang; empty when not translated; bad codes never reach the page: %s" % La["label"])

    # 1.13.2
    R = o["relay"]
    check(R["keep"] == "api/xv?id=1234567890123456789&i=0", "clean keeps a relay that starts with api/xv?")
    check(all(not R.get(k) for k in ("dropAbs", "dropOther", "dropNum", "dropQuote", "dropSlash", "linkNo")), "clean drops absolute, other-path, non-string, quoted and protocol-relative relays, and relays on link entries: %s" % R)
    TWU = "https://video.twimg.com/ext_tw_video/1/pu/vid/avc1/640x360/a.mp4?tag=12"
    RLU = "api/xv?id=1234567890123456789&i=0"
    check(o["src"] == [RLU, "", "https://cdn.example/a.mp4", RLU, "https://video.twimg.com.evil.example/a.mp4", "", "https://pbs.twimg.com/a.mp4", "", "", ""], "videoSrc: relay first; a video.twimg.com url alone gives no src (any case); other hosts and lookalikes are used as is; bad relay ignored: %s" % o["src"])
    check(o["relayFor"] == [RLU, "api/xv?id=1234567890123456789&i=2", "", "", ""], "relayFor builds api/xv?id=<post>&i=<index> only for a digit id and sane index")
    check(o["twInterp"] == [[RLU, TWU, "keep"], ["api/xv?id=1234567890123456789&i=1", TWU, "keep"], ["api/xv?id=1234567890123456789&i=3", TWU, "keep"], [None, None, "miss"], [None, None, "miss"]], "an X answer's twimg video gets the relay (given, or built from the post id and its index in the list); without either it is not usable: %s" % o["twInterp"])
    P2 = o["pre"]
    check('data-gtm-relay="%s"' % RLU.replace("&", "&amp;") in P2["withRelay"] and "<video" not in P2["withRelay"] and ' src="' not in P2["withRelay"], "a pre-resolved twimg file with a relay is a file placeholder carrying the relay, and html() puts no src anywhere")
    check('data-gtm-plat="x"' in P2["noRelayPost"] and 'data-gtm-kind="file"' not in P2["noRelayPost"] and "data-gtm-url" not in P2["noRelayPost"], "a twimg file with no relay on an item whose url is an X post resolves via that post (candidate placeholder, no file)")
    check("data-gtm-plat" not in P2["noRelayNoPost"] and "data-gtm-url" not in P2["noRelayNoPost"] and "gtm-links" in P2["noRelayNoPost"], "a twimg file with no relay and no post url becomes a plain link, never a file placeholder")
    check(P2["kinds"] == ["link:https://x.com/u/status/1234567890123456789"], "the converted twimg entry and the item's own X link collapse into one: %s" % P2["kinds"])

print("%d checks, 0 failed" % ok)
