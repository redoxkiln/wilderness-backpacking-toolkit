/* Trip Journal page. Plain JavaScript, no build step. Text from files is always set with
   textContent, never as HTML. */
"use strict";

const DAY_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const dayColor = n => DAY_COLORS[(n - 1) % DAY_COLORS.length];
const SPEED_RAMP = [[0, "#b6d5f8"], [1, "#84b9f3"], [1.5, "#519ced"], [2, "#2370cd"], [2.5, "#1757ac"], [3.2, "#0e3d7e"]];
const SLOPE_RAMP = [[-25, "#0f4a96"], [-10, "#519ced"], [-3, "#b6d5f8"], [0, "#d9d9d9"], [3, "#f9c2a8"], [10, "#f18a59"], [25, "#b52e2f"]];

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
}
async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.json !== undefined) { o.method = o.method || "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(o.json); delete o.json; }
  const r = await fetch(path, o);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg, ms = 3500) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("show"), ms);
}
const fmt = n => n == null ? "–" : Number(n).toLocaleString();
function niceDate(iso, long) {
  if (!iso) return "";
  const d = new Date(iso + "T12:00:00");
  return d.toLocaleDateString(undefined, long ? { weekday: "long", month: "long", day: "numeric", year: "numeric" } : { month: "short", day: "numeric", year: "numeric" });
}
function clockOf(min) {
  min = ((min % 1440) + 1440) % 1440;
  let h = Math.floor(min / 60), m = Math.floor(min % 60);
  const ap = h >= 12 ? "PM" : "AM"; h = h % 12 || 12;
  return `${h}:${String(m).padStart(2, "0")} ${ap}`;
}
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
function hav(a, b) {   // miles between [lon, lat] pairs
  const R = 3958.8, r = Math.PI / 180;
  const dLat = (b[1] - a[1]) * r, dLon = (b[0] - a[0]) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

const S = { trips: [], kind: "backpack", q: "", compare: null, trip: null, day: 0, color: "day", base: "topo", d3: false, play: null };

/* ---------------- views ---------------- */
function go(view, push = true) {
  for (const v of ["trips", "trip", "all", "someday"]) $("#v-" + v).hidden = v !== view;
  $$("button.tab").forEach(b => b.classList.toggle("on", b.dataset.go === view || (view === "trip" && b.dataset.go === "trips")));
  if (view !== "trip") stopPlay();
  if (view === "all") showAll();
  if (view === "someday") showSomeday();
  if (view === "trip" && map) setTimeout(() => map.resize(), 0);
  if (push) history.pushState({ view, trip: S.trip && S.trip.id }, "", view === "trip" ? "#trip=" + S.trip.id : "#" + view);
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-go]");
  if (b) go(b.dataset.go);
});
window.addEventListener("popstate", e => {
  const st = e.state || {};
  if (st.view === "trip" && st.trip) openTrip(st.trip, false); else go(st.view || "trips", false);
});

/* ---------------- Trips ---------------- */
async function loadTrips() {
  const d = await api("/api/trips");
  S.trips = d.trips; S.dataPath = d.data;
  renderGrid();
}
function visibleTrips() {
  const q = S.q.toLowerCase();
  return S.trips.filter(t => (S.kind === "all" ? true : t.type === S.kind) && (S.kind === "all" || !t.auto_hidden) &&
    (!q || [t.name, t.planner_name, t.region, t.start].join(" ").toLowerCase().includes(q)));
}
let thumbObs;
function renderGrid() {
  const g = $("#grid"); g.textContent = "";
  if (S.kind === "hidden") { renderHidden(g); return; }
  thumbObs && thumbObs.disconnect();
  thumbObs = new IntersectionObserver(ents => ents.forEach(en => { if (en.isIntersecting) { thumbObs.unobserve(en.target); drawThumb(en.target); } }), { rootMargin: "300px" });
  let year = null;
  const list = visibleTrips();
  if (!list.length) g.append(el("p", { class: "muted", text: S.trips.length ? "No trips match." : "No trips yet. Import your GPX folders in the route planner first; this journal reads the same library." }));
  for (const t of list) {
    const y = t.start.slice(0, 4);
    if (y !== year) { year = y; g.append(el("div", { class: "year", text: y })); }
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.dataset.id = t.id; svg.setAttribute("aria-hidden", "true");
    const picked = S.compare && S.compare.has(t.id);
    const card = el("button", { class: "tcard", title: t.region || "", onclick: () => S.compare ? togglePick(t.id, card) : openTrip(t.id) },
      svg,
      el("div", { class: "tb" }, el("div", { class: "tn", text: t.name }),
        el("div", { class: "tm", text: `${niceDate(t.start)} · ${t.days > 1 ? t.days + " days · " : ""}${t.mi} mi` })),
      t.story ? el("span", { class: "badge", text: "✎ story" }) : null,
      S.compare ? el("input", { type: "checkbox", class: "pick", checked: picked, tabindex: -1, "aria-label": "Compare" }) : null);
    g.append(card);
    thumbObs.observe(svg);
  }
}
const thumbCache = {};
async function drawThumb(svg) {
  const id = svg.dataset.id;
  const lines = thumbCache[id] || (thumbCache[id] = await api("/api/thumb/" + id).catch(() => []));
  if (!lines || !lines.length) return;
  const all = lines.flat();
  const k = Math.cos(all[0][1] * Math.PI / 180);
  const xs = all.map(p => p[0] * k), ys = all.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const W = 300, H = 140, pad = 14, s = Math.min((W - 2 * pad) / Math.max(x1 - x0, 1e-6), (H - 2 * pad) / Math.max(y1 - y0, 1e-6));
  const ox = (W - (x1 - x0) * s) / 2, oy = (H - (y1 - y0) * s) / 2;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  lines.forEach((ln, i) => {
    const pl = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    pl.setAttribute("points", ln.map(p => `${(ox + (p[0] * k - x0) * s).toFixed(1)},${(H - oy - (p[1] - y0) * s).toFixed(1)}`).join(" "));
    pl.setAttribute("fill", "none"); pl.setAttribute("stroke", dayColor(i + 1)); pl.setAttribute("stroke-width", "3");
    pl.setAttribute("stroke-linejoin", "round"); pl.setAttribute("stroke-linecap", "round");
    svg.append(pl);
  });
}
$("#q").addEventListener("input", debounce(e => { S.q = e.target.value; renderGrid(); }, 150));
$$("#kinds .chip").forEach(b => b.addEventListener("click", () => {
  S.kind = b.dataset.kind; $$("#kinds .chip").forEach(c => c.classList.toggle("on", c === b)); renderGrid();
}));
$("#compareBtn").addEventListener("click", () => { S.compare = new Set(); $("#compareBar").hidden = false; updateCompare(); renderGrid(); });
$("#compareCancel").addEventListener("click", () => { S.compare = null; $("#compareBar").hidden = true; renderGrid(); });
$("#joinGo").addEventListener("click", async () => {
  const ids = [...S.compare];
  const names = ids.map(i => (S.trips.find(t => t.id === i) || {}).name).join(", ");
  if (!window.confirm(`Join these into one trip?\n\n${names}\n\nYou can undo this on the trip's page.`)) return;
  S.compare = null; $("#compareBar").hidden = true;
  await fix({ action: "join", trips: ids }, "Joined into one trip.");
});
$("#compareGo").addEventListener("click", () => { const ids = [...S.compare]; S.compare = null; $("#compareBar").hidden = true; renderGrid(); go("all"); showGroup(ids, "The trips you picked"); });
function togglePick(id, card) {
  S.compare.has(id) ? S.compare.delete(id) : S.compare.add(id);
  card.querySelector(".pick").checked = S.compare.has(id); updateCompare();
}
function updateCompare() {
  const n = S.compare.size;
  $("#compareCount").textContent = n ? `${n} trip${n > 1 ? "s" : ""} picked.` : "Tick the trips you want to compare.";
  $("#compareGo").disabled = n < 2;
  $("#joinGo").disabled = n < 2;
}

/* ---------------- one trip: map ---------------- */
let map, marker, clockBox, dayMarkers = [];
function initMap() {
  if (map) return;
  map = new maplibregl.Map({
    container: "map", attributionControl: { compact: true },
    canvasContextAttributes: { preserveDrawingBuffer: true },
    style: {
      version: 8,
      sources: {
        topo: { type: "raster", tiles: ["/tiles/topo/{z}/{x}/{y}"], tileSize: 256, maxzoom: 16, attribution: "USGS The National Map" },
        photo: { type: "raster", tiles: ["/tiles/photo/{z}/{x}/{y}"], tileSize: 256, maxzoom: 16, attribution: "USGS The National Map" },
        dem: { type: "raster-dem", tiles: ["/tiles/terrain/{z}/{x}/{y}"], tileSize: 256, maxzoom: 14, encoding: "terrarium", attribution: "Terrain: Mapzen / AWS Open Data" },
        track: { type: "geojson", data: { type: "FeatureCollection", features: [] } },
      },
      layers: [
        { id: "bg", type: "background", paint: { "background-color": "#e9e6de" } },
        { id: "topo", type: "raster", source: "topo" },
        { id: "photo", type: "raster", source: "photo", layout: { visibility: "none" } },
        { id: "casing", type: "line", source: "track", layout: { "line-join": "round", "line-cap": "round" }, paint: { "line-color": "#ffffff", "line-width": 8, "line-opacity": 0.85 } },
        { id: "line", type: "line", source: "track", layout: { "line-join": "round", "line-cap": "round" }, paint: { "line-color": "#257de0", "line-width": 4.5 } },
      ],
    },
    center: [-119.6, 37.9], zoom: 8, maxPitch: 75,
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-left");
  const m = el("div", { class: "marker" });
  marker = new maplibregl.Marker({ element: m });
  clockBox = el("div", { class: "clockbox", hidden: true });
  $("#map").append(clockBox);
}
function setBase(b) {
  S.base = b;
  map.setLayoutProperty("topo", "visibility", b === "topo" ? "visible" : "none");
  map.setLayoutProperty("photo", "visibility", b === "photo" ? "visible" : "none");
  $$("[data-base]").forEach(x => x.classList.toggle("on", x.dataset.base === b));
}
function set3D(on) {
  S.d3 = on;
  $("#d3Btn").setAttribute("aria-pressed", on);
  if (on) { map.setTerrain({ source: "dem", exaggeration: 1.4 }); map.easeTo({ pitch: 62, duration: 900 }); }
  else { map.setTerrain(null); map.easeTo({ pitch: 0, bearing: 0, duration: 700 }); }
}
function shownDays() {
  const days = S.trip.analysis.days;
  return S.day ? days.filter(d => d.n === S.day) : days;
}
function colorExpr() {
  if (S.color === "day") return ["match", ["get", "day"], ...DAY_COLORS.flatMap((c, i) => [i + 1, c]), "#555"];
  const ramp = S.color === "speed" ? SPEED_RAMP : SLOPE_RAMP;
  return ["interpolate", ["linear"], ["get", S.color === "speed" ? "mph" : "slope"], ...ramp.flat()];
}
function drawTrack(fit = true) {
  const feats = [];
  for (const d of shownDays()) {
    const L = d.line;
    // where the GPS lost you for a while, leave a gap instead of drawing a straight line
    const gap = i => hav(L[i], L[i + 1]) > 0.3;
    if (S.color === "day") {
      const parts = [[]];
      L.forEach((p, i) => { parts[parts.length - 1].push([p[0], p[1]]); if (i < L.length - 1 && gap(i)) parts.push([]); });
      feats.push({ type: "Feature", properties: { day: d.n }, geometry: { type: "MultiLineString", coordinates: parts.filter(x => x.length > 1) } });
    } else for (let i = 0; i < L.length - 1; i++)
      if (!gap(i)) feats.push({ type: "Feature", properties: { day: d.n, mph: L[i][4], slope: L[i][5] }, geometry: { type: "LineString", coordinates: [[L[i][0], L[i][1]], [L[i + 1][0], L[i + 1][1]]] } });
  }
  map.getSource("track").setData({ type: "FeatureCollection", features: feats });
  map.setPaintProperty("line", "line-color", colorExpr());
  dayMarkers.forEach(m => m.remove()); dayMarkers = [];
  for (const d of shownDays()) {
    if (!d.line.length) continue;
    const end = d.line[d.line.length - 1];
    const e = el("div", { class: "daypin", title: `End of day ${d.n}`, style: `background:${dayColor(d.n)};color:#fff;border:2px solid #fff;border-radius:12px;padding:0 7px;font-weight:700;font-size:13px;box-shadow:0 1px 3px rgba(0,0,0,.4)`, text: String(d.n) });
    dayMarkers.push(new maplibregl.Marker({ element: e }).setLngLat([end[0], end[1]]).addTo(map));
    if (S.day) for (const b of d.breaks.filter(b => b.min >= 10 && b.min < 600)) {
      const be = el("div", { title: `Break at ${b.clock}`, style: "background:#fff;border:1px solid #1d1d1b;border-radius:8px;padding:0 6px;font-size:12px", text: `${b.min} min` });
      dayMarkers.push(new maplibregl.Marker({ element: be }).setLngLat([b.lon, b.lat]).addTo(map));
    }
  }
  if (fit) {
    const pts = shownDays().flatMap(d => d.line);
    if (pts.length) {
      const b = new maplibregl.LngLatBounds();
      pts.forEach(p => b.extend([p[0], p[1]]));
      map.fitBounds(b, { padding: 50, duration: 600, pitch: S.d3 ? 55 : 0 });
    }
  }
  drawLegend();
  drawProfile();
}
function drawLegend() {
  const lg = $("#legend"); lg.textContent = "";
  if (S.color === "day") shownDays().forEach(d => lg.append(el("span", {}, el("i", { style: `background:${dayColor(d.n)}` }), `Day ${d.n}`)));
  else {
    const ramp = S.color === "speed" ? SPEED_RAMP : SLOPE_RAMP;
    const grad = `linear-gradient(90deg,${ramp.map(r => r[1]).join(",")})`;
    lg.append(S.color === "speed" ? "slow" : "downhill", el("i", { class: "ramp", style: `background:${grad}` }), S.color === "speed" ? "fast (3 mph)" : "uphill");
  }
}

/* ---------------- profile ---------------- */
let prof = null;   // {pts:[{x,ele,day,min,lon,lat}], ...}
function profilePoints() {
  const out = []; let dist = 0;
  for (const d of shownDays()) {
    let prev = null;
    for (const p of d.line) {
      if (prev) dist += hav(prev, p);
      out.push({ x: dist, ele: p[2], day: d.n, min: d.t0_min + p[3], lon: p[0], lat: p[1], mph: p[4] });
      prev = p;
    }
  }
  return out;
}
function drawProfile(hoverI = null) {
  const c = $("#profile"), ctx = c.getContext("2d");
  const W = c.clientWidth, H = c.clientHeight, dpr = devicePixelRatio || 1;
  if (c.width !== W * dpr) { c.width = W * dpr; c.height = H * dpr; }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  if (!prof || prof.day !== S.day || prof.trip !== S.trip.id) prof = { pts: profilePoints(), day: S.day, trip: S.trip.id };
  const pts = prof.pts.filter(p => p.ele != null);
  if (pts.length < 2) { ctx.fillStyle = "#5f5f5a"; ctx.font = "14px system-ui"; ctx.fillText("No elevation in this track.", 12, 24); return; }
  const L = 58, R = 12, T = 12, B = 24;
  let e0 = Math.min(...pts.map(p => p.ele)), e1 = Math.max(...pts.map(p => p.ele));
  if (e1 - e0 < 200) { e0 -= 100; e1 += 100; }
  const xMax = pts[pts.length - 1].x || 1;
  const X = x => L + x / xMax * (W - L - R), Y = e => T + (1 - (e - e0) / (e1 - e0)) * (H - T - B);
  prof.X = X; prof.xMax = xMax; prof.L = L; prof.R = R;
  ctx.strokeStyle = "#ece9e1"; ctx.lineWidth = 1; ctx.fillStyle = "#5f5f5a"; ctx.font = "12px system-ui";
  for (const e of [e0, (e0 + e1) / 2, e1]) { ctx.beginPath(); ctx.moveTo(L, Y(e)); ctx.lineTo(W - R, Y(e)); ctx.stroke(); ctx.fillText(fmt(Math.round(e / 10) * 10) + " ft", 4, Y(e) + 4); }
  ctx.fillText(xMax.toFixed(1) + " mi", W - R - 42, H - 6);
  ctx.lineWidth = 2;
  let cur = null;
  for (const p of pts) {
    if (p.day !== cur) { if (cur !== null) ctx.stroke(); ctx.beginPath(); ctx.strokeStyle = dayColor(p.day); ctx.moveTo(X(p.x), Y(p.ele)); cur = p.day; }
    else ctx.lineTo(X(p.x), Y(p.ele));
  }
  ctx.stroke();
  if (hoverI != null) {
    const p = prof.pts[hoverI];
    if (p && p.ele != null) {
      ctx.strokeStyle = "#1d1d1b"; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(X(p.x), T); ctx.lineTo(X(p.x), H - B); ctx.stroke();
      ctx.fillStyle = "#fff"; ctx.strokeStyle = dayColor(p.day); ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(X(p.x), Y(p.ele), 5, 0, 7); ctx.fill(); ctx.stroke();
      const txt = `Day ${p.day} · ${clockOf(p.min)} · ${fmt(p.ele)} ft · ${p.x.toFixed(1)} mi`;
      ctx.font = "13px system-ui"; const w = ctx.measureText(txt).width + 12;
      const bx = Math.min(Math.max(X(p.x) - w / 2, L), W - R - w);
      ctx.fillStyle = "rgba(255,255,255,.95)"; ctx.fillRect(bx, T, w, 20); ctx.strokeStyle = "#dcd8cf"; ctx.strokeRect(bx, T, w, 20);
      ctx.fillStyle = "#1d1d1b"; ctx.fillText(txt, bx + 6, T + 14);
    }
  }
}
function nearestProfileIndex(clientX) {
  const c = $("#profile"), r = c.getBoundingClientRect();
  const x = (clientX - r.left - prof.L) / (r.width - prof.L - prof.R) * prof.xMax;
  let best = 0, bd = Infinity;
  prof.pts.forEach((p, i) => { const d = Math.abs(p.x - x); if (d < bd) { bd = d; best = i; } });
  return best;
}
$("#profile").addEventListener("mousemove", e => {
  if (!prof || S.play) return;
  const i = nearestProfileIndex(e.clientX), p = prof.pts[i];
  drawProfile(i); marker.setLngLat([p.lon, p.lat]).addTo(map);
});
$("#profile").addEventListener("mouseleave", () => { if (!S.play) { drawProfile(); marker.remove(); } });
$("#profile").addEventListener("click", e => { if (!prof) return; const p = prof.pts[nearestProfileIndex(e.clientX)]; map.easeTo({ center: [p.lon, p.lat], zoom: Math.max(map.getZoom(), 14) }); });
window.addEventListener("resize", () => S.trip && drawProfile());

/* ---------------- Play ---------------- */
function startPlay(onFrame, onEnd) {
  stopPlay();
  const pts = profilePoints();
  if (pts.length < 2) return;
  const total = pts[pts.length - 1].x;
  const secs = Math.min(90, Math.max(20, 14 * shownDays().length));
  const st = { pts, i: 0, t0: performance.now(), secs, total, bearing: map.getBearing(), onFrame, onEnd };
  S.play = st;
  $("#playBtn").textContent = "■ Stop";
  marker.setLngLat([pts[0].lon, pts[0].lat]).addTo(map); clockBox.hidden = false;
  if (S.d3) map.easeTo({ pitch: 62, zoom: Math.max(13, Math.min(map.getZoom(), 14.5)), duration: 0 });
  const step = now => {
    if (S.play !== st) return;
    const f = Math.min(1, (now - st.t0) / 1000 / secs);
    const x = f * total;
    while (st.i < pts.length - 1 && pts[st.i + 1].x < x) st.i++;
    const p = pts[st.i];
    marker.setLngLat([p.lon, p.lat]);
    clockBox.textContent = `Day ${p.day} · ${clockOf(p.min)}${p.ele != null ? " · " + fmt(p.ele) + " ft" : ""}`;
    if (S.d3) {
      const ahead = pts[Math.min(pts.length - 1, st.i + 12)];
      const want = Math.atan2((ahead.lon - p.lon) * Math.cos(p.lat * Math.PI / 180), ahead.lat - p.lat) * 180 / Math.PI;
      let diff = ((want - st.bearing + 540) % 360) - 180;
      st.bearing += diff * 0.03;
      map.jumpTo({ center: [p.lon, p.lat], bearing: st.bearing });
    } else if (!map.getBounds().contains([p.lon, p.lat])) map.panTo([p.lon, p.lat], { duration: 400 });
    drawProfile(st.i);
    if (st.onFrame) st.onFrame(p);
    if (f >= 1) { const end = st.onEnd; stopPlay(); if (end) end(); return; }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
function stopPlay() {
  if (!S.play) return;
  S.play = null;
  $("#playBtn").textContent = "▶ Play";
  clockBox && (clockBox.hidden = true);
}
$("#playBtn").addEventListener("click", () => S.play ? stopPlay() : startPlay());

/* ---------------- one trip: page ---------------- */
async function openTrip(id, push = true) {
  initMap();
  S.trip = null; S.day = 0;
  go("trip", false);
  $("#tTitle").textContent = "Opening…";
  ["#tWhen", "#tStats", "#dayBtns", "#dayInfo", "#insights", "#fixes", "#made", "#recordings"].forEach(s => $(s).textContent = "");
  let d;
  try { d = await api("/api/trip/" + id); } catch (e) { $("#tTitle").textContent = "Could not open this trip: " + e.message; return; }
  S.trip = d;
  if (push) history.pushState({ view: "trip", trip: id }, "", "#trip=" + id);
  renderTrip();
  const draw = () => { if (S.trip !== d) return; if (map.isStyleLoaded()) drawTrack(true); else setTimeout(draw, 100); };
  draw();
}
function renderTrip() {
  const d = S.trip, t = d.trip, a = d.analysis, j = d.journal;
  $("#tTitle").textContent = j.title || t.name;
  const first = a.days.length ? a.days[0].date : t.start, last = a.days.length ? a.days[a.days.length - 1].date : t.end;
  $("#tWhen").textContent = `${niceDate(first, true)}${last && last !== first ? " to " + niceDate(last, true) : ""} · ${t.region || ""}`;
  const tot = a.total;
  const st = $("#tStats"); st.textContent = "";
  for (const [k, v] of [["Miles", tot.mi], ["Days", tot.days], ["Climbing", tot.gain_ft ? fmt(tot.gain_ft) + " ft" : "–"], ["Highest", tot.high_ft ? fmt(tot.high_ft) + " ft" : "–"], ["Hours walking", tot.moving_h ?? "–"]])
    st.append(el("div", { class: "stat" }, k, el("b", { text: String(v) })));
  const db = $("#dayBtns"); db.textContent = "";
  db.append(el("button", { class: "on", "data-day": 0, text: "Whole trip", onclick: () => pickDay(0) }));
  for (const day of a.days) db.append(el("button", { "data-day": day.n, style: `border-color:${dayColor(day.n)}`, onclick: () => pickDay(day.n), title: niceDate(day.date, true) },
    el("span", { class: "sw", style: `background:${dayColor(day.n)}` }), `Day ${day.n}`));
  const ins = $("#insights"); ins.textContent = "";
  (a.insights.length ? a.insights : [a.no_times ? "This track has no times in it, so there is nothing to say about pace." : "Nothing stands out on this one."]).forEach(s => ins.append(el("li", { text: s })));
  $("#story").value = j.story || "";
  $("#notes").value = j.notes || "";
  $("#private").checked = !!j.private;
  renderFixes(); renderDayInfo(); renderRecordings(); renderMade(); renderFixCard();
}
function pickDay(n) {
  S.day = n; stopPlay();
  $$("#dayBtns button").forEach(b => b.classList.toggle("on", +b.dataset.day === n));
  renderDayInfo(); drawTrack(true);
}
function renderDayInfo() {
  const box = $("#dayInfo"); box.textContent = "";
  const a = S.trip.analysis;
  if (!S.day) {
    if (!a.days.length) { box.append(el("p", { class: "muted", text: "No timed track for this trip." })); return; }
    const tb = el("table", {}, el("tr", {}, el("th", { text: "Day" }), el("th", { class: "num", text: "Miles" }), el("th", { class: "num", text: "Climb" }), el("th", { class: "num", text: "Walking" }), el("th", { class: "num", text: "Pace*" })));
    const rows = [...a.days.map(d => ({ date: d.date, d })), ...a.missing.map(m => ({ date: m.date, m }))].sort((x, y) => x.date < y.date ? -1 : 1);
    for (const r of rows) {
      if (r.m) tb.append(el("tr", {}, el("td", { colspan: 5, class: "muted", text: `${niceDate(r.date)}: no track. Next camp ${r.m.moved_mi} mi away.` })));
      else tb.append(el("tr", {}, el("td", {}, el("span", { class: "sw", style: `display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:6px;background:${dayColor(r.d.n)}` }), `${r.d.n} · ${r.d.weekday} ${niceDate(r.d.date).replace(/, \d{4}$/, "")}`),
        el("td", { class: "num", text: r.d.mi }), el("td", { class: "num", text: r.d.gain_ft != null ? fmt(r.d.gain_ft) + " ft" : "–" }),
        el("td", { class: "num", text: r.d.moving_h + " h" }), el("td", { class: "num", text: r.d.pace_pct ? r.d.pace_pct + "%" : "–" })));
    }
    box.append(tb, el("p", { class: "muted", text: "*Pace: your speed compared with your usual speed on the same steepness. 100% is a normal day for you." }));
    return;
  }
  const d = a.days.find(x => x.n === S.day);
  box.append(el("h4", { text: `Day ${d.n}: ${niceDate(d.date, true)}` }),
    el("div", { text: `${d.mi} miles${d.gain_ft != null ? `, up ${fmt(d.gain_ft)} ft, down ${fmt(d.loss_ft)} ft` : ""}. On the trail ${d.start} to ${d.end}, ${d.moving_h} hours moving.` }),
    d.pace_pct ? el("div", { class: "muted", text: `Pace ${d.pace_pct}% of your usual for this ground${d.pace_up ? ` (climbs ${d.pace_up}%` : ""}${d.pace_down ? `, descents ${d.pace_down}%` : ""}${d.pace_up ? ")" : ""}.` }) : null);
  const br = d.breaks.filter(b => b.min < 600);
  if (br.length) box.append(el("div", { class: "muted", text: "Breaks of 10 minutes or more:" }),
    el("ul", { class: "breaks" }, br.map(b => el("li", { text: `${b.clock}: ${b.min >= 60 ? Math.floor(b.min / 60) + " h " + (b.min % 60) + " min" : b.min + " min"}${b.ele_ft ? ` at ${fmt(b.ele_ft)} ft` : ""}` }))));
  const ta = el("textarea", { rows: 3, placeholder: `What happened on day ${d.n}?` });
  ta.value = (S.trip.journal.day_notes || {})[d.date] || "";
  ta.addEventListener("input", debounce(() => { S.trip.journal.day_notes = { ...(S.trip.journal.day_notes || {}), [d.date]: ta.value }; save({ day_notes: S.trip.journal.day_notes }); }, 700));
  box.append(el("label", {}, "Notes for this day", ta));
}
function renderFixes() {
  const f = $("#fixes"); f.textContent = "";
  const fx = S.trip.analysis.fixes;
  const on = fx.filter(x => x.on && x.id !== "wobble");
  $("#cleanSum").textContent = on.length ? `(${on.length} fix${on.length > 1 ? "es" : ""} made)` : "(nothing needed)";
  if (!fx.length) f.append(el("p", { class: "muted", text: "This track looked clean. Nothing was changed." }));
  for (const x of fx) {
    const cb = el("input", { type: "checkbox", checked: x.on });
    cb.addEventListener("change", async () => {
      const off = new Set(S.trip.journal.cleanup_off || []);
      cb.checked ? off.delete(x.id) : off.add(x.id);
      await save({ cleanup_off: [...off] });
      toast("Working that out again…");
      const d = await api("/api/trip/" + S.trip.id);
      S.trip = d; renderTrip(); drawTrack(false);
    });
    const detail = x.n ? ` (${x.n} points${x.mi ? ", " + x.mi + " miles" : ""})` : "";
    f.append(el("label", { class: "fix" }, cb, el("span", { text: x.label + detail })));
  }
}
async function save(changes) {
  try { await api("/api/trip/" + S.trip.id, { json: changes }); Object.assign(S.trip.journal, changes); }
  catch (e) { toast("Could not save: " + e.message, 6000); }
}
$("#story").addEventListener("input", debounce(e => save({ story: e.target.value }), 700));
$("#notes").addEventListener("input", debounce(e => save({ notes: e.target.value }), 700));
$("#private").addEventListener("change", e => save({ private: e.target.checked }));
$("#tTitle").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); } });
$("#tTitle").addEventListener("blur", e => {
  const v = e.target.textContent.trim();
  if (S.trip && v && v !== (S.trip.journal.title || S.trip.trip.name)) {
    // the name is shared with the route planner; an older journal-only title is cleared
    api("/api/fix", { json: { action: "set", trip: S.trip.id, name: v } }).then(() => { if (S.trip.journal.title) save({ title: "" }); S.trip.trip.name = v; const t = S.trips.find(x => x.id === S.trip.id); if (t) t.name = v; renderGrid(); renderFixCard(); })
      .catch(e => toast("Could not rename: " + e.message, 6000));
  }
});
$("#d3Btn").addEventListener("click", () => set3D(!S.d3));
$$("[data-color]").forEach(b => b.addEventListener("click", () => { S.color = b.dataset.color; $$("[data-color]").forEach(x => x.classList.toggle("on", x === b)); drawTrack(false); }));
$$("[data-base]").forEach(b => b.addEventListener("click", () => setBase(b.dataset.base)));

/* ---------------- fixing the automatic sorting ---------------- */
async function fix(body, done) {
  stopPlay();
  let r;
  try { r = await api("/api/fix", { json: body }); }
  catch (e) { toast("Could not do that: " + e.message, 6000); return; }
  toast(done);
  await loadTrips();
  if (r.trip) openTrip(r.trip); else go("trips");
}
function renderFixCard() {
  const d = S.trip;
  $("#fixSum").textContent = d.fixed ? "(fixed by you)" : "";
  $("#resetBtn").hidden = !d.fixed;
  $$("[data-type]").forEach(b => b.classList.toggle("on", b.dataset.type === d.trip.type));
  const sel = $("#joinWith"); sel.textContent = "";
  sel.append(el("option", { value: "", text: "Join with another trip…" }));
  for (const o of d.others) sel.append(el("option", { value: o.id, text: `${o.name} (${niceDate(o.start)})` }));
  $("#hideBtn").textContent = d.trip.hidden ? "Show this trip in the list again" : "Hide this trip";
  const box = $("#trackList"); box.textContent = "";
  for (const t of d.tracks) {
    const move = el("select", { "aria-label": "Move to another trip" }, el("option", { value: "", text: "Move to another trip…" }),
      d.others.map(o => el("option", { value: o.id, text: `${o.name} (${niceDate(o.start)})` })));
    move.addEventListener("change", () => move.value && fix({ action: "move", trip: d.id, tracks: [t.id], to: move.value }, "Moved."));
    box.append(el("div", { class: "trk" },
      el("div", { class: "tt" }, el("b", { text: t.date ? niceDate(t.date) : "No date" }), ` · ${t.mi} mi · ${t.name || ""}`),
      el("div", { class: "muted", text: t.file }),
      el("div", { class: "row wrap" },
        d.tracks.length > 1 ? el("button", { text: "Make it its own trip", onclick: () => fix({ action: "split", trip: d.id, tracks: [t.id] }, "Split off into its own trip.") }) : null,
        move,
        el("button", { class: "quiet", text: "Not a trip", title: "A GPS left on at home, a test, a mistake. It is left out of trips and totals.",
          onclick: () => window.confirm("Leave this GPS track out of your trips? You can bring it back from Hidden.") && fix({ action: "ignore", tracks: [t.id] }, "Left out. Find it under Hidden to bring it back.") }))));
  }
}
$$("[data-type]").forEach(b => b.addEventListener("click", () => fix({ action: "set", trip: S.trip.id, type: b.dataset.type }, "Changed.")));
$("#joinBtn").addEventListener("click", () => { const v = $("#joinWith").value; if (v) fix({ action: "join", trips: [S.trip.id, v] }, "Joined into one trip."); else toast("Pick a trip in the list first."); });
$("#hideBtn").addEventListener("click", () => fix({ action: "set", trip: S.trip.id, hidden: !S.trip.trip.hidden }, S.trip.trip.hidden ? "It is back in the list." : "Hidden. Find it under Hidden to bring it back."));
$("#resetBtn").addEventListener("click", () => window.confirm("Undo every fix you made to this trip and go back to the automatic sorting?") && fix({ action: "reset", trip: S.trip.id }, "Back to the automatic sorting."));
async function renderHidden(g) {
  const h = await api("/api/hidden").catch(() => ({ trips: [], tracks: [] }));
  if (S.kind !== "hidden") return;
  const box = el("div", { style: "grid-column:1/-1;max-width:760px" });
  box.append(el("h3", { text: "GPS tracks you said are not a trip" }));
  if (!h.tracks.length) box.append(el("p", { class: "muted", text: "None." }));
  for (const t of h.tracks) box.append(el("div", { class: "hiddenrow" },
    el("div", {}, el("b", { text: t.date ? niceDate(t.date) : "No date" }), ` · ${t.mi} mi · ${t.name || ""}`, el("div", { class: "muted", text: t.file })),
    el("button", { text: "It is a trip after all", onclick: () => fix({ action: "unignore", tracks: [t.id] }, "Brought back.") })));
  box.append(el("h3", { text: "Hidden trips" }));
  if (!h.trips.length) box.append(el("p", { class: "muted", text: "None." }));
  for (const t of h.trips) box.append(el("div", { class: "hiddenrow" },
    el("div", {}, el("b", { text: t.name }), el("div", { class: "muted", text: `${niceDate(t.start)} · ${t.mi} mi · ${t.why}` })),
    el("button", { text: "Open", onclick: () => openTrip(t.id) })));
  g.append(box);
}

/* ---------------- stories out loud ---------------- */
let rec = null;
$("#recBtn").addEventListener("click", async () => {
  if (rec) { rec.stop(); return; }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch (e) { toast("The browser could not use the microphone. Check that one is plugged in and allowed.", 6000); return; }
  const type = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm"].find(t => MediaRecorder.isTypeSupported(t)) || "";
  const chunks = [];
  rec = new MediaRecorder(stream, type ? { mimeType: type } : {});
  rec.ondataavailable = e => e.data.size && chunks.push(e.data);
  rec.onstop = async () => {
    stream.getTracks().forEach(t => t.stop());
    const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
    rec = null; $("#recBtn").textContent = "● Record a story"; $("#recState").textContent = "Saving…";
    const day = S.day ? S.trip.analysis.days.find(d => d.n === S.day) : null;
    const label = day ? `Day ${day.n}, ${niceDate(day.date)}` : "The whole trip";
    const q = new URLSearchParams({ label, ...(day ? { day: day.date } : {}) });
    try {
      await fetch(`/api/trip/${S.trip.id}/recording?${q}`, { method: "POST", headers: { "Content-Type": blob.type }, body: blob });
      const d = await api("/api/trip/" + S.trip.id); S.trip.journal = d.journal; renderRecordings();
      $("#recState").textContent = "Saved."; markStory();
    } catch (e) { $("#recState").textContent = "Could not save: " + e.message; }
  };
  rec.start();
  $("#recBtn").textContent = "■ Stop recording"; $("#recState").textContent = "Recording… talk as long as you like.";
});
function renderRecordings() {
  const box = $("#recordings"); box.textContent = "";
  for (const r of S.trip.journal.recordings || [])
    box.append(el("div", { class: "rec" }, el("span", { text: r.label || "Story" }), el("audio", { controls: true, preload: "none", src: "/media/" + r.file.split("/").map(encodeURIComponent).join("/") })));
}
function markStory() { const t = S.trips.find(x => x.id === S.trip.id); if (t && !t.story) { t.story = true; renderGrid(); } }
$("#story").addEventListener("change", markStory);

/* ---------------- Make ---------------- */
function renderMade() {
  const box = $("#made"); box.textContent = "";
  for (const m of S.trip.journal.made || [])
    box.append(el("a", { href: "/media/" + m.file.split("/").map(encodeURIComponent).join("/"), target: "_blank", rel: "noopener", text: "Open " + m.name }));
  if (S.trip.journal.folder) box.append(el("div", { class: "muted", text: "Saved in " + S.trip.journal.folder }));
}
async function refreshJournal() { const d = await api("/api/trip/" + S.trip.id); S.trip.journal = d.journal; renderMade(); }
$("#makePage").addEventListener("click", async () => {
  try { const r = await api(`/api/trip/${S.trip.id}/page`, { json: {} }); window.open(r.url, "_blank", "noopener"); toast("Trip page saved. It is also on the Start here page."); refreshJournal(); }
  catch (e) { toast("Could not make the page: " + e.message, 6000); }
});
function titleBand(ctx, W, H, band) {
  const t = S.trip, tot = t.analysis.total;
  ctx.fillStyle = "rgba(255,255,255,.93)"; ctx.fillRect(0, H - band, W, band);
  ctx.fillStyle = "#1d1d1b"; ctx.font = `700 ${Math.round(band * 0.34)}px Georgia, serif`;
  ctx.fillText(t.journal.title || t.trip.name, band * 0.3, H - band * 0.52);
  ctx.font = `${Math.round(band * 0.19)}px system-ui, sans-serif`; ctx.fillStyle = "#3d3d3a";
  ctx.fillText(`${niceDate(t.trip.start, true)}  ·  ${tot.mi} miles  ·  ${tot.days} days  ·  ${tot.gain_ft ? fmt(tot.gain_ft) + " ft of climbing" : ""}`, band * 0.3, H - band * 0.18);
}
function drawMapInto(ctx, W, H) {
  const src = map.getCanvas();
  const s = Math.max(W / src.width, H / src.height);
  const ox = (W - src.width * s) / 2, oy = (H - src.height * s) / 2;
  ctx.drawImage(src, ox, oy, src.width * s, src.height * s);
  const k = src.width / src.clientWidth * s;   // CSS pixels on the map -> pixels in the picture
  return ll => { const q = map.project(ll); return [ox + q.x * k, oy + q.y * k]; };
}
$("#makeCard").addEventListener("click", async () => {
  map.triggerRepaint();
  await new Promise(r => { map.once("idle", r); setTimeout(r, 4000); });
  const W = 1800, H = 1200, c = el("canvas", { width: W, height: H }), ctx = c.getContext("2d");
  ctx.fillStyle = "#e9e6de"; ctx.fillRect(0, 0, W, H);
  drawMapInto(ctx, W, H); titleBand(ctx, W, H, 190);
  const blob = await new Promise(r => c.toBlob(r, "image/png"));
  try { const r = await fetch(`/api/trip/${S.trip.id}/made?name=postcard.png`, { method: "POST", headers: { "Content-Type": "image/png" }, body: blob }); const j = await r.json(); window.open(j.url, "_blank", "noopener"); toast("Postcard saved."); refreshJournal(); }
  catch (e) { toast("Could not save the postcard: " + e.message, 6000); }
});
$("#makeVideo").addEventListener("click", async () => {
  if (S.play) stopPlay();
  const W = 1280, H = 720, c = el("canvas", { width: W, height: H }), ctx = c.getContext("2d");
  const type = ["video/mp4;codecs=avc1", "video/mp4", "video/webm;codecs=vp9", "video/webm"].find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t));
  if (!type) { toast("This browser cannot record video. Try Chrome or Edge.", 6000); return; }
  const stream = c.captureStream(30), chunks = [];
  const mr = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 6e6 });
  mr.ondataavailable = e => e.data.size && chunks.push(e.data);
  const ext = type.startsWith("video/mp4") ? "mp4" : "webm";
  mr.onstop = async () => {
    const blob = new Blob(chunks, { type: type.split(";")[0] });
    toast("Saving the video…");
    try { const r = await fetch(`/api/trip/${S.trip.id}/made?name=video.${ext}`, { method: "POST", headers: { "Content-Type": blob.type }, body: blob }); const j = await r.json(); window.open(j.url, "_blank", "noopener"); toast("Video saved."); refreshJournal(); }
    catch (e) { toast("Could not save the video: " + e.message, 6000); }
  };
  const frame = p => {
    ctx.fillStyle = "#e9e6de"; ctx.fillRect(0, 0, W, H); const at = drawMapInto(ctx, W, H);
    if (p) { const [x, y] = at([p.lon, p.lat]); ctx.lineWidth = 5; ctx.strokeStyle = "#1d1d1b"; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(x, y, 11, 0, 7); ctx.fill(); ctx.stroke(); }
    titleBand(ctx, W, H, 110);
    if (p) { ctx.font = "600 30px system-ui, sans-serif"; const s = `Day ${p.day} · ${clockOf(p.min)}`; ctx.fillStyle = "rgba(255,255,255,.92)"; ctx.fillRect(24, 24, ctx.measureText(s).width + 32, 52); ctx.fillStyle = "#1d1d1b"; ctx.fillText(s, 40, 61); }
  };
  toast("Recording the video. It takes as long as the Play.", 5000);
  frame(null); mr.start(250);
  startPlay(p => { frame(p); }, () => setTimeout(() => mr.stop(), 600));
});

/* ---------------- All my trips ---------------- */
async function showAll() {
  const d = await api("/api/everything").catch(() => null);
  if (!d) return;
  const box = $("#years"); box.textContent = "";
  const maxMi = Math.max(...d.years.map(y => y.mi), 1);
  const bars = el("div", { class: "bars", role: "img", "aria-label": "Miles per year" });
  for (const y of d.years) bars.append(el("div", { class: "b", title: `${y.year}: ${y.mi} miles, ${y.trips} trips, ${y.nights} nights out` },
    el("span", { style: `height:${Math.max(2, y.mi / maxMi * 150)}px` }), `'${y.year.slice(2)}`));
  const tot = d.years.reduce((a, y) => ({ mi: a.mi + y.mi, trips: a.trips + y.trips, nights: a.nights + y.nights, gain: a.gain + y.gain_ft }), { mi: 0, trips: 0, nights: 0, gain: 0 });
  box.append(el("div", { class: "card" },
    el("h3", { text: "Miles per year" }), bars,
    el("p", { text: `${tot.trips} trips, ${fmt(Math.round(tot.mi))} miles, ${fmt(tot.nights)} nights out, ${fmt(tot.gain)} feet of climbing since ${d.years[0] ? d.years[0].year : ""}.` }),
    el("details", {}, el("summary", { text: "Show as a table" }),
      el("table", {}, el("tr", {}, ["Year", "Trips", "Nights", "Miles", "Climbing (ft)"].map((h, i) => el("th", { class: i ? "num" : "", text: h }))),
        d.years.map(y => el("tr", {}, el("td", { text: y.year }), el("td", { class: "num", text: y.trips }), el("td", { class: "num", text: y.nights }), el("td", { class: "num", text: y.mi }), el("td", { class: "num", text: fmt(y.gain_ft) })))))));
  $("#curveNote").textContent = d.curve_n ? `From ${fmt(d.curve_n)} stretches of a quarter kilometer from your own tracks. Stops are left out.` : "Still working this out from your tracks. Come back in a minute.";
  const names = ["Very steep down", "Steep down", "Downhill", "Gentle down", "Flat", "Gentle up", "Uphill", "Steep up", "Very steep up"];
  $("#curve").textContent = "";
  $("#curve").append(el("table", {}, el("tr", {}, el("th", { text: "Ground" }), el("th", { text: "Slope" }), el("th", { class: "num", text: "Your speed" })),
    d.curve.map((c, i) => el("tr", {}, el("td", { text: names[i] || "" }), el("td", { class: "muted", text: `${c[0]}% to ${c[1] > 90 ? "more" : c[1] + "%"}` }), el("td", { class: "num", text: (c[2] / 1.609).toFixed(1) + " mph" })))));
  $("#dataPath").textContent = S.dataPath ? "Folder: " + S.dataPath : "";
}
function presetIds(p) {
  const bp = S.trips.filter(t => t.type === "backpack" && !t.auto_hidden && t.days >= 2);
  if (p === "summer") return bp.filter(t => { const m = +t.start.slice(5, 7); return m >= 6 && m <= 9 && t.lat > 35.5 && t.lat < 39.6 && t.lon > -120.7 && t.lon < -117.5; });
  if (p === "recent") { const y = new Date().getFullYear() - 5; return bp.filter(t => +t.start.slice(0, 4) >= y); }
  return bp;
}
$$("#groupPresets button").forEach(b => b.addEventListener("click", () => showGroup(presetIds(b.dataset.preset).map(t => t.id), b.textContent)));
async function showGroup(ids, label) {
  const sb = $("#groupSentences"), tb = $("#groupTable");
  sb.textContent = ""; tb.textContent = "";
  if (!ids.length) { sb.append(el("li", { text: "No trips in that group." })); return; }
  sb.append(el("li", { class: "muted", text: `Working out ${ids.length} trips…` }));
  const g = await api("/api/group?ids=" + ids.join(",")).catch(e => ({ rows: [], sentences: ["Could not work it out: " + e.message] }));
  sb.textContent = "";
  sb.append(el("li", { class: "muted", text: label + ":" }));
  (g.sentences.length ? g.sentences : ["Not enough timed tracks to say much."]).forEach(s => sb.append(el("li", { text: s })));
  tb.append(el("table", {}, el("tr", {}, ["Trip", "Days", "Miles", "Climbing", "Pace each day*"].map((h, i) => el("th", { class: i && i < 4 ? "num" : "", text: h }))),
    g.rows.map(r => el("tr", {},
      el("td", {}, el("button", { class: "linkish", text: r.name, onclick: () => openTrip(r.id) }), el("div", { class: "muted", text: niceDate(r.start) })),
      el("td", { class: "num", text: r.total.days }), el("td", { class: "num", text: r.total.mi }), el("td", { class: "num", text: fmt(r.total.gain_ft) + " ft" }),
      el("td", { text: r.days.map(d => d.pace_pct ? d.pace_pct + "%" : "–").join(" · ") + (r.missing ? `  (+${r.missing} day${r.missing > 1 ? "s" : ""} with no track)` : "") })))),
    el("p", { class: "muted", text: "*Pace: speed compared with your usual speed on the same steepness, day 1 first." }));
}
$("#sendProfile").addEventListener("click", async () => {
  $("#profileState").textContent = "Working…";
  try { const r = await api("/api/hiker-profile", { json: {} }); $("#profileState").textContent = r.ok ? "Sent. The route planner can read it now." : "Could not find the route planner folder."; }
  catch (e) { $("#profileState").textContent = "Could not send: " + e.message; }
});
$("#openStartHere").addEventListener("click", async () => { const r = await api("/api/start-here", { json: {} }); window.open(r.url, "_blank", "noopener"); });
$("#openFolder").addEventListener("click", async () => { const r = await api("/api/open-folder", { json: {} }); if (!r.ok) toast("The folder is " + r.path, 6000); });

/* ---------------- Someday ---------------- */
let wishes = [], wmap = null, wpin = null, wEditing = null;
async function showSomeday() { wishes = await api("/api/wishlist").catch(() => []); renderWishes(); }
function renderWishes() {
  const box = $("#wishes"); box.textContent = "";
  if (!wishes.length) box.append(el("p", { class: "muted", text: "Nothing here yet." }));
  wishes.forEach((w, i) => box.append(el("div", { class: "card wish" },
    el("h3", { text: w.name || "A trip" }),
    el("div", { class: "muted", text: [w.where, w.when, w.who].filter(Boolean).join(" · ") }),
    w.notes ? el("p", { text: w.notes }) : null,
    w.link && /^https:\/\//.test(w.link) ? el("a", { href: w.link, target: "_blank", rel: "noopener noreferrer", text: "Link" }) : null,
    el("div", { class: "row" },
      el("button", { class: "primary", text: w.sent ? "Send to the route planner again" : "Plan this", onclick: () => planThis(i) }),
      el("button", { text: "Edit", onclick: () => editWish(i) }),
      el("button", { class: "quiet", text: "Remove", onclick: () => { if (confirmRemove(w)) { wishes.splice(i, 1); saveWishes(); } } })),
    w.sent ? el("div", { class: "muted", text: `Sent to the route planner on ${w.sent}.` }) : null)));
}
function confirmRemove(w) { return window.confirm(`Remove "${w.name || "this trip"}" from Someday?`); }
async function saveWishes() { await api("/api/wishlist", { json: { items: wishes } }); renderWishes(); }
async function planThis(i) {
  try { const r = await api("/api/plan", { json: wishes[i] }); wishes[i].sent = new Date().toLocaleDateString(); await saveWishes(); toast("Sent. It is in the route planner's wishlist folder: " + r.path, 6000); }
  catch (e) { toast("Could not send: " + e.message, 6000); }
}
function editWish(i) {
  wEditing = i; const w = i == null ? {} : wishes[i];
  $("#wishForm").hidden = false;
  for (const k of ["Name", "Where", "When", "Who", "Link", "Notes"]) $("#w" + k).value = w[k.toLowerCase()] || "";
  if (!wmap) {
    wmap = new maplibregl.Map({ container: "wMap", style: { version: 8, sources: { topo: { type: "raster", tiles: ["/tiles/topo/{z}/{x}/{y}"], tileSize: 256, maxzoom: 16, attribution: "USGS" } }, layers: [{ id: "bg", type: "background", paint: { "background-color": "#e9e6de" } }, { id: "topo", type: "raster", source: "topo" }] }, center: [-119.2, 37.5], zoom: 6 });
    wpin = new maplibregl.Marker({ color: "#30638e" });
    wmap.on("click", e => { wpin.setLngLat(e.lngLat).addTo(wmap); });
  }
  setTimeout(() => wmap.resize(), 0);
  if (w.lat != null) { wpin.setLngLat([w.lon, w.lat]).addTo(wmap); wmap.jumpTo({ center: [w.lon, w.lat], zoom: 10 }); } else wpin.remove();
  $("#wName").focus();
}
$("#wishAdd").addEventListener("click", () => editWish(null));
$("#wCancel").addEventListener("click", () => { $("#wishForm").hidden = true; });
$("#wSave").addEventListener("click", async () => {
  const w = {};
  for (const k of ["Name", "Where", "When", "Who", "Link", "Notes"]) w[k.toLowerCase()] = $("#w" + k).value.trim();
  const ll = wpin && wpin._map ? wpin.getLngLat() : null;
  if (ll) { w.lat = +ll.lat.toFixed(5); w.lon = +ll.lng.toFixed(5); }
  if (wEditing == null) wishes.unshift({ ...w, added: new Date().toISOString().slice(0, 10) }); else Object.assign(wishes[wEditing], w);
  $("#wishForm").hidden = true; await saveWishes();
});

/* ---------------- start ---------------- */
$("#quitBtn").addEventListener("click", async () => {
  await fetch("/api/quit", { method: "POST" }).catch(() => {});
  document.body.textContent = "";
  document.body.append(el("p", { style: "padding:40px;font-size:1.2em", text: "Trip Journal has stopped. You can close this tab. Click the Trip Journal icon to start it again." }));
});
(async () => {
  try { await loadTrips(); } catch (e) { $("#grid").append(el("p", { text: "Could not read the trip library: " + e.message })); }
  const m = location.hash.match(/^#trip=(\w+)/);
  if (m) openTrip(m[1], false);
  else { const v = location.hash.slice(1); go(["all", "someday"].includes(v) ? v : "trips", false); }
  history.replaceState({ view: m ? "trip" : (location.hash.slice(1) || "trips"), trip: m && m[1] }, "", location.hash || "#trips");
})();
