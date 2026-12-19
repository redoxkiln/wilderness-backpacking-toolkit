"""Trip library: your past trips from GPX files, plus the trips planned here.

Reads GPX files from folders you choose (it only reads them, never changes them) and builds
library/library.json next to this project:
  - every track once (copies of the same recording in several files count once)
  - drives, bike rides and flights recognized by speed and hidden from the trip list
  - tracks grouped into trips: a Garmin makes a track for each day or each time it is
    switched on, so tracks on following days in the same place become one trip
  - trips named from the nearest known place, and renamed by you
  - waypoints attached to the trip they belong to, with a kind (camp, water, car, ...)
  - your moving pace from your own recordings
Your edits (names, notes, waypoint kinds) are kept when you import again.
Plain Python, no extra packages. The library folder is private to your computer (git-ignored).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import math
import re
import statistics
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "library"
# Folders inside a GPX folder that hold everyday workouts or health data, not trips.
# _Originals holds backup copies made while sorting files, so it is never read either.
SKIP_FOLDERS = {"workouts", "health", "_originals"}
M_PER_MI = 1609.344
FT_PER_M = 3.28084

# Named regions used when no place name is close (west, south, east, north).
REGIONS = [
    ("Emigrant Wilderness", -120.05, 38.05, -119.55, 38.40),
    ("Yosemite", -119.90, 37.45, -119.20, 38.05),
    ("Hoover Wilderness", -119.55, 38.00, -119.15, 38.40),
    ("Carson-Iceberg Wilderness", -120.05, 38.40, -119.55, 38.70),
    ("Mokelumne Wilderness", -120.20, 38.45, -119.85, 38.75),
    ("Desolation Wilderness", -120.30, 38.80, -120.00, 39.05),
    ("Lake Tahoe", -120.30, 38.80, -119.85, 39.35),
    ("Ansel Adams Wilderness", -119.45, 37.45, -119.00, 37.85),
    ("John Muir Wilderness", -119.30, 36.90, -118.30, 37.65),
    ("Kings Canyon", -118.95, 36.55, -118.30, 37.15),
    ("Sequoia", -118.90, 36.25, -118.25, 36.70),
    ("Golden Trout Wilderness", -118.60, 35.95, -118.05, 36.40),
    ("Eastern Sierra", -118.80, 36.30, -118.00, 38.10),
    ("Ventana Wilderness and Big Sur", -121.95, 35.80, -121.20, 36.50),
    ("Henry Coe", -121.65, 36.95, -121.20, 37.35),
    ("Santa Cruz Mountains", -122.45, 36.95, -121.80, 37.45),
    ("Marin", -122.90, 37.80, -122.40, 38.15),
    ("San Francisco Bay Area", -122.75, 37.15, -121.55, 38.20),
    ("Point Reyes", -123.05, 37.95, -122.75, 38.25),
    ("Lost Coast", -124.45, 39.95, -123.85, 40.45),
    ("Trinity Alps", -123.40, 40.70, -122.60, 41.35),
    ("Lassen", -121.70, 40.30, -121.20, 40.65),
    ("Death Valley", -117.70, 35.60, -116.30, 37.20),
    ("Anza-Borrego", -116.70, 32.60, -115.90, 33.45),
    ("Joshua Tree", -116.50, 33.65, -115.40, 34.15),
    ("Catalina Island", -118.65, 33.28, -118.28, 33.50),
    ("Havasupai and Havasu Falls", -112.85, 36.10, -112.55, 36.35),
    ("Grand Canyon", -113.50, 35.90, -111.60, 36.65),
    ("Zion", -113.30, 37.10, -112.80, 37.55),
    ("Paria Canyon and Vermilion Cliffs", -112.20, 36.80, -111.55, 37.40),
    ("Olympic", -124.75, 47.40, -123.00, 48.20),
    ("Mount Rainier", -122.00, 46.60, -121.40, 47.05),
    ("Redwood Coast", -124.30, 41.00, -123.80, 42.00),
    ("Kauai", -159.85, 21.85, -159.25, 22.30),
    ("Hawaii Island", -156.10, 18.85, -154.75, 20.30),
    ("Maui", -156.75, 20.55, -155.95, 21.05),
    ("Oahu", -158.35, 21.20, -157.60, 21.75),
]

KIND_WORDS = [
    ("car", r"\b(trail ?head|th|car|parking|lot)\b"),
    ("drop", r"\b(drop|drop-off|pack station|resupply)\b"),
    ("camp", r"\b(camp|camps|campsite|cg|campground|bivy)\b"),
    ("summit", r"\b(summit|peak|dome|mt\.?|mount|top)\b"),
    ("crux", r"\b(cliff|ford|crossing|ridge|chute|notch|saddle|pass|col|cairn|talus|scramble|crux|launch)\b"),
    ("water", r"\b(lake|lakes|spring|creek|ck|stream|water|pond|tarn|river|falls)\b"),
]
WAYPOINT_KINDS = ["camp", "water", "car", "drop", "crux", "summit", "other"]


def hav_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(min(1.0, h)))


def _t(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _local_date(d: datetime | None, lon: float):
    """Calendar date where the track was: UTC shifted by about the local solar offset."""
    if d is None:
        return None
    return (d + timedelta(hours=round(lon / 15))).date().isoformat()


def region_name(lat, lon):
    for name, w, s, e, n in REGIONS:
        if w <= lon <= e and s <= lat <= n:
            return name
    return f"{abs(lat):.2f}°{'N' if lat >= 0 else 'S'}, {abs(lon):.2f}°{'W' if lon < 0 else 'E'}"


def guess_kind(name: str, sym: str = ""):
    t = f"{name} {sym}".lower()
    for kind, pat in KIND_WORDS:
        if re.search(pat, t):
            return kind
    return "other"


# ---------------------------------------------------------------- GPX reading
def read_gpx(path: Path):
    """Tracks and waypoints from one GPX file. Tracks: dict(name, pts=[(lat, lon, ele_m|None, datetime|None)])."""
    root = ET.parse(path).getroot()
    tag = lambda e: e.tag.rsplit("}", 1)[-1]   # noqa: E731
    child = lambda e, n: next((c for c in e if tag(c) == n), None)   # noqa: E731
    text = lambda e, n: (child(e, n).text or "").strip() if child(e, n) is not None else ""   # noqa: E731

    def pt(p):
        ele = text(p, "ele")
        try:
            ele = float(ele) if ele else None
        except ValueError:
            ele = None
        return float(p.get("lat")), float(p.get("lon")), ele, _t(text(p, "time"))

    tracks, wpts = [], []
    for e in root:
        if tag(e) == "trk":
            pts = [pt(p) for seg in e if tag(seg) == "trkseg" for p in seg if tag(p) == "trkpt"]
            if len(pts) >= 2:
                tracks.append(dict(name=text(e, "name"), pts=pts))
        elif tag(e) == "rte":
            pts = [pt(p) for p in e if tag(p) == "rtept"]
            if len(pts) >= 2:
                tracks.append(dict(name=text(e, "name"), pts=pts, route=True))
        elif tag(e) == "wpt":
            la, lo, ele, tm = pt(e)
            wpts.append(dict(name=text(e, "name"), lat=la, lon=lo, ele=ele, time=tm, sym=text(e, "sym"),
                             note=text(e, "desc") or text(e, "cmt")))
    return tracks, wpts


def simplify(pts, tol_m=8.0):
    """Douglas-Peucker on (lat, lon, ...) points, in a local flat projection."""
    if len(pts) < 3:
        return list(pts)
    lat0 = math.radians(pts[0][0])
    xy = [(p[1] * 111320 * math.cos(lat0), p[0] * 110540) for p in pts]
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = xy[a], xy[b]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy or 1e-9
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            x, y = xy[i]
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
            d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
            if d > best:
                best, bi = d, i
        if best > tol_m:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def track_stats(pts):
    """Distance, climb, high point, moving time and speeds for one track."""
    dist = 0.0
    moving_s, moving_m, speeds = 0.0, 0.0, []
    for a, b in zip(pts, pts[1:]):
        d = hav_m(a[0], a[1], b[0], b[1])
        dt = (b[3] - a[3]).total_seconds() if a[3] and b[3] else None
        if dt is not None and ((dt > 0 and d / dt > 60) or (dt > 900 and d > 3000) or (dt <= 0 and d > 3000)):
            continue                                # GPS jump or a gap with the unit off: not walked
        dist += d
        if dt is not None:
            if dt > 0:
                v = d / dt
                speeds.append(v)
                if 0.25 < v < 60 and dt < 900:      # moving, not a gap or a GPS jump
                    moving_s += dt
                    moving_m += d
    eles = [p[2] for p in pts if p[2] is not None]
    gain = loss = 0.0
    if len(eles) > 2:
        k = 4
        sm = [sum(eles[max(0, i - k):i + k + 1]) / len(eles[max(0, i - k):i + k + 1]) for i in range(len(eles))]
        for a, b in zip(sm, sm[1:]):
            gain += max(0.0, b - a)
            loss += max(0.0, a - b)
    times = [p[3] for p in pts if p[3]]
    mph = (moving_m / M_PER_MI) / (moving_s / 3600) if moving_s > 300 else None
    recorded = len(times) >= 2 and (times[-1] - times[0]).total_seconds() >= 600
    fast = sorted(speeds)[int(0.9 * (len(speeds) - 1))] if len(speeds) > 10 else None
    return dict(mi=round(dist / M_PER_MI, 2), gain_ft=round(gain * FT_PER_M), loss_ft=round(loss * FT_PER_M),
                high_ft=round(max(eles) * FT_PER_M) if eles else None,
                moving_h=round(moving_s / 3600, 2) if moving_s else None, mph=round(mph, 2) if mph else None,
                fast_mph=round(fast * 2.23694, 1) if fast is not None else None,
                recorded=recorded,
                start=times[0].isoformat() if recorded else None, end=times[-1].isoformat() if recorded else None)


def activity(st):
    """hike, bike, drive or flight from a recording's speed; "route" for a line with no times
    (a plan, a download, a line drawn in BaseCamp or Explore)."""
    mph, fast = st.get("mph"), st.get("fast_mph")
    if not st.get("recorded"):
        sparse = st["mi"] > 5 and st.get("n", 100) < max(10, st["mi"] / 2)
        return "drive" if sparse or st["mi"] > 150 else "route"
    if mph is None:
        return "hike"
    if mph > 120 or (fast and fast > 180):
        return "flight"
    if mph > 12 or (fast and fast > 30):
        return "drive"
    if mph > 5.5:
        return "bike"
    if mph > 4.2:
        return "run"
    return "hike"


def track_id(pts):
    a, b = pts[0], pts[-1]
    key = (f"{a[3].isoformat() if a[3] else ''}|{b[3].isoformat() if b[3] else ''}|"
           f"{a[0]:.4f},{a[1]:.4f}|{b[0]:.4f},{b[1]:.4f}|{len(pts) if not a[3] else ''}")
    return "k" + hashlib.sha1(key.encode()).hexdigest()[:12]


def wpt_id(w):
    key = f"{w['name']}|{w['lat']:.5f},{w['lon']:.5f}"      # the same point saved in several files counts once
    return "w" + hashlib.sha1(key.encode()).hexdigest()[:12]


# ---------------------------------------------------------------- place names
class Places:
    """Named places from built areas (areas/*/names.csv) and planned trips' stops."""

    def __init__(self, root=ROOT):
        self.rows = []
        for f in sorted((root / "areas").glob("*/names.csv")):
            try:
                with open(f, encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        self.rows.append((r["name"], float(r["lat"]), float(r["lon"]), r.get("feature_class", "")))
            except (OSError, KeyError, ValueError):
                continue

    def nearest(self, lat, lon, max_m=2500, classes=("Lake", "Summit", "Gap", "Locale", "Flat", "Valley", "Spring")):
        best = None
        for name, la, lo, cls in self.rows:
            if classes and cls and cls not in classes:
                continue
            if abs(la - lat) > 0.05 or abs(lo - lon) > 0.06:
                continue
            d = hav_m(lat, lon, la, lo)
            if d <= max_m and (best is None or d < best[0]):
                best = (d, name)
        return best[1] if best else None


# ---------------------------------------------------------------- library file
def lib_path(lib_dir=None):
    return Path(lib_dir or LIB_DIR) / "library.json"


def fixes_path(lib_dir=None):
    """Your own trip corrections, kept in a small file of their own next to library.json."""
    return Path(lib_dir or LIB_DIR) / "trip_fixes.json"


def load(lib_dir=None):
    p = lib_path(lib_dir)
    if p.exists():
        lib = json.loads(p.read_text(encoding="utf-8"))
    else:
        lib = dict(version=1, sources=[], tracks={}, trips={}, waypoints={}, files={})
    f = fixes_path(lib_dir)
    try:
        lib["trip_edits"] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"groups": [], "ignored": []}
    except ValueError:
        lib["trip_edits"] = {"groups": [], "ignored": []}
    return lib


def save(lib, lib_dir=None):
    p = lib_path(lib_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    fixes = lib.get("trip_edits")
    f = fixes_path(lib_dir)
    if fixes is not None and (f.exists() or fixes.get("groups") or fixes.get("ignored")):
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(fixes, indent=1), encoding="utf-8")
        tmp.replace(f)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({k: v for k, v in lib.items() if k != "trip_edits"}, indent=1), encoding="utf-8")
    tmp.replace(p)


def geom_path(tid, lib_dir=None):
    return Path(lib_dir or LIB_DIR) / "tracks" / f"{tid}.json"


def import_folders(folders, lib_dir=None, root=ROOT, log=print):
    """Read every .gpx under the folders (read-only) and rebuild the trip grouping.
    Keeps your edits: trip names and notes, hidden flags, waypoint names, kinds and notes."""
    lib = load(lib_dir)
    for f in folders:
        f = str(Path(f))
        if f not in lib["sources"]:
            lib["sources"].append(f)
    places = Places(root)
    n_files = n_new = n_seen = 0
    present = set()          # files we can see now, in sources we can reach now
    reached = []
    for src in lib["sources"]:
        base = Path(src)
        if not base.exists():
            continue         # a drive or NAS that is not connected: keep what came from it
        reached.append(str(base))
        files = [base] if base.is_file() else sorted(f for f in set(base.rglob("*.gpx")) | set(base.rglob("*.GPX"))
                                                     if not SKIP_FOLDERS & {p.lower() for p in f.relative_to(base).parts[:-1]})
        present.update(str(f) for f in files)
        n_seen += len(files)
        for f in files:
            try:
                stt = f.stat()
            except OSError:
                continue
            sig = f"{stt.st_size}|{int(stt.st_mtime)}"
            if lib["files"].get(str(f)) == sig:
                continue
            try:
                tracks, wpts = read_gpx(f)
            except (ET.ParseError, OSError, ValueError) as e:
                log(f"  skipped {f.name}: {e}")
                continue
            n_files += 1
            for t in tracks:
                tid = track_id(t["pts"])
                if tid in lib["tracks"]:
                    lib["tracks"][tid].setdefault("files", [])
                    if str(f) not in lib["tracks"][tid]["files"]:
                        lib["tracks"][tid]["files"].append(str(f))
                    continue
                st = track_stats(t["pts"])
                lats = [p[0] for p in t["pts"]]
                lons = [p[1] for p in t["pts"]]
                rec = dict(name=t["name"], files=[str(f)], route=bool(t.get("route")), n=len(t["pts"]), **st,
                           bbox=[min(lons), min(lats), max(lons), max(lats)],
                           lat=statistics.fmean(lats), lon=statistics.fmean(lons))
                rec["kind"] = activity(rec)
                rec["date"] = _local_date(_t(rec["start"]), rec["lon"]) if rec["start"] else None
                rec["end_date"] = _local_date(_t(rec["end"]), rec["lon"]) if rec["end"] else None
                lib["tracks"][tid] = rec
                g = geom_path(tid, lib_dir)
                g.parent.mkdir(parents=True, exist_ok=True)
                tol = 8.0 if rec["kind"] == "hike" else 60.0
                g.write_text(json.dumps([[round(p[0], 6), round(p[1], 6), round(p[2] * FT_PER_M) if p[2] is not None else None]
                                         for p in simplify(t["pts"], tol)]), encoding="utf-8")
                n_new += 1
            for w in wpts:
                wid = wpt_id(w)
                if wid in lib["waypoints"]:
                    continue
                name = w["name"]
                if not name or re.fullmatch(r"\d{1,4}", name):
                    near = places.nearest(w["lat"], w["lon"], max_m=800, classes=None)
                    name = (f"{near} ({name})" if near else name) or "Waypoint"
                lib["waypoints"][wid] = dict(name=name, orig=w["name"], lat=w["lat"], lon=w["lon"],
                                             ele_ft=round(w["ele"] * FT_PER_M) if w["ele"] is not None else None,
                                             time=w["time"].isoformat() if w["time"] else None,
                                             date=_local_date(w["time"], w["lon"]), sym=w["sym"],
                                             kind=guess_kind(w["name"], w["sym"]), note=w["note"], file=str(f))
            lib["files"][str(f)] = sig
    # Forget tracks whose files were deleted, moved away or are in a skipped folder (only for
    # sources we could reach, so an unplugged drive never empties the library).
    def gone(f):
        return any(f == r or f.startswith(r.rstrip("\\/") + os.sep) for r in reached) and f not in present
    for tid in list(lib["tracks"]):
        t = lib["tracks"][tid]
        t["files"] = [f for f in t.get("files", []) if not gone(f)]
        if not t["files"]:
            del lib["tracks"][tid]
    lib["files"] = {f: v for f, v in lib["files"].items() if not gone(f)}
    group_trips(lib, places)
    lib["pace"] = pace_summary(lib)
    save(lib, lib_dir)
    shown = [t for t in lib["trips"].values() if not t.get("auto_hidden")]
    n_routes = sum(1 for t in shown if t.get("type") == "route")
    total = f"Your library has {len(shown) - n_routes} trips and {n_routes} saved routes."
    if n_seen == 0:
        log(f"No .gpx files found in these folders. {total}")
    elif n_files == 0:
        log(f"Nothing new: all {n_seen} .gpx files here are already in your library. {total}")
    else:
        log(f"Read {n_files} new or changed file(s) of {n_seen}: {n_new} new track(s). {total}")
    return lib


def _span_h(t):
    return (datetime.fromisoformat(t["end"]) - datetime.fromisoformat(t["start"])).total_seconds() / 3600


def group_trips(lib, places=None):
    """Tracks on following days within ~40 km of each other make one trip. Keeps your edits by trip id."""
    places = places or Places()
    old = lib.get("trips", {})
    edits = {k: {f: v[f] for f in ("name", "notes", "hidden", "status", "type") if f in v and v.get("edited", {}).get(f)}
             for k, v in old.items()}
    # Your own corrections (made in the Trip Journal): tracks you joined into one trip, and
    # tracks you said are not a trip at all (a GPS left on at home, a test). They win over
    # the automatic grouping and survive every re-import.
    te = lib.setdefault("trip_edits", {"groups": [], "ignored": []})
    ignored = set(te.get("ignored", []))
    groups = [[k for k in g if k in lib["tracks"] and k not in ignored] for g in te.get("groups", [])]
    grouped = {k for g in groups for k in g}
    tracks = sorted(((k, t) for k, t in lib["tracks"].items()), key=lambda kv: (kv[1]["date"] or "9999", kv[1]["start"] or ""))
    # A trip file can hold one day merged from two GPS tracks that are also imported on
    # their own. Count that time once: skip a hike that falls inside another hike's time span.
    hikes = [(k, t) for k, t in tracks if t["kind"] == "hike" and t.get("start") and t.get("end")]
    inside = set()
    for k, t in hikes:
        for k2, t2 in hikes:
            # A long "current track" recording can span months with only a few points; it
            # holds no copy of this hike, so it only counts if it covers about as much ground.
            if k2 != k and k2 not in inside and t2["start"] <= t["start"] and t["end"] <= t2["end"] \
                    and t2["mi"] >= 0.8 * t["mi"] and _span_h(t2) <= max(48, 3 * _span_h(t)) \
                    and ((t2["start"], t2["end"]) != (t["start"], t["end"]) or k < k2):
                inside.add(k)
                break
    # The same hike recorded twice (a watch and a GPS): about the same hours in the same place.
    # Keep the denser recording (more points an hour follows the trail more closely). A long
    # recording never replaces a shorter one inside it, so no day of a trip is lost.
    for i, (k, t) in enumerate(hikes):
        for k2, t2 in hikes[i + 1:]:
            if t2["start"] > t["end"]:
                break
            if k in inside or k2 in inside:
                continue
            both = (min(_t(t["end"]), _t(t2["end"])) - max(_t(t["start"]), _t(t2["start"]))).total_seconds() / 3600
            short, long_ = sorted((_span_h(t), _span_h(t2)))
            if short > 0 and long_ <= 2 * short and both >= 0.6 * short \
                    and hav_m(t["lat"], t["lon"], t2["lat"], t2["lon"]) < 3000:
                dense = lambda x: (x["n"] / max(_span_h(x), 0.1), x["mi"])   # noqa: E731
                inside.add(k2 if dense(t) >= dense(t2) else k)
    for k, t in lib["tracks"].items():
        t["dup"] = k in inside
    trips = []
    for tid, t in tracks:
        if t["kind"] != "hike" or tid in inside or tid in ignored or tid in grouped:
            continue
        cur = trips[-1] if trips else None
        if cur and t["date"] and cur["end_date"]:
            gap = (datetime.fromisoformat(t["date"]) - datetime.fromisoformat(cur["end_date"])).days
            km = hav_m(t["lat"], t["lon"], cur["lat"], cur["lon"]) / 1000
            # same or next day nearby (or inside a longer recording), or a layover day with nothing recorded
            if (gap <= 1 and km < 40) or (gap == 2 and km < 15):
                cur["tracks"].append(tid)
                cur["end_date"] = max(cur["end_date"], t["end_date"] or t["date"])
                continue
        trips.append(dict(tracks=[tid], date=t["date"], end_date=t["end_date"] or t["date"], lat=t["lat"], lon=t["lon"]))
    for g in groups:
        if not g:
            continue
        g.sort(key=lambda k: (lib["tracks"][k]["date"] or "9999", lib["tracks"][k]["start"] or ""))
        ts = [lib["tracks"][k] for k in g]
        dated = [t for t in ts if t["date"]]
        trips.append(dict(tracks=g, date=dated[0]["date"] if dated else None, custom=True,
                          end_date=max((t["end_date"] or t["date"]) for t in dated) if dated else None,
                          lat=ts[0]["lat"], lon=ts[0]["lon"], route=not dated))
    # saved routes (no times): one item per file, so a downloaded trail map or a file of
    # route options is one entry, not one per line
    by_file = {}
    for tid, t in tracks:
        if t["kind"] == "route" and tid not in ignored and tid not in grouped:
            by_file.setdefault((t.get("files") or [""])[0], []).append(tid)
    for f, tids in by_file.items():
        ts = [lib["tracks"][k] for k in tids]
        trips.append(dict(tracks=tids, date=None, end_date=None, route=True, file_name=re.split(r"[\\/]", f)[-1].rsplit(".", 1)[0] if f else "",
                          lat=statistics.fmean(t["lat"] for t in ts), lon=statistics.fmean(t["lon"] for t in ts)))
    out = {}
    for tr in trips:
        ts = [lib["tracks"][k] for k in tr["tracks"]]
        key = "t" + hashlib.sha1("|".join(sorted(tr["tracks"])).encode()).hexdigest()[:10]
        # a trip keeps its id (and your edits) if it shares its first track with an older trip
        for k, v in old.items():
            if v.get("tracks") and v["tracks"][0] == tr["tracks"][0]:
                key = k
                break
        days = sorted({t["date"] for t in ts if t["date"]})
        lat = statistics.fmean(t["lat"] for t in ts)
        lon = statistics.fmean(t["lon"] for t in ts)
        mi = sum(t["mi"] for t in ts)
        region = region_name(lat, lon)
        place = None
        if places.rows:
            # the furthest-out named lake or peak is usually what the trip was about
            far = max(ts, key=lambda t: t["mi"])
            place = places.nearest(far["lat"], far["lon"], max_m=3000)
        when = datetime.fromisoformat(days[0]).strftime("%b %Y") if days else ""
        auto = f"{place or region}, {when}".strip(", ")
        if tr.get("route") and len(ts) > 1 and tr.get("file_name"):
            auto = f"{tr['file_name']} ({len(ts)} lines)"
        elif tr.get("route"):
            nm = ts[0]["name"]
            if nm and not re.fullmatch(r".*\(-?\d+\)|!?Track.*|Route.*|\d+|!?\d\d-[A-Z]{3}-\d\d.*|(Day \d+\W*)?[\d\W]+", nm):
                auto = nm
            elif re.search(r"[A-Za-z]{3}", tr.get("file_name") or ""):
                auto = tr["file_name"]          # the file says what it is better than "Day 1 - 2012-09-28"
            else:
                auto = f"{place or region} (saved route)"
        n_days = (datetime.fromisoformat(days[-1]) - datetime.fromisoformat(days[0])).days + 1 if days else 1
        bb = [min(t["bbox"][0] for t in ts), min(t["bbox"][1] for t in ts), max(t["bbox"][2] for t in ts), max(t["bbox"][3] for t in ts)]
        moving = sum(t["moving_h"] or 0 for t in ts)
        rec = dict(name=auto, auto_name=auto, region=region, status="done", tracks=tr["tracks"], start=days[0] if days else None,
                   end=days[-1] if days else None, days=n_days, hiking_days=len(days) or 1, mi=round(mi, 1),
                   gain_ft=sum(t["gain_ft"] for t in ts), high_ft=max((t["high_ft"] or 0) for t in ts) or None,
                   moving_h=round(moving, 1) or None, mph=round(sum(t["mi"] for t in ts if t["moving_h"]) / moving, 2) if moving > 0.3 else None,
                   type="route" if tr.get("route") else "backpack" if n_days >= 2 else "day hike", bbox=bb, lat=lat, lon=lon, notes="", edited={},
                   auto_hidden=mi < 0.3)
        rec.update(edits.get(key, {}))
        rec["edited"] = old.get(key, {}).get("edited", {})
        out[key] = rec
    lib["trips"] = out
    attach_waypoints(lib)


def attach_waypoints(lib):
    """A waypoint belongs to the trip it was marked on (by date), else to the trip whose tracks pass closest (within 1 km)."""
    by_date = {}
    for k, tr in lib["trips"].items():
        if tr["start"]:
            d0 = datetime.fromisoformat(tr["start"])
            d1 = datetime.fromisoformat(tr["end"])
            d = d0 - timedelta(days=1)
            while d <= d1 + timedelta(days=1):
                by_date.setdefault(d.date().isoformat(), []).append(k)
                d += timedelta(days=1)
    for tr in lib["trips"].values():
        tr["waypoints"] = []
    for wid, w in lib["waypoints"].items():
        cands = by_date.get(w["date"] or "", [])
        best = None
        pool = cands or [k for k, tr in lib["trips"].items()
                         if tr["bbox"][0] - 0.02 <= w["lon"] <= tr["bbox"][2] + 0.02 and tr["bbox"][1] - 0.02 <= w["lat"] <= tr["bbox"][3] + 0.02]
        for k in pool:
            tr = lib["trips"][k]
            d = hav_m(w["lat"], w["lon"], tr["lat"], tr["lon"])
            if best is None or d < best[0] or (d < best[0] + 2000 and (tr["start"] or "") > (lib["trips"][best[1]]["start"] or "")):
                best = (d, k)
        if best and (cands or best[0] < 60000):
            w["trip"] = best[1]
            lib["trips"][best[1]]["waypoints"].append(wid)
        else:
            w["trip"] = None


def pace_summary(lib):
    """Your moving pace on hikes, overall and for recent years, from tracks with times."""
    hikes = [t for t in lib["tracks"].values() if t["kind"] == "hike" and not t.get("dup") and t["mph"] and (t["moving_h"] or 0) > 0.5]
    if not hikes:
        return None
    def summ(ts):
        if not ts:
            return None
        mph = sorted(t["mph"] for t in ts)
        return dict(n=len(ts), median_mph=round(statistics.median(mph), 2),
                    slow_mph=round(mph[int(0.2 * (len(mph) - 1))], 2), fast_mph=round(mph[int(0.8 * (len(mph) - 1))], 2))
    recent = [t for t in hikes if (t["date"] or "") >= "2020"]
    multi = [lib["tracks"][k] for tr in lib["trips"].values() if tr["type"] == "backpack" for k in tr["tracks"]
             if lib["tracks"][k] in hikes]
    per_day = [tr["mi"] / (tr.get("hiking_days") or tr["days"]) for tr in lib["trips"].values() if tr["type"] == "backpack" and not tr.get("auto_hidden")]
    return dict(all=summ(hikes), since_2020=summ(recent), backpacking=summ(multi),
                backpack_mi_per_day=round(statistics.median(per_day), 1) if per_day else None)


# ---------------------------------------------------------------- planned trips
def planned_trips(root=ROOT):
    """Trips made by the route planner (trips/<name>/trip.json)."""
    out = {}
    for f in sorted((root / "trips").glob("*/trip.json")):
        try:
            t = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        days = t.get("days") or []
        tot = t.get("totals") or {}
        key = "p-" + f.parent.name
        dates = [d.get("date") for d in days if d.get("date")]
        region = t.get("area")
        try:
            region = json.loads((root / "areas" / f"{t.get('area')}.json").read_text(encoding="utf-8")).get("region") or region
        except (OSError, ValueError):
            pass
        out[key] = dict(name=t.get("title") or f.parent.name, status="planned", type="plan", folder=f.parent.name,
                        area=t.get("area"), region=region, days=len(days),
                        mi=round(sum(d.get("miles", 0) for d in days), 1) or tot.get("miles"),
                        gain_ft=round(sum(d.get("gain_ft", 0) for d in days)), high_ft=round(max((d.get("high_ft") or 0) for d in days)) if days else None,
                        start=dates[0] if dates else None, end=dates[-1] if dates else None,
                        has_map=(f.parent / "map.html").exists())
    return out


def planned_geojson(folder, root=ROOT):
    p = root / "trips" / folder / "trip.geojson"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
