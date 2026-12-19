# Trip Journal

Look back at your trips: a map of each one (tilt it to see the mountains), each day in its own
color, a Play button that walks the route, the breaks you took, and a few plain sentences about how
the trip went. Write or record the story of each trip, and make a trip page, a postcard or a video
to keep.

The route planner looks forward; the journal looks back. They share one trip library: the journal
reads the route planner's library and your GPX files and **never changes them**.

## Start it

Windows: run `python install_shortcuts.py` once. It puts a **Trip Journal** icon on the desktop and
in the Start menu. The icon opens the journal in your browser. **Quit** at the top right stops it.

Anywhere else: `python journal_app.py`, then open http://localhost:8775.

It needs plain Python 3.10 or newer and nothing else. The map and 3D terrain come from the internet
(USGS maps, AWS terrain tiles) and are kept in `Trip Journal\cache`, so trips you have opened work
offline afterwards.

## Where things are

- Your trips come from the route planner's library (`sierra-route-planner\library`). Import GPX
  files in the route planner; the journal picks them up.
- Your stories, notes and the things you make go in `Documents\Trip Journal`:
  - `Start here.html` lists every trip page you made. It opens in any browser, no app needed.
  - `trips\<date> <name>\` holds `journal.json` (story, notes, day notes), `Trip page.html`,
    `recordings\`, `postcard.png` and the video.
  - `wishlist.json` is the Someday list.
  - `cache\` can be deleted any time.
- **Plan this** on a Someday trip writes a file to `sierra-route-planner\wishlist\`.
- **Send my pace to the route planner** writes `sierra-route-planner\library\hiker_profile.json`.

To use other folders, make `settings.json` next to `journal_app.py`:

```json
{"planner": "C:\\Users\\you\\Documents\\GitHub\\sierra-route-planner",
 "data": "D:\\Family\\Trip Journal"}
```

## What the cleanup does

GPS tracks are messy. The journal fixes the common problems by itself, and each fix can be undone
on the trip's page (Track cleanup):

- driving at the start or end of a trip (faster than 7.5 mph for two minutes) is left out
- GPS jumps (a point that leaps away and comes straight back) are left out
- stray points days away from the rest of the trip are left out
- wobble while you sat still is not counted as walking

## When the automatic sorting gets a trip wrong

Open the trip and use **Fix this trip**:

- **Join with another trip**: for the pieces of one multi-night trip that came out as separate trips.
  You can also tick several trips on the Trips screen (Compare trips) and press **Join into one trip**.
- **Make it its own trip** or **Move to another trip**: for one day (one GPS track) in the wrong trip.
- **Not a trip**: for a GPS left on at home or a test. It drops out of trips, totals and pace.
  The **Hidden** list on the Trips screen brings it back.
- Rename a trip by clicking its name, choose **Backpacking trip** or **Day hike**, or hide a trip.
- **Undo my fixes to this trip** goes back to the automatic sorting.

Your fixes are kept in `sierra-route-planner\library\trip_fixes.json`. The route planner uses
them too, so both apps show the same trips, and they stay when you import new GPX files. When
trips are joined, their stories are joined too.

Days are split at 3 AM local time. A day with no track between two days with tracks is shown as
"no track", with how far the next camp was.

**Pace** compares your speed with your own usual speed on the same steepness (worked out from all
your tracks), so a slow day on a steep climb is not counted as a tired day.

## Checks

`python tests/test_journal.py` (no internet, no extra packages).
