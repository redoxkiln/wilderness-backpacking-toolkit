# Visual review: "does it look good?"

The smoke checks (`smoke.js`) answer "does it work?". This file answers "does it look good?". After each
smoke run, a model or a person looks through the screenshots in `screens/` and judges them against the
checklist below. Write the findings at the bottom, newest first, and keep earlier runs for comparison.

## Checklist (judge each page at phone, sideways and desktop)

Andrew's priorities (2026-12-12): the tools are **desktop-first**. A phone only has to be usable
(nothing cut off, everything pressable, readable without zooming), not polished. And the interface
must be **easy to follow** for someone who has never seen it.

1. **Easy to follow.** Could a first-time visitor tell where to start, what each tab is for, and what to
   do next? Are buttons named in plain words? Is it clear whether their work is saved, and where?
2. **First screen.** Without scrolling, can you tell what the page is for and what to do first? Is the
   most useful thing (a tool, a result) on the first screen, or below a wall of text?
3. **Space.** Do headers, toolbars and tabs leave most of the screen for content? Sticky bars should be
   small (under about 15% of a phone screen).
4. **Fits the screen.** Does anything stick out past the edge of the card or the screen? Tables that
   squeeze into tall, narrow columns count too.
5. **Readable.** Is body text comfortable on a phone without zooming? Are grey hint texts dark enough?
6. **Even spacing and alignment.** Do cards, buttons and fields line up? Is spacing even, with no
   cramped or empty patches?
7. **One clear main action.** Does the main button stand out from the rest, or do they all look the same?
8. **Consistent look.** Do the three tools look like one family (same header, buttons, cards, colors)?
9. **Polish.** Leftover test text, odd wrapping (one word on its own line), stray borders, half-cut words,
   broken images.

Mark each page x size as **Good**, **OK** (small things) or **Needs work**, and list the top fixes.

---

## Fixes of 2026-12-17 (built on the planner-saving update)

The planner-saving update had already added a "Saved in this browser" line, a first-visit welcome note,
and a "Keeping your plans" box, which covered fixes 2–4 below. This round fixed the rest for the start
page and food planner (the gear planner is left for its owner):

- Food planner, Trip and days: the Days table now fits inside its card on a 1280 px laptop (1,134 px
  in a 1,166 px card; before, it was 1,640 px and widened the page). Any table that's still too wide on a
  phone scrolls inside its own card instead of widening the whole page.
- Food planner: the content column is centred under the header. The top-bar button text now passes the contrast
  check, and so does the "92% full" label. Every box and dropdown has a name screen readers can read
  (column + day, or the section it's in).
- Food planner, phones: buttons, dropdowns and boxes are at least 36 px tall. Tick boxes are bigger, and
  tapping anywhere in their cell works. The top bar scrolls away instead of staying pinned.
- Start page: a one-line "Pick a tool below and press ▶ Open it" replaces the two big boxes at the
  top, and those boxes moved below the tools behind a "How this page works and how your plans are saved ↓"
  link, so the first tool now shows on the first screen of a phone.

Smoke check: the start page and food planner pass every check at all three sizes (10 findings fixed, 0 new).
Still open: the start page's picture of the food planner shows the old top bar, and the gear planner's items.

## Run of 2026-12-12 (start page and food planner; gear planner only skimmed, its owner is checking it by hand)

Screenshots reviewed: every tab of the food planner at all three sizes and the start page at all three
sizes. Gear planner: Trip tab on a phone only.

| Page | Phone | Sideways | Desktop |
|---|---|---|---|
| Start page | OK | Good | Good |
| Food planner: Plan | Needs work | Good | Good |
| Food planner: Trip and days | Needs work | OK | Needs work |
| Food planner: People | OK | Good | Good |
| Food planner: Foods and meals | OK | OK | Good |
| Food planner: Settings | Good | Good | Good |

### What looks good

- The three pages share one clean look: the green header, white cards on a light grey background,
  rounded corners and clear headings. They read as one family.
- On a desktop and a sideways phone, the food planner's Plan tab is tidy and easy to scan. The summary
  table, the canister bar ("92% full") and the daily menu sit in a sensible order.
- The start page's tool cards are well spaced. The green **Open it** button clearly stands out from
  **Save to my computer**, and the gold note under the route planner stands out without shouting.
- Form fields on the phone (Trip name, Start date, dropdowns) are big and easy to tap.

### Top fixes, ordered for desktop first and easy to follow (revised 2026-12-12)

Desktop and "easy to follow" come first. Phone fixes follow, and they only aim to make a phone usable.

1. **Food planner, desktop, Trip and days:** the Days table runs past the right edge of its card and
   the screen, even on a 1280 px laptop (it is about 1,640 px wide). The "Dinner for everyone" column is
   cut off. Narrow the breakfast and dinner dropdowns, or let the table scroll inside its card.
2. **Food planner, easy to follow: nothing says the work is saved.** It saves automatically in the
   browser, but the page never says so, and it fails silently in a private window. Add a short "Saved
   in this browser" line near the trip name, and a warning when saving fails (the gear planner already does this).
3. **Food planner, easy to follow: no clear place to start.** The five header buttons all look the
   same, and a first visit opens on a finished sample plan with no "this is a sample, here's how to start
   your own" note. Add a one-line banner on the sample ("This is a sample trip. Press New trip to plan
   your own, or change anything here"), and make the next step stand out.
4. **Start page, easy to follow:** "Save to my computer" doesn't say that the saved copy keeps its own,
   separate data. Trips typed on the website won't appear in the saved copy, and the other way round.
   Add one sentence, plus a line telling people to use the tool's **Save plan file** or
   **Save backup file** to move a trip between them.
5. **Food planner, desktop:** grey hint text ("(16,778 for the days ...)", "Volumes are estimates ...")
   is light and fails the contrast check. Darken it slightly. Some table inputs have no label for screen readers.
6. **Food planner, desktop:** the content stops about 100 px short of the right edge while the header
   runs full width, so it looks slightly off-centre.
7. **Phone (usable, not polished):** the Days table (fix 1 covers it) and the People tab's "add a
   breakfast" dropdown run off the screen. The pinned header with five buttons takes about a fifth of the
   screen. On the start page, the instructions fill the first screen, so you have to scroll to find a tool.

### Gear planner (quick look only)

The Trip tab on a phone looks clean: big fields and clear tick-box chips. The tab row is two rows of
white text on green, and the active tab is easy to spot. The smoke run found one table about 16 px too
wide on a phone, and one button ("Add group item") it couldn't press because a dropdown sat on top of
it. Both are worth a look when you check it this weekend.
