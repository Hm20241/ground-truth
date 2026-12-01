"""Offline tests for 1.13.1 /api/tgpost: the video file of a public Telegram post (gt/media_enrich.py tg_*, server.tgpost).
Never touches the network: sockets are blocked, every fetch is a fake.
Fixtures (tests/fixtures/media/):
  tg_embed_video.html        REAL: t.me/<channel>/<id>?embed=1&mode=tme read 2026-12-01, trimmed to the post markup
                             (one video, thumb, Russian text that must never leak)
  tg_embed_round / _multi / _novideo / _unsupported.html   SYNTHETIC, same markup classes as the real page
Run: python3 -I tests/test_tgpost.py
"""
import json
import os
import shutil
import socket
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
FX = os.path.join(HERE, "fixtures", "media")
TMP = tempfile.mkdtemp(prefix="gt-tg-")
os.environ["GT_DATA"] = TMP
sys.path.insert(0, PROJ)


def no_network(*a, **k):
    raise AssertionError("network call in an offline test")


socket.socket.connect = no_network
socket.create_connection = no_network
from gt import media_enrich as me  # noqa: E402
import server  # noqa: E402

ok = 0


def check(cond, what):
    global ok
    if not cond:
        print("FAIL", what)
        sys.exit(1)
    ok += 1
    print("ok  ", what)


def rd(n):
    with open(os.path.join(FX, n), encoding="utf-8") as fh:
        return fh.read()


def clear():
    shutil.rmtree(me.CACHE, ignore_errors=True)
    me._TG_HITS.clear()


REAL, ROUND, MULTI, NOVID, UNSUP = (rd("tg_embed_%s.html" % n) for n in ("video", "round", "multi", "novideo", "unsupported"))
check("@" not in "".join([REAL, ROUND, MULTI, NOVID, UNSUP]), "fixtures hold no address-like strings")

# ---------------- parsing ----------------
r = me.tg_video_record(REAL)
v = r["videos"]
check(r["found"] is True and len(v) == 1, "real page: one video found")
check(v[0]["type"] == "video" and v[0]["kind"] == "file" and v[0]["mime"] == "video/mp4" and v[0]["source"] == "Telegram", "entry shape")
check(v[0]["url"].startswith("https://cdn4.telesco.pe/file/") and ".mp4?token=" in v[0]["url"], "real page: the tokened mp4 URL")
check(v[0]["poster"] and v[0]["poster"].startswith("https://cdn4.telesco.pe/file/") and len(v[0]["poster"]) <= 500, "real page: poster from the thumb background-image")
check("Наступление" not in json.dumps(r, ensure_ascii=False) and "youtu.be" not in json.dumps(r) and "text" not in r, "no post text and no text links leak into the record")
r = me.tg_video_record(ROUND)
check(len(r["videos"]) == 1 and r["videos"][0]["url"] == "https://cdn4.telesco.pe/file/round1.mp4?token=abc&x=1"
      and r["videos"][0]["poster"] == "https://cdn4.telesco.pe/file/round_thumb.jpg", "round video: <video> src (entities decoded) and its roundvideo_thumb poster")
check("SECRET" not in json.dumps(r), "round video: no text")
r = me.tg_video_record(MULTI)
check(len(r["videos"]) == 4 and [x["poster"][-10:] for x in r["videos"]] == ["thumb1.jpg", "thumb2.jpg", "thumb3.jpg", "thumb4.jpg"], "several videos: capped at 4, posters by order")
r = me.tg_video_record(NOVID)
check(r == {"videos": [], "found": False}, "photo/text post: no video, found false (a .mp4 link in the text is ignored)")
check(me.tg_video_record(UNSUP) == {"videos": [], "found": False}, "'view in Telegram' video without a src: no playable file")
for junk in (None, "", "<video src=", "<video src=\"javascript:alert(1)\"></video>", "<video src=\"//cdn/x.mp4\"></video>", b"\xff", 5):
    check(me.tg_video_record(junk) == {"videos": [], "found": False}, "junk input gives empty: %r" % (junk,))
long_poster = 'https://x.example/' + "a" * 600
r = me.tg_video_record('<i class="tgme_widget_message_video_thumb" style="background-image:url(\'%s\')"></i><video src="https://c.example/a.mp4"></video>' % long_poster)
check(r["videos"][0]["poster"] is None, "poster over 500 characters is dropped")
r = me.tg_video_record('<i class="tgme_widget_message_video_thumb" style="background-image:url(&#39;https://c.example/p.jpg&#39;)"></i><video src="http://c.example/a.mp4"></video>')
check(r["videos"][0]["poster"] == "https://c.example/p.jpg" and r["videos"][0]["url"] == "http://c.example/a.mp4", "entity-encoded poster; http allowed")
r = me.tg_video_record('<i class="tgme_widget_message_video_thumb" style="background-image:url(\'https://c.example/1.jpg\')"></i><video src="https://c.example/a.mp4"></video><video src="https://c.example/b.mp4"></video>')
check([x["poster"] for x in r["videos"]] == [None, None], "posters not matched by order when counts differ with several videos")

# ---------------- validation ----------------
for c, i in (("c", "123"), ("abc", "1"), ("a" * 33, "1"), ("bad-name", "1"), ("goodname", "x"), ("goodname", ""), ("goodname", "12345678901"), ("", ""), ("good name", "1"), ("goodname", "1/../2")):
    try:
        me.tg_lookup(c, i, fetch=lambda *a: REAL)
        check(False, "rejected %r %r" % (c, i))
    except ValueError:
        check(True, "rejected %r %r" % (c, i))
check(me.tg_valid("nexta_live", "127471") and me.tg_valid("abcd", "1") and me.tg_valid("A" * 32, "1234567890"), "valid names and ids pass")

# ---------------- caching ----------------
clear()
calls = []


def fx(page):
    def f(c, i, t):
        calls.append((c, i, t))
        if isinstance(page, Exception):
            raise page
        return page
    return f


T0 = 1_800_000_000
a = me.tg_lookup("nexta_live", "127471", fetch=fx(REAL), now=T0)
check(a["found"] and a["fetched_at"] == T0 and calls == [("nexta_live", "127471", 10)], "first lookup fetches (timeout 10 s) and answers")
check(os.path.exists(os.path.join(me.CACHE, "tg", "nexta_live_127471.json")), "answer cached under tg/<channel>_<id>.json")
check(me.tg_lookup("nexta_live", "127471", fetch=fx(REAL), now=T0 + 86399)["videos"] == a["videos"] and len(calls) == 1, "found answer served from disk within 24 h")
me.tg_lookup("nexta_live", "127471", fetch=fx(REAL), now=T0 + 86401)
check(len(calls) == 2, "found answer refetched after 24 h")
calls.clear()
e = me.tg_lookup("novideochan", "9", fetch=fx(NOVID), now=T0)
check(e["found"] is False and e["videos"] == [] and "retry" not in e, "no-video answer is found false")
me.tg_lookup("novideochan", "9", fetch=fx(REAL), now=T0 + 3599)
check(len(calls) == 1, "not-found answer cached for 1 h")
r = me.tg_lookup("novideochan", "9", fetch=fx(REAL), now=T0 + 3601)
check(len(calls) == 2 and r["found"], "not-found answer refetched after 1 h")
calls.clear()
try:
    me.tg_lookup("deadchan", "1", fetch=fx(OSError("boom")), now=T0)
    check(False, "a failed first fetch raises")
except OSError:
    check(True, "a failed first fetch raises")
try:
    me.tg_lookup("deadchan", "1", fetch=fx(REAL), now=T0 + 599)
    check(False, "failure remembered")
except RuntimeError:
    check(len(calls) == 1, "failed fetch remembered 10 min (no second fetch)")
check(me.tg_lookup("deadchan", "1", fetch=fx(REAL), now=T0 + 601)["found"] and len(calls) == 2, "after 10 min the post is fetched again")
calls.clear()
me.tg_lookup("stalechan", "2", fetch=fx(REAL), now=T0)
r = me.tg_lookup("stalechan", "2", fetch=fx(OSError("down")), now=T0 + 90000)
check(r["found"] and r["fetched_at"] == T0, "a failed refetch serves the older answer")
check(not any("text" in json.load(open(os.path.join(me.CACHE, "tg", f))) for f in os.listdir(os.path.join(me.CACHE, "tg"))), "no cache file holds post text")

# ---------------- rate limit ----------------
clear()
calls.clear()
for n in range(20):
    me.tg_lookup("ratechan", str(n + 1), fetch=fx(NOVID), now=T0)
r = me.tg_lookup("ratechan", "21", fetch=fx(NOVID), now=T0 + 30)
check(len(calls) == 20 and r["found"] is False and r["retry"] is True and r["videos"] == [], "21st uncached fetch within a minute: found false, retry true, no fetch")
check(not os.path.exists(os.path.join(me.CACHE, "tg", "ratechan_21.json")), "the rate-limited answer is not cached")
me.tg_lookup("ratechan", "5", fetch=fx(NOVID), now=T0 + 30)
check(len(calls) == 20, "cached answers do not count against the limit")
r = me.tg_lookup("ratechan", "21", fetch=fx(NOVID), now=T0 + 61)
check(len(calls) == 21 and "retry" not in r, "after a minute fetches resume")

# ---------------- route ----------------
clear()
server.media_enrich = me
me.tg_lookup = (lambda orig: lambda c, i, **k: orig(c, i, fetch=lambda *a: REAL, **k))(me.tg_lookup)


class H(server.Handler):
    def __init__(self, path):
        self.path = path
        self.headers = {}
        self.out = None

    def _json(self, obj, code=200, cache="no-store", etag=None):
        self.out = (obj, code, cache)


def get(p):
    h = H(p)
    h.do_GET()
    return h.out


obj, code, cache = get("/api/tgpost?c=nexta_live&id=127471")
check(code == 200 and obj["found"] and obj["videos"][0]["kind"] == "file" and set(obj) == {"videos", "found", "fetched_at"}, "route serves videos, found, fetched_at only")
check("Наступление" not in json.dumps(obj, ensure_ascii=False), "route answer carries no post text")
for p in ("/api/tgpost?c=c&id=1", "/api/tgpost?c=nexta_live&id=abc", "/api/tgpost", "/api/tgpost?c=ab&id=1", "/api/tgpost?c=nexta_live&id=1;2"):
    check(get(p)[1] == 400, "400 for " + p)

# ---------------- apply_cached / candidates ----------------
clear()
os.makedirs(os.path.join(me.CACHE, "tg"), exist_ok=True)
rec = me.tg_video_record(REAL)
rec["fetched_at"] = T0
json.dump(rec, open(os.path.join(me.CACHE, "tg", "nexta_live_127471.json"), "w"))
feat = {"properties": {"url": "https://t.me/nexta_live/127471", "links": ["https://t.me/nexta_live/127471", "https://t.me/other_chan/5"],
                       "media": [{"type": "video", "kind": "link", "url": "https://t.me/nexta_live/127471", "source": "Telegram"},
                                 {"type": "video", "kind": "link", "url": "https://t.me/other_chan/5", "source": "Telegram"}]}}
plain = {"properties": {"links": ["https://t.me/c/123/4"], "media": [{"type": "video", "kind": "link", "url": "https://t.me/nexta_live/9", "source": "Telegram"}]}}
check(me.apply_cached([feat, plain]) == 2, "apply_cached counts both features")
m = feat["properties"]["media"]
check([x["kind"] for x in m] == ["file", "link"] and m[0]["poster"] == rec["videos"][0]["poster"] and m[1]["url"] == "https://t.me/other_chan/5",
      "cached Telegram video upgrades its link to a file with poster; other links stay")
check(plain["properties"]["media"][0]["kind"] == "link", "uncached / private t.me links are left alone")
check(me.tg_ids({"links": ["https://t.me/c/123/4", "https://t.me/s/abcd/7", "https://t.me/abcd/7?single"]}) == [("abcd", "7")], "tg_ids skips private links, dedupes, accepts t.me/s/")
check(me.candidates([feat]) == [], "no Telegram background cycle: candidates only lists X posts")
print("%d checks passed" % ok)
shutil.rmtree(TMP, ignore_errors=True)
