"""Trip library and map app checks. Plain Python, no extra packages, no internet:
    python tests/test_library.py"""
import json
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner import library  # noqa: E402


def gpx(tracks=(), wpts=()):
    out = ['<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">']
    for w in wpts:
        out.append(f'<wpt lat="{w[1]}" lon="{w[2]}"><name>{w[0]}</name>' + (f'<time>{w[3]}</time>' if len(w) > 3 else '') + '</wpt>')
    for name, pts in tracks:
        out.append(f"<trk><name>{name}</name><trkseg>")
        for lat, lon, ele, t in pts:
            out.append(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{ele}</ele>' + (f"<time>{t.isoformat().replace('+00:00', 'Z')}</time>" if t else "") + "</trkpt>")
        out.append("</trkseg></trk>")
    out.append("</gpx>")
    return "\n".join(out)


def walk(lat, lon, start, mph=1.8, minutes=180, heading=(1, 0.3), climb_ft_per_min=8):
    """A recording: one point a minute at the given pace."""
    pts, step = [], mph * 1609.344 / 60 / 111000
    for i in range(minutes):
        pts.append((lat + heading[0] * step * i, lon + heading[1] * step * i, 2500 + i * climb_ft_per_min / 3.28, start + timedelta(minutes=i)))
    return pts


def make_library(tmp: Path):
    src = tmp / "gps"
    (src / "old").mkdir(parents=True)
    d1 = datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc)
    day1 = walk(38.17, -119.70, d1)
    day2 = walk(38.20, -119.68, d1 + timedelta(days=1))
    day4 = walk(38.21, -119.69, d1 + timedelta(days=3))          # layover on day 3, same place
    drive = walk(37.3, -122.0, d1 - timedelta(days=1), mph=45, minutes=120)
    day_hike = walk(37.2, -122.1, datetime(2025, 2, 9, 18, 0, tzinfo=timezone.utc), mph=2.0, minutes=150)
    route = [(36.5 + i * 0.001, -118.3, 3000, None) for i in range(60)]
    (src / "trip.gpx").write_text(gpx([("Day 1", day1), ("Day 2", day2), ("Day 4", day4), ("Drive home", drive)],
                                      [("Pingree Lake camp", 38.19, -119.69, "2026-07-17T02:00:00Z"), ("017", 38.205, -119.685),
                                       ("Trailhead / car", 38.17, -119.70, "2026-07-16T15:50:00Z")]), encoding="utf-8")
    # the same day 1 recording again in another file (an Explore export and a BaseCamp export)
    (src / "old" / "copy.gpx").write_text(gpx([("Kenneth Irvine (-12)", day1)]), encoding="utf-8")
    (src / "old" / "hike.gpx").write_text(gpx([("Track_09-FEB-25", day_hike)]), encoding="utf-8")
    (src / "old" / "plan.gpx").write_text(gpx([("Kearsarge loop plan", route)]), encoding="utf-8")
    # day 2 as the GPS saved it, in two parts; trip.gpx has them merged into one track
    h = len(day2) // 2
    (src / "old" / "parts.gpx").write_text(gpx([("Track_ 4", day2[:h]), ("Track_ 3", day2[h:])]), encoding="utf-8")
    (src / "old" / "broken.gpx").write_text("<gpx><trk>", encoding="utf-8")
    return src


def test_import_and_grouping():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        lib = library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)  # no names.csv: region names
        kinds = sorted(tr["kind"] for tr in lib["tracks"].values())
        assert kinds == ["drive"] + ["hike"] * 6 + ["route"], kinds     # day 1 counted once
        trips = {k: v for k, v in lib["trips"].items() if not v["auto_hidden"]}
        types = sorted(v["type"] for v in trips.values())
        assert types == ["backpack", "day hike", "route"], types
        bp = next(v for v in trips.values() if v["type"] == "backpack")
        assert bp["days"] == 4 and bp["start"] == "2026-07-16" and bp["end"] == "2026-07-19", bp
        assert bp["name"] == "Emigrant Wilderness, Jul 2026", bp["name"]
        assert 1.6 < bp["mph"] < 2.0, bp["mph"]
        names = sorted(lib["waypoints"][w]["name"] for w in bp["waypoints"])
        assert names == ["017", "Pingree Lake camp", "Trailhead / car"], names
        kinds = {lib["waypoints"][w]["name"]: lib["waypoints"][w]["kind"] for w in bp["waypoints"]}
        assert kinds["Pingree Lake camp"] == "camp" and kinds["Trailhead / car"] == "car", kinds
        route = next(v for v in trips.values() if v["type"] == "route")
        assert route["name"] == "Kearsarge loop plan" and route["start"] is None
        assert lib["pace"]["all"]["n"] == 4 and 1.7 < lib["pace"]["all"]["median_mph"] < 2.1, lib["pace"]
        # source files are only read
        assert (src / "old" / "copy.gpx").read_text(encoding="utf-8").startswith("<?xml")


def test_edits_survive_reimport():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        lib = library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)  # no names.csv: region names
        key = next(k for k, v in lib["trips"].items() if v["type"] == "backpack")
        lib["trips"][key].update(name="Lewis Lakes loop", notes="Too hot", edited={"name": True, "notes": True})
        wid = lib["trips"][key]["waypoints"][0]
        lib["waypoints"][wid]["note"] = "good swim"
        library.save(lib, tmp / "lib")
        d = datetime(2026, 8, 1, 16, 0, tzinfo=timezone.utc)
        (src / "new.gpx").write_text(gpx([("Aug", walk(38.3, -119.6, d))]), encoding="utf-8")
        lib = library.import_folders([], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        assert lib["trips"][key]["name"] == "Lewis Lakes loop" and lib["trips"][key]["notes"] == "Too hot"
        assert lib["waypoints"][wid]["note"] == "good swim"
        assert sum(1 for v in lib["trips"].values() if v["start"] == "2026-08-01") == 1


def test_long_recording_does_not_hide_trips():
    """A watch "current track" left on for months (few points) must not swallow the hikes inside it."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        d0 = datetime(2026, 3, 1, 18, 0, tzinfo=timezone.utc)
        long_rec = [(37.0 + i * 1e-4, -122.0, 100, d0 + timedelta(days=i * 20)) for i in range(10)]
        (src / "old" / "long.gpx").write_text(gpx([("Current Activity", long_rec)]), encoding="utf-8")
        lib = library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        bp = [v for v in lib["trips"].values() if v["type"] == "backpack"]
        assert len(bp) == 1 and bp[0]["days"] == 4, [(v["name"], v["days"]) for v in lib["trips"].values()]


def test_workouts_are_not_trips():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        (src / "Workouts" / "Kayak polo").mkdir(parents=True)
        d = datetime(2026, 9, 1, 16, 0, tzinfo=timezone.utc)
        (src / "Workouts" / "Kayak polo" / "polo.gpx").write_text(gpx([("Polo", walk(37.0, -122.0, d))]), encoding="utf-8")
        lib = library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        assert not any(v["start"] == "2026-09-01" for v in lib["trips"].values())


def test_watch_and_gps_copies_count_once():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        d1 = datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc)
        watch = walk(38.1702, -119.7003, d1 - timedelta(minutes=7), minutes=190)   # started a bit earlier, a few meters off
        (src / "watch.gpx").write_text(gpx([("Watch hike", watch)]), encoding="utf-8")
        (src / "_Originals").mkdir()
        (src / "_Originals" / "old.gpx").write_text(gpx([("Old copy", walk(38.3, -119.5, d1 + timedelta(days=2)))]), encoding="utf-8")
        library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        (src / "_Originals").rename(src / "Backup")          # read once as a normal folder...
        library.import_folders([], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        (src / "Backup").rename(src / "_Originals")          # ...then it becomes a backup folder again: forgotten
        lib = library.import_folders([], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        assert not any("Backup" in f or "_Originals" in f for t in lib["tracks"].values() for f in t["files"])
        bp = [v for v in lib["trips"].values() if v["type"] == "backpack"]
        assert len(bp) == 1 and len(bp[0]["tracks"]) == 3, [(v["name"], len(v["tracks"])) for v in bp]
        assert 15 < bp[0]["mi"] < 17.5, bp[0]["mi"]   # three days of 5.4 mi, the watch copy not added on top
        # a GPS left recording for three days does not swallow a day's own track inside it
        d9 = datetime(2026, 9, 1, 16, 0, tzinfo=timezone.utc)
        long_rec = [(38.5 + i * 1e-4, -119.5, 2500, d9 + timedelta(minutes=10 * i)) for i in range(430)]
        day = walk(38.51, -119.5, d9 + timedelta(days=1), minutes=120)
        (src / "sep.gpx").write_text(gpx([("3 days", long_rec), ("Day 2", day)]), encoding="utf-8")
        lib = library.import_folders([], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        sep = [v for v in lib["trips"].values() if (v["start"] or "").startswith("2026-09")]
        assert len(sep) == 1 and len(sep[0]["tracks"]) == 2, [(v["name"], v["tracks"]) for v in sep]


def test_simplify_keeps_shape():
    pts = [(38 + i * 1e-4, -119 + (i % 2) * 1e-6, 0, None) for i in range(500)]
    s = library.simplify(pts, 8)
    assert len(s) == 2 and s[0] == pts[0] and s[-1] == pts[-1]


def test_app_server():
    import planner_app
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = make_library(tmp)
        old = library.LIB_DIR
        library.LIB_DIR = tmp / "lib"
        try:
            library.import_folders([src], root=tmp, log=lambda *_: None)
            srv = planner_app.ThreadingHTTPServer(("127.0.0.1", 0), planner_app.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{srv.server_address[1]}"

            def get(p):
                with urllib.request.urlopen(base + p) as r:
                    return r.status, r.read()

            def post(p, body, origin=None):
                rq = urllib.request.Request(base + p, data=json.dumps(body).encode(), method="POST",
                                            headers={"Content-Type": "application/json", **({"Origin": origin} if origin else {})})
                try:
                    with urllib.request.urlopen(rq) as r:
                        return r.status, json.loads(r.read())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read())

            st, html = get("/")
            assert st == 200 and b"initBasemaps" in html and b"Import GPX" in html
            j = json.loads(get("/api/library")[1])
            bp = next(x for x in j["trips"] if x["type"] == "backpack")
            d = json.loads(get("/api/trip/" + bp["id"])[1])
            assert len(d["days_list"]) == 4 and sum(1 for x in d["days_list"] if x.get("rest")) == 1 and d["geojson"]["features"] and d["waypoints"]
            assert post("/api/trip/" + bp["id"], {"name": "Renamed"})[0] == 200
            assert json.loads(get("/api/trip/" + bp["id"])[1])["name"] == "Renamed"
            w = d["waypoints"][0]["id"]
            assert post("/api/waypoint/" + w, {"kind": "water", "note": "filter here"})[0] == 200
            assert post("/api/waypoint/" + w, {"kind": "nonsense"})[0] == 200
            assert library.load()["waypoints"][w]["kind"] == "water"
            assert post("/api/import", {"folders": [str(tmp / "nope")]})[0] == 400
            assert post("/api/trip/" + bp["id"], {"name": "x"}, origin="https://evil.example")[0] == 403
            for bad in ("/app/../../planner_app.py", "/vendor/..%2f..%2fplanner_app.py"):
                try:
                    st, _ = get(bad)
                except urllib.error.HTTPError as e:
                    st = e.code
                assert st == 404, bad
            port = srv.server_address[1]
            assert planner_app.already_running(port)
            assert json.loads(get("/manifest.json")[1])["name"] == "Route Planner"
            assert post("/api/quit", {}, origin="https://evil.example")[0] == 403
            assert post("/api/quit", {})[0] == 200
            time.sleep(0.5)
            assert not planner_app.already_running(port)
        finally:
            library.LIB_DIR = old


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
