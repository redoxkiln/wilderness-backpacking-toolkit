/* Backpacking food planner: screens. Uses FoodPlanner (engine.js). */
(function () {
  'use strict';
  var FP = window.FoodPlanner;
  var STORE = 'backpacking-food-planner.v1';     // older single-trip store, read once to move it over
  var STORE2 = 'backpacking-food-planner.v2';    // { current: id, trips: { id: plan } }
  var SEEN = 'backpacking-food-planner.welcomed';
  var book = loadBook();                          // every trip kept in this browser
  var plan = book.trips[book.current];
  var tab = 'plan';
  var result = null;
  var lastJson = JSON.stringify(plan);
  var storeOk = true, storedAt = null;
  var keeper = SaveToFile.create({
    key: 'food-planner:' + book.current,
    name: function () { return slug(plan.name || 'trip') + '.foodplan.json'; },
    text: function () { return JSON.stringify(plan, null, 2); },
    onChange: function () { showStatus(); }
  });

  // ---------------------------------------------------------------- utils
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function $(sel) { return document.querySelector(sel); }
  function n0(x) { return Math.round(x).toLocaleString('en-US'); }
  function n1(x) { return (Math.round(x * 10) / 10).toLocaleString('en-US'); }
  function lb(oz) { return n1(oz / 16) + ' lb'; }
  function qtyText(q) {
    var w = Math.floor(q), f = Math.round((q - w) * 100) / 100;
    var frac = { 0.25: '¼', 0.5: '½', 0.75: '¾' }[f];
    if (frac) return (w ? w : '') + frac;
    return String(Math.round(q * 10) / 10);
  }
  function newId() { return 't' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function loadBook() {
    var b = null;
    try { b = JSON.parse(localStorage.getItem(STORE2) || 'null'); } catch (e) { b = null; }
    if (!b || !b.trips || !Object.keys(b.trips).length) {
      var old = null; try { old = JSON.parse(localStorage.getItem(STORE) || 'null'); } catch (e) { old = null; }
      var id = newId(); b = { current: id, trips: {} }; b.trips[id] = old || samplePlan();
    }
    Object.keys(b.trips).forEach(function (k) { b.trips[k] = FP.normalize(b.trips[k]); });
    if (!b.trips[b.current]) b.current = Object.keys(b.trips)[0];
    return b;
  }
  // Keep every trip in this browser; tell the file keeper when the trip really changed.
  function save() {
    book.trips[book.current] = plan;
    try { localStorage.setItem(STORE2, JSON.stringify(book)); storeOk = true; storedAt = new Date(); } catch (e) { storeOk = false; }
    var j = JSON.stringify(plan);
    if (j !== lastJson) { lastJson = j; keeper.changed(); } else showStatus();
  }
  function switchTo(id, newTab) {
    book.current = id; plan = book.trips[id]; lastJson = JSON.stringify(plan);
    if (newTab) tab = newTab;
    keeper.bind('food-planner:' + id); render();
  }
  function addTrip(p, newTab) { var id = newId(); book.trips[id] = FP.normalize(p); switchTo(id, newTab); return id; }
  function tripIds() { return Object.keys(book.trips); }

  // ---------------------------------------------------------------- save status strip
  function showStatus() {
    var box = $('#savebar'); if (!box) return;
    var d = keeper.describe(), out = [];
    out.push(storeOk ? '<span class="ok">✓ Saved in this browser' + (storedAt ? ' at ' + SaveToFile.clock(storedAt) : '') + '.</span>'
      : '<span class="bad">This browser won\'t keep your changes (private window or storage full). Press Save to file now.</span>');
    out.push('<span class="' + (d.bad ? 'bad' : d.hint ? 'hint' : '') + '">' + esc(d.text) + '</span>');
    if (d.ask) out.push('<button data-action="reconnect" class="primary">' + esc(d.ask) + '</button>');
    else if (keeper.state.linked) out.push('<button data-action="saveAs" class="link">Save to a different file</button>');
    var welcome = '';
    try { welcome = localStorage.getItem(SEEN) ? '' : 'x'; } catch (e) { welcome = ''; }
    if (welcome) out.push('<div class="welcome"><b>Welcome!</b> The trip you see is a made-up sample, so try anything. Press <b>New trip</b> to plan your own. ' +
      'What you type stays in this browser on this device; nothing is sent anywhere and nobody else can see it. ' +
      'Press <b>Save to file</b> to keep a copy on your computer, and <b>Open file</b> to bring it back here or on another computer. <button data-action="welcomeOk">Got it</button></div>');
    box.innerHTML = out.join(' ');
    var sel = $('#tripPick');
    if (sel) sel.innerHTML = tripIds().map(function (id) { return '<option value="' + id + '"' + (id === book.current ? ' selected' : '') + '>' + esc(book.trips[id].name || 'Untitled trip') + '</option>'; }).join('');
  }
  function foods() { return FP.foodIndex(plan); }
  function meals() { return FP.mealIndex(plan); }
  function foodList() { return FP.FOODS.concat(plan.customFoods || []); }
  function mealList(slot) { return FP.MEALS.concat(plan.customMeals || []).filter(function (m) { return !slot || m.slot === slot; }); }
  function getPath(path) { return path.split('.').reduce(function (o, k) { return o == null ? o : o[k]; }, plan); }
  function setPath(path, val) {
    var ks = path.split('.'), o = plan;
    for (var i = 0; i < ks.length - 1; i++) o = o[ks[i]];
    o[ks[ks.length - 1]] = val;
  }
  function itemLabel(it) {
    var f = foods()[it.id]; if (!f) return esc(it.id);
    var name = esc(f.name.replace(/, one cup's worth/, ' (cups)').replace(/ \(e\.g\.,[^)]*\)/, ''));
    return f.unit === 'oz' ? qtyText(it.qty) + ' oz ' + name : qtyText(it.qty) + ' × ' + name;
  }
  function slug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'item'; }

  function samplePlan() {
    var p = FP.defaultPlan();
    p.name = 'Emigrant Wilderness sample, 5 days, 3 people';
    p.days = [
      { miles: 8.5, gainFt: 1800, lossFt: 900, highFt: 9400, offTrailPct: 0, type: 'normal', resupply: false, dinner: 'm-burritos', note: 'Fresh burritos the first night' },
      { miles: 9.2, gainFt: 2100, lossFt: 1700, highFt: 9750, offTrailPct: 20, type: 'normal', resupply: false },
      { miles: 6.5, gainFt: 1600, lossFt: 1500, highFt: 9900, offTrailPct: 45, type: 'normal', resupply: false },
      { miles: 10.1, gainFt: 2400, lossFt: 2600, highFt: 10100, offTrailPct: 35, type: 'normal', resupply: false, note: 'Biggest day' },
      { miles: 7.0, gainFt: 900, lossFt: 2300, highFt: 9300, offTrailPct: 0, type: 'normal', resupply: false }
    ];
    var a = FP.defaultPerson('Hiker 1'); a.weightLb = 175;
    var b = FP.defaultPerson('Hiker 2'); b.weightLb = 160; b.packLb = 32; b.canister = 'bv450';
    b.breakfastRotation = ['m-granola']; b.dinnerRotation = ['m-fd-dinner', 'm-ramen-bomb'];
    var c = FP.defaultPerson('Hiker 3'); c.weightLb = 140; c.packLb = 30; c.appetite = 0.95; c.canister = 'weekender';
    c.extras = [{ id: 'ground-coffee', qty: 2, when: 'breakfast' }, { id: 'sugar', qty: 2, when: 'breakfast' }, { id: 'tea', qty: 1, when: 'dinner' }];
    p.people = [a, b, c];
    p.settings.repackPouches = true; p.settings.buffer = 'half';
    return p;
  }

  // ---------------------------------------------------------------- render
  function render() {
    result = FP.compute(plan);
    document.querySelectorAll('.tabs button').forEach(function (b) { b.classList.toggle('on', b.dataset.tab === tab); });
    var html = { plan: renderPlan, trip: renderTrip, people: renderPeople, food: renderFood, settings: renderSettings }[tab]();
    $('#main').innerHTML = html;
    labelControls($('#main'));
    save();
  }

  // Give every box and dropdown a name that screen readers can read out: the column heading and row
  // in a table, or the heading of the part of the page it sits in.
  function labelControls(root) {
    // A section that scrolls sideways must be reachable by keyboard too.
    root.querySelectorAll('section').forEach(function (sec) { if (sec.scrollWidth > sec.clientWidth + 1) sec.setAttribute('tabindex', '0'); });
    root.querySelectorAll('input, select, textarea').forEach(function (el) {
      if (el.type === 'hidden' || el.type === 'file' || el.closest('label:not(.cell)') || el.getAttribute('aria-label') || (el.id && root.querySelector('label[for="' + el.id + '"]'))) return;
      var name = '', td = el.closest('td'), tr = el.closest('tr'), table = el.closest('table');
      if (td && tr && table) {
        var col = Array.prototype.indexOf.call(tr.children, td), head = table.querySelector('tr');
        var th = head && head.children[col]; var rowName = tr.children[0] && tr.children[0] !== td ? tr.children[0].textContent.trim() : '';
        name = ((th ? th.textContent.trim() : '') + (rowName ? ', ' + (/^\d+$/.test(rowName) ? 'day ' + rowName : rowName) : '')).trim();
      }
      if (!name) { var sec = el.closest('.sub, section'); var h = sec && sec.querySelector('h3, h2'); name = (el.placeholder || (h ? h.textContent.replace(/\s+/g, ' ').trim() : '')); if (el.tagName === 'SELECT' && h) name = 'Add to ' + h.textContent.replace(/\(.*\)/, '').trim(); }
      if (name) el.setAttribute('aria-label', name);
    });
  }
  function numInput(path, step, w) {
    var v = getPath(path);
    return '<input type="number" class="' + (w || 'n') + '" data-path="' + path + '" data-type="num" step="' + (step || 'any') + '" value="' + esc(v == null ? '' : v) + '">';
  }
  function textInput(path, cls) { return '<input type="text" class="' + (cls || '') + '" data-path="' + path + '" value="' + esc(getPath(path) || '') + '">'; }
  function checkbox(path) { return '<input type="checkbox" data-path="' + path + '" data-type="bool"' + (getPath(path) ? ' checked' : '') + '>'; }
  function select(path, options, type) {
    var v = getPath(path);
    return '<select data-path="' + path + '"' + (type ? ' data-type="' + type + '"' : '') + '>' + options.map(function (o) {
      return '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(v == null ? '' : v) ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
    }).join('') + '</select>';
  }
  function foodOptions(filter) {
    var cats = { breakfast: 'Breakfast', dinner: 'Dinner', lunch: 'Lunch', snack: 'Snacks', drink: 'Drinks' };
    return foodList().filter(filter || function () { return true; }).map(function (f) { return [f.id, f.name + ' (' + cats[f.cat] + ')']; });
  }

  // ---- Plan tab
  function renderPlan() {
    var r = result, f = foods(), out = [];
    var nDays = plan.days.length;
    out.push('<section><h2>' + esc(plan.name) + '</h2><p class="muted">' + nDays + ' days, ' + plan.people.length + ' ' + (plan.people.length === 1 ? 'person' : 'people') +
      (plan.startDate ? ', starting ' + esc(plan.startDate) : '') + '. Day 1 starts in the ' + esc(plan.firstDayStart) + '; the last day ends ' +
      { morning: 'in the morning', midday: 'around lunch', afternoon: 'in the afternoon' }[plan.lastDayEnd] + '.</p>');
    if (r.warnings.length) out.push('<div class="warn">' + r.warnings.map(function (w) { return '<p>' + esc(w) + '</p>'; }).join('') + '</div>');

    // summary per person
    out.push('<table class="grid"><tr><th>Person</th><th>Calories planned</th><th>Food weight at the trailhead</th><th>Per day</th><th>Canister</th></tr>');
    r.people.forEach(function (pp, i) {
      var w = r.weights[i];
      out.push('<tr><td>' + esc(pp.name) + '</td><td>' + n0(pp.totals.withBuffer.kcal) + ' <span class="muted">(' + n0(pp.totals.kcal) + ' for the days + ' + n0(r.buffer[i].kcal) + ' extra)</span></td><td>' +
        lb(w.startOz) + ' <span class="muted">+ ' + lb(w.canisterOz) + ' canister</span></td><td>' + lb(w.perDayOz) + '</td><td>' + esc(r.canister.people[i].canister) + '</td></tr>');
    });
    out.push('</table></section>');

    // canister fit
    out.push('<section><h2>Canister fit</h2>');
    r.canister.segments.forEach(function (sg) {
      var pct = Math.round(sg.fill * 100), over = sg.short.length > 0;
      out.push('<p><b>' + (r.canister.segments.length > 1 ? 'Days ' + sg.from + ' to ' + sg.to + ': ' : '') + 'Fullest point: ' + (plan.settings.day1OutsideCanister ? 'the night of day ' + sg.from : (sg.from === 1 ? 'the trailhead' : 'the resupply on day ' + sg.from)) + '.</b> ' +
        'Food, extra food and scented items need about <b>' + n0(sg.totalNeed) + ' cu in</b>; the canisters hold ' + n0(sg.rawCapacity) + ' cu in, about ' + n0(sg.totalUsable) +
        ' usable at ' + plan.settings.packingEfficiency + '% packing.</p>');
      out.push('<div class="bar"><div class="fill ' + (over ? 'over' : pct > 90 ? 'tight' : 'ok') + '" style="width:' + Math.min(100, pct) + '%"></div><span>' + pct + '% full</span></div>');
      out.push('<p class="muted">Cross-check: the common rule of thumb of 100 cu in per person per day (' + sg.personDays + ' person-days in the canisters) gives about ' + n0(sg.ruleOfThumb) +
        ' cu in. This plan is ' + (sg.totalNeed > sg.ruleOfThumb ? 'bulkier' : 'denser') + ' than that because of its calorie targets and foods.</p>');
      if (!plan.settings.sharedCanisters) out.push('<p>' + sg.need.map(function (v, i) { return esc(r.canister.people[i].name) + ': ' + n0(v) + ' of ' + n0(r.canister.people[i].usable) + ' cu in'; }).join(' · ') + '</p>');
      sg.short.forEach(function (s) { out.push('<p class="bad">' + (s.who === 'group' ? 'The group' : esc(s.who)) + ' is about ' + n0(s.cuin) + ' cu in short.</p>'); });
    });
    if (r.canister.overflow) {
      out.push('<p><b>Ways to make it fit</b> (biggest first):</p><ul>' + r.canister.tips.map(function (t) {
        return '<li>' + esc(t.text) + (t.cuin ? ' about ' + n0(t.cuin) + ' cu in' : '') + '.</li>';
      }).join('') + '<li>Eat more on day 1 (its food rides outside the canister until the first night).</li></ul>');
    }
    out.push('<p class="muted">Volumes are estimates. Pack one day\'s bag at home, put it in your canister, and adjust "Packing efficiency" in Settings if the real fit differs.</p></section>');

    // daily menu per person
    out.push('<section><h2>Daily menu</h2>');
    r.days.forEach(function (d) {
      var day = d.day;
      out.push('<h3>Day ' + d.dayNum + (plan.startDate ? ' (' + dayDate(d.dayNum) + ')' : '') + ': ' + (day.type === 'rest' ? 'layover day' : n1(day.miles || 0) + ' mi, +' + n0(day.gainFt || 0) + ' / -' + n0(day.lossFt || 0) + ' ft') +
        (day.highFt ? ', high point ' + n0(day.highFt) + ' ft' : '') + (day.offTrailPct ? ', ' + day.offTrailPct + '% off trail' : '') + (day.resupply ? ' <span class="tag">resupply this morning</span>' : '') +
        (day.note ? ' <span class="muted">' + esc(day.note) + '</span>' : '') + '</h3>');
      out.push('<table class="grid menu"><tr><th>Person</th><th>Breakfast</th><th>Lunch and snacks</th><th>Dinner</th><th>Drinks</th><th>Calories</th><th>Weight</th><th>cu in</th></tr>');
      d.people.forEach(function (p, i) {
        function cell(slots) { var l = p.items.filter(function (it) { return slots.indexOf(it.slot) >= 0; }); return l.length ? l.map(itemLabel).join('<br>') : '<span class="muted">none</span>'; }
        out.push('<tr><td>' + esc(r.people[i].name) + (p.hungerPct ? '<br><span class="muted">+' + p.hungerPct + '% hunger</span>' : '') + '</td><td>' + (d.seg.breakfast ? cell(['breakfast']) : '<span class="muted">at home</span>') +
          '</td><td>' + cell(['lunch', 'snacks']) + '</td><td>' + (d.seg.dinner ? cell(['dinner']) : '<span class="muted">on the way home</span>') + '</td><td>' + cell(['drinks']) +
          '</td><td>' + n0(p.kcal) + '<br><span class="muted">need ' + n0(p.target) + '</span></td><td>' + n1(p.oz) + ' oz</td><td>' + n0(p.cuin) + '</td></tr>');
      });
      out.push('</table>');
    });
    if (plan.settings.buffer !== 'none') {
      out.push('<h3>Extra food (' + { half: 'half a day of snacks', snacks: 'a day of lunch and snacks', full: 'a full day' }[plan.settings.buffer] + ', carried the whole trip)</h3><table class="grid"><tr><th>Person</th><th>Items</th><th>Calories</th><th>Weight</th></tr>');
      r.buffer.forEach(function (b, i) { out.push('<tr><td>' + esc(r.people[i].name) + '</td><td>' + b.items.map(itemLabel).join(', ') + '</td><td>' + n0(b.kcal) + '</td><td>' + n1(b.oz) + ' oz</td></tr>'); });
      out.push('</table>');
    }
    out.push('</section>');

    // food bags per person
    out.push('<section class="pagebreak"><h2>Food bags to pack</h2><p class="muted">One bag per person per day, plus the extra-food bag. Label each bag.</p><div class="bags">');
    r.people.forEach(function (pp, i) {
      pp.byDay.forEach(function (d, di) {
        out.push('<div class="bag"><b>' + esc(pp.name) + ', day ' + (di + 1) + '</b> <span class="muted">' + n0(d.kcal) + ' cal, ' + n1(d.oz) + ' oz</span><ul>' +
          mergeItems(d.items).map(function (it) { return '<li>☐ ' + itemLabel(it) + '</li>'; }).join('') + '</ul></div>');
      });
      if (r.buffer[i].items.length) out.push('<div class="bag"><b>' + esc(pp.name) + ', extra food</b> <span class="muted">' + n0(r.buffer[i].kcal) + ' cal</span><ul>' +
        mergeItems(r.buffer[i].items).map(function (it) { return '<li>☐ ' + itemLabel(it) + '</li>'; }).join('') + '</ul></div>');
    });
    out.push('</div></section>');

    // shopping list
    out.push('<section class="pagebreak"><h2>Shopping list (whole group)</h2><table class="grid"><tr><th>Item</th><th>Amount</th><th>Buy</th><th>Calories</th></tr>');
    r.shopping.forEach(function (s) {
      out.push('<tr><td>☐ ' + esc(s.name) + '</td><td>' + qtyText(s.qty) + ' ' + esc(s.unit) + (s.unit !== 'oz' && s.qty > 1 ? 's' : '') + (s.lb ? ' (' + s.lb + ' lb)' : '') + '</td><td>' +
        (s.packages ? s.packages + ' package' + (s.packages > 1 ? 's' : '') + ' of ' + s.pack : '') + '</td><td>' + n0(s.kcal) + '</td></tr>');
    });
    out.push('</table></section>');

    // pack weight by morning
    out.push('<section><h2>Food weight each morning</h2><table class="grid"><tr><th>Person</th>' + plan.days.map(function (d, i) { return '<th>Day ' + (i + 1) + '</th>'; }).join('') + '</tr>');
    r.weights.forEach(function (w) { out.push('<tr><td>' + esc(w.name) + '</td>' + w.mornings.map(function (o) { return '<td>' + lb(o) + '</td>'; }).join('') + '</tr>'); });
    out.push('</table><p class="muted">Before breakfast, counting the extra food and any resupply that morning. Canister weight not included.</p></section>');
    return out.join('');
  }

  function mergeItems(items) {
    var m = {}, order = [];
    items.forEach(function (it) { if (!m[it.id]) { m[it.id] = { id: it.id, qty: 0 }; order.push(it.id); } m[it.id].qty += it.qty; });
    return order.map(function (id) { m[id].qty = Math.round(m[id].qty * 10) / 10; return m[id]; });
  }
  function dayDate(dayNum) {
    var d = new Date(plan.startDate + 'T12:00:00'); if (isNaN(d)) return '';
    d.setDate(d.getDate() + dayNum - 1);
    return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
  }

  // ---- Trip tab
  function renderTrip() {
    var out = ['<section><h2>Trip</h2><div class="form">',
      '<label>Trip name ' + textInput('name', 'wide') + '</label>',
      '<label>Start date <input type="date" data-path="startDate" value="' + esc(plan.startDate || '') + '"></label>',
      '<label>Day 1 starts ' + select('firstDayStart', [['morning', 'in the morning (breakfast at home)'], ['midday', 'around midday'], ['afternoon', 'in the afternoon']]) + '</label>',
      '<label>Last day ends ' + select('lastDayEnd', [['morning', 'in the morning'], ['midday', 'around lunch'], ['afternoon', 'in the afternoon']]) + '</label>',
      '</div><p><label class="filebtn">Read days from a route planner trip (trip.json) <input type="file" id="importTrip" accept=".json,application/json"></label></p>',
      '<p class="muted">The Sierra route planner writes trip.json in each trip folder. This reads its days (miles, climb, descent, high point, off-trail share) and changes nothing in the route planner.</p>' +
      '<p><button data-action="copyTrip">Copy this trip</button> <button data-action="delTrip">Delete this trip from this browser</button></p></section>'];
    var mo = [['', 'usual']].concat(mealList('breakfast').map(function (m) { return [m.id, m.name]; })).concat([['skip', 'none']]);
    var md = [['', 'usual']].concat(mealList('dinner').map(function (m) { return [m.id, m.name]; })).concat([['skip', 'none']]);
    out.push('<section><h2>Days</h2><table class="grid days"><tr><th>Day</th><th>Miles</th><th>Climb ft</th><th>Descent ft</th><th>High point ft</th><th>Off trail %</th><th>Kind</th><th>Resupply that morning</th><th>Breakfast for everyone</th><th>Dinner for everyone</th><th>Note</th><th></th></tr>');
    plan.days.forEach(function (d, i) {
      var p = 'days.' + i + '.';
      out.push('<tr><td>' + (i + 1) + '</td><td>' + numInput(p + 'miles', '0.1') + '</td><td>' + numInput(p + 'gainFt', '50') + '</td><td>' + numInput(p + 'lossFt', '50') + '</td><td>' + numInput(p + 'highFt', '50') +
        '</td><td>' + numInput(p + 'offTrailPct', '5') + '</td><td>' + select(p + 'type', [['normal', 'normal'], ['hard', 'hard'], ['rest', 'layover']]) + '</td><td class="c">' + (i ? '<label class="cell">' + checkbox(p + 'resupply') + '</label>' : '') +
        '</td><td>' + select(p + 'breakfast', mo) + '</td><td>' + select(p + 'dinner', md) + '</td><td>' + textInput(p + 'note') + '</td><td><button data-action="delDay" data-i="' + i + '" title="Remove day">✕</button></td></tr>');
    });
    out.push('</table><p><button data-action="addDay">Add a day</button></p><p class="muted">"Hard" adds ' + plan.settings.hardDayPct + '% for a day whose miles and climb you don\'t know yet. A layover day counts resting plus light camp wandering.</p></section>');
    return out.join('');
  }

  // ---- People tab
  function renderPeople() {
    var out = ['<section><h2>People</h2><p class="muted">Each person gets their own menu and food bags. Body weight and pack weight drive the calorie estimate; nobody else sees these numbers.</p></section>'];
    var canOpts = FP.CANISTERS.map(function (c) { return [c.id, c.name + (c.cuin ? ' (' + c.cuin + ' cu in, ' + c.oz + ' oz)' : '')]; });
    plan.people.forEach(function (p, i) {
      var b = 'people.' + i + '.';
      out.push('<section class="person"><div class="row"><h2>' + esc(p.name || 'Person ' + (i + 1)) + '</h2><span><button data-action="dupPerson" data-i="' + i + '">Copy</button> <button data-action="delPerson" data-i="' + i + '">Remove</button></span></div><div class="form">');
      out.push('<label>Name ' + textInput(b + 'name') + '</label><label>Body weight, lb ' + numInput(b + 'weightLb', '1') + '</label><label>Average pack weight, lb ' + numInput(b + 'packLb', '1') + '</label>');
      out.push('<label>Appetite ' + select(b + 'appetite', [[0.85, 'small eater (-15%)'], [0.9, 'light (-10%)'], [0.95, 'a bit light (-5%)'], [1, 'average'], [1.05, 'a bit big (+5%)'], [1.1, 'big (+10%)'], [1.2, 'very big (+20%)']], 'num') + '</label>');
      out.push('<label>Canister ' + select(b + 'canister', canOpts) + '</label></div>');
      out.push(rotationEditor(i, 'breakfast') + rotationEditor(i, 'dinner'));
      out.push(itemsEditor(i, 'lunch', 'Fixed lunch (every full trail day)', 'qty'));
      out.push(itemsEditor(i, 'snackMix', 'Snack mix (shares; the planner fills the rest of each day\'s calories in these proportions)', 'share'));
      out.push(itemsEditor(i, 'extras', 'Coffee and drinks (per day; trail drinks scale on part days)', 'qty', true));
      out.push('</section>');
    });
    out.push('<p><button data-action="addPerson">Add a person</button></p>');
    return out.join('');
  }
  function rotationEditor(i, slot) {
    var p = plan.people[i], key = slot + 'Rotation', ms = meals(), list = p[key] || [];
    var opts = mealList(slot).map(function (m) { return [m.id, m.name + ' (' + n0(FP.mealKcal(m, foods())) + ' cal)']; });
    var out = '<div class="sub"><h3>' + (slot === 'breakfast' ? 'Breakfasts' : 'Dinners') + ' <span class="muted">(rotates day by day)</span></h3><ol>';
    list.forEach(function (id, k) {
      out += '<li>' + esc(ms[id] ? ms[id].name : id) + ' <span class="muted">' + (ms[id] ? n0(FP.mealKcal(ms[id], foods())) + ' cal' : '') + '</span> <button data-action="delRot" data-i="' + i + '" data-slot="' + slot + '" data-k="' + k + '">✕</button></li>';
    });
    out += '</ol><select id="rot-' + slot + '-' + i + '">' + opts.map(function (o) { return '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>'; }).join('') + '</select> <button data-action="addRot" data-i="' + i + '" data-slot="' + slot + '">Add</button></div>';
    return out;
  }
  function itemsEditor(i, key, title, field, withWhen) {
    var p = plan.people[i], list = p[key] || [], f = foods();
    var out = '<div class="sub"><h3>' + esc(title) + '</h3><table class="grid">';
    var total = list.reduce(function (a, it) { return a + (parseFloat(it.share) || 0); }, 0);
    list.forEach(function (it, k) {
      var fd = f[it.id];
      out += '<tr><td>' + esc(fd ? fd.name : it.id) + '</td><td>' + numInput('people.' + i + '.' + key + '.' + k + '.' + field, field === 'share' ? '5' : '0.5') + ' ' +
        (field === 'share' ? '<span class="muted">' + (total ? Math.round(100 * (parseFloat(it.share) || 0) / total) : 0) + '%</span>' : esc(fd ? fd.unit + (fd.unit === 'oz' ? '' : 's') : '')) + '</td>' +
        (withWhen ? '<td>' + select('people.' + i + '.' + key + '.' + k + '.when', [['breakfast', 'with breakfast'], ['trail', 'on the trail'], ['dinner', 'with dinner']]) + '</td>' : '') +
        '<td><button data-action="delItem" data-i="' + i + '" data-key="' + key + '" data-k="' + k + '">✕</button></td></tr>';
    });
    var filt = key === 'extras' ? function (x) { return x.cat === 'drink'; } : function (x) { return x.cat !== 'drink'; };
    out += '</table><select id="add-' + key + '-' + i + '">' + foodOptions(filt).map(function (o) { return '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>'; }).join('') +
      '</select> <button data-action="addItem" data-i="' + i + '" data-key="' + key + '">Add</button></div>';
    return out;
  }

  // ---- Food tab
  function renderFood() {
    var out = ['<section><h2>Foods</h2><p class="muted">Amounts are per unit. Built-in numbers are typical values from USDA data or common labels, kept on the low side for calories so plans err toward more food. Check your own labels and add your favorites below; your foods are saved with the trip and in this browser.</p>'];
    out.push('<table class="grid"><tr><th>Food</th><th>Kind</th><th>Unit</th><th>oz</th><th>Calories</th><th>cu in</th><th>Cal per oz</th><th>Keeps (days)</th><th>Source</th><th></th></tr>');
    foodList().forEach(function (f) {
      var custom = (plan.customFoods || []).indexOf(f) >= 0;
      out.push('<tr><td>' + esc(f.name) + '</td><td>' + esc(f.cat) + ', ' + esc(f.style) + '</td><td>' + esc(f.unit) + '</td><td>' + f.oz + '</td><td>' + f.kcal + '</td><td>' + f.cuin + (f.cuinRepack ? ' (' + f.cuinRepack + ' repacked)' : '') +
        '</td><td>' + Math.round(f.kcal / f.oz) + '</td><td>' + (f.keeps || '') + '</td><td class="muted">' + esc(f.src || '') + '</td><td>' + (custom ? '<button data-action="delFood" data-id="' + esc(f.id) + '">✕</button>' : '') + '</td></tr>');
    });
    out.push('</table></section>');
    out.push('<section><h2>Add a food</h2><p class="muted">Copy calories and weight from the label for one unit (one pouch, one bar, or one ounce of a bulk food). If you don\'t know the volume, pick how bulky it is.</p><div class="form" id="newfood">' +
      '<label>Name <input type="text" name="name" class="wide"></label>' +
      '<label>Kind <select name="cat"><option value="snack">snack</option><option value="lunch">lunch</option><option value="breakfast">breakfast</option><option value="dinner">dinner</option><option value="drink">drink</option></select></label>' +
      '<label>Style <select name="style"><option>freeze-dried</option><option>dehydrated</option><option>shelf-stable</option><option>fresh</option></select></label>' +
      '<label>Counted as <select name="unit"><option value="oz">ounces (bulk)</option><option value="pouch">pouches</option><option value="bar">bars</option><option value="packet">packets</option><option value="piece">pieces</option></select></label>' +
      '<label>Weight of one unit, oz <input type="number" name="oz" step="0.05" value="1"></label><label>Calories in one unit <input type="number" name="kcal" step="5"></label>' +
      '<label>Volume of one unit, cu in <input type="number" name="cuin" step="0.5" placeholder="or pick below"></label>' +
      '<label>How bulky <select name="bulk"><option value="1.8">dense: nut butter, cheese, salami, oil, chocolate</option><option value="3" selected>medium: nuts, trail mix, bars</option><option value="4.5">bulky: jerky, dried fruit, crackers</option><option value="7">very bulky: chips, cereal</option><option value="11">freeze-dried pouch</option></select></label>' +
      '<label>Keeps how many days (fresh food) <input type="number" name="keeps" step="1"></label>' +
      '</div><p><button data-action="addFood">Add food</button></p></section>');
    // meals
    out.push('<section><h2>Meals</h2><p class="muted">A breakfast or dinner is a meal made of foods. Make your own, then pick it in a person\'s rotation or for a whole day on the Trip tab.</p><ul>');
    mealList().forEach(function (m) {
      var custom = (plan.customMeals || []).indexOf(m) >= 0;
      out.push('<li><b>' + esc(m.name) + '</b> (' + m.slot + ', ' + n0(FP.mealKcal(m, foods())) + ' cal): ' + m.items.map(itemLabel).join(', ') + (custom ? ' <button data-action="delMeal" data-id="' + esc(m.id) + '">✕</button>' : '') + '</li>');
    });
    out.push('</ul><h3>New meal</h3><div class="form" id="newmeal"><label>Name <input type="text" name="name" class="wide"></label><label>For <select name="slot"><option>dinner</option><option>breakfast</option></select></label>' +
      '<label>Ingredients, one per line as amount then food, e.g. "2 Flour tortilla" <textarea name="items" rows="4" placeholder="1 Freeze-dried dinner pouch&#10;0.5 Olive oil"></textarea></label></div><p class="muted">Food names must match the list above (the start of the name is enough).</p><p><button data-action="addMeal">Add meal</button></p></section>');
    return out.join('');
  }

  // ---- Settings tab
  function renderSettings() {
    var s = 'settings.';
    return '<section><h2>How much food</h2><div class="form">' +
      '<label>Carry this % of the estimated burn ' + numInput(s + 'carryPct', '5') + '</label>' +
      '<label>Extra food ' + select(s + 'buffer', [['none', 'none'], ['half', 'half a day of snacks'], ['snacks', 'a day of lunch and snacks'], ['full', 'a full day of food']]) + '</label>' +
      '<label>Hiker hunger starts on day ' + numInput(s + 'hungerStartDay', '1') + '</label><label>Hunger adds this % per day ' + numInput(s + 'hungerPctPerDay', '1') + '</label><label>Hunger tops out at % ' + numInput(s + 'hungerMaxPct', '1') + '</label>' +
      '<label>Least lunch and snacks on a full day, calories ' + numInput(s + 'minTrailKcal', '50') + '</label></div>' +
      '<p class="muted">Groups often run short at the end because appetite grows after the first few days. Hunger adds a little more food each day from the day you pick, and every day is rounded up to whole bars and half ounces, never down.</p></section>' +
      '<section><h2>Bear canisters</h2><div class="form"><label>Packing efficiency, % of volume you really fill ' + numInput(s + 'packingEfficiency', '1') + '</label>' +
      '<label>Toiletries, sunscreen and trash per person, cu in ' + numInput(s + 'scentedCuin', '5') + '</label>' +
      '<label>Repack pouches into zip bags ' + checkbox(s + 'repackPouches') + '</label><label>Day 1 food rides outside the canister ' + checkbox(s + 'day1OutsideCanister') + '</label>' +
      '<label>Group shares canister space ' + checkbox(s + 'sharedCanisters') + '</label></div>' +
      '<p class="muted">Canister sizes are published capacities (from SectionHiker\'s and Exploring Wild\'s canister comparisons). Turn off "Group shares" to check each person\'s food against their own canister.</p></section>' +
      '<section><h2>Calorie model</h2><p class="muted">Burn per day = resting (body weight × rest rate) + walking (body + pack × miles × walking rate, more off trail) + climbing (body + pack × feet up × climb rate) + descending, then +' +
      'altitude % on days above the altitude line, × appetite, + hunger. A typical day comes out at 16 to 25 calories per pound of body weight, the range most backpacking guides give. Change these only if your trips tell you to.</p><div class="form">' +
      '<label>Rest rate, cal per lb of body weight per day ' + numInput(s + 'restKcalPerLb', '0.5') + '</label><label>Walking rate, cal per lb per mile ' + numInput(s + 'walkKcalPerLbMile', '0.01') + '</label>' +
      '<label>Off-trail walking costs this much more (0.25 = 25%) ' + numInput(s + 'offTrailExtra', '0.05') + '</label><label>Climb rate, cal per lb per foot up ' + numInput(s + 'climbKcalPerLbFt', '0.0001') + '</label>' +
      '<label>Descent rate, cal per lb per foot down ' + numInput(s + 'descentKcalPerLbFt', '0.0001') + '</label><label>Altitude line, ft ' + numInput(s + 'altitudeFt', '100') + '</label><label>Altitude adds % ' + numInput(s + 'altitudePct', '1') + '</label>' +
      '<label>A "hard" day adds % ' + numInput(s + 'hardDayPct', '1') + '</label><label>Layover day camp activity, cal ' + numInput(s + 'restDayKcal', '50') + '</label></div>' +
      '<p><button data-action="resetSettings">Reset to defaults</button></p></section>';
  }

  // ---------------------------------------------------------------- events
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t.id === 'importTrip') return importTrip(t);
    if (t.id === 'tripPick') return switchTo(t.value, null);
    var path = t.dataset && t.dataset.path; if (!path) return;
    var v;
    if (t.dataset.type === 'bool') v = t.checked;
    else if (t.dataset.type === 'num') { v = parseFloat(t.value); if (!isFinite(v)) v = 0; }
    else v = t.value;
    setPath(path, v);
    render();
  });

  document.addEventListener('click', function (e) {
    var t = e.target.closest('button'); if (!t) return;
    if (t.dataset.tab) { tab = t.dataset.tab; render(); window.scrollTo(0, 0); return; }
    var a = t.dataset.action; if (!a) return;
    var i = parseInt(t.dataset.i, 10), p = plan.people[i];
    switch (a) {
      case 'addDay': plan.days.push(Object.assign({}, plan.days[plan.days.length - 1] || { miles: 8, gainFt: 1500, lossFt: 1500, highFt: 9000 }, { resupply: false, note: '', breakfast: '', dinner: '' })); break;
      case 'delDay': if (plan.days.length > 1) plan.days.splice(i, 1); break;
      case 'addPerson': plan.people.push(FP.defaultPerson('Person ' + (plan.people.length + 1))); break;
      case 'dupPerson': var c = JSON.parse(JSON.stringify(p)); c.name = p.name + ' (copy)'; plan.people.splice(i + 1, 0, c); break;
      case 'delPerson': if (confirm('Remove ' + (p.name || 'this person') + '?')) plan.people.splice(i, 1); break;
      case 'addRot': p[t.dataset.slot + 'Rotation'] = (p[t.dataset.slot + 'Rotation'] || []).concat([$('#rot-' + t.dataset.slot + '-' + i).value]); break;
      case 'delRot': p[t.dataset.slot + 'Rotation'].splice(parseInt(t.dataset.k, 10), 1); break;
      case 'addItem':
        var id = $('#add-' + t.dataset.key + '-' + i).value, key = t.dataset.key;
        var row = key === 'snackMix' ? { id: id, share: 10 } : key === 'extras' ? { id: id, qty: 1, when: 'breakfast' } : { id: id, qty: 1 };
        p[key] = (p[key] || []).concat([row]); break;
      case 'delItem': p[t.dataset.key].splice(parseInt(t.dataset.k, 10), 1); break;
      case 'addFood': if (!addFood()) return; break;
      case 'delFood': plan.customFoods = plan.customFoods.filter(function (f) { return f.id !== t.dataset.id; }); break;
      case 'addMeal': if (!addMeal()) return; break;
      case 'delMeal': plan.customMeals = plan.customMeals.filter(function (m) { return m.id !== t.dataset.id; }); break;
      case 'resetSettings': plan.settings = JSON.parse(JSON.stringify(FP.DEFAULT_SETTINGS)); break;
      case 'new': addTrip(FP.defaultPlan(), 'trip'); return;
      case 'sample': addTrip(samplePlan(), 'plan'); return;
      case 'copyTrip': var cp = JSON.parse(JSON.stringify(plan)); cp.name = (plan.name || 'Trip') + ' (copy)'; addTrip(cp, null); return;
      case 'delTrip':
        if (!confirm('Delete "' + (plan.name || 'this trip') + '" from this browser?' + (keeper.state.linked ? ' Your file ' + keeper.state.file + ' stays on your computer.' : ' Save it to a file first if you might want it again.'))) return;
        keeper.forget(); delete book.trips[book.current];
        if (!tripIds().length) { book.trips[newId()] = FP.defaultPlan(); }
        switchTo(tripIds()[0], 'plan'); return;
      case 'save': keeper.save(); return;
      case 'saveAs': keeper.saveAs(); return;
      case 'open': openFile(); return;
      case 'reconnect': keeper.reconnect(); return;
      case 'welcomeOk': try { localStorage.setItem(SEEN, '1'); } catch (err) { /* ignore */ } showStatus(); return;
      case 'print': tab = 'plan'; render(); setTimeout(function () { window.print(); }, 50); return;
      default: return;
    }
    render();
  });

  function addFood() {
    var box = $('#newfood'), g = function (n) { return box.querySelector('[name=' + n + ']').value; };
    var name = g('name').trim(), kcal = parseFloat(g('kcal')), oz = parseFloat(g('oz'));
    if (!name || !(kcal >= 0) || !(oz > 0)) { alert('Give the food a name, a weight and calories.'); return false; }
    var cuin = parseFloat(g('cuin')); if (!(cuin > 0)) cuin = Math.round(parseFloat(g('bulk')) * oz * 10) / 10;
    var unit = g('unit'), id = 'my-' + slug(name);
    plan.customFoods = (plan.customFoods || []).filter(function (f) { return f.id !== id; });
    var f = { id: id, name: name, cat: g('cat'), style: g('style'), unit: unit, discrete: unit !== 'oz', oz: oz, kcal: kcal, cuin: cuin, src: 'my label' };
    var keeps = parseInt(g('keeps'), 10); if (keeps > 0) f.keeps = keeps;
    if (g('bulk') === '11' && unit === 'pouch') f.cuinRepack = Math.round(cuin * 0.65);
    plan.customFoods.push(f);
    return true;
  }
  function addMeal() {
    var box = $('#newmeal'), name = box.querySelector('[name=name]').value.trim(), slot = box.querySelector('[name=slot]').value;
    var lines = box.querySelector('[name=items]').value.split('\n').map(function (l) { return l.trim(); }).filter(Boolean);
    if (!name || !lines.length) { alert('Give the meal a name and at least one ingredient.'); return false; }
    var items = [], fl = foodList();
    for (var k = 0; k < lines.length; k++) {
      var m = lines[k].match(/^([\d.\/]+)\s+(.+)$/);
      if (!m) { alert('Couldn\'t read "' + lines[k] + '". Write the amount first, like "2 Flour tortilla".'); return false; }
      var q = m[1].indexOf('/') > 0 ? m[1].split('/').reduce(function (a, b) { return parseFloat(a) / parseFloat(b); }) : parseFloat(m[1]);
      var want = m[2].toLowerCase();
      var f = fl.filter(function (x) { return x.name.toLowerCase() === want; })[0] || fl.filter(function (x) { return x.name.toLowerCase().indexOf(want) === 0; })[0] || fl.filter(function (x) { return x.name.toLowerCase().indexOf(want) >= 0; })[0];
      if (!f) { alert('No food called "' + m[2] + '". Add it under "Add a food" first.'); return false; }
      items.push({ id: f.id, qty: q });
    }
    plan.customMeals = (plan.customMeals || []).concat([{ id: 'mymeal-' + slug(name), name: name, slot: slot, items: items }]);
    return true;
  }

  function readJson(input, cb) {
    var file = input.files && input.files[0]; if (!file) return;
    var rd = new FileReader();
    rd.onload = function () { try { cb(JSON.parse(rd.result), file.name); } catch (err) { alert('That file couldn\'t be read: ' + err.message); } input.value = ''; };
    rd.readAsText(file);
  }
  function importTrip(input) {
    readJson(input, function (trip) {
      var imp = FP.importRouteTrip(trip);
      if (!confirm('Replace the ' + plan.days.length + ' days here with the ' + imp.days.length + ' days from "' + imp.name + '"? People and foods stay as they are.')) return;
      plan.days = imp.days; plan.name = imp.name + ' food'; plan.routeTrip = imp.name; render();
    });
  }
  // Open a saved plan file as a trip of its own (nothing here is replaced).
  function openFile() {
    keeper.open(['.json'], function (txt, name, link) {
      var data;
      try { data = JSON.parse(txt); } catch (err) { alert('That file couldn\'t be read: ' + err.message); return; }
      if (data && Array.isArray(data.days) && data.days.length && data.days[0].gain_ft !== undefined && !data.people) {
        alert('That looks like a route planner trip. Use "Read days from a route planner trip" on the Trip and days tab.'); return;
      }
      if (!data || !Array.isArray(data.people) || !Array.isArray(data.days)) { alert('"' + name + '" is not a food plan file.'); return; }
      var p = FP.normalize(data), j = JSON.stringify(p);
      var same = tripIds().filter(function (id) { return JSON.stringify(book.trips[id]) === j; })[0];
      var id = same || newId();
      if (!same) book.trips[id] = p;
      book.current = id; plan = book.trips[id]; lastJson = JSON.stringify(plan); tab = 'plan';
      keeper.bind('food-planner:' + id).then(function () { link('food-planner:' + id); render(); });
    });
  }
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (e.key === 's' || e.key === 'S')) { e.preventDefault(); keeper.save(); }
  });

  render();
})();
