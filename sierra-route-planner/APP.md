# The map app (step 1: your trip library)

A screen in your browser that shows every trip you have done and every trip the planner has
made, on a map. Later steps add clicking stops on the map to plan a trip, dragging the route,
and switches for the options (see the plan in the project).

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
  `/api/import`, edits by POST).
- `planner/app/`: the page (`app.html`, `app.js`, `app.css`, `basemaps.css`).
- `tests/test_library.py`: checks with made-up GPX files (`python tests/test_library.py`).
