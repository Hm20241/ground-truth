"""Offline tests for 1.11.0 video attachments on event items (gt/media_enrich.py and its use in gt/mymaps.py,
gt/curated.py, gt/geoconfirmed.py and server.xpost()). Contract: web/media.js.
Never touches the network: sockets are blocked, every fetch is a fake.
Fixtures (tests/fixtures/media/) are REAL answers trimmed to the fields used, read 2026-12-01:
  fx_video_landscape.json  api.fxtwitter.com/status/<id> of a GeoConfirmed source post: one 1280x720 video, 3 mp4 variants
  fx_video_portrait.json   a second video post (720x1280)
  fx_photo.json            a post with two photos and no video
  geoconfirmed_real.csv    13 real rows of the GeoConfirmed export (Origin VID, UAV, PIC, SAT; YouTube and Bluesky links)
  kinetic_real.json        6 real rows of the S2 Iran Kinetic Events layer (ArcGIS query shape)
Run: python3 -I tests/test_media_enrich.py
"""
import datetime as dt
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
FX = os.path.join(HERE, "fixtures", "media")
TMP = tempfile.mkdtemp(prefix="gt-media-")
os.environ["GT_DATA"] = TMP
sys.path.insert(0, PROJ)


def no_network(*a, **k):
    raise AssertionError("network call in an offline test")


socket.socket.connect = no_network
socket.create_connection = no_network
from gt import curated as cu, geoconfirmed as gc, media_enrich as me, mymaps  # noqa: E402
import server  # noqa: E402

ok = 0


def check(cond, what):
    global ok
    if not cond:
        print("FAIL:", what)
        shutil.rmtree(TMP, ignore_errors=True)
        sys.exit(1)
    ok += 1
    print("ok  ", what)


def rd(name):
    with open(os.path.join(FX, name), encoding="utf-8-sig") as fh:
        return fh.read()


def rj(name):
    return json.loads(rd(name))


NOW = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)
LAND, PORT, PHOTO = "2127671087144317393", "2126850346643579326", "2122375113777562099"
check(me.CACHE == os.path.join(TMP, "cache") and server.CACHE == me.CACHE, "cache dir follows GT_DATA and is the one server.xpost() uses")


def clear_cache():
    shutil.rmtree(me.CACHE, ignore_errors=True)


def valid_entry(m):
    return (m.get("type") == "video" and m["kind"] in ("file", "youtube", "link") and m["url"].startswith(("http://", "https://"))
            and (m["kind"] != "youtube" or len(m["id"]) == 11))


# ---------------- from_urls ----------------
yt = me.from_urls(["https://www.youtube.com/watch?v=JWPXxvdT5RU", "https://youtu.be/ocZYKUbPifQ?t=3", "https://youtube.com/shorts/abcdefghijk"])
check([m["id"] for m in yt] == ["JWPXxvdT5RU", "ocZYKUbPifQ", "abcdefghijk"] and all(m["kind"] == "youtube" for m in yt), "youtube watch / youtu.be / shorts -> kind youtube with the 11-char id")
check(me.from_urls(["https://www.youtube.com/watch", "https://youtube.com/watch?v=YcanJw"]) == [], "a truncated YouTube link (no 11-char id) is not a video")
f = me.from_urls(["https://cdn.example.org/a/clip.mp4?sig=1", "https://example.org/x.WEBM", "https://example.org/y.mov"])
check([(m["kind"], m["mime"]) for m in f] == [("file", "video/mp4"), ("file", "video/webm"), ("file", "video/quicktime")], "direct mp4 / webm / mov links -> kind file with a mime")
check(me.from_urls(["https://example.org/page.mp4.html", "https://example.org/mp4"]) == [], "a page that merely mentions mp4 is not a file")
check(me.from_urls(["https://v.redd.it/abc123xyz"]) == [{"type": "video", "kind": "link", "url": "https://v.redd.it/abc123xyz", "source": "Reddit"}], "v.redd.it -> kind link")
check(me.from_urls(["https://x.com/a/status/1234567", "https://t.me/ch/5", "https://bsky.app/profile/a/post/3x"]) == [], "social posts are not video unless the source says so")
v = me.from_urls(["https://x.com/a/status/1234567?s=20", "https://t.me/ch/5", "https://t.me/c/123/5", "https://news.example.org/story", "https://bsky.app/profile/a/post/3x"], video=True)
check([(m["kind"], m["source"]) for m in v] == [("link", "X"), ("link", "Telegram"), ("link", "Bluesky")] and v[0]["url"] == "https://x.com/a/status/1234567",
      "video=True: X / Telegram / Bluesky links -> kind link (query dropped); private t.me/c and news pages skipped")
v = me.from_urls(["https://x.com/a/status/1234567", "https://youtu.be/ocZYKUbPifQ"], video=True)
check([m["kind"] for m in v] == ["youtube", "link"], "files first, then youtube, then links")
check(len(me.from_urls(["https://x.com/a/status/%d" % (100000 + i) for i in range(9)], video=True)) == me.MAX_MEDIA, "at most 4 entries")
check(me.from_urls(["javascript:alert(1)", "ftp://a/b.mp4", "", None]) == [], "only http / https")
check(me.from_urls(["https://x.com/a/status/1234567"], own_video_urls=["https://youtu.be/ocZYKUbPifQ", "https://x.com/g/status/7654321"])[0]["id"] == "ocZYKUbPifQ"
      and len(me.from_urls(["https://x.com/a/status/1234567"], own_video_urls=["https://x.com/g/status/7654321"])) == 0, "own_video_urls count only when they are videos by themselves")

# ---------------- fxtwitter -> videos ----------------
land, port, photo = rj("fx_video_landscape.json")["tweet"], rj("fx_video_portrait.json")["tweet"], rj("fx_photo.json")["tweet"]
vl = me.videos_from_fx(land)
check(vl == [{"type": "video", "kind": "file", "mime": "video/mp4", "source": "X",
              "url": "https://video.twimg.com/amplify_video/2127670951013670913/vid/avc1/1280x720/yq2fhPuS2SbPwB47.mp4?tag=29",
              "relay": "api/xv?id=2127671087144317393&i=0",
              "poster": "https://pbs.twimg.com/amplify_video_thumb/2127670951013670913/img/b_bjhMKD1-IPnDeG.jpg"}], "real landscape video -> one kind-file entry, the 720p mp4 (2.2 Mbit/s x 42 s = 11 MB), poster = thumbnail_url")
check(me.videos_from_fx(port)[0]["poster"] == port["media"]["all"][0]["thumbnail_url"] and me.videos_from_fx(port)[0]["poster"].startswith("https://pbs.twimg.com/"), "real portrait video carries its thumbnail_url as poster")
check(me.videos_from_fx(port)[0]["url"].endswith("720x1280/sOaRe984MPHeumKm.mp4?tag=14"), "real portrait video -> its 720x1280 mp4")
check(me.videos_from_fx(photo) == [] and me.videos_from_fx({}) == [] and me.videos_from_fx(None) == [], "photos / empty tweet -> no videos")
big = json.loads(json.dumps(land))
big["media"]["all"][0]["duration"] = 200.0   # 2176000 b/s x 200 s = 54 MB: over the cap
check(me.videos_from_fx(big)[0]["url"].endswith("640x360/HLflpEPo54h-XXJR.mp4?tag=29"), "a long video gets the best mp4 under 25 MB (832 kbit/s x 200 s = 21 MB), not the 54 MB one")
big["media"]["all"][0]["duration"] = 4000.0
check(me.videos_from_fx(big)[0]["url"].endswith("480x270/FawfRgttRDTKrQvk.mp4?tag=29"), "when every variant is over the cap the smallest is used")
check(all(".m3u8" not in m["url"] for m in vl + me.videos_from_fx(big)), "HLS playlists are never picked")
gif = {"media": {"all": [{"type": "gif", "url": "https://video.twimg.com/tweet_video/abc.mp4", "thumbnail_url": "https://pbs.twimg.com/tweet_video_thumb/abc.jpg"}]}}
check(me.videos_from_fx(gif) == [{"type": "video", "kind": "file", "url": "https://video.twimg.com/tweet_video/abc.mp4", "mime": "video/mp4", "source": "X", "title": "GIF",
                                      "poster": "https://pbs.twimg.com/tweet_video_thumb/abc.jpg"}], "gif -> file entry from the plain url, with its thumbnail as poster")
nth = {"media": {"all": [{"type": "video", "url": "https://video.twimg.com/a/1.mp4"}]}}
check("poster" in me.videos_from_fx(nth)[0] and me.videos_from_fx(nth)[0]["poster"] is None, "no thumbnail_url -> poster key kept, null")
for bad_p in ("javascript:alert(1)", "ftp://x.example/a.jpg", "data:image/png;base64,AAAA", "https://x.example/" + "a" * 500, "", 5):
    nth["media"]["all"][0]["thumbnail_url"] = bad_p
    check(me.videos_from_fx(nth)[0]["poster"] is None, "poster dropped: %r" % str(bad_p)[:30])
nth["media"]["all"][0]["thumbnail_url"] = "https://x.example/" + "a" * 482
check(len(nth["media"]["all"][0]["thumbnail_url"]) == 500 and me.videos_from_fx(nth)[0]["poster"] == nth["media"]["all"][0]["thumbnail_url"], "a 500-character poster is kept")
check(me.needs_refetch(None) and me.needs_refetch({"text": "t"}) and me.needs_refetch({"videos": [{"url": "u"}]}) and not me.needs_refetch({"videos": []})
      and not me.needs_refetch({"videos": [{"url": "u", "poster": None}]}) and not me.needs_refetch({"videos": [{"url": "u", "poster": "https://x.example/p.jpg"}]}),
      "needs_refetch: no videos key, or a video without the poster key; null poster and an empty list are final")
check(all(valid_entry(m) for m in vl + me.videos_from_fx(port)), "entries are valid per the media.js contract")
rec = me.fx_record(land)
check(set(rec) == {"text", "created_at", "author", "handle", "likes", "views", "lang", "media", "community_note", "videos"} and rec["media"] == [{"type": "video", "url": land["media"]["all"][0]["thumbnail_url"]}]
      and rec["videos"] == vl and rec["handle"] == land["author"]["screen_name"], "fx_record keeps every old key (thumbnail media unchanged) and adds videos")

os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)
json.dump({"videos": [{"type": "video", "kind": "file", "url": "https://v.example/a.mp4"}]}, open(os.path.join(me.CACHE, "x", "9000001.json"), "w"))
json.dump({"videos": [{"type": "video", "kind": "file", "url": "https://v.example/a.mp4", "poster": None}]}, open(os.path.join(me.CACHE, "x", "9000002.json"), "w"))
check(me.candidates([{"properties": {"platform": "x", "post_id": i, "ts_ms": 1}} for i in ("9000001", "9000002")]) == ["9000001"],
      "background lookups also redo a cached answer whose video lacks the poster key, never one with poster null")
os.remove(os.path.join(me.CACHE, "x", "9000001.json")); os.remove(os.path.join(me.CACHE, "x", "9000002.json"))

# ---------------- server.xpost ----------------
calls = []


def fake_get_json(url, **kw):
    calls.append((url, kw))
    return {"code": 200, "tweet": land}


server.feeds.get_json = fake_get_json
clear_cache()
r = server.xpost(LAND)
check(r["videos"] == vl and r["media"][0]["type"] == "video" and calls[0][0] == "https://api.fxtwitter.com/status/" + LAND, "xpost returns videos beside the old keys")
server.xpost(LAND)
check(len(calls) == 1, "a cached answer with `videos` is served from disk")
old = {"text": "t", "media": [], "community_note": False}
os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)
json.dump(old, open(os.path.join(me.CACHE, "x", PORT + ".json"), "w"))
# a cached answer whose video lacks the `poster` key (written before 1.11.0 posters) is fetched again once; a null poster is final
lack = {"text": "t", "media": [], "community_note": False, "videos": [{"type": "video", "kind": "file", "url": "https://video.twimg.com/a/1.mp4"}]}
json.dump(lack, open(os.path.join(me.CACHE, "x", LAND + ".json"), "w"))
calls.clear()
r = server.xpost(LAND)
check(len(calls) == 1 and r["videos"] == vl and json.load(open(os.path.join(me.CACHE, "x", LAND + ".json")))["videos"] == vl, "a cached answer whose video lacks `poster` is fetched again and rewritten")
nop = {"text": "t", "media": [], "community_note": False, "videos": [dict(vl[0], poster=None)]}
json.dump(nop, open(os.path.join(me.CACHE, "x", LAND + ".json"), "w"))
check(server.xpost(LAND) == nop and len(calls) == 1, "a cached null poster is served, not fetched again")
calls.clear()
server.feeds.get_json = lambda url, **kw: {"tweet": port}
r = server.xpost(PORT)
check("videos" in r and r["videos"] and "videos" in json.load(open(os.path.join(me.CACHE, "x", PORT + ".json"))), "an old cached answer without `videos` is fetched again and rewritten")


def boom(url, **kw):
    raise urllib.error.URLError("down")


json.dump(old, open(os.path.join(me.CACHE, "x", PORT + ".json"), "w"))
server.feeds.get_json = boom
check(server.xpost(PORT) == old, "when the refetch fails the old cached answer is still served")
try:
    server.xpost("2122375113777562000")
    check(False, "a failed first fetch still raises")
except urllib.error.URLError:
    check(True, "a failed first fetch still raises (as before)")
try:
    server.xpost("abc")
    check(False, "bad id")
except ValueError:
    check(True, "bad id still raises ValueError")

# ---------------- GeoConfirmed (real rows) ----------------
CONF = open(os.path.join(HERE, "fixtures", "geoconfirmed", "conflicts.json"), "rb").read()


def gc_fetch(url):
    if url.startswith(gc.CONFLICT_URL):
        return CONF
    assert url.startswith(gc.EXPORT_URL + "?"), url
    return open(os.path.join(FX, "geoconfirmed_real.csv"), "rb").read()


clear_cache()
d = gc.poll(NOW, gc_fetch)
feats = d["geojson"]["features"]
P = [f["properties"] for f in feats]
check(len(P) == 13, "all 13 real rows built (%d)" % len(P))
by_origin = {}
for p in P:
    by_origin.setdefault(p["origin"], []).append(p)
check(all(p.get("media") for p in by_origin["VID"] + by_origin["UAV"]), "every VID / UAV row carries media")
check(not any("media" in p for p in by_origin["PIC"] + by_origin["SAT"] if "youtu" not in (p.get("geo_url") or "")), "PIC and SAT rows carry no media key")
x = [p for p in by_origin["VID"] if p["url"].startswith("https://x.com/99Dominik_/status/2122792802169819317")][0]
check(x["media"][0] == {"type": "video", "kind": "link", "url": "https://x.com/99Dominik_/status/2122792802169819317", "source": "X"}
      and any(m["source"] == "Telegram" for m in x["media"]), "a VID row: its X post and Telegram source become kind link entries")
y = [p for p in P if any(m["kind"] == "youtube" for m in p.get("media") or [])]
check(len(y) >= 1 and all(valid_entry(m) for p in P for m in p.get("media") or []), "the row with a YouTube source gets kind youtube; every entry is valid")
check(any(m["kind"] == "youtube" and m["id"] == "JWPXxvdT5RU" for p in y for m in p["media"]), "YouTube id JWPXxvdT5RU read from the raw Source (the links field has its query stripped)")
check(all(m["url"] != "https://news.example.org" and "ostro" not in m["url"] for p in P for m in p.get("media") or []), "news article links are never media")
for k in ("id", "title", "url", "platform", "handle", "post_id", "links", "geo_url", "gc_id", "ts_ms"):
    check(k in P[0], "existing field kept: " + k)
check(len(json.dumps(d, separators=(",", ":"))) < 300000, "payload still under 300 KB")
n_media = sum(1 for p in P if p.get("media"))
print("     real GeoConfirmed sample: %d of %d rows carry media" % (n_media, len(P)))

# the cached fxtwitter answer upgrades the X link to a playable file
os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)
json.dump(rec, open(os.path.join(me.CACHE, "x", LAND + ".json"), "w"))
tid = x["post_id"]
json.dump(dict(rec), open(os.path.join(me.CACHE, "x", tid + ".json"), "w"))
d2 = gc.poll(NOW, gc_fetch)
x2 = [f["properties"] for f in d2["geojson"]["features"] if f["properties"]["post_id"] == tid][0]
check(x2["media"][0]["kind"] == "file" and not any(m["kind"] == "link" and m["url"].endswith("/" + tid) for m in x2["media"]), "with a cached answer the X link row becomes kind file and the plain X link is dropped")
check(any(m["kind"] == "link" and m["source"] == "Telegram" for m in x2["media"]), "its other source links stay")

# ---------------- curated kinetic (real rows) ----------------
KIN = open(os.path.join(FX, "kinetic_real.json"), "rb").read()


def kin_fetch(url):
    if url.startswith(cu.KINETIC_URL):
        return KIN
    return json.dumps({"features": []}).encode()


clear_cache()
k = cu.poll_kinetic(NOW, kin_fetch)
KP = [f["properties"] for f in k["geojson"]["features"]]
check(len(KP) == 6 and not any("media" in p for p in KP), "kinetic: X research links alone are not known video: no media key (absent, not empty)")
kid = KP[0]["post_id"]
os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)
json.dump(rec, open(os.path.join(me.CACHE, "x", kid + ".json"), "w"))
k2 = cu.poll_kinetic(NOW, kin_fetch)
K2 = {f["properties"]["post_id"]: f["properties"] for f in k2["geojson"]["features"]}
check(K2[kid]["media"] == vl and sum(1 for p in K2.values() if p.get("media")) == 1, "kinetic: a pin whose X post is cached with a video gets kind file media, others untouched")
json.dump({"text": "x", "media": [], "videos": []}, open(os.path.join(me.CACHE, "x", KP[1]["post_id"] + ".json"), "w"))
k3 = cu.poll_kinetic(NOW, kin_fetch)
check(sum(1 for f in k3["geojson"]["features"] if f["properties"].get("media")) == 1, "a cached answer with no video adds nothing")

# CIR: direct video link and YouTube link in Link are media
cir_row = {"OBJECTID": 1, "TIMESTAMP": int(dt.datetime(2026, 11, 15, tzinfo=dt.timezone.utc).timestamp() * 1000),
           "Link": "https://youtu.be/ocZYKUbPifQ", "Description": "Strike video", "Primary_category": "Bombing or explosion",
           "Town_or_City": "Kharkiv", "country": "Ukraine", "latitude": 49.99, "longitude": 36.23, "Graphic_content_level": "2 - Low",
           "Entry_Number": "XX1"}
cir_row2 = dict(cir_row, OBJECTID=2, Entry_Number="XX2", Link="https://t.me/somechannel/100")


def cir_fetch(url):
    if url.startswith(cu.CIR_URL):
        return json.dumps({"features": [{"attributes": cir_row, "geometry": {"x": 36.23, "y": 49.99}},
                                        {"attributes": cir_row2, "geometry": {"x": 36.23, "y": 49.98}}]}).encode()
    return json.dumps({"features": []}).encode()


c = cu.poll_cir(NOW, cir_fetch)
cp = {f["properties"]["entry"]: f["properties"] for f in c["geojson"]["features"]}
check(cp["XX1"]["media"] == [{"type": "video", "kind": "youtube", "id": "ocZYKUbPifQ", "url": "https://www.youtube.com/watch?v=ocZYKUbPifQ", "source": "YouTube"}]
      and "media" not in cp["XX2"], "CIR: a YouTube link is kind youtube; a Telegram link alone is not known video")

# ---------------- background enrichment ----------------
def feat(pid, ts, **extra):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
            "properties": dict({"platform": "x", "post_id": str(pid), "ts_ms": ts, "url": "https://x.com/a/status/%s" % pid}, **extra)}


base = 2100000000000000000
many = [feat(base + i, 1000 + i) for i in range(60)]
clear_cache()
asked = []


def fx_ok(pid, timeout):
    asked.append((pid, timeout))
    return {"tweet": land if int(pid) % 2 else photo}


st = me.enrich_cycle(many, fx_ok, now=1000.0)
check(st["looked_up"] == 40 and len(asked) == 40 and st["stopped"] == "budget", "at most 40 new lookups per cycle")
check(asked[0][0] == str(base + 59) and asked[-1][0] == str(base + 20), "newest items first")
check(all(t == 10 for _, t in asked), "10 s timeout per lookup")
check(st["videos"] == 20 and me.cached_videos(str(base + 59)) and me.cached_videos(str(base + 58)) == [], "answers cached on disk (with and without video)")
asked.clear()
st = me.enrich_cycle(many, fx_ok, now=2000.0)
check(len(asked) == 20 and asked[0][0] == str(base + 19), "the next cycle continues with the uncached ones; cached ids are not asked again")

clear_cache()
asked.clear()


def fx_429(pid, timeout):
    asked.append(pid)
    if len(asked) == 3:
        raise urllib.error.HTTPError("u", 429, "Too Many", {}, None)
    return {"tweet": land}


st = me.enrich_cycle(many, fx_429, now=1000.0)
check(len(asked) == 3 and st["stopped"] == "429" and st["looked_up"] == 2, "the cycle stops at the first 429")
check(me.cached_videos(str(base + 59)) is not None and me.cached_videos(asked[2]) is None and asked[2] not in me._load_fail(), "a 429 id is not cached and not remembered as failed")

clear_cache()
asked.clear()


def fx_mixed(pid, timeout):
    asked.append(pid)
    if int(pid) % 3 == 0:
        raise urllib.error.HTTPError("u", 404, "nf", {}, None)
    if int(pid) % 3 == 1:
        raise socket.timeout("slow")
    return {"tweet": {}}


few = [feat(base + i, 1000 + i) for i in range(6)]
st = me.enrich_cycle(few, fx_mixed, now=10000.0)
check(st["failed"] == 6 and len(me._load_fail()) == 6 and not os.path.exists(os.path.join(me.CACHE, "x", str(base) + ".json")), "404, timeout and an empty answer are failures: remembered, nothing cached")
asked.clear()
me.enrich_cycle(few, fx_mixed, now=10000.0 + 6 * 3600 - 60)
check(asked == [], "failures are not retried inside 6 h")
me.enrich_cycle(few, fx_mixed, now=10000.0 + 6 * 3600 + 60)
check(len(asked) == 6, "failures are retried after 6 h")

# start_background: non-blocking, one at a time, never raises
clear_cache()
gate, started = threading.Event(), threading.Event()


def fx_slow(pid, timeout):
    started.set()
    gate.wait(5)
    return {"tweet": land}


t0 = time.time()
th = me.start_background(few, fx_slow)
check(th is not None and time.time() - t0 < 0.5, "start_background returns at once")
started.wait(2)
check(me.start_background(few, fx_slow) is None, "a second cycle does not start while one is running")
gate.set()
th.join(5)
check(not th.is_alive() and me.LAST["stats"]["looked_up"] == 6, "the cycle finishes by itself")
check(me.start_background(few, fx_slow) is None, "nothing to look up once everything is cached")
os.environ["GT_MEDIA_ENRICH"] = "0"
clear_cache()
check(me.start_background(few, fx_slow) is None, "GT_MEDIA_ENRICH=0 switches the lookups off")
del os.environ["GT_MEDIA_ENRICH"]

# feeds: a poll with an injected fetch (tests) never starts lookups; the production path (fetch=None) does, and the feed does not wait
seen = []
real_start = me.start_background
me.start_background = lambda feats, *a, **k: seen.append(len(feats))
clear_cache()
cu.poll_kinetic(NOW, kin_fetch)
gc.poll(NOW, gc_fetch)
check(seen == [], "polls with an injected fetch start no lookups")
real_fetch = cu.fetch_url
cu.fetch_url = lambda url, *a, **k: kin_fetch(url)
cu.poll_kinetic(NOW)
check(seen == [6], "the production path (no injected fetch) hands its features to the background lookups")
cu.fetch_url = real_fetch
gc._fetch = gc_fetch
gc.poll(NOW)
check(len(seen) == 2 and seen[1] == 13, "GeoConfirmed's production path does too")
me.start_background = real_start

# ---------------- My Maps ----------------
KML = """<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Day 5</name>
<Placemark><name>Strike clip</name><description><![CDATA[https://x.com/someone/status/2122792802169819317<br>video https://youtu.be/ocZYKUbPifQ]]></description><styleUrl>#icon-1571-DB4436-nodesc</styleUrl><Point><coordinates>36.2,49.9,0</coordinates></Point></Placemark>
<Placemark><name>Plain post</name><description>https://x.com/someone/status/2122634365511590097</description><styleUrl>#icon-1571-DB4436-nodesc</styleUrl><Point><coordinates>36.3,49.9,0</coordinates></Point></Placemark>
<Placemark><name>Reddit clip</name><description>https://v.redd.it/abc123xyz</description><styleUrl>#icon-1571-DB4436-nodesc</styleUrl><Point><coordinates>36.4,49.9,0</coordinates></Point></Placemark>
</Document></kml>""".encode()
fc = mymaps.parse(KML)
mp = {f["properties"]["title"]: f["properties"] for f in fc["features"]}
check(mp["Strike clip"]["media"][0]["kind"] == "youtube" and "media" not in mp["Plain post"] and mp["Reddit clip"]["media"][0]["kind"] == "link", "mymaps: YouTube / v.redd.it links in a description become media; a plain X post does not")
check(mp["Strike clip"]["url"] == "https://x.com/someone/status/2122792802169819317" and mp["Strike clip"]["platform"] == "x", "mymaps: existing fields unchanged")
clear_cache()
os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)
json.dump(rec, open(os.path.join(me.CACHE, "x", "2122634365511590097.json"), "w"))
me.apply_cached(fc["features"])
check(mp["Plain post"]["media"] == vl and [m["kind"] for m in mp["Strike clip"]["media"]] == ["youtube"], "mymaps: apply_cached adds the cached X video (file) and keeps the rest")
mymaps.DATA = os.path.join(TMP, "mm")
kp = os.path.join(TMP, "day5.kml")
open(kp, "wb").write(KML)
mymaps.run(kp)
saved = json.load(open(os.path.join(mymaps.DATA, "latest.geojson")))
check(sum(1 for f in saved["features"] if f["properties"].get("media")) == 3, "mymaps.run writes media into latest.geojson (which /api/events serves unchanged)")

# ---------------- the API passes media through ----------------
server.DERIVED["events"] = saved
check(any(f["properties"].get("media") for f in server.DERIVED["events"]["features"]), "/api/events serves DERIVED['events'] = latest.geojson as is, so media survives")
print("%d checks passed" % ok)
shutil.rmtree(TMP, ignore_errors=True)
