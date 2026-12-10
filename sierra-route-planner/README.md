# Sierra route planner

Plans off-trail backpacking routes over USGS terrain, splits them into days the way you
like, and puts camps, lunch, water and the passes to check on an offline topo map with slope
shading. Adds dates, sunrise and sunset, the weather forecast, land managers and permit
guidance, a horse pack-in, the car shuttle for point-to-point trips, and your own GPX
tracks. You change a draft and it tells you what each change does.
Writes GPX files for a Garmin GPS (Montana 700, BaseCamp or Garmin Explore). Free public USGS
data only; no accounts, keys or paid maps.

See FEATURE_PLAN.md for how it works, how it compares with BaseCamp, CalTopo, Gaia and onX,
and what comes next.

## Setup (once)

Python 3.11 or newer (on Windows, install it from python.org and tick "Add python.exe to
PATH"), then from this folder:

    python -m pip install -r requirements.txt

## 1. Prepare an area (once per area, needs internet)

    python build_area.py emigrant

Downloads free USGS data for the area in `areas/emigrant.json` (elevation, US Topo sheets,
streams, lakes, trails, place names, land boundaries; about 270 MB of cache for this area),
builds the routing grid, the land-boundary file and the offline map tiles. About 2 to 3
minutes. The built area isn't kept in the toolkit repo (it's hundreds of MB), so run this once on each computer. The first run also fetches the USGS
quad list for California (2 MB) and the Leaflet map library. Add `--maxzoom 16` for a sharper offline topo (about four times
the tiles and disk).

A new area: give it a name and a box (west south east north, in degrees), roughly 30 by 30 km
at most:

    python build_area.py evolution --bbox -118.80 37.05 -118.55 37.25 --title "Evolution Basin" --region "Evolution Basin"

The `raw/` folder inside an area is only download cache; delete it after a build to save
space.

## 2. Plan a trip (works offline)

The easiest way: open this folder in a Claude desktop conversation and say what you want
("plan 5 days from Kennedy Meadows, horse pack-in to Emigrant Lake, out at Crabtree, start
July 20"). `CLAUDE.md` tells Claude how to run everything below and talk you through the
draft. The commands, if you want them:

    python plan_trip.py emigrant --start "Emigrant Meadow Lake" --via "Lewis Lakes" --via "Buck Lakes" --via "Karls Lake" --via "Pingree Lake" --via "Big Lake" --end "Hyatt Lake" --name "Emigrant XC demo" --start-date 2027-07-20

Stops are USGS place names in the area (lakes snap to their shore), a trailhead from the
reference list, or `lat,lon`. A misspelled name gets suggestions. Use `--loop` to come back
to the start, or `--end` somewhere else for a point-to-point trip.

### Your pace and terrain

| Option | Meaning | Default |
|---|---|---|
| `--miles-per-day` | flat, on-trail miles per day at your average pack | 10 |
| `--days` | force the number of trip days | chosen for you |
| `--max-class` | hardest terrain class to allow (1 to 4) | 2 |
| `--climb-cost` | flat miles per 1,000 ft of gain | 1.5 |
| `--off-trail-factor` | off-trail speed as a fraction of trail speed on easy ground | 0.65 |
| `--avoid-trails` | prefer cross-country over trail | off |
| `--body-weight`, `--base-weight`, `--food-per-day` | for the pack-weight day factors (lb) | 170, 14, 1.75 |
| `--alternatives` | other ways through to show | 2 |
| `--gps-prefix` | short tag in front of GPS waypoint names | the trip name's initials |
| `--settings` | a JSON file of settings (see a trip's `settings.json`) | |

### Day shape: where the long and short days fall

By default (`auto`) the plan starts from your miles per day and adjusts each day for your
body: day 1 is a bit shorter because the pack is full (and on high routes, for altitude), days
get longer as food is eaten, and from day 3 on each day loses 3% for tiredness (up to 12%).
Then you can move the long and short days wherever you like:

| Option | Meaning |
|---|---|
| `--day-shape even` | every day the same effort, no body adjustments |
| `--day-shape easy-first` / `big-first` | day 1 is the shortest / longest |
| `--day-shape easy-last` / `big-last` | the last day is the shortest / longest |
| `--longest-day 3`, `--shortest-day 1` | name the days (-1 means the last day); combine with any shape |
| `--shape-strength 0.3` | how much longer or shorter those days are (default 25%) |
| `--day-weights 0.8,1,1,1.3` | one factor per day, for full control |
| `--day-hours 3=4.5` | fix one day's moving hours; the other days share the rest |
| `--max-day-hours 6` | never plan a day longer than this; adds a day if needed |
| `--camp 2="Buck Lakes"` | choose night 2's camp; the days around it stretch or shrink to fit |
| `--set fatigue_per_day=0.05` | tune any built-in number (see "All settings" below) |

The total walking stays the same, so making one day shorter makes others longer. The plan
and the change report say which.

### Camps

| Option | Meaning |
|---|---|
| `--camp-water lake` | camp at lakes (`big-lake` = 10 acres or more, `stream`, or `any`) |
| `--prefer-lake "Karls Lake"` | aim camps at a named lake (repeat) |
| `--avoid-lake "Big Lake"` | keep camps away from a named lake (repeat) |
| `--camp-min-elev 8000`, `--camp-max-elev 10500` | camp elevation limits (ft) |
| `--camp-trees wooded` | prefer trees for shelter (`open` for views) |

**Area defaults.** `areas/emigrant.prefs.json` holds region-specific defaults (Emigrant camps
at lakes, no higher than 10,500 ft). Every new plan in that area starts from them; your own
options win. Make one for any area: `areas/<area>.prefs.json` with any setting names.

### Dates, sunrise and sunset, weather

`--start-date 2027-07-20` adds each day's date and sunrise and sunset (computed offline for
that day's part of the route) to the map and plan, and warns when a day plus breaks
(`--set break_hours_per_day=1.5`) would run into the last hour of daylight.

`--weather` gets the National Weather Service forecast and active alerts (api.weather.gov,
free, no key, needs the internet) for the start, each camp and the high point. It flags
thunderstorms, snow, rain likely, wind 25 mph or more, heat 90F or more, nights 25F or colder,
smoke, and any alert. The forecast is saved in the trip folder with the time it was fetched,
so the map shows it offline later. The NWS forecast reaches about 7 days out, so refresh it
the week of the trip:

    python weather.py trips/Emigrant_pack_in_to_Crabtree

### Land managers and permits

Every plan labels the route by land unit (for example "Stanislaus National Forest / Emigrant
Wilderness", "Yosemite National Park / Yosemite Wilderness") from the USGS boundary data that
the area build already downloads, marks each boundary crossing on the map with its day and
mile, and writes `permit.md`:

- who issues the permit (the agency of your entry trailhead), the quota and reservation
  rules and the official pages;
- the rules of every area you cross (group size, bear canisters, fires);
- a trip summary to paste into a permit application or an email to the ranger station.

Set the trailheads with `--entry-trailhead` and `--exit-trailhead`, and the party with
`--group-size`. The facts come from official pages, read on the date shown in
`data/sierra_reference.json` (10 wilderness and park permit areas). Rules change: check the
official page before you go. **The planner never reserves, pays or signs in. Getting the
permit is your step.**

### Horse or mule pack-in

    python plan_trip.py emigrant --pack-in "Kennedy Meadows" --drop "Emigrant Lake" --end "Crabtree Camp" --exit-trailhead "Crabtree Camp" --start-date 2027-07-20

Day 1 is the ride in; walking starts at the drop on day 2 (`--hike-same-day` to start walking
on day 1). The plan and `permit.md` give the station's page, its published destinations and
how far it goes one way (Kennedy Meadows: day rate up to 15 mi, farthest published drop Benson
Lake at 42 mi), its prices and season, and the questions to ask when you book. A drop that
isn't on the station's published list is marked "check with the station"; a drop over 20 mi
gets a note that the ride may take more than a day. To see what a station offers:

    python pack_stations.py --trailhead "Kennedy Meadows"
    python pack_stations.py --station "Kennedy Meadows" --drop "Emigrant Lake"

The list has 17 Sierra pack stations (from their own pages and the Forest Service permittee
lists). **The planner never books or contacts a station. Booking is your step.** Day numbers
you give (`--camp`, `--longest-day`, `--day-hours`) are trip days, counting the ride in.

### Point-to-point trips and the car shuttle

With `--end` somewhere other than the start, the plan adds a car shuttle section: the
straight-line distance between the trailheads, a driving-directions link, and hiker shuttle
services from the reference list that serve them. Add `--online` to look up the drive's miles
and hours (OpenStreetMap roads through the free OSRM demo router; saved in
`data/drive_cache.json` so it works offline later).

### Your GPX tracks and OpenStreetMap

    python import_tracks.py emigrant "C:\GPS\2024 Emigrant loop.gpx" --kind mine
    python import_tracks.py emigrant downloads\*.gpx --kind downloaded --role prefer
    python import_tracks.py emigrant --list

A track is evidence that a line goes: the router may use terrain one class steeper right on
it. Roles per track: `evidence` (default), `prefer` (also a little faster), `avoid` (pushed
away, so this trip is different), `ignore`. On a trip, `--avoid-repeat` avoids all your own
("mine") tracks while still using them as evidence where there's no other way through, and
`--track-role "2024 Emigrant loop"=avoid` sets one track. The plan reports how much of the
route each track shares (the demo dropped from 100% to 8% with `--avoid-repeat`). Only import
files you are allowed to use; don't scrape AllTrails or other sites whose terms bar it.

    python fetch_osm.py emigrant

One-time download (internet) of OpenStreetMap paths, which then count as trails, and public
GPS traces, which count as evidence. OSM data is (c) OpenStreetMap contributors, ODbL.

## 3. Change the plan and see what changes

    python revise.py "trips/Emigrant_XC_demo" --preview --day-shape easy-first --longest-day -1

plans the change in a `preview` folder and says what it did, day by day, for example:

    Day 1 is now 4.6 mi and 2.3 h moving (-0.9 mi, -1.0 h), camping at 0.5 mi N of Black Hawk Lake.
    Day 4 is now 5.4 mi and 3.7 h moving (+1.8 mi, +1.2 h).
    Longest day: day 4 (3.7 h). Shortest: day 1 (2.3 h).

Then:

    python revise.py "trips/Emigrant_XC_demo" --accept-preview     keep it (old plan saved in history/)
    python revise.py "trips/Emigrant_XC_demo" --camp 2="Buck Lakes"  change and keep straight away
    python revise.py "trips/Emigrant_XC_demo" --undo               back to the plan before
    python revise.py "trips/Emigrant_XC_demo" --show               every setting and its value

`revise.py` takes every option above, plus `--add-via`, `--remove-via`, `--via`, `--start` and
`--end` for the stops, and `--set NAME=VALUE` for any setting. Each change writes
`changes.md` with the sentences, a table of your changes and the day-by-day numbers.

### All settings

`python revise.py <trip> --show` lists them; `planner/settings.py` explains each one. Anything
there can be changed with `--set`, for example `--set fresh_start=1.1` (day 1 counts as 10%
stronger because you're fresh) or `--set avoid_factor=3` (avoid past tracks harder).

## What a plan contains

In `trips/<name>/` (or the `--out` folder):

- `map.html`: open in any browser. Offline topo and slope shading, the route colored by day,
  alternatives, camps, lunch, water, cruxes, nearby side trips, land boundaries and crossings,
  imported tracks, a day table with dates, sunrise, sunset, weather and land, an elevation
  profile, and sections for weather, permits, the pack-in, the shuttle and your tracks.
- `route.gpx`: one colored track per day, waypoints for start, exit, camps, lunch, water and
  cruxes. `alternatives.gpx`: the other ways through.
- `plan.md`: the plan as text. `permit.md`: permit and pack-in details and the trip summary.
- `changes.md`: after a revision, what changed. `history/`: earlier versions.
- `weather.json`: the last forecast. `overview.png`: a printable map.
- `research_queue.json`, `trip.json`, `trip.geojson`, `settings.json`, `request.json`: data.

Keep the `areas/<name>/tiles` folder where it is; `map.html` loads tiles from it by relative
path.

### Base maps: topo and satellite imagery

The **Base map** button at the top right of `map.html` lists every map you can put under the
route, each with a line on when you'd want it (click More for the details and its credit).
Only US Topo works offline; the rest need internet and load straight from their owners.

| Base map | Use it for | Detail | Terms |
|---|---|---|---|
| US Topo (offline) | Anywhere with no signal | 1:24,000 | USGS, public domain |
| USGS Topo (online) | Topo outside the built area | to zoom 16 | USGS, public domain |
| USGS imagery | The Google Earth look, fast | about 2 m, cached June 2024 | USDA/USGS, public domain |
| NAIP aerial photos | Talus, slabs, chutes, brush and campsites up close | about 60 cm | USDA/USGS, public domain |
| Esri World Imagery | A second sharp photo, often another year | sub-meter | Free API key, credit, no offline copies |
| Sentinel-2 cloudless 2025 | A clean, cloud-free overview of the range | 10 m | EOX, CC BY-NC-SA 4.0 (personal use) |
| Sentinel-2 on a date | Snow on passes weeks before a trip | 30 m, every 2-5 days | NASA, open data |
| Landsat on a date | More snow dates, and history back to 2013 | 30 m, about every 8 days | NASA/USGS, open data |

For the two "on a date" maps, pick a date or press **Find clear dates**, which lists recent
passes over the map view with little cloud (from NASA's CMR catalog). The cloud figure is for
the whole satellite scene, so a listed date can still be cloudy over one basin. Parts of the
map are blank on dates with no pass. Slope shading can be turned on over any base map. The
map remembers the base map and dates you last used.

**Esri World Imagery** needs a free ArcGIS Location Platform API key
(sign up at https://developers.arcgis.com, 2 million tiles a month free), because Esri's terms require an
account. Save the key in a file named `arcgis_key.txt` in this folder (it's git-ignored) or in
the `ARCGIS_API_KEY` environment variable, then rebuild the map with `revise.py`. The key ends
up inside `map.html`, so don't post that map publicly. Without a key the layer is listed but
grayed out.

Google Earth imagery isn't included: Google's terms don't allow pulling its tiles into other
tools. To see a route in Google Earth itself, open `route.gpx` in Google Earth Pro.

## Computer needs

The Emigrant area covers Kennedy Meadows to north Yosemite (about 27 by 29 km). A plan takes
about a minute and up to 3 GB of memory (more with tracks to avoid); a mini PC with 8 GB is
enough, 16 GB is comfortable. The built area takes about 75 MB without its `raw/` download
cache.

## Tests

    python tests/test_offline.py     quick checks with made-up web answers (no internet)
    python tests/run_demos.py        rebuilds the example trips in examples/ (about 5 minutes)

## Getting the route onto the Montana 700

Each plan writes two GPS files:

- `route.gpx`: the trip. Each day is its own track in its own color (named like
  "Emigrant XC demo D1"), plus waypoints for the start, exit, each camp, lunch spot, water
  source and crux. Waypoint names start with a short tag from the trip name (the demo uses
  "EXD", as in "EXD D2 Camp" or "EXD Crux mi 4.9"), so two trips on the GPS never overwrite
  each other's "Camp 1". Set your own tag with `--gps-prefix`.
- `alternatives.gpx`: the other ways through, as gray tracks. It's a separate file so the GPS
  only shows them if you load them too.

The files follow the GPX 1.1 standard with Garmin's own color extension, and they are checked
against both official schemas. A long day is thinned to at most 1,000 points per track (within
about 6 m of the planned line), far under the Montana's limits of 250 saved tracks, 250 routes
and 10,000 waypoints.

Pick whichever way you like:

1. **USB (simplest).** Plug the Montana into the computer. It shows up as a drive. Copy
   `route.gpx` (and `alternatives.gpx` if you want it) into the `Garmin\GPX` folder on the
   device, then eject it before unplugging. On the Montana the days appear under Track Manager
   and the waypoints under Waypoint Manager.
2. **BaseCamp.** File > Import into My Collection, pick `route.gpx`, check it on the BaseCamp
   map, then send it to the device the usual way.
3. **Garmin Explore.** On the Explore website (explore.garmin.com), use the Import button on
   the map, pick `route.gpx` and put it in a new collection (if it asks to convert the tracks
   first, say yes). The Explore app on your phone syncs that collection to the Montana, and
   the same trip is then on your phone too.

After loading, check one camp waypoint and one day track on the Montana before the trip.

## Backup on your phone

The planner itself needs a computer (it runs on Python's scientific libraries and large
elevation files), so it doesn't run on a phone. The phone backup is the free
Garmin Explore app, with the same `route.gpx`:

1. Install Garmin Explore on your phone and sign in with your Garmin account.
2. Get the trip in. The surest way is the Explore website import (way 3 above), which syncs
   to the phone and the Montana. You can also email `route.gpx` to yourself and open it with
   the Explore app on the phone.
3. Download the maps for the area before you leave: in the app, download the topo map (USGS
   quad sheets or Garmin topo) and, if you like, aerial imagery for a box around the route.
   Downloads are free and unlimited.
4. At home, put the phone in airplane mode and open the trip. You should see the day tracks,
   the camps and water, the topo underneath and your blue dot. If any of it is missing, it
   won't be there in the backcountry either.

The phone's GPS works in airplane mode with no cell signal, which also saves battery. Print
`overview.png` (and `plan.md`) as the paper backup.

## Data and credits

Permit, pack station, trailhead and shuttle facts: `data/sierra_reference.json`, read from
official agency and station pages (each entry lists its sources and the date read; unknowns
are listed under "gaps"). Weather: National Weather Service (public domain). OpenStreetMap
data, if you download it: (c) OpenStreetMap contributors, ODbL 1.0. Drive times, if looked
up: OSRM demo router over OpenStreetMap roads. USGS 3D Elevation Program, US Topo, Topographic Map Vector data (from the National
Hydrography Dataset and partners) and GNIS place names: public domain, from the USGS
National Map staged products. Leaflet 1.9.4 (BSD-2-Clause) is included in `vendor/leaflet`.
Online base maps (see "Base maps" above): USGS The National Map topo and orthoimagery and USDA
NAIP (public domain); Sentinel-2 cloudless by EOX IT Services GmbH, contains modified
Copernicus Sentinel data (CC BY-NC-SA 4.0); Harmonized Landsat Sentinel-2 imagery through NASA
GIBS, with dates from NASA CMR (NASA open data); Esri World Imagery (Esri, Vantor, Earthstar
Geographics, and the GIS User Community), only with your own API key under Esri's terms.
