# Wilderness Backpacker Tools

Andrew's personal tools for planning wilderness backpacking trips. Each tool lives in its own folder
and works offline. See each folder's README for how to start it.

**Use them in your browser:** https://redoxkiln.github.io/wilderness-backpacking-toolkit/ (a start page with pictures and simple how-to steps for each tool)

## Tools

- [`gear-planner/`](gear-planner/): gear library, per-person pack lists and checklists, pack weight and
  volume estimates, and suggestions for balancing group gear. Open `gear-planner/gear-planner.html`.

- [`sierra-route-planner/`](sierra-route-planner/): off-trail Sierra route planner over free USGS
  terrain. Splits a route into days, picks camps and water, adds permits, weather, pack-ins and car
  shuttles, and writes GPX for a Garmin. Python; see `sierra-route-planner/README.md` to set it up.

- [`food-planner/`](food-planner/): plans a group's food day by day (lunches and snacks sized to
  each day's miles and climb, breakfasts, dinners, coffee and drinks) and checks bear canister fit.
  Reads days from a route planner `trip.json`. Open `food-planner/food-planner.html`.

- [`training-trends/`](training-trends/): ten years of watch workouts (kayak polo, training hikes,
  rowing), heart rate, sleep and VO2 max, and how training before each trip lined up with the trip.
  Reads the GPS Library's Workouts and Health tables. Python, opens from a desktop icon; see
  `training-trends/README.md`.

More tools will each get their own folder here.

## Your data stays on your computer

The food and gear planners never send anything anywhere. They save as you go in the browser you use,
and **Save to file** keeps a data file on your computer: in Chrome or Edge it asks once where to put
the file and then keeps that file up to date after every change; in other browsers and on phones it
downloads a copy. **Open file** brings it back, on any computer. Each copy of a page (the online one,
or a downloaded one) keeps its own separate data in the browser, so the file is how you move between them.

For your own everyday copy: open the tool in Chrome or Edge (online, or a copy saved with "Save to my
computer"), press **Save to file** once, and pick a folder outside this repository, such as
`Documents\Backpacking`. Your data files then stay private and up to date. The repository's
`.gitignore` also skips `*.foodplan.json` and `gear-planner-data*.json` in case one lands here.

`shared/save-to-file.js` is the saving code both planners use. Each page keeps its own copy so it stays
a single file; after editing it, run `python shared/sync.py` to copy it into both pages.
