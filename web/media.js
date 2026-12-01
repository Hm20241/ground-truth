// Ground Truth video attachments (1.11.0). Any feed item can carry `media`: a list of
//   { type: "video", kind: "file" | "youtube" | "link", url, id?, mime?, title?, source? }
// kind "file"    : url is a directly playable video file (mp4, webm, mov, or HLS m3u8 where the browser can play it)
// kind "youtube" : id is the 11-character video id (url optional); plays in a youtube-nocookie.com frame
// kind "link"    : a video that lives on a page we cannot embed (X, Reddit, Telegram, TikTok...): a "Watch on <host>" link
// Privacy: nothing from the video's host is requested until the reader clicks. No poster images, no preloading.
// Themes only call GTMedia.html(item) where they draw an item; this file wires the clicks for the whole page by itself.
//   GTMedia.html(item, opts)   -> html string ("" when the item has no usable video). opts: { compact: true } for a one-line button
//   GTMedia.list(item)         -> the cleaned media list (invalid entries dropped, kind inferred)
//   GTMedia.has(item)          -> true when the item has at least one usable video
// Pure helpers (no DOM) are on GTMedia.logic for tests.
(function () {
  "use strict";
  var M = window.GTMedia = {};
  var FILE_RE = /\.(mp4|m4v|webm|mov|ogv)(\?|#|$)/i, HLS_RE = /\.m3u8(\?|#|$)/i, YT_ID = /^[A-Za-z0-9_-]{11}$/;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function safeUrl(u) { u = String(u || "").trim(); return /^https?:\/\//i.test(u) ? u : ""; }
  function host(u) { var m = /^https?:\/\/(?:[^\/?#@]*@)?([^\/?#:]+)/i.exec(u || ""); return m ? m[1].replace(/^www\./i, "") : ""; }
  // Only a youtube.com / youtube-nocookie.com / youtu.be address counts (the host is anchored, so "evil.com/?u=youtube.com/watch?v=..."
  // does not), and the id must be exactly 11 characters: a longer or shorter one is not an id.
  var YT_A = /^https?:\/\/(?:www\.|m\.|music\.)?(?:youtube\.com|youtube-nocookie\.com)\/(?:watch\/?\?(?:[^#]*&)?v=|embed\/|shorts\/|live\/|v\/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/i;
  var YT_B = /^https?:\/\/(?:www\.)?youtu\.be\/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/i;
  function ytId(u) { u = String(u || "").trim(); var m = YT_A.exec(u) || YT_B.exec(u); return m ? m[1] : ""; }
  function str(x) { return typeof x === "string" ? x : ""; }
  function isFile(url, mime) { return FILE_RE.test(url) || HLS_RE.test(url) || /^video\//i.test(mime) || /mpegurl/i.test(mime); }
  // one raw entry -> a clean one, or null
  function clean(m) {
    if (!m || typeof m !== "object") return null;
    if (m.type && m.type !== "video") return null;
    var url = safeUrl(m.url), kind = m.kind, id = str(m.id).trim(), mime = str(m.mime), title = str(m.title), source = str(m.source);
    if (kind !== "file" && kind !== "youtube" && kind !== "link") kind = id || ytId(url) ? "youtube" : isFile(url, mime) ? "file" : "link";
    if (kind === "youtube") { id = YT_ID.test(id) ? id : ytId(url); if (!id) return url ? { type: "video", kind: "link", url: url, title: title, source: source || host(url) } : null; return { type: "video", kind: "youtube", id: id, url: url || "https://www.youtube.com/watch?v=" + id, title: title, source: source || "YouTube" }; }
    if (!url) return null;
    if (kind === "file") return { type: "video", kind: "file", url: url, mime: mime, title: title, source: source || host(url) };
    return { type: "video", kind: "link", url: url, title: title, source: source || host(url) };
  }
  M.list = function (item) {
    var raw = item && item.media; if (!Array.isArray(raw)) return [];
    var out = [], seen = {};
    raw.forEach(function (r) { var c = clean(r); if (!c) return; var k = c.kind + "|" + (c.id || c.url); if (seen[k]) return; seen[k] = 1; out.push(c); });
    return out.slice(0, 4);
  };
  M.has = function (item) { return M.list(item).length > 0; };
  M.logic = { clean: clean, ytId: ytId, host: host, safeUrl: safeUrl, esc: esc };

  function one(m, compact) {
    var label = m.title ? m.title : "Video", src = m.source ? " from " + m.source : "";
    if (m.kind === "link")
      return '<a class="gtm-link" href="' + esc(m.url) + '" target="_blank" rel="noopener noreferrer"><span aria-hidden="true">▶</span> Watch video' + esc(src) + (m.title ? ": " + esc(m.title) : "") + ' <span class="gtm-ext">(opens in a new tab)</span></a>';
    return '<button type="button" class="gtm-play' + (compact ? " gtm-compact" : "") + '" data-gtm-kind="' + m.kind + '"' +
      (m.kind === "youtube" ? ' data-gtm-id="' + esc(m.id) + '"' : ' data-gtm-url="' + esc(m.url) + '" data-gtm-mime="' + esc(m.mime || "") + '"') +
      ' data-gtm-open="' + esc(m.url) + '" aria-label="Play video: ' + esc(label + src) + '"><span aria-hidden="true">▶</span> Play video' + esc(src) + "</button>";
  }
  M.html = function (item, opts) {
    var l = M.list(item); if (!l.length) return "";
    injectCss();
    var compact = !!(opts && opts.compact);
    return '<div class="gtm">' + l.map(function (m) { return one(m, compact); }).join("") + "</div>";
  };

  function fallback(box, openUrl) {
    box.innerHTML = '<p class="gtm-err">This video could not be played here.' + (openUrl ? ' <a href="' + esc(openUrl) + '" target="_blank" rel="noopener noreferrer">Open it at the source</a>' : "") + "</p>";
  }
  function play(btn) {
    var kind = btn.getAttribute("data-gtm-kind"), open = btn.getAttribute("data-gtm-open"), box = document.createElement("div");
    box.className = "gtm-frame";
    if (kind === "youtube") {
      var f = document.createElement("iframe");
      f.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(btn.getAttribute("data-gtm-id")) + "?autoplay=1&rel=0";
      f.title = "Video player"; f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true; f.referrerPolicy = "strict-origin-when-cross-origin";
      f.setAttribute("sandbox", "allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox"); f.loading = "lazy";
      box.appendChild(f);
    } else {
      var url = btn.getAttribute("data-gtm-url"), mime = btn.getAttribute("data-gtm-mime") || "", v = document.createElement("video");
      if (/^http:\/\//i.test(url) && location.protocol === "https:") { fallback(box, open); btn.replaceWith(box); return; }   // an https page may not load an http video (mixed content)
      if ((HLS_RE.test(url) || /mpegurl/i.test(mime)) && !(v.canPlayType && v.canPlayType("application/vnd.apple.mpegurl"))) { fallback(box, open); btn.replaceWith(box); return; }
      v.controls = true; v.autoplay = true; v.playsInline = true; v.preload = "auto"; v.referrerPolicy = "no-referrer"; v.setAttribute("aria-label", "Video");
      v.src = url;
      v.addEventListener("error", function () { fallback(box, open); });
      box.appendChild(v);
    }
    btn.replaceWith(box);
    var inner = box.firstChild; if (inner && inner.focus) { try { inner.focus(); } catch (err) { /* not focusable here */ } }
  }
  document.addEventListener("click", function (e) {
    var b = e.target && e.target.closest ? e.target.closest(".gtm-play") : null;
    if (!b) return;
    e.preventDefault(); e.stopPropagation(); play(b);
  }, true);

  var cssDone = false;
  function injectCss() {
    if (cssDone || document.getElementById("gt-media-css")) { cssDone = true; return; } cssDone = true;
    var s = document.createElement("style"); s.id = "gt-media-css";
    s.textContent = ".gtm{margin:6px 0 2px}.gtm-play,.gtm-link{display:inline-flex;gap:6px;align-items:center;font:600 12.5px/1.2 system-ui,-apple-system,sans-serif;padding:7px 12px;margin:2px 8px 2px 0;border:1px solid currentColor;border-radius:8px;background:transparent;color:inherit;cursor:pointer;text-decoration:none;opacity:.85}" +
      ".gtm-play:hover,.gtm-link:hover,.gtm-play:focus-visible,.gtm-link:focus-visible{opacity:1}.gtm-compact{padding:4px 9px;font-size:12px}.gtm-ext{font-weight:400;opacity:.7}" +
      ".gtm-frame{margin:6px 0;max-width:640px;aspect-ratio:16/9;background:#000;border-radius:8px;overflow:hidden}.gtm-frame video,.gtm-frame iframe{display:block;width:100%;height:100%;border:0;background:#000}" +
      ".gtm-err{font:13px/1.4 system-ui,sans-serif;margin:6px 0;opacity:.85}";
    document.head.appendChild(s);
  }
})();
