# Backpacking food planner

Plans a group's backpacking food day by day: lunches and snacks sized to each day's miles and
climb, breakfasts and dinners (freeze-dried, dehydrated or fresh), coffee and other drinks, and
a check that everything fits in your bear canisters. It's built so the group doesn't run short
at the end of a trip. Water isn't planned; you filter it on the trail.

It's one file, `food-planner.html`. Double-click it and it opens in your browser (Chrome, Edge,
Safari or Firefox). No installs, no accounts, no internet needed. It also works on a phone if
you copy the file there.

## Using it

1. **Trip and days.** Name the trip, set when day 1 starts and the last day ends, and enter
   each day's miles, climb, descent, high point and off-trail share. Or click "Read days from a
   route planner trip" and pick a `trip.json` from the Sierra route planner (see below). Mark a
   resupply or horse pack-in on the morning it arrives. Pick a breakfast or dinner for everyone
   on a given day (for example fresh burritos the first night).
2. **People.** For each person: body weight, average pack weight, appetite, canister, a
   breakfast and dinner rotation, a fixed lunch, a snack mix, and coffee and drinks.
3. **Foods and meals.** Built-in foods cover common backpacking food. Add your own from the
   label (calories and weight for one pouch, bar or ounce), and build your own meals.
4. **Plan.** Shows calories and food weight per person, canister fit with ways to make it fit,
   the daily menu, a checklist for each day's food bag, the group shopping list and food weight
   each morning. "Print" prints it.

## Your data

Your work saves itself in the browser as you go, and the line under the title says when. The
**Trip** list at the top keeps every trip you make in this browser; "New trip", "Open file" and
"Add the sample trip" add a trip and never replace one. "Copy this trip" and "Delete this trip"
are on the Trip and days tab.

**Save to file** (or Ctrl+S) keeps the trip as a `.foodplan.json` file. In Chrome or Edge on a
computer it asks once where to put the file, then keeps that same file up to date after every
change, and remembers it next time (if the browser wants your OK first, press **Keep saving to
...** in the line under the title). In Firefox, Safari and on phones it downloads a fresh copy
each time instead. **Open file** brings a saved trip back, here or on another computer.

The browser keeps a separate set of trips for each copy of the page: the online one, and each
downloaded copy in its own place. Use Save to file and Open file to move trips between them.

## How it keeps you from running short

- **Calories per day** come from the day itself: resting, walking (body plus pack, by miles,
  more off trail), climbing and descending, plus 10% on days above 8,000 ft. Typical days land
  at 16 to 25 calories per pound of body weight, the range backpacking guides give.
- **Hiker hunger:** from day 3, each day gets 4% more, up to 20%.
- **Lunch and snacks fill the gap** between each day's target and its breakfast, dinner and
  drinks, in your snack-mix proportions. Every day rounds up to whole bars and half ounces,
  never down.
- **Extra food:** half a day of snacks, a day of lunch and snacks, or a full day, carried all
  trip.
- **Calorie values err low**, so the plan errs toward more food. Check your own labels.

All of these are adjustable under Settings.

## Bear canister fit

The fullest point is usually the first night: day 1's food rides in your pack, everything after
it goes in canisters, along with the extra food and about 25 cu in each of toiletries,
sunscreen and trash. The planner compares that with the canisters' published capacities at 90%
packing efficiency, for the group or for each person. When it doesn't fit it lists what would
free the most space: repacking freeze-dried pouches into zip bags, less extra food, swapping
bulky foods for dense ones, or another canister. It also shows the common 100 cu in per person
per day rule of thumb as a cross-check.

Food volumes are estimates. Pack one day's bag at home, put it in your canister, and adjust
"Packing efficiency" if the real fit differs.

Canister capacities (cu in): BearVault BV425 305, BV450 440, BVOne 505, BV475 565, BV500 700;
Bearikade Scout 500, Weekender 650, Blazer 750, Expedition 900; Garcia 614; Counter Assault
Bear Keg 716; UDAP No-Fed-Bear 455; Lighter1 Lil Sami 300, Big Daddy 650; Bare Boxer Contender
275, Champ 652. Sources: SectionHiker, "How Many Days of Food Can You Pack in a Bear Canister
or Ursack?", and Exploring Wild, "Backpacking Bear Canisters: Price vs Weight vs Capacity".

## With the Sierra route planner

The route planner writes `trips/<name>/trip.json`. "Read days from a route planner trip"
reads its days (miles, gain, loss, high point, off-trail share, camp names) and changes nothing
in the route planner. The two stay separate projects.

## Files

- `food-planner.html`: the app (built from `src/`).
- `src/engine.js`: the food and calorie math. `src/ui.js`: the screens.
  `src/template.html`: the page and styles.
- `build.py`: rebuilds `food-planner.html` from `src/` (`python build.py src food-planner.html`).
- `examples/`: the sample trip as a route-planner-style `trip.json`, and the sample as a saved
  plan file.
- `tests/`: checks for developers. `sample_trip_check.js` and `full_report.js` need Node.js;
  `ui_check.js` also needs the jsdom package. The app itself needs none of these.

Food numbers: USDA FoodData Central values and typical labels, rounded down. The freeze-dried
dinner example is Backpacker's Pantry Pad Thai, 2 servings: 6.2 oz and 370 calories a serving
on REI's listing.
