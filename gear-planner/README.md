# Backpacking gear planner

A gear list, trip checklist and pack planner that runs offline in your browser. Double-click
`gear-planner.html` to open it in Edge or Chrome. No install, no account, no internet needed.

## What it does

- **Gear library:** every piece of gear once, with weight, rough packed volume, where it rides in the
  pack, whether it's group gear, and whether it's one of the ten essentials. Type weights as
  "14.1 oz", "400 g" or "1 lb 2 oz".
- **Kit lists by trip type:** Sierra summer cross-country, shoulder season, solo overnighter, plus any
  list you save. One click fills a person's trip list.
- **Pack weight for each person:** base weight, food, water, fuel, worn weight, skin-out weight, % of
  body weight, and pack weight each morning as food and fuel get eaten.
- **Pack volume:** how much of each pack the gear fills, and whether each person's food fits their bear
  canister.
- **Group gear:** tent, stove, filter, fuel and the like split among the group, with a Balance button
  (equal % of body weight, equal weight, or equal share of each person's comfortable max).
- **How to load the pack:** each person's gear sorted into lid, top, core, bottom and outside.
- **Suggestions:** packs over the % body weight limit or the person's comfortable max, base weight over
  target, a pack that's too small or much too big, food that overflows the canister (and who has room),
  missing ten essentials, two people bringing the same stove or filter, lighter swaps already in your
  library that still fit, uneven loads with the one move that fixes them most, gear you keep not using,
  and a water carry from the route's longest dry stretch.
- **Checklist:** print it or tick things off while packing.
- **After the trip:** mark what you used; it feeds the "leave it home?" suggestions.

## Works with the other planners

- **Route planner:** "Import route" reads its `trip.json` (days, miles, longest gap between water).
  "Send weights to the route planner" writes base weight, food per day, water and body weight in its
  setting names.
- **Food planner:** "Import food plan" reads real food weight and volume per person. The file format is
  in `FORMATS.md`.
- **LighterPack:** imports and exports its CSV.

## Your data

Everything saves as you go in the browser on this computer; the line under the title says when.
Browser cleanup can erase that, and the browser treats a moved or renamed copy of this page (or the
online copy) as a different page with its own data. So keep a data file too:

- **Save to file** (top right, or Ctrl+S). In Chrome or Edge on a computer it asks once where to put
  the file, then keeps that same file up to date after every change. Next time you open the page it
  remembers the file; if the browser wants your OK first, press **Keep saving to ...** in the line
  under the title. In Firefox, Safari and on phones it downloads a fresh copy each time instead.
- **Open file** loads a saved file (it replaces what's in the planner, after asking). In Chrome or
  Edge that file then becomes the one it keeps up to date.

## Starting data

It opens with a sample library (typical weights, not weighed) and a test trip: Emigrant XC, 5 days, 3
people. "Hiker 2" and "Hiker 3" are made-up partners so the group tools have something to work on.
Rename or remove them on the People tab, and replace the sample weights as you weigh your gear.

## Files

- `gear-planner.html`: the whole app in one file.
- `FORMATS.md`: the files it reads and writes.
- `examples/sample-food-plan.json`: a food plan file for trying the import.
