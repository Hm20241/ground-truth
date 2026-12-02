/* Ground Truth 1.17.0: shared outage detail (power, mobile networks, websites and cloud, undersea cables).
   One renderer for the Dispatch, Atlas and Floor themes, so the Classic-only blocks exist everywhere. It returns plain
   HTML (classes gto-*), each theme styles it with its own colours. Feeds: power, cellular, websites, cloud, cables
   (the same ones the Classic Outages tab reads). `fmt(ms)` is the theme's own time formatter. */
(() => {
  "use strict";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nf = (n) => Number(n || 0).toLocaleString("en-US");
  const cut = (s, n) => { s = String(s || ""); return s.length > n ? s.slice(0, n).replace(/\s+\S*$/, "") + "…" : s; };
  const safe = (u) => /^https?:\/\//i.test(String(u || ""));
  const badge = (t, c) => `<span class="gto-b gto-${c}">${esc(t)}</span>`;
  const sev = (i) => (i.active ? badge(i.severity === "major" || i.severity === "critical" ? "major" : i.status === "maintenance" || i.kind === "maintenance" ? "maintenance" : i.severity || "active", i.severity === "major" || i.severity === "critical" ? "bad" : "warn") : badge("resolved", "ok"));
  const item = (i, fmt) => {
    const t = esc(cut(i.title, 160)), l = safe(i.url) ? `<a href="${esc(i.url)}" target="_blank" rel="noopener noreferrer">${t}</a>` : t;
    const when = i.ts_ms && fmt ? fmt(i.ts_ms) : "";
    const where = i.where || i.place || "";
    return `<li class="gto-i">${sev(i)} <span class="gto-m">${esc(i.provider || "")}${where ? " · " + esc(cut(where, 60)) : ""}${when ? " · " + esc(when) : ""}</span><br>${l}</li>`;
  };
  const list = (d, fmt, n) => {
    const its = ((d && d.items) || []).slice().sort((a, b) => (b.active - a.active) || (b.ts_ms || 0) - (a.ts_ms || 0)).slice(0, n || 10);
    return its.length ? `<ul class="gto-l">${its.map((i) => item(i, fmt)).join("")}</ul>` : `<p class="gto-n">Nothing reported in this window.</p>`;
  };
  const lede = (d) => (d && d.summary ? `<p class="gto-s">${esc(d.summary)}</p>` : "");
  const note = (d, extra) => `<p class="gto-n">${esc(extra || (d && d.note) || "")}</p>`;
  const wait = (d, what) => `<p class="gto-n">${what} not loaded yet.</p>`;
  const kinds = (d) => {
    const items = (d && d.items) || [], on = items.filter((i) => i.active).length;
    return `<p class="gto-f"><b>${nf(on)}</b> active, <b>${nf(items.length - on)}</b> resolved or ended in the window.</p>`;
  };
  // the board of providers (websites / cloud): who is up, who is degraded
  const board = (d) => {
    const b = (d && d.board) || null; if (!b) return "";
    const rows = (Array.isArray(b) ? b : Object.keys(b).map((k) => Object.assign({ name: k }, typeof b[k] === "object" ? b[k] : { status: b[k] })))
      .filter((r) => r && (r.name || r.provider)).slice(0, 24);
    if (!rows.length) return "";
    return `<p class="gto-board">${rows.map((r) => { const s = String(r.status || r.state || "ok").toLowerCase(), bad = /major|outage|down|critical/.test(s), warn = /minor|degrad|partial|maint/.test(s);
      return `<span class="gto-b gto-${bad ? "bad" : warn ? "warn" : "ok"}">${esc(r.name || r.provider)}</span>`; }).join(" ")}</p>`;
  };
  window.GTOutages = {
    power: (d, fmt) => (d ? lede(d) + kinds(d) + list(d, fmt, 10) + note(d, "US figures cover utilities that report to ODIN only.") : wait(d, "Power data")),
    cellular: (d, fmt) => (d ? lede(d) + list(d, fmt, 8) + note(d) : wait(d, "Mobile network data")),
    online: (w, c, fmt) => (w || c ? (w ? `<h3 class="gto-h">Websites and online services</h3>${lede(w)}${board(w)}${list(w, fmt, 8)}` : "")
      + (c ? `<h3 class="gto-h">AI, cloud and datacenters</h3>${lede(c)}${board(c)}${list(c, fmt, 8)}` : "") : wait(null, "Website and cloud data")),
    cables: (d) => {
      if (!d) return wait(d, "Cable data");
      const f = ((d.geojson || {}).features || []), names = {};
      f.forEach((x) => { const n = (x.properties || {}).name; if (n) names[n] = 1; });
      return `<p class="gto-s"><b>${nf(d.count || f.length)}</b> submarine cables are on the map (${nf(Object.keys(names).length)} named systems). The cable layer shows where they run; this feed carries routes, not live fault reports. Internet routing drops by country are under Internet outages above.</p>`;
    },
  };
})();
