"""Trip Journal checks. Plain Python, no extra packages, no internet:
    python tests/test_journal.py
Uses the route planner's library code from ../sierra-route-planner."""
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

from journal import analysis as A  # noqa: E402
from journal import places  # noqa: E402
from journal.store import Store  # noqa: E402

library = places.library_module()


def walk(lat, lon, start, mph=1.8, minutes=240, heading=(1, 0.3), climb_ft_per_min=6, every_s=20):
    pts, n = [], minutes * 60 // every_s
    step = mph * 1609.344 / 3600 * every_s / 111000
    for i in range(n):
        pts.append((lat + heading[0] * step * i, lon + heading[1] * step * i, 2500 + i * every_s / 60 * climb_ft_per_min / 3.28,
                    start + timedelta(seconds=i * every_s)))
    return pts


def gpx(tracks):
    out = ['<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">']
    for name, pts in tracks:
        out.append(f"<trk><name>{name}</name><trkseg>")
        for lat, lon, ele, t in pts:
            out.append(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{ele:.1f}</ele><time>{t.isoformat().replace("+00:00", "Z")}</time></trkpt>')
        out.append("</trkseg></trk>")
    out.append("</gpx>")
    return "\n".join(out)


def to_pts(raw):
    return [(p[3].timestamp(), p[0], p[1], p[2]) for p in raw]


D1 = datetime(2026, 7, 16, 16, 0, tzinfo=timezone.utc)     # 9 AM in California (summer time)


def test_cleanup_and_days():
    day1 = walk(38.17, -119.70, D1)
    day2 = walk(38.20, -119.68, D1 + timedelta(days=1))
    day4 = walk(38.215, -119.69, D1 + timedelta(days=3), climb_ft_per_min=-6)  # nothing recorded on day 3
    # a GPS jump in the middle of day 2, and the drive home at the end of day 4
    j = len(day2) // 2
    lat, lon, ele, t = day2[j]
    day2[j] = (lat + 0.01, lon, ele, t)
    last = day4[-1]
    drive = [(last[0] + 0.004 * i, last[1] + 0.004 * i, 2000, last[3] + timedelta(seconds=30 * i)) for i in range(1, 60)]
    pts = to_pts(day1 + day2 + day4 + drive)
    res = A.analyze(pts)
    fixes = {f["id"]: f for f in res["fixes"]}
    assert fixes["drives"]["n"] >= 55 and fixes["jumps"]["n"] == 1, fixes
    assert [d["date"] for d in res["days"]] == ["2026-07-16", "2026-07-17", "2026-07-19"], [d["date"] for d in res["days"]]
    assert res["missing"] and res["missing"][0]["date"] == "2026-07-18", res["missing"]
    for d in res["days"]:
        assert 6.6 < d["mi"] < 7.8, d["mi"]          # 4 hours at 1.8 mph, no drive, no jump
        assert d["start"] == "9:00 AM", d["start"]   # local summer time
    assert res["total"]["days"] == 4
    assert any("No track for July 18" in s for s in res["insights"]), res["insights"]
    # undoing a fix brings the points back
    res2 = A.analyze(pts, off=["drives"])
    assert len(res2["days"][-1]["line"]) > len(res["days"][-1]["line"]) + 40


def test_long_trip_keeps_its_ends():
    pts = []
    for d in range(14):   # a through-hike, about 11 miles a day heading south
        pts += walk(37.9 - d * 0.17, -119.3, D1 + timedelta(days=d), minutes=360, heading=(-1, 0))
    res = A.analyze(to_pts(pts))
    assert len(res["days"]) == 14 and not [f for f in res["fixes"] if f["id"] == "strays"], res["fixes"]


def test_breaks_and_pace():
    a = walk(38.17, -119.70, D1, minutes=60, climb_ft_per_min=0)
    stop_t = a[-1][3]
    rest = [(a[-1][0] + 0.00001 * (i % 3), a[-1][1], a[-1][2], stop_t + timedelta(seconds=20 * i)) for i in range(1, 135)]  # 45 min
    b = walk(a[-1][0], a[-1][1], rest[-1][3] + timedelta(seconds=20), minutes=60, climb_ft_per_min=0)
    res = A.analyze(to_pts(a + rest + b))
    d = res["days"][0]
    assert len(d["breaks"]) == 1 and 43 <= d["breaks"][0]["min"] <= 47, d["breaks"]
    assert 1.9 < d["moving_h"] < 2.1, d["moving_h"]
    # 1.8 mph on the flat is 2.9 km/h; your usual flat speed is 3.71 km/h, so about 78%
    assert 70 <= d["pace_pct"] <= 85, d["pace_pct"]


def test_clock_offsets():
    t = datetime(2026, 1, 10, 20, 0, tzinfo=timezone.utc).timestamp()
    assert A.utc_offset_h(t, 37.5, -119.5) == -8
    assert A.utc_offset_h(datetime(2026, 7, 10, tzinfo=timezone.utc).timestamp(), 37.5, -119.5) == -7
    assert A.utc_offset_h(datetime(2026, 7, 10, tzinfo=timezone.utc).timestamp(), 36.2, -112.7) == -7   # Arizona: no summer time


def make_world(tmp: Path):
    src = tmp / "gps"
    src.mkdir()
    day1 = walk(38.17, -119.70, D1)
    day2 = walk(38.20, -119.68, D1 + timedelta(days=1))
    (src / "2026-07-16_Emigrant.gpx").write_text(gpx([("Day 1", day1), ("Day 2", day2)]), encoding="utf-8")
    lib = library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
    tid = next(k for k, v in lib["trips"].items() if v["type"] == "backpack")
    return tid


def test_store_and_page():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        import journal_app
        tid = make_world(tmp)
        J = journal_app.Journal(tmp / "data", tmp / "lib")
        trip = J.lib()["trips"][tid]
        J.store.update(tid, trip, dict(story="We saw a bear. <b>not bold</b>", title="Bear trip"))
        assert J.store.get(tid, trip)["story"].startswith("We saw a bear")
        # the planner renumbers the trip: the story is still found by its tracks
        assert J.store.folder("tSOMETHINGELSE", trip) == J.store.folder(tid, trip)
        p = J.make_page(tid)
        html = p.read_text(encoding="utf-8")
        assert "Bear trip" in html and "&lt;b&gt;not bold&lt;/b&gt;" in html and "<svg" in html
        assert "Bear trip" in (tmp / "data" / "Start here.html").read_text(encoding="utf-8")
        g = J.group([tid])
        assert g["rows"][0]["total"]["days"] == 2
        # GPX files are only read
        assert (tmp / "gps" / "2026-07-16_Emigrant.gpx").read_text(encoding="utf-8").startswith("<?xml")


def test_fixing_trips():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        import journal_app
        src = tmp / "gps"
        src.mkdir()
        # a 3-night trip recorded as two files with a gap (looks like two trips), and a GPS left on at home
        a1 = walk(38.17, -119.70, D1)
        a2 = walk(38.20, -119.68, D1 + timedelta(days=1))
        b1 = walk(38.25, -119.66, D1 + timedelta(days=4))
        home = walk(37.30, -122.00, D1 + timedelta(days=10), mph=0.8, minutes=60)
        (src / "part1.gpx").write_text(gpx([("Day 1", a1), ("Day 2", a2)]), encoding="utf-8")
        (src / "part2.gpx").write_text(gpx([("Day 5", b1)]), encoding="utf-8")
        (src / "home.gpx").write_text(gpx([("zigzag", home)]), encoding="utf-8")
        library.import_folders([src], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        J = journal_app.Journal(tmp / "data", tmp / "lib")
        ids = {t["start"]: t["id"] for t in J.trip_list()}
        assert sorted(ids) == ["2026-07-16", "2026-07-20", "2026-07-26"], ids
        J.store.update(ids["2026-07-20"], J.lib()["trips"][ids["2026-07-20"]], dict(story="Second half."))
        J.store.update(ids["2026-07-16"], J.lib()["trips"][ids["2026-07-16"]], dict(story="First half."))
        joined = J.fix(dict(action="join", trips=[ids["2026-07-16"], ids["2026-07-20"]]))
        trip = J.lib()["trips"][joined]
        assert trip["days"] == 5 and len(trip["tracks"]) == 3 and trip["type"] == "backpack", trip
        assert J.store.get(joined, trip)["story"] == "First half.\n\nSecond half."
        # it survives a re-import, and the planner's library shows it too
        library.import_folders([], lib_dir=tmp / "lib", root=tmp, log=lambda *_: None)
        assert joined in library.load(tmp / "lib")["trips"] and (tmp / "lib" / "trip_fixes.json").exists()
        J._lib = None
        # the GPS left on at home is not a trip
        home_trip = next(t["id"] for t in J.trip_list() if t["start"] == "2026-07-26")
        home_track = J.lib()["trips"][home_trip]["tracks"][0]
        J.fix(dict(action="ignore", tracks=[home_track]))
        assert [t["start"] for t in J.trip_list()] == ["2026-07-16"]
        assert J.hidden()["tracks"][0]["id"] == home_track
        J.fix(dict(action="unignore", tracks=[home_track]))
        assert len(J.trip_list()) == 2
        # split day 5 off again, then move it back
        last = J.lib()["trips"][joined]["tracks"][-1]
        alone = J.fix(dict(action="split", trip=joined, tracks=[last]))
        assert alone != joined and J.lib()["trips"][alone]["tracks"] == [last]
        back = J.fix(dict(action="move", trip=alone, tracks=[last], to=joined))
        assert back == joined and len(J.lib()["trips"][joined]["tracks"]) == 3
        # rename and change the kind; then undo everything
        J.fix(dict(action="set", trip=joined, name="Pingree loop", type="day hike"))
        assert J.lib()["trips"][joined]["name"] == "Pingree loop" and J.lib()["trips"][joined]["type"] == "day hike"
        J.fix(dict(action="reset", trip=joined))
        assert sorted(t["start"] for t in J.trip_list()) == ["2026-07-16", "2026-07-20", "2026-07-26"]
        assert J.lib()["trips"][joined]["name"] != "Pingree loop"
        # GPX files are only read
        assert (src / "home.gpx").read_text(encoding="utf-8").startswith("<?xml")


def test_app_server():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        import journal_app
        tid = make_world(tmp)
        journal_app.J = journal_app.Journal(tmp / "data", tmp / "lib")
        srv = journal_app.Server(("127.0.0.1", 0), journal_app.Handler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"

        def get(path):
            with urllib.request.urlopen(base + path, timeout=10) as r:
                return r.status, r.read()

        def post(path, body, origin=None):
            req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", **({"Origin": origin} if origin else {})})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, {}

        assert b"Trip Journal" in get("/")[1]
        assert journal_app.already_running(port)
        trips = json.loads(get("/api/trips")[1])["trips"]
        assert [x["id"] for x in trips] == [tid]
        d = json.loads(get(f"/api/trip/{tid}")[1])
        assert len(d["analysis"]["days"]) == 2 and d["analysis"]["days"][0]["line"]
        assert post(f"/api/trip/{tid}", {"story": "hello"})[0] == 200
        assert json.loads(get(f"/api/trip/{tid}")[1])["journal"]["story"] == "hello"
        assert post(f"/api/trip/{tid}", {"story": "evil"}, origin="https://evil.example")[0] == 403
        assert post("/api/wishlist", {"items": [{"name": "Evolution Basin"}]})[0] == 200
        assert json.loads(get("/api/wishlist")[1])[0]["name"] == "Evolution Basin"
        try:
            get("/media/..%2F..%2Fgps/2026-07-16_Emigrant.gpx")
            assert False, "a file outside the journal folder was served"
        except urllib.error.HTTPError as e:
            assert e.code == 404
        assert post("/api/quit", {})[0] == 200
        time.sleep(0.5)
        assert not journal_app.already_running(port)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
