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
  // 1.17.1: tsunami and volcano bulletins, and the German gamma-dose network
  const LV = { warning: ["warning", "bad"], advisory: ["advisory", "warn"], watch: ["watch", "warn"], information: ["information", "ok"] };
  const tsu = (i, fmt) => { const lv = LV[i.level] || [i.level || "bulletin", "ok"], ms = Date.parse(i.issued || "") || 0, t = esc(cut(i.label, 120)), l = safe(i.url) ? `<a href="${esc(i.url)}" target="_blank" rel="noopener noreferrer">${t}</a>` : t;
    return `<li class="gto-i">${badge(lv[0], lv[1])} <span class="gto-m">${esc(i.source || "")}${i.kind === "volcano" ? " · volcano" : ""}${i.region ? " · " + esc(cut(i.region, 60)) : ""}${i.magnitude ? " · M" + esc(i.magnitude) : ""}${ms && fmt ? " · " + esc(fmt(ms)) : ""}</span><br>${l}${i.note ? `<br><span class="gto-m">${esc(cut(String(i.note).replace(/^\*\s*/, ""), 140))}</span>` : ""}</li>`; };
  const tsunami = (d, fmt) => { if (!d) return wait(d, "Tsunami data");
    const b = d.by_level || {}, its = (d.items || []).slice().sort((x, y) => (["warning", "advisory", "watch", "information"].indexOf(x.level) - ["warning", "advisory", "watch", "information"].indexOf(y.level)) || String(y.issued).localeCompare(String(x.issued))).slice(0, 10);
    return `<p class="gto-f"><b>${nf(b.warning)}</b> warnings, <b>${nf(b.advisory)}</b> advisories, <b>${nf(b.watch)}</b> watches, <b>${nf(b.information)}</b> information statements in the last ${nf(d.window_hours)} hours.</p>`
      + (its.length ? `<ul class="gto-l">${its.map((i) => tsu(i, fmt)).join("")}</ul>` : `<p class="gto-n">No bulletins in this window.</p>`) + note(d); };
  const radiation = (d, fmt) => { if (!d) return wait(d, "Radiation data"); const s = d.summary || {}, m = s.max || {}, ms = Date.parse(s.measured_until || "") || 0;
    return `<p class="gto-s">${s.flagged ? badge(nf(s.flagged) + " stations flagged", "bad") : badge("no stations flagged", "ok")} ${s.network_flag ? badge("network-wide rise", "bad") : ""}</p>`
      + `<p class="gto-f">Germany, BfS network: <b>${nf(s.reporting)}</b> of ${nf(s.stations)} stations reporting. Typical level <b>${esc(s.network_median_usv)}</b> µSv/h ${typeof s.network_change_pct === "number" ? ` (${s.network_change_pct > 0 ? "+" : ""}${esc(s.network_change_pct)}% against its own 7-day median)` : ""}.${m.name ? ` Highest: ${esc(cut(m.name, 50))}, <b>${esc(m.value_usv)}</b> µSv/h.` : ""}${ms && fmt ? ` Measured to ${esc(fmt(ms))}.` : ""}</p>` + note(d); };
  // 1.17.2: OFAC sanctions notices and the US terrorism advisory bulletin
  const sanctions = (o, n) => { if (!o && !n) return wait(null, "Sanctions data");
    const its = ((o && o.items) || []).slice().sort((a, b) => String(b.date).localeCompare(String(a.date))).slice(0, 10), bp = (o && o.by_program) || {};
    const prog = Object.keys(bp).sort((a, b) => bp[b] - bp[a]).map((k) => `${esc(k)} ${nf(bp[k])}`).join(", ");
    const nt = n ? (n.active || (n.items || []).length ? `<p class="gto-s">${badge("bulletin in force", "bad")} ${esc(n.level || "")}</p><ul class="gto-l">${(n.items || []).map((i) => `<li class="gto-i">${safe(i.url) ? `<a href="${esc(i.url)}" target="_blank" rel="noopener noreferrer">${esc(cut(i.title || i.label, 160))}</a>` : esc(cut(i.title || i.label, 160))}</li>`).join("")}</ul>` : `<p class="gto-f">${badge("none in force", "ok")} No National Terrorism Advisory System bulletin is active.</p>`) : "";
    return `<h3 class="gto-h">US terrorism advisory</h3>${nt}<h3 class="gto-h">OFAC sanctions notices</h3>` + (o ? `<p class="gto-f"><b>${nf(o.count)}</b> notices in the last ${nf(o.window_days)} days${prog ? ": " + prog : ""}.</p>`
      + (its.length ? `<ul class="gto-l">${its.map((i) => `<li class="gto-i">${badge((i.actions || [])[0] || "notice", "warn")} <span class="gto-m">${esc(i.date)}${(i.programs || []).length ? " · " + esc(i.programs.join(", ")) : ""}</span><br>${safe(i.url) ? `<a href="${esc(i.url)}" target="_blank" rel="noopener noreferrer">${esc(cut(i.title, 160))}</a>` : esc(cut(i.title, 160))}</li>`).join("")}</ul>` : "") : `<p class="gto-n">Sanctions notices not loaded yet.</p>`); };
  // 1.17.3: aircraft emergency codes, listed ships, satellite ship counts
  const squawk = (d, fmt) => { if (!d) return wait(d, "Emergency code data");
    const its = (d.items || []).slice().sort((a, b) => (!!b.current - !!a.current) || String(b.last_seen).localeCompare(String(a.last_seen))).slice(0, 10);
    return `<p class="gto-f"><b>${nf(d.count)}</b> aircraft sending 7500, 7600 or 7700 now; <b>${nf(d.recent)}</b> in the last ${nf(d.memory_hours)} hours.</p>`
      + (its.length ? `<ul class="gto-l">${its.map((i) => { const ms = Date.parse(i.last_seen || "") || 0;
        return `<li class="gto-i">${badge(i.squawk + " " + (i.meaning || ""), i.squawk === "7500" || i.current ? "bad" : "warn")} <span class="gto-m">${i.current ? "sending now" : "seen" + (ms && fmt ? " " + esc(fmt(ms)) : "")}${i.mil ? " · military" : ""}</span><br>${esc([i.flight, i.reg, i.type].filter(Boolean).join(" · "))}${i.op ? ` <span class="gto-m">${esc(cut(i.op, 40))}</span>` : ""}</li>`; }).join("")}</ul>` : `<p class="gto-n">No emergency codes in this window.</p>`)
      + `<p class="gto-n">A squawk is often set by mistake or for seconds. ${d.attribution ? esc(d.attribution) + "." : ""}</p>`; };
  const MARK = { S: "sanctions list", G: "Ukraine GUR list", D: "port-state detention" };
  const listedShips = (sh, vl, fmt) => { if (!sh && !vl) return wait(null, "Ship list data");
    const ls = ((sh && sh.listed) || []).slice().sort((a, b) => (/[SG]/.test(b.marks) - /[SG]/.test(a.marks)) || String(b.ts).localeCompare(String(a.ts))).slice(0, 12);
    return (vl ? `<p class="gto-f">Watch lists hold <b>${nf(vl.vessels)}</b> ships (${Object.keys(vl.by_mark || {}).map((k) => `${nf(vl.by_mark[k])} ${esc(MARK[k] || k)}`).join(", ")}).</p>` : "")
      + (sh ? `<p class="gto-f"><b>${nf((sh.listed || []).length)}</b> of the ships heard right now are on a list.</p>` : "")
      + (ls.length ? `<ul class="gto-l">${ls.map((v) => { const ms = Date.parse(v.ts || "") || 0;
        return `<li class="gto-i">${badge(/[SG]/.test(v.marks) ? "sanctioned or shadow fleet" : "detained", /[SG]/.test(v.marks) ? "bad" : "warn")} <span class="gto-m">${esc(v.cls || "")}${v.flag ? " · " + esc(v.flag) : ""}${v.area ? " · " + esc(String(v.area).replace(/_/g, " ")) : ""}${ms && fmt ? " · " + esc(fmt(ms)) : ""}</span><br>${safe(v.url) ? `<a href="${esc(v.url)}" target="_blank" rel="noopener noreferrer">${esc(v.name)}</a>` : esc(v.name)}${v.dest ? ` <span class="gto-m">to ${esc(cut(v.dest, 24))}</span>` : ""}<br><span class="gto-m">${esc((v.lists || []).join(", "))}</span></li>`; }).join("")}</ul>` : "")
      + `<p class="gto-n">A match is a list entry about a ship's IMO or MMSI, not proof of what it is doing now. ${vl && vl.attribution ? esc(vl.attribution) + "." : ""}</p>`; };
  const gfw = (d) => { if (!d) return wait(d, "Satellite ship-count data"); const A = d.areas || {};
    const rows = Object.keys(A).map((k) => A[k]).map((a) => { const med = a.median_prior_28d, last = a.last_full_day_vessels, ch = med ? Math.round((a.avg_7d / med - 1) * 100) : null;
      return `<tr><td>${esc(a.label)}</td><td class="gto-num">${nf(last)}</td><td class="gto-num">${a.avg_7d != null ? nf(Math.round(a.avg_7d)) : "–"}</td><td class="gto-num">${ch == null ? "–" : (ch > 0 ? "+" : "") + ch + "%"}</td></tr>`; });
    return `<table class="gto-t"><thead><tr><th>Area</th><th class="gto-num">Last full day</th><th class="gto-num">7-day average</th><th class="gto-num">Against prior 28 days</th></tr></thead><tbody>${rows.join("")}</tbody></table>`
      + `<p class="gto-n">Data through ${esc(d.data_through || "")}. ${esc(d.attribution || "")}. Ships that switch AIS off are not counted.</p>`; };
  // 1.17.4: Russian losses, Taiwan counts, Israel sirens, GPS jamming, airspace warnings, routing drops
  const LOSS = [["personnel_units", "Personnel"], ["tanks", "Tanks"], ["armoured_fighting_vehicles", "Armoured vehicles"], ["artillery_systems", "Artillery"], ["mlrs", "Rocket launchers"], ["aa_warfare_systems", "Air defence"], ["planes", "Aircraft"], ["helicopters", "Helicopters"], ["uav_systems", "Drones"], ["cruise_missiles", "Cruise missiles"], ["warships_cutters", "Ships and boats"], ["submarines", "Submarines"]];
  const tally = (l, pla) => { let h = "";
    if (l && l.stats) h += `<p class="gto-f">Ukraine's General Staff claims, day <b>${nf(l.day)}</b> (${esc(l.date)}). These are one side's figures and are not independently verified.</p><table class="gto-t"><thead><tr><th>Category</th><th class="gto-num">Total</th><th class="gto-num">Today</th></tr></thead><tbody>${LOSS.filter(([k]) => l.stats[k] != null).map(([k, n]) => `<tr><td>${n}</td><td class="gto-num">${nf(l.stats[k])}</td><td class="gto-num">${l.increase && l.increase[k] ? "+" + nf(l.increase[k]) : "–"}</td></tr>`).join("")}</tbody></table>`;
    if (pla) h += `<h3 class="gto-h">Taiwan Strait, Taiwan's defence ministry</h3><p class="gto-s"><b>${nf(pla.aircraft)}</b> Chinese military aircraft (${nf(pla.entered_adiz)} entered the air defence zone), <b>${nf(pla.plan_ships)}</b> navy ships and <b>${nf(pla.official_ships)}</b> official ships on ${esc(String(pla.date || "").replace(/\//g, "-"))}.${safe(pla.url) ? ` <a href="${esc(pla.url)}" target="_blank" rel="noopener noreferrer">Source</a>` : ""}</p>`;
    return h || wait(null, "Daily tallies"); };
  const sirens = (t, live) => { if (!t && !live) return wait(null, "Israel siren data"); const on = (live && live.active_now != null ? live.active_now : t && t.active_now) || 0, rec = ((live && live.recent) || (t && t.recent) || []).slice(0, 8);
    return `<p class="gto-f">${on ? badge(nf(on) + " alerted now", "bad") : badge("no alert in force", "ok")} <b>${nf((t || {}).cities_alerted_24h)}</b> towns alerted in the last 24 hours.</p>`
      + (rec.length ? `<ul class="gto-l">${rec.map((r) => `<li class="gto-i">${esc(cut([r.city || r.name || r.title || r.area, r.threat || r.category].filter(Boolean).join(" · "), 120))}</li>`).join("")}</ul>` : "")
      + `<p class="gto-n">Not a safety service. If you are in an alerted area, follow the official alerts.</p>`; };
  const gps = (d) => { if (!d) return wait(d, "GPS interference data"); const l = d.levels || {};
    return `<p class="gto-f">On <b>${esc(d.date)}</b>: <b>${nf(l.high)}</b> areas with high interference (over 10% of aircraft reporting poor GPS), <b>${nf(l.medium)}</b> medium, ${nf(l.low)} low.${d.suspect ? " " + badge("data looks incomplete", "warn") : ""}</p><p class="gto-n">Derived from aircraft position reports (GPSJam). The map layer shows where.</p>`; };
  const czib = (d) => { if (!d) return wait(d, "Airspace warning data"); const z = (d.zones || []).filter((x) => x.status === "Active").slice(0, 16);
    return `<p class="gto-f"><b>${nf(d.active)}</b> conflict-zone airspace warnings in force of ${nf(d.count)} issued by regulators.</p>` + (z.length ? `<ul class="gto-l">${z.map((x) => `<li class="gto-i">${esc(x.name)} <span class="gto-m">${x.valid_until ? "valid to " + esc(x.valid_until) : ""}</span></li>`).join("")}</ul>` : ""); };
  const bgp = (d) => { if (!d) return wait(d, "Internet routing data"); const cs = (d.countries || []).filter((c) => c.pct && c.now).slice().sort((a, b) => (a.pct.v4 || 0) - (b.pct.v4 || 0)).slice(0, 8);
    return (d.summary ? `<p class="gto-s">${esc(d.summary)}</p>` : "") + (cs.length ? `<table class="gto-t"><thead><tr><th>Country</th><th class="gto-num">Networks now</th><th class="gto-num">Against its 7-day baseline</th></tr></thead><tbody>${cs.map((c) => `<tr><td>${esc(c.name)}</td><td class="gto-num">${nf(c.now.v4)}</td><td class="gto-num">${c.pct.v4 > 0 ? "+" : ""}${esc(c.pct.v4)}%${c.level && c.level !== "ok" ? " " + badge(c.level, "bad") : ""}</td></tr>`).join("")}</tbody></table>` : "") + `<p class="gto-n">Reachable IPv4 networks seen by RIPEstat; a sharp drop can mean an outage or a shutdown.</p>`; };
  window.GTOutages = {
    tally, sirens, gps, czib, bgp,
    squawk, listedShips, gfw,
    sanctions,
    tsunami, radiation,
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
