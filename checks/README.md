# Quality checks

Two questions, two kinds of check (see `docs/app-quality-checks.md`):

1. **Does it work?** `smoke.js`, a Playwright script. No AI and no internet needed. It serves this
   folder, finds every page linked from the start page, and opens each one on a phone held upright
   (390x844), a phone held sideways (844x390) and a laptop screen (1280x720). It loads the sample,
   opens every tab, and presses every button, dropdown option, checkbox and slider. Then it writes:
   - `report.md`: the pass/fail sheet with the top problems at the top
   - `report.json`: the same for the next run, so it can say what's new and what's fixed
   - `screens/`: a screenshot of every tab at every size (not saved in git, since they're large)

   It exits with an error if anything High fails, so it can block a push.

2. **Does it look good?** `visual-review.md`. A model (or a person) looks through the screenshots
   in `screens/` and judges layout, spacing, readability and polish against the checklist in that file.

## Run it

```
cd checks
npm install
npx playwright install chromium
node smoke.js
```

The tools are desktop-first. By default, phone problems count as Low unless something is broken, and
phones are held to "usable" rules (taps at least 32 px, text at least 13 px). `PROFILE=strict` applies
the playbook's full phone rules (44 px taps, 15 px text) instead.

Options: `SIZES=phone,desktop`, `PAGES=food` (any part of a page name), `ONLY_LOAD=1` (just load
each page, quick), `BASE=https://redoxkiln.github.io/wilderness-backpacking-toolkit/` (test the live site).

## Not covered yet

The route planner's `map.html` is built on your PC from the map area (about 340 MB), so it isn't on
the website, and this sweep doesn't check it. Checking it means running the script on your PC
against a built trip folder.
