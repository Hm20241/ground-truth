// Ground Truth video attachments (1.12.0). Any feed item can carry `media`: a list of
//   { type: "video", kind: "file" | "youtube" | "link", url, id?, mime?, title?, source?, poster? }
// kind "file"    : url is a directly playable video file (mp4, webm, mov, or HLS m3u8 where the browser can play it).
//                  Drawn as a real <video controls preload="metadata"> with its poster (or a first-frame preview via #t=0.1).
// kind "youtube" : id is the 11-character video id. Drawn as a thumbnail with a play button; the reader's click on it
//                  swaps in the youtube-nocookie.com frame.
// kind "link"    : a candidate video on a page. X posts (api/xpost) and public Telegram posts (api/tgpost, never the post text) are
//                  resolved through our own server (shared queue of 3) into a file embed. Reddit and TikTok posts get their own embed
//                  frame; Telegram gets its frame only while the reader has the post text switched on. A candidate that gives no video is
//                  silent: nothing is printed for it when the same item shows another video, otherwise one line "Watch on: X · Telegram"
//                  (de-duplicated by host) is shown per item. The "could not be played here" message is only for a kind "file" <video> error, once per item.
// NOTHING AUTOPLAYS. Only one <video> plays at a time. html() returns cheap placeholders (fixed-aspect box, a label and the
// "Watch on" link, which is also the no-script fallback); one IntersectionObserver mounts the real embed when a placeholder
// nears the viewport and one MutationObserver picks up placeholders that themes add later.
// `.gtm-live` marks an embed's container only while its video is playing, or from the moment a YouTube frame is activated or the reader clicks into a Telegram/Reddit/TikTok
// frame is activated until it is removed. Themes test for it to avoid repainting a list under a playing video.
//   GTMedia.html(item, opts)   -> html string ("" when the item has no usable video). opts: { compact: true } for lists (320px)
//   GTMedia.list(item)         -> the cleaned media list (invalid entries dropped, kind inferred)
//   GTMedia.has(item)          -> true when the item has at least one usable video
// Pure helpers (no DOM) are on GTMedia.logic for tests.
(function () {
  "use strict";
  var M = window.GTMedia = {};
  var FILE_RE = /\.(mp4|m4v|webm|mov|ogv)(\?|#|$)/i, HLS_RE = /\.m3u8(\?|#|$)/i, YT_ID = /^[A-Za-z0-9_-]{11}$/;
  var MAX_MOUNTED = 40, MAX_LOOKUPS = 3, ROOT_MARGIN = "300px 0px";
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function safeUrl(u) { u = String(u || "").trim(); return /^https?:\/\//i.test(u) ? u : ""; }
  function host(u) { var m = /^https?:\/\/(?:[^\/?#@]*@)?([^\/?#:]+)/i.exec(u || ""); return m ? m[1].replace(/^www\./i, "") : ""; }
  // Only a youtube.com / youtube-nocookie.com / youtu.be address counts (the host is anchored, so "evil.com/?u=youtube.com/watch?v=..."
  // does not), and the id must be exactly 11 characters: a longer or shorter one is not an id.
  var YT_A = /^https?:\/\/(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com)\/(?:watch\/?\?(?:[^#]*&)?v=|embed\/|shorts\/|live\/|v\/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/i;
  var YT_B = /^https?:\/\/(?:www\.)?youtu\.be\/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/i;
  function ytId(u) { u = String(u || "").trim(); var m = YT_A.exec(u) || YT_B.exec(u); return m ? m[1] : ""; }
  function ytThumb(id) { return YT_ID.test(id) ? "https://i.ytimg.com/vi/" + id + "/hqdefault.jpg" : ""; }
  // Platform pages we can embed. Every pattern is anchored at the start and names the host exactly, so lookalikes
  // ("x.com.evil.com", "https://evil.com/?u=t.me/a/1") never match; ids are digits (or the platform's own id alphabet) only.
  var P_X = /^https?:\/\/(?:www\.|mobile\.)?(?:x\.com|twitter\.com)\/(?:[A-Za-z0-9_]{1,50}|i\/web)\/status(?:es)?\/(\d{5,25})(?![A-Za-z0-9_])/i;
  var P_TG = /^https?:\/\/(?:www\.)?t\.me\/([A-Za-z][A-Za-z0-9_]{3,31})\/(\d{1,12})(?![A-Za-z0-9_])/i;
  var P_RD = /^https?:\/\/(?:www\.|old\.|new\.|np\.)?reddit\.com\/r\/([A-Za-z0-9_]{2,21})\/comments\/([a-z0-9]{4,10})(?![A-Za-z0-9_])/i;
  var P_TT = /^https?:\/\/(?:www\.|m\.)?tiktok\.com\/@[A-Za-z0-9._-]{1,64}\/video\/(\d{8,25})(?![A-Za-z0-9_])/i;
  // -> { p: "x"|"tg"|"reddit"|"tiktok", id, ch? } or null
  function platform(u) {
    u = String(u || "").trim(); var m;
    if ((m = P_X.exec(u))) return { p: "x", id: m[1] };
    if ((m = P_TG.exec(u))) return { p: "tg", ch: m[1], id: m[2] };
    if ((m = P_RD.exec(u))) return { p: "reddit", ch: m[1], id: m[2] };
    if ((m = P_TT.exec(u))) return { p: "tiktok", id: m[1] };
    return null;
  }
  // 1.13.2: video.twimg.com answers 403 to any request carrying our page as Referer, and a <video> cannot drop the Referer, so X files
  // play through our own same-origin relay (api/xv?id=<post>&i=<index>). A twimg url is never a <video> src; it stays the "open at the source" link.
  function okRelay(r) { return typeof r === "string" && /^api\/xv\?[A-Za-z0-9=&_%.-]{1,200}$/.test(r) ? r : ""; }
  function isTwimg(u) { return host(u).toLowerCase() === "video.twimg.com"; }
  function relayFor(id, i) { return /^\d{5,25}$/.test(String(id || "")) && i >= 0 && i < 20 ? "api/xv?id=" + id + "&i=" + i : ""; }
  // the src a <video> may use for a clean file entry: its relay, else its url unless that is on video.twimg.com ("" = cannot be played directly)
  function videoSrc(e) { if (!e) return ""; var r = okRelay(e.relay); if (r) return r; var u = safeUrl(e.url); return !u || isTwimg(u) ? "" : u; }
  function str(x) { return typeof x === "string" ? x : ""; }
  function isFile(url, mime) { return FILE_RE.test(url) || HLS_RE.test(url) || /^video\//i.test(mime) || /mpegurl/i.test(mime); }
  // one raw entry -> a clean one, or null
  function clean(m) {
    if (!m || typeof m !== "object") return null;
    if (m.type && m.type !== "video") return null;
    var relay = okRelay(m.relay), url = safeUrl(m.url), kind = m.kind, id = str(m.id).trim(), mime = str(m.mime), title = str(m.title), source = str(m.source), poster = safeUrl(str(m.poster));
    if (kind !== "file" && kind !== "youtube" && kind !== "link") kind = id || ytId(url) ? "youtube" : isFile(url, mime) ? "file" : "link";
    if (kind === "youtube") { id = YT_ID.test(id) ? id : ytId(url); if (!id) return url ? { type: "video", kind: "link", url: url, title: title, source: source || host(url) } : null; return { type: "video", kind: "youtube", id: id, url: url || "https://www.youtube.com/watch?v=" + id, title: title, source: source || "YouTube" }; }
    if (!url) return null;
    if (kind === "file") { var f = { type: "video", kind: "file", url: url, mime: mime, title: title, source: source || host(url) }; if (poster) f.poster = poster; if (relay) f.relay = relay; return f; }
    return { type: "video", kind: "link", url: url, title: title, source: source || host(url) };
  }
  M.list = function (item) {
    var raw = item && item.media; if (!Array.isArray(raw)) return [];
    var out = [], seen = {};
    var postUrl = ""; [item.url, item.link, item.href, item.permalink].forEach(function (u) { if (!postUrl && typeof u === "string" && P_X.test(u.trim())) postUrl = u.trim(); });
    raw.forEach(function (r) {
      var c = clean(r); if (!c) return;
      if (c.kind === "file" && !videoSrc(c)) {   // pre-resolved X file with no relay: resolve through the post, or leave a plain link
        var pu = r && typeof r.post === "string" && P_X.test(r.post.trim()) ? r.post.trim() : postUrl;
        c = { type: "video", kind: "link", url: pu || c.url, title: c.title, source: pu ? host(pu) : c.source };
      } var k = c.kind + "|" + (c.id || c.url); if (seen[k]) return; seen[k] = 1; out.push(c); });
    return out.slice(0, 4);
  };
  M.has = function (item) { return M.list(item).length > 0; };
  M.logic = { videoSrc: videoSrc, relayFor: relayFor, okRelay: okRelay, clean: clean, ytId: ytId, ytThumb: ytThumb, platform: platform, host: host, safeUrl: safeUrl, esc: esc };
  // 1.13.1: quiet fallbacks. collapseLinks(list of urls or {url}) -> [{host, label, url}], one per site, first url wins (x.com and twitter.com are one "X").
  var HOSTLABEL = { "x.com": "X", "twitter.com": "X", "t.me": "Telegram", "telegram.me": "Telegram", "reddit.com": "Reddit", "tiktok.com": "TikTok" };
  function hostLabel(h) { h = String(h || "").toLowerCase().replace(/^(?:www|mobile|m|old|new|np)\./, ""); return HOSTLABEL[h] || h; }
  function collapseLinks(list) {
    var out = [], seen = {};
    (Array.isArray(list) ? list : []).forEach(function (e) {
      var u = safeUrl(typeof e === "string" ? e : e && e.url), h = host(u), lab = hostLabel(h);
      if (!u || !h || seen[lab]) return; seen[lab] = 1; out.push({ host: h, label: lab, url: u });
    });
    return out;
  }
  function linksHtml(arr) {
    return "Watch on: " + arr.map(function (a) { return '<a class="gtm-link" href="' + esc(a.url) + '" target="_blank" rel="noopener noreferrer" aria-label="Watch on ' + esc(a.label) + ' (opens in a new tab)">' + esc(a.label) + "</a>"; }).join(" \u00b7 ");
  }
  // lookup urls (relative, so they follow the page's own base) and how an answer is read and cached
  function xPostUrl(id) { return "api/xpost?id=" + encodeURIComponent(id); }
  function tgPostUrl(ch, id) { return "api/tgpost?c=" + encodeURIComponent(ch) + "&id=" + encodeURIComponent(id); }
  var MISS_MS = 600000, SHORT_MS = 30000;
  // answer {videos, found, retry} -> { v: first file video or null, cache: "keep" (found) | "miss" (no video: 10 minutes) | "none" (retry: not cached) }
  function interpret(d, postId) {
    if (d && d.retry) return { v: null, cache: "none" };
    var vs = d && Array.isArray(d.videos) ? d.videos : [], v = null;
    for (var i = 0; i < vs.length && !v; i++) {
      var raw = vs[i]; if (raw && typeof raw === "object" && !okRelay(raw.relay) && isTwimg(safeUrl(raw.url)) && relayFor(postId, i)) raw = Object.assign({}, raw, { relay: relayFor(postId, i) });
      var c = clean(raw); if (c && c.kind === "file" && videoSrc(c)) v = c;
    }
    return { v: v, cache: v ? "keep" : "miss" };
  }
  // a stored answer {v, t} is usable when it found a video, or is a miss younger than 10 minutes (an old entry with no time is stale)
  function fresh(e, now) { if (!e || typeof e !== "object" || !("v" in e)) return false; if (e.v) return true; return typeof e.t === "number" && now >= e.t && now - e.t < MISS_MS; }
  M.logic.collapseLinks = collapseLinks; M.logic.hostLabel = hostLabel; M.logic.linksHtml = linksHtml; M.logic.xPostUrl = xPostUrl; M.logic.tgPostUrl = tgPostUrl;
  M.logic.interpret = interpret; M.logic.fresh = fresh;

  // ---- html: cheap placeholders, nothing loaded ----
  function watchLink(m) {
    return '<a class="gtm-link" href="' + esc(m.url) + '" target="_blank" rel="noopener noreferrer">Watch on ' + esc(m.source || host(m.url) || "the source") +
      (m.title ? ": " + esc(m.title) : "") + ' <span class="gtm-ext">(opens in a new tab)</span></a>';
  }
  function one(m, compact, pl) {
    var cand = !!pl && (pl.p === "x" || pl.p === "tg");   // may resolve to a video, or to nothing: no box until it does
    var a = ' data-gtm-kind="' + m.kind + '"';
    if (m.kind === "youtube") a += ' data-gtm-id="' + esc(m.id) + '"';
    else if (m.kind === "file") a += ' data-gtm-url="' + esc(m.url) + '" data-gtm-mime="' + esc(m.mime || "") + '"' + (m.poster ? ' data-gtm-poster="' + esc(m.poster) + '"' : "") + (m.relay ? ' data-gtm-relay="' + esc(m.relay) + '"' : "");
    else a += ' data-gtm-plat="' + pl.p + '" data-gtm-id="' + esc(pl.id) + '"' + (pl.ch ? ' data-gtm-ch="' + esc(pl.ch) + '"' : "");
    a += ' data-gtm-open="' + esc(m.url) + '"' + (m.title ? ' data-gtm-title="' + esc(m.title) + '"' : "");
    return '<div class="gtm-ph' + (cand ? " gtm-cand" : "") + (compact ? " gtm-compact" : "") + '"' + a + '><span class="gtm-ph-label">Video</span>' + watchLink(m) + "</div>";
  }
  M.html = function (item, opts) {
    var l = M.list(item); if (!l.length) return "";
    injectCss();
    var compact = !!(opts && opts.compact), phs = [], plain = [];
    l.forEach(function (m) {
      var pl = m.kind === "link" ? platform(m.url) : null;
      if (m.kind === "link" && !pl) plain.push(m); else phs.push(one(m, compact, pl));   // nothing we can embed: only a link, shared in one line
    });
    var line = collapseLinks(plain);
    return '<div class="gtm">' + phs.join("") + (line.length ? '<div class="gtm-links">' + linksHtml(line) + "</div>" : "") + "</div>";
  };

  // ---- everything below needs a real document ----
  var mounted = [];            // placeholders that currently hold a real embed
  function setLive(ph, on) { if (ph && ph.classList) ph.classList[on ? "add" : "remove"]("gtm-live"); }
  function groupOf(ph) { return ph && ph.closest ? ph.closest(".gtm") : null; }
  function unload(ph) { var vid = ph.querySelector("video"); removeBar(ph); if (vid) { try { vid.removeAttribute("src"); vid.load(); } catch (e) { /* ignore */ } } }
  // An entry that cannot be shown as a video disappears quietly; settle() decides what the item shows instead.
  function die(ph) {
    unload(ph);
    var i = mounted.indexOf(ph); if (i >= 0) mounted.splice(i, 1);
    ph.className = "gtm-ph gtm-gone"; ph.style.aspectRatio = ""; ph.innerHTML = "";
    (ph.__gtm || (ph.__gtm = {})).state = "dead";
    settle(groupOf(ph));
  }
  // The one loud message: a kind "file" video whose <video> errored, once per item (a second one just goes away).
  function errMsg(ph, openUrl) {
    var g = groupOf(ph);
    if (g && g.querySelector(".gtm-err")) { die(ph); return; }
    unload(ph);
    ph.className = "gtm-ph gtm-plain" + (ph.classList.contains("gtm-compact") ? " gtm-compact" : "");
    ph.style.aspectRatio = "";
    ph.innerHTML = '<p class="gtm-err">This video could not be played here.' + (openUrl ? ' <a href="' + esc(openUrl) + '" target="_blank" rel="noopener noreferrer">Open at the source</a>' : "") + "</p>";
    if (ph.__gtm) ph.__gtm.state = "failed";
    settle(g);
  }
  // Once every entry of one item has resolved: any shown video (or the error message) means the dead entries stay silent; otherwise one line of links.
  function settle(g) {
    if (!g || !g.querySelectorAll) return;
    var phs = g.querySelectorAll(".gtm-ph"), shown = 0, failed = false, urls = [];
    for (var i = 0; i < phs.length; i++) {
      var s = phs[i].__gtm && phs[i].__gtm.state;
      if (!s || s === "pending") return;   // still waiting for one
      if (s === "on") shown++; else if (s === "failed") failed = true; else { var u = phs[i].getAttribute("data-gtm-open"); if (u) urls.push(u); }
    }
    var line = g.querySelector(".gtm-links");
    if (shown || failed) { if (line) line.hidden = true; return; }
    var all = [];
    if (line) { var as = line.querySelectorAll("a"); for (var j = 0; j < as.length; j++) all.push(as[j].getAttribute("href")); }
    var res = collapseLinks(all.concat(urls));
    if (!res.length) { if (line) line.hidden = true; return; }
    if (!line) { line = document.createElement("div"); line.className = "gtm-links"; g.appendChild(line); }
    line.innerHTML = linksHtml(res); line.hidden = false;
  }
  function pauseOthers(except) {
    var vs = document.querySelectorAll("video");
    for (var i = 0; i < vs.length; i++) if (vs[i] !== except && !vs[i].paused) { try { vs[i].pause(); } catch (e) { /* ignore */ } }
  }
  function frame(src, cls, sandbox, title) {
    var f = document.createElement("iframe");
    f.className = cls; f.src = src; f.title = title; f.loading = "lazy"; f.referrerPolicy = "strict-origin-when-cross-origin"; f.allowFullscreen = true;
    f.setAttribute("sandbox", sandbox); return f;
  }
  var SB_POST = "allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox";
  var SB_YT = "allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox";

  function mountFile(ph, m) {
    var st = ph.__gtm, open = m.open || m.url, v = document.createElement("video"), url = videoSrc({ url: m.url, relay: m.relay }), mime = m.mime || "";
    if (!url) { die(ph); return; }   // a video.twimg.com url without a relay is never given to <video>
    if (/^http:\/\//i.test(url) && location.protocol === "https:") { die(ph); return; }   // an https page may not load an http video
    if ((HLS_RE.test(url) || /mpegurl/i.test(mime)) && !(v.canPlayType && v.canPlayType("application/vnd.apple.mpegurl"))) { die(ph); return; }
    if (!ph.__gtmOrig) ph.__gtmOrig = ph.innerHTML;
    v.controls = true; v.playsInline = true; v.preload = "metadata"; v.autoplay = false;
    v.setAttribute("playsinline", ""); v.setAttribute("referrerpolicy", "no-referrer"); v.referrerPolicy = "no-referrer";
    v.setAttribute("aria-label", m.title ? "Video: " + m.title : "Video");
    if (m.poster) v.setAttribute("poster", m.poster);
    v.src = m.poster || /#/.test(url) ? url : url + "#t=0.1";   // no poster: ask the browser for the first frame
    v.addEventListener("loadedmetadata", function () { if (v.videoWidth && v.videoHeight) ph.style.aspectRatio = v.videoWidth + " / " + v.videoHeight; });
    ph.innerHTML = ""; ph.appendChild(v);
    ph.classList.add("gtm-on"); st.state = "on"; mounted.push(ph);
    addBar(ph, v);
  }
  // 1.13.0: an always-visible playback bar under every file video (the browser's own controls fade out while playing and on phones).
  function fmt(t) { if (!isFinite(t) || t < 0) return "0:00"; t = Math.floor(t); var h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), x = t % 60; return (h ? h + ":" + (m < 10 ? "0" : "") + m : m) + ":" + (x < 10 ? "0" : "") + x; }
  M.logic.fmt = fmt;
  function removeBar(ph) { if (ph && ph.__gtmBar) { if (ph.__gtmBar.parentNode) ph.__gtmBar.parentNode.removeChild(ph.__gtmBar); ph.__gtmBar = null; } }
  function addBar(ph, v) {
    removeBar(ph);
    var bar = document.createElement("div"); bar.className = "gtm-bar" + (ph.classList.contains("gtm-compact") ? " gtm-compact" : "");
    var r = document.createElement("input"); r.type = "range"; r.className = "gtm-seek"; r.min = "0"; r.max = "1000"; r.value = "0"; r.step = "1"; r.setAttribute("aria-label", "Seek in video");
    var t = document.createElement("span"); t.className = "gtm-time"; t.textContent = "0:00 / 0:00"; t.setAttribute("aria-hidden", "true");
    bar.appendChild(r); bar.appendChild(t);
    var drag = false;
    function paint() { var d = v.duration; if (!drag) r.value = isFinite(d) && d > 0 ? String(Math.round(v.currentTime / d * 1000)) : "0"; r.style.setProperty("--gtm-pos", (r.value / 10) + "%"); t.textContent = fmt(v.currentTime) + " / " + (isFinite(v.duration) ? fmt(v.duration) : "0:00"); r.setAttribute("aria-valuetext", t.textContent); }
    ["timeupdate", "loadedmetadata", "durationchange", "seeked", "ended"].forEach(function (e) { v.addEventListener(e, paint); });
    r.addEventListener("input", function () { drag = true; var d = v.duration; if (isFinite(d) && d > 0) { v.currentTime = r.value / 1000 * d; } paint(); });
    r.addEventListener("change", function () { drag = false; paint(); });
    r.addEventListener("pointerup", function () { drag = false; });
    if (ph.parentNode) ph.parentNode.insertBefore(bar, ph.nextSibling);
    ph.__gtmBar = bar; paint();
  }
  function mountYoutube(ph) {
    var id = ph.getAttribute("data-gtm-id"), st = ph.__gtm;
    if (!ph.__gtmOrig) ph.__gtmOrig = ph.innerHTML;
    var b = document.createElement("button"); b.type = "button"; b.className = "gtm-yt"; b.setAttribute("aria-label", "Play video");
    var img = document.createElement("img"); img.loading = "lazy"; img.alt = ""; img.src = ytThumb(id); img.setAttribute("referrerpolicy", "no-referrer");
    var g = document.createElement("span"); g.className = "gtm-yt-glyph"; g.setAttribute("aria-hidden", "true"); g.textContent = "▶";
    b.appendChild(img); b.appendChild(g);
    ph.innerHTML = ""; ph.appendChild(b);
    ph.classList.add("gtm-on"); st.state = "on"; mounted.push(ph);
  }
  function activateYoutube(btn) {
    var ph = btn.closest(".gtm-ph"); if (!ph) return;
    pauseOthers(null);
    var f = frame("https://www.youtube-nocookie.com/embed/" + encodeURIComponent(ph.getAttribute("data-gtm-id")) + "?autoplay=1&rel=0", "gtm-fr gtm-fr-yt", SB_YT, "Video player");
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    ph.innerHTML = ""; ph.appendChild(f); setLive(ph, true);
    try { f.focus(); } catch (e) { /* not focusable here */ }
  }
  function mountPost(ph, pl) {
    var id = ph.getAttribute("data-gtm-id"), ch = ph.getAttribute("data-gtm-ch") || "", st = ph.__gtm, f;
    if (!ph.__gtmOrig) ph.__gtmOrig = ph.innerHTML;
    if (pl === "tg") { f = frame("https://t.me/" + encodeURIComponent(ch) + "/" + encodeURIComponent(id) + "?embed=1&mode=tme", "gtm-fr gtm-fr-tg", SB_POST, "Telegram post"); f.style.height = "300px"; }
    else if (pl === "reddit") { f = frame("https://www.redditmedia.com/r/" + encodeURIComponent(ch) + "/comments/" + encodeURIComponent(id) + "/?ref_source=embed&embed=true", "gtm-fr gtm-fr-rd", SB_POST, "Reddit post"); f.style.height = "400px"; }
    else { f = frame("https://www.tiktok.com/embed/v2/" + encodeURIComponent(id), "gtm-fr gtm-fr-tt", SB_POST, "TikTok video"); f.style.height = "560px"; f.style.width = "325px"; }
    ph.innerHTML = ""; ph.appendChild(f); ph.classList.add("gtm-on", "gtm-onframe");   // not live until the reader clicks into it (see the window blur handler)
    st.state = "on"; mounted.push(ph);
  }

  // X and Telegram posts: ask our own server, at most MAX_LOOKUPS at a time in all, cached in memory and in sessionStorage.
  // Found answers are kept; "no video" for 10 minutes; a failed lookup or retry:true only briefly in memory, never in storage.
  var lkMem = {}, lkWait = [], lkActive = 0;
  function lkGet(key) { try { var s = sessionStorage.getItem("gtm2-" + key); if (s) { var o = JSON.parse(s); if (fresh(o, Date.now())) return o; } } catch (e) { /* no storage */ } return null; }
  function lkPut(key, v) { try { sessionStorage.setItem("gtm2-" + key, JSON.stringify({ v: v, t: Date.now() })); } catch (e) { /* no storage */ } }
  function lkPump() {
    while (lkActive < MAX_LOOKUPS && lkWait.length) {
      (function (w) {
        lkActive++;
        var done = function (v, cache) {
          lkActive--; var e = lkMem[w.key];
          e.v = v; e.done = true; e.exp = cache === "keep" ? Infinity : Date.now() + (cache === "miss" ? MISS_MS : SHORT_MS);
          if (cache === "keep" || cache === "miss") lkPut(w.key, v);
          var cbs = e.cbs; e.cbs = []; cbs.forEach(function (cb) { cb(v); }); lkPump();
        };
        var req;
        try { req = fetch(w.url, { credentials: "same-origin" }).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.json(); }); }
        catch (e) { done(null, "none"); return; }
        req.then(function (d) { var r = interpret(d, w.pid); done(r.v, r.cache); }, function () { done(null, "none"); });
      })(lkWait.shift());
    }
  }
  function lkLookup(key, url, cb, pid) {
    var e = lkMem[key];
    if (e && e.done && e.exp < Date.now()) { delete lkMem[key]; e = null; }
    if (!e) { var s = lkGet(key); e = lkMem[key] = s ? { done: true, v: s.v, exp: s.v ? Infinity : s.t + MISS_MS, cbs: [] } : { done: false, v: null, exp: 0, cbs: [] }; if (!e.done) lkWait.push({ key: key, url: url, pid: pid }); }
    if (e.done) { cb(e.v); return; }
    e.cbs.push(cb); lkPump();
  }
  function mountLookup(ph, key, url, pid) {
    var st = ph.__gtm; st.state = "pending";
    lkLookup(key, url, function (v) {
      if (!ph.isConnected) return;
      if (!v) { die(ph); return; }   // no video on that post, or the lookup failed: stay quiet
      ph.classList.remove("gtm-cand", "gtm-pend");
      ensureRoom();
      mountFile(ph, { url: v.url, relay: v.relay, mime: v.mime, poster: v.poster, title: ph.getAttribute("data-gtm-title") || v.title, open: ph.getAttribute("data-gtm-open") });
      settle(groupOf(ph));
    }, pid);
  }
  function textHidden() { return document.body && document.body.classList ? document.body.classList.contains("gtm-hide-text") : M.hideText(); }
  // the reader turned the post text on: an unresolved Telegram post may use its own frame again
  function reviveTg() {
    if (!document.querySelectorAll) return;
    var l = document.querySelectorAll('.gtm-ph[data-gtm-plat="tg"]');
    for (var i = 0; i < l.length; i++) {
      var p = l[i];
      if (p.isConnected && p.__gtm && p.__gtm.state === "dead") { p.className = "gtm-ph"; p.__gtm.state = ""; ensureRoom(); mountPost(p, "tg"); settle(groupOf(p)); }
    }
  }

  function unmount(ph) {
    var i = mounted.indexOf(ph); if (i >= 0) mounted.splice(i, 1);
    unload(ph);
    ph.innerHTML = ph.__gtmOrig || ""; ph.className = ph.className.replace(/\s*gtm-(on|onframe|live)\b/g, ""); ph.style.aspectRatio = "";
    ph.__gtm = { state: "" };
  }
  function distance(ph) { var r = ph.getBoundingClientRect(), h = window.innerHeight || 800; return Math.abs(r.top + r.height / 2 - h / 2); }
  function ensureRoom() {
    mounted = mounted.filter(function (p) { return p.isConnected && p.__gtm && p.__gtm.state === "on"; });
    while (mounted.length >= MAX_MOUNTED) {
      var best = null, bd = -1;
      mounted.forEach(function (p) {
        if (p.classList.contains("gtm-live")) return;   // playing video, activated frame
        var v = p.querySelector("video"); if (v && !v.paused) return;
        var d = distance(p); if (d > bd) { bd = d; best = p; }
      });
      if (!best) return;
      unmount(best);
    }
  }
  function mountOne(ph) {
    if (!ph.isConnected) return;
    var st = ph.__gtm || (ph.__gtm = { state: "" });
    if (st.state) return;
    var kind = ph.getAttribute("data-gtm-kind");
    ensureRoom();
    if (kind === "file") mountFile(ph, { url: ph.getAttribute("data-gtm-url"), mime: ph.getAttribute("data-gtm-mime"), poster: ph.getAttribute("data-gtm-poster"), relay: ph.getAttribute("data-gtm-relay"), title: ph.getAttribute("data-gtm-title"), open: ph.getAttribute("data-gtm-open") });
    else if (kind === "youtube") mountYoutube(ph);
    else if (kind === "link") {
      var pl = ph.getAttribute("data-gtm-plat"), id = ph.getAttribute("data-gtm-id"), ch = ph.getAttribute("data-gtm-ch") || "";
      if (pl === "x") mountLookup(ph, "x:" + id, xPostUrl(id), id);
      else if (pl === "tg") { if (textHidden()) mountLookup(ph, "tg:" + ch + "/" + id, tgPostUrl(ch, id)); else mountPost(ph, "tg"); }
      else if (pl === "reddit" || pl === "tiktok") mountPost(ph, pl);
      else die(ph);
    }
  }
  // one visible entry mounts the whole item, so its entries settle together
  function mount(ph) {
    var g = groupOf(ph), l = g ? g.querySelectorAll(".gtm-ph") : [ph];
    for (var i = 0; i < l.length; i++) mountOne(l[i]);
    settle(g);
  }

  var io = null;
  function watch(ph) {
    if (ph.__gtmWatched) return; ph.__gtmWatched = true;
    if (ph.classList.contains("gtm-cand")) ph.classList.add("gtm-pend");   // script is here: hide the plain link while it is being looked up
    if (io) io.observe(ph); else mount(ph);
  }
  function scan(root) {
    if (!root || !root.querySelectorAll) return;
    if (root.matches && root.matches(".gtm-ph")) watch(root);
    var l = root.querySelectorAll(".gtm-ph"); for (var i = 0; i < l.length; i++) watch(l[i]);
  }

  var cssDone = false;
  function injectCss() {
    if (cssDone || document.getElementById("gt-media-css")) { cssDone = true; return; } cssDone = true;
    var s = document.createElement("style"); s.id = "gt-media-css";
    s.textContent = ".gtm-bar{display:flex;align-items:center;gap:10px;max-width:560px;margin:2px 0 8px}.gtm-bar.gtm-compact{max-width:320px}.gtm-seek{flex:1 1 auto;min-width:0;height:28px;margin:0;accent-color:currentColor;cursor:pointer}.gtm-time{font:600 12px/1 ui-monospace,SFMono-Regular,Menlo,monospace;font-variant-numeric:tabular-nums;white-space:nowrap;opacity:.8}" +
      ".gtm-hide-text .gtm-vid-item .gtm-text{display:none!important}.gtm-textbtn{position:fixed;left:12px;bottom:12px;z-index:99990;font:600 12px/1.2 system-ui,-apple-system,sans-serif;padding:8px 12px;border-radius:999px;border:1px solid #3a4148;background:#15181b;color:#eef0f2;cursor:pointer;box-shadow:0 4px 18px rgba(0,0,0,.35);opacity:.92}.gtm-textbtn:hover,.gtm-textbtn:focus-visible{opacity:1}" +
      ".gtm{margin:6px 0 2px}.gtm-plainlink{margin:2px 0}" +
      ".gtm-link{display:inline-flex;gap:4px;align-items:center;font:600 12.5px/1.3 system-ui,-apple-system,sans-serif;color:inherit;text-decoration:underline;cursor:pointer;opacity:.85}.gtm-link:hover,.gtm-link:focus-visible{opacity:1}.gtm-ext{font-weight:400;opacity:.7}" +
      ".gtm-ph{box-sizing:border-box;width:100%;max-width:560px;aspect-ratio:16/9;margin:6px 0;border:1px solid rgba(128,128,128,.4);border-radius:8px;background:rgba(128,128,128,.08);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;overflow:hidden;text-align:center;padding:8px}" +
      ".gtm-ph-label{font:600 12px/1 system-ui,-apple-system,sans-serif;opacity:.65;letter-spacing:.04em;text-transform:uppercase}" +
      ".gtm-ph.gtm-compact{max-width:320px}" +
      ".gtm-ph.gtm-on{display:block;padding:0;border:0;background:#000;max-height:80vh}" +
      ".gtm-ph.gtm-onframe{aspect-ratio:auto;max-height:none;background:transparent}" +
      ".gtm-ph.gtm-plain{display:block;aspect-ratio:auto;max-height:none;border:0;background:none;padding:0;text-align:left;overflow:visible}.gtm-plain .gtm-ph-label{display:none}" +
      ".gtm-ph video{display:block;width:100%;height:100%;object-fit:contain;background:#000}" +
      ".gtm-yt{position:relative;display:block;width:100%;height:100%;padding:0;border:0;background:#000;cursor:pointer;color:#fff}.gtm-yt img{display:block;width:100%;height:100%;object-fit:cover}" +
      ".gtm-yt-glyph{position:absolute;left:50%;top:50%;width:64px;height:44px;margin:-22px 0 0 -32px;border-radius:12px;background:rgba(0,0,0,.75);display:flex;align-items:center;justify-content:center;font-size:22px;line-height:1}" +
      ".gtm-yt:hover .gtm-yt-glyph,.gtm-yt:focus-visible .gtm-yt-glyph{background:#e00}.gtm-yt:focus-visible{outline:3px solid #4da3ff;outline-offset:-3px}" +
      ".gtm-fr{display:block;border:0;width:100%;max-width:100%;background:#000}.gtm-fr-yt{height:100%}.gtm-fr-tg{min-height:300px;background:transparent}.gtm-fr-rd,.gtm-fr-tt{background:transparent}" +
      ".gtm-ph.gtm-cand{display:block;aspect-ratio:auto;min-height:2px;max-height:none;margin:2px 0;border:0;background:none;padding:0;text-align:left;overflow:visible}.gtm-cand .gtm-ph-label{display:none}.gtm-cand.gtm-pend>*{display:none}.gtm-gone{display:none!important}" +
      ".gtm-links{font:600 12.5px/1.3 system-ui,-apple-system,sans-serif;margin:4px 0;opacity:.85}.gtm-links[hidden]{display:none}" +
      ".gtm-err{font:13px/1.4 system-ui,sans-serif;margin:6px 0;opacity:.85;color:inherit}.gtm-err a{color:inherit}" +
      "@media (prefers-reduced-motion:reduce){.gtm-ph,.gtm-ph *{transition:none!important;animation:none!important;scroll-behavior:auto!important}}";
    document.head.appendChild(s);
  }

  function init() {
    if (!document.querySelectorAll || typeof document.addEventListener !== "function") return;
    if (typeof IntersectionObserver === "function") {
      io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) mount(e.target); }); }, { rootMargin: ROOT_MARGIN });
    }
    // the reader presses play on a YouTube thumbnail
    document.addEventListener("click", function (e) {
      var b = e.target && e.target.closest ? e.target.closest(".gtm-yt") : null;
      if (!b) return;
      e.preventDefault(); e.stopPropagation(); activateYoutube(b);
    }, true);
    // video state: .gtm-live while playing; one video at a time (media events do not bubble, so listen while capturing)
    var on = function (type, fn) { document.addEventListener(type, function (e) { var t = e.target; if (t && t.tagName === "VIDEO") fn(t, t.closest ? t.closest(".gtm-ph") : null); }, true); };
    var start = function (v, ph) { pauseOthers(v); setLive(ph, true); };
    on("play", start); on("playing", start);
    var stop = function (v, ph) { setLive(ph, false); };
    on("pause", stop); on("ended", stop);
    on("error", function (v, ph) { if (ph && ph.__gtm) { if (ph.getAttribute("data-gtm-kind") === "link") die(ph); else errMsg(ph, ph.getAttribute("data-gtm-open")); } });
    // a click inside a cross-origin post frame moves focus into it (window blur, activeElement = the iframe): that is the reader using it, so hold list repaints until they click back out
    if (typeof window.addEventListener === "function") {
      window.addEventListener("blur", function () { setTimeout(function () { var a = document.activeElement, ph = a && a.tagName === "IFRAME" && a.closest ? a.closest(".gtm-onframe") : null; if (ph) setLive(ph, true); }, 0); });
      window.addEventListener("focus", function () { [].forEach.call(document.querySelectorAll(".gtm-onframe.gtm-live"), function (ph) { setLive(ph, false); }); });
    }
    // Telegram tells its frame's height with a postMessage {event:"resize", height}; only the frame it came from is resized
    if (typeof window.addEventListener === "function") window.addEventListener("message", function (e) {
      var d = e.data; if (typeof d === "string") { try { d = JSON.parse(d); } catch (err) { return; } }
      if (!d || d.event !== "resize" || !(d.height > 0)) return;
      var fs = document.querySelectorAll("iframe.gtm-fr-tg");
      for (var i = 0; i < fs.length; i++) if (fs[i].contentWindow && fs[i].contentWindow === e.source) fs[i].style.height = Math.min(Math.round(d.height), 2400) + "px";
    });
    scan(document);
    if (typeof MutationObserver === "function" && document.documentElement) {
      new MutationObserver(function (recs) {
        for (var i = 0; i < recs.length; i++) { var a = recs[i].addedNodes; for (var j = 0; j < a.length; j++) if (a[j].nodeType === 1) scan(a[j]); }
      }).observe(document.documentElement, { childList: true, subtree: true });
    }
  }

  // ---- video-only posts (1.13.0): Telegram and X posts are often in another language, so a post that has a video can show just the video ----
  // Themes mark the post's text element with GTMedia.textClass(item) and its container with GTMedia.itemClass(item). One setting
  // (localStorage gt.media.hideText, default hidden) hides the marked text on every theme at once through a body class, no repaint;
  // a small toggle in the corner of the page brings the text back. Items without a video, and every other source, are never touched.
  var POST_HOST = /^https?:\/\/(?:www\.|mobile\.)?(?:x\.com|twitter\.com|t\.me)\//i;
  // 1.16.0: the post's words are hidden only while they are in another language and have no English translation yet. The translation
  // job (every 5 minutes) puts the English in `title`/`summary` and sets `translated`; items with no `lang` (map pins carry the
  // curator's English title) and English items always show their words.
  M.foreignText = function (item) {
    if (!item || typeof item !== "object") return false;
    var l = String(item.lang || "").toLowerCase();
    return !!l && l !== "en" && l.slice(0, 3) !== "en-" && !item.translated;
  };
  // 1.16.0: plain-text label for a machine-translated item, "Translated from Russian"; "" when the item is not translated.
  // Returns escaped text, safe to put in HTML. The language comes from translated.from, else lang, else the label has no language.
  M.translatedLabel = function (item) {
    if (!item || typeof item !== "object" || !item.translated) return "";
    var code = (typeof item.translated === "object" && item.translated.from) || item.lang || "";
    code = String(code).slice(0, 12);
    if (!/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?$/.test(code)) return "Translated to English";
    var name = code;
    try { if (typeof Intl !== "undefined" && Intl.DisplayNames) name = new Intl.DisplayNames(["en"], { type: "language" }).of(code) || code; } catch (e) { name = code; }
    return "Translated from " + esc(name);
  };
  M.isPost = function (item) {
    if (!item || typeof item !== "object" || !M.has(item)) return false;
    if (!M.foreignText(item)) return false;
    var k = String(item.kind || item.type || item.src || item.source_kind || "").toLowerCase();
    if (k === "telegram" || k === "tg" || k === "x" || k === "twitter") return true;
    var u = [item.url, item.link, item.href, item.permalink].filter(function (v) { return typeof v === "string"; });
    for (var i = 0; i < u.length; i++) if (POST_HOST.test(u[i])) return true;
    return false;
  };
  M.itemClass = function (item) { return M.isPost(item) ? " gtm-vid-item" : ""; };
  M.textClass = function (item) { return M.isPost(item) ? " gtm-text" : ""; };
  M.hideText = function () { try { return window.localStorage.getItem("gt.media.hideText") !== "0"; } catch (e) { return true; } };
  M.setHideText = function (on) { try { window.localStorage.setItem("gt.media.hideText", on ? "1" : "0"); } catch (e) { /* private mode */ } applyPref(); };
  function applyPref() {
    if (!document.body) return;
    var on = M.hideText();
    document.body.classList.toggle("gtm-hide-text", on);
    var b = document.getElementById("gtm-textbtn");
    if (!on) reviveTg();
    if (b) { b.setAttribute("aria-pressed", on ? "true" : "false"); b.textContent = on ? "Untranslated foreign text is hidden. Show it" : "Foreign text is shown. Hide it when untranslated"; }
  }
  function textToggle() {
    var has = !!document.querySelector(".gtm-vid-item"), b = document.getElementById("gtm-textbtn");
    if (has && !b) {
      injectCss();
      b = document.createElement("button"); b.type = "button"; b.id = "gtm-textbtn"; b.className = "gtm-textbtn";
      b.addEventListener("click", function () { M.setHideText(!M.hideText()); });
      document.body.appendChild(b); applyPref();
    } else if (!has && b) b.remove();
  }
  M.logic.isPost = M.isPost;
  M.logic.translatedLabel = M.translatedLabel;
  (function wirePref() {
    function go() { if (!document.body || typeof MutationObserver === "undefined") return; applyPref(); var t = null; new MutationObserver(function () { clearTimeout(t); t = setTimeout(textToggle, 200); }).observe(document.body, { childList: true, subtree: true }); textToggle(); }
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
  })();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
