/* Backpacking food planner: calculation engine.
   Plain JavaScript, no libraries. Works in a browser and in Node (for tests).
   All weights in ounces (oz), volumes in cubic inches (cu in), energy in kcal ("calories"). */
(function (root) {
  'use strict';

  // ------------------------------------------------------------------ data

  // Published capacities. Sources: SectionHiker, "How Many Days of Food Can You Pack in a
  // Bear Canister or Ursack?" and Exploring Wild, "Backpacking Bear Canisters: Price vs Weight
  // vs Capacity". Both give the rule of thumb of about 100 cu in per person per day.
  var CANISTERS = [
    { id: 'none', name: 'No canister (food in someone else\'s)', cuin: 0, oz: 0 },
    { id: 'bv425', name: 'BearVault BV425 Sprint', cuin: 305, oz: 28 },
    { id: 'bv450', name: 'BearVault BV450 Jaunt', cuin: 440, oz: 33 },
    { id: 'bvone', name: 'BearVault BVOne', cuin: 505, oz: 31.6 },
    { id: 'bv475', name: 'BearVault BV475 Trek', cuin: 565, oz: 36 },
    { id: 'bv500', name: 'BearVault BV500 Journey', cuin: 700, oz: 41 },
    { id: 'scout', name: 'Bearikade Scout', cuin: 500, oz: 28 },
    { id: 'weekender', name: 'Bearikade Weekender', cuin: 650, oz: 31 },
    { id: 'blazer', name: 'Bearikade Blazer', cuin: 750, oz: 33 },
    { id: 'expedition', name: 'Bearikade Expedition', cuin: 900, oz: 36 },
    { id: 'garcia', name: 'Garcia Backpacker\'s Cache', cuin: 614, oz: 44 },
    { id: 'bearkeg', name: 'Counter Assault Bear Keg', cuin: 716, oz: 56 },
    { id: 'udap', name: 'UDAP No-Fed-Bear', cuin: 455, oz: 39 },
    { id: 'lilsami', name: 'Lighter1 Lil Sami', cuin: 300, oz: 28 },
    { id: 'bigdaddy', name: 'Lighter1 Big Daddy', cuin: 650, oz: 43 },
    { id: 'barebox', name: 'Bare Boxer Contender', cuin: 275, oz: 27 },
    { id: 'champ', name: 'Bare Boxer Champ', cuin: 652, oz: 38 }
  ];

  // cat: breakfast | dinner | lunch | snack | drink (any item can go in any meal; cat sorts lists)
  // unit: what you count. oz/kcal/cuin are per one unit. discrete: whole units only.
  // cuinRepack: volume if repackaged into a zip bag (pouches only).
  // keeps: days it stays good unrefrigerated in summer (fresh food). pack: units per store package.
  // src: where the numbers come from. Values err low on calories so the plan errs toward more food.
  var FOODS = [
    // breakfast
    { id: 'fd-breakfast', name: 'Freeze-dried breakfast pouch, 2-serving', cat: 'breakfast', style: 'freeze-dried', unit: 'pouch', discrete: true, oz: 4.5, kcal: 480, cuin: 60, cuinRepack: 40, src: 'typical; check your label. Volume is an estimate' },
    { id: 'oatmeal', name: 'Instant oatmeal packet', cat: 'breakfast', style: 'dehydrated', unit: 'packet', discrete: true, oz: 1.5, kcal: 160, cuin: 7, pack: 10, src: 'label example' },
    { id: 'granola', name: 'Granola', cat: 'breakfast', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 125, cuin: 3.5, src: 'typical label' },
    { id: 'milk-powder', name: 'Whole milk powder', cat: 'breakfast', style: 'dehydrated', unit: 'oz', oz: 1, kcal: 140, cuin: 3.5, src: 'USDA' },
    { id: 'bagel', name: 'Bagel (fresh)', cat: 'breakfast', style: 'fresh', unit: 'bagel', discrete: true, oz: 3.5, kcal: 270, cuin: 15, keeps: 4, pack: 6, src: 'USDA' },
    { id: 'poptarts', name: 'Pop-Tarts, 2-pastry pack', cat: 'breakfast', style: 'shelf-stable', unit: 'pack', discrete: true, oz: 3.7, kcal: 370, cuin: 15, pack: 8, src: 'typical; check your label' },
    // dinner
    { id: 'fd-dinner', name: 'Freeze-dried dinner pouch, 2-serving (e.g., Backpacker\'s Pantry Pad Thai)', cat: 'dinner', style: 'freeze-dried', unit: 'pouch', discrete: true, oz: 6.2, kcal: 740, cuin: 70, cuinRepack: 45, src: 'REI listing for Pad Thai: 6.2 oz, 2 x 370 kcal. Volume is an estimate' },
    { id: 'ramen', name: 'Ramen noodle packet', cat: 'dinner', style: 'dehydrated', unit: 'packet', discrete: true, oz: 3, kcal: 370, cuin: 20, pack: 6, src: 'typical label' },
    { id: 'instant-potatoes', name: 'Instant mashed potatoes', cat: 'dinner', style: 'dehydrated', unit: 'oz', oz: 1, kcal: 100, cuin: 3.5, src: 'USDA' },
    { id: 'couscous', name: 'Couscous, dry', cat: 'dinner', style: 'dehydrated', unit: 'oz', oz: 1, kcal: 105, cuin: 2.5, src: 'USDA' },
    { id: 'tuna', name: 'Tuna pouch, 2.6 oz', cat: 'dinner', style: 'shelf-stable', unit: 'pouch', discrete: true, oz: 2.6, kcal: 70, cuin: 6, src: 'typical; check your label' },
    { id: 'olive-oil', name: 'Olive oil', cat: 'dinner', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 250, cuin: 2.2, src: 'USDA' },
    { id: 'parmesan', name: 'Parmesan, hard', cat: 'dinner', style: 'fresh', unit: 'oz', oz: 1, kcal: 110, cuin: 1.7, keeps: 14, src: 'USDA' },
    // lunch
    { id: 'tortilla', name: 'Flour tortilla, 10 inch', cat: 'lunch', style: 'shelf-stable', unit: 'tortilla', discrete: true, oz: 2.5, kcal: 210, cuin: 8, keeps: 10, pack: 8, src: 'typical label' },
    { id: 'peanut-butter', name: 'Peanut butter', cat: 'lunch', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 165, cuin: 1.8, src: 'USDA' },
    { id: 'salami', name: 'Hard salami', cat: 'lunch', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 110, cuin: 1.8, keeps: 14, src: 'USDA' },
    { id: 'cheese', name: 'Hard cheese (cheddar, gouda)', cat: 'lunch', style: 'fresh', unit: 'oz', oz: 1, kcal: 110, cuin: 1.7, keeps: 5, src: 'USDA' },
    { id: 'crackers', name: 'Crackers', cat: 'lunch', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 120, cuin: 5, src: 'typical label' },
    // snacks
    { id: 'trail-mix', name: 'Trail mix with chocolate', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 135, cuin: 3, src: 'USDA' },
    { id: 'almonds', name: 'Almonds', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 160, cuin: 2.8, src: 'USDA' },
    { id: 'cashews', name: 'Cashews', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 155, cuin: 2.8, src: 'USDA' },
    { id: 'peanuts', name: 'Peanuts, roasted', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 160, cuin: 2.8, src: 'USDA' },
    { id: 'jerky', name: 'Beef jerky', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 80, cuin: 4, src: 'typical label' },
    { id: 'dark-choc', name: 'Dark chocolate', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 160, cuin: 1.8, src: 'USDA' },
    { id: 'energy-bar', name: 'Energy bar, 2.4 oz (Clif-type)', cat: 'snack', style: 'shelf-stable', unit: 'bar', discrete: true, oz: 2.4, kcal: 250, cuin: 6, pack: 12, src: 'typical label' },
    { id: 'nut-bar', name: 'Nut bar, 1.4 oz (KIND-type)', cat: 'snack', style: 'shelf-stable', unit: 'bar', discrete: true, oz: 1.4, kcal: 180, cuin: 3.5, pack: 12, src: 'typical label' },
    { id: 'candy-bar', name: 'Candy bar, 1.86 oz (Snickers-type)', cat: 'snack', style: 'shelf-stable', unit: 'bar', discrete: true, oz: 1.86, kcal: 250, cuin: 4, src: 'label example' },
    { id: 'dried-mango', name: 'Dried mango', cat: 'snack', style: 'dehydrated', unit: 'oz', oz: 1, kcal: 90, cuin: 3.5, src: 'typical label' },
    { id: 'dates', name: 'Dates', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 80, cuin: 2.2, src: 'USDA' },
    { id: 'gummies', name: 'Gummy candy', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 95, cuin: 2.5, src: 'typical label' },
    { id: 'corn-chips', name: 'Corn chips (Fritos-type)', cat: 'snack', style: 'shelf-stable', unit: 'oz', oz: 1, kcal: 160, cuin: 6, src: 'typical label' },
    // drinks
    { id: 'instant-coffee', name: 'Instant coffee packet', cat: 'drink', style: 'dehydrated', unit: 'packet', discrete: true, oz: 0.1, kcal: 5, cuin: 0.4, pack: 8, src: 'typical label' },
    { id: 'ground-coffee', name: 'Ground coffee, one cup\'s worth', cat: 'drink', style: 'shelf-stable', unit: 'cup', discrete: true, oz: 0.6, kcal: 2, cuin: 3, src: 'estimate (about 17 g a cup)' },
    { id: 'creamer', name: 'Creamer powder, one cup\'s worth', cat: 'drink', style: 'dehydrated', unit: 'serving', discrete: true, oz: 0.2, kcal: 30, cuin: 0.7, src: 'typical label' },
    { id: 'sugar', name: 'Sugar packet', cat: 'drink', style: 'shelf-stable', unit: 'packet', discrete: true, oz: 0.14, kcal: 15, cuin: 0.3, src: 'typical label' },
    { id: 'tea', name: 'Tea bag', cat: 'drink', style: 'shelf-stable', unit: 'bag', discrete: true, oz: 0.07, kcal: 0, cuin: 0.5, src: 'estimate' },
    { id: 'cocoa', name: 'Hot cocoa packet', cat: 'drink', style: 'dehydrated', unit: 'packet', discrete: true, oz: 1.25, kcal: 140, cuin: 3, pack: 8, src: 'typical; check your label' },
    { id: 'electrolyte', name: 'Electrolyte drink mix, sugared', cat: 'drink', style: 'dehydrated', unit: 'serving', discrete: true, oz: 0.75, kcal: 80, cuin: 1.6, src: 'typical label' },
    { id: 'electrolyte-tab', name: 'Electrolyte tablet, zero calorie', cat: 'drink', style: 'shelf-stable', unit: 'tablet', discrete: true, oz: 0.15, kcal: 10, cuin: 0.3, src: 'typical label' }
  ];

  // A meal is a named set of items (qty in each item's unit). Breakfasts and dinners are meals.
  var MEALS = [
    { id: 'm-fd-breakfast', name: 'Freeze-dried breakfast pouch', slot: 'breakfast', items: [{ id: 'fd-breakfast', qty: 1 }] },
    { id: 'm-oatmeal', name: 'Oatmeal (2 packets), milk powder, almonds', slot: 'breakfast', items: [{ id: 'oatmeal', qty: 2 }, { id: 'milk-powder', qty: 1 }, { id: 'almonds', qty: 1 }] },
    { id: 'm-granola', name: 'Granola with milk powder', slot: 'breakfast', items: [{ id: 'granola', qty: 3 }, { id: 'milk-powder', qty: 1.5 }] },
    { id: 'm-bagel', name: 'Bagel with peanut butter (fresh)', slot: 'breakfast', items: [{ id: 'bagel', qty: 1 }, { id: 'peanut-butter', qty: 1.5 }] },
    { id: 'm-poptarts', name: 'Pop-Tarts', slot: 'breakfast', items: [{ id: 'poptarts', qty: 1 }] },
    { id: 'm-fd-dinner', name: 'Freeze-dried dinner pouch (whole 2-serving pouch)', slot: 'dinner', items: [{ id: 'fd-dinner', qty: 1 }] },
    { id: 'm-ramen-bomb', name: 'Ramen bomb: ramen, mashed potatoes, olive oil', slot: 'dinner', items: [{ id: 'ramen', qty: 1 }, { id: 'instant-potatoes', qty: 1.5 }, { id: 'olive-oil', qty: 0.5 }] },
    { id: 'm-couscous', name: 'Couscous with tuna, parmesan and olive oil', slot: 'dinner', items: [{ id: 'couscous', qty: 3 }, { id: 'tuna', qty: 1 }, { id: 'parmesan', qty: 1 }, { id: 'olive-oil', qty: 0.5 }] },
    { id: 'm-burritos', name: 'Fresh burritos: tortillas, cheese, salami', slot: 'dinner', items: [{ id: 'tortilla', qty: 2 }, { id: 'cheese', qty: 2 }, { id: 'salami', qty: 2 }] }
  ];

  var DEFAULT_SETTINGS = {
    restKcalPerLb: 11,          // 24 hours of resting and camp life, per lb of body weight
    walkKcalPerLbMile: 0.33,    // walking cost per lb (body + pack) per mile, on trail
    offTrailExtra: 0.25,        // extra walking cost on off-trail miles (0.25 = 25% more)
    climbKcalPerLbFt: 0.00147,  // lifting body + pack 1 ft at about 22% muscle efficiency
    descentKcalPerLbFt: 0.0004, // going down costs about a quarter of going up
    altitudeFt: 8000,           // above this high point, add altitudePct
    altitudePct: 10,
    hardDayPct: 15,             // a day marked hard with no miles entered
    restDayKcal: 300,           // camp wandering on a layover day, on top of resting
    carryPct: 100,              // plan to carry this % of the estimated burn
    hungerStartDay: 3,          // "hiker hunger": from this day on, eat more each day
    hungerPctPerDay: 4,
    hungerMaxPct: 20,
    minTrailKcal: 900,          // a full trail day never gets less lunch + snacks than this
    buffer: 'snacks',           // none | half (half a day of lunch + snacks) | snacks (a day of lunch + snacks) | full (also breakfast + dinner)
    day1OutsideCanister: true,  // food eaten on the day it starts can ride in the pack
    packingEfficiency: 90,      // % of a canister's volume you can actually fill
    scentedCuin: 25,            // toiletries, sunscreen, trash, per person, in the canister
    repackPouches: false,
    sharedCanisters: true       // group packs all canisters together vs. each person on their own
  };

  // ------------------------------------------------------------------ helpers

  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function num(v, d) { var n = parseFloat(v); return isFinite(n) ? n : d; }
  function round1(x) { return Math.round(x * 10) / 10; }
  function ceilTo(x, step) { return Math.ceil(x / step - 1e-9) * step; }

  function foodIndex(plan) {
    var idx = {};
    FOODS.forEach(function (f) { idx[f.id] = f; });
    (plan.customFoods || []).forEach(function (f) { idx[f.id] = f; });
    return idx;
  }
  function mealIndex(plan) {
    var idx = {};
    MEALS.forEach(function (m) { idx[m.id] = m; });
    (plan.customMeals || []).forEach(function (m) { idx[m.id] = m; });
    return idx;
  }
  function canisterById(id) {
    for (var i = 0; i < CANISTERS.length; i++) if (CANISTERS[i].id === id) return CANISTERS[i];
    return CANISTERS[0];
  }

  // what a day covers on the trail
  function daySegment(i, n, plan) {
    var seg = { breakfast: true, trail: 1, dinner: true };
    if (n === 1) {
      seg.breakfast = false; seg.dinner = false;
      seg.trail = { morning: 1, midday: 0.6, afternoon: 0.3 }[plan.firstDayStart] || 1;
      return seg;
    }
    if (i === 0) {
      seg.breakfast = false; // eaten at home or the trailhead
      seg.trail = { morning: 1, midday: 0.6, afternoon: 0.3 }[plan.firstDayStart] || 1;
    }
    if (i === n - 1) {
      seg.dinner = false; // eaten on the drive home
      seg.trail = { morning: 0.3, midday: 0.6, afternoon: 1 }[plan.lastDayEnd] || 0.6;
    }
    return seg;
  }

  // estimated burn for one person on one day (kcal), before carryPct
  function dayEnergy(day, person, s, dayNum) {
    var body = num(person.weightLb, 170);
    var total = body + num(person.packLb, 35);
    var rest = body * s.restKcalPerLb;
    var miles = num(day.miles, 0), gain = num(day.gainFt, 0), loss = num(day.lossFt, 0);
    var offPct = Math.min(100, Math.max(0, num(day.offTrailPct, 0)));
    var move = 0;
    if (day.type === 'rest') {
      move = s.restDayKcal;
    } else {
      move = total * miles * s.walkKcalPerLbMile * (1 + s.offTrailExtra * offPct / 100) +
             total * gain * s.climbKcalPerLbFt + total * loss * s.descentKcalPerLbFt;
    }
    var e = rest + move;
    if (day.type === 'hard') e *= 1 + s.hardDayPct / 100;
    if (num(day.highFt, 0) > s.altitudeFt) e *= 1 + s.altitudePct / 100;
    e *= num(person.appetite, 1);
    var hunger = 0;
    if (dayNum >= s.hungerStartDay) hunger = Math.min(s.hungerMaxPct, s.hungerPctPerDay * (dayNum - s.hungerStartDay + 1));
    return { burn: e, hungerPct: hunger, target: e * (1 + hunger / 100) * s.carryPct / 100,
             parts: { rest: rest, move: move } };
  }

  function addItem(list, food, qty, slot) {
    if (!food || !(qty > 0)) return;
    list.push({ id: food.id, qty: qty, slot: slot });
  }

  function itemTotals(items, foods, repack) {
    var t = { kcal: 0, oz: 0, cuin: 0 };
    items.forEach(function (it) {
      var f = foods[it.id]; if (!f) return;
      t.kcal += f.kcal * it.qty;
      t.oz += f.oz * it.qty;
      t.cuin += ((repack && f.cuinRepack) ? f.cuinRepack : f.cuin) * it.qty;
    });
    return t;
  }

  // Fill kcal with the person's snack mix in its proportions: whole units for discrete foods,
  // half ounces for bulk. Starts just under each share, then adds one step at a time to the
  // item furthest below its share until the total reaches the target. Never under, and over
  // by less than one step.
  function fillSnacks(kcal, mix, foods) {
    var out = [];
    if (!(kcal > 0)) return out;
    var valid = (mix || []).filter(function (m) { return foods[m.id] && num(m.share, 0) > 0; });
    if (!valid.length) valid = [{ id: 'trail-mix', share: 1 }];
    var sum = valid.reduce(function (a, m) { return a + num(m.share, 0); }, 0);
    var rows = valid.map(function (m) {
      var f = foods[m.id], step = f.discrete ? 1 : 0.5;
      var exact = (kcal * num(m.share, 0) / sum) / f.kcal;
      return { f: f, step: step, exact: exact, q: Math.floor(exact / step + 1e-9) * step };
    });
    var total = function () { return rows.reduce(function (a, r) { return a + r.q * r.f.kcal; }, 0); };
    var guard = 0;
    while (total() < kcal - 1e-6 && guard++ < 1000) {
      var best = null, bestGap = -Infinity;
      rows.forEach(function (r) {
        var gap = (r.exact - r.q) / r.step; // how many steps short of its share
        if (gap > bestGap) { bestGap = gap; best = r; }
      });
      best.q += best.step;
    }
    rows.forEach(function (r) { if (r.q > 0) out.push({ id: r.f.id, qty: Math.round(r.q * 10) / 10, slot: 'snacks' }); });
    return out;
  }

  function pickMeal(person, slot, dayIndex, day, meals) {
    var override = day[slot];
    if (override && meals[override]) return meals[override];
    if (override === 'skip') return null;
    var list = (person[slot + 'Rotation'] || []).filter(function (id) { return meals[id]; });
    if (!list.length) return null;
    return meals[list[dayIndex % list.length]];
  }

  // ------------------------------------------------------------------ main

  function compute(planIn) {
    var plan = normalize(planIn);
    var s = plan.settings;
    var foods = foodIndex(plan), meals = mealIndex(plan);
    var n = plan.days.length;
    var warnings = [];
    var res = { plan: plan, days: [], people: [], buffer: [], warnings: warnings };

    plan.people.forEach(function (p, pi) {
      res.people.push({ name: p.name || ('Person ' + (pi + 1)), totals: { kcal: 0, oz: 0, cuin: 0, target: 0 }, byDay: [] });
    });

    for (var di = 0; di < n; di++) {
      var day = plan.days[di], dayNum = di + 1;
      var seg = daySegment(di, n, plan);
      var dres = { dayNum: dayNum, day: day, seg: seg, people: [] };
      plan.people.forEach(function (p, pi) {
        var en = dayEnergy(day, p, s, dayNum);
        var items = [];
        var bMeal = seg.breakfast ? pickMeal(p, 'breakfast', di, day, meals) : null;
        var dMeal = seg.dinner ? pickMeal(p, 'dinner', di, day, meals) : null;
        if (bMeal) bMeal.items.forEach(function (it) { addItem(items, foods[it.id], it.qty, 'breakfast'); });
        if (dMeal) dMeal.items.forEach(function (it) { addItem(items, foods[it.id], it.qty, 'dinner'); });
        // daily extras: coffee, drinks
        (p.extras || []).forEach(function (x) {
          var f = foods[x.id]; var q = num(x.qty, 0); if (!f || !q) return;
          if (x.when === 'breakfast' && !seg.breakfast) return;
          if (x.when === 'dinner' && !seg.dinner) return;
          if (x.when === 'trail') { q = q * seg.trail; q = f.discrete ? Math.ceil(q - 1e-9) : ceilTo(q, 0.5); }
          addItem(items, f, q, 'drinks');
        });
        // fixed lunch, on days with at least half a day on the trail
        if (seg.trail >= 0.5) (p.lunch || []).forEach(function (it) { addItem(items, foods[it.id], num(it.qty, 0), 'lunch'); });
        // what the day should hold in total: breakfast/dinner if eaten on trail + trail share
        var fixed = itemTotals(items, foods, false).kcal;
        var mealK = 0;
        items.forEach(function (it) { if (it.slot === 'breakfast' || it.slot === 'dinner') mealK += foods[it.id].kcal * it.qty; });
        // full-day trail need: target minus what breakfast + dinner would give on a full day
        var fullB = bMeal ? mealKcal(bMeal, foods) : mealKcal(pickMeal(p, 'breakfast', di, day, meals), foods);
        var fullD = dMeal ? mealKcal(dMeal, foods) : mealKcal(pickMeal(p, 'dinner', di, day, meals), foods);
        var trailNeedFull = Math.max(s.minTrailKcal, en.target - fullB - fullD);
        var trailNeed = trailNeedFull * seg.trail;
        var trailHave = fixed - mealK; // lunch + all drinks count toward the day
        var snacks = fillSnacks(trailNeed - trailHave, p.snackMix, foods);
        items = items.concat(snacks);
        var tot = itemTotals(items, foods, s.repackPouches);
        var dayTarget = (seg.breakfast ? fullB : 0) + (seg.dinner ? fullD : 0) + trailNeed;
        var pr = { items: items, kcal: tot.kcal, oz: tot.oz, cuin: tot.cuin, target: dayTarget,
                   burn: en.burn, hungerPct: en.hungerPct, fullDayTarget: en.target };
        dres.people.push(pr);
        var pt = res.people[pi];
        pt.byDay.push(pr);
        pt.totals.kcal += tot.kcal; pt.totals.oz += tot.oz; pt.totals.cuin += tot.cuin; pt.totals.target += dayTarget;

        // fresh food that won't keep
        items.forEach(function (it) {
          var f = foods[it.id];
          if (f && f.keeps && dayNum > f.keeps) warnings.push((p.name || 'Someone') + ', day ' + dayNum + ': ' + f.name + ' is planned past the ' + f.keeps + ' days it keeps. Eat it earlier or swap it.');
        });
      });
      res.days.push(dres);
    }

    // buffer: extra food sized like an average full day, carried the whole trip
    plan.people.forEach(function (p, pi) {
      var items = [];
      if (s.buffer !== 'none' && n > 0) {
        var full = res.people[pi].byDay.map(function (d) { return d.fullDayTarget; });
        var avg = full.reduce(function (a, b) { return a + b; }, 0) / full.length;
        var bi = Math.min(1, n - 1); // use day 2's meals (the first full day) as the pattern
        var day = plan.days[bi];
        var bMeal = pickMeal(p, 'breakfast', bi, day, meals), dMeal = pickMeal(p, 'dinner', bi, day, meals);
        var trailNeed = Math.max(s.minTrailKcal, avg - mealKcal(bMeal, foods) - mealKcal(dMeal, foods));
        if (s.buffer === 'half') {
          trailNeed = trailNeed / 2;
        } else {
          (p.lunch || []).forEach(function (it) { addItem(items, foods[it.id], num(it.qty, 0), 'lunch'); });
        }
        var have = itemTotals(items, foods, false).kcal;
        items = items.concat(fillSnacks(trailNeed - have, p.snackMix, foods));
        if (s.buffer === 'full') {
          if (bMeal) bMeal.items.forEach(function (it) { addItem(items, foods[it.id], it.qty, 'breakfast'); });
          if (dMeal) dMeal.items.forEach(function (it) { addItem(items, foods[it.id], it.qty, 'dinner'); });
        }
      }
      var tot = itemTotals(items, foods, s.repackPouches);
      res.buffer.push({ items: items, kcal: tot.kcal, oz: tot.oz, cuin: tot.cuin });
      var pt = res.people[pi].totals;
      pt.withBuffer = { kcal: pt.kcal + tot.kcal, oz: pt.oz + tot.oz, cuin: pt.cuin + tot.cuin };
    });

    res.canister = canisterReport(plan, res);
    res.weights = weightReport(plan, res);
    res.shopping = shoppingList(plan, res, foods);
    if (res.canister.overflow) warnings.unshift(res.canister.overflowText);
    return res;
  }

  function mealKcal(meal, foods) {
    if (!meal) return 0;
    return meal.items.reduce(function (a, it) { var f = foods[it.id]; return a + (f ? f.kcal * it.qty : 0); }, 0);
  }

  // segments split by resupply days; peak canister load is the first night of each segment
  function segments(plan) {
    var n = plan.days.length, out = [], start = 0;
    for (var i = 1; i < n; i++) if (plan.days[i].resupply) { out.push([start, i - 1]); start = i; }
    out.push([start, n - 1]);
    return out;
  }

  function canisterReport(plan, res) {
    var s = plan.settings, eff = s.packingEfficiency / 100;
    var segs = segments(plan);
    var rep = { segments: [], people: [], overflow: false };
    plan.people.forEach(function (p, pi) {
      var c = canisterById(p.canister);
      rep.people.push({ name: res.people[pi].name, canister: c.name, cuin: c.cuin, usable: c.cuin * eff, canisterOz: c.oz });
    });
    segs.forEach(function (sg, si) {
      // night of the first day: that day's food is eaten; everything after it goes in canisters
      var firstOut = s.day1OutsideCanister ? sg[0] + 1 : sg[0];
      var need = plan.people.map(function (p, pi) {
        var v = 0;
        for (var d = firstOut; d <= sg[1]; d++) v += res.people[pi].byDay[d].cuin;
        v += res.buffer[pi].cuin; // the buffer rides along the whole trip
        v += s.scentedCuin;
        return v;
      });
      var usable = rep.people.map(function (x) { return x.usable; });
      var totalNeed = need.reduce(function (a, b) { return a + b; }, 0);
      var totalUsable = usable.reduce(function (a, b) { return a + b; }, 0);
      var personDays = 0;
      for (var dd = firstOut; dd <= sg[1]; dd++) personDays += plan.people.length;
      var seg = { ruleOfThumb: personDays * 100 + (plan.settings.buffer === 'none' ? 0 : plan.people.length * (plan.settings.buffer === 'half' ? 50 : 100)),
                  personDays: personDays, rawCapacity: rep.people.reduce(function (a, x) { return a + x.cuin; }, 0),
                  from: sg[0] + 1, to: sg[1] + 1, need: need, totalNeed: totalNeed, totalUsable: totalUsable,
                  fill: totalUsable ? totalNeed / totalUsable : Infinity, short: [] };
      if (s.sharedCanisters) {
        if (totalNeed > totalUsable) seg.short.push({ who: 'group', cuin: totalNeed - totalUsable });
      } else {
        need.forEach(function (v, i) { if (v > usable[i]) seg.short.push({ who: rep.people[i].name, cuin: v - usable[i] }); });
      }
      rep.segments.push(seg);
    });
    var worst = null;
    rep.segments.forEach(function (sg) { sg.short.forEach(function (x) { if (!worst || x.cuin > worst.cuin) worst = { seg: sg, who: x.who, cuin: x.cuin }; }); });
    if (worst) {
      rep.overflow = true;
      rep.overflowText = 'The food doesn\'t fit: ' + (worst.who === 'group' ? 'the group' : worst.who) + ' is about ' +
        Math.round(worst.cuin) + ' cu in over on the night of day ' + worst.seg.from + '. See "Canister fit" for what to change.';
    }
    var worstSeg = worst ? [worst.seg.from - 1, worst.seg.to - 1] : segs[0];
    rep.tips = densityTips(plan, res, worstSeg);
    return rep;
  }

  // ways to free canister space, with the cu in each would save (worst segment only)
  function densityTips(plan, res, seg) {
    var s = plan.settings, foods = foodIndex(plan), tips = [];
    var firstOut = s.day1OutsideCanister ? seg[0] + 1 : seg[0];
    var counts = {};
    res.people.forEach(function (pp, pi) {
      for (var d = firstOut; d <= seg[1]; d++) pp.byDay[d].items.forEach(function (it) { counts[it.id] = (counts[it.id] || 0) + it.qty; });
      res.buffer[pi].items.forEach(function (it) { counts[it.id] = (counts[it.id] || 0) + it.qty; });
    });
    if (!s.repackPouches) {
      var save = 0;
      Object.keys(counts).forEach(function (id) { var f = foods[id]; if (f && f.cuinRepack) save += (f.cuin - f.cuinRepack) * counts[id]; });
      if (save > 0) tips.push({ text: 'Repack the freeze-dried pouches into zip bags (turn on "Repack pouches")', cuin: save });
    }
    if (s.buffer === 'full' || s.buffer === 'snacks') {
      var bufC = res.buffer.reduce(function (a, b) { return a + b.cuin; }, 0);
      tips.push({ text: 'Cut the extra food to half a day of snacks', cuin: s.buffer === 'full' ? bufC * 0.75 : bufC / 2 });
    }
    // bulky foods: cu in per 100 kcal, foods that carry real calories
    var list = [];
    Object.keys(counts).forEach(function (id) {
      var f = foods[id]; if (!f || f.kcal < 50 || f.cat === 'drink') return;
      var cu = (s.repackPouches && f.cuinRepack) ? f.cuinRepack : f.cuin;
      list.push({ f: f, per100: 100 * cu / f.kcal, total: cu * counts[id] });
    });
    list.sort(function (a, b) { return b.per100 - a.per100; });
    var dense = 100 * 1.8 / 165; // peanut butter, nuts, oil, chocolate: about 1 to 2 cu in per 100 kcal
    list.slice(0, 3).forEach(function (x) {
      if (x.per100 < 3) return;
      var saved = x.total * (1 - dense / x.per100);
      tips.push({ text: 'Swap some ' + x.f.name.toLowerCase() + ' (' + round1(x.per100) + ' cu in per 100 calories) for nuts, nut butter, chocolate or olive oil (1 to 2 cu in per 100 calories). Swapping all of it saves', cuin: saved });
    });
    tips.push({ text: 'Bring a bigger canister, or one more, or move food to someone with room', cuin: 0 });
    return tips;
  }

  function weightReport(plan, res) {
    var s = plan.settings;
    return plan.people.map(function (p, pi) {
      var pp = res.people[pi], buf = res.buffer[pi];
      var mornings = [];
      // food in the pack on each morning (before eating), counting from a resupply
      var segs = segments(plan);
      segs.forEach(function (sg) {
        for (var d = sg[0]; d <= sg[1]; d++) {
          var oz = buf.oz;
          for (var k = d; k <= sg[1]; k++) oz += pp.byDay[k].oz;
          mornings[d] = oz;
        }
      });
      return { name: pp.name, startOz: mornings[0] || 0, mornings: mornings,
               perDayOz: pp.totals.oz / Math.max(1, plan.days.length),
               canisterOz: canisterById(p.canister).oz };
    });
  }

  function shoppingList(plan, res, foods) {
    var tot = {};
    function add(items) { items.forEach(function (it) { tot[it.id] = (tot[it.id] || 0) + it.qty; }); }
    res.people.forEach(function (pp, pi) { pp.byDay.forEach(function (d) { add(d.items); }); add(res.buffer[pi].items); });
    var rows = Object.keys(tot).map(function (id) {
      var f = foods[id], q = tot[id];
      var r = { id: id, name: f.name, cat: f.cat, unit: f.unit, qty: round1(q), oz: round1(q * f.oz), kcal: Math.round(q * f.kcal) };
      if (f.pack) r.packages = Math.ceil(q / f.pack - 1e-9), r.pack = f.pack;
      if (f.unit === 'oz') r.lb = round1(q / 16);
      return r;
    });
    var order = { breakfast: 0, dinner: 1, lunch: 2, snack: 3, drink: 4 };
    rows.sort(function (a, b) { return (order[a.cat] - order[b.cat]) || a.name.localeCompare(b.name); });
    return rows;
  }

  // ------------------------------------------------------------------ plan shape

  function defaultPerson(name) {
    return {
      name: name, weightLb: 170, packLb: 35, appetite: 1, canister: 'bv500',
      breakfastRotation: ['m-oatmeal', 'm-fd-breakfast'],
      dinnerRotation: ['m-fd-dinner'],
      lunch: [{ id: 'tortilla', qty: 2 }, { id: 'peanut-butter', qty: 1.5 }, { id: 'salami', qty: 1 }],
      snackMix: [{ id: 'trail-mix', share: 30 }, { id: 'energy-bar', share: 20 }, { id: 'jerky', share: 10 },
                 { id: 'cheese', share: 10 }, { id: 'candy-bar', share: 15 }, { id: 'dried-mango', share: 15 }],
      extras: [{ id: 'instant-coffee', qty: 2, when: 'breakfast' }, { id: 'creamer', qty: 2, when: 'breakfast' },
               { id: 'electrolyte', qty: 1, when: 'trail' }, { id: 'cocoa', qty: 1, when: 'dinner' }]
    };
  }

  function defaultPlan() {
    return {
      version: 1, name: 'New trip', startDate: '', firstDayStart: 'morning', lastDayEnd: 'midday',
      days: [1, 2, 3, 4, 5].map(function () { return { miles: 8, gainFt: 1500, lossFt: 1500, highFt: 9500, offTrailPct: 0, type: 'normal', resupply: false }; }),
      people: [defaultPerson('Hiker 1')],
      settings: clone(DEFAULT_SETTINGS), customFoods: [], customMeals: []
    };
  }

  function normalize(p) {
    var plan = clone(p || defaultPlan());
    plan.settings = Object.assign(clone(DEFAULT_SETTINGS), plan.settings || {});
    ['restKcalPerLb', 'walkKcalPerLbMile', 'offTrailExtra', 'climbKcalPerLbFt', 'descentKcalPerLbFt', 'altitudeFt', 'altitudePct',
     'hardDayPct', 'restDayKcal', 'carryPct', 'hungerStartDay', 'hungerPctPerDay', 'hungerMaxPct', 'minTrailKcal',
     'packingEfficiency', 'scentedCuin'].forEach(function (k) { plan.settings[k] = num(plan.settings[k], DEFAULT_SETTINGS[k]); });
    plan.days = (plan.days || []).map(function (d) { return Object.assign({ type: 'normal', resupply: false }, d); });
    plan.people = plan.people || [];
    plan.customFoods = plan.customFoods || [];
    plan.customMeals = plan.customMeals || [];
    return plan;
  }

  // Read a Sierra route planner trip.json (trips/<name>/trip.json). Only reads; never writes it.
  function importRouteTrip(trip) {
    if (!trip || !Array.isArray(trip.days) || !trip.days.length) throw new Error('This file has no day plan in it. Pick the trip.json from a route planner trip folder.');
    var days = trip.days.map(function (d) {
      return { miles: round1(num(d.miles, 0)), gainFt: Math.round(num(d.gain_ft, 0)), lossFt: Math.round(num(d.loss_ft, 0)),
               highFt: Math.round(num(d.high_ft, 0)), offTrailPct: Math.round(num(d.off_trail_pct, 0)),
               type: 'normal', resupply: false,
               note: d.camp && d.camp.label ? 'Camp: ' + d.camp.label : '' };
    });
    return { name: trip.title || 'Imported trip', days: days };
  }

  var api = { CANISTERS: CANISTERS, FOODS: FOODS, MEALS: MEALS, DEFAULT_SETTINGS: DEFAULT_SETTINGS,
              compute: compute, defaultPlan: defaultPlan, defaultPerson: defaultPerson, normalize: normalize,
              importRouteTrip: importRouteTrip, foodIndex: foodIndex, mealIndex: mealIndex, mealKcal: mealKcal,
              canisterById: canisterById, dayEnergy: dayEnergy, daySegment: daySegment, segments: segments };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.FoodPlanner = api;
})(this);
