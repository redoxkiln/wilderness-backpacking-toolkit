# Smoke check report

Run 2026-12-12 04:58 UTC against http://127.0.0.1:43619. 9 page x size runs, 258 control actions. **1 High failures.**

## Top problems

1. **High** · gear-planner (phone): a control is hidden under something else. Example: could not press button "Add group item": <select>…</select> intercepts pointer events  (first seen: Trip)
2. **Medium** · food-planner (sideways, phone): some text is too small to read comfortably. Example: 13px: "New trip"  (first seen: load)
3. **Medium** · gear-planner (phone, sideways, desktop): some text is too small to read comfortably. Example: 13.6px: "Name"  (first seen: load)
4. **Medium** · gear-planner (sideways, phone): buttons or boxes are smaller than a fingertip (44 px). Example: button "Trip" 51x33  (first seen: load)
5. **Medium** · food-planner (sideways, phone): buttons or boxes are smaller than a fingertip (44 px). Example: button "New trip" 74x31  (first seen: load)
6. **Medium** · food-planner (phone, desktop, sideways): the page scrolls sideways. Example: page is 576 px wide on a 390 px screen (widest: table "Person Breakfast Lunch and snacks Dinner"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
7. **Medium** · food-planner (phone, desktop): accessibility problems (labels, contrast). Example: color-contrast (6)  (first seen: Plan)
8. **Medium** · start-page (phone, sideways): buttons or boxes are smaller than a fingertip (44 px). Example: a "← All my free tools" 142x20  (first seen: load)
9. **Medium** · gear-planner (phone, desktop): accessibility problems (labels, contrast). Example: color-contrast (41), label-title-only (104), select-name (17)  (first seen: Trip)
10. **Medium** · gear-planner (phone): the page scrolls sideways. Example: page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: b"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)

## Pass/fail sheet

| Page | Size | Script errors | Missing files | Bad readouts | Panels close | Hidden controls | Scroll traps | Main picture | Sideways scroll | Tap size | Text size | Overlap/clipped | Accessibility | Saved data | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| start-page | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 3 | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 3 | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 4 | ❌ 109 | ❌ 579 | ✅ | ❌ 4 | ✅ | ✅ |
| food-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ❌ 111 | ❌ 581 | ✅ | ✅ | ✅ | ✅ |
| food-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 2 | ✅ | ✅ | ✅ | ❌ 4 | ✅ | ✅ |
| gear-planner | phone | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ✅ | ✅ | ❌ 2 | ❌ 234 | ❌ 424 | ✅ | ❌ 3 | ✅ | ✅ |
| gear-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 244 | ❌ 423 | ✅ | ✅ | ✅ | ✅ |
| gear-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 54 | ✅ | ❌ 3 | ✅ | ✅ |

High: script errors, missing files, bad readouts, panels, hidden controls, scroll traps, main picture. Medium: the rest except speed (Low). Numbers are how many distinct findings.

## Details

### start-page · phone

Tabs visited: (single page). Load 56 ms. Screenshots: `screens/start-page-first-visit-phone.png`, `screens/start-page-single-page-phone.png`, `screens/start-page-single-page-full-phone.png`.

- **Medium Tap size** (3)
  - a "← All my free tools" 142x20  (first seen: load)
  - summary "More about it" 308x42  (first seen: load)
  - summary "How to use this" 308x42  (first seen: load)

### start-page · sideways

Tabs visited: (single page). Load 49 ms. Screenshots: `screens/start-page-first-visit-sideways.png`, `screens/start-page-single-page-sideways.png`, `screens/start-page-single-page-full-sideways.png`.

- **Medium Tap size** (3)
  - a "← All my free tools" 142x20  (first seen: load)
  - summary "More about it" 762x42  (first seen: load)
  - summary "How to use this" 762x42  (first seen: load)

### start-page · desktop

Tabs visited: (single page). Load 45 ms. Screenshots: `screens/start-page-first-visit-desktop.png`, `screens/start-page-single-page-desktop.png`, `screens/start-page-single-page-full-desktop.png`.


### food-planner · phone

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 62 ms, sample 61 ms. Screenshots: `screens/food-planner-first-visit-phone.png`, `screens/food-planner-plan-phone.png`, `screens/food-planner-plan-full-phone.png` and 8 more.

- **Medium Sideways scroll** (4)
  - page is 576 px wide on a 390 px screen (widest: table "Person Breakfast Lunch and snacks Dinner"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
  - page is 1641 px wide on a 390 px screen (widest: table "Day Miles Climb ft Descent ft High point"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip and days)
  - page is 658 px wide on a 390 px screen (widest: select "Freeze-dried breakfast pouch (480 cal) O"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: People)
  - page is 664 px wide on a 390 px screen (widest: table "Food Kind Unit oz Calories cu in Cal per"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Foods and meals)
- **Medium Tap size** (109)
  - button "New trip" 74x31  (first seen: load)
  - label "Open saved plan" 125x31  (first seen: load)
  - button "Save plan file" 104x31  (first seen: load)
  - button "Load sample" 100x31  (first seen: load)
  - button "Print" 50x31  (first seen: load)
  - button "Plan" 59x35  (first seen: load)
  - button "Trip and days" 120x35  (first seen: load)
  - button "People" 76x35  (first seen: load)
  - ...and 101 more (see report.json)
- **Medium Text size** (579)
  - 13px: "New trip"  (first seen: load)
  - 13px: "Open saved plan"  (first seen: load)
  - 13px: "Save plan file"  (first seen: load)
  - 13px: "Load sample"  (first seen: load)
  - 13px: "Print"  (first seen: load)
  - 14px: "Plan"  (first seen: load)
  - 14px: "Trip and days"  (first seen: load)
  - 14px: "People"  (first seen: load)
  - ...and 571 more (see report.json)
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

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 71 ms, sample 82 ms. Screenshots: `screens/food-planner-first-visit-sideways.png`, `screens/food-planner-plan-sideways.png`, `screens/food-planner-plan-full-sideways.png` and 8 more.

- **Medium Tap size** (111)
  - button "New trip" 74x31  (first seen: load)
  - label "Open saved plan" 125x31  (first seen: load)
  - button "Save plan file" 104x31  (first seen: load)
  - button "Load sample" 100x31  (first seen: load)
  - button "Print" 50x31  (first seen: load)
  - button "Plan" 59x35  (first seen: load)
  - button "Trip and days" 120x35  (first seen: load)
  - button "People" 76x35  (first seen: load)
  - ...and 103 more (see report.json)
- **Medium Text size** (581)
  - 13px: "New trip"  (first seen: load)
  - 13px: "Open saved plan"  (first seen: load)
  - 13px: "Save plan file"  (first seen: load)
  - 13px: "Load sample"  (first seen: load)
  - 13px: "Print"  (first seen: load)
  - 14px: "Plan"  (first seen: load)
  - 14px: "Trip and days"  (first seen: load)
  - 14px: "People"  (first seen: load)
  - ...and 573 more (see report.json)
- **Medium Sideways scroll** (1)
  - page is 1641 px wide on a 844 px screen (widest: table "Day Miles Climb ft Descent ft High point"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip and days)
- Note: could not press button "Add a day" on the Trip and days tab while the page was too wide (<section>…</section> intercepts pointer events)
- Note: could not press button "✕" on the Trip and days tab while the page was too wide (<section>…</section> intercepts pointer events)
- Note: saves in this browser: backpacking-food-planner.v1
- Pop-up messages seen: 4 (first: [load sample] confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it.)

### food-planner · desktop

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 95 ms, sample 87 ms. Screenshots: `screens/food-planner-first-visit-desktop.png`, `screens/food-planner-plan-desktop.png`, `screens/food-planner-plan-full-desktop.png` and 8 more.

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

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 101 ms. Screenshots: `screens/gear-planner-first-visit-phone.png`, `screens/gear-planner-trip-phone.png`, `screens/gear-planner-trip-full-phone.png` and 12 more.

- **Medium Sideways scroll** (2)
  - page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: b"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)
  - page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: p"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: Trip › button "×")
- **Medium Tap size** (234)
  - button "Trip" 51x33  (first seen: load)
  - button "Gear library" 106x33  (first seen: load)
  - button "People" 72x33  (first seen: load)
  - button "Checklist" 88x33  (first seen: load)
  - button "After the trip" 112x33  (first seen: load)
  - button "Data and settings" 146x33  (first seen: load)
  - button "Help" 56x33  (first seen: load)
  - select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
  - ...and 226 more (see report.json)
- **Medium Text size** (424)
  - 13.6px: "Name"  (first seen: load)
  - 13.6px: "Days on trail"  (first seen: load)
  - 13.6px: "Days of food"  (first seen: load)
  - 13.6px: "Fuel per person per day (g)"  (first seen: load)
  - 14.1px: "Hiker 1"  (first seen: load)
  - 14.1px: "Hiker 2"  (first seen: load)
  - 14.1px: "Hiker 3"  (first seen: load)
  - 14.1px: "Bear canister required"  (first seen: load)
  - ...and 416 more (see report.json)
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

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 99 ms. Screenshots: `screens/gear-planner-first-visit-sideways.png`, `screens/gear-planner-trip-sideways.png`, `screens/gear-planner-trip-full-sideways.png` and 12 more.

- **Medium Tap size** (244)
  - button "Trip" 51x33  (first seen: load)
  - button "Gear library" 106x33  (first seen: load)
  - button "People" 72x33  (first seen: load)
  - button "Checklist" 88x33  (first seen: load)
  - button "After the trip" 112x33  (first seen: load)
  - button "Data and settings" 146x33  (first seen: load)
  - button "Help" 56x33  (first seen: load)
  - select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
  - ...and 236 more (see report.json)
- **Medium Text size** (423)
  - 13.6px: "Name"  (first seen: load)
  - 13.6px: "Days on trail"  (first seen: load)
  - 13.6px: "Days of food"  (first seen: load)
  - 13.6px: "Fuel per person per day (g)"  (first seen: load)
  - 14.1px: "Hiker 1"  (first seen: load)
  - 14.1px: "Hiker 2"  (first seen: load)
  - 14.1px: "Hiker 3"  (first seen: load)
  - 14.1px: "Bear canister required"  (first seen: load)
  - ...and 415 more (see report.json)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 8 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

### gear-planner · desktop

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 98 ms. Screenshots: `screens/gear-planner-first-visit-desktop.png`, `screens/gear-planner-trip-desktop.png`, `screens/gear-planner-trip-full-desktop.png` and 12 more.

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
