# Smoke checks (layer 1)

An automatic check that opens every tool on the site in a real browser at phone, sideways phone,
desktop and desktop-at-125%-zoom sizes, presses every button, tries every option in every list,
ticks every box, types odd entries into number boxes, and writes down anything that goes wrong.
It follows sections 1 to 1.4 of [`docs/app-quality-checks.md`](../docs/app-quality-checks.md).

**Latest results:** [`report.md`](report.md) (pass/fail sheet and top problems), with screenshots in
[`screens/`](screens/).

## What it checks

Errors in the browser, files or links that fail to load, bad numbers on screen (NaN, undefined and
so on), blank or tiny charts and maps, overlapping or cut-off text, pages that scroll sideways on a
phone, buttons and boxes too small to tap (under 44 x 44 px), text too small to read, panels that
won't close, areas that trap a finger swipe, results hidden below the fold, controls hidden under a
pinned header, slow or frozen pages, accessibility basics (with axe-core), and data the page saves
in the browser on a first visit.

Pages are found from the links on the start page (`index.html`), and sections from each page's
tab bar, so new tools and tabs are picked up without editing a list. The gear planner is also
re-checked in metric units.

## Running it

From the top folder of the repo:

```sh
npm install --prefix checks          # once: Playwright and axe-core
npx playwright install chromium      # once, if Playwright has no browser yet
python3 -m http.server 8000          # serve the site; leave this running
node checks/smoke.js                 # in a second terminal
```

It takes about five minutes. It exits with an error when any High problem is found, so it can
stop a push. Options:

- `ONLY_PAGE=gear node checks/smoke.js`: only pages whose name contains "gear"
- `ONLY_SIZE=phone node checks/smoke.js`: only one size (`phone`, `sideways`, `desktop`, `desktop125`)
- `BASE=https://redoxkiln.github.io/wilderness-backpacking-toolkit/ node checks/smoke.js`: check the live site

Each run compares itself with the previous `report.json` and lists what is new and what was fixed.

## Things it doesn't do

- It answers the browser's own pop-up boxes ("Delete this trip?", "Name for the new trip") with
  Cancel, so it never deletes anything, but it also doesn't test what happens after OK.
- It doesn't open files (backup files, route planner `trip.json`, food plans).
- It leaves text boxes with words in them alone; it only tries odd entries in number boxes.
- It can't tell whether a number is *right*, only whether it is broken. That is the accuracy audit
  (section 6 of the playbook).
