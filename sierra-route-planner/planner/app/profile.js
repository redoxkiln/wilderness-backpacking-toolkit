/* Elevation profile under the map, linked to it.
   Profile.show(map, segments): segments = [{label, color, pts: [[lat, lon, ele_ft], ...]}] in order.
   Hover the profile to see that spot on the map; drag across it to measure a stretch (miles,
   climb, descent, steepest grade); Profile.select(i) measures one segment (a day or a leg). */
(function () {
  'use strict';
  var box = document.getElementById('profile');
  var map = null, data = null, sel = null, drag = null, dot = null, hiLine = null;
  var W = 0, H = 150, PAD = { l: 52, r: 12, t: 14, b: 22 };
  var MI = 1609.344;

  function hav(a, b) {
    var R = 6371000, rad = Math.PI / 180, dLat = (b[0] - a[0]) * rad, dLon = (b[1] - a[1]) * rad;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function fmt(x, d) { return (Math.round(x * Math.pow(10, d || 0)) / Math.pow(10, d || 0)).toLocaleString('en-US'); }

  function build(segs) {
    var pts = [], bounds = [], dist = 0, prev = null;
    segs.forEach(function (s, si) {
      var start = pts.length;
      prev = null;                       // the gap between days (or legs) is not walked
      s.pts.forEach(function (p) {
        if (p[2] == null) return;
        if (prev) dist += hav(prev, p) / MI;
        pts.push({ d: dist, z: p[2], lat: p[0], lon: p[1], seg: si });
        prev = p;
      });
      bounds.push({ i0: start, i1: pts.length - 1, label: s.label, color: s.color });
    });
    if (pts.length < 2) return null;
    var zs = pts.map(function (p) { return p.z; });
    var zmin = Math.min.apply(null, zs), zmax = Math.max.apply(null, zs);
    var span = Math.max(200, zmax - zmin), padz = span * 0.08;
    return { pts: pts, segs: bounds, zmin: zmin - padz, zmax: zmax + padz, dmax: pts[pts.length - 1].d || 0.01 };
  }

  function x(d) { return PAD.l + (W - PAD.l - PAD.r) * d / data.dmax; }
  function y(z) { return PAD.t + (H - PAD.t - PAD.b) * (1 - (z - data.zmin) / (data.zmax - data.zmin)); }
  function idxAt(px) {
    var d = (px - PAD.l) / (W - PAD.l - PAD.r) * data.dmax, lo = 0, hi = data.pts.length - 1;
    while (hi - lo > 1) { var m = (lo + hi) >> 1; if (data.pts[m].d < d) lo = m; else hi = m; }
    return Math.abs(data.pts[lo].d - d) < Math.abs(data.pts[hi].d - d) ? lo : hi;
  }

  // climb and descent with a small dead band, so GPS jitter doesn't add up to fake climbing
  function stats(i0, i1) {
    var up = 0, down = 0, ref = data.pts[i0].z, steep = 0, win = 0.1;
    for (var i = i0 + 1; i <= i1; i++) {
      if (data.pts[i].seg !== data.pts[i - 1].seg) { ref = data.pts[i].z; continue; }   // not walked
      var dz = data.pts[i].z - ref;
      if (dz > 10) { up += dz; ref = data.pts[i].z; } else if (dz < -10) { down -= dz; ref = data.pts[i].z; }
    }
    for (var j = i0, k = i0; j <= i1; j++) {        // steepest 0.1 mi stretch
      while (k < i1 && data.pts[k].d - data.pts[j].d < win) k++;
      var dd = data.pts[k].d - data.pts[j].d;
      if (dd >= win * 0.8 && data.pts[k].seg === data.pts[j].seg) steep = Math.max(steep, Math.abs(data.pts[k].z - data.pts[j].z) / (dd * 5280));
    }
    var zs = data.pts.slice(i0, i1 + 1).map(function (p) { return p.z; });
    return { mi: data.pts[i1].d - data.pts[i0].d, up: up, down: down, steep: steep * 100,
      hi: Math.max.apply(null, zs), lo: Math.min.apply(null, zs) };
  }

  function render() {
    if (!data) return;
    W = box.clientWidth || 600;
    var out = ['<svg width="' + W + '" height="' + H + '" class="prof">'];
    // grid lines
    var step = niceStep(data.zmax - data.zmin, 4);
    for (var z = Math.ceil(data.zmin / step) * step; z <= data.zmax; z += step)
      out.push('<line x1="' + PAD.l + '" x2="' + (W - PAD.r) + '" y1="' + y(z) + '" y2="' + y(z) + '" class="gl"/><text x="' + (PAD.l - 4) + '" y="' + (y(z) + 4) + '" class="yl">' + fmt(z) + '</text>');
    var dstep = niceStep(data.dmax, Math.max(3, Math.floor(W / 90)));
    for (var d = 0; d <= data.dmax + 1e-9; d += dstep)
      out.push('<text x="' + x(d) + '" y="' + (H - 6) + '" class="xl">' + fmt(d, dstep < 1 ? 1 : 0) + (d === 0 ? ' mi' : '') + '</text>');
    // filled areas, one per segment
    data.segs.forEach(function (s) {
      if (s.i1 <= s.i0) return;
      var p = data.pts.slice(s.i0, s.i1 + 1), base = y(data.zmin);
      var line = p.map(function (q) { return x(q.d).toFixed(1) + ',' + y(q.z).toFixed(1); }).join(' ');
      out.push('<polygon points="' + x(p[0].d).toFixed(1) + ',' + base + ' ' + line + ' ' + x(p[p.length - 1].d).toFixed(1) + ',' + base + '" fill="' + s.color + '" fill-opacity=".18"/>');
      out.push('<polyline points="' + line + '" fill="none" stroke="' + s.color + '" stroke-width="2"/>');
    });
    data.segs.forEach(function (s, i) {
      if (i === 0 || s.i1 < s.i0) return;
      var xx = x(data.pts[s.i0].d);
      out.push('<line x1="' + xx + '" x2="' + xx + '" y1="' + PAD.t + '" y2="' + (H - PAD.b) + '" class="sep"/>');
    });
    data.segs.forEach(function (s) {
      if (s.i1 < s.i0 || !s.label) return;
      var xm = (x(data.pts[s.i0].d) + x(data.pts[s.i1].d)) / 2;
      if (x(data.pts[s.i1].d) - x(data.pts[s.i0].d) > 34) out.push('<text x="' + xm + '" y="' + (PAD.t - 2) + '" class="sl">' + s.label + '</text>');
    });
    if (sel) out.push('<rect x="' + x(data.pts[sel[0]].d) + '" y="' + PAD.t + '" width="' + Math.max(1, x(data.pts[sel[1]].d) - x(data.pts[sel[0]].d)) + '" height="' + (H - PAD.t - PAD.b) + '" class="selr"/>');
    out.push('<line id="pfCursor" class="cur" y1="' + PAD.t + '" y2="' + (H - PAD.b) + '" x1="-10" x2="-10"/></svg>');
    var all = stats(0, data.pts.length - 1), s2 = sel ? stats(sel[0], sel[1]) : null;
    out.push('<div class="pinfo"><span id="pfHover" class="muted">Hover to see a spot on the map. Drag across the profile to measure a stretch.</span>' +
      '<span class="ptot">' + (s2 ? '<b>Selected:</b> ' + line(s2) + ' <button class="btn" id="pfClear">Clear</button>' : '<b>All:</b> ' + line(all)) + '</span>' +
      '<button class="pclose" id="pfHide" title="Hide the elevation profile">×</button></div>');
    box.innerHTML = out.join('');
    hook();
  }
  function line(s) {
    return fmt(s.mi, 1) + ' mi, +' + fmt(s.up) + ' / −' + fmt(s.down) + ' ft, ' + fmt(s.lo) + '–' + fmt(s.hi) + ' ft, steepest ' + fmt(s.steep) + '%';
  }
  function niceStep(range, n) {
    var raw = range / n, mag = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / mag;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag;
  }

  function hook() {
    var svg = box.querySelector('svg');
    function px(e) { var r = svg.getBoundingClientRect(); return Math.max(PAD.l, Math.min(W - PAD.r, e.clientX - r.left)); }
    svg.addEventListener('mousemove', function (e) {
      var i = idxAt(px(e)), p = data.pts[i];
      var c = document.getElementById('pfCursor'); c.setAttribute('x1', x(p.d)); c.setAttribute('x2', x(p.d));
      var j = Math.min(data.pts.length - 1, i + 3), k = Math.max(0, i - 3), dd = (data.pts[j].d - data.pts[k].d) * 5280;
      var grade = dd > 0 ? (data.pts[j].z - data.pts[k].z) / dd * 100 : 0;
      document.getElementById('pfHover').textContent = 'Mile ' + fmt(p.d, 1) + ' · ' + fmt(p.z) + ' ft · ' + (grade >= 0 ? '+' : '') + fmt(grade) + '% grade' +
        (data.segs[p.seg] && data.segs[p.seg].label ? ' · ' + data.segs[p.seg].label : '');
      if (!dot) dot = L.circleMarker([p.lat, p.lon], { radius: 7, color: '#fff', weight: 2, fillColor: '#111', fillOpacity: 1, interactive: false }).addTo(map);
      else dot.setLatLng([p.lat, p.lon]);
      if (drag !== null) { sel = [Math.min(drag, i), Math.max(drag, i)]; drawSel(); }
    });
    svg.addEventListener('mouseleave', function () { if (dot) { map.removeLayer(dot); dot = null; } });
    svg.addEventListener('mousedown', function (e) { e.preventDefault(); drag = idxAt(px(e)); sel = null; });
    var clr = document.getElementById('pfClear'); if (clr) clr.onclick = function () { sel = null; render(); highlight(); };
    document.getElementById('pfHide').onclick = function () { hide(); };
  }
  function drawSel() {
    var svg = box.querySelector('svg'), r = svg.querySelector('.selr');
    if (!r) { r = document.createElementNS('http://www.w3.org/2000/svg', 'rect'); r.setAttribute('class', 'selr'); svg.insertBefore(r, svg.lastChild); }
    r.setAttribute('x', x(data.pts[sel[0]].d)); r.setAttribute('y', PAD.t);
    r.setAttribute('width', Math.max(1, x(data.pts[sel[1]].d) - x(data.pts[sel[0]].d))); r.setAttribute('height', H - PAD.t - PAD.b);
  }
  document.addEventListener('mouseup', function () {
    if (drag === null) return;
    drag = null;
    if (sel && sel[1] - sel[0] < 2) sel = null;
    render(); highlight();
  });
  function highlight() {
    if (hiLine) { map.removeLayer(hiLine); hiLine = null; }
    if (!sel || !map) return;
    hiLine = L.polyline(data.pts.slice(sel[0], sel[1] + 1).map(function (p) { return [p.lat, p.lon]; }),
      { color: '#ffd400', weight: 9, opacity: 0.55, interactive: false }).addTo(map);
  }

  function show(m, segs) {
    map = m;
    var keepSel = data && sel ? null : null;
    data = build(segs || []);
    sel = keepSel;
    if (!data) { hide(true); return; }
    box.classList.add('open'); document.body.classList.add('hasprofile');
    render(); highlight();
    setTimeout(function () { map.invalidateSize(); }, 30);
  }
  function hide(quiet) {
    data = null; sel = null; box.classList.remove('open'); box.innerHTML = '';
    document.body.classList.remove('hasprofile');
    if (dot && map) { map.removeLayer(dot); dot = null; }
    if (hiLine && map) { map.removeLayer(hiLine); hiLine = null; }
    if (map && !quiet) setTimeout(function () { map.invalidateSize(); }, 30);
  }
  function select(i) {
    if (!data || !data.segs[i] || data.segs[i].i1 <= data.segs[i].i0) return;
    sel = [data.segs[i].i0, data.segs[i].i1]; render(); highlight();
  }
  window.addEventListener('resize', function () { if (data) render(); });
  window.Profile = { show: show, hide: hide, select: select };
})();
