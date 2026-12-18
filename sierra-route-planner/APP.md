# The map app: your trip library, and planning by clicking on the map

A screen in your browser that shows every trip you have done and every trip the planner has
made, on a map, and lets you plan a new trip by clicking stops on the map.

## Start it

Click the **Route Planner** icon on your desktop or in the Start menu. Your browser opens at
http://localhost:8765. There is no black window. Clicking the icon again while the app runs
just opens the page again. **Quit** in the top bar stops it.

To keep it on the taskbar, open the Start menu, right-click **Route Planner** and choose
**Pin to taskbar**. In Edge or Chrome you can also turn the page into its own window: the
"App available" icon at the right of the address bar (or menu > Apps > Install this site as
an app).

**Making the icon (once).** In a terminal in this folder run
`.venv\Scripts\python.exe install_shortcuts.py`. It makes plain Windows shortcuts (nothing
is installed). Add `--startup` to also start the app quietly when you sign in, or `--remove`
to take the icons away. Messages the app would print go to `route-planner.log` here.

Other ways: `python planner_app.py` in a terminal, or **Start route planner.bat**, which shows
a window you close to stop it.

It runs only on this computer. It listens on 127.0.0.1, so nothing else on your network can
reach it, and nothing is sent anywhere except requests for the online base maps.

## Bring in your GPS history

Press **Import GPX**, type the folders that hold your `.gpx` files (one per line), and press
Import. Every `.gpx` file in those folders and their subfolders is read. The files are only
read: never changed, moved or renamed. Press Import again any time; only new or changed files
are read, and your folders are remembered.

What it does with them:

- **One copy of each recording.** The same track in several files (an Explore export and an old
  BaseCamp export) counts once.
- **Drives, rides, runs and flights are set aside** by speed, so the list shows hikes.
- **Trips, not tracks.** A Garmin makes a track for each day or each time it is turned on.
  Tracks on following days in the same place become one trip, with a row for each day. A rest
  day with nothing recorded in the same place stays inside the trip.
- **Names.** A trip is named from its area and month ("Emigrant Wilderness, Jul 2026"). Click
  the name to change it. Lines with no times (plans, downloads, lines drawn in BaseCamp) are
  listed as **Saved routes** under their own names.
- **Waypoints** go with the trip they were marked on, and get a kind (camp, water, car, drop,
  crux, summit) from their name. Change the kind, the name or add a note in the trip panel.
- **Your pace.** The top bar shows your median moving speed from your own recordings, and miles
  a day on backpacking trips. Hover over it for more.

Your names, notes and changes are kept in the `library` folder here, which stays on this
computer and is never uploaded to GitHub. Delete that folder to start the library over.

## Plan a trip on the map

Press **Plan a trip**. Pick the area (only areas built on this computer are listed), then:

- **Click the map** to add the start, then each stop, then the end. Each click draws a leg
  from the last stop.
- **On trail / Off trail** sets how the next leg is drawn. On trail sticks to trails and only
  leaves one to reach a point that is off it. Off trail ignores trails and lets the terrain
  model pick the best cross-country line (slope, rough ground, brush, marsh, snow; lakes and
  slopes over your class setting are avoided). **Shift-click** uses the other mode for that
  one leg. Click a leg's **trail / off-trail** tag in the table to switch it later.
- **Drag a stop** to move it; its legs are redrawn. **Click a line** to add a stop in it.
  **Click a stop** to name it, make it that night's camp, or delete it. **Undo last stop**
  (or Ctrl+Z), **Back to the start** for a loop, **Clear**.
- The table shows each leg's miles, climb and moving hours, and the totals.
- Give it a name (and a start date and number of days if you like) and press **Save trip**.
  The planner then does what `plan_trip.py` does: splits the days, picks camps (or uses the
  stops you marked as camps), finds water, cruxes, land managers and permits, and writes the
  trip folder (`trips/<name>`: GPS file, trip map, plan, permit notes). The trip opens in the
  list; **Change the route** reopens it on the map.

Hours always come from your normal pace settings, whichever way a leg was drawn.

## The screen

- **Left:** your trips, newest first, with search and filters (backpacking, day hikes,
  planned, saved routes, area, year). Planned trips come from the `trips` folder.
- **Middle:** the map. Every trip is a dot; click one to open it. The Base map menu has the
  same maps as the trip map (USGS Topo needs internet; the offline topo covers built areas).
- **Right:** the open trip. Miles, days, climb, high point and moving pace; a table of days;
  notes; waypoints; the files it came from; and "Hide this from the trip list". A planned trip
  has a button to open its full trip map.

On a phone or a narrow window the map, list and trip stack on top of each other.

## For developers

- `planner/library.py`: GPX reading, de-duplication, activity by speed, trip grouping, names,
  waypoints, pace. Plain Python.
- `planner_app.py`: the local web server and its small API (`/api/library`, `/api/trip/<id>`,
  `/api/import`, `/api/plan/leg`, `/api/plan/save`, `/api/plan/load/<folder>`, edits by POST).
- `planner/app/`: the page (`app.html`, `app.js`, `plan.js`, `app.css`, `basemaps.css`).
- `planner/clickplan.py`: click-to-plan. Each leg is routed on a window of the area grid
  around its two points (trail mode: off-trail costs 4x; off-trail mode: trails count as
  ordinary ground). Saving feeds the clicked line through `planner/run.py`'s `run()`.
- `tests/test_library.py`: checks with made-up GPX files (`python tests/test_library.py`).
- `tests/test_clickplan.py`: legs and saving on a small made-up area.
