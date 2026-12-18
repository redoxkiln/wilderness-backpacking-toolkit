# App Quality Checks: a portable playbook for browser web apps

**For Claude:** this file is a set of checks for a browser web app or tools site (static pages, single-page app, or a set of small HTML tools). It was worked out on a different project, where these checks found hundreds of real bugs that people would otherwise have hit first. Nothing here assumes a framework. Adapt names and paths to this project, and ask the owner only what you cannot find in the repo.

**For the owner:** paste this whole file into the project (project knowledge, or `docs/app-quality-checks.md` in the repo), then use the copy-paste prompts in section 10.

---

## 0. The idea in one paragraph

Checks come in cheap and expensive layers. Run the cheap ones all the time and the expensive ones rarely.

| Layer | What it answers | Who does it | Cost | When |
|---|---|---|---|---|
| 1. Smoke checks | "Does it work?" | A Playwright script, no AI | Nearly free, minutes | Before every push |
| 2. Task walkthroughs | "Can a newcomer use it? Is it interesting?" | A cheaper model from screenshots, then a real person | Low | After big UI changes |
| 3. Accuracy audit | "Is every number and claim true?" | A careful model with web search, plus the owner | Medium | When content changes, and before going public |
| 4. Persona audits | "What would an expert, a newcomer, a low-tech user think?" | A strong model playing each persona | High | Rarely, before a big launch |
| 5. Privacy and safety scrub | "Is anything here that shouldn't be public?" | Script plus a quick read | Nearly free | Before every push |

Don't use an expensive model to find bugs a script can find. Layer 1 replaces the owner clicking through everything.

---

## 1. Layer 1: automated smoke checks (Playwright)

### 1.1 What to cover

- **Every page and tool** the site has, found from the nav/menu or a list in the repo, never hand-typed (a hand list goes stale).
- **Three screen sizes:**
  - Phone upright: 390 x 844, touch on, `isMobile: true`, device scale 3
  - Phone sideways: 844 x 390, touch on
  - Desktop: 1280 x 720 (also try browser zoom 125%, since many laptops default to it)
  - Optional: tablet 820 x 1180 and 1180 x 820
- **Every control on every page:** each button, tab, select option, checkbox, toggle and slider. Move sliders to min, max and middle. Try each select option. Open and close every panel, dialog and menu.
- **Every mode or preset** the app has (units, metric/imperial, any "level" or "scenario" switch), combined with the controls above where that's cheap.

### 1.2 What to flag

| Check | How to detect | Severity |
|---|---|---|
| Console errors, page errors, unhandled rejections | `page.on('console')` type `error`, `page.on('pageerror')` | High |
| Failed requests (404s, blocked CDN, missing fonts/images) | `page.on('requestfailed')`, `response.status() >= 400` | High |
| Bad readouts: `NaN`, `undefined`, `null`, `Infinity`, `[object Object]`, empty value next to a label | Scan visible text after each action (see traps in 1.4) | High |
| Main visual blank or tiny (canvas, map, chart, SVG) | Bounding box < ~40% of viewport width on phone, or canvas pixels all one color | High |
| Labels overlapping or clipped | Compare bounding boxes of visible text elements; check `scrollWidth > clientWidth` on labels with `overflow:hidden` | Medium |
| Horizontal page scroll on phone | `document.documentElement.scrollWidth > innerWidth + 1` | Medium |
| Tap targets too small | Interactive elements < 44 x 44 CSS px on phone (allow inline text links) | Medium |
| Text too small | Computed `font-size` < 13 px on desktop, < 15 px for body/controls on phone; canvas text drawn below ~11 px on phone | Medium |
| Panels that won't close | Open each dialog/drawer, then try its close button, Escape, and tapping outside. It must close and give focus back | High |
| Scroll traps | On phone, a swipe that starts on the main visual or a panel must still scroll the page unless that area is a deliberate drag/zoom surface. Check `overscroll-behavior`, `touch-action:none`, and inner scrollers with fixed heights | High |
| Results below the fold | After pressing the main action, is the result visible without scrolling at 1280 x 720 and 390 x 844? If not, scroll it into view or move it | Medium |
| Controls hidden under sticky/fixed elements | `elementFromPoint` at the control's centre must return the control (or a child) | High |
| Slow or frozen pages | Main action > 2 s, or long tasks > 200 ms; also try 4x CPU throttle via CDP | Low/Medium |
| Accessibility basics | Run axe-core (`@axe-core/playwright`): missing labels, contrast, no keyboard focus | Medium |
| State leaking between visits | Settings in `localStorage` that change what the next user sees (themes, modes, test data) | Medium |

### 1.3 Output

- `checks/report.md`: one-page pass/fail sheet. One row per page x screen size, columns for each check, ✅/❌, and a short "top problems" list at the top ordered by severity.
- `checks/report.json`: the same, machine-readable, so the next run can say "new since last time" and "fixed since last time".
- `checks/screens/<page>-<size>.png`: one screenshot per page x size after the main action, plus one for every failure, named so the owner can find it.
- Exit code non-zero if any High fails, so it can gate a push.

### 1.4 Harness traps (these produced false alarms or hid real bugs before)

- **Sticky headers and bottom bars cover controls.** Playwright's `click()` scrolls an element "into view" but may leave it under a sticky header and then click the header. Before each click, scroll the element to the middle of the viewport (`el.scrollIntoView({block:'center'})`), then check `elementFromPoint`. If it's covered, report that as a real bug for touch users rather than forcing the click.
- **Don't click by exact text.** Labels change ("Start" becomes "▶ Start", emoji get added). Prefer roles and accessible names with partial matches (`getByRole('button', { name: /start/i })`), or `data-test` attributes the app adds for this.
- **Regex false positives.** A naive `/NaN/` matches real words and codes that contain those letters (product names, model numbers, chemical-style formulas). A naive negative-number or `e-` regex matches IDs, dates, scientific notation and hyphenated codes. Match whole tokens next to a readout (`/(^|[\s:=(])NaN($|[\s)])/`) and keep an allow-list of known-good strings.
- **Animations make screenshots flaky.** Wait for the app to settle (`requestAnimationFrame` twice, or a `data-ready` flag), or pause animations with `prefers-reduced-motion` before pixel comparisons.
- **Touch is not mouse.** Hover-only readouts and wheel-zoom do nothing with a finger. Test with `hasTouch: true` and use `page.touchscreen.tap()` and synthetic touch drags for maps/charts.
- **One page can freeze the whole sweep.** Give each page its own browser context and a timeout. On timeout, screenshot, log, move on.
- **The cloud sandbox may not reach the live site.** Serve the repo locally (`python3 -m http.server`) and test that. Test the live URL separately after pushing (section 8).
- **Fresh profile every run.** Clear `localStorage`/cookies, or saved settings hide first-visit bugs.
- **Don't trust "passes on desktop."** Most of the bugs found before were phone-only.

### 1.5 Starter script outline

```js
// checks/smoke.mjs  (npm i -D playwright @axe-core/playwright; npx playwright install chromium)
import { chromium, devices } from 'playwright';
const SIZES = {
  phone:     { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 },
  sideways:  { viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true, deviceScaleFactor: 3 },
  desktop:   { viewport: { width: 1280, height: 720 } },
};
const BASE = process.env.BASE || 'http://localhost:8000/';
// 1. discover pages from the nav (don't hand-list)
// 2. for each page x size: new context, collect console/page/request errors
// 3. run checks: bad readouts, visual size, overlaps, tap size, font size, h-scroll, sticky cover
// 4. exercise every control (buttons, selects: every option, sliders: min/mid/max, dialogs: open+close 3 ways)
// 5. after each action re-run the readout + error checks; screenshot failures
// 6. write report.md / report.json, exit 1 on any High
```

Ask Claude to fill this out for the project's actual structure (prompt 10.1).

---

## 2. Phone mode: one layout, not a second build

People on phones were the biggest source of complaints: windows hard to push back up, visuals too small to see, buttons and text too small. The fix that worked was a **single shared responsive layer** (one CSS file + one small JS file every page loads), not a separate phone version that drifts out of date.

Rules for phone screens (roughly < 700 px wide):

- **Big controls:** every tap target ≥ 44 x 44 px, with ≥ 8 px between them.
- **Readable text:** ≥ 15 px for body and controls, ≥ 13 px for minor labels. Text drawn inside canvases/maps/charts needs its own minimum, because it scales down with the drawing.
- **One panel at a time.** A bottom bar or tabs (e.g. *Set up · Go · Results*) instead of everything stacked in one long scroll.
- **Essentials first, "More" for the rest.** Show the 3–5 controls most people need. Advanced options go behind a clearly labelled "More options".
- **The main visual fills the screen** and is redrawn for phones, not just shrunk: thicker lines, bigger labels and markers, fewer labels if they'd collide, pinch-to-zoom and pan where it makes sense, and an "Expand" button for full screen.
- **Compact header:** title plus one menu button. No multi-row toolbars.
- **No scroll traps:** avoid fixed-height inner scrollers and `overscroll-behavior: contain` on big areas; only deliberate drag surfaces get `touch-action: none`.
- **Sticky things are small.** If something is pinned (header, the visual), it must leave most of the screen for content, and modals must sit above it (check z-index).
- **Sideways phone:** controls on one side, visual on the other.
- Desktop must look the same as before: check by comparing desktop screenshots before and after.

---

## 3. Navigation that an 85-year-old and a 9th grader can both use

- **An always-visible section picker** (tabs, segmented control, or a single obvious menu button), never hidden behind a gesture or an unlabelled icon.
- **The current section is highlighted** and named in the header.
- **On switching sections, show a clear title and a one-sentence intro** ("Plan a route: pick start and end points to see distance and climb").
- **Next / Previous buttons** at the bottom for anything with an order.
- **Plain words, no jargon or internal names.** Icons always have a text label.
- **Back always works** (browser back and an in-app back), and the URL reflects the section so links can be shared.
- **Nothing important only on hover.**
- Test: can someone who has never seen the app get to each section in ≤ 2 taps from the home screen?

---

## 4. First-visit "New here? Try this" card

- Shown **once**, on first visit (remember in `localStorage`), and **reopenable** from a visible "Try this" or "?" button.
- **2–3 one-tap starters**, each loading a ready-made example that gives a payoff **within about 30 seconds** (a result, a picture, a surprise), e.g. "See a 3-day trip packed" or "Check a sample route".
- One-line description each, big buttons, a clear "No thanks" / close.
- **Keep the guided tour** (if there is one) as a separate option on the card. The starters are for people who won't take a tour.
- Must pass layer 1 checks itself: closes three ways, doesn't trap scroll, readable on phone.

---

## 5. Layer 2: task walkthroughs (cheap model + real people)

### 5.1 Write the tasks

For each page/tool, write **3–5 plain tasks** a newcomer might come with. Use everyday words, not the app's labels (otherwise you're testing reading, not finding):

- Good: "Find out how heavy your pack is if you add a 2-person tent."
- Bad: "Use the Gear Weight panel to toggle Tent (2P)."

Include at least one task that requires finding something off the first screen.

### 5.2 Model walkthrough (cheaper model, not the most expensive)

- Phone size (390 x 844), screenshots only: the model sees a screenshot, says what it would tap and why, the harness performs the tap, and the loop repeats. No access to the code or DOM text.
- Cap at ~15 taps per task.
- Report per task: **done / stuck / gave up**, **tap count**, **where it hesitated or guessed**, **what it expected to see but didn't**, and **"boring" moments** (nothing happened, wall of text, waiting).
- Roll up: a table of tasks x result, then the top 5 fixes.

### 5.3 Real-person version (best value of all)

Hand a phone to a non-expert (an older relative, a teenager) with the task list on paper. Say only:

> "I'm testing the app, not you. Try these. Think out loud. I can't help, but you can give up on any task."

Then **watch and don't help.** Note where they pause, what they tap first, what they say, and when they look bored. Ten minutes of this beats any AI audit for navigation and boredom. Do it with 2–3 different people.

---

## 6. Accuracy audit

The worst bug found before wasn't a crash. It was a **confident, wrong fact that reached the live site** and was spotted by an outside expert. A wrong number looks just as polished as a right one, so it has to be checked against a source.

- **List every number, default, table value and factual claim** the app shows or uses. For a backpacking app, that means weights, volumes, distances, elevation and pace formulas, calorie and water estimates, temperature ratings, sunrise/sunset maths, unit conversions, and every safety statement (water treatment, hypothermia, altitude, wildlife, lightning, first aid).
- **Check each one against a published, reputable source** (manufacturer specs, government agencies, recognised outdoor and medical organisations). Record the source next to the value in the data file or a `SOURCES.md`.
- **Mark estimates as estimates** in the UI, with the range.
- **Safety statements get extra care:** conservative wording, cite the source, add "check local conditions/regulations" where it applies, and never imply the app replaces training, a map or judgement.
- **Run known cases** as automated tests: hand-worked examples whose answer you know (e.g. a conversion, a fixed route, a sample pack list) must give the expected output within tolerance. Put them in the layer 1 run so they're checked on every push.
- Every few releases, have a careful model re-check a random sample of values with web search and report mismatches as a table: value · app says · source says · link.

### Persona audits (use sparingly, they're costly)

A strong model plays each persona through the whole app and writes a report of problems with steps to reproduce:

1. **Newcomer** (first time, on a phone, not technical)
2. **Expert** (someone who really knows the subject and will spot wrong facts and oversimplifications)
3. **Low-tech user** (older, cautious, big text, easily lost)

These are expensive because each persona reads every page. Run them only before a big public launch, **after** layer 1 is clean (so they find judgement problems, not crashes). Give each persona the brief and the build to test; tell it to report, not fix.

---

## 7. Privacy and public-safety checks (before every publish)

- **No personal details** anywhere public: real names, emails, phone numbers, home towns, schools or workplaces, usernames, photos with faces, or the owner's machine paths (`C:\Users\<name>\...`, `/home/<name>/...`).
- **No location details that point to a person:** home address, regular trailheads or campsites tied to the owner, GPS tracks with start/end at a home, timestamps that reveal routines. **Strip EXIF/GPS from every image** (`exiftool -all= file.jpg`).
- **No secrets:** API keys, tokens, `.env` files, private repo names, internal URLs. Check git history too, not just the current files.
- **Scrub script:** keep a private, local list of terms that must never appear in public (names, places, emails). A pre-commit or pre-push hook greps the outgoing files against it and blocks the push on a match. Keep the list itself out of the repo.
- **Public-safety review of content:** nothing that could get someone hurt if taken at face value (e.g. understated risks, "safe to drink" claims, encouraging off-trail travel in protected areas). When in doubt, add a caution or leave it out.
- **Stored data:** if the app saves anything (`localStorage`, cookies, uploads), say what and where, and give a "clear my data" button.

---

## 8. Release habits

1. **Stage:** build into a staging folder or branch. Never edit live files directly.
2. **Check:** run layer 1 (and the known-case tests) on the staged build. All Highs fixed. Run the privacy scrub.
3. **Review:** the owner looks at the pass/fail sheet and a few phone screenshots, and says go.
4. **Push:** commit with a plain message saying what changed for users.
5. **Verify live:** open the live URL after the host finishes deploying (wait for it, and bust the cache with `?v=<commit>`). Re-run layer 1 against the live site, or at least load every page at phone and desktop size and check for console errors.
6. **Log:** note what shipped and any known open issues in a `CHANGELOG.md` or release notes.

Tell the owner in plain language what changed and where to look. Avoid git jargon.

---

## 9. Definition of done for any new or changed page

- [ ] Layer 1 passes at phone, sideways and desktop, with no Highs
- [ ] Phone mode: 44 px targets, ≥ 15 px text, one panel at a time, main visual readable
- [ ] Section picker, highlight, intro, Next/Previous
- [ ] Shows up in the "Try this" card or tour if it's a main feature
- [ ] 3–5 walkthrough tasks written; at least the model walkthrough run
- [ ] Every number and claim has a source; known-case tests added
- [ ] Privacy scrub clean
- [ ] Verified on the live site after push

---

## 10. Copy-paste prompts

### 10.1 Build layer 1

> Read `docs/app-quality-checks.md`, sections 1 and 1.4. Build a Playwright smoke-check script for this site in `checks/`. Discover every page from the site's navigation. Test each at 390x844 and 844x390 with touch, and at 1280x720. Exercise every button, select option, slider (min/mid/max), toggle and dialog (close by button, Escape and tapping outside). Flag everything in the table in 1.2, avoid the traps in 1.4, and write `checks/report.md`, `checks/report.json` and screenshots. Serve the site locally to test. Then run it and show me the pass/fail sheet with the top problems in plain words. Don't fix anything yet.

### 10.2 Fix what layer 1 found

> Fix the High problems from `checks/report.md`, then the Mediums. After each fix, re-run only the failing page and size. When all Highs pass, run the full check once and show me before/after counts and screenshots of the phone views that changed. Desktop must look the same as before.

### 10.3 Phone mode, navigation and "Try this"

> Using sections 2–4 of `docs/app-quality-checks.md`, add one shared phone layer (one CSS file and one JS file every page loads, not a separate phone build), an always-visible section picker with Next/Previous, and a first-visit "New here? Try this" card with 2–3 one-tap starters that give a payoff in about 30 seconds. Show me phone screenshots of each page before and after, then run layer 1.

### 10.4 Task walkthroughs

> Write 3–5 plain newcomer tasks for each page (section 5.1) in `checks/tasks.md`. Then run a screenshot-only walkthrough at phone size with a cheaper model (section 5.2): it sees only screenshots, max 15 taps per task. Report done/stuck/gave up, tap counts, where it hesitated, and boring moments, plus the top 5 fixes. Also give me a one-page printable version of the tasks for testing with a real person.

### 10.5 Accuracy audit

> Following section 6, list every number, default value and factual or safety claim in the app in `checks/claims.md`. Check each against a reputable published source with web search, and give me a table: where it appears · app says · source says · link · OK/wrong/unsure. Don't change anything until I've seen the table. Then add known-case tests for the calculations.

### 10.6 Privacy and safety scrub

> Following section 7, scan the repo (including git history) and every image for personal details, locations that could identify me, machine paths, secrets and EXIF/GPS data. List what you found and where, and propose a pre-push scrub hook that reads a private term list kept outside the repo. Don't push anything.

### 10.7 Release

> Following section 8: build to staging, run layer 1 and the scrub, show me the pass/fail sheet, and wait for my go. After I say go, push, wait for the live site to update, re-check every page live at phone and desktop size, and tell me in plain words what changed.

### 10.8 Visual review ("does it look good and is it easy to follow?")

> Run `node checks/smoke.js`, then look through the screenshots in `checks/screens/` and judge every page at desktop first, then phone, against the checklist in `checks/visual-review.md` (desktop-first; phones only need to be usable; easy to follow for a newcomer comes first). Add a dated section to `checks/visual-review.md` with a Good/OK/Needs work table and the top fixes in plain words, and attach 3–4 screenshots that show the worst problems. Don't fix anything yet.

### 10.9 Fix what the checks found (desktop-first)

> Fix the top problems in `checks/visual-review.md` and the Highs in `checks/report.md`, desktop and "easy to follow" first, then whatever keeps a phone from being usable. Leave the gear planner alone unless I say so. After each fix, re-run only that page. When done, run the full smoke check once and show me before/after desktop and phone screenshots of what changed.
