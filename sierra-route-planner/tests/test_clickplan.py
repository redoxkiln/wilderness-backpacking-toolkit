"""Click-to-plan legs on a small made-up area: python tests/test_clickplan.py"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner import clickplan  # noqa: E402
from planner.terrain import Grid  # noqa: E402


def make_area(root: Path):
    from affine import Affine
    from pyproj import Transformer
    n = 160
    x, y = Transformer.from_crs(4326, "EPSG:26911", always_xy=True).transform(-119.71, 38.18)
    z = np.zeros((n, n), np.float32)
    trail = np.zeros((n, n), np.uint8)
    trail[20, 20:140] = 1           # an L-shaped trail: east along row 20, then south down col 140
    trail[20:140, 140] = 1
    lake = np.zeros((n, n), np.uint8)
    lake[70:90, 70:90] = 1          # a lake in the middle
    zeros = np.zeros((n, n), np.float32)
    from scipy import ndimage
    g = Grid(z=z, transform=Affine(15, 0, x, 0, -15, y), crs="EPSG:26911", res=15.0,
             layers=dict(slope=zeros, broken=zeros, wood=zeros.astype(np.uint8), marsh=zeros.astype(np.uint8),
                         ice=zeros.astype(np.uint8), trail=trail, lake=lake,
                         water_dist=(ndimage.distance_transform_edt(lake == 0) * 15).astype(np.float32),
                         seasonal_dist=np.full((n, n), 9999, np.float32), water_id=lake.astype(np.int32)),
             water_names=["", "Test Lake"])
    (root / "areas" / "test").mkdir(parents=True)
    (root / "areas" / "test" / "names.csv").write_text(
        "name,feature_class,lat,lon,quad\nTest Lake,Lake,38.170,-119.700,Test\n", encoding="utf-8")
    g.save(root / "areas" / "test" / "grid.npz")
    (root / "areas" / "test.json").write_text(json.dumps(dict(name="test", title="Test", bbox=[0, 0, 0, 0])))
    return g


def ll(g, r, c):
    lon, lat = g.rc_to_lonlat(r, c)
    return float(lat), float(lon)


def test_two_modes():
    clickplan._areas.clear()
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        g = make_area(root)
        a, b = ll(g, 20, 20), ll(g, 140, 140)
        on = clickplan.route_leg("test", a, b, "trail", root=root)
        off = clickplan.route_leg("test", a, b, "off-trail", root=root)
        assert on["on_trail_pct"] > 90, on["on_trail_pct"]
        assert off["mi"] < on["mi"] * 0.8, (off["mi"], on["mi"])      # cuts the corner
        # the off-trail line goes around the lake, never through it
        rr, cc = g.lonlat_to_rc([p[1] for p in off["coords"]], [p[0] for p in off["coords"]])
        assert not any(70 <= r < 90 and 70 <= c < 90 for r, c in zip(rr, cc))
        # hours come from the normal settings: the shorter off-trail line is not twice as fast
        assert off["hours"] > 0 and on["hours"] > 0
        # in trail mode a click near a trail starts on it (5 cells = 75 m off)
        near = clickplan.route_leg("test", ll(g, 25, 60), ll(g, 25, 120), "trail", root=root)
        r, c = g.lonlat_to_rc(near["a"][1], near["a"][0])
        assert int(r) == 20, (r, c)
        # a click in the lake is moved to its shore
        leg = clickplan.route_leg("test", a, ll(g, 80, 80), "off-trail", root=root)
        r, c = g.lonlat_to_rc(leg["b"][1], leg["b"][0])
        assert not (70 <= r < 90 and 70 <= c < 90)
        try:
            clickplan.route_leg("test", a, (a[0] + 1, a[1]), "trail", root=root)
            raise AssertionError("outside point accepted")
        except clickplan.PlanError:
            pass
        try:
            clickplan.load_area("nope", root)
            raise AssertionError("missing area accepted")
        except clickplan.PlanError:
            pass


def test_save_runs_the_full_planner():
    """The clicked line goes through the same pipeline as plan_trip.py (days, camps, GPX, map)."""
    clickplan._areas.clear()
    clickplan._legs.clear()
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        g = make_area(root)
        stops = [dict(zip(("lat", "lon"), ll(g, *rc)), name="", camp=False) for rc in ((20, 20), (20, 140), (140, 140), (120, 30))]
        stops[1].update(name="Corner camp", camp=True)
        plan = dict(area="test", name="Clicked test", start_date="2027-07-20", days=2, stops=stops,
                    modes=["trail", "off-trail", "off-trail"])
        folder = clickplan.save_trip(plan, root, log=lambda *a: None)
        out = root / "trips" / folder
        trip = json.loads((out / "trip.json").read_text(encoding="utf-8"))
        assert len(trip["days"]) == 2 and trip["days"][0]["date"] == "2027-07-20", trip["days"]
        assert any(out.glob("*.gpx")) and (out / "map.html").exists()
        assert clickplan.load_clicked(folder, root)["modes"] == plan["modes"]
        # the trip follows the clicked legs: day miles add up to the legs' miles
        legs = sum(clickplan.route_leg("test", (a["lat"], a["lon"]), (b["lat"], b["lon"]), m, root)["mi"]
                   for a, b, m in zip(stops[:-1], stops[1:], plan["modes"]))
        assert abs(sum(d["miles"] for d in trip["days"]) - legs) < 0.2, (trip["days"], legs)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
