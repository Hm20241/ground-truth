"""Offline tests for 1.13.2 /api/xv: same-origin relay of an X video (video.twimg.com refuses requests that carry a
Referer, and a <video> element cannot omit it). Covers gt/media_enrich.py (relay_ok, `relay` field, xv_open) and
server._xv. Only loopback sockets are allowed: the relay runs on a real local ThreadingHTTPServer and the 'upstream' is
either a local http.server thread or a fake response object; nothing reaches the internet.
Run: python3 -I tests/test_xv.py
"""
import http.client
import http.server
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
TMP = tempfile.mkdtemp(prefix="gt-xv-")
os.environ["GT_DATA"] = TMP
sys.path.insert(0, PROJ)
_connect = socket.socket.connect


def local_only(self, addr, *a, **k):
    if isinstance(addr, tuple) and addr and addr[0] in ("127.0.0.1", "localhost", "::1"):
        return _connect(self, addr, *a, **k)
    raise AssertionError("non-loopback network call in an offline test: %r" % (addr,))


socket.socket.connect = local_only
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


# ---------------- host allow-list ----------------
AT = chr(64)
good = ["https://video.twimg.com/amplify_video/1/vid/a.mp4?tag=29", "https://video.twimg.com/tweet_video/abc.mp4", "https://VIDEO.TWIMG.COM/x.mp4", "https://video.twimg.com:443/x.mp4"]
bad = ["http://video.twimg.com/a.mp4", "https://evil.com/a.mp4", "https://video.twimg.com.evil.com/a.mp4", "https://evil.com/video.twimg.com/a.mp4",
       "https://video.twimg.com" + AT + "evil.com/a.mp4", "https://evil.com" + AT + "video.twimg.com/a.mp4", "https://user:pw" + AT + "video.twimg.com/a.mp4",
       "https://video.twimg.com:8443/a.mp4", "https://video.twimg.com\\.evil.com/a.mp4", "https://video.twimg.com .evil.com/a.mp4",
       "https://xvideo.twimg.com/a.mp4", "https://pbs.twimg.com/a.jpg", "//video.twimg.com/a.mp4", "file:///etc/passwd", "ftp://video.twimg.com/a", "", None, 5,
       "https://video.twimg.com/a.mp4\r\nX: y"]
check(all(me.relay_ok(u) for u in good), "relay_ok accepts https://video.twimg.com (any case, port 443)")
for u in bad:
    check(not me.relay_ok(u), "relay_ok rejects %r" % (u,))
try:
    me.xv_open("https://evil.com/a.mp4")
    check(False, "xv_open refuses other hosts")
except ValueError:
    check(True, "xv_open refuses other hosts")

# ---------------- relay field ----------------
def tw(url, i="2127671087144317393"):
    return {"id": i, "media": {"all": [{"type": "video", "url": url, "thumbnail_url": "https://pbs.twimg.com/t.jpg"}]}}


v = me.videos_from_fx(tw("https://video.twimg.com/a/1.mp4"))
check(v[0]["relay"] == "api/xv?id=2127671087144317393&i=0" and v[0]["url"] == "https://video.twimg.com/a/1.mp4", "twimg video gets relay, url unchanged")
check("relay" not in me.videos_from_fx(tw("https://cdn.example.com/a.mp4"))[0], "no relay for another host")
check("relay" not in me.videos_from_fx(tw("https://video.twimg.com.evil.com/a.mp4"))[0], "no relay for a look-alike host")
check("relay" not in me.videos_from_fx({"media": {"all": [{"type": "video", "url": "https://video.twimg.com/a/1.mp4"}]}})[0], "no relay without a post id")
two = {"id": "2127671087144317393", "media": {"all": [{"type": "video", "url": "https://cdn.example.com/a.mp4"}, {"type": "gif", "url": "https://video.twimg.com/b.mp4"}]}}
check([e.get("relay") for e in me.videos_from_fx(two)] == [None, "api/xv?id=2127671087144317393&i=1"], "relay index is the position in videos")
check(me.fx_record(tw("https://video.twimg.com/a/1.mp4"), "99999")["videos"][0]["relay"] == "api/xv?id=99999&i=0", "fx_record takes an explicit post id")
old = {"videos": [{"type": "video", "kind": "file", "url": "https://video.twimg.com/a.mp4", "poster": None}]}
check(me.needs_refetch(old) and not me.needs_refetch({"videos": [dict(old["videos"][0], relay="api/xv?id=12345&i=0")]})
      and not me.needs_refetch({"videos": [{"url": "https://cdn.example.com/a.mp4", "poster": None}]}), "needs_refetch: twimg video without relay is refetched, others are not")

# ---------------- xv_open sends no Referer / Origin / cookies ----------------
seen = {}


class FakeOpener:
    def open(self, req, timeout=None):
        seen["req"], seen["timeout"] = req, timeout
        return "resp"


real_bo = urllib.request.build_opener
urllib.request.build_opener = lambda *h: FakeOpener()
me.xv_open("https://video.twimg.com/a.mp4", "bytes=10-19", 15)
hd = {k.lower(): v for k, v in seen["req"].header_items()}
check(set(hd) == {"user-agent", "accept", "accept-encoding", "range"} and hd["range"] == "bytes=10-19" and hd["user-agent"].startswith("GroundTruth/") and seen["timeout"] == 15,
      "xv_open headers: honest UA and Range only (no Referer, Origin, Cookie)")
me.xv_open("https://video.twimg.com/a.mp4", "bytes=0-1,5-9; evil", 15)
check("range" not in {k.lower() for k, _ in seen["req"].header_items()}, "a malformed or multi-range Range is dropped")
urllib.request.build_opener = real_bo
check(me._NoRedirect().redirect_request(None, None, 302, "x", {}, "https://evil.com/") is None, "redirects are never followed")

# ---------------- the route, on a real local server ----------------
DATA = bytes(range(256)) * 1000    # 256 000 bytes
UP = {"headers": []}


class Upstream(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        UP["headers"].append({k.lower(): v for k, v in self.headers.items()})
        rng = self.headers.get("Range")
        if rng:
            a, b = rng[6:].split("-")
            a, b = int(a), int(b) if b else len(DATA) - 1
            part = DATA[a:b + 1]
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (a, a + len(part) - 1, len(DATA)))
        else:
            part = DATA
            self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(part)))
        self.end_headers()
        self.wfile.write(part)


up = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
threading.Thread(target=up.serve_forever, daemon=True).start()
UPORT = up.server_address[1]
real_open = me.xv_open
mode = {"fake": None}
opened = []


def fake_open(url, rng=None, timeout=15):
    assert me.relay_ok(url), url
    opened.append((url, rng))
    if mode["fake"]:
        return mode["fake"](url, rng)
    h = {"User-Agent": me.UA}
    if rng:
        h["Range"] = rng
    return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/v.mp4" % UPORT, headers=h), timeout=5)


me.xv_open = fake_open
server.Handler.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
SPORT = srv.server_address[1]


def req(method, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", SPORT, timeout=10)
    c.request(method, path, headers=headers or {})
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, body


PID = "2127671087144317393"
os.makedirs(os.path.join(me.CACHE, "x"), exist_ok=True)


def put(pid, videos):
    json.dump({"text": "t", "videos": videos}, open(os.path.join(me.CACHE, "x", pid + ".json"), "w"))


def ve(url, relay=True, i=0, pid=PID):
    e = {"type": "video", "kind": "file", "url": url, "mime": "video/mp4", "source": "X", "poster": None}
    if relay:
        e["relay"] = "api/xv?id=%s&i=%d" % (pid, i)
    return e


put(PID, [ve("https://video.twimg.com/a/1.mp4"), ve("https://evil.com/b.mp4", i=1)])
s, h, b = req("GET", "/api/xv?id=%s&i=0" % PID, {"Referer": "http://dash.example/", "Origin": "http://dash.example", "Cookie": "a=b"})
check(s == 200 and b == DATA and h["content-type"] == "video/mp4" and h["content-length"] == str(len(DATA)), "200: whole file relayed")
check(h["accept-ranges"] == "bytes" and h["cache-control"] == "private, max-age=3600", "Accept-Ranges and Cache-Control headers")
check(opened[-1] == ("https://video.twimg.com/a/1.mp4", None), "the URL fetched is the cached one, not from the request")
check(not any(k in UP["headers"][-1] for k in ("referer", "origin", "cookie")) and UP["headers"][-1]["user-agent"].startswith("GroundTruth/"),
      "upstream received no Referer / Origin / Cookie, honest User-Agent")
s, h, b = req("GET", "/api/xv?id=%s&i=0" % PID, {"Range": "bytes=1000-1999"})
check(s == 206 and b == DATA[1000:2000] and h["content-range"] == "bytes 1000-1999/%d" % len(DATA) and h["content-length"] == "1000", "206: Range forwarded, Content-Range and length passed through")
check(opened[-1][1] == "bytes=1000-1999" and UP["headers"][-1]["range"] == "bytes=1000-1999", "Range header reached upstream")
s, h, b = req("GET", "/api/xv?id=%s&i=0" % PID, {"Range": "bytes=250000-"})
check(s == 206 and b == DATA[250000:] and h["content-range"].startswith("bytes 250000-255999/"), "open-ended range")
s, h, b = req("HEAD", "/api/xv?id=%s&i=0" % PID)
check(s == 200 and b == b"" and h["content-length"] == str(len(DATA)) and h["content-type"] == "video/mp4" and h["accept-ranges"] == "bytes", "HEAD: headers, no body")
for path, code, what in (("/api/xv?id=%s&i=1" % PID, 404, "cached URL on another host"), ("/api/xv?id=%s&i=2" % PID, 404, "index with no video"),
                         ("/api/xv?id=12345&i=0", 404, "unknown post (xpost fails)"), ("/api/xv?id=abc&i=0", 400, "non-digit id"), ("/api/xv?id=1234&i=0", 400, "id too short"),
                         ("/api/xv?id=%s&i=4" % PID, 400, "i out of range"), ("/api/xv?id=%s&i=x" % PID, 400, "i not a number"), ("/api/xv?id=%s&i=-1" % PID, 400, "negative i"),
                         ("/api/xv?id=%s" % PID, 400, "missing i"), ("/api/xv", 400, "no params"), ("/api/xv?id=%s&i=0&u=https://evil.com/x.mp4" % PID, 200, "a url parameter is ignored")):
    s = req("GET", path)[0]
    check(s == code, "%d for %s" % (code, what))
check(req("HEAD", "/api/xv?id=abc&i=0")[0] == 400 and req("HEAD", "/api/xv?id=%s&i=1" % PID)[0] == 404, "HEAD validates the same way")
n = len(opened)
req("GET", "/api/xv?id=%s&i=1" % PID)
check(len(opened) == n, "a rejected host is never fetched")
# an uncached post is looked up through xpost()
calls = []
server.feeds.get_json = lambda url, **k: (calls.append(url), {"tweet": {"id": "99999", "media": {"all": [{"type": "video", "url": "https://video.twimg.com/z/9.mp4"}]}}})[1]
s, h, b = req("GET", "/api/xv?id=99999&i=0")
check(s == 200 and len(calls) == 1 and json.load(open(os.path.join(me.CACHE, "x", "99999.json")))["videos"][0]["relay"] == "api/xv?id=99999&i=0", "absent post is fetched via xpost(), cached with relay, then relayed")


class Fake:
    def __init__(self, status=200, ctype="video/mp4", length=None, crange=None, chunks=None):
        self.status = status
        self.headers = {k: v for k, v in (("Content-Type", ctype), ("Content-Length", None if length is None else str(length)), ("Content-Range", crange)) if v is not None}
        self.chunks = iter(chunks or [])
        self.closed = False

    def read(self, n):
        return next(self.chunks, b"")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.closed = True


mode["fake"] = lambda u, r: Fake(length=60_000_001)
check(req("GET", "/api/xv?id=%s&i=0" % PID)[0] == 413, "413 when upstream Content-Length is over 60 MB")
mode["fake"] = lambda u, r: Fake(status=206, length=1000, crange="bytes 0-999/70000000")
check(req("GET", "/api/xv?id=%s&i=0" % PID, {"Range": "bytes=0-999"})[0] == 413, "413 when the total in Content-Range is over 60 MB")
mode["fake"] = lambda u, r: Fake(length=60_000_000, chunks=[b"x" * 10])
check(req("HEAD", "/api/xv?id=%s&i=0" % PID)[0] == 200, "exactly 60 MB is allowed")
mode["fake"] = lambda u, r: Fake(ctype="text/html", length=5, chunks=[b"hello"])
check(req("GET", "/api/xv?id=%s&i=0" % PID)[0] == 502, "502 when upstream is not video/*")


def http_err(code):
    def f(u, r):
        raise urllib.error.HTTPError(u, code, "x", {}, None)
    return f


mode["fake"] = http_err(403)
check(req("GET", "/api/xv?id=%s&i=0" % PID)[0] == 502, "502 when upstream refuses")
mode["fake"] = http_err(416)
check(req("GET", "/api/xv?id=%s&i=0" % PID, {"Range": "bytes=999999999-"})[0] == 416, "416 passed through")
mode["fake"] = http_err(302)
check(req("GET", "/api/xv?id=%s&i=0" % PID)[0] == 502, "an upstream redirect is a 502, not followed")
check(server.XV_SLOTS["n"] == 0, "slots released after errors")

# no Content-Length: streamed in 64 KB chunks and cut at 60 MB
reads = []


class Endless(Fake):
    def read(self, n):
        reads.append(n)
        return b"y" * n


mode["fake"] = lambda u, r: Endless()
c = http.client.HTTPConnection("127.0.0.1", SPORT, timeout=10)
c.request("GET", "/api/xv?id=%s&i=0" % PID)
r = c.getresponse()
got = 0
try:
    while True:
        d = r.read(1 << 20)
        if not d:
            break
        got += len(d)
except Exception:
    pass
c.close()
check(set(reads) == {65536} and me.RELAY_MAX_BYTES - 65536 <= got <= me.RELAY_MAX_BYTES, "no Content-Length: read in 64 KB chunks, cut at 60 MB (%d bytes)" % got)

# client disconnect: the relay stops and frees its slot
gate = {"n": 0}


class Slow(Fake):
    def read(self, n):
        gate["n"] += 1
        time.sleep(0.01)
        return b"z" * n


mode["fake"] = lambda u, r: Slow(length=50_000_000)
c = http.client.HTTPConnection("127.0.0.1", SPORT, timeout=10)
c.request("GET", "/api/xv?id=%s&i=0" % PID)
r = c.getresponse()
r.read(200000)
r.close()
c.close()
for _ in range(200):
    if server.XV_SLOTS["n"] == 0:
        break
    time.sleep(0.05)
at = gate["n"]
time.sleep(0.3)
check(server.XV_SLOTS["n"] == 0 and gate["n"] - at <= 2, "client disconnect stops the stream and frees the slot (%d chunks read)" % gate["n"])

# concurrency: 4 at once, the 5th gets 503 + Retry-After
release = threading.Event()
started = threading.Semaphore(0)


class Block(Fake):
    def read(self, n):
        started.release()
        release.wait(10)
        return b"" if getattr(self, "done", False) else setattr(self, "done", True) or b"0123456789"


mode["fake"] = lambda u, r: Block(length=10)
res = []
ths = [threading.Thread(target=lambda: res.append(req("GET", "/api/xv?id=%s&i=0" % PID)[0])) for _ in range(4)]
for t in ths:
    t.start()
for _ in range(4):
    check(started.acquire(timeout=5), "relay %d in flight" % (_ + 1))
s, h, b = req("GET", "/api/xv?id=%s&i=0" % PID)
check(s == 503 and h.get("retry-after") == "3", "5th concurrent relay: 503 with Retry-After: 3")
check(req("HEAD", "/api/xv?id=%s&i=0" % PID)[0] == 503, "HEAD is limited too")
release.set()
for t in ths:
    t.join(10)
for _ in range(100):
    if server.XV_SLOTS["n"] == 0:
        break
    time.sleep(0.05)
check(sorted(res) == [200] * 4 and server.XV_SLOTS["n"] == 0, "the four finish and every slot is freed")
mode["fake"] = None
s, h, b = req("GET", "/api/xv?id=%s&i=0" % PID)
check(s == 200 and b == DATA, "relay works again after the burst")
check(req("GET", "/api/xpost?id=" + PID)[0] == 200, "/api/xpost still served")

srv.shutdown()
up.shutdown()
print("%d checks passed" % ok)
shutil.rmtree(TMP, ignore_errors=True)
