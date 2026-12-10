"""Download free USGS data for an area and build its routing grid and offline maps.

Examples
  python build_area.py emigrant                 # uses areas/emigrant.json
  python build_area.py evolution --bbox -118.80 37.05 -118.55 37.25 --title "Evolution Basin"
  python build_area.py emigrant --maxzoom 16    # sharper offline topo (about 4x the tiles)

Keep areas to roughly 30 x 30 km for now; routing memory grows with area.
"""
import argparse
import sys
import json
import time
from pathlib import Path

from planner import fetch, lands, terrain, tiles

ROOT = Path(__file__).resolve().parent


def main():
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", help="area name (areas/<name>.json is created if --bbox is given)")
    ap.add_argument("--bbox", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    ap.add_argument("--title", default=None)
    ap.add_argument("--region", default=None, help="words to use in trip-report searches, e.g. 'Emigrant Wilderness'")
    ap.add_argument("--state", default="CA")
    ap.add_argument("--res", type=float, default=15.0, help="routing grid cell size in meters (default 15)")
    ap.add_argument("--minzoom", type=int, default=12)
    ap.add_argument("--maxzoom", type=int, default=15)
    ap.add_argument("--no-tiles", action="store_true")
    a = ap.parse_args()

    cfg_path = ROOT / "areas" / f"{a.name}.json"
    if a.bbox:
        cfg = dict(name=a.name, title=a.title or a.name, region=a.region or a.title or a.name,
                   state=a.state, bbox=a.bbox)
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    w, s, e, n = cfg["bbox"]
    if (e - w) > 0.45 or (n - s) > 0.35:
        print("Warning: this area is large; routing may need a lot of memory. Consider --res 20 or a smaller box.")
    area_dir = ROOT / "areas" / a.name
    t0 = time.time()
    print("1/3 Downloading free USGS data (cached after the first run)")
    quads, topo, vec = fetch.fetch_area(cfg, area_dir)
    print("2/3 Building the routing grid")
    g = terrain.build_grid(area_dir / "raw" / "dem_3dep_13.tif", cfg["bbox"], a.res)
    terrain.add_terrain(g)
    cat = terrain.add_vectors(g, vec, cfg["bbox"])
    g.save(area_dir / "grid.npz")
    terrain.save_map_vectors(cat, area_dir / "trails.geojson")
    nb = lands.save_boundaries(vec, area_dir / "boundaries.geojson")
    print(f"  {nb} land units (national forests, parks, wilderness areas)")
    print(f"  grid {g.shape[1]} x {g.shape[0]} cells at {a.res:g} m, {len(g.water_names)} named water features")
    if not a.no_tiles:
        print(f"3/3 Building offline map tiles (zoom {a.minzoom}-{a.maxzoom})")
        tiles.build_tiles(area_dir, cfg["bbox"], topo, g, a.minzoom, a.maxzoom)
        (area_dir / "tiles" / "info.json").write_text(json.dumps(dict(minzoom=a.minzoom, maxzoom=a.maxzoom,
                                                                      bbox=cfg["bbox"])), encoding="utf-8")
    print(f"Done in {time.time() - t0:.0f} s. Area folder: {area_dir}")


if __name__ == "__main__":
    main()
