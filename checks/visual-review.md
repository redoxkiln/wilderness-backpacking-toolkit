# Visual review: "does it look good?"

The smoke checks (`smoke.js`) answer "does it work?". This file answers "does it look good?". After each
smoke run, a model or a person looks through the screenshots in `screens/` and judges them against the
checklist below. Write the findings at the bottom, newest first, and keep earlier runs for comparison.

## Checklist (judge each page at phone, sideways and desktop)

1. **First screen.** Without scrolling, can you tell what the page is for and what to do first? Is the
   most useful thing (a tool, a result) on the first screen, or below a wall of text?
2. **Space.** Do headers, toolbars and tabs leave most of the screen for content? Sticky bars should be
   small (under about 15% of a phone screen).
3. **Fits the screen.** Does anything stick out past the edge of the card or the screen? Tables that
   squeeze into tall, narrow columns count too.
4. **Readable.** Is body text comfortable on a phone without zooming? Are grey hint texts dark enough?
5. **Even spacing and alignment.** Do cards, buttons and fields line up? Is spacing even, with no
   cramped or empty patches?
6. **One clear main action.** Does the main button stand out from the rest, or do they all look the same?
7. **Consistent look.** Do the three tools look like one family (same header, buttons, cards, colors)?
8. **Polish.** Leftover test text, odd wrapping (one word on its own line), stray borders, half-cut words,
   broken images.

Mark each page x size as **Good**, **OK** (small things) or **Needs work**, and list the top fixes.

---

## Run of 2026-12-12 (start page and food planner; gear planner only skimmed, its owner is checking it by hand)

Screenshots reviewed: every tab of the food planner at all three sizes and the start page at all three
sizes. Gear planner: Trip tab on a phone only.

| Page | Phone | Sideways | Desktop |
|---|---|---|---|
| Start page | OK | Good | Good |
| Food planner: Plan | Needs work | Good | Good |
| Food planner: Trip and days | Needs work | OK | OK |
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

### Top fixes, most important first

1. **Food planner, phone, Trip and days:** the Days table is much wider than the screen (about 1,640 px
   on a 390 px phone). The High point column and everything after it run past the card's right edge,
   and the whole page gets wider. Show each day as a small card on phones, or let only the table
   scroll sideways inside its card.
2. **Food planner, phone, Plan:** the summary table is squeezed into narrow columns, so "18,025 (16,778
   for the days + 1,248 extra)" wraps onto six lines and each person's row is about a third of the
   screen tall. Put the detail in brackets on its own line under the number, or show one card per person.
3. **Food planner, phone, header:** five equal buttons (New trip, Open saved plan, Save plan file, Load
   sample, Print) take two rows and stay pinned at the top, using about 18% of the screen on every tab.
   They all look the same, so nothing says "start here". On phones, keep the title plus one "Menu"
   button, and make **Load sample** stand out for first-time visitors.
4. **Food planner, phone, People:** the "add a breakfast" dropdown is wider than its card and runs off
   the right edge of the screen.
5. **Start page, phone:** the whole first screen is the "How this page works" box, so a newcomer sees no
   tool until they scroll. Move the four steps below the tools, or shorten them to one line with a
   "How it works" link. The small screenshots of each tool are too small to read on a phone. That's fine
   as decoration, but a cropped close-up would say more.
6. **Food planner, everywhere:** grey hint text ("(16,778 for the days ...)", "Volumes are estimates
   ...") is light. The accessibility check flags it for low contrast. Darken it slightly.
7. **Food planner, desktop:** the content stops about 100 px short of the right edge while the header runs
   the full width, so the page looks slightly off-centre. Center the content column, or let it fill the width.

### Gear planner (quick look only)

The Trip tab on a phone looks clean: big fields and clear tick-box chips. The tab row is two rows of
white text on green, and the active tab is easy to spot. The smoke run found one table about 16 px too
wide on a phone, and one button ("Add group item") it couldn't press because a dropdown sat on top of
it. Both are worth a look when you check it this weekend.
