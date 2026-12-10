"""Add GPX tracks to an area, as evidence of where people have walked.

  python import_tracks.py emigrant "C:/GPS/2024 Emigrant loop.gpx" --kind mine
  python import_tracks.py emigrant downloads/*.gpx --kind downloaded --role prefer
  python import_tracks.py emigrant --list

Kinds: mine (your own trips) or downloaded (tracks you got elsewhere; only use
files you are allowed to use). Roles, per track:
  evidence  someone walked it: the router may use one class steeper right on the line (default)
  prefer    also a little faster, so the router leans toward it
  avoid     push the route away so the trip is different (unless it is the only way)
  ignore    keep the file but don't use it
With --avoid-repeat on a trip, all of your own ("mine") tracks are avoided.
"""
import argparse
import glob
from pathlib import Path

from planner import tracks
from planner.run import ROOT


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--kind", choices=["mine", "downloaded"], default="mine")
    ap.add_argument("--role", choices=list(tracks.ROLES), default=None)
    ap.add_argument("--name", help="a name for the track (one file only)")
    ap.add_argument("--list", action="store_true", help="list the area's tracks")
    ap.add_argument("--remove", help="remove a track by name")
    a = ap.parse_args()
    adir = ROOT / "areas" / a.area
    if not adir.exists():
        raise SystemExit(f"No area '{a.area}'.")
    if a.remove:
        idx = tracks.load_index(adir)
        keep = [t for t in idx if t["name"] != a.remove]
        if len(keep) == len(idx):
            raise SystemExit(f"No track named '{a.remove}'.")
        tracks.save_index(adir, keep)
        print(f"Removed {a.remove}.")
    files = [f for pat in a.files for f in (glob.glob(pat) or [pat])]
    if files:
        tracks.import_files(adir, files, a.kind, a.name, a.role)
    if a.list or not files:
        for t in tracks.load_index(adir):
            print(f"  {t['name']}: {t['kind']}, role {t.get('role', 'evidence')}, {t['points']} points")


if __name__ == "__main__":
    main()
