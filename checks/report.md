# Smoke check report

Run 2026-12-14T00:08:36Z against `http://localhost:8000/`. 12 page x screen size runs, 908 control uses.

**Result: ✅ no High problems**, 2297 Medium, 0 Low.

## Top problems

1. **Medium · Tap size · gear-planner/gear-planner.html** (phone, sideways): 948 finding(s) across 23 kind(s) of element. Most common: `label.citem.done "Pack, 50 L 36 oz"` 321 x 26 px (×180); `input[text].w "2 oz"` 88 x 31 px (×156); `label.citem "Pack, 50 L 36 oz"` 321 x 26 px (×150).
2. **Medium · Text size · food-planner/food-planner.html** (phone): 570 finding(s) across 19 kind(s) of element. Most common: `td "Hiker 1"` 14.0 px body text (needs 15) (×315); `li "☐ 4 × Flour tortilla, 10 inch"` 13.0 px body text (needs 15) (×51); `input[number].n "8.5"` 14.0 px control (needs 15) (×45).
3. **Medium · Text size · gear-planner/gear-planner.html** (phone, desktop): 502 finding(s) across 28 kind(s) of element. Most common: `input[text].w "2 oz"` 14.1 px control (needs 15) (×78); `span.sub "40 items · base 14.9 lb · pack 28.6 lb"` 14.1 px control (needs 15) (×77); `input[text].wide "Pack liner (trash compactor bag)"` 14.1 px control (needs 15) (×58).
4. **Medium · Tap size · food-planner/food-planner.html** (phone, sideways): 230 finding(s) across 12 kind(s) of element. Most common: `input[number].n "8.5"` 76 x 30 px (×91); `select "in the morning (breakfast at home)"` 263 x 29 px (×54); `button "New trip"` 74 x 31 px (×36).
5. **Medium · Accessibility · gear-planner/gear-planner.html** (phone, desktop): 16 finding(s) across 8 kind(s) of element. Most common: `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 39 places, e.g. .pcard:nth-child(1) > .badge.ok; .pcard:nth-child(1) > .daily > .dcol:nth-child(1) > em) (×2); `label-title-only` Form elements should have a visible label (serious, 104 places, e.g. section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(2) > .qty[min="1"][title="How many"]; section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(3) > .qty[min="1"][title="How many"]) (×2); `page-has-heading-one` Page should contain a level-one heading (moderate, 1 places, e.g. html) (×2).
6. **Medium · Accessibility · food-planner/food-planner.html** (phone, desktop): 12 finding(s) across 6 kind(s) of element. Most common: `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 6 places, e.g. button[data-action="new"]; label) (×2); `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 5 places, e.g. button[data-action="new"]; .btn) (×2); `label` Form elements must have labels (critical, 34 places, e.g. input[data-path="days.0.miles"]; input[data-path="days.0.gainFt"]) (×2).
7. **Medium · Side scroll · food-planner/food-planner.html** (phone, sideways, desktop, desktop125): 7 finding(s) across 7 kind(s) of element. Most common: `page` page is 576 px wide on a 390 px screen (it moves sideways under your finger); widest part: th "Drinks"; `page` page is 1641 px wide on a 390 px screen (it moves sideways under your finger); widest part: th "High point ft"; `page` page is 658 px wide on a 390 px screen (it moves sideways under your finger); widest part: select "Freeze-dried breakfast pouch (480 cal)".
8. **Medium · Tap size · index.html** (phone, sideways): 6 finding(s) across 2 kind(s) of element. Most common: `summary "More about it"` 308 x 42 px (×4); `a "← All my free tools"` 142 x 20 px (×2).
9. **Medium · Saved data · food-planner/food-planner.html** (phone, sideways, desktop, desktop125): 4 finding(s) across 1 kind(s) of element. Most common: `localStorage` saves backpacking-food-planner.v1 on the first visit before anyone changes anything (×4).
10. **Medium · Side scroll · gear-planner/gear-planner.html** (phone): 1 finding(s) across 1 kind(s) of element. Most common: `page` page is 406 px wide on a 390 px screen (it moves sideways under your finger); widest part: th.
11. **Medium · Result visible · gear-planner/gear-planner.html** (phone): 1 finding(s) across 1 kind(s) of element. Most common: `.big` the pack weight per person starts 901 px down, below the 844 px screen.

## Pass/fail sheet

✅ passed, ❌ failed (with count), — not checked at this size or not applicable.

| Page | Size | Errors (H) | Requests (H) | Readouts (H) | Visual (H) | Overlap/clip (M) | Side scroll (M) | Tap size (M) | Text size (M) | Panels close (H) | Scroll traps (H) | Result visible (M) | Sticky cover (H) | Speed (L) | Accessibility (M) | Saved data (M) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| index.html | Phone 390x844 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ❌ 3 | ✅ | — | ✅ | — | ✅ | ✅ | ✅ | ✅ |
| index.html | Sideways 844x390 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ❌ 3 | — | — | ✅ | — | ✅ | ✅ | — | ✅ |
| index.html | Desktop 1280x720 | ✅ | ✅ | ✅ | — | ✅ | ✅ | — | ✅ | — | — | — | ✅ | ✅ | ✅ | ✅ |
| index.html | Desktop at 125% zoom | ✅ | ✅ | ✅ | — | ✅ | ✅ | — | — | — | — | — | ✅ | ✅ | — | ✅ |
| food-planner/food-planner.html | Phone 390x844 | ✅ | ✅ | ✅ | — | ✅ | ❌ 4 | ❌ 114 | ❌ 570 | — | ✅ | — | ✅ | ✅ | ❌ 6 | ❌ 1 |
| food-planner/food-planner.html | Sideways 844x390 | ✅ | ✅ | ✅ | — | ✅ | ❌ 1 | ❌ 116 | — | — | ✅ | — | ✅ | ✅ | — | ❌ 1 |
| food-planner/food-planner.html | Desktop 1280x720 | ✅ | ✅ | ✅ | — | ✅ | ❌ 1 | — | ✅ | — | — | — | ✅ | ✅ | ❌ 6 | ❌ 1 |
| food-planner/food-planner.html | Desktop at 125% zoom | ✅ | ✅ | ✅ | — | ✅ | ❌ 1 | — | — | — | — | — | ✅ | ✅ | — | ❌ 1 |
| gear-planner/gear-planner.html | Phone 390x844 | ✅ | ✅ | ✅ | — | ✅ | ❌ 1 | ❌ 469 | ❌ 462 | — | ✅ | ❌ 1 | ✅ | ✅ | ❌ 8 | ✅ |
| gear-planner/gear-planner.html | Sideways 844x390 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ❌ 479 | — | — | ✅ | — | ✅ | ✅ | — | ✅ |
| gear-planner/gear-planner.html | Desktop 1280x720 | ✅ | ✅ | ✅ | — | ✅ | ✅ | — | ❌ 40 | — | — | ✅ | ✅ | ✅ | ❌ 8 | ✅ |
| gear-planner/gear-planner.html | Desktop at 125% zoom | ✅ | ✅ | ✅ | — | ✅ | ✅ | — | — | — | — | — | ✅ | ✅ | — | ✅ |

## Details

### index.html · Phone 390x844

1 section(s), 5 control uses, loaded in 122 ms, whole run 1 s. Screenshots: [(whole page)](screens/index-whole-page-phone.png).

- **Tap size** (Medium), 3:
  - `a "← All my free tools"` 142 x 20 px (in the page; the page (after using its controls))
  - `summary "More about it"` 308 x 42 px (in the page; the page (after using its controls))
  - `summary "How to use this"` 308 x 42 px (in the page; the page (after using its controls))

### index.html · Sideways 844x390

1 section(s), 5 control uses, loaded in 111 ms, whole run 1 s. Screenshots: [(whole page)](screens/index-whole-page-sideways.png).

- **Tap size** (Medium), 3:
  - `a "← All my free tools"` 142 x 20 px (in the page; the page (after using its controls))
  - `summary "More about it"` 762 x 42 px (in the page; the page (after using its controls))
  - `summary "How to use this"` 762 x 42 px (in the page; the page (after using its controls))

### index.html · Desktop 1280x720

1 section(s), 5 control uses, loaded in 120 ms, whole run 1 s. Screenshots: [(whole page)](screens/index-whole-page-desktop.png).

No problems.

### index.html · Desktop at 125% zoom

1 section(s), 5 control uses, loaded in 118 ms, whole run 1 s. Screenshots: [(whole page)](screens/index-whole-page-desktop125.png).

No problems.

### food-planner/food-planner.html · Phone 390x844

5 section(s), 88 control uses, loaded in 125 ms, whole run 49 s. Screenshots: [Plan](screens/food-planner-plan-phone.png), [Trip and days](screens/food-planner-trip-and-days-phone.png), [People](screens/food-planner-people-phone.png), [Foods and meals](screens/food-planner-foods-and-meals-phone.png), [Settings](screens/food-planner-settings-phone.png).

Browser pop-up boxes seen (all answered Cancel): 4, e.g. "confirm: Start a new trip? Save this one first if you want to keep it."; "confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it."; "confirm: Remove Hiker 1?".

Saved in the browser after the run: backpacking-food-planner.v1 (3724 characters).

- **Side scroll** (Medium), 4:
  - `page` page is 576 px wide on a 390 px screen (it moves sideways under your finger); widest part: th "Drinks" (in section "Plan"; section "Plan" (after using its controls))
  - `page` page is 1641 px wide on a 390 px screen (it moves sideways under your finger); widest part: th "High point ft" (in section "Trip and days"; section "Trip and days" (after using its controls))
  - `page` page is 658 px wide on a 390 px screen (it moves sideways under your finger); widest part: select "Freeze-dried breakfast pouch (480 cal)" (in section "People"; section "People" (after using its controls))
  - `page` page is 664 px wide on a 390 px screen (it moves sideways under your finger); widest part: th "Calories" (in section "Foods and meals"; section "Foods and meals" (after using its controls))
- **Tap size** (Medium), 114:
  - `button "New trip"` 74 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `label.btn "Open saved plan"` 125 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Save plan file"` 104 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Load sample"` 100 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Print"` 50 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button.on "Plan"` 59 x 35 px (in section "Plan"; section "Plan" (after using its controls))
  - `button "Trip and days"` 120 x 35 px (in section "Plan"; section "Plan" (after using its controls); section "People")
  - `button "People"` 76 x 35 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - …and 106 more (see report.json)
- **Text size** (Medium), 570:
  - `button "New trip"` 13.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `label.btn "Open saved plan"` 13.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Save plan file"` 13.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Load sample"` 13.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Print"` 13.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button.on "Plan"` 14.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls))
  - `button "Trip and days"` 14.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "People")
  - `button "People"` 14.0 px control (needs 15) (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - …and 562 more (see report.json)
- **Accessibility** (Medium), 6:
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 6 places, e.g. button[data-action="new"]; label) (in section "Plan")
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 5 places, e.g. button[data-action="new"]; .btn) (in section "Trip and days"; section "People"; section "Foods and meals")
  - `label` Form elements must have labels (critical, 34 places, e.g. input[data-path="days.0.miles"]; input[data-path="days.0.gainFt"]) (in section "Trip and days")
  - `select-name` Select element must have an accessible name (critical, 15 places, e.g. select[data-path="days.0.type"]; select[data-path="days.0.breakfast"]) (in section "Trip and days")
  - `label` Form elements must have labels (critical, 38 places, e.g. input[data-path="people.0.lunch.0.qty"]; input[data-path="people.0.lunch.1.qty"]) (in section "People")
  - `select-name` Select element must have an accessible name (critical, 26 places, e.g. #rot-breakfast-0; #rot-dinner-0) (in section "People")
- **Saved data** (Medium), 1:
  - `localStorage` saves backpacking-food-planner.v1 on the first visit before anyone changes anything (in loading the page)

Failure screenshots: [hscroll](screens/food-planner-phone-hscroll-1.png), [hscroll](screens/food-planner-phone-hscroll-2.png), [hscroll](screens/food-planner-phone-hscroll-3.png)

### food-planner/food-planner.html · Sideways 844x390

5 section(s), 88 control uses, loaded in 130 ms, whole run 27 s. Screenshots: [Plan](screens/food-planner-plan-sideways.png), [Trip and days](screens/food-planner-trip-and-days-sideways.png), [People](screens/food-planner-people-sideways.png), [Foods and meals](screens/food-planner-foods-and-meals-sideways.png), [Settings](screens/food-planner-settings-sideways.png).

Browser pop-up boxes seen (all answered Cancel): 5, e.g. "confirm: Start a new trip? Save this one first if you want to keep it."; "confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it."; "confirm: Remove Hiker 1?".

Saved in the browser after the run: backpacking-food-planner.v1 (4358 characters).

- **Side scroll** (Medium), 1:
  - `page` page is 1641 px wide on a 844 px screen (it moves sideways under your finger); widest part: th "Breakfast for everyone" (in section "Trip and days"; section "Trip and days" (after using its controls))
- **Tap size** (Medium), 116:
  - `button "New trip"` 74 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `label.btn "Open saved plan"` 125 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Save plan file"` 104 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Load sample"` 100 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button "Print"` 50 x 31 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - `button.on "Plan"` 59 x 35 px (in section "Plan"; section "Plan" (after using its controls))
  - `button "Trip and days"` 120 x 35 px (in section "Plan"; section "Plan" (after using its controls); section "People")
  - `button "People"` 76 x 35 px (in section "Plan"; section "Plan" (after using its controls); section "Trip and days")
  - …and 108 more (see report.json)
- **Saved data** (Medium), 1:
  - `localStorage` saves backpacking-food-planner.v1 on the first visit before anyone changes anything (in loading the page)

Failure screenshots: [hscroll](screens/food-planner-sideways-hscroll-1.png)

### food-planner/food-planner.html · Desktop 1280x720

5 section(s), 88 control uses, loaded in 128 ms, whole run 17 s. Screenshots: [Plan](screens/food-planner-plan-desktop.png), [Trip and days](screens/food-planner-trip-and-days-desktop.png), [People](screens/food-planner-people-desktop.png), [Foods and meals](screens/food-planner-foods-and-meals-desktop.png), [Settings](screens/food-planner-settings-desktop.png).

Browser pop-up boxes seen (all answered Cancel): 5, e.g. "confirm: Start a new trip? Save this one first if you want to keep it."; "confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it."; "confirm: Remove Hiker 1?".

Saved in the browser after the run: backpacking-food-planner.v1 (4327 characters).

- **Side scroll** (Medium), 1:
  - `page` page is 1641 px wide on a 1280 px screen; widest part: th "Dinner for everyone" (in section "Trip and days"; section "Trip and days" (after using its controls))
- **Accessibility** (Medium), 6:
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 6 places, e.g. button[data-action="new"]; label) (in section "Plan")
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 5 places, e.g. button[data-action="new"]; .btn) (in section "Trip and days"; section "People"; section "Foods and meals")
  - `label` Form elements must have labels (critical, 34 places, e.g. input[data-path="days.0.miles"]; input[data-path="days.0.gainFt"]) (in section "Trip and days")
  - `select-name` Select element must have an accessible name (critical, 15 places, e.g. select[data-path="days.0.type"]; select[data-path="days.0.breakfast"]) (in section "Trip and days")
  - `label` Form elements must have labels (critical, 38 places, e.g. input[data-path="people.0.lunch.0.qty"]; input[data-path="people.0.lunch.1.qty"]) (in section "People")
  - `select-name` Select element must have an accessible name (critical, 26 places, e.g. #rot-breakfast-0; #rot-dinner-0) (in section "People")
- **Saved data** (Medium), 1:
  - `localStorage` saves backpacking-food-planner.v1 on the first visit before anyone changes anything (in loading the page)

Failure screenshots: [hscroll](screens/food-planner-desktop-hscroll-1.png)

### food-planner/food-planner.html · Desktop at 125% zoom

5 section(s), 88 control uses, loaded in 118 ms, whole run 17 s. Screenshots: [Plan](screens/food-planner-plan-desktop125.png), [Trip and days](screens/food-planner-trip-and-days-desktop125.png), [People](screens/food-planner-people-desktop125.png), [Foods and meals](screens/food-planner-foods-and-meals-desktop125.png), [Settings](screens/food-planner-settings-desktop125.png).

Browser pop-up boxes seen (all answered Cancel): 5, e.g. "confirm: Start a new trip? Save this one first if you want to keep it."; "confirm: Load the 5-day Emigrant sample? Save this trip first if you want to keep it."; "confirm: Remove Hiker 1?".

Saved in the browser after the run: backpacking-food-planner.v1 (4327 characters).

- **Side scroll** (Medium), 1:
  - `page` page is 1641 px wide on a 1024 px screen; widest part: th "Breakfast for everyone" (in section "Trip and days"; section "Trip and days" (after using its controls))
- **Saved data** (Medium), 1:
  - `localStorage` saves backpacking-food-planner.v1 on the first visit before anyone changes anything (in loading the page)

Failure screenshots: [hscroll](screens/food-planner-desktop125-hscroll-1.png)

### gear-planner/gear-planner.html · Phone 390x844

7 section(s), 134 control uses, loaded in 155 ms, whole run 34 s. Screenshots: [Trip](screens/gear-planner-trip-phone.png), [Gear library](screens/gear-planner-gear-library-phone.png), [People](screens/gear-planner-people-phone.png), [Checklist](screens/gear-planner-checklist-phone.png), [After the trip](screens/gear-planner-after-the-trip-phone.png), [Data and settings](screens/gear-planner-data-and-settings-phone.png), [Help](screens/gear-planner-help-phone.png).

Browser pop-up boxes seen (all answered Cancel): 8, e.g. "prompt: Name for the new trip:"; "confirm: Delete the trip "Emigrant XC sample: 5 days, 3 people (copy)"? Your gear library"; "prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:".

Saved in the browser after the run: gearPlanner.v1 (19184 characters).

- **Side scroll** (Medium), 1:
  - `page` page is 406 px wide on a 390 px screen (it moves sideways under your finger); widest part: th (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
- **Tap size** (Medium), 469:
  - `button.tab.on "Trip"` 51 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `button.tab "Gear library"` 106 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "People")
  - `button.tab "People"` 72 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Checklist"` 88 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "After the trip"` 112 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Data and settings"` 146 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Help"` 56 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `label "Trip Emigrant XC sample: 5 days, 3 peo…"` 337 x 32 px (in section "Trip")
  - …and 461 more (see report.json)
- **Text size** (Medium), 462:
  - `span "Name"` 13.6 px control (needs 15) (in section "Trip"; section "Trip" (after using its controls); section "People")
  - `input[text] "Emigrant XC sample: 5 days, 3 people"` 13.6 px control (needs 15) (in section "Trip")
  - `span "Days on trail"` 13.6 px control (needs 15) (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `input[number] "5"` 13.6 px control (needs 15) (in section "Trip")
  - `span "Days of food"` 13.6 px control (needs 15) (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `span "Fuel per person per day (g)"` 13.6 px control (needs 15) (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `input[number] "20"` 13.6 px control (needs 15) (in section "Trip"; section "Data and settings"; section "Data and settings" (after using its controls))
  - `label.chip "Hiker 1"` 14.1 px control (needs 15) (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - …and 454 more (see report.json)
- **Result visible** (Medium), 1:
  - `.big` the pack weight per person starts 901 px down, below the 844 px screen (in section "Trip")
- **Accessibility** (Medium), 8:
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 39 places, e.g. .pcard:nth-child(1) > .badge.ok; .pcard:nth-child(1) > .daily > .dcol:nth-child(1) > em) (in section "Trip")
  - `label-title-only` Form elements should have a visible label (serious, 104 places, e.g. section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(2) > .qty[min="1"][title="How many"]; section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(3) > .qty[min="1"][title="How many"]) (in section "Trip")
  - `page-has-heading-one` Page should contain a level-one heading (moderate, 1 places, e.g. html) (in section "Trip"; section "Gear library"; section "People")
  - `select-name` Select element must have an accessible name (critical, 17 places, e.g. tr:nth-child(2) > td:nth-child(3) > select; tr:nth-child(3) > td:nth-child(3) > select) (in section "Trip")
  - `label` Form elements must have labels (critical, 456 places, e.g. tr:nth-child(1) > td:nth-child(1) > .wide; tr:nth-child(1) > td:nth-child(3) > .w) (in section "Gear library")
  - `region` All page content should be contained by landmarks (moderate, 1 places, e.g. #toast) (in section "Gear library"; section "People"; section "Checklist")
  - `select-name` Select element must have an accessible name (critical, 229 places, e.g. .bar > select; tr:nth-child(1) > td:nth-child(2) > select) (in section "Gear library")
  - `link-name` Links must have discernible text (serious, 2 places, e.g. a[download="gear-library-2026-12-14.csv"]; a[download="route-settings-Hiker-2.json"]) (in section "Help")

Failure screenshots: [hscroll](screens/gear-planner-phone-hscroll-1.png)

### gear-planner/gear-planner.html · Sideways 844x390

7 section(s), 134 control uses, loaded in 146 ms, whole run 26 s. Screenshots: [Trip](screens/gear-planner-trip-sideways.png), [Gear library](screens/gear-planner-gear-library-sideways.png), [People](screens/gear-planner-people-sideways.png), [Checklist](screens/gear-planner-checklist-sideways.png), [After the trip](screens/gear-planner-after-the-trip-sideways.png), [Data and settings](screens/gear-planner-data-and-settings-sideways.png), [Help](screens/gear-planner-help-sideways.png).

Browser pop-up boxes seen (all answered Cancel): 8, e.g. "prompt: Name for the new trip:"; "confirm: Delete the trip "Emigrant XC sample: 5 days, 3 people (copy)"? Your gear library"; "prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:".

Saved in the browser after the run: gearPlanner.v1 (19184 characters).

- **Tap size** (Medium), 479:
  - `button.tab.on "Trip"` 51 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `button.tab "Gear library"` 106 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "People")
  - `button.tab "People"` 72 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Checklist"` 88 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "After the trip"` 112 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Data and settings"` 146 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `button.tab "Help"` 56 x 33 px (in section "Trip"; section "Trip" (after using its controls); section "Gear library")
  - `label "Trip Emigrant XC sample: 5 days, 3 peo…"` 337 x 32 px (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - …and 471 more (see report.json)

### gear-planner/gear-planner.html · Desktop 1280x720

7 section(s), 134 control uses, loaded in 145 ms, whole run 25 s. Screenshots: [Trip](screens/gear-planner-trip-desktop.png), [Gear library](screens/gear-planner-gear-library-desktop.png), [People](screens/gear-planner-people-desktop.png), [Checklist](screens/gear-planner-checklist-desktop.png), [After the trip](screens/gear-planner-after-the-trip-desktop.png), [Data and settings](screens/gear-planner-data-and-settings-desktop.png), [Help](screens/gear-planner-help-desktop.png).

Browser pop-up boxes seen (all answered Cancel): 8, e.g. "prompt: Name for the new trip:"; "confirm: Delete the trip "Emigrant XC sample: 5 days, 3 people (copy)"? Your gear library"; "prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:".

Saved in the browser after the run: gearPlanner.v1 (19184 characters).

- **Text size** (Medium), 40:
  - `span "D1"` 11.5 px text (needs 13) (in section "Trip"; section "Trip" (after using its controls); section "Trip" in metric mode)
  - `em "28.6"` 11.5 px text (needs 13) (in section "Trip")
  - `span "D2"` 11.5 px text (needs 13) (in section "Trip")
  - `em "26.8"` 11.5 px text (needs 13) (in section "Trip")
  - `span "D3"` 11.5 px text (needs 13) (in section "Trip")
  - `em "25"` 11.5 px text (needs 13) (in section "Trip")
  - `span "D4"` 11.5 px text (needs 13) (in section "Trip")
  - `em "23.2"` 11.5 px text (needs 13) (in section "Trip")
  - …and 32 more (see report.json)
- **Accessibility** (Medium), 8:
  - `color-contrast` Elements must meet minimum color contrast ratio thresholds (serious, 41 places, e.g. .pcard:nth-child(1) > .badge.ok; .pcard:nth-child(1) > .daily > .dcol:nth-child(1) > em) (in section "Trip")
  - `label-title-only` Form elements should have a visible label (serious, 104 places, e.g. section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(2) > .qty[min="1"][title="How many"]; section:nth-child(6) > details > .cols > div:nth-child(1) > .catblock:nth-child(1) > .irow:nth-child(3) > .qty[min="1"][title="How many"]) (in section "Trip")
  - `page-has-heading-one` Page should contain a level-one heading (moderate, 1 places, e.g. html) (in section "Trip"; section "Gear library"; section "People")
  - `select-name` Select element must have an accessible name (critical, 17 places, e.g. tr:nth-child(2) > td:nth-child(3) > select; tr:nth-child(3) > td:nth-child(3) > select) (in section "Trip")
  - `label` Form elements must have labels (critical, 456 places, e.g. tr:nth-child(1) > td:nth-child(1) > .wide; tr:nth-child(1) > td:nth-child(3) > .w) (in section "Gear library")
  - `region` All page content should be contained by landmarks (moderate, 1 places, e.g. #toast) (in section "Gear library"; section "People"; section "Checklist")
  - `select-name` Select element must have an accessible name (critical, 229 places, e.g. .bar > select; tr:nth-child(1) > td:nth-child(2) > select) (in section "Gear library")
  - `link-name` Links must have discernible text (serious, 2 places, e.g. a[download="gear-library-2026-12-14.csv"]; a[download="route-settings-Hiker-2.json"]) (in section "Help")

### gear-planner/gear-planner.html · Desktop at 125% zoom

7 section(s), 134 control uses, loaded in 141 ms, whole run 23 s. Screenshots: [Trip](screens/gear-planner-trip-desktop125.png), [Gear library](screens/gear-planner-gear-library-desktop125.png), [People](screens/gear-planner-people-desktop125.png), [Checklist](screens/gear-planner-checklist-desktop125.png), [After the trip](screens/gear-planner-after-the-trip-desktop125.png), [Data and settings](screens/gear-planner-data-and-settings-desktop125.png), [Help](screens/gear-planner-help-desktop125.png).

Browser pop-up boxes seen (all answered Cancel): 8, e.g. "prompt: Name for the new trip:"; "confirm: Delete the trip "Emigrant XC sample: 5 days, 3 people (copy)"? Your gear library"; "prompt: Save Hiker 2's list (and this trip's group gear) as a kit list named:".

Saved in the browser after the run: gearPlanner.v1 (19184 characters).

No problems.

