"""One-time download of OpenStreetMap trails and public GPS traces for an area.

  python fetch_osm.py emigrant            trails and public traces
  python fetch_osm.py emigrant --no-traces

Uses the Overpass API and the OpenStreetMap API (free, no account). After the
download everything works offline. OSM paths count as trails for routing, and
the public traces count as evidence that people walked there. OSM data is
(c) OpenStreetMap contributors, under the Open Database License; the map shows
that credit. Use this for an area now and then, not over and over.
"""
import argparse
import json

from planner import tracks
from planner.run import ROOT


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area")
    ap.add_argument("--no-traces", action="store_true", help="trails only, no GPS traces")
    ap.add_argument("--max-pages", type=int, default=20, help="most pages of traces (5,000 points each)")
    a = ap.parse_args()
    area = json.loads((ROOT / "areas" / f"{a.area}.json").read_text(encoding="utf-8"))
    rep = tracks.fetch_osm(ROOT / "areas" / a.area, area["bbox"], traces=not a.no_traces, max_pages=a.max_pages)
    print(f"OpenStreetMap paths: {rep['osm_trails']}. Pages of public GPS traces: {rep.get('trace_pages', 0)}.")
    if rep.get("trace_error"):
        print("Note: " + rep["trace_error"] + ". The trails were saved; try the traces again later.")


if __name__ == "__main__":
    main()
