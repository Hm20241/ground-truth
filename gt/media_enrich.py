"""Video attachments for event items (Ground Truth 1.11.0). Contract: web/media.js.

An event item carries `media` only when it has a video:
    {type:'video', kind:'file'|'youtube'|'link', url, id?, mime?, title?, source?, poster?}
  file     a directly playable file URL (mp4/webm/mov) - from a direct link, or from an X post (via fxtwitter)
  youtube  an 11-character id
  link     a video on a page we cannot embed (X, Telegram, TikTok, Bluesky, Facebook, Instagram, v.redd.it ...)
`poster` (X files only, from fxtwitter's thumbnail_url; null when it gave none) is the preview frame URL.
Nothing here downloads or proxies video bytes; the page fetches nothing until the reader clicks.

Three layers, all shared by gt/mymaps.py, gt/curated.py and gt/geoconfirmed.py:
1. from_urls(urls, video): pure. YouTube links, direct video files and v.redd.it are video by themselves; other
   social links count as video (kind link) only when the source says the entry is video (GeoConfirmed Origin VID/UAV).
2. apply_cached(feats): disk-only. For each X post an item cites, the fxtwitter answer cached in <cache>/x/<id>.json
   (written by server.xpost() or by layer 3) upgrades the link to kind file entries. Never touches the network.
3. start_background(feats): in the production path only, ONE daemon thread looks up X posts that have no cached
   answer: newest items first, at most X_PER_CYCLE (40) lookups per cycle, 10 s each, the cycle stops at the first
   HTTP 429, a failed id is remembered for 6 h (<cache>/x_media_fail.json). The feed never waits for it; the
   result shows in the next refresh of the feed.

Telegram (1.13.1): tg_video_record(html) turns the public embed page https://t.me/<channel>/<id>?embed=1&mode=tme into
`videos` (kind file, poster), never the post text; tg_lookup() is the cached, rate-limited fetch behind server.tgpost()
(/api/tgpost). apply_cached also reads those cached answers (<cache>/tg/<channel>_<id>.json) for the t.me links an
item cites, disk only; there is NO Telegram background cycle.

fx_record(tweet) is the one place that turns an fxtwitter `tweet` into the answer server.xpost() serves.
"""
import collections
import gzip
import html as _html
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

UA = "GroundTruth/0.11 (personal non-commercial OSINT dashboard)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(os.environ.get("GT_DATA") or os.path.join(ROOT, "data"), "cache")   # = feeds.CACHE

X_PER_CYCLE = 40
X_TIMEOUT = 10
X_FAIL_TTL = 6 * 3600
FAIL_FILE = "x_media_fail.json"
MAX_MEDIA = 4
MAX_VIDEO_BYTES = 25_000_000     # a file variant is picked under this size (bitrate x duration), else the smallest
FX_URL = "https://api.fxtwitter.com/status/"

FILE_RE = re.compile(r"\.(mp4|m4v|webm|mov|ogv)(?:\?|#|$)", re.I)
MIME = {"mp4": "video/mp4", "m4v": "video/mp4", "webm": "video/webm", "mov": "video/quicktime", "ogv": "video/ogg"}
YT_RE = re.compile(r"^https?://(?:www\.|m\.|music\.)?(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/|shorts/|live/)|"
                   r"youtube-nocookie\.com/embed/|youtu\.be/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])", re.I)
X_RE = re.compile(r"^https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/[^/]+/status(?:es)?/(\d{5,25})", re.I)
# hosts whose links are a video when the source says so: host suffix -> name shown to the reader
SOCIAL = (("x.com", "X"), ("twitter.com", "X"), ("t.me", "Telegram"), ("tiktok.com", "TikTok"), ("bsky.app", "Bluesky"),
          ("facebook.com", "Facebook"), ("fb.watch", "Facebook"), ("instagram.com", "Instagram"), ("reddit.com", "Reddit"),
          ("v.redd.it", "Reddit"), ("vk.com", "VK"), ("rumble.com", "Rumble"), ("streamable.com", "Streamable"),
          ("vimeo.com", "Vimeo"))
TG_FOUND_TTL = 24 * 3600     # an answer with a video
TG_EMPTY_TTL = 3600          # an answer without one
TG_FAIL_TTL = 600            # a failed fetch is remembered, so a dead post is not hammered
TG_TIMEOUT = 10
TG_MAX_BODY = 600_000
TG_PER_MINUTE = 20           # global cap on uncached Telegram fetches
TG_CHAN_RE = re.compile(r"[A-Za-z0-9_]{4,32}")
TG_ID_RE = re.compile(r"\d{1,10}")
TG_RE = re.compile(r"^https?://(?:www\.)?t\.me/(?:s/)?([A-Za-z0-9_]{4,32})/(\d{1,10})(?![A-Za-z0-9_])", re.I)
_ORDER = {"file": 0, "youtube": 1, "link": 2}


def _host(u):
    m = re.match(r"https?://([^/?#:]+)", u or "", re.I)
    return m.group(1).lower() if m else ""


def _social(u):
    h = _host(u)
    for suf, name in SOCIAL:
        if h == suf or h.endswith("." + suf):
            return name
    return None


def _is_file(u):
    return bool(FILE_RE.search(urllib.parse.urlparse(u).path + "?"))


def _x_id(u):
    m = X_RE.match(u or "")
    return m.group(1) if m else None


def _clean_url(u):
    u = (u or "").strip().rstrip(",.;:)]}»")
    return u if re.match(r"https?://[^\s<>\"']{4,}$", u, re.I) else ""


def entry(url, source=None):
    """One media entry for a URL that is a video by itself (YouTube, direct file, v.redd.it), else None."""
    u = _clean_url(url)
    if not u:
        return None
    m = YT_RE.match(u)
    if m:
        return {"type": "video", "kind": "youtube", "id": m.group(1), "url": "https://www.youtube.com/watch?v=" + m.group(1),
                "source": source or "YouTube"}
    if _is_file(u):
        ext = FILE_RE.search(urllib.parse.urlparse(u).path + "?").group(1).lower()
        return {"type": "video", "kind": "file", "url": u, "mime": MIME[ext], "source": source or _host(u)}
    if _host(u) == "v.redd.it" and re.match(r"https?://v\.redd\.it/[A-Za-z0-9]+", u, re.I):
        return {"type": "video", "kind": "link", "url": u.split("?")[0], "source": source or "Reddit"}
    return None


def link_entry(url):
    """A kind-link entry for a social post the source marks as video, else None (private t.me/c links are skipped)."""
    u = _clean_url(url)
    name = _social(u) if u else None
    if not name or re.match(r"https?://t\.me/c/", u, re.I):
        return None
    return {"type": "video", "kind": "link", "url": u.split("?")[0].split("#")[0], "source": name}


def _key(m):
    return (m["kind"], m.get("id") or m["url"])


def merge(*lists):
    """Entries from several lists: duplicates dropped, files first, then YouTube, then links; at most MAX_MEDIA."""
    seen, out = set(), []
    for lst in lists:
        for m in lst or []:
            if m and _key(m) not in seen:
                seen.add(_key(m))
                out.append(m)
    out.sort(key=lambda m: _ORDER[m["kind"]])   # stable: the source's own order is kept within a kind
    return out[:MAX_MEDIA]


def from_urls(urls, video=False, own_video_urls=None):
    """media list for an item. `urls` are the item's links in source order. YouTube / direct file / v.redd.it links
    always count. With video=True the other social links in `urls` count too (kind link); `own_video_urls` are links
    that are a video only by themselves (never made a link entry), e.g. GeoConfirmed's Geolocation column."""
    own = [entry(u) for u in list(urls or []) + list(own_video_urls or [])]
    links = [entry(u) or link_entry(u) for u in urls or []] if video else []
    return merge([m for m in own if m], links)


# ---------------- fxtwitter -> playable files ----------------

def _bitrate(v):
    b = v.get("bitrate")
    return b if isinstance(b, (int, float)) and b > 0 else None


def best_mp4(item):
    """URL of the best mp4 of one fxtwitter media item: the highest bitrate whose size (bitrate x duration / 8) stays
    under MAX_VIDEO_BYTES; when none does, the smallest; with no bitrates, the item's own url."""
    dur = item.get("duration") if isinstance(item.get("duration"), (int, float)) else None
    vs = [v for v in (item.get("formats") or item.get("variants") or []) if isinstance(v, dict) and _clean_url(v.get("url"))
          and (v.get("container") == "mp4" or v.get("content_type") == "video/mp4" or _is_file(v["url"]))
          and _bitrate(v)]
    if vs:
        ok = [v for v in vs if dur and _bitrate(v) * dur / 8 <= MAX_VIDEO_BYTES] if dur else []
        pick = max(ok, key=_bitrate) if ok else (min(vs, key=_bitrate) if dur else max(vs, key=_bitrate))
        return pick["url"]
    u = _clean_url(item.get("url"))
    return u if u and _is_file(u) else ""


def poster_url(u):
    """A preview image URL fit to record (http/https, at most 500 characters), else None."""
    u = (u or "").strip() if isinstance(u, str) else ""
    return u if re.match(r"^https?://[^\s<>\"']+$", u, re.I) and len(u) <= 500 else None


RELAY_HOST = "video.twimg.com"
RELAY_MAX_BYTES = 60_000_000
RELAY_TIMEOUT = 15
RELAY_CHUNK = 65536
RELAY_MAX_CONCURRENT = 4


def relay_ok(u):
    """True only for an https URL whose host is exactly video.twimg.com (no userinfo, no odd port, no whitespace or
    backslash tricks). The ONLY URLs /api/xv will ever fetch."""
    if not isinstance(u, str) or len(u) > 2000 or re.search(r"[\\\s\x00-\x1f]", u):
        return False
    try:
        sp = urllib.parse.urlsplit(u)
        return (sp.scheme == "https" and sp.hostname == RELAY_HOST and sp.username is None and sp.password is None
                and sp.port in (None, 443) and "@" not in sp.netloc)
    except ValueError:
        return False


def needs_refetch(old):
    """True when a cached xpost answer is too old: it lacks `videos`, or a video entry lacks the `poster` key
    (a null poster counts as present, so an answer with no preview is not fetched again forever)."""
    if not isinstance(old, dict) or "videos" not in old:
        return True
    v = old["videos"]
    return isinstance(v, list) and any(isinstance(e, dict) and ("poster" not in e or ("relay" not in e and relay_ok(e.get("url"))))
                                       for e in v)   # 1.13.2: twimg videos also carry `relay`


def videos_from_fx(tweet, post_id=None):
    """The `videos` list (contract shape) for an fxtwitter tweet: video and gif media with a playable mp4."""
    media = (tweet or {}).get("media") or {}
    items = media.get("all") or media.get("videos") or []
    out, seen = [], set()
    for it in items:
        if not isinstance(it, dict) or it.get("type") not in ("video", "gif"):
            continue
        u = best_mp4(it)
        if not u or u in seen:
            continue
        seen.add(u)
        e = {"type": "video", "kind": "file", "url": u, "mime": "video/mp4", "source": "X",
             "poster": poster_url(it.get("thumbnail_url"))}   # None when fxtwitter gave no preview (key kept: see needs_refetch)
        if it.get("type") == "gif":
            e["title"] = "GIF"
        out.append(e)
    out = out[:MAX_MEDIA]
    pid = str(post_id or (tweet or {}).get("id") or "")
    if re.fullmatch(r"\d{5,25}", pid):
        for i, e in enumerate(out):
            if relay_ok(e["url"]):
                e["relay"] = "api/xv?id=%s&i=%d" % (pid, i)   # same-origin relay: video.twimg.com refuses a Referer
    return out


def fx_record(t, post_id=None):
    """What server.xpost() returns and caches for an fxtwitter `tweet`. `media` (thumbnails) is unchanged and
    backwards compatible; `videos` is new (contract shape, possibly empty)."""
    t = t or {}
    media = [{"type": m.get("type"), "url": m.get("thumbnail_url") or m.get("url")}
             for m in ((t.get("media") or {}).get("all") or [])][:4]
    return {"text": t.get("text"), "created_at": t.get("created_at"), "author": (t.get("author") or {}).get("name"),
            "handle": (t.get("author") or {}).get("screen_name"), "likes": t.get("likes"), "views": t.get("views"),
            "lang": t.get("lang"), "media": media, "community_note": bool(t.get("community_note")),
            "videos": videos_from_fx(t, post_id)}


# ---------------- Telegram embed page -> playable files ----------------

_TG_VIDEO_SRC = re.compile(r'<video\b[^>]*?\bsrc\s*=\s*"([^"]+)"', re.I)
_TG_THUMB = re.compile(r'<[^>]*\btgme_widget_message_(?:round)?video_thumb\b[^>]*>', re.I)
_TG_BG = re.compile(r"background-image\s*:\s*url\(\s*(?:'([^']*)'|&#39;([^&]*)&#39;|\"([^\"]*)\"|([^)'\"\s]*))\s*\)", re.I)


def _tg_url(u):
    """An entity-decoded http(s) URL without whitespace, else ''."""
    u = _html.unescape(u or "").strip()
    return u if re.match(r"^https?://[^\s<>\"']+$", u, re.I) else ""


def tg_video_record(page):
    """{'videos': [...], 'found': bool} from the HTML of a Telegram embed page. Only <video src> files (round videos
    are <video> too) and the thumb's background-image are read; the post text is never copied. A video with no src
    ("view in Telegram", mostly big files) is not playable and gives no entry. At most MAX_MEDIA entries."""
    page = page if isinstance(page, str) else ""
    srcs = []
    for m in _TG_VIDEO_SRC.finditer(page):
        u = _tg_url(m.group(1))
        if u and u not in srcs:
            srcs.append(u)
    posters = []
    for tag in _TG_THUMB.findall(page):
        m = _TG_BG.search(tag)
        posters.append(poster_url(_html.unescape(next((g for g in m.groups() if g), "")) if m else None))
    use = len(posters) == len(srcs) or len(srcs) == 1
    videos = [{"type": "video", "kind": "file", "url": u, "mime": "video/mp4", "source": "Telegram",
               "poster": (posters[i] if use and i < len(posters) else None)} for i, u in enumerate(srcs)][:MAX_MEDIA]
    return {"videos": videos, "found": bool(videos)}


def _tg_path(channel, post_id):
    return os.path.join(CACHE, "tg", "%s_%s.json" % (channel, post_id))


def tg_valid(channel, post_id):
    return bool(TG_CHAN_RE.fullmatch(channel or "") and TG_ID_RE.fullmatch(post_id or ""))


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _fetch_tg(channel, post_id, timeout=TG_TIMEOUT):
    url = "https://t.me/%s/%s?embed=1&mode=tme" % (channel, post_id)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read(TG_MAX_BODY)
        if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
            body = zlib.decompressobj(16 + 15).decompress(body, TG_MAX_BODY)
    return body.decode("utf-8", "replace")


_TG_HITS = collections.deque()
_TG_RATE_LOCK = threading.Lock()


def _tg_rate_ok(now):
    with _TG_RATE_LOCK:
        while _TG_HITS and now - _TG_HITS[0] >= 60:
            _TG_HITS.popleft()
        if len(_TG_HITS) >= TG_PER_MINUTE:
            return False
        _TG_HITS.append(now)
        return True


def tg_lookup(channel, post_id, fetch=None, now=None):
    """The /api/tgpost answer {'videos', 'found', 'fetched_at'} (never the post text). Cached on disk: with a video 24 h,
    without 1 h; a failed fetch is remembered 10 min (a first failure raises, as xpost does; with an older answer on
    disk that is served instead). Beyond TG_PER_MINUTE uncached fetches a minute: found false + retry true, uncached.
    ValueError for a bad channel or id."""
    if not tg_valid(channel, post_id):
        raise ValueError("bad channel or id")
    fetch = fetch or _fetch_tg
    now = time.time() if now is None else now
    path = _tg_path(channel, post_id)
    old = _read_json(path)
    if old is not None and isinstance(old.get("videos"), list) and isinstance(old.get("fetched_at"), (int, float)):
        ttl = TG_FOUND_TTL if old["videos"] else TG_EMPTY_TTL
        if now - old["fetched_at"] < ttl:
            return old
    else:
        old = None
    fail = _read_json(path[:-5] + ".fail.json")
    if fail and isinstance(fail.get("at"), (int, float)) and now - fail["at"] < TG_FAIL_TTL:
        if old is not None:
            return old
        raise RuntimeError("telegram fetch failed recently")
    if not _tg_rate_ok(now):
        return old or {"videos": [], "found": False, "retry": True, "fetched_at": int(now)}
    try:
        rec = tg_video_record(fetch(channel, post_id, TG_TIMEOUT))
    except Exception:
        try:
            _write_json(path[:-5] + ".fail.json", {"at": now})
        except OSError:
            pass
        if old is not None:
            return old
        raise
    rec["fetched_at"] = int(now)
    try:
        _write_json(path, rec)
    except OSError:
        pass
    return rec


def tg_ids(props):
    """(channel, id) pairs of the public t.me posts a feature cites (own url first, then links), at most 3."""
    out = []
    for u in [props.get("url")] + list(props.get("links") or []):
        m = TG_RE.match(u or "") if isinstance(u, str) else None
        if m and (m.group(1), m.group(2)) not in out and m.group(1).lower() != "c":
            out.append((m.group(1), m.group(2)))
    return out[:3]


def cached_tg_videos(channel, post_id):
    """videos list from a cached tgpost answer (any age: the links are only refreshed by a page asking), or None."""
    d = _read_json(_tg_path(channel, post_id))
    v = d.get("videos") if d else None
    return [e for e in v if isinstance(e, dict) and e.get("kind") == "file" and _clean_url(e.get("url"))] if isinstance(v, list) else None


# ---------------- disk cache of X lookups ----------------

def _xpath(post_id):
    return os.path.join(CACHE, "x", post_id + ".json")


def cached_videos(post_id):
    """videos list from the cached xpost answer, or None when there is no answer (or an old one without `videos`)."""
    try:
        with open(_xpath(post_id), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    v = d.get("videos") if isinstance(d, dict) else None
    return v if isinstance(v, list) else None


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp.%d" % threading.get_ident()
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, path)


def _load_fail():
    try:
        with open(os.path.join(CACHE, FAIL_FILE), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def x_ids(props):
    """X post ids a feature cites: its own post first, then its other source links."""
    ids = []
    if props.get("platform") == "x" and props.get("post_id"):
        ids.append(str(props["post_id"]))
    for u in props.get("links") or []:
        i = _x_id(u)
        if i and i not in ids:
            ids.append(i)
    return ids[:3]


def _tg_same(u, ch, tid):
    m = TG_RE.match(u or "")
    return bool(m and m.group(1) == ch and m.group(2) == tid)


def apply_cached(feats):
    """Add file entries from cached X answers to each feature's `media` (disk only). Returns the number of features
    that carry media afterwards."""
    n = 0
    for f in feats:
        p = f["properties"]
        base = [m for m in (p.get("media") or []) if isinstance(m, dict)]
        files = []
        for pid in x_ids(p):
            vids = cached_videos(pid)
            if vids:
                files.extend(vids)
                base = [m for m in base if not (m["kind"] == "link" and _x_id(m["url"]) == pid)]
        for ch, tid in tg_ids(p):
            vids = cached_tg_videos(ch, tid)
            if vids:
                files.extend(vids)
                base = [m for m in base if not (m["kind"] == "link" and _tg_same(m["url"], ch, tid))]
        media = merge(files, base)
        if media:
            p["media"] = media
            n += 1
        else:
            p.pop("media", None)
    return n


# ---------------- background lookups ----------------

def _fetch_fx(post_id, timeout):
    req = urllib.request.Request(FX_URL + post_id, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read(2_000_000)
        if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
            body = gzip.decompress(body)
    return json.loads(body)


def candidates(feats):
    """X post ids without a cached answer, newest item first, each id once."""
    seen, out = set(), []
    for f in sorted(feats, key=lambda f: -(f["properties"].get("ts_ms") or 0)):
        for pid in x_ids(f["properties"]):
            if pid not in seen:
                seen.add(pid)
                v = cached_videos(pid)
                if v is None or any(isinstance(e, dict) and ("poster" not in e or ("relay" not in e and relay_ok(e.get("url")))) for e in v):   # no answer, or one from before posters
                    out.append(pid)
    return out


def enrich_cycle(feats, fetch=None, now=None, budget=X_PER_CYCLE):
    """One enrichment cycle (blocking; run it in a thread). Returns a stats dict. fetch(post_id, timeout) -> the
    fxtwitter JSON; urllib's HTTPError 429 stops the cycle, any other error remembers the id for X_FAIL_TTL."""
    fetch = fetch or _fetch_fx
    now = time.time() if now is None else now
    fail = _load_fail()
    fail = {k: v for k, v in fail.items() if isinstance(v, (int, float)) and now - v < X_FAIL_TTL}
    st = {"looked_up": 0, "videos": 0, "failed": 0, "skipped_failed": 0, "stopped": None}
    for pid in candidates(feats):
        if pid in fail:
            st["skipped_failed"] += 1
            continue
        if st["looked_up"] >= budget:
            st["stopped"] = "budget"
            break
        st["looked_up"] += 1
        try:
            tweet = (fetch(pid, X_TIMEOUT) or {}).get("tweet")
            if not isinstance(tweet, dict) or not tweet:
                raise ValueError("no tweet")
            rec = fx_record(tweet, pid)
            _write_json(_xpath(pid), rec)
            st["videos"] += 1 if rec["videos"] else 0
        except urllib.error.HTTPError as e:
            if e.code == 429:
                st["stopped"] = "429"
                st["looked_up"] -= 1
                break
            fail[pid] = now
            st["failed"] += 1
        except Exception:
            fail[pid] = now
            st["failed"] += 1
    try:
        _write_json(os.path.join(CACHE, FAIL_FILE), fail)
    except OSError:
        pass
    return st


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def xv_open(url, rng=None, timeout=RELAY_TIMEOUT):
    """Open one video.twimg.com URL for the relay: no Referer, Origin or cookies, no redirects, identity encoding, the
    client's Range only. Returns the urllib response (HTTPError for any non-2xx). Refuses any other URL."""
    if not relay_ok(url):
        raise ValueError("host not allowed")
    h = {"User-Agent": UA, "Accept": "video/*,*/*;q=0.5", "Accept-Encoding": "identity"}
    if rng and re.fullmatch(r"bytes=\d*-\d*", rng.strip()):
        h["Range"] = rng.strip()
    return urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(url, headers=h), timeout=timeout)


_LOCK = threading.Lock()
LAST = {"stats": None}


def start_background(feats, fetch=None, now=None):
    """Start one daemon thread running enrich_cycle on a copy of the candidates; returns the thread or None when
    one is already running, there is nothing to look up, or GT_MEDIA_ENRICH=0. Never raises, never blocks."""
    if os.environ.get("GT_MEDIA_ENRICH") == "0":
        return None
    try:
        snap = [{"properties": {k: f["properties"].get(k) for k in ("platform", "post_id", "links", "ts_ms")}} for f in feats]
        if not candidates(snap):
            return None
    except Exception:
        return None
    if not _LOCK.acquire(blocking=False):
        return None

    def work():
        try:
            LAST["stats"] = enrich_cycle(snap, fetch, now)
        except Exception:
            pass
        finally:
            _LOCK.release()
    t = threading.Thread(target=work, name="gt-media-enrich", daemon=True)
    try:
        t.start()
    except Exception:
        _LOCK.release()
        return None
    return t
