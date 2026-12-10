"""Rebuild data/<state>_quads.csv, the list of every USGS 7.5-minute quad (name and
lat/lon bounds), from the USGS map index for that state (about a 2 MB download).
The planner runs this by itself the first time it needs the list.

Usage:  python tools/make_quad_index.py CA
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from planner.fetch import build_quad_index  # noqa: E402

if __name__ == "__main__":
    build_quad_index(sys.argv[1] if len(sys.argv) > 1 else "CA")
