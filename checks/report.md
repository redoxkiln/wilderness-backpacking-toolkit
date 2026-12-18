# Smoke check report

Run 2026-12-18 01:06 UTC against http://127.0.0.1:39605. Profile: desktop-first (desktop is primary; phones must be usable). 9 page x size runs, 216 control actions. **1 High failures.**

Since last run: 0 new, 10 fixed. Fixed: start-page|phone|tap, start-page|sideways|tap, food-planner|phone|hscroll, food-planner|phone|tap, food-planner|phone|a11y, food-planner|sideways|tap, food-planner|sideways|hscroll, food-planner|sideways|covered, food-planner|desktop|a11y, food-planner|desktop|hscroll.

## Top problems

1. **High** · gear-planner (phone): a control is hidden under something else. Example: could not press button "Add group item": <select>…</select> intercepts pointer events  (first seen: Trip)
2. **Medium** · gear-planner (desktop): some text is too small to read comfortably. Example: 11.5px: "D1"  (first seen: load)
3. **Medium** · gear-planner (desktop): accessibility problems (labels, contrast). Example: color-contrast (43), label-title-only (104), select-name (17)  (first seen: Trip)
4. **Low** · gear-planner (sideways, phone): buttons or boxes are smaller than a fingertip (32 px). Example: select "Emigrant XC sample: 5 days, 3 people" 305x32  (first seen: load)
5. **Low** · gear-planner (sideways, phone): some text is too small to read comfortably. Example: 11.5px: "D1"  (first seen: load)
6. **Low** · gear-planner (phone): accessibility problems (labels, contrast). Example: color-contrast (43), label-title-only (104), select-name (17)  (first seen: Trip)
7. **Low** · gear-planner (phone): the page scrolls sideways. Example: page is 406 px wide on a 390 px screen (widest: table "Item Weight Carried by Tent, 3-person: b"); a phone will shrink the whole page to fit or make it scroll sideways  (first seen: load)

## Pass/fail sheet

| Page | Size | Script errors | Missing files | Bad readouts | Panels close | Hidden controls | Scroll traps | Main picture | Sideways scroll | Tap size | Text size | Overlap/clipped | Accessibility | Saved data | Speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| start-page | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| start-page | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | phone | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| food-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| gear-planner | phone | ✅ | ✅ | ✅ | ✅ | ❌ 1 | ✅ | ✅ | ❌ 2 | ❌ 196 | ❌ 51 | ✅ | ❌ 4 | ✅ | ✅ |
| gear-planner | sideways | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 207 | ❌ 52 | ✅ | ✅ | ✅ | ✅ |
| gear-planner | desktop | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ 54 | ✅ | ❌ 4 | ✅ | ✅ |

High: script errors, missing files, bad readouts, panels, hidden controls, scroll traps, main picture (any size). Medium: the rest on desktop; on phones these count as Low. Speed is Low. Numbers are how many distinct findings.

## Details

### start-page · phone

Tabs visited: (single page). Load 60 ms. Screenshots: `screens/start-page-first-visit-phone.png`, `screens/start-page-single-page-phone.png`, `screens/start-page-single-page-full-phone.png`.


### start-page · sideways

Tabs visited: (single page). Load 53 ms. Screenshots: `screens/start-page-first-visit-sideways.png`, `screens/start-page-single-page-sideways.png`, `screens/start-page-single-page-full-sideways.png`.


### start-page · desktop

Tabs visited: (single page). Load 63 ms. Screenshots: `screens/start-page-first-visit-desktop.png`, `screens/start-page-single-page-desktop.png`, `screens/start-page-single-page-full-desktop.png`.


### food-planner · phone

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 90 ms, sample 63 ms. Screenshots: `screens/food-planner-first-visit-phone.png`, `screens/food-planner-plan-phone.png`, `screens/food-planner-plan-full-phone.png` and 8 more.

- Note: saves in this browser: backpacking-food-planner.v2
- Pop-up messages seen: 4 (first: [Trip and days › button "Delete this trip from this browser"] confirm: Delete "Emigrant Wilderness sample, 5 days, 3 people (copy)" from this browser? Save it to a file fi)

### food-planner · sideways

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 81 ms, sample 66 ms. Screenshots: `screens/food-planner-first-visit-sideways.png`, `screens/food-planner-plan-sideways.png`, `screens/food-planner-plan-full-sideways.png` and 8 more.

- Note: saves in this browser: backpacking-food-planner.v2
- Pop-up messages seen: 4 (first: [Trip and days › button "Delete this trip from this browser"] confirm: Delete "Emigrant Wilderness sample, 5 days, 3 people (copy)" from this browser? Save it to a file fi)

### food-planner · desktop

Tabs visited: Plan, Trip and days, People, Foods and meals, Settings. Load 82 ms, sample 90 ms. Screenshots: `screens/food-planner-first-visit-desktop.png`, `screens/food-planner-plan-desktop.png`, `screens/food-planner-plan-full-desktop.png` and 8 more.

- Note: saves in this browser: backpacking-food-planner.v2
- Pop-up messages seen: 4 (first: [Trip and days › button "Delete this trip from this browser"] confirm: Delete "Emigrant Wilderness sample, 5 days, 3 people (copy)" from this browser? Save it to a file fi)

### gear-planner · phone

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 106 ms. Screenshots: `screens/gear-planner-first-visit-phone.png`, `screens/gear-planner-trip-phone.png`, `screens/gear-planner-trip-full-phone.png` and 12 more.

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
- **Medium Accessibility** (4)
  - color-contrast (43), label-title-only (104), select-name (17)  (first seen: Trip)
  - color-contrast (2), label (456), select-name (229)  (first seen: Gear library)
  - color-contrast (2)  (first seen: People)
  - color-contrast (2), link-name (1)  (first seen: Help)
- **High Hidden controls** (1)
  - could not press button "Add group item": <select>…</select> intercepts pointer events  (first seen: Trip)
- Note: could not press button "Add group item" on the Trip tab while the page was too wide (<select>…</select> intercepts pointer events)
- Note: could not press button "Clear list" on the Trip tab while the page was too wide (<select>…</select> intercepts pointer events)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 7 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

### gear-planner · sideways

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 100 ms. Screenshots: `screens/gear-planner-first-visit-sideways.png`, `screens/gear-planner-trip-sideways.png`, `screens/gear-planner-trip-full-sideways.png` and 12 more.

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

Tabs visited: Trip, Gear library, People, Checklist, After the trip, Data and settings, Help. Load 103 ms. Screenshots: `screens/gear-planner-first-visit-desktop.png`, `screens/gear-planner-trip-desktop.png`, `screens/gear-planner-trip-full-desktop.png` and 12 more.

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
- **Medium Accessibility** (4)
  - color-contrast (43), label-title-only (104), select-name (17)  (first seen: Trip)
  - color-contrast (2), label (456), select-name (229)  (first seen: Gear library)
  - color-contrast (2)  (first seen: People)
  - color-contrast (2), link-name (2)  (first seen: Help)
- Note: saves in this browser: gearPlanner.v1
- Pop-up messages seen: 8 (first: [Trip › button "Save as kit list"] prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:)

## Not checked automatically

- Results below the fold and "does it look good" are judged from the screenshots (see `visual-review.md`).
- Browser zoom 125% and tablet sizes.
- 4x CPU throttle.
- The route planner's `map.html` is built on the owner's PC from the map area, so it is not on the site and is not covered here.
