# Sierra route planner: feature plan

Date: December 7, 2026; updated December 8, 2026 (version 3). Written for Andrew.

## The short version

Every mainstream planner (Garmin BaseCamp, CalTopo, Gaia GPS, onX Backcountry) routes on
trails and draws a straight line, or leaves you to click, once you leave them. None of them
looks at the terrain to find the way across country. That is the gap this tool fills: it
finds the fastest cross-country line over USGS elevation data, respects the slope limits of
the terrain class you allow, splits it into days that get easier as the pack gets lighter,
and puts camps, lunch, water and the passes to check on an offline topo map.

The first working version runs today on a test area in the Emigrant Wilderness. It is a
planning aid, not a guarantee: a 10 m elevation model cannot see a 15 ft cliff band, and a
map stream may be dry in September. Every crux it flags is a place to check against trip
reports, photos and your own judgment.

## What the other tools do (December 2026)

| Tool | Trail routing | Off-trail routing | Terrain-aware off trail? | Offline maps | Notes |
|---|---|---|---|---|---|
| Garmin BaseCamp | Only on routable Garmin maps | Click every point (your saddle-by-saddle method) | No | Yes (Garmin maps) | Last release 4.7.5 in 2023; not actively developed. |
| CalTopo | Auto-routes on trails and roads | Straight segments off the network | No | Yes (desktop and app) | Best slope-angle shading and printing; you choose the line by eye. |
| Gaia GPS | Snap to trail | Straight segments | No | Yes | Good phone app, same planning model. |
| onX Backcountry | Route Builder snaps to trails | Free-draw lines | No | Yes | Good land and trail data; route builder is a drawing tool. |
| GIS (GRASS r.walk, Global Mapper, ArcGIS) | n/a | Least-cost path over elevation | Yes | n/a | The real method, but a GIS project for every trip. |
| Hobby projects (e.g. OffTrails, Jan 2026 hackathon) | n/a | A* over elevation with an energy model | Yes | No | Proof that the idea works; not a usable planner. |

Sources: Garmin BaseCamp downloads page (www8.garmin.com/support/download_details.jsp?id=4435)
and Garmin forums thread "BaseCamp has been discontinued"; CalTopo blog post "Auto Routing"
(blog.caltopo.com/2016/03/10/auto-routing/); onX support article "Building Routes that snap
to Roads and Trails" and the onX Backcountry Route Builder page; Gaia GPS help center on route
creation; GRASS GIS r.walk manual (grass.osgeo.org/grass84/manuals/r.walk.html).

## How the off-trail routing works

1. **Ground model.** USGS 3DEP 1/3 arc-second elevation (about 10 m), resampled to a 15 m
   grid in UTM. From it: slope, and a "broken ground" score from how much the slope changes
   over a few cells (talus and ledges show up as rough slope).
2. **Map features.** From the USGS topo vector data for each quad: lakes (impassable, you go
   around), perennial and seasonal streams, marsh, permanent snow and ice, woodland and trails.
3. **Cost of every step.** Each step to one of 16 neighbors costs time:
   flat-ground time on trail, slowed off trail (default 0.65 of trail speed), slowed more on
   steep or broken ground, marsh, woods and snow; plus climbing time (your "1.5 flat miles per
   1,000 ft" rule); descents are free when gentle and cost extra when steep (the same shape
   as Langmuir's corrections to Naismith's rule). Uphill and downhill are different costs, so
   a route is not always the same in reverse.
4. **Class limits.** Slope ceilings by the hardest class you allow (default class 2):
   class 1 gets uncomfortable over 25 degrees and stops at 30; class 2, 32 and 40; class 3,
   38 and 47; class 4, 42 and 55. These are map-slope proxies, not a class rating.
5. **Search.** Dijkstra's shortest-time search over the whole area (about 3.7 million cells for the Emigrant area,
   27 million moves) takes a few seconds per leg. It naturally finds saddles because they are
   the cheapest way over a ridge.
6. **Choices, not one answer.** It also produces two alternative lines (it penalizes the
   first line and searches again), and ranks named lakes and passes the route skips by the
   time for a side trip out and back.

## Daily planning

- **Miles per day** means flat, on-trail miles at your average pack weight. Everything else
  is converted to that currency: climbing, off-trail ground, steep descents.
- **Day of trip and pack weight.** Each day's allowance is scaled by the Pandolf
  load-carriage equation using your body weight, base weight, food per day and water, so the
  first day is shorter and the last days longer. Days 1 to 2 also get an acclimatization
  factor when the route sits above about 8,900 ft.
- **Camps** are chosen near the end of each day's allowance where the ground is flat, at
  least 200 ft from water but close to it, below a height cap (default 11,000 ft), and off
  trails, marsh and snow.
- **Lunch** lands around midday at the closest water to the line.
- **Water.** Perennial lakes and streams along the route, seasonal water flagged separately,
  and a warning for any stretch over 4 miles without perennial water.
- **Cruxes.** Passes (high points with real prominence) and steep off-trail stretches are
  listed with mile, elevation, the steepest map slope and a first guess at the class, plus
  trip-report search links.

## Offline maps and the GPS

- The map for each area is built once from USGS US Topo sheets (the current editions of the
  7.5-minute quads, public domain) and a slope-angle overlay in the familiar avalanche colors
  (25, 30, 35, 40, 45 degrees). Tiles are saved on disk, so `map.html` works with no internet.
  When online, the same page can also show the USGS topo and imagery layers.
- Every plan writes `route.gpx` with one colored track per day plus start, exit, camps, lunch
  stops, water and cruxes as waypoints, and `alternatives.gpx` with the other ways through.
  Both follow GPX 1.1 with Garmin's color extension and pass the official schemas. Waypoint
  names carry a trip tag so trips don't overwrite each other on the GPS, and tracks are thinned
  to 1,000 points at most, far under the Montana 700's limits. They load by USB, BaseCamp or
  the Garmin Explore website (which syncs to the Montana and the phone).
- Phone backup: the planner needs a computer, so the phone carries the same `route.gpx` in
  the free Garmin Explore app, with its free offline USGS quad or topo downloads.
- A printable `overview.png` of the whole route.

## Trip reports and route ideas

- Each plan writes `research_queue.json`: the stops, passes and steep spots worth checking.
  Desktop Claude reads it, searches High Sierra Topix, Peakbagger, SummitPost and other trip
  reports, and writes `research_notes.md` beside the plan with what people reported (class,
  snow, water, the line they took), each with its link.
- "Places within reach" lists named lakes and passes close to the route, ranked by side-trip
  time. That is the start of the "suggest routes I haven't considered" idea.

## Added in version 3 (December 8, 2026)

- **Day shape you control.** Defaults model a full pack on day 1, lighter packs later and
  growing tiredness; presets (even, easy-first, big-first, easy-last, big-last), a named
  longest and shortest day, per-day factors, fixed day lengths, a daily hour cap and chosen
  camps. Every built-in number can be overridden.
- **Draft and revise.** `revise.py` previews a change and says what it does to each day
  ("Day 4 is now 5.4 mi and 3.7 h moving, +1.2 h"), keeps a history and can undo.
- **Region preferences.** Camp water type (any lake, big lake, stream), lakes to aim for or
  avoid, camp elevation and trees, and per-area defaults in `areas/<area>.prefs.json`.
- **Your GPX tracks and OpenStreetMap.** Tracks as evidence a line goes, as a preference, or
  as something to avoid so the trip differs; OSM paths and public GPS traces downloaded once.
- **Sunrise, sunset and weather.** Offline sun times per day; NWS forecast and alerts with
  bad-weather flags, saved for offline viewing.
- **Land managers and permits.** Route labeled by forest, park and wilderness, crossings
  marked, permit issuer and rules per area, and a trip summary to paste. No booking.
- **Horse pack-in.** 17 pack stations with published destinations, one-way ranges, prices,
  seasons and booking questions; drops checked against each station's list. No booking.
- **Point-to-point trips.** Car shuttle distance, directions link, optional drive time and
  listed shuttle services.

## What comes next, in order

1. **Your pace, from your own tracks.** Read your old Garmin GPX tracks, match each to the
   terrain, and fit your real trail speed, climbing rate and off-trail factor, so "miles per
   day" means your miles.
2. **Live checks.** The weather, OpenStreetMap and drive-time lookups are built and tested
   against made-up answers but not yet against the live services; the first real run on your
   computer is the live test.
3. **More of the Sierra.** Prepared areas for the places you go (Evolution, Sierra High Route
   sections, Kings, Ritter, Sawtooth). Areas up to about 30 by 30 km work now; a tiling scheme
   would let routes run across areas.
4. **Route suggestions.** Given a trailhead, a number of days and a style (lakes, passes,
   class limit), search loops and through-trips through named basins and rank them by how
   good the camps, water and scenery are and how little trail they use.
5. **Sharper crux checks.** Where USGS 1 m lidar exists, check each flagged crux at 1 m for
   cliff bands the 10 m model misses.
6. **Brush and forest.** Add LANDFIRE vegetation so willow and manzanita cost what they
   really cost.
7. **Season.** Snow cover and early-season stream crossings from snow data, so a June plan
   knows which passes are still corniced.
8. **Garmin custom maps.** Export the offline topo and slope shading as a KMZ the Montana can
   display, not only the GPX.
9. **Click-to-route map.** Click on the map to add or move a stop and see the new line, in
   place of typing place names.
10. **Re-plan in the field.** A small phone or tablet version that re-routes from where you are
   (a pass is snowed in, a storm is coming) using a prepared area's terrain, with no
   computer. Today the phone shows the plan but can't change it.

## Honest limits

- 10 m elevation smooths small cliffs, chimneys and talus size. A "class 2 likely" can be
  class 3 on the ground, and the reverse.
- Map water is not a water report. Seasonal streams can run dry and perennial ones can be
  hard to reach in a gorge.
- Speeds are generic until calibrated to your tracks.
- The topo sheets show trails as mapped by USGS and the Forest Service, which can be out of
  date.
- Permit, pack station and shuttle facts are a snapshot from official pages (date in the
  reference file). The tool knows nothing about closures, fire restrictions in force or
  current quotas. Check those as usual.
- Land boundaries come from the USGS map data and can be off by a few cells at the edges.
