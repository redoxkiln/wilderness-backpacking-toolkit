/* Base-map picker for the trip map. Inlined into map.html by planner/export.py.
   initBasemaps(map, sources) adds a "Base map" control listing each source with why you'd use it,
   switches layers (Leaflet shows each layer's credit in the corner), remembers the choice, and for the
   dated satellite layers offers a date and a list of recent clear passes from NASA CMR.
   Sources are plain data (planner/basemaps.py), so a future 3D view can reuse them via window.basemaps. */
function initBasemaps(map, sources) {
  var ORIGIN = 20037508.342789244;
  var STORE = 'srp-basemap';
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function ymd(d) { return d.toISOString().slice(0, 10); }
  function addDays(s, n) { var d = new Date(s + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return ymd(d); }

  // ArcGIS ImageServer without a tile cache: ask for each 256 px tile with exportImage.
  var ExportLayer = L.TileLayer.extend({
    getTileUrl: function (c) {
      var size = 2 * ORIGIN / Math.pow(2, c.z), x0 = -ORIGIN + c.x * size, y1 = ORIGIN - c.y * size;
      return this._url + '?bbox=' + [x0, y1 - size, x0 + size, y1].join(',') +
        '&bboxSR=3857&imageSR=3857&size=256,256&format=jpg&f=image';
    }
  });

  var layers = {}, current = null, errs = 0, loads = 0;
  function opts(s) {
    var o = {attribution: s.attribution, maxZoom: s.maxZoom || 18, maxNativeZoom: s.maxNativeZoom || s.maxZoom || 18};
    if (s.minZoom) o.minZoom = s.minZoom;
    if (s.kind === 'gibs-date') o.time = store('srp-date-' + s.id) || addDays(ymd(new Date()), -3);
    return o;
  }
  function layerFor(s) {
    if (layers[s.id]) return layers[s.id];
    var lyr = s.kind === 'arcgis-export' ? new ExportLayer(s.url, opts(s)) : L.tileLayer(s.url, opts(s));
    lyr.on('tileerror', function () { errs++; showStatus(); });
    lyr.on('tileload', function () { loads++; showStatus(); });
    return (layers[s.id] = lyr);
  }

  // ---- the control
  var ctl = L.control({position: 'topright'});
  var box, list, status, head;
  ctl.onAdd = function () {
    box = L.DomUtil.create('div', 'bm-box');
    L.DomEvent.disableClickPropagation(box); L.DomEvent.disableScrollPropagation(box);
    head = L.DomUtil.create('button', 'bm-head', box); head.type = 'button';
    head.onclick = function () { box.classList.toggle('open'); };
    status = L.DomUtil.create('div', 'bm-status', box);
    list = L.DomUtil.create('div', 'bm-list', box);
    var group = null;
    sources.forEach(function (s) {
      if (s.group !== group) { group = s.group; L.DomUtil.create('div', 'bm-group', list).textContent = group; }
      var it = L.DomUtil.create('div', 'bm-item' + (s.needs_key ? ' bm-off' : ''), list); it.id = 'bm-' + s.id;
      it.innerHTML = '<label><input type="radio" name="bm" value="' + s.id + '"' + (s.needs_key ? ' disabled' : '') + '> <b>' +
        esc(s.name) + '</b>' + (s.online ? '' : ' <span class="bm-tag">offline</span>') +
        (s.needs_key ? ' <span class="bm-tag">needs key</span>' : '') + '</label>' +
        '<div class="bm-why">' + esc(s.why) + ' <a href="#" class="bm-more">More</a></div>' +
        '<div class="bm-detail">' + esc(s.detail) + '<br><span class="bm-credit">Credit: ' + s.attribution + '</span></div>' +
        (s.kind === 'gibs-date' ? '<div class="bm-date"><button type="button" data-d="-1" title="Day before">&#9664;</button>' +
          '<input type="date" min="2013-04-11"><button type="button" data-d="1" title="Day after">&#9654;</button> ' +
          '<button type="button" class="bm-find">Find clear dates</button><div class="bm-dates"></div></div>' : '');
      it.querySelector('input[type=radio]').onchange = function () { select(s.id); };
      it.querySelector('.bm-more').onclick = function (e) { e.preventDefault(); it.classList.toggle('show'); this.textContent = it.classList.contains('show') ? 'Less' : 'More'; };
      if (s.kind === 'gibs-date') {
        var inp = it.querySelector('input[type=date]');
        inp.max = ymd(new Date());
        inp.value = opts(s).time;
        inp.onchange = function () { setDate(s, inp.value); };
        it.querySelectorAll('button[data-d]').forEach(function (b) { b.onclick = function () { setDate(s, addDays(inp.value, +b.dataset.d)); }; });
        it.querySelector('.bm-find').onclick = function () { findDates(s); };
      }
    });
    return box;
  };

  function showStatus() {
    if (!status) return;
    var s = current && sources.filter(function (x) { return x.id === current; })[0];
    status.textContent = (s && s.online && errs >= 4 && loads === 0) ?
      'This base map isn\'t loading. It needs internet; US Topo (offline) always works.' : '';
  }

  function select(id) {
    var s = sources.filter(function (x) { return x.id === id && !x.needs_key; })[0] || sources[0];
    if (current && layers[current]) map.removeLayer(layers[current]);
    errs = loads = 0;
    var lyr = layerFor(s); lyr.addTo(map); lyr.bringToBack();
    current = s.id; store(STORE, s.id);
    head.innerHTML = '&#128506; Base map: <b>' + esc(s.name) + '</b> <span class="bm-caret">&#9662;</span>';
    list.querySelectorAll('.bm-item').forEach(function (el) { el.classList.toggle('sel', el.id === 'bm-' + s.id); });
    var r = list.querySelector('input[value="' + s.id + '"]'); if (r) r.checked = true;
    showStatus();
    if (s.kind === 'gibs-date' && !store('srp-date-' + s.id)) findDates(s, true);
  }

  function setDate(s, d) {
    if (!d) return;
    var today = ymd(new Date()); if (d > today) d = today;
    store('srp-date-' + s.id, d);
    var it = document.getElementById('bm-' + s.id); it.querySelector('input[type=date]').value = d;
    it.querySelectorAll('.bm-dates a').forEach(function (a) { a.classList.toggle('sel', a.dataset.d === d); });
    var lyr = layerFor(s); lyr.options.time = d; errs = loads = 0; lyr.redraw();
  }

  // Recent passes over the current view with little cloud, from NASA's Common Metadata Repository.
  // Cloud cover is for the whole ~110 km scene, so a "clear" date can still be cloudy over one basin.
  function findDates(s, pickNewest) {
    var it = document.getElementById('bm-' + s.id), out = it.querySelector('.bm-dates');
    var b = map.getBounds(), end = ymd(new Date()), start = addDays(end, -150);
    var url = 'https://cmr.earthdata.nasa.gov/search/granules.json?short_name=' + s.collection +
      '&bounding_box=' + [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map(function (v) { return v.toFixed(3); }).join(',') +
      '&temporal=' + start + 'T00:00:00Z,' + end + 'T23:59:59Z&cloud_cover=0,40&sort_key=-start_date&page_size=200';
    out.textContent = 'Looking for passes since ' + start + '...';
    fetch(url).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(function (j) {
      var best = {};
      (j.feed.entry || []).forEach(function (e) {
        var d = e.time_start.slice(0, 10), cc = +e.cloud_cover;
        if (!(d in best) || cc < best[d]) best[d] = cc;
      });
      var ds = Object.keys(best).sort().reverse().slice(0, 16);
      if (!ds.length) { out.textContent = 'No passes under 40% cloud in the last 150 days here. Try the arrows or pick a date.'; return; }
      out.innerHTML = 'Recent passes, scene cloud %: ' + ds.map(function (d) {
        return '<a href="#" data-d="' + d + '">' + d.slice(5) + ' (' + Math.round(best[d]) + '%)</a>';
      }).join(' ');
      out.querySelectorAll('a').forEach(function (a) { a.onclick = function (e) { e.preventDefault(); setDate(s, a.dataset.d); }; });
      if (pickNewest) setDate(s, ds[0]); else setDate(s, it.querySelector('input[type=date]').value);
    }).catch(function () { out.textContent = 'Couldn\'t reach NASA to list dates (needs internet). You can still pick a date.'; });
  }

  ctl.addTo(map);
  select(store(STORE) || sources[0].id);
  window.basemaps = {sources: sources, select: select, current: function () { return current; }, layer: function (id) { return layers[id]; }};
  return window.basemaps;
}
