// Training Trends: draws the charts from /api/trends. Plain JavaScript and SVG, no libraries.
"use strict";

const GROUP_COLOR = {polo: "#257de0", hill: "#f47230", rowing: "#00b894", hikes: "#f2a600",
  paddling: "#ee7fac", trip: "#008a17", other: "#6a4ce2"};
const NS = "http://www.w3.org/2000/svg";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
let D = null;          // everything from the server
let tab = "overview";
const drawn = {};      // which pages are drawn at the current width

// ------------------------------------------------------------------ small helpers
const $ = (id) => document.getElementById(id);
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function h(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function svgText(parent, x, y, s, attrs) {
  const t = el("text", Object.assign({x, y}, attrs || {}), parent);
  t.textContent = s;
  return t;
}
const day = (s) => new Date(s + "T12:00:00");
function fmtDate(s) { const d = day(s); return `${MONTHS[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`; }
function fmtMin(m) { if (m == null) return "–"; m = Math.round(m); return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : `${m} min`; }
function fmtPace(s) { if (s == null) return "–"; s = Math.round(s); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }
const n0 = (v) => v == null ? "–" : Math.round(v).toLocaleString();
const n1 = (v) => v == null ? "–" : (Math.round(v * 10) / 10).toLocaleString();
function median(a) { a = a.filter((v) => v != null).sort((x, y) => x - y); if (!a.length) return null; const m = a.length >> 1; return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2; }
function width(node) { return Math.max(300, Math.floor(node.clientWidth || node.parentNode.clientWidth || 800)); }
const small = () => window.innerWidth < 700;

function niceTicks(lo, hi, n) {
  if (lo === hi) { lo -= 1; hi += 1; }
  const raw = (hi - lo) / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const out = [];
  // ticks reach out to cover lo..hi, so nothing is drawn past the last line
  for (let v = Math.floor(lo / step + 1e-9) * step; v < hi + step - 1e-9; v += step) out.push(Math.round(v * 1e6) / 1e6);
  return out;
}

// ------------------------------------------------------------------ tooltip
const tipEl = $("tip");
function showTip(ev, lines) {
  tipEl.replaceChildren();
  lines.forEach((l, i) => { const d = h("div", l); if (i === 0) d.className = "tiphead"; tipEl.appendChild(d); });
  tipEl.hidden = false;
  const r = tipEl.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14;
  if (x + r.width > innerWidth - 6) x = ev.clientX - r.width - 14;
  if (y + r.height > innerHeight - 6) y = ev.clientY - r.height - 14;
  tipEl.style.left = Math.max(4, x) + "px";
  tipEl.style.top = Math.max(4, y) + "px";
}
function hideTip() { tipEl.hidden = true; }
document.addEventListener("scroll", hideTip, {passive: true});

function noData(node, msg) {
  node.replaceChildren(h("p", msg || "Not enough data for this yet.", "muted"));
}

// ------------------------------------------------------------------ time chart (dots and lines)
// series: [{name, color, kind: "dots"|"line", pts: [[isoDate, value, row]]}]
function timeChart(node, o) {
  node.replaceChildren();
  const all = o.series.flatMap((s) => s.pts.filter((p) => p[1] != null));
  if (all.length < 2) return noData(node, o.empty);
  const W = width(node), H = o.height || (small() ? 220 : 260);
  const m = {l: 54, r: 14, t: 12, b: 28};
  const t0 = o.from ? day(o.from) : new Date(Math.min(...all.map((p) => day(p[0]))));
  const t1 = o.to ? day(o.to) : new Date(Math.max(...all.map((p) => day(p[0]))));
  const yt0 = new Date(t0.getFullYear(), 0, 1), yt1 = new Date(t1.getFullYear() + 1, 0, 1);
  let lo = Math.min(...all.map((p) => p[1])), hi = Math.max(...all.map((p) => p[1]));
  if (o.zero) lo = Math.min(0, lo);
  const pad = (hi - lo) * 0.08 || 1;
  const ticks = niceTicks(o.zero ? lo : lo - pad, hi + pad, small() ? 4 : 5);
  lo = Math.min(ticks[0], lo); hi = Math.max(ticks[ticks.length - 1], hi);
  const X = (d) => m.l + (W - m.l - m.r) * ((d - yt0) / (yt1 - yt0));
  const Y = (v) => o.invert ? m.t + (H - m.t - m.b) * ((v - lo) / (hi - lo)) : H - m.b - (H - m.t - m.b) * ((v - lo) / (hi - lo));
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": o.label || ""}, node);
  // trip bands
  for (const b of o.bands || []) {
    const a = X(day(b.from)), z = X(new Date(day(b.to).getTime() + 86400000));
    if (z < m.l || a > W - m.r) continue;
    el("rect", {class: "band", x: a, y: m.t, width: Math.max(5, z - a), height: H - m.t - m.b}, svg);
  }
  const g = el("g", {class: "grid"}, svg);
  for (const v of ticks) {
    el("line", {x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v)}, g);
    svgText(svg, m.l - 8, Y(v) + 5, o.yFmt ? o.yFmt(v) : String(v), {"text-anchor": "end"});
  }
  const years = yt1.getFullYear() - yt0.getFullYear();
  const every = (W - m.l) / years < 44 ? 2 : 1;
  for (let y = yt0.getFullYear(); y <= yt1.getFullYear(); y++) {
    const x = X(new Date(y, 0, 1));
    el("line", {x1: x, x2: x, y1: m.t, y2: H - m.b}, g);
    if (y < yt1.getFullYear() && (y - yt0.getFullYear()) % every === 0) svgText(svg, X(new Date(y, 6, 1)), H - 8, String(y), {"text-anchor": "middle"});
  }
  const placed = [];
  for (const s of o.series) {
    const pts = s.pts.filter((p) => p[1] != null);
    if (s.kind === "line") {
      let d = "", pen = false, last = null;
      for (const p of s.pts) {
        if (p[1] == null) { pen = false; continue; }
        const x = X(day(p[0])), y = Y(p[1]);
        // break the line across long gaps (more than 60 days with nothing)
        if (pen && last && day(p[0]) - last > (s.gapDays || 60) * 86400000) pen = false;
        d += (pen ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1);
        pen = true; last = day(p[0]);
      }
      el("path", {d, fill: "none", stroke: s.color, "stroke-width": s.width || 2, "stroke-linejoin": "round", "stroke-linecap": "round"}, svg);
      if (s.hover !== false) pts.forEach((p) => placed.push({x: X(day(p[0])), y: Y(p[1]), p, s}));
    } else {
      const gg = el("g", {}, svg);
      const r = pts.length > 400 ? 3.5 : 4.5;
      for (const p of pts) {
        const x = X(day(p[0])), y = Y(p[1]);
        el("circle", {cx: x, cy: y, r, fill: s.color, "fill-opacity": pts.length > 200 ? 0.45 : 0.7, stroke: "#fff", "stroke-width": 1}, gg);
        placed.push({x, y, p, s});
      }
    }
  }
  // hover: nearest point
  const cross = el("line", {class: "cross", y1: m.t, y2: H - m.b, visibility: "hidden"}, svg);
  const ring = el("circle", {r: 7, fill: "none", stroke: "#1d1d1b", "stroke-width": 2, visibility: "hidden"}, svg);
  const hit = el("rect", {class: "hit", x: m.l, y: 0, width: W - m.l - m.r, height: H}, svg);
  const move = (ev) => {
    const bb = svg.getBoundingClientRect();
    const mx = (ev.clientX - bb.left) * (W / bb.width), my = (ev.clientY - bb.top) * (H / bb.height);
    let best = null, bd = Infinity;
    for (const q of placed) {
      const d = (q.x - mx) ** 2 + ((q.y - my) * 0.35) ** 2;
      if (d < bd) { bd = d; best = q; }
    }
    if (!best || bd > 60 ** 2) { hideTip(); cross.setAttribute("visibility", "hidden"); ring.setAttribute("visibility", "hidden"); return; }
    cross.setAttribute("x1", best.x); cross.setAttribute("x2", best.x); cross.setAttribute("visibility", "visible");
    ring.setAttribute("cx", best.x); ring.setAttribute("cy", best.y); ring.setAttribute("visibility", "visible");
    showTip(ev, o.tip ? o.tip(best.p, best.s) : [fmtDate(best.p[0]), (o.yFmt ? o.yFmt(best.p[1]) : n1(best.p[1])) + (o.unit ? " " + o.unit : "")]);
  };
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointerleave", () => { hideTip(); cross.setAttribute("visibility", "hidden"); ring.setAttribute("visibility", "hidden"); });
  if (o.legend) legend(node, o.series.filter((s) => s.name), true);
}

// the typical (median) value for each year, as a line through mid-year
function yearLine(pts, minN) {
  const by = {};
  for (const p of pts) if (p[1] != null) (by[p[0].slice(0, 4)] ||= []).push(p[1]);
  return Object.keys(by).sort().map((y) => [y + "-07-01", by[y].length >= (minN || 4) ? median(by[y]) : null, {n: by[y].length, year: y}]);
}
// the dots for each session plus the typical-year line, for one measure
function dotsAndYear(pts, what) {
  return [{name: "Each " + what, color: null, pts}, {name: `Typical ${what} that year`, color: "#1d1d1b", kind: "line", pts: yearLine(pts), gapDays: 400, width: 3}];
}

function withColor(series, c) { series[0].color = c; return series; }

function legend(node, items, before) {
  const lg = h("div", null, "legend");
  for (const s of items) {
    const sp = h("span");
    const i = h("i"); i.style.background = s.color;
    sp.append(i, document.createTextNode(s.name));
    lg.appendChild(sp);
  }
  if (before) node.prepend(lg); else node.appendChild(lg);
}

function groupLegend(node, used) {
  node.replaceChildren();
  legend(node, D.groups.filter((g) => used.has(g)).map((g) => ({name: D.group_names[g], color: GROUP_COLOR[g]})));
  node.firstChild && node.replaceChildren(...node.firstChild.childNodes);
}

// ------------------------------------------------------------------ the ten-year calendar
function calendar(node) {
  node.replaceChildren();
  const weeks = D.calendar || [];
  if (!weeks.length) return noData(node);
  const y0 = +weeks[0].week.slice(0, 4), y1 = +(D.last_day || weeks[weeks.length - 1].week).slice(0, 4);
  const W = width(node), left = 46, top = 22, gap = small() ? 1 : 2;
  const cell = Math.max(4, Math.floor((W - left - 4) / 53) - gap);
  const H = top + (y1 - y0 + 1) * (cell + gap) + 4;
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Workouts each week, one row per year"}, node);
  const step = small() ? 3 : 1;
  for (let mth = 0; mth < 12; mth += step) svgText(svg, left + Math.floor(mth * 4.35) * (cell + gap), 15, MONTHS[mth], {});
  const by = {};
  weeks.forEach((w) => { by[w.week] = w; });
  const used = new Set();
  for (let y = y0; y <= y1; y++) {
    const row = top + (y - y0) * (cell + gap);
    svgText(svg, left - 8, row + cell - 1, String(y), {"text-anchor": "end", class: "lbl"});
    // weeks that start in this year (Monday starts)
    let d = new Date(y, 0, 1);
    while (d.getDay() !== 1) d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1);
    for (let i = 0; d.getFullYear() === y; i++, d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 7)) {
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      const w = by[iso];
      const x = left + i * (cell + gap);
      const r = el("rect", {x, y: row, width: cell, height: cell, rx: Math.min(3, cell / 4)}, svg);
      if (!w) { r.setAttribute("fill", "#f1efe8"); r.dataset.week = iso; continue; }
      let best = null, total = 0;
      for (const g in w.groups) { total += w.groups[g][0]; if (!best || w.groups[g][0] > w.groups[best][0]) best = g; }
      used.add(best);
      r.setAttribute("fill", GROUP_COLOR[best] || "#999");
      r.setAttribute("fill-opacity", Math.min(1, 0.3 + 0.7 * total / 480).toFixed(2));
      r.dataset.week = iso;
    }
  }
  groupLegend($("legendCal"), used);
  svg.addEventListener("pointermove", (ev) => {
    const wk = ev.target.dataset && ev.target.dataset.week;
    if (!wk) return hideTip();
    const w = by[wk];
    const lines = ["Week of " + fmtDate(wk)];
    if (!w) lines.push("No workouts");
    else for (const g of D.groups) if (w.groups[g]) lines.push(`${D.group_names[g]}: ${fmtMin(w.groups[g][0])} (${w.groups[g][1]}×)`);
    showTip(ev, lines);
  });
  svg.addEventListener("pointerleave", hideTip);
}

// ------------------------------------------------------------------ stacked bars: hours per year
function yearBars(node) {
  node.replaceChildren();
  const ys = D.years || [];
  if (!ys.length) return noData(node);
  const W = width(node), left = 50, right = 70, rowH = 26, gap = 8;
  const H = ys.length * (rowH + gap) + 4;
  const tot = (y) => D.groups.reduce((s, g) => s + (y.groups[g] ? y.groups[g][0] : 0), 0);
  const max = Math.max(...ys.map(tot));
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Hours of workouts each year"}, node);
  const used = new Set();
  ys.forEach((y, i) => {
    const yy = i * (rowH + gap);
    svgText(svg, left - 8, yy + rowH / 2 + 5, String(y.year), {"text-anchor": "end", class: "lbl"});
    let x = left;
    for (const g of D.groups) {
      const v = y.groups[g];
      if (!v || !v[0]) continue;
      used.add(g);
      const w = (W - left - right) * v[0] / max;
      const r = el("rect", {x, y: yy, width: Math.max(1, w - 2), height: rowH, rx: 3, fill: GROUP_COLOR[g]}, svg);
      r.addEventListener("pointermove", (ev) => showTip(ev, [`${y.year}: ${D.group_names[g]}`, `${n0(v[0])} hours, ${v[1]} times`]));
      r.addEventListener("pointerleave", hideTip);
      x += w;
    }
    svgText(svg, x + 6, yy + rowH / 2 + 5, n0(tot(y)) + " h", {});
  });
  groupLegend($("legendYears"), used);
  table($("yearsTable"), ["Year", ...D.groups.filter((g) => used.has(g)).map((g) => D.group_names[g]), "Total hours"],
    ys.map((y) => [y.year, ...D.groups.filter((g) => used.has(g)).map((g) => y.groups[g] ? `${n0(y.groups[g][0])} h (${y.groups[g][1]})` : "–"), n0(tot(y))]));
}

// ------------------------------------------------------------------ bars over time (games per month)
function monthBars(node, rows, color, what) {
  node.replaceChildren();
  if (!rows.length) return noData(node);
  const by = {};
  rows.forEach((r) => { const k = r.d.slice(0, 7); by[k] = (by[k] || 0) + 1; });
  const first = rows[0].d.slice(0, 4), last = rows[rows.length - 1].d.slice(0, 4);
  const pts = [];
  for (let y = +first; y <= +last; y++) for (let mm = 1; mm <= 12; mm++) {
    const k = `${y}-${String(mm).padStart(2, "0")}`;
    pts.push([k + "-15", by[k] || 0]);
  }
  const W = width(node), H = small() ? 180 : 200, m = {l: 54, r: 14, t: 10, b: 28};
  const max = Math.max(...pts.map((p) => p[1]));
  let ticks = niceTicks(0, max, 4);
  if (ticks.some((v) => v % 1)) ticks = niceTicks(0, max, Math.max(1, Math.ceil(max)));   // whole games only
  if (ticks.length > 6) ticks = ticks.filter((v, i) => i % 2 === 0 || i === ticks.length - 1);
  const top = ticks[ticks.length - 1] || 1;
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": what + " each month"}, node);
  const gw = (W - m.l - m.r) / pts.length;
  const g = el("g", {class: "grid"}, svg);
  for (const v of ticks) {
    const y = H - m.b - (H - m.t - m.b) * v / top;
    el("line", {x1: m.l, x2: W - m.r, y1: y, y2: y}, g);
    svgText(svg, m.l - 8, y + 5, String(v), {"text-anchor": "end"});
  }
  const every = (W - m.l) / (pts.length / 12) < 44 ? 2 : 1;
  pts.forEach((p, i) => {
    const x = m.l + i * gw;
    if (p[0].slice(5, 7) === "01") {
      el("line", {x1: x, x2: x, y1: m.t, y2: H - m.b}, g);
      if ((+p[0].slice(0, 4) - +first) % every === 0) svgText(svg, x + gw * 6, H - 8, p[0].slice(0, 4), {"text-anchor": "middle"});
    }
    if (!p[1]) return;
    const hgt = (H - m.t - m.b) * p[1] / top;
    const r = el("rect", {x: x + 0.5, y: H - m.b - hgt, width: Math.max(1, gw - 2), height: hgt, rx: Math.min(2, gw / 3), fill: color}, svg);
    r.addEventListener("pointermove", (ev) => showTip(ev, [`${MONTHS[+p[0].slice(5, 7) - 1]} ${p[0].slice(0, 4)}`, `${p[1]} ${what}`]));
    r.addEventListener("pointerleave", hideTip);
  });
}

// ------------------------------------------------------------------ tables
function table(node, head, rows, cls) {
  node.replaceChildren();
  const t = h("table");
  const tr = h("tr");
  head.forEach((c) => tr.appendChild(h("th", c)));
  const th = h("thead"); th.appendChild(tr); t.appendChild(th);
  const tb = h("tbody");
  rows.forEach((r, i) => {
    const row = h("tr", null, cls ? cls(i) : "");
    r.forEach((c) => row.appendChild(h("td", c == null ? "–" : String(c))));
    tb.appendChild(row);
  });
  t.appendChild(tb);
  node.appendChild(t);
}

// ------------------------------------------------------------------ pages
function tripBands() {
  return (D.trips || []).filter((t) => t.backpacking).map((t) => ({from: t.start, to: t.end}));
}

const PAGES = {
  overview() { calendar($("cal")); yearBars($("years")); },

  polo() {
    const P = D.polo || [];
    const hr = P.map((p) => [p.d, p.hr, p]);
    const c = GROUP_COLOR.polo;
    const tip = (p) => p[2] && p[2].d ? [fmtDate(p[2].d) + (p[2].where ? " · " + p[2].where : ""), `Average ${n0(p[2].hr)} bpm, top ${n0(p[2].max)} bpm`,
      `${fmtMin(p[2].min)}` + (p[2].hard != null ? `, ${n0(p[2].hard)} min hard` : "")] : [`Typical game in ${p[2].year}`, `${n0(p[1])} (${p[2].n} games)`];
    timeChart($("poloHr"), {series: withColor(dotsAndYear(hr, "game"), c),
      yFmt: (v) => v + "", unit: "bpm", tip, legend: true, empty: "No kayak polo games with heart rate yet."});
    let hard = P.map((p) => [p.d, p.hard, p]);
    if (!hard.some((p) => p[1])) {   // the watch export has no zone minutes: show the top heart rate instead
      $("poloHardTitle").textContent = "Top heart rate in each game";
      $("poloHardSub").textContent = "Your highest heart rate in the game: how hard your hardest sprint was.";
      hard = P.map((p) => [p.d, p.max, p]);
      timeChart($("poloHard"), {series: withColor(dotsAndYear(hard, "game"), c), yFmt: (v) => v + "", unit: "bpm", tip, legend: true,
        empty: "No heart rate on polo games yet."});
    } else timeChart($("poloHard"), {series: withColor(dotsAndYear(hard, "game"), c),
      zero: true, yFmt: (v) => v + " min", tip, legend: true, empty: "The table has no heart rate zone minutes for polo games yet."});
    monthBars($("poloMonths"), P, c, "games");
    table($("poloTable"), ["Date", "Time", "Length", "Avg HR", "Top HR", "Hard min", "Load", "Where"],
      P.slice().reverse().map((p) => [fmtDate(p.d), p.t, fmtMin(p.min), n0(p.hr), n0(p.max), n0(p.hard), n0(p.load), p.where || ""]));
  },

  hill() {
    const all = D.hill || [];
    const S = all.filter((p) => p.same);
    $("hillRule").textContent = `Only ${D.hill_rule || "your usual loop"} (${S.length} of ${all.length} training hikes), so they compare fairly. The line is your typical hike each year.`;
    const c = GROUP_COLOR.hill;
    const tip = (p) => p[2] && p[2].d ? [fmtDate(p[2].d), `${fmtMin(p[2].min)}, average ${n0(p[2].hr)} bpm`,
      `${n1(p[2].mi)} mi, ${n0(p[2].gain)} ft climb` + (p[2].beats ? `, ${n0(p[2].beats)} heartbeats` : "")] : [`Typical hike in ${p[2].year}`, `${p[2].n} hikes`];
    const tm = S.map((p) => [p.d, p.min, p]);
    timeChart($("hillTime"), {series: withColor(dotsAndYear(tm, "hike"), c),
      yFmt: (v) => v + " min", tip, legend: true, empty: "No training hikes found yet."});
    const hr = S.map((p) => [p.d, p.hr, p]);
    timeChart($("hillHr"), {series: withColor(dotsAndYear(hr, "hike"), c),
      yFmt: (v) => v + "", unit: "bpm", tip, legend: true, empty: "No heart rate on the training hikes yet."});
    const bt = S.map((p) => [p.d, p.beats, p]);
    timeChart($("hillBeats"), {series: withColor(dotsAndYear(bt, "hike"), c),
      yFmt: (v) => (v / 1000).toLocaleString() + "k", tip, legend: true, empty: "Needs time and heart rate on the training hikes."});
    table($("hillTable"), ["Date", "Time", "Avg HR", "Miles", "Climb ft", "Heartbeats", "Usual loop"],
      all.slice().reverse().map((p) => [fmtDate(p.d), fmtMin(p.min), n0(p.hr), n1(p.mi), n0(p.gain), n0(p.beats), p.same ? "yes" : ""]));
  },

  rowing() {
    const R = D.rowing || [];
    const c = GROUP_COLOR.rowing;
    const tip = (p) => p[2] && p[2].d ? [fmtDate(p[2].d), p[2].pace ? `${fmtPace(p[2].pace)} per 500 m, ${n0(p[2].m)} m in ${fmtMin(p[2].min)}` : `${fmtMin(p[2].min)}` + (p[2].strokes ? `, ${n0(p[2].strokes)} strokes` : ""),
      `Average ${n0(p[2].hr)} bpm` + (p[2].spm ? `, ${p[2].spm} strokes a minute` : "")] : [`Typical session in ${p[2].year}`, `${p[2].n} sessions`];
    const pace = R.map((p) => [p.d, p.pace, p]);
    const noDist = !pace.some((p) => p[1]);
    if (noDist) {   // the rowing machine doesn't send distance to the watch: use strokes a minute and session length
      $("rowPaceTitle").textContent = "Strokes a minute";
      $("rowPaceSub").textContent = "Your rowing machine doesn't send distance to the watch, so pace per 500 m can't be worked out. Stroke rate and time are the next best thing.";
      timeChart($("rowPace"), {series: withColor(dotsAndYear(R.map((p) => [p.d, p.spm, p]), "session"), c), yFmt: (v) => v + "", unit: "strokes/min",
        tip, legend: true, empty: "No strokes recorded on rowing sessions yet."});
      $("rowBeatTitle").textContent = "Minutes each session";
      $("rowBeatSub").textContent = "How long you rowed. The line is your typical session each year.";
      timeChart($("rowBeat"), {series: withColor(dotsAndYear(R.map((p) => [p.d, p.min, p]), "session"), c), zero: true, yFmt: (v) => v + " min",
        tip, legend: true});
    } else timeChart($("rowPace"), {series: withColor(dotsAndYear(pace, "session"), c),
      invert: true, yFmt: fmtPace, tip, legend: true, empty: "No rowing sessions with distance yet."});
    const hr = R.map((p) => [p.d, p.hr, p]);
    timeChart($("rowHr"), {series: withColor(dotsAndYear(hr, "session"), c),
      yFmt: (v) => v + "", unit: "bpm", tip, legend: true, empty: "No heart rate on rowing sessions yet."});
    const pb = R.map((p) => [p.d, p.per_beat, p]);
    if (!noDist) timeChart($("rowBeat"), {series: withColor(dotsAndYear(pb, "session"), c),
      yFmt: (v) => v.toFixed(1) + " m", tip, legend: true, empty: "Needs distance and heart rate on rowing sessions."});
    table($("rowTable"), noDist ? ["Date", "Time", "Avg HR", "Strokes", "Strokes/min"] : ["Date", "Time", "Metres", "Pace /500 m", "Avg HR", "m per beat", "Strokes/min"],
      R.slice().reverse().map((p) => noDist ? [fmtDate(p.d), fmtMin(p.min), n0(p.hr), n0(p.strokes), p.spm ?? "–"]
        : [fmtDate(p.d), fmtMin(p.min), n0(p.m), fmtPace(p.pace), n0(p.hr), p.per_beat ?? "–", p.spm ?? "–"]));
  },

  health() {
    const box = $("healthCharts");
    box.replaceChildren();
    const H = D.health || {};
    const defs = [
      ["rhr", "Resting heart rate", "beats a minute when you wake. Lower usually means fitter and better rested.", (v) => v + "", "bpm", "#c43d3e"],
      ["hrv", "Heart rate variability (HRV)", "overnight average. Higher usually means better recovered.", (v) => v + "", "ms", "#6a4ce2"],
      ["vo2", "VO2 max", "your watch's estimate of fitness. Higher is fitter.", (v) => v + "", "", "#257de0"],
      ["sleep_h", "Sleep", "hours a night.", (v) => v + " h", "hours", "#30638e"],
      ["steps", "Steps", "a day.", (v) => (v / 1000) + "k", "steps", "#f47230"],
      ["stress", "Stress", "the watch's daily average (0–100). Lower is calmer.", (v) => v + "", "", "#8a5a00"],
      ["weight", "Weight", "", (v) => v + "", "lb", "#5f5f5a"],
    ];
    const from = D.first_day, to = D.last_day;
    let any = false;
    for (const [k, name, sub, fmt, unit, color] of defs) {
      if (!H[k] || H[k].filter((p) => p[1] != null).length < 2) continue;
      any = true;
      const card = h("div", null, "card healthCard");
      const t = h("h2", name);
      if (sub) t.appendChild(h("small", sub));
      const ch = h("div", null, "chart");
      card.append(t, ch);
      box.appendChild(card);
      timeChart(ch, {series: [{name, color, kind: "line", pts: H[k]}], bands: tripBands(), from, to, yFmt: fmt, unit, height: small() ? 180 : 200,
        tip: (p) => [`30 days to ${fmtDate(p[0])}`, `${k === "steps" ? n0(p[1]) : n1(p[1])} ${unit}`]});
    }
    if (!any) box.appendChild(h("p", "No daily health table found yet (GPS Library\\Health).", "card"));
  },

  trips() {
    const T = (D.trips || []).filter((t) => t.before && t.backpacking).slice().reverse();
    // ready: last 8 weeks vs before each trip
    const rd = $("ready");
    rd.replaceChildren();
    if (!T.length || !D.now) noData(rd, "Needs backpacking trips with watch workouts in the 8 weeks before them.");
    else {
      const rows = [{label: "Last 8 weeks", b: D.now, now: true}, ...T.map((t) => ({label: `${t.start.slice(0, 4)} ${t.name}`, b: t.before, t}))];
      const W = width(rd), left = Math.min(small() ? 150 : 330, W * 0.45), right = small() ? 52 : 210, rowH = 24, gap = 8;
      const H = rows.length * (rowH + gap);
      const max = Math.max(...rows.map((r) => r.b.hours || 0), 1);
      const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Training hours in the 8 weeks before each trip"}, rd);
      const typical = median(T.map((t) => t.before.hours));
      rows.forEach((r, i) => {
        const y = i * (rowH + gap);
        let lab = r.label;
        if (small() && lab.length > 18) lab = lab.slice(0, 17) + "…";
        svgText(svg, left - 8, y + rowH / 2 + 5, lab, {"text-anchor": "end", class: r.now ? "lbl" : ""});
        const w = (W - left - right) * (r.b.hours || 0) / max;
        const bar = el("rect", {x: left, y, width: Math.max(2, w), height: rowH, rx: 4, fill: r.now ? "#f47230" : "#008a17", "fill-opacity": r.now ? 1 : 0.75}, svg);
        svgText(svg, left + w + 6, y + rowH / 2 + 5, small() ? `${n0(r.b.hours)} h` : `${n0(r.b.hours)} h · ${r.b.hill} hikes · ${r.b.polo} polo`, {});
        bar.addEventListener("pointermove", (ev) => showTip(ev, [r.now ? "Your last 8 weeks" : `8 weeks before ${r.label}`,
          `${n1(r.b.hours)} hours, ${r.b.sessions} workouts`, `${r.b.hill} training hikes (${n0(r.b.hill_gain_ft)} ft climbed)`,
          `${r.b.polo} polo games, ${r.b.rowing} rowing sessions`]));
        bar.addEventListener("pointerleave", hideTip);
      });
      if (typical) {
        const x = left + (W - left - right) * typical / max;
        el("line", {x1: x, x2: x, y1: 0, y2: H - gap, stroke: "#1d1d1b", "stroke-dasharray": "4 4"}, svg);
      }
      rd.appendChild(h("p", `Dashed line: your usual ${n0(typical)} hours before a trip.`, "muted"));
    }
    // scatter
    const sc = $("tripScatter");
    sc.replaceChildren();
    const P = T.filter((t) => t.went && t.went.effort_mph);
    if (P.length < 2) noData(sc, "Needs at least two trips with watch data on the trip and in the 8 weeks before.");
    else {
      const W = width(sc), H = small() ? 270 : 330, m = {l: 54, r: 44, t: 26, b: 44};
      const xs = P.map((t) => t.before.hours), ys = P.map((t) => t.went.effort_mph);
      const xt = niceTicks(0, Math.max(...xs) * 1.08, 5), yt = niceTicks(Math.min(...ys) * 0.92, Math.max(...ys) * 1.05, 4);
      const X = (v) => m.l + (W - m.l - m.r) * (v - xt[0]) / (xt[xt.length - 1] - xt[0]);
      const Y = (v) => H - m.b - (H - m.t - m.b) * (v - yt[0]) / (yt[yt.length - 1] - yt[0]);
      const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Training before each trip against trip pace"}, sc);
      const g = el("g", {class: "grid"}, svg);
      for (const v of yt) { el("line", {x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v)}, g); svgText(svg, m.l - 8, Y(v) + 5, v.toFixed(1), {"text-anchor": "end"}); }
      for (const v of xt) { el("line", {x1: X(v), x2: X(v), y1: m.t, y2: H - m.b}, g); svgText(svg, X(v), H - m.b + 20, v + " h", {"text-anchor": "middle"}); }
      svgText(svg, (W + m.l) / 2, H - 4, "Training hours in the 8 weeks before", {"text-anchor": "middle"});
      svgText(svg, m.l - 8, m.t - 12, "mph", {"text-anchor": "end"});
      for (const t of P) {
        const x = X(t.before.hours), y = Y(t.went.effort_mph);
        const c = el("circle", {cx: x, cy: y, r: 7, fill: "#008a17", stroke: "#fff", "stroke-width": 2}, svg);
        svgText(svg, x + 10, y + 5, t.start.slice(0, 4), {});
        const hit = el("circle", {cx: x, cy: y, r: 16, fill: "transparent"}, svg);
        hit.addEventListener("pointermove", (ev) => showTip(ev, [`${t.name}, ${fmtDate(t.start)}`, `${n1(t.before.hours)} h training before`,
          `Trip: ${n1(t.went.mi)} mi, ${n0(t.went.gain_ft)} ft climb, ${n1(t.went.moving_h)} h moving`,
          `Pace ${t.went.mph} mph (${t.went.effort_mph} counting the climb)` + (t.went.avg_hr ? `, average ${t.went.avg_hr} bpm` : "")]));
        hit.addEventListener("pointerleave", hideTip);
        void c;
      }
    }
    const all = (D.trips || []).slice().reverse();
    table($("tripTable"), ["Trip", "Start", "Days", "Training h before", "Training hikes", "Polo", "Rowing", "Trip miles", "Climb ft", "Pace mph", "Avg HR"],
      all.map((t) => [t.name, fmtDate(t.start), t.days, t.before ? n1(t.before.hours) : "no watch yet", t.before ? t.before.hill : "", t.before ? t.before.polo : "",
        t.before ? t.before.rowing : "", t.went ? n1(t.went.mi) : "", t.went ? n0(t.went.gain_ft) : "", t.went ? t.went.mph : "", t.went ? n0(t.went.avg_hr) : ""]));
  },
};

// ------------------------------------------------------------------ findings, tabs, start
const TAB_NAMES = {overview: "Ten years", polo: "Kayak polo", hill: "Training hikes", rowing: "Rowing", health: "Health", trips: "Before each trip"};
function findings() {
  const ul = $("findList");
  ul.replaceChildren();
  const list = (D.findings || []).filter((f) => tab === "overview" || f.tab === tab);
  for (const f of list) {
    const li = h("li", null, f.kind);
    li.appendChild(h("span", f.kind === "good" ? "✓" : f.kind === "warn" ? "!" : "i", "ic"));
    const tx = h("span", f.text + " ");
    if (f.tab && f.tab !== tab && TAB_NAMES[f.tab]) {
      const b = h("button", "See " + TAB_NAMES[f.tab].toLowerCase());
      b.addEventListener("click", () => show(f.tab));
      tx.appendChild(b);
    }
    li.appendChild(tx);
    ul.appendChild(li);
  }
  $("findings").hidden = !list.length;
}

function show(name) {
  tab = name;
  document.querySelectorAll("#tabs .tab").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  document.querySelectorAll(".page").forEach((p) => { p.hidden = p.dataset.page !== name; });
  if (!drawn[name]) { PAGES[name](); drawn[name] = true; }
  findings();
  history.replaceState(null, "", "#" + name);
}

async function start() {
  let r;
  try {
    r = await fetch("/api/trends");
    D = await r.json();
  } catch (e) {
    $("loading").textContent = "Training Trends has stopped. Click its icon to start it again.";
    return;
  }
  $("loading").hidden = true;
  if (!r.ok || D.error) { $("loading").hidden = false; $("loading").textContent = "Something went wrong: " + (D.error || r.status); return; }
  if (D.empty) { $("empty").hidden = false; $("emptyPath").textContent = D.library; return; }
  $("foot").hidden = false;
  $("foot").textContent = `From ${D.have.workouts.toLocaleString()} workouts and ${D.have.health_days.toLocaleString()} days of health data in ${D.library}. ` +
    "Nothing here leaves this computer.";
  const want = location.hash.slice(1);
  show(PAGES[want] ? want : "overview");
}

document.querySelectorAll("#tabs .tab").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
$("quitBtn").addEventListener("click", async () => {
  try { await fetch("/api/quit", {method: "POST"}); } catch (e) { /* already stopped */ }
  document.body.replaceChildren(h("p", "Training Trends has stopped. Click its icon to start it again.", "loading"));
});
let lastW = innerWidth, rt = null;
addEventListener("resize", () => {
  if (Math.abs(innerWidth - lastW) < 30 || !D || D.empty) return;
  clearTimeout(rt);
  rt = setTimeout(() => { lastW = innerWidth; for (const k in drawn) delete drawn[k]; show(tab); }, 200);
});
start();
