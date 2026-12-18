/* Plan a trip by clicking on the map.
   Click to add stops. Each leg goes on trails or takes the best off-trail line, whichever
   mode is selected; hold Shift while clicking to use the other mode for that leg.
   Drag a stop to move it, click a line to add a stop in it, click a stop to name it,
   make it a camp or delete it. Save runs the full planner (days, camps, water, GPX). */
(function () {
  'use strict';
  var RP = window.RP, map = RP.map, esc = RP.esc, n0 = RP.n0, n1 = RP.n1;
  var $ = function (s) { return document.querySelector(s); };
  var COLORS = { trail: '#2f6b4f', 'off-trail': '#c0571b' };
  var P = null;          // the plan being drawn
  var layer = L.layerGroup();

  function fresh(area) {
    return { area: area, name: '', start_date: '', days: '', mode: 'trail', stops: [], modes: [], legs: [], replace: false, busy: 0 };
  }
  function areas() { return (RP.areas || []).filter(function (a) { return a.built; }); }

  // ------------------------------------------------------------ open / close
  function start(plan) {
    var built = areas();
    P = plan || fresh(built.length ? built[0].name : null);
    RP.closeTrip(); RP.hideOverview(true);
    layer.addTo(map);
    document.body.classList.add('planning');
    $('#layout').classList.remove('nodetail');
    setTimeout(function () { map.invalidateSize(); fitArea(); redraw(); }, 50);
    panel();
  }
  function stop() {
    P = null; layer.clearLayers(); map.removeLayer(layer); RP.hideOverview(false);
    if (window.Profile) Profile.hide();
    document.body.classList.remove('planning');
    $('#layout').classList.add('nodetail'); $('#detail').innerHTML = '';
    setTimeout(function () { map.invalidateSize(); }, 50);
  }
  function fitArea() {
    var a = areaInfo(); if (!a || !a.bbox) return;
    if (P.stops.length) map.fitBounds(L.latLngBounds(P.stops.map(ll)), { padding: [40, 40], maxZoom: 14 });
    else map.fitBounds([[a.bbox[1], a.bbox[0]], [a.bbox[3], a.bbox[2]]]);
  }
  function areaInfo() { return (RP.areas || []).filter(function (a) { return P && a.name === P.area; })[0]; }
  function ll(s) { return [s.lat, s.lon]; }

  // ------------------------------------------------------------ routing
  function routeLeg(i) {
    var a = P.stops[i], b = P.stops[i + 1], mode = P.modes[i], plan = P;
    var token = {}; P.legs[i] = { pending: token, mode: mode };
    P.busy++; panel(); redraw();
    return RP.api('/api/plan/leg', { area: P.area, a: ll(a), b: ll(b), mode: mode }).then(function (leg) {
      if (plan !== P || !P.legs[i] || P.legs[i].pending !== token) return;
      P.legs[i] = leg;
      // a new end stop (or the start) clicked near a trail moves onto it, like a GPS's follow-trail
      if (mode === 'trail' && i === P.stops.length - 2 && b.fresh) { b.lat = leg.b[0]; b.lon = leg.b[1]; }
      if (mode === 'trail' && i === 0 && a.fresh) { a.lat = leg.a[0]; a.lon = leg.a[1]; }
      a.fresh = false; b.fresh = false;
    }).catch(function (e) {
      if (plan !== P || !P.legs[i] || P.legs[i].pending !== token) return;
      P.legs[i] = { error: e.message, mode: mode };
    }).then(function () { if (plan === P) { P.busy--; panel(); redraw(); } });
  }
  function addStop(latlng, shift) {
    if (!P.area) return;
    P.stops.push({ lat: latlng.lat, lon: latlng.lng, name: '', camp: false, fresh: true });
    if (P.stops.length > 1) {
      P.modes.push(shift ? other(P.mode) : P.mode);
      routeLeg(P.stops.length - 2);
    }
    panel(); redraw();
  }
  function other(m) { return m === 'trail' ? 'off-trail' : 'trail'; }
  function insertStop(i, latlng) {          // in leg i, between stops i and i+1
    P.stops.splice(i + 1, 0, { lat: latlng.lat, lon: latlng.lng, name: '', camp: false });
    P.modes.splice(i + 1, 0, P.modes[i]);
    P.legs.splice(i + 1, 0, null);
    routeLeg(i); routeLeg(i + 1);
  }
  function moveStop(i, latlng) {
    P.stops[i].lat = latlng.lat; P.stops[i].lon = latlng.lng;
    if (i > 0) routeLeg(i - 1);
    if (i < P.stops.length - 1) routeLeg(i);
  }
  function deleteStop(i) {
    P.stops.splice(i, 1);
    if (!P.modes.length) { P.legs = []; }
    else if (i === 0) { P.modes.shift(); P.legs.shift(); }
    else if (i >= P.stops.length) { P.modes.pop(); P.legs.pop(); }
    else { P.modes.splice(i, 1); P.legs.splice(i, 1); routeLeg(i - 1); }
    map.closePopup(); panel(); redraw();
  }
  function setMode(i, m) { if (P.modes[i] !== m) { P.modes[i] = m; routeLeg(i); } }

  // ------------------------------------------------------------ drawing
  function icon(i) {
    var n = P.stops.length, s = P.stops[i];
    var cls = i === 0 ? 'start' : i === n - 1 && n > 1 ? 'end' : s.camp ? 'camp' : 'via';
    var txt = i === 0 ? 'S' : i === n - 1 && n > 1 ? 'E' : s.camp ? 'C' : String(i);
    return L.divIcon({ className: 'pstop ' + cls, html: txt, iconSize: [22, 22], iconAnchor: [11, 11] });
  }
  function profile() {
    if (!window.Profile) return;
    var segs = [];
    P.legs.forEach(function (leg, i) {
      if (leg && leg.coords) segs.push({ label: 'Leg ' + (i + 1), color: COLORS[leg.mode], pts: leg.coords, leg: i });
    });
    P.profileLegs = segs.map(function (s) { return s.leg; });
    if (segs.length) Profile.show(map, segs); else Profile.hide(true);
  }
  function redraw() {
    layer.clearLayers();
    if (!P) return;
    profile();
    var a = areaInfo();
    if (a && a.bbox) L.rectangle([[a.bbox[1], a.bbox[0]], [a.bbox[3], a.bbox[2]]], { color: '#555', weight: 1, fill: false, dashArray: '4 4', interactive: false }).addTo(layer);
    P.legs.forEach(function (leg, i) {
      if (!leg) return;
      if (leg.coords) {
        var line = L.polyline(leg.coords.map(function (c) { return [c[0], c[1]]; }), {
          color: COLORS[leg.mode], weight: 5, opacity: 0.9, dashArray: leg.mode === 'off-trail' ? '8 6' : null
        }).addTo(layer);
        line.bindTooltip('Leg ' + (i + 1) + ': ' + n1(leg.mi) + ' mi, ' + n0(leg.gain_ft) + ' ft up, ' + n1(leg.hours) + ' h. Click to add a stop here.', { sticky: true });
        line.on('click', function (e) { L.DomEvent.stop(e); insertStop(i, e.latlng); });
      } else {
        L.polyline([ll(P.stops[i]), ll(P.stops[i + 1])], { color: leg.error ? '#c00' : '#888', weight: 2, dashArray: '2 6', interactive: false }).addTo(layer);
      }
    });
    P.stops.forEach(function (s, i) {
      var m = L.marker(ll(s), { icon: icon(i), draggable: true, title: s.name || '' }).addTo(layer);
      m.on('dragend', function (e) { moveStop(i, e.target.getLatLng()); });
      m.on('click', function (e) { L.DomEvent.stop(e); stopPopup(i, m); });
    });
  }
  function stopPopup(i, m) {
    var s = P.stops[i], n = P.stops.length, mid = i > 0 && i < n - 1;
    var html = '<div class="ppop"><input id="ppName" value="' + esc(s.name) + '" placeholder="Name (optional)">' +
      (mid ? '<label><input type="checkbox" id="ppCamp"' + (s.camp ? ' checked' : '') + '> Camp here that night</label>' : '') +
      '<button class="btn" id="ppDel">Delete this stop</button></div>';
    m.bindPopup(html).openPopup();
    setTimeout(function () {
      var nm = $('#ppName'); if (!nm) return;
      nm.focus();
      nm.onchange = function () { s.name = nm.value.trim(); panel(); };
      var c = $('#ppCamp'); if (c) c.onchange = function () { s.camp = c.checked; panel(); redraw(); };
      $('#ppDel').onclick = function () { deleteStop(i); };
    }, 0);
  }

  // ------------------------------------------------------------ panel
  function totals() {
    var t = { mi: 0, gain_ft: 0, hours: 0, on: 0, ready: true };
    P.legs.forEach(function (l) {
      if (!l || !l.coords) { t.ready = false; return; }
      t.mi += l.mi; t.gain_ft += l.gain_ft; t.hours += l.hours; t.on += l.on_trail_pct * l.mi;
    });
    t.on = t.mi ? t.on / t.mi : 0;
    return t;
  }
  function panel() {
    if (!P) return;
    var built = areas(), t = totals(), out = ['<div class="inner plan">'];
    out.push('<button class="close" data-pact="cancel" title="Stop planning">×</button><h2>Plan a trip</h2>');
    if (!built.length) {
      out.push('<p>No map area is built on this computer yet. Ask Claude to build one (for example "build the Trinity Alps area").</p></div>');
      $('#detail').innerHTML = out.join(''); return;
    }
    out.push('<label class="fld">Area <select id="pArea">' + built.map(function (a) { return '<option value="' + esc(a.name) + '"' + (a.name === P.area ? ' selected' : '') + '>' + esc(a.title || a.name) + '</option>'; }).join('') + '</select></label>');
    out.push('<label class="fld">Trip name <input id="pName" value="' + esc(P.name) + '" placeholder="e.g. Emigrant lakes loop"></label>');
    out.push('<div class="row2"><label class="fld">Start date <input type="date" id="pDate" value="' + esc(P.start_date) + '"></label>' +
      '<label class="fld">Days <input type="number" min="1" max="30" id="pDays" value="' + esc(P.days) + '" placeholder="auto" title="Leave blank to let the planner choose from your pace"></label></div>');
    out.push('<div class="modes"><span>Next leg:</span><button data-pmode="trail" class="' + (P.mode === 'trail' ? 'on' : '') + '">On trail</button>' +
      '<button data-pmode="off-trail" class="' + (P.mode === 'off-trail' ? 'on off' : '') + '">Off trail</button></div>');
    out.push('<p class="muted">Click the map to add stops. <b>Shift-click</b> uses the other mode for that leg. ' +
      'Drag a stop to move it. Click a line to add a stop in it. Click a stop to name it, make it a camp, or delete it.</p>');
    if (P.stops.length) {
      out.push('<table class="legs"><tr><th class="l">Stop</th><th class="l">Leg</th><th>Miles</th><th>Up ft</th><th>Hours</th></tr>');
      P.stops.forEach(function (s, i) {
        var leg = i > 0 ? P.legs[i - 1] : null, mode = i > 0 ? P.modes[i - 1] : null;
        var label = s.name || (i === 0 ? 'Start' : i === P.stops.length - 1 ? 'End' : 'Stop ' + i);
        out.push('<tr' + (i > 0 ? ' data-pseg="' + (i - 1) + '" title="Show this leg on the elevation profile"' : '') + '><td class="l">' + esc(label) + (s.camp ? ' <span class="tag backpack">camp</span>' : '') + '</td>');
        if (!leg) out.push('<td class="l muted" colspan="4">' + (i === 0 ? 'starting point' : '') + '</td></tr>');
        else {
          out.push('<td class="l"><button class="lm ' + (mode === 'off-trail' ? 'off' : '') + '" data-pleg="' + (i - 1) + '" title="Switch this leg between on trail and off trail">' + (mode === 'trail' ? 'trail' : 'off-trail') + '</button></td>');
          if (leg.coords) out.push('<td>' + n1(leg.mi) + '</td><td>' + n0(leg.gain_ft) + '</td><td>' + n1(leg.hours) + '</td></tr>');
          else if (leg.error) out.push('<td class="l err" colspan="3">' + esc(leg.error) + '</td></tr>');
          else out.push('<td class="l muted" colspan="3">finding the way...</td></tr>');
        }
      });
      out.push('</table>');
    }
    if (P.legs.length) {
      out.push('<div class="facts"><div><b>' + n1(t.mi) + '</b><span>miles</span></div><div><b>' + n0(t.gain_ft) + '</b><span>ft of climb</span></div>' +
        '<div><b>' + n1(t.hours) + '</b><span>hours moving</span></div></div>');
      out.push('<p class="muted">' + Math.round(t.on) + '% on trail. Saving splits it into days, picks camps (or uses the stops you marked as camps), and makes the GPS file and trip map.</p>');
    }
    out.push('<p class="pbtns"><button class="btn" data-pact="undo"' + (P.stops.length ? '' : ' disabled') + '>Undo last stop</button> ' +
      '<button class="btn" data-pact="loop"' + (P.stops.length > 1 ? '' : ' disabled') + '>Back to the start</button> ' +
      '<button class="btn" data-pact="clear"' + (P.stops.length ? '' : ' disabled') + '>Clear</button></p>');
    var can = P.stops.length > 1 && t.ready && !P.busy;
    out.push('<p><button class="btn primary" data-pact="save"' + (can ? '' : ' disabled') + '>Save trip</button> <span class="muted" id="pMsg">' +
      (P.busy ? 'Finding the way...' : P.stops.length < 2 ? 'Click at least a start and an end.' : '') + '</span></p></div>');
    var focusId = document.activeElement && document.activeElement.id;
    $('#detail').innerHTML = out.join('');
    if (focusId && $('#' + focusId)) $('#' + focusId).focus();
  }

  function save() {
    if (!P.name.trim()) { $('#pMsg').textContent = 'Give the trip a name first.'; $('#pName').focus(); return; }
    var btn = document.querySelector('[data-pact=save]'); btn.disabled = true;
    $('#pMsg').textContent = 'Saving: working out days, camps and water. This can take a minute or two...';
    var plan = { area: P.area, name: P.name.trim(), start_date: P.start_date || null, days: P.days ? +P.days : null, stops: P.stops, modes: P.modes };
    RP.api('/api/plan/save', { plan: plan, replace: P.replace }).then(function (j) {
      stop();
      RP.reload().then(function () { RP.open(j.id); });
    }).catch(function (e) { $('#pMsg').textContent = e.message; btn.disabled = false; });
  }

  // ------------------------------------------------------------ events
  map.on('click', function (e) {
    if (!P) return;
    addStop(e.latlng, e.originalEvent && e.originalEvent.shiftKey);
  });
  document.addEventListener('click', function (e) {
    if (!P) return;
    var b = e.target.closest('[data-pmode]'); if (b) { P.mode = b.dataset.pmode; panel(); return; }
    var ps = e.target.closest('tr[data-pseg]');
    if (ps && !e.target.closest('button') && window.Profile) { var k = P.profileLegs.indexOf(+ps.dataset.pseg); if (k >= 0) Profile.select(k); }
    var lg = e.target.closest('[data-pleg]'); if (lg) { var i = +lg.dataset.pleg; setMode(i, other(P.modes[i])); return; }
    var a = e.target.closest('[data-pact]'); if (!a) return;
    var act = a.dataset.pact;
    if (act === 'cancel') { if (!P.stops.length || confirm('Stop planning? This route is not saved.')) stop(); }
    else if (act === 'undo') deleteStop(P.stops.length - 1);
    else if (act === 'clear') { if (confirm('Remove all stops?')) { P.stops = []; P.modes = []; P.legs = []; panel(); redraw(); } }
    else if (act === 'loop') addStop(L.latLng(P.stops[0].lat, P.stops[0].lon), false);
    else if (act === 'save') save();
  });
  document.addEventListener('change', function (e) {
    if (!P) return;
    if (e.target.id === 'pArea') {
      if (P.stops.length && !confirm('Switch areas? The stops you clicked will be removed.')) { panel(); return; }
      var name = P.name; P = fresh(e.target.value); P.name = name; panel(); redraw(); fitArea();
    }
  });
  document.addEventListener('input', function (e) {
    if (!P) return;
    if (e.target.id === 'pName') { P.name = e.target.value; if ($('#pMsg') && !P.busy) $('#pMsg').textContent = ''; }
    if (e.target.id === 'pDate') P.start_date = e.target.value;
    if (e.target.id === 'pDays') P.days = e.target.value;
  });
  document.addEventListener('keydown', function (e) {
    if (!P) return;
    if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !/INPUT|TEXTAREA/.test(e.target.tagName)) { e.preventDefault(); if (P.stops.length) deleteStop(P.stops.length - 1); }
  });

  $('#planBtn').onclick = function () { if (!P) start(); };

  window.RPPlan = {
    active: function () { return !!P; },
    edit: function (folder) {
      RP.api('/api/plan/load/' + encodeURIComponent(folder)).then(function (c) {
        var p = fresh(c.area);
        p.name = c.name; p.start_date = c.start_date || ''; p.days = c.days || ''; p.stops = c.stops; p.modes = c.modes; p.replace = true;
        start(p);
        for (var i = 0; i < p.modes.length; i++) routeLeg(i);
      }).catch(function (e) { alert(e.message); });
    }
  };
})();
