# Smoke check report

Run 2026-12-12 20:01 UTC against http://127.0.0.1:35287. Profile: desktop-first (desktop is primary; phones must be usable). 9 page x size runs, 258 control actions. **1 High failures.**

## Top problems

1. **High** · gear-planner (phone): a control is hidden under something else. Example: could not press button "Add group item": <select>…</select> intercepts pointer events  (first seen: Trip)
2. **Medium** · gear-planner (desktop): some text is too small to read comfortably. Example: 11.5px: "D1"  (first seen: load)
3. **Medium** · food-planner (desktop): accessibility problems (labels, contrast). Example: color-contrast (6)  (first seen: Plan)
4. **Medium** · gear-planner (desktop): accessibility problems (labels, contrast). Example: color-contrast (41), label-title-only (104), select-name (17)  (first seen: Trip)
5. **Medium** · food-planner (desktop): the page scrolls sideways. Example: page is 1641 px wide on a 1280 px screen (widest: table "Day Miles Climb ft Descent ft High point")  (first seen: Trip and days)
6. **Low** · gear-planner (sideways, phone): buttons or boxes are smaller than a fingertip (32 px). Example: select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
7. **Low** · food-planner (sideways, phone): buttons or boxes are smaller than a fingertip (32 px). Example: button "New trip" 74x31  (first seen: load)
8. **Low** · gear-planner (sideways, phone): some text is too small to read comfortably. Example: 11.5px: "D1"  (first seen: load)
9. **Low** · food-planner (phone, sideways): the page scrolls sideways. Example: page is 576 px wide on a 390 px screen (widest: table "Person Breakfast Lunch and snacks Dinner"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
10. **Low** · food-planner (phone): accessibility problems (labels, contrast). Example: color-contrast (6)  (first seen: Plan)
11. **Low** · gear-planner (phone): accessibility problems (labels, contrast). Example: color-contrast (41), label-title-only (104), select-name (17)  (first seen: Trip)
12. **Low** · gear-planner (phone): the page scrolls sideways. Example: page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: b"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
13. **Low** · start-page (phone, sideways): buttons or boxes are smaller than a fingertip (32 px). Example: a "← All my free tools" 142x20  (first seen: load)

## Pass/fail sheet

| Page | Size | Script errors | Missing files | Bad readouts | Panels close | Hidden controls | Scroll traps | Main picture | Sideways scroll | Tap size | Text size | Overlap/clipped | Accessibility | Saved data | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| start-page | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 4 | ❌ 96 | ✅ | ✅ | ❌ 4 | ✅ | ✅ |
| food-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ❌ 98 | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 2 | ✅ | ✅ | ✅ | ❌ 4 | ✅ | ✅ |
| gear-planner | phone | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ✅ | ✅ | ❌ 2 | ❌ 196 | ❌ 51 | ✅ | ❌ 3 | ✅ | ✅ |
| gear-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 207 | ❌ 52 | ✅ | ✅ | ✅ | ✅ |
| gear-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 54 | ✅ | ❌ 3 | ✅ | ✅ |

High: script errors, missing files, bad readouts, panels, hidden controls, scroll traps, main picture (any size). Medium: the rest on desktop; on phones these count as Low. Speed is Low. Numbers are how many distinct findings.

## Details

### start-page · phone

Tabs visited: (single page). Load 95 ms. Screenshots: `screens/start-page-first-visit-phone.png`, `screens/start-page-single-page-phone.png`, `screens/start-page-single-page-full-phone.png`.

- **Medium Tap size** (1)
  - a "← All my free tools" 142x20  (first seen: load)

### start-page · sideways

Tabs visited: (single page). Load 77 ms. Screenshots: `screens/start-page-first-visit-sideways.png`, `screens/start-page-single-page-sideways.png`, `screens/start-page-single-page-full-sideways.png`.

- **Medium Tap size** (1)
  - a "← All my free tools" 142x20  (first seen: load)

### start-page · desktop

Tabs visited: (single page). Load 80 ms. Screenshots: `screens/start-page-first-visit-desktop.png`, `screens/start-page-single-page-desktop.png`, `screens/start-page-single-page-full-desktop.png`.


### food-planner · phone

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 145 ms, sample 93 ms. Screenshots: `screens/food-planner-first-visit-phone.png`, `screens/food-planner-plan-phone.png`, `screens/food-planner-plan-full-phone.png` and 8 more.

- **Medium Sideways scroll** (4)
  - page is 576 px wide on a 390 px screen (widest: table "Person Breakfast Lunch and snacks Dinner"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
  - page is 1641 px wide on a 390 px screen (widest: table "Day Miles Climb ft Descent ft High point"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip and days)
  - page is 658 px wide on a 390 px screen (widest: select "Freeze-dried breakfast pouch (480 cal) O"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: People)
  - page is 664 px wide on a 390 px screen (widest: table "Food Kind Unit oz Calories cu in Cal per"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Foods and meals)
- **Medium Tap size** (96)
  - button "New trip" 74x31  (first seen: load)
  - label "Open saved plan" 125x31  (first seen: load)
  - button "Save plan file" 104x31  (first seen: load)
  - button "Load sample" 100x31  (first seen: load)
  - button "Print" 50x31  (first seen: load)
  - input "Emigrant Wilderness sample, 5 days, 3 pe" 320x30  (first seen: Trip and days)
  - select "in the morning (breakfast at home) aroun" 263x29  (first seen: Trip and days)
  - select "in the morning around lunch in the after" 139x29  (first seen: Trip and days)
  - ...and 88 more (see report.json)
- **Medium Accessibility** (4)
  - color-contrast (6)  (first seen: Plan)
  - color-contrast (5), label (34), select-name (15)  (first seen: Trip and days)
  - color-contrast (5), label (38), select-name (26)  (first seen: People)
  - color-contrast (5)  (first seen: Foods and meals)
- Note: could not press button "Add a day" on the Trip and days tab while the page was too wide (<label>…</label> from <section>…</section> subtree intercepts pointer events)
- Note: could not press button "✕" on the Trip and days tab while the page was too wide (<html lang="en">…</html> intercepts pointer events)
- Note: could not press button "Add a person" on the People tab while the page was too wide (<td>Candy bar, 1.86 oz (Snickers-type)</td> from <section class="person">…</section> subtree intercepts pointer events)
- Note: could not press button "Add meal" on the Foods and meals tab while the page was too wide (<li>…</li> from <ul>…</ul> subtree intercepts pointer events)
- Note: saves in this browser: backpacking-food-planner.v1
- Pop-up messages seen: 3 (first: [load sample] confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it.)

### food-planner · sideways

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 82 ms, sample 83 ms. Screenshots: `screens/food-planner-first-visit-sideways.png`, `screens/food-planner-plan-sideways.png`, `screens/food-planner-plan-full-sideways.png` and 8 more.

- **Medium Tap size** (98)
  - button "New trip" 74x31  (first seen: load)
  - label "Open saved plan" 125x31  (first seen: load)
  - button "Save plan file" 104x31  (first seen: load)
  - button "Load sample" 100x31  (first seen: load)
  - button "Print" 50x31  (first seen: load)
  - input "Emigrant Wilderness sample, 5 days, 3 pe" 320x30  (first seen: Trip and days)
  - select "in the morning (breakfast at home) aroun" 263x29  (first seen: Trip and days)
  - select "in the morning around lunch in the after" 139x29  (first seen: Trip and days)
  - ...and 90 more (see report.json)
- **Medium Sideways scroll** (1)
  - page is 1641 px wide on a 844 px screen (widest: table "Day Miles Climb ft Descent ft High point"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip and days)
- Note: could not press button "Add a day" on the Trip and days tab while the page was too wide (<section>…</section> intercepts pointer events)
- Note: could not press button "✕" on the Trip and days tab while the page was too wide (<section>…</section> intercepts pointer events)
- Note: saves in this browser: backpacking-food-planner.v1
- Pop-up messages seen: 4 (first: [load sample] confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it.)

### food-planner · desktop

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 91 ms, sample 74 ms. Screenshots: `screens/food-planner-first-visit-desktop.png`, `screens/food-planner-plan-desktop.png`, `screens/food-planner-plan-full-desktop.png` and 8 more.

- **Medium Accessibility** (4)
  - color-contrast (6)  (first seen: Plan)
  - color-contrast (5), label (34), select-name (15)  (first seen: Trip and days)
  - color-contrast (5), label (38), select-name (26)  (first seen: People)
  - color-contrast (5)  (first seen: Foods and meals)
- **Medium Sideways scroll** (2)
  - page is 1641 px wide on a 1280 px screen (widest: table "Day Miles Climb ft Descent ft High point")  (first seen: Trip and days)
  - page is 1641 px wide on a 1280 px screen  (first seen: Trip and days › button "✕")
- Note: saves in this browser: backpacking-food-planner.v1
- Pop-up messages seen: 4 (first: [load sample] confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it.)

### gear-planner · phone

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 119 ms. Screenshots: `screens/gear-planner-first-visit-phone.png`, `screens/gear-planner-trip-phone.png`, `screens/gear-planner-trip-full-phone.png` and 12 more.

- **Medium Sideways scroll** (2)
  - page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: b"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
  - page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: p"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip › button "×")
- **Medium Tap size** (196)
  - select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
  - input "Emigrant XC sample: 5 days, 3 people" 321x31  (first seen: load)
  - input "5" 321x31  (first seen: load)
  - input "20" 321x31  (first seen: load)
  - input "on" 87x29  (first seen: load)
  - input "on" 90x29  (first seen: load)
  - input "on" 190x29  (first seen: load)
  - select "the same % of body weight the same weigh" 323x32  (first seen: load)
  - ...and 188 more (see report.json)
- **Medium Text size** (51)
  - 11.5px: "D1"  (first seen: load)
  - 11.5px: "28.6"  (first seen: load)
  - 11.5px: "D2"  (first seen: load)
  - 11.5px: "26.8"  (first seen: load)
  - 11.5px: "D3"  (first seen: load)
  - 11.5px: "25"  (first seen: load)
  - 11.5px: "D4"  (first seen: load)
  - 11.5px: "23.2"  (first seen: load)
  - ...and 43 more (see report.json)
- **Medium Accessibility** (3)
  - color-contrast (41), label-title-only (104), select-name (17)  (first seen: Trip)
  - label (456), select-name (229)  (first seen: Gear library)
  - link-name (1)  (first seen: Help)
- **High Hidden controls** (1)
  - could not press button "Add group item": <select>…</select> intercepts pointer events  (first seen: Trip)
- Note: could not press button "Add group item" on the Trip tab while the page was too wide (<select>…</select> intercepts pointer events)
- Note: could not press button "Clear list" on the Trip tab while the page was too wide (<select>…</select> intercepts pointer events)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 7 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

### gear-planner · sideways

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 114 ms. Screenshots: `screens/gear-planner-first-visit-sideways.png`, `screens/gear-planner-trip-sideways.png`, `screens/gear-planner-trip-full-sideways.png` and 12 more.

- **Medium Tap size** (207)
  - select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
  - input "Emigrant XC sample: 5 days, 3 people" 248x31  (first seen: load)
  - input "5" 248x31  (first seen: load)
  - input "20" 248x31  (first seen: load)
  - input "on" 87x29  (first seen: load)
  - input "on" 90x29  (first seen: load)
  - input "on" 190x29  (first seen: load)
  - select "the same % of body weight the same weigh" 323x32  (first seen: load)
  - ...and 199 more (see report.json)
- **Medium Text size** (52)
  - 11.5px: "D1"  (first seen: load)
  - 11.5px: "28.6"  (first seen: load)
  - 11.5px: "D2"  (first seen: load)
  - 11.5px: "26.8"  (first seen: load)
  - 11.5px: "D3"  (first seen: load)
  - 11.5px: "25"  (first seen: load)
  - 11.5px: "D4"  (first seen: load)
  - 11.5px: "23.2"  (first seen: load)
  - ...and 44 more (see report.json)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 8 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

### gear-planner · desktop

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 126 ms. Screenshots: `screens/gear-planner-first-visit-desktop.png`, `screens/gear-planner-trip-desktop.png`, `screens/gear-planner-trip-full-desktop.png` and 12 more.

- **Medium Text size** (54)
  - 11.5px: "D1"  (first seen: load)
  - 11.5px: "28.6"  (first seen: load)
  - 11.5px: "D2"  (first seen: load)
  - 11.5px: "26.8"  (first seen: load)
  - 11.5px: "D3"  (first seen: load)
  - 11.5px: "25"  (first seen: load)
  - 11.5px: "D4"  (first seen: load)
  - 11.5px: "23.2"  (first seen: load)
  - ...and 46 more (see report.json)
- **Medium Accessibility** (3)
  - color-contrast (41), label-title-only (104), select-name (17)  (first seen: Trip)
  - label (456), select-name (229)  (first seen: Gear library)
  - link-name (2)  (first seen: Help)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 8 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

## Not checked automatically

- Results below the fold and "does it look good" are judged from the screenshots (see `visual-review.md`).
- Browser zoom 125% and tablet sizes.
- 4x CPU throttle.
- The route planner's `map.html` is built on the owner's PC from the map area, so it is not on the site and is not covered here.
