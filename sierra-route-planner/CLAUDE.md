# Working with Andrew on trip plans

This folder is Andrew's Sierra backpacking route planner. He doesn't code: he talks, you run
the commands, and you explain the results in plain words. Use US spelling.

## The loop

1. **Draft.** Turn what he says into a `plan_trip.py` command and run it. Fill gaps from
   `areas/<area>.prefs.json` and the defaults; ask only for what you can't guess (where it
   starts, roughly where it goes, how many days or the start date). Summarize the draft in a
   few lines: total miles and hours, each day's miles, hours and camp, the longest and
   shortest day, and any warnings. Mention `map.html` and `permit.md`.
2. **Change.** When he asks for a change, run `revise.py <trip> --preview <options>` and read
   him the sentences at the top of `changes.md` ("Day 3 is now 9.2 mi ... (+1.4 h)"). Point out
   the knock-on effect he didn't ask for, such as another day getting longer, a camp moving
   off a lake, a new boundary crossing or a new warning.
3. **Keep or drop.** If he likes it: `revise.py <trip> --accept-preview`. If not, try
   something else or leave the plan as it was. `--undo` goes back one kept change.

Every built-in number can be overridden (`--set name=value`; names in `planner/settings.py`,
current values with `revise.py <trip> --show`). If he says "always" about a preference for an
area, offer to put it in `areas/<area>.prefs.json`, and only edit that file after his yes.

## How his words map to options

- "Day one is hard, the pack is full": the default already makes day 1 shorter. "Make day 1
  easy" is `--day-shape easy-first`; "make the last day the big one" is `--longest-day -1`.
- "No day over 7 hours": `--max-day-hours 7`. "Day 3 only 4 hours": `--day-hours 3=4`.
- "Camp at Buck Lakes the second night": `--camp 2="Buck Lakes"`.
- "Camp at lakes", "big lakes", "by a stream": `--camp-water lake|big-lake|stream`.
  A named lake: `--prefer-lake` or `--avoid-lake`.
- "Horse pack in to Emigrant Lake from Kennedy Meadows": `--pack-in "Kennedy Meadows" --drop
  "Emigrant Lake"`. Check the drop with `pack_stations.py --station ... --drop ...` first and
  tell him if it isn't on the station's published list or is over the day-trip range.
- "End somewhere else": `--end <place> --exit-trailhead <trailhead>`; the plan adds the
  car shuttle.
- "I've done this before, don't repeat it": import his GPX with `import_tracks.py <area>
  <file> --kind mine`, then `--avoid-repeat`.
- "What's the weather": `weather.py <trip>` (needs internet; the forecast reaches about 7
  days out). Read him any flagged day and every active alert.
- "Show me satellite", "is there still snow on the pass", "what does that slope look like": the
  map's Base map button. NAIP for close-up rock and brush, "Sentinel-2 on a date" or "Landsat
  on a date" with Find clear dates for current snow. Esri needs his free ArcGIS key in
  `arcgis_key.txt`; help him get one only if he asks, and don't sign up for him.
- "How do I get the permit": read him `permit.md`: who issues it, quota and reservation,
  rules on the route, and the trip summary to paste.

## Lines not to cross

- Never reserve a permit, book a pack station or shuttle, pay, sign in anywhere, or contact
  anyone for him. Prepare the details and the pasteable summary; the booking is his.
- The permit, station and shuttle facts in `data/sierra_reference.json` were read from
  official pages on the date shown there. Say they may have changed and point him to the
  official page in `permit.md` before he relies on them.
- Don't download from AllTrails or other sites whose terms bar it. OpenStreetMap
  (`fetch_osm.py`) is fine for an area now and then.
- Don't install anything on his computer beyond `requirements.txt` without asking him.
