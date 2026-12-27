/* Ground Truth 1.18.0: "Connected events nearby" timeline for a map pin's card (all four themes).
   An event is rarely alone: the pins within 40 km of this one, in the 30 days around it, are listed in time order with the
   pin itself marked, so you can see what led up to it and what followed. Pure data in, HTML out (classes gtr-*).
   GTRelated.forPin(features, id, { when }) - `features` is the events GeoJSON features; `when(ms)` formats a time. */
(() => {
  "use strict";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const km = (a, b) => { const R = 6371, r = Math.PI / 180, dLat = (b[1] - a[1]) * r, dLon = (b[0] - a[0]) * r,
    x = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dLon / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); };
  const DAY = 864e5, MAX_KM = 40, SPAN = 30 * DAY, MAX = 7;
  const cut = (s, n) => { s = String(s || ""); return s.length > n ? s.slice(0, n).replace(/\s+\S*$/, "") + "…" : s; };
  const day = (ms) => new Date(ms).toLocaleDateString("en-US", { day: "numeric", month: "short" });
  function related(features, id) {
    const me = (features || []).find((f) => f.properties && f.properties.id === id);
    if (!me || !me.geometry || me.geometry.type !== "Point" || !me.properties.ts_ms) return null;
    const t0 = me.properties.ts_ms, c0 = me.geometry.coordinates, out = [];
    (features || []).forEach((f) => { const p = f.properties || {};
      if (f === me || p.kind === "overlay" || !f.geometry || f.geometry.type !== "Point" || !p.ts_ms || Math.abs(p.ts_ms - t0) > SPAN) return;
      const d = km(c0, f.geometry.coordinates); if (d <= MAX_KM) out.push({ p, d, t: p.ts_ms }); });
    out.sort((a, b) => a.d - b.d); const near = out.slice(0, MAX - 1);   // the closest ones, then back into time order
    near.push({ p: me.properties, d: 0, t: t0, me: true }); near.sort((a, b) => a.t - b.t);
    return { me, items: near, n: out.length };
  }
  window.GTRelated = {
    related,
    forPin(features, id, opt) {
      const r = related(features, id); if (!r || r.items.length < 2) return "";
      const fmt = (opt && opt.when) || day, vid = (p) => (window.GTMedia && window.GTMedia.has(p) ? ` <span class="gtr-v" title="Has video">▶</span>` : "");
      return `<div class="gtr"><p class="gtr-h">Connected events nearby <span class="gtr-s">within ${MAX_KM} km, 30 days either side</span></p><ol class="gtr-l">`
        + r.items.map((x) => `<li class="gtr-i${x.me ? " gtr-me" : ""}"><span class="gtr-d">${esc(x.p.ts_source === "date" ? day(x.t) : fmt(x.t))}</span> ${x.me ? "<b>This event</b>" : esc(cut(x.p.title, 90))}${x.me ? "" : ` <span class="gtr-k">${x.d < 1 ? "same spot" : Math.round(x.d) + " km"}</span>`}${vid(x.p)}</li>`).join("")
        + `</ol>${r.n > MAX - 1 ? `<p class="gtr-s">${r.n - (MAX - 1)} more nearby not shown.</p>` : ""}</div>`;
    },
  };
})();
