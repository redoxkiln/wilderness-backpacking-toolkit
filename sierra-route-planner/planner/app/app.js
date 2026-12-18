/* Trip library screen: list on the left, map in the middle, the open trip on the right. */
(function () {
  'use strict';
  var DAY_COLORS = ['#d62728', '#1f77b4', '#2ca02c', '#9467bd', '#ff7f0e', '#8c564b', '#e377c2', '#17becf', '#bcbd22', '#7f7f7f'];
  var KINDS = { camp: 'C', water: 'W', car: 'P', drop: 'D', crux: '!', summit: '▲', other: '•' };
  var TYPES = [['all', 'All'], ['backpack', 'Backpacking'], ['day hike', 'Day hikes'], ['plan', 'Planned'], ['route', 'Saved routes']];
  var state = { trips: [], type: 'all', q: '', region: '', year: '', sel: null, detail: null };
  var $ = function (s) { return document.querySelector(s); };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function n0(x) { return x == null ? '' : Math.round(x).toLocaleString('en-US'); }
  function n1(x) { return x == null ? '' : (Math.round(x * 10) / 10).toLocaleString('en-US'); }
  function fmtDate(d) { if (!d) return ''; var t = new Date(d + 'T12:00:00'); return t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }); }
  function dates(t) { if (!t.start) return 'No date'; return t.end && t.end !== t.start ? fmtDate(t.start) + ' to ' + fmtDate(t.end) : fmtDate(t.start); }
  function api(url, body) {
    return fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {})
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || r.status); return j; }); });
  }

  // ---------------------------------------------------------------- map
  var map = L.map('map', { zoomControl: true }).setView([37.5, -119.5], 7);
  var overview = L.layerGroup().addTo(map), focus = L.layerGroup().addTo(map);
  L.control.scale({ imperial: true, metric: false }).addTo(map);

  function overviewLines() {
    overview.clearLayers();
    visible().forEach(function (t) {
      if (!t.bbox) return;
      var c = [(t.bbox[1] + t.bbox[3]) / 2, (t.bbox[0] + t.bbox[2]) / 2];
      L.circleMarker(c, { radius: t.type === 'backpack' ? 6 : 4, weight: 1, color: '#fff', fillColor: t.type === 'backpack' ? '#2f6b4f' : t.type === 'route' ? '#b07d2a' : '#5f8fb4', fillOpacity: 0.9 })
        .bindTooltip(esc(t.name) + '<br>' + esc(dates(t))).on('click', function () { open(t.id); }).addTo(overview);
    });
  }

  // ---------------------------------------------------------------- list
  function visible() {
    var q = state.q.toLowerCase();
    return state.trips.filter(function (t) {
      if (t.auto_hidden) return false;
      if (state.type === 'all' ? t.hidden : state.type !== t.type) return false;
      if (state.region && t.region !== state.region) return false;
      if (state.year && (t.start || '').slice(0, 4) !== state.year) return false;
      if (q && (t.name + ' ' + (t.region || '') + ' ' + (t.start || '')).toLowerCase().indexOf(q) < 0) return false;
      return true;
    }).sort(function (a, b) { return (b.start || '0') < (a.start || '0') ? -1 : (b.start || '0') > (a.start || '0') ? 1 : a.name.localeCompare(b.name); });
  }
  function renderFilters() {
    $('#types').innerHTML = TYPES.map(function (t) { return '<button data-type="' + t[0] + '" class="' + (state.type === t[0] ? 'on' : '') + '">' + t[1] + '</button>'; }).join('');
    var regs = {}, yrs = {};
    state.trips.forEach(function (t) { if (t.auto_hidden) return; if (t.region) regs[t.region] = (regs[t.region] || 0) + 1; if (t.start) yrs[t.start.slice(0, 4)] = 1; });
    $('#region').innerHTML = '<option value="">All areas</option>' + Object.keys(regs).sort().map(function (r) { return '<option' + (r === state.region ? ' selected' : '') + ' value="' + esc(r) + '">' + esc(r) + ' (' + regs[r] + ')</option>'; }).join('');
    $('#year').innerHTML = '<option value="">All years</option>' + Object.keys(yrs).sort().reverse().map(function (y) { return '<option' + (y === state.year ? ' selected' : '') + '>' + y + '</option>'; }).join('');
  }
  function renderList() {
    var v = visible(), out = [], year = null;
    v.forEach(function (t) {
      var y = t.start ? t.start.slice(0, 4) : (t.type === 'plan' ? 'Planned' : 'No date');
      if (y !== year) { year = y; out.push('<div class="year">' + esc(y) + '</div>'); }
      var tag = t.type === 'plan' ? 'planned' : t.type;
      out.push('<div class="trip' + (t.id === state.sel ? ' sel' : '') + '" data-id="' + esc(t.id) + '"><div class="nm">' + esc(t.name) +
        ' <span class="tag ' + esc(t.type.replace(' ', '')) + '">' + esc(tag) + '</span></div><div class="meta">' + esc(dates(t)) +
        (t.days > 1 ? ' · ' + t.days + ' days' : '') + (t.mi ? ' · ' + n1(t.mi) + ' mi' : '') + (t.n_wpts ? ' · ' + t.n_wpts + ' waypoints' : '') + '</div></div>');
    });
    $('#trips').innerHTML = out.join('') || '<div class="empty">No trips match. ' + (state.trips.length ? 'Clear the search or filters.' : 'Press <b>Import GPX</b> to read your GPS files.') + '</div>';
    $('#count').textContent = v.length + ' of ' + state.trips.filter(function (t) { return !t.auto_hidden && !t.hidden; }).length + ' trips';
    overviewLines();
  }

  // ---------------------------------------------------------------- one trip
  function open(id) {
    state.sel = id; renderList();
    api('/api/trip/' + encodeURIComponent(id)).then(function (d) { state.detail = d; renderDetail(); drawTrip(d); })
      .catch(function (e) { $('#detail').innerHTML = '<div class="inner">Couldn\'t open this trip: ' + esc(e.message) + '</div>'; });
    $('#layout').classList.remove('nodetail');
    setTimeout(function () { map.invalidateSize(); }, 50);
  }
  function close() { if (window.Profile) Profile.hide(); state.sel = null; state.detail = null; focus.clearLayers(); $('#layout').classList.add('nodetail'); $('#detail').innerHTML = ''; renderList(); setTimeout(function () { map.invalidateSize(); }, 50); }

  function drawTrip(d) {
    focus.clearLayers();
    var dayIdx = {}, bounds = L.latLngBounds([]);
    (d.days_list || []).forEach(function (x, i) { dayIdx[x.date || ''] = i; });
    if (d.geojson) {
      L.geoJSON(d.geojson, {
        filter: function (f) { return f.geometry && f.geometry.type !== 'Point'; },
        style: function (f) {
          var p = f.properties || {};
          if (p.kind === 'alt') return { color: '#555', weight: 3, dashArray: '6 6', opacity: 0.7 };
          var i = p.day ? p.day - 1 : (dayIdx[p.date || ''] || 0);
          return { color: p.color || DAY_COLORS[i % DAY_COLORS.length], weight: 4, opacity: 0.9 };
        },
        onEachFeature: function (f, l) { var p = f.properties || {}; l.bindTooltip(p.day ? 'Day ' + p.day : (p.date ? fmtDate(p.date) : esc(p.name || ''))); }
      }).eachLayer(function (l) { if (l.getBounds) bounds.extend(l.getBounds()); l.addTo(focus); });
    }
    (d.waypoints || []).forEach(function (w) {
      var ic = L.divIcon({ className: '', html: '<span class="ico k-' + w.kind + '">' + KINDS[w.kind] + '</span>', iconSize: [20, 20], iconAnchor: [10, 10] });
      L.marker([w.lat, w.lon], { icon: ic, title: w.name }).bindTooltip(esc(w.name) + (w.note ? '<br><i>' + esc(w.note) + '</i>' : '')).addTo(focus);
      bounds.extend([w.lat, w.lon]);
    });
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
    showProfile(d, dayIdx);
  }
  // elevation profile: one segment per day (in date order), using the elevations in the lines
  function showProfile(d, dayIdx) {
    if (!window.Profile) return;
    var lines = ((d.geojson && d.geojson.features) || []).filter(function (f) {
      return f.geometry && f.geometry.type === 'LineString' && (f.properties || {}).kind !== 'alt';
    });
    var segs = [], byDay = {};
    lines.forEach(function (f) {
      var p = f.properties || {}, i = p.day ? p.day - 1 : (dayIdx[p.date || ''] || 0);
      if (!byDay[i]) { byDay[i] = { label: 'Day ' + (i + 1), color: p.color || DAY_COLORS[i % DAY_COLORS.length], pts: [], i: i }; segs.push(byDay[i]); }
      f.geometry.coordinates.forEach(function (c) { byDay[i].pts.push([c[1], c[0], c.length > 2 ? c[2] : null]); });
    });
    segs.sort(function (a, b) { return a.i - b.i; });
    state.profileDays = segs.map(function (s) { return s.i; });
    if (segs.length === 1) segs[0].label = '';
    Profile.show(map, segs);
  }

  function renderDetail() {
    var d = state.detail; if (!d) return;
    var planned = d.status === 'planned', out = ['<div class="inner"><button class="close" data-act="close" title="Close">×</button>'];
    out.push(planned ? '<h2>' + esc(d.name) + '</h2>' : '<input class="name" id="tname" value="' + esc(d.name) + '" title="Rename this trip" aria-label="Trip name">');
    out.push('<div class="muted">' + esc(dates(d)) + (d.region ? ' · ' + esc(d.region) : '') + ' · ' + esc(planned ? 'planned trip' : d.type) + '</div>');
    out.push('<div class="facts"><div><b>' + n1(d.mi) + '</b><span>miles</span></div><div><b>' + (d.days || 1) + '</b><span>' + ((d.days || 1) > 1 ? 'days' : 'day') + '</span></div>' +
      '<div><b>' + n0(d.gain_ft) + '</b><span>ft of climb</span></div><div><b>' + n0(d.high_ft) + '</b><span>ft high point</span></div>' +
      (planned ? '' : '<div><b>' + n1(d.moving_h) + '</b><span>hours moving</span></div><div><b>' + n1(d.mph) + '</b><span>mph moving</span></div>') + '</div>');
    if (d.map_url || d.clicked) out.push('<p>' + (d.map_url ? '<a class="btn primary" href="' + esc(d.map_url) + '" target="_blank" rel="noopener">Open the full trip map</a> ' : '') +
      (d.clicked ? '<button class="btn" data-act="editplan" data-folder="' + esc(d.folder) + '">Change the route</button>' : '') + '</p>');
    if (planned && d.folder) out.push('<p class="muted">Files for your GPS are in the trip folder: trips\\' + esc(d.folder) + '</p>');
    var dl = d.days_list || [];
    if (dl.length) {
      out.push('<h3>Days</h3><table><tr><th>Day</th><th class="l">Date</th><th>Miles</th><th>Climb ft</th><th>High ft</th>' + (planned ? '<th>Hours</th><th class="l">Camp</th>' : '<th>Moving h</th><th>mph</th>') + '</tr>');
      dl.forEach(function (x, i) {
        out.push('<tr data-seg="' + i + '" title="Show this day on the elevation profile"><td><span class="ico" style="background:' + DAY_COLORS[i % DAY_COLORS.length] + ';width:10px;height:10px"></span> ' + (x.day || i + 1) + '</td><td class="l">' + esc(x.date ? fmtDate(x.date).replace(/, \d{4}$/, '') : '') + '</td>' + (x.rest ? '<td class="l muted" colspan="5">Not recorded on the GPS</td>' : '<td>' + n1(x.mi) + '</td><td>' + n0(x.gain_ft) + '</td><td>' + n0(x.high_ft) + '</td>' +
          (planned ? '<td>' + n1(x.hours) + '</td><td class="l">' + esc(x.camp || '') + '</td>' : '<td>' + n1(x.moving_h) + '</td><td>' + n1(x.mph) + '</td>')) + '</tr>');
      });
      out.push('</table>');
      if (!planned) out.push('<p class="muted">Climb comes from the GPS and reads high or low on older units.</p>');
    }
    if (!planned) {
      out.push('<h3>Notes</h3><textarea id="tnotes" placeholder="What you want to remember: conditions, who came, what to change next time">' + esc(d.notes || '') + '</textarea><span class="saved" id="saved"></span>');
      var num = function (w) { return /^\d+$/.test(w.name) ? 1 : 0; };
      var wp = (d.waypoints || []).slice().sort(function (a, b) { return num(a) - num(b) || a.name.localeCompare(b.name, undefined, { numeric: true }); });
      out.push('<h3>Waypoints (' + wp.length + ')</h3>');
      if (!wp.length) out.push('<p class="muted">No waypoints on this trip.</p>');
      wp.forEach(function (w) {
        out.push('<div class="wp" data-w="' + esc(w.id) + '"><span class="ico k-' + w.kind + '">' + KINDS[w.kind] + '</span><input data-f="name" value="' + esc(w.name) + '" aria-label="Waypoint name">' +
          '<select data-f="kind" aria-label="Kind">' + Object.keys(KINDS).map(function (k) { return '<option' + (k === w.kind ? ' selected' : '') + '>' + k + '</option>'; }).join('') + '</select>' +
          '<div class="note"><input data-f="note" value="' + esc(w.note || '') + '" placeholder="Note" aria-label="Waypoint note"></div></div>');
      });
      out.push('<h3>From these files</h3><p class="muted">' + (d.files || []).map(esc).join('<br>') + '</p>');
      out.push('<p><label><input type="checkbox" id="thide"' + (d.hidden ? ' checked' : '') + '> Hide this from the trip list</label></p>');
    }
    out.push('</div>');
    $('#detail').innerHTML = out.join('');
  }

  function saveTrip(fields) {
    return api('/api/trip/' + encodeURIComponent(state.sel), fields).then(function () {
      var t = state.trips.filter(function (x) { return x.id === state.sel; })[0];
      Object.keys(fields).forEach(function (k) { if (t) t[k] = fields[k]; if (state.detail) state.detail[k] = fields[k]; });
      var s = $('#saved'); if (s) { s.textContent = 'Saved'; setTimeout(function () { s.textContent = ''; }, 1500); }
      renderList();
    }).catch(function (e) { alert('Couldn\'t save: ' + e.message); });
  }

  // ---------------------------------------------------------------- events
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-type]'); if (b) { state.type = b.dataset.type; renderFilters(); renderList(); return; }
    var t = e.target.closest('.trip'); if (t) { open(t.dataset.id); return; }
    if (e.target.closest('[data-act=close]')) close();
    var row = e.target.closest('#detail tr[data-seg]');
    if (row && window.Profile && state.profileDays) { var k = state.profileDays.indexOf(+row.dataset.seg); if (k >= 0) Profile.select(k); }
    var ed = e.target.closest('[data-act=editplan]'); if (ed && window.RPPlan) window.RPPlan.edit(ed.dataset.folder);
  });
  $('#q').addEventListener('input', function (e) { state.q = e.target.value; renderList(); });
  $('#region').addEventListener('change', function (e) { state.region = e.target.value; renderList(); });
  $('#year').addEventListener('change', function (e) { state.year = e.target.value; renderList(); });
  document.addEventListener('change', function (e) {
    var el = e.target;
    if (el.id === 'tname') return saveTrip({ name: el.value.trim() || state.detail.auto_name });
    if (el.id === 'tnotes') return saveTrip({ notes: el.value });
    if (el.id === 'thide') return saveTrip({ hidden: el.checked });
    var row = el.closest('.wp');
    if (row && el.dataset.f) {
      var body = {}; body[el.dataset.f] = el.value;
      api('/api/waypoint/' + row.dataset.w, body).then(function () {
        var w = state.detail.waypoints.filter(function (x) { return x.id === row.dataset.w; })[0]; w[el.dataset.f] = el.value;
        if (el.dataset.f !== 'note') { renderDetail(); drawTrip(state.detail); }
      }).catch(function (err) { alert('Couldn\'t save: ' + err.message); });
    }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && state.sel && !(window.RPPlan && window.RPPlan.active())) close(); });

  // import dialog
  $('#quitBtn').onclick = function () {
    if (!confirm('Stop the route planner? Your library is already saved. Click the Route Planner icon to start it again.')) return;
    fetch('/api/quit', { method: 'POST' }).finally(function () {
      document.body.innerHTML = '<p style="font:16px system-ui;padding:40px">The route planner has stopped. You can close this tab. To start it again, click the <b>Route Planner</b> icon.</p>';
    });
  };
  $('#importBtn').onclick = function () { $('#importDlg').classList.add('open'); $('#folders').focus(); };
  $('#impCancel').onclick = function () { $('#importDlg').classList.remove('open'); };
  $('#impGo').onclick = function () {
    var folders = $('#folders').value.split('\n').map(function (s) { return s.trim().replace(/^"|"$/g, ''); }).filter(Boolean);
    $('#impMsg').textContent = 'Reading your files. A big library can take a minute...'; $('#impGo').disabled = true;
    api('/api/import', { folders: folders }).then(function (j) { $('#impMsg').textContent = j.message; load(); })
      .catch(function (e) { $('#impMsg').textContent = e.message; }).then(function () { $('#impGo').disabled = false; });
  };

  function load() {
    return api('/api/library').then(function (j) {
      state.trips = j.trips;
      if (window.RP) window.RP.areas = j.areas;
      $('#folders').value = (j.sources || []).join('\n');
      var p = j.pace && (j.pace.since_2020 || j.pace.all);
      $('#pace').textContent = p ? 'Your moving pace: ' + p.median_mph + ' mph' + (j.pace.backpack_mi_per_day ? ', ' + j.pace.backpack_mi_per_day + ' mi a day backpacking' : '') : '';
      $('#pace').title = j.pace ? 'From ' + (j.pace.all ? j.pace.all.n : 0) + ' recorded hikes. Since 2020: ' + (j.pace.since_2020 ? j.pace.since_2020.median_mph + ' mph' : 'none') + '. On backpacking trips: ' + (j.pace.backpacking ? j.pace.backpacking.median_mph + ' mph' : 'none') + '.' : '';
      if (!window.basemaps) {
        var src = j.basemaps.slice();
        src.sort(function (a, b) { return (a.id === 'usgs-topo' ? -1 : 0) - (b.id === 'usgs-topo' ? -1 : 0); });
        initBasemaps(map, src);
      }
      renderFilters(); renderList();
      var all = L.latLngBounds([]);
      visible().forEach(function (t) { if (t.bbox && t.start && t.start >= '2020') all.extend([[t.bbox[1], t.bbox[0]], [t.bbox[3], t.bbox[2]]]); });
      if (!all.isValid()) visible().forEach(function (t) { if (t.bbox) all.extend([[t.bbox[1], t.bbox[0]], [t.bbox[3], t.bbox[2]]]); });
      if (all.isValid() && !state.sel) map.fitBounds(all, { padding: [30, 30], maxZoom: 12 });
      if (!state.trips.length) $('#importDlg').classList.add('open');
    }).catch(function (e) { $('#trips').innerHTML = '<div class="empty">Couldn\'t load the library: ' + esc(e.message) + '</div>'; });
  }
  // shared with plan.js (click-to-plan)
  window.RP = { areas: [], map: map, api: api, esc: esc, n0: n0, n1: n1, state: state, reload: load, open: open,
    hideOverview: function (on) { if (on) { map.removeLayer(overview); map.removeLayer(focus); } else { overview.addTo(map); focus.addTo(map); } },
    closeTrip: function () { state.sel = null; state.detail = null; focus.clearLayers(); } };
  load();
})();
