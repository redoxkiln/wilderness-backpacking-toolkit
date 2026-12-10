"""Rebuild the example trips in examples/ (needs the emigrant area built).

  python tests/run_demos.py

1. Emigrant XC demo: a 4-day plan, then a changed day shape (easy first day,
   longest last day), then one revision round (camp night 2 at Buck Lakes, no
   day over 4 hours), then a preview that avoids a past trip's GPX track.
2. Emigrant pack-in: Kennedy Meadows stock drop at Emigrant Lake, walk out to
   Crabtree Camp (point to point, with the car shuttle), then a revision that
   adds Boundary Lake, which crosses into Yosemite.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def sh(*args):
    print("\n$ python " + " ".join(f'"{a}"' if " " in a else a for a in args), flush=True)
    r = subprocess.run([PY, *args], cwd=ROOT)
    if r.returncode:
        raise SystemExit(r.returncode)


def main():
    trips = ROOT / "trips"
    for name in ("Emigrant_XC_demo", "Emigrant_pack_in_to_Crabtree"):
        shutil.rmtree(trips / name, ignore_errors=True)
    demo = "trips/Emigrant_XC_demo"
    sh("plan_trip.py", "emigrant", "--start", "Emigrant Meadow Lake", "--via", "Lewis Lakes", "--via", "Buck Lakes",
       "--via", "Karls Lake", "--via", "Pingree Lake", "--via", "Big Lake", "--end", "Hyatt Lake",
       "--name", "Emigrant XC demo", "--start-date", "2027-07-20")
    sh("revise.py", demo, "--preview", "--day-shape", "easy-first", "--longest-day", "-1")
    sh("revise.py", demo, "--accept-preview")
    sh("revise.py", demo, "--preview", "--camp", "2=Buck Lakes", "--max-day-hours", "4")
    sh("revise.py", demo, "--accept-preview")
    sh("import_tracks.py", "emigrant", "examples/tracks/2025 Emigrant trip.gpx", "--kind", "mine")
    try:
        sh("revise.py", demo, "--preview", "--avoid-repeat")
    finally:
        sh("import_tracks.py", "emigrant", "--remove", "2025 Emigrant trip")
    pk = "trips/Emigrant_pack_in_to_Crabtree"
    sh("plan_trip.py", "emigrant", "--pack-in", "Kennedy Meadows", "--drop", "Emigrant Lake", "--via", "Buck Lakes",
       "--end", "Crabtree Camp", "--entry-trailhead", "Kennedy Meadows", "--exit-trailhead", "Crabtree Camp",
       "--start-date", "2027-07-20", "--group-size", "4", "--name", "Emigrant pack-in to Crabtree")
    sh("revise.py", pk, "--preview", "--add-via", "Boundary Lake")
    sh("revise.py", pk, "--accept-preview")
    for name in ("Emigrant_XC_demo", "Emigrant_pack_in_to_Crabtree"):
        dest = ROOT / "examples" / name
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(trips / name, dest)
        fix_tiles(dest)
    print("\nExamples rebuilt in examples/.")


def fix_tiles(folder):
    """The copied maps sit at the same depth as trips/, so their tile paths still work.
    Drop the big overview pictures from history and preview copies to keep examples small."""
    for p in list(folder.glob("history/*/overview.png")) + list(folder.glob("preview/overview.png")):
        p.unlink()
    return folder


if __name__ == "__main__":
    main()
