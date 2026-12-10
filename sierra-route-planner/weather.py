"""Get a fresh National Weather Service forecast for a planned trip, and flag bad weather.

  python weather.py trips/Emigrant_pack_in_to_Crabtree

Needs the internet (api.weather.gov, free, no key). The forecast is saved in the
trip folder, so the map and plan show it offline later with the time it was
fetched. The NWS forecast reaches about 7 days ahead, so run this the week of
the trip. Flags: thunderstorms, snow, rain likely, wind 25 mph or more, heat
90F or more, nights 25F or colder, smoke, and active NWS alerts.
"""
import argparse
import json
from pathlib import Path

from planner.run import run
from planner.settings import TripSettings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trip", help="the trip folder")
    a = ap.parse_args()
    folder = Path(a.trip)
    req = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    s = TripSettings.from_json(folder / "settings.json")
    if not s.start_date:
        raise SystemExit("This trip has no start date. Add one: python revise.py \"%s\" --start-date YYYY-MM-DD" % folder)
    rec = run(req, s, folder, fetch_weather=True, log=lambda *x: None)
    w = rec["weather"]
    if not w["fetched"]:
        raise SystemExit("No forecast.")
    wj = json.loads((folder / "weather.json").read_text(encoding="utf-8"))
    if wj.get("errors"):
        print("Problems: " + "; ".join(wj["errors"][:3]))
    bad = False
    for d in w["days"]:
        if not d["forecast"]:
            print(f"{d['date']}: no forecast yet")
        elif d["flags"]:
            bad = True
            print(f"{d['date']}: WATCH OUT: {', '.join(d['flags'])}")
        else:
            print(f"{d['date']}: nothing flagged")
    for al in wj.get("alerts", []):
        print(f"Active alert: {al['event']}: {al.get('headline') or ''}")
    print("Bad weather flagged." if bad else "No bad weather flagged in the forecast.")


if __name__ == "__main__":
    main()
