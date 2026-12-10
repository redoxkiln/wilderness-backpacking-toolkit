"""Plan a Sierra trip from named places, with day-by-day camps, a GPX file and an offline map.

Examples:
  python plan_trip.py emigrant --start "Emigrant Meadow Lake" --via "Lewis Lakes" --via "Buck Lakes" \\
         --end "Emigrant Meadow Lake" --name "Emigrant demo"
  python plan_trip.py emigrant --pack-in "Kennedy Meadows" --drop "Emigrant Lake" --via "Hyatt Lake" \\
         --end "Crabtree Camp" --exit-trailhead "Crabtree Camp" --start-date 2027-07-20 --name "Emigrant pack-in"

Change a plan afterwards with revise.py; it shows what each change does.
"""
import argparse
import re
from pathlib import Path

from planner import cli
from planner.run import ROOT, area_settings, run
from planner.settings import TripSettings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", help="area name, e.g. emigrant (built with build_area.py)")
    ap.add_argument("--start", help="trailhead or start: a place name or lat,lon (not needed with --pack-in)")
    ap.add_argument("--via", action="append", default=[], help="a stop on the way; repeat in order")
    ap.add_argument("--end", default=None, help="exit point (omit with --loop)")
    ap.add_argument("--loop", action="store_true", help="return to the start")
    ap.add_argument("--name", default=None, help="trip name for files and the GPS")
    ap.add_argument("--out", default=None, help="output folder (default trips/<name>)")
    ap.add_argument("--settings", default=None, help="JSON file of settings")
    ap.add_argument("--gps-prefix", default=None, help="short prefix for GPS waypoint names")
    ap.add_argument("--alternatives", type=int, default=2, help="how many other ways through to show (default 2)")
    cli.add_flags(ap)
    a = ap.parse_args()

    s = area_settings(a.area)
    if a.settings:
        s.update({k: v for k, v in TripSettings.from_json(a.settings).__dict__.items()
                  if v != getattr(TripSettings(), k)})
    cli.apply_flags(a, s)
    if not a.start and not s.pack_in:
        raise SystemExit("Give --start (or --pack-in and --drop).")
    title = a.name or f"{a.start or s.pack_in['drop']} to {a.end or a.start}"
    out = Path(a.out) if a.out else ROOT / "trips" / re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")
    req = dict(area=a.area, start=a.start, via=a.via, end=a.end, loop=a.loop, name=title,
               gps_prefix=a.gps_prefix, alternatives=a.alternatives)
    run(req, s, out, fetch_weather=a.weather, online=a.online)
    print(f"To change this plan: python revise.py \"{out}\" --preview <changes>")


if __name__ == "__main__":
    main()
