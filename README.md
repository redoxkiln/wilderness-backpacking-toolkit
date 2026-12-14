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

More tools will each get their own folder here.

## Quality checks

[`docs/app-quality-checks.md`](docs/app-quality-checks.md) is the checklist for testing these tools.
The automatic smoke checks are in [`checks/`](checks/), and the latest results are in
[`checks/report.md`](checks/report.md).
