"""Change a planned trip and see what the change does.

  python revise.py trips/Emigrant_demo --preview --longest-day 1
      Plans the change in trips/Emigrant_demo/preview and prints what changed
      ("Day 3 is now 9.2 mi ..."). The current plan is untouched.
  python revise.py trips/Emigrant_demo --accept-preview
      Makes the preview the plan (the old plan goes to history/).
  python revise.py trips/Emigrant_demo --camp 2="Buck Lakes"
      Applies a change straight away (the old plan goes to history/).
  python revise.py trips/Emigrant_demo --undo
      Puts back the plan before the last change.
  python revise.py trips/Emigrant_demo --show
      Lists every setting with its current value.

Any setting can be changed: use the named options below or --set NAME=VALUE.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from planner import cli
from planner.changes import compare
from planner.run import ROOT, run
from planner.settings import TripSettings

KEEP = ("weather.json",)


def load(folder):
    req = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    s = TripSettings.from_json(folder / "settings.json")
    trip = json.loads((folder / "trip.json").read_text(encoding="utf-8"))
    return req, s, trip


def next_version(folder):
    h = folder / "history"
    h.mkdir(exist_ok=True)
    n = 1 + max([int(p.name[1:]) for p in h.glob("v*") if p.name[1:].isdigit()] or [0])
    return h / f"v{n}"


def plan_files(folder):
    return [p for p in folder.iterdir() if p.name not in ("history", "preview", "lib")]


def archive(folder):
    dest = next_version(folder)
    dest.mkdir()
    for p in plan_files(folder):
        shutil.copy2(p, dest / p.name) if p.is_file() else shutil.copytree(p, dest / p.name)
    return dest


def replace_with(folder, src):
    """Copy a plan (a preview or a history version) into the trip folder."""
    for p in plan_files(folder):
        if p.name in KEEP and not (src / p.name).exists():
            continue
        p.unlink() if p.is_file() else shutil.rmtree(p)
    for p in src.iterdir():
        if p.name in ("history", "preview", "lib"):
            continue
        shutil.copy2(p, folder / p.name) if p.is_file() else shutil.copytree(p, folder / p.name)
    m = folder / "map.html"
    if m.exists() and src.parent != folder.parent:
        # the map points at the area's tiles by a relative path; fix it for the new folder depth
        req = json.loads((folder / "request.json").read_text(encoding="utf-8"))
        tiles = ROOT / "areas" / req["area"] / "tiles"
        old = Path(os.path.relpath(tiles, src.resolve())).as_posix()
        new = Path(os.path.relpath(tiles, folder.resolve())).as_posix()
        m.write_text(m.read_text(encoding="utf-8").replace(f"'{old}/", f"'{new}/"), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trip", help="the trip folder, e.g. trips/Emigrant_demo")
    ap.add_argument("--preview", action="store_true", help="plan the change in preview/ and show what changed")
    ap.add_argument("--accept-preview", action="store_true", help="make the preview the plan")
    ap.add_argument("--undo", action="store_true", help="go back to the plan before the last change")
    ap.add_argument("--show", action="store_true", help="list all settings and their values")
    ap.add_argument("--start", help="new start")
    ap.add_argument("--via", action="append", help="new list of stops (repeat; replaces the old list)")
    ap.add_argument("--add-via", action="append", default=[], help="add a stop at the end of the via list")
    ap.add_argument("--remove-via", action="append", default=[], help="remove a via stop by name")
    ap.add_argument("--end", help="new end")
    cli.add_flags(ap)
    a = ap.parse_args()
    folder = Path(a.trip)
    if not (folder / "trip.json").exists():
        raise SystemExit(f"No plan in {folder}. Make one with plan_trip.py first.")

    if a.show:
        print(TripSettings.from_json(folder / "settings.json").to_json())
        return
    if a.undo:
        h = sorted((folder / "history").glob("v*"), key=lambda p: int(p.name[1:]))
        if not h:
            raise SystemExit("Nothing to undo.")
        last = h[-1]
        replace_with(folder, last)
        shutil.rmtree(last)
        print(f"Back to the plan from before the last change ({last.name}).")
        return
    if a.accept_preview:
        pv = folder / "preview"
        if not (pv / "trip.json").exists():
            raise SystemExit("There is no preview to accept.")
        v = archive(folder)
        replace_with(folder, pv)
        shutil.rmtree(pv)
        print(f"The preview is now the plan. The old plan is in {v}.")
        print((folder / "changes.md").read_text(encoding="utf-8"))
        return

    req, s, old = load(folder)
    old_s = json.loads(s.to_json())
    old_req = dict(req)
    changed = cli.apply_flags(a, s)
    req = dict(req)
    if a.start:
        req["start"] = a.start
    if a.via is not None:
        req["via"] = a.via
    if a.add_via:
        req["via"] = list(req.get("via") or []) + a.add_via
    if a.remove_via:
        low = [x.lower() for x in a.remove_via]
        req["via"] = [v for v in req.get("via") or [] if v.lower() not in low]
    if a.end:
        req["end"] = a.end
    if not changed and req == old_req and not a.weather:
        raise SystemExit("No change given. See python revise.py --help, or --show for all settings.")

    out = folder / "preview" if a.preview else folder
    if a.preview:
        if out.exists():
            shutil.rmtree(out)
        out.mkdir()
        if (folder / "weather.json").exists():
            shutil.copy2(folder / "weather.json", out / "weather.json")
        if (folder / "lib").exists():
            shutil.copytree(folder / "lib", out / "lib")
    else:
        v = archive(folder)
        print(f"Saved the current plan in {v}.")
    new = run(req, s, out, fetch_weather=a.weather, online=a.online, log=lambda *x: None)
    md, sentences = compare(old, new, old_s, json.loads(s.to_json()), old_req, req)
    (out / "changes.md").write_text(md, encoding="utf-8")
    print(md)
    if a.preview:
        print(f"Preview map: {out / 'map.html'}\nTo keep it: python revise.py \"{folder}\" --accept-preview")


if __name__ == "__main__":
    sys.exit(main())
