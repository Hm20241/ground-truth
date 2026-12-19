// Ground Truth read-aloud (1.9.0). A "Listen" button on every section of every theme, spoken by the browser's own
// voices: free, runs on the device, nothing is sent anywhere. window.GTSay = { speech, sectionText, listen }.
// Page set-up is at the bottom: it recognises the Classic, Atlas, Dispatch and Floor pages and watches them for sections.
(function () {
  "use strict";
  var G = window.GTSay = {};
  function escH(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  var SP = G.speech = { supported: !!(window.speechSynthesis && window.SpeechSynthesisUtterance), current: null };
  // ---- speech: the browser's own voices. Free, runs on the device, sends nothing anywhere ----
  var NOVELTY = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Deranged|Good News|Hysterical|Jester|Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox|Fred|Junior|Kathy|Ralph|Princess|Eddy|Flo|Grandma|Grandpa|Reed|Rocko|Sandy|Shelley)\b/;
  var PREFER = ["Ava", "Zoe", "Evan", "Nathan", "Allison", "Samantha", "Serena", "Daniel", "Tom", "Jenny", "Aria", "Guy", "Andrew", "Emma", "Brian", "Google US English", "Google UK English"];
  function lsGet(k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { window.localStorage.setItem(k, v); } catch (e) { /* private mode */ } }
  function score(v) {
    var n = v.name || "", sc = 0;
    if (NOVELTY.test(n)) return -100;
    if (!/^en/i.test(v.lang || "")) return -50;
    if (/en[-_]US/i.test(v.lang)) sc += 6; else if (/en[-_](GB|AU|CA|IE)/i.test(v.lang)) sc += 3;
    if (/premium/i.test(n)) sc += 40; else if (/enhanced/i.test(n)) sc += 30;
    if (/natural|neural|online/i.test(n)) sc += 35;
    if (/siri/i.test(n)) sc += 25;
    for (var i = 0; i < PREFER.length; i++) if (n.indexOf(PREFER[i]) === 0 || n.indexOf(" " + PREFER[i]) >= 0) { sc += 12 - Math.min(i, 11) * 0.5; break; }
    if (v.localService === false) sc += 4;
    return sc;
  }
  SP.voices = function () {
    if (!SP.supported) return [];
    return window.speechSynthesis.getVoices().filter(function (v) { return /^en/i.test(v.lang || "") && !NOVELTY.test(v.name || ""); })
      .sort(function (a, b) { return score(b) - score(a) || String(a.name).localeCompare(b.name); });
  };
  SP.pick = function () {
    var list = SP.voices(), want = lsGet("gt.say.voice");
    for (var i = 0; i < list.length; i++) if (want && list[i].voiceURI === want) return list[i];
    return list[0] || null;
  };
  SP.setVoice = function (uri) { lsSet("gt.say.voice", uri || ""); };
  SP.rate = function () { var r = parseFloat(lsGet("gt.say.rate")); return isFinite(r) && r >= 0.7 && r <= 1.5 ? r : 0.97; };
  SP.setRate = function (r) { lsSet("gt.say.rate", String(r)); };
  SP.isPremium = function () { var v = SP.pick(); return !!(v && /premium|enhanced|natural|neural|siri/i.test(v.name)); };
  // make written figures sound like speech
  SP.clean = function (t) {
    t = String(t == null ? "" : t);
    t = t.replace(/[▲▼▬◆●✓⚿✕→←↑↓•·]/g, " ").replace(/ /g, " ");
    t = t.replace(/\$\s?([\d,.]+)\s?(trillion|billion|million|thousand)\b/gi, "$1 $2 dollars");
    t = t.replace(/\$\s?([\d,.]+)\s?(T|B|M|K)\b/g, function (m, n, u) { return n + " " + ({ T: "trillion", B: "billion", M: "million", K: "thousand" })[u] + " dollars"; });
    t = t.replace(/\$\s?([\d,.]+)/g, "$1 dollars");
    t = t.replace(/(^|[\s(])\+(?=\d)/g, "$1plus ").replace(/(^|[\s(])[-−–](?=\d)/g, "$1minus ");
    t = t.replace(/(\d)\s?%/g, "$1 percent").replace(/(\d)\s?bps?\b/gi, "$1 basis points").replace(/\bbps?\b/gi, "basis points");
    t = t.replace(/\bS&P\b/g, "S and P").replace(/&/g, " and ").replace(/\bvs\.?\s/gi, "versus ").replace(/\by\/y\b|\bYoY\b/gi, "year over year").replace(/\bm\/m\b|\bMoM\b/gi, "month over month");
    t = t.replace(/\b(\d+)\s?h\b/g, "$1 hours").replace(/\b(\d+)\s?min\b/g, "$1 minutes");
    t = t.replace(/\b(\d{1,2})Y\b/g, "$1 year").replace(/\bUSD\b/g, "U S dollar").replace(/\bn\/a\b/gi, "not available");
    t = t.replace(/\s*[|\/]\s*/g, ", ").replace(/\s+/g, " ").replace(/\s+([.,;:!?])/g, "$1").trim();
    return t;
  };
  // sentence-sized pieces: long utterances stall in some browsers, and short ones breathe more naturally
  SP.chunks = function (text) {
    var parts = SP.clean(text).match(/.+?(?:[.!?;]+(?=\s|$)|$)/g) || [], out = [], cur = "";
    parts.forEach(function (p) {
      p = p.trim(); if (!p) return;
      while (p.length > 230) { var i = p.lastIndexOf(",", 200); if (i < 60) i = p.lastIndexOf(" ", 200); if (i < 20) i = 200; if (cur) { out.push(cur); cur = ""; } out.push(p.slice(0, i + 1).trim()); p = p.slice(i + 1).trim(); }
      if (cur && (cur + " " + p).length > 170) { out.push(cur); cur = p; } else cur = cur ? cur + " " + p : p;
    });
    if (cur) out.push(cur);
    return out;
  };
  var spSubs = [];
  SP.on = function (cb) { spSubs.push(cb); return function () { spSubs = spSubs.filter(function (x) { return x !== cb; }); }; };
  function spNotify() { spSubs.forEach(function (cb) { try { cb(SP.current); } catch (e) { console.error("econ speech", e); } }); }
  SP.stop = function () {
    var had = SP.current; SP.current = null; SP.token = (SP.token || 0) + 1;
    if (SP.supported) { try { window.speechSynthesis.cancel(); } catch (e) { /* ignore */ } }
    if (SP._keep) { clearInterval(SP._keep); SP._keep = null; }
    if (had) spNotify();
  };
  // speak(id, text): the same id again stops it (a toggle)
  SP.speak = function (id, text, title) {
    if (!SP.supported) return false;
    SP._text = text;
    if (SP.current === id) { SP.stop(); return false; }
    SP.stop();
    var chunks = SP.chunks(text); if (!chunks.length) return false;
    var tok = SP.token, voice = SP.pick(), i = 0, ss = window.speechSynthesis;
    SP.current = id; SP.title = title || ""; spNotify();
    function next() {
      if (tok !== SP.token) return;
      if (i >= chunks.length) { SP.stop(); return; }
      var u = new window.SpeechSynthesisUtterance(chunks[i++]);
      if (voice) { u.voice = voice; u.lang = voice.lang; } else u.lang = "en-US";
      u.rate = SP.rate(); u.pitch = 1; u.volume = 1;
      u.onend = function () { setTimeout(next, 120); };
      u.onerror = function (e) { if (e && (e.error === "canceled" || e.error === "interrupted")) return; SP.stop(); };
      ss.speak(u);
    }
    // Chrome pauses long speech after ~15 s; a periodic nudge keeps remote voices going
    SP._keep = setInterval(function () { if (ss.speaking && !ss.paused) { ss.pause(); ss.resume(); } }, 10000);
    next();
    return true;
  };
  if (SP.supported) {
    window.addEventListener("pagehide", function () { SP.stop(); });
    document.addEventListener("visibilitychange", function () { if (document.hidden && SP.current && /^auto:/.test(String(SP.current))) SP.stop(); });
  }

  // ---- what a section reads out: headings, paragraphs, list items and the first rows of tables ----
  var SKIP = "script,style,svg,canvas,nav,button,select,input,textarea,.gt-say,.gt-voice,[aria-hidden=true],[hidden],.ec-spark,.spark";
  var BLOCK = { DIV: 1, P: 1, LI: 1, UL: 1, OL: 1, SECTION: 1, ARTICLE: 1, ASIDE: 1, HEADER: 1, FOOTER: 1, H1: 1, H2: 1, H3: 1, H4: 1, H5: 1, H6: 1, TABLE: 1, DL: 1, DT: 1, DD: 1, FIGURE: 1, FIGCAPTION: 1, BR: 1, MAIN: 1, FORM: 1, DETAILS: 1 };
  function tidy(t) { return String(t || "").replace(/\s+/g, " ").trim(); }
  function cellText(c) { var t = tidy(c.textContent); return /^[–—-]$/.test(t) ? "" : t; }
  function tableSay(tb) {
    var rows = [].slice.call(tb.querySelectorAll("tbody tr")); if (!rows.length) rows = [].slice.call(tb.querySelectorAll("tr")).slice(1);
    var out = [], max = 12;
    rows.slice(0, max).forEach(function (r) {
      var cs = [].slice.call(r.children).map(cellText).filter(Boolean); if (!cs.length) return;
      out.push(cs.length > 1 ? cs[0] + ": " + cs.slice(1).join(", ") + "." : cs[0] + ".");
    });
    if (rows.length > max) out.push("And " + (rows.length - max) + " more rows in the table.");
    return out;
  }
  G.sectionText = function (el, maxChars) {
    var out = [], buf = "", total = 0; maxChars = maxChars || 5200;
    function flush(head) { var t = tidy(buf); buf = ""; if (!/[A-Za-z0-9]/.test(t)) return; if (!/[.!?:;]$/.test(t)) t += "."; out.push(t); }
    function walk(n) {
      if (n.nodeType === 3) { buf += n.nodeValue; return; }
      if (n.nodeType !== 1) return;
      if (n.matches(SKIP)) return;
      if (n.tagName === "DETAILS" && !n.open) return;
      if (n.tagName === "TABLE") { flush(); tableSay(n).forEach(function (t) { out.push(t); }); return; }
      var blk = !!BLOCK[n.tagName], head = /^H[1-6]$/.test(n.tagName);
      if (blk) flush(); else buf += " ";
      for (var c = n.firstChild; c; c = c.nextSibling) walk(c);
      if (blk) flush(head); else buf += " ";
    }
    walk(el); flush();
    var res = [];
    for (var i = 0; i < out.length; i++) { total += out[i].length; if (total > maxChars) { res.push("That is the start of this section; the rest is on screen."); break; } res.push(out[i]); }
    return res.join(" ");
  };


  // ---- listen(host, cfg): cfg = { sections: "css", headings: "h2,h3", exclude: "css", panels: [{ sel, title(el) }] }
  // A section is an element matching cfg.sections; its heading is the first heading that belongs to it (not to a section inside it).
  var LS = G.listen = function (host, cfg) {
    if (!host || !SP.supported) return function () {};
    injectCss();
    var timer = null, id = "L" + (++LS.n), heads = cfg.headings || "h2,h3";
    function headingOf(el) {
      var hs = el.querySelectorAll(heads);
      for (var i = 0; i < hs.length; i++) { var h = hs[i]; if (h.closest(".gt-say-bar")) continue; if (h.closest(cfg.sections) === el) return h; }
      return null;
    }
    function title(h) { var c = h.cloneNode(true); [].slice.call(c.querySelectorAll(".gt-say,small")).forEach(function (x) { x.remove(); }); return tidy(c.textContent); }
    function mk(key, name, getText) {
      var b = document.createElement("button"); b.type = "button"; b.className = "gt-say"; b.setAttribute("aria-pressed", "false");
      b.setAttribute("data-say-key", key); b.setAttribute("aria-label", "Listen to " + name);
      b.innerHTML = '<i aria-hidden="true">▶</i> Listen';
      b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); SP.speak(key, getText(), name); });
      return b;
    }
    function attach() {
      [].slice.call(host.querySelectorAll(cfg.sections)).forEach(function (el, idx) {
        if (cfg.exclude && el.matches(cfg.exclude)) return;
        var h = headingOf(el); if (!h || h.querySelector(".gt-say")) return;
        var name = title(h); if (!name) return;
        h.appendChild(mk(id + ":" + (el.id || h.id || name + idx), name, function () { return G.sectionText(el); }));
      });
      (cfg.panels || []).forEach(function (p) {
        [].slice.call(host.querySelectorAll(p.sel)).forEach(function (el) {
          if (el.querySelector(":scope > .gt-say-bar")) return;
          var name = p.title(el) || "this page", bar = document.createElement("div"); bar.className = "gt-say-bar";
          bar.appendChild(mk(id + ":" + (el.id || name), name, function () { return name + ". " + G.sectionText(el); }));
          el.insertBefore(bar, el.firstChild);
        });
      });
      paintBtns();
    }
    function paintBtns() {
      [].slice.call(host.querySelectorAll(".gt-say")).forEach(function (b) {
        var on = b.getAttribute("data-say-key") === SP.current;
        b.setAttribute("aria-pressed", on ? "true" : "false");
        b.innerHTML = on ? '<i aria-hidden="true">■</i> Stop' : '<i aria-hidden="true">▶</i> Listen';
      });
    }
    var offSp = SP.on(paintBtns);
    var mo = new MutationObserver(function (muts) {
      var real = muts.some(function (m) { return [].some.call(m.addedNodes, function (n) { return !(n.nodeType === 1 && (n.classList.contains("gt-say") || n.classList.contains("gt-say-bar"))); }); });
      if (!real) return; clearTimeout(timer); timer = setTimeout(attach, 350);
    });
    mo.observe(host, { childList: true, subtree: true });
    attach();
    return function () { clearTimeout(timer); mo.disconnect(); offSp(); [].slice.call(host.querySelectorAll(".gt-say,.gt-say-bar")).forEach(function (b) { b.remove(); }); };
  };
  LS.n = 0;

  // ---- the small player that appears while something is being read: stop, speed, voice ----
  var player = null;
  function ensurePlayer() {
    if (player) return player;
    player = document.createElement("div"); player.className = "gt-player"; player.setAttribute("role", "region"); player.setAttribute("aria-label", "Read-aloud controls"); player.hidden = true;
    player.innerHTML = '<div class="gt-p-row"><span class="gt-p-now" aria-live="polite"></span><button type="button" class="gt-p-stop">■ Stop</button></div>' +
      '<div class="gt-p-row"><label>Speed <select data-gt-rate><option value="0.85">Slow</option><option value="0.97">Normal</option><option value="1.12">Quick</option><option value="1.3">Fast</option></select></label>' +
      '<label>Voice <select data-gt-voice></select></label></div><p class="gt-p-tip" data-gt-tip></p>';
    document.body.appendChild(player);
    var vs = player.querySelector("[data-gt-voice]"), rs = player.querySelector("[data-gt-rate]"), tip = player.querySelector("[data-gt-tip]");
    player.querySelector(".gt-p-stop").addEventListener("click", function () { SP.stop(); });
    function fill() {
      var list = SP.voices(), cur = SP.pick();
      vs.innerHTML = list.map(function (v) { return '<option value="' + escH(v.voiceURI) + '"' + (cur && cur.voiceURI === v.voiceURI ? " selected" : "") + ">" + escH(v.name) + " (" + escH(v.lang) + ")</option>"; }).join("") || "<option>Default</option>";
      tip.textContent = SP.isPremium() ? "" : "For a more natural voice, add a free Premium or Enhanced one. On a Mac: System Settings, Accessibility, Spoken Content, System Voice, Manage Voices (try Ava or Evan). It then shows up here.";
    }
    fill();
    try { window.speechSynthesis.addEventListener("voiceschanged", fill); } catch (e) { /* older browsers */ }
    vs.addEventListener("change", function () { SP.setVoice(vs.value); if (SP.current) SP.restart(); });
    var r = SP.rate(); rs.value = ["0.85", "0.97", "1.12", "1.3"].reduce(function (a, b) { return Math.abs(b - r) < Math.abs(a - r) ? b : a; });
    rs.addEventListener("change", function () { SP.setRate(parseFloat(rs.value)); if (SP.current) SP.restart(); });
    return player;
  }
  // re-start the current reading with the new voice or speed (the id and text were kept)
  SP.restart = function () { var id = SP.current, t = SP._text, ti = SP.title; if (!id || !t) return; SP.stop(); SP.speak(id, t, ti); };
  SP.on(function (cur) {
    if (!SP.supported) return;
    var p = ensurePlayer(); p.hidden = !cur;
    p.querySelector(".gt-p-now").textContent = cur ? "Reading: " + (SP.title || "") : "";
  });

  var cssDone = false;
  function injectCss() {
    if (cssDone || document.getElementById("gt-say-css")) { cssDone = true; return; } cssDone = true;
    var s = document.createElement("style"); s.id = "gt-say-css";
    s.textContent = ".gt-say{font:600 12px/1 system-ui,-apple-system,sans-serif;letter-spacing:.02em;text-transform:none;margin-left:12px;padding:6px 11px;border-radius:999px;border:1px solid currentColor;background:transparent;color:inherit;opacity:.72;cursor:pointer;vertical-align:middle;white-space:nowrap}" +
      ".gt-say:hover,.gt-say:focus-visible{opacity:1}.gt-say[aria-pressed=true]{opacity:1;box-shadow:0 0 0 2px currentColor inset}.gt-say i{font-style:normal;font-size:10px}" +
      ".gt-say-bar{margin:0 0 8px}.gt-say-bar .gt-say{margin-left:0}" +
      ".gt-player{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:99999;width:min(520px,calc(100vw - 20px));background:#15181b;color:#eef0f2;border:1px solid #3a4148;border-radius:12px;padding:10px 12px;font:13px/1.4 system-ui,-apple-system,sans-serif;box-shadow:0 6px 28px rgba(0,0,0,.45)}" +
      ".gt-player[hidden]{display:none}.gt-p-row{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;justify-content:space-between;margin:2px 0}.gt-p-now{font-weight:600;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1 1 200px}" +
      ".gt-player label{display:inline-flex;gap:6px;align-items:center}.gt-player select{font:inherit;max-width:210px;background:#20252a;color:#eef0f2;border:1px solid #3a4148;border-radius:6px;padding:3px 6px}" +
      ".gt-p-stop{font:600 13px system-ui,sans-serif;background:#f2b33d;color:#15181b;border:0;border-radius:8px;padding:7px 14px;cursor:pointer}.gt-p-tip{margin:6px 0 0;opacity:.7;font-size:12px}.gt-p-tip:empty{display:none}";
    document.head.appendChild(s);
  }

  // ---- which sections each page has ----
  function start() {
    if (!SP.supported) return;
    var body = document.body, cfg = null, host = body;
    if (document.getElementById("v-home")) cfg = { sections: "section,aside,article.th-block", headings: "h2,h3", exclude: ".tick,.view,.sheet" };         // Dispatch
    else if (document.getElementById("pA")) cfg = { sections: "section.panel,section.ef-p", headings: "h2", exclude: "#pMap,#strip" };                         // Floor
    else if (document.getElementById("sheet")) cfg = { sections: ".sec", headings: "h2" };                                                       // Atlas
    else if (document.getElementById("tabs") && document.getElementById("panel")) {                                                              // Classic
      cfg = { sections: ".gtec-card,#panel section", headings: "h4,h3,h2",
        panels: [{ sel: "#panel > .tabbody", title: function (el) { var b = document.querySelector('#tabs [data-tab="' + String(el.id).replace(/^tab-/, "") + '"]'); return b ? tidy(b.textContent) : ""; } }] };
    }
    if (cfg) LS(host, cfg);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
