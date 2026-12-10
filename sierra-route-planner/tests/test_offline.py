"""Offline tests: run with  python -m pytest tests  or  python tests/test_offline.py
They use made-up web answers, so no internet is needed."""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner import basemaps, changes, lands, logistics, sun, tracks, weather  # noqa: E402
from planner.settings import TripSettings  # noqa: E402
from planner.trip import shape_weights  # noqa: E402


def test_sun():
    t = sun.sun_times(date(2026, 12, 8), 37.7749, -122.4194)      # San Francisco
    assert t["sunrise"] == "7:11 AM" and t["sunset"] == "4:50 PM", t
    t = sun.sun_times(date(2027, 7, 20), 38.17, -119.70)          # Emigrant, summer time
    assert t["sunrise"].endswith("AM") and t["sunset"].startswith("8:"), t
    assert 14 < t["daylight_h"] < 15


def fake_nws(url):
    if "/points/" in url:
        return {"properties": {"gridId": "STO", "gridX": 100, "gridY": 50, "cwa": "STO",
                               "forecast": "https://api.weather.gov/gridpoints/STO/100,50/forecast"}}
    if "/forecast" in url:
        return {"properties": {"updateTime": "2027-07-19T12:00:00+00:00", "periods": [
            {"name": "Tuesday", "startTime": "2027-07-20T06:00:00-07:00", "isDaytime": True, "temperature": 72,
             "temperatureUnit": "F", "windSpeed": "5 to 10 mph", "probabilityOfPrecipitation": {"value": 10},
             "shortForecast": "Sunny", "detailedForecast": "Sunny."},
            {"name": "Wednesday", "startTime": "2027-07-21T06:00:00-07:00", "isDaytime": True, "temperature": 66,
             "temperatureUnit": "F", "windSpeed": "10 to 20 mph", "probabilityOfPrecipitation": {"value": 60},
             "shortForecast": "Showers And Thunderstorms Likely",
             "detailedForecast": "Showers and thunderstorms likely after 11am. Gusts as high as 35 mph."},
            {"name": "Wednesday Night", "startTime": "2027-07-21T18:00:00-07:00", "isDaytime": False, "temperature": 24,
             "temperatureUnit": "F", "windSpeed": "5 mph", "probabilityOfPrecipitation": {"value": 20},
             "shortForecast": "Mostly Clear", "detailedForecast": "Mostly clear, low around 24."}]}}
    if "/alerts/" in url:
        return {"features": [{"properties": {"id": "a1", "event": "Red Flag Warning", "severity": "Severe",
                                             "headline": "Red Flag Warning until Thursday", "onset": "2027-07-21T11:00:00-07:00",
                                             "ends": "2027-07-22T20:00:00-07:00", "areaDesc": "Stanislaus NF"}}]}
    raise AssertionError(url)


def test_weather_flags():
    pts = [dict(name="Start", lat=38.17, lon=-119.70, elev_ft=8800), dict(name="High point", lat=38.18, lon=-119.72, elev_ft=9800)]
    rec = weather.fetch(pts, get=fake_nws)
    assert not rec["errors"] and len(rec["points"]) == 2 and len(rec["alerts"]) == 1
    days = weather.by_day(rec, date(2027, 7, 20), 4)
    assert days[0]["forecast"] and days[0]["flags"] == []
    f = days[1]["flags"]
    assert "thunderstorms" in f and any(x.startswith("rain likely") for x in f) and "wind to 35 mph" in f, f
    assert "hard freeze 24F" in f and "ALERT: Red Flag Warning" in f, f
    assert days[3]["forecast"] is False


OVERPASS = {"elements": [{"type": "way", "id": 1, "tags": {"highway": "path", "name": "Use trail"},
                          "geometry": [{"lat": 38.170, "lon": -119.700}, {"lat": 38.172, "lon": -119.703}]}]}
TRACES = b"""<?xml version="1.0"?><gpx version="1.0" xmlns="http://www.topografix.com/GPX/1/0">
<trk><name>2019 traverse</name><trkseg><trkpt lat="38.170" lon="-119.700"/><trkpt lat="38.171" lon="-119.701"/>
<trkpt lat="38.172" lon="-119.702"/></trkseg></trk>
<trk><trkseg><trkpt lat="38.169" lon="-119.699"/><trkpt lat="38.175" lon="-119.690"/></trkseg></trk></gpx>"""


def fake_http(url, data=None, timeout=0):
    if "overpass" in url:
        return json.dumps(OVERPASS).encode()
    if "trackpoints" in url:
        return TRACES if "page=0" in url else b"<gpx></gpx>"
    raise AssertionError(url)


def small_grid():
    from affine import Affine
    from pyproj import Transformer
    from planner.terrain import Grid
    x, y = Transformer.from_crs(4326, "EPSG:26911", always_xy=True).transform(-119.71, 38.18)
    return Grid(z=np.zeros((200, 200), np.float32), transform=Affine(15, 0, x, 0, -15, y), crs="EPSG:26911", res=15.0)


def test_osm_and_tracks():
    with tempfile.TemporaryDirectory() as d:
        adir = Path(d)
        rep = tracks.fetch_osm(adir, (-119.72, 38.16, -119.68, 38.19), http=fake_http)
        assert rep == {"osm_trails": 1, "trace_pages": 1}
        g = small_grid()
        assert tracks.osm_trail_mask(adir, g).sum() > 5
        idx = tracks.load_index(adir)
        assert len(idx) == 1 and idx[0]["kind"] == "osm"
        m = tracks.track_masks(adir, g, TripSettings())
        # the named trace becomes a line, the unnamed (private) points are only marked, not joined
        assert m["evidence"].sum() > 0 and len(m["lines"][idx[0]["name"]]) == 1
        gpx = adir / "mine.gpx"
        gpx.write_bytes(TRACES)
        tracks.import_files(adir, [gpx], kind="mine", name="Old trip")
        m = tracks.track_masks(adir, g, TripSettings(avoid_repeat=True))
        assert m["roles"]["Old trip"] == "avoid" and m["avoid"].sum() > m["evidence"].sum() / 4


def test_day_shapes():
    s = TripSettings(day_shape="easy-first", longest_day=-1)
    assert shape_weights(s, 4) == [0.75, 1.0, 1.0, 1.25]
    s = TripSettings(day_shape="custom", day_weights=[1, 1, 0.5])
    assert shape_weights(s, 3) == [1.0, 1.0, 0.5]
    s = TripSettings()
    try:
        s.update({"longest_dya": 2})
    except KeyError as e:
        assert "longest_day" in e.args[0]
    else:
        raise AssertionError("unknown setting accepted")


def test_logistics():
    ref = lands.load_reference()
    p = logistics.pack_in_plan({"station": "Kennedy Meadows", "drop": "Emigrant Lake"}, ref)
    assert p["drop_listed"] and p["miles"] and not p["warnings"]
    p = logistics.pack_in_plan({"station": "Kennedy Meadows", "drop": "Hyatt Lake"}, ref)
    assert not p["drop_listed"] and "check with the station" in p["warnings"][0]
    p = logistics.pack_in_plan({"station": "Kennedy Meadows", "drop": "Benson Lake"}, ref)
    assert any("more than a day" in w for w in p["warnings"])
    e, x = logistics.find_trailhead("Kennedy Meadows", ref), logistics.find_trailhead("Crabtree", ref)
    sh = logistics.shuttle_plan(e, x, ref, {}, online=False)
    assert sh["straight_mi"] > 10 and sh["drive"] is None and "google.com/maps/dir" in sh["link"]
    pp = logistics.permit_plan("Emigrant Wilderness", ["Emigrant Wilderness", "Yosemite Wilderness"], e, ref)
    assert pp["issuing"]["key"] == "emigrant_wilderness" and len(pp["areas"]) == 2


def test_changes_text():
    old = {"days": [dict(day=1, miles=5, hours=3, gain_ft=900, camp=dict(label="A", lat=38.1, lon=-119.7)),
                    dict(day=2, miles=5, hours=3, gain_ft=900)], "totals": dict(miles=10, hours=6), "warnings": []}
    new = {"days": [dict(day=1, miles=4, hours=2.2, gain_ft=500, camp=dict(label="B", lat=38.11, lon=-119.71)),
                    dict(day=2, miles=6, hours=3.9, gain_ft=1300)], "totals": dict(miles=10, hours=6.1), "warnings": []}
    md, S = changes.compare(old, new, {"day_shape": "auto"}, {"day_shape": "easy-first"}, {}, {})
    assert S[0].startswith("Day 1 is now 4.0 mi") and "Day 2 is now 6.0 mi" in S[1], S
    assert "| day shape | auto | easy-first |" in md



def test_basemaps():
    L = basemaps.basemap_list("../areas/x/tiles", esri_key="")
    ids = [b["id"] for b in L]
    assert ids[0] == "topo" and len(set(ids)) == len(ids)
    for b in L:
        assert b["why"] and b["detail"] and b["attribution"] and b["url"], b["id"]
        assert b["online"] == b["url"].startswith("https://"), b["id"]
    esri = L[ids.index("esri")]
    assert esri["needs_key"] and "token=" not in esri["url"]
    esri = basemaps.basemap_list("t", esri_key="abc")[ids.index("esri")]
    assert not esri["needs_key"] and esri["url"].endswith("?token=abc")
    assert all("{time}" in b["url"] for b in L if b["kind"] == "gibs-date")
    assert "function initBasemaps" in basemaps.basemaps_js()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
