"""Plan a trip by clicking on the map: route one leg at a time, then save it as a full trip.

Each leg is routed between two clicked points in one of two ways:

  trail      stay on trails: off-trail ground costs several times more, so the line
             only leaves a trail to reach a point that is off it
  off-trail  the best cross-country line: trails get no special treatment, and the
             terrain model (slope, rough ground, brush, marsh, snow, lakes) picks the way

A leg is solved on a window of the area's grid around its two points, so it takes a
second or two instead of building the whole area's graph. Hours always come from the
normal settings, whichever way the leg was drawn.

Saving runs the same pipeline as plan_trip.py (day split, camps, water, permits, GPX,
offline map) on the clicked line.
"""
from __future__ import annotations

import copy
import json
import re
import threading
from pathlib import Path

import numpy as np
from scipy.sparse.csgraph import dijkstra

from . import cost, router, terrain
from . import trip as tripmod
from .settings import FT_PER_M, M_PER_MI

ROOT = Path(__file__).resolve().parent.parent
MODES = ("trail", "off-trail")
TRAIL_SNAP_M = 250.0           # trail mode: a click this close to a trail starts or ends on it
TRAIL_STICKINESS = 6.0          # trail mode: off-trail moves cost this many times more
_lock = threading.Lock()
_areas: dict = {}
_legs: dict = {}                # (area, a, b, mode) -> full-grid nodes, for saving


class PlanError(ValueError):
    pass


def area_ready(name: str, root=ROOT) -> bool:
    return (root / "areas" / name / "grid.npz").exists()


def load_area(name: str, root=ROOT):
    """The area's grid, place names and settings, loaded once and kept."""
    with _lock:
        if name in _areas:
            return _areas[name]
        if not re.fullmatch(r"[\w-]+", name or "") or not area_ready(name, root):
            raise PlanError(f"The area '{name}' is not built on this computer yet.")
        from .run import area_settings
        g = terrain.Grid.load(root / "areas" / name / "grid.npz")
        st = area_settings(name)
        if st.use_osm_trails:              # same as plan_trip.py: OpenStreetMap paths count as trails
            from . import tracks
            m = tracks.osm_trail_mask(root / "areas" / name, g)
            if m is not None:
                g.layers["trail"] = ((g.layers["trail"] > 0) | m).astype(np.uint8)
        names = None
        if (root / "areas" / name / "names.csv").exists():
            from .names import Names
            names = Names(root / "areas" / name / "names.csv")
        a = dict(grid=g, names=names, settings=area_settings(name), cfg=json.loads(
            (root / "areas" / f"{name}.json").read_text(encoding="utf-8")))
        _areas[name] = a
        return a


def _crop(g, r0, r1, c0, c1):
    from affine import Affine
    t = g.transform
    return terrain.Grid(z=g.z[r0:r1, c0:c1], res=g.res, crs=g.crs,
                        transform=Affine(t.a, t.b, t.c + c0 * g.res, t.d, t.e, t.f - r0 * g.res),
                        layers={k: v[r0:r1, c0:c1] for k, v in g.layers.items()}, water_names=g.water_names)


def _nearest_open(ok, r, c, max_cells=60, fallback=None):
    if ok[r, c]:
        return r, c
    r0, r1 = max(0, r - max_cells), min(ok.shape[0], r + max_cells + 1)
    c0, c1 = max(0, c - max_cells), min(ok.shape[1], c + max_cells + 1)
    rr, cc = np.nonzero(ok[r0:r1, c0:c1])
    if not len(rr) and fallback is not None:
        return fallback
    if not len(rr):
        raise PlanError("That point is in a lake or on ground too steep for your class setting. Click nearby.")
    k = np.argmin((rr + r0 - r) ** 2 + (cc + c0 - c) ** 2)
    return int(rr[k] + r0), int(cc[k] + c0)


def _key(area, a, b, mode):
    return (area, round(a[0], 6), round(a[1], 6), round(b[0], 6), round(b[1], 6), mode)


def route_leg(area_name: str, a, b, mode="trail", root=ROOT, margin_m=3000.0):
    """a, b: (lat, lon). Returns the leg's line and numbers; a and b come back moved onto
    open ground if they were in a lake or on a cliff."""
    if mode not in MODES:
        raise PlanError("mode must be 'trail' or 'off-trail'")
    A = load_area(area_name, root)
    g, s = A["grid"], A["settings"]
    R, C = g.shape
    (ra, rb), (ca, cb) = g.lonlat_to_rc([a[1], b[1]], [a[0], b[0]])
    for r, c in ((ra, ca), (rb, cb)):
        if not (0 <= r < R and 0 <= c < C):
            raise PlanError("That point is outside the area's map. Stay inside the gray box.")
    d_cells = float(np.hypot(ra - rb, ca - cb))
    m = int(max(margin_m / g.res, 0.6 * d_cells))
    r0, r1 = max(0, min(ra, rb) - m), min(R, max(ra, rb) + m + 1)
    c0, c1 = max(0, min(ca, cb) - m), min(C, max(ca, cb) + m + 1)
    sub = _crop(g, r0, r1, c0, c1)
    s_mode = copy.deepcopy(s)
    sub_mode, extra = sub, None
    if mode == "trail":
        # a mapped trail is one cell wide and can sit a cell off the real path: the cells right
        # beside it cost only a little more than the trail, so a leg can slip past a gap or a
        # knight's-move corner without leaving the trail, while still preferring the trail itself
        from scipy import ndimage
        on = sub.layers["trail"] > 0
        extra = {"prefer": ndimage.binary_dilation(on) & ~on}
        s_mode.off_trail_speed_factor = s.off_trail_speed_factor / TRAIL_STICKINESS
        s_mode.prefer_factor = 1.3 * s_mode.off_trail_speed_factor
    else:
        sub_mode = _crop(g, r0, r1, c0, c1)
        sub_mode.layers = dict(sub.layers, trail=np.zeros_like(sub.layers["trail"]))
    mult, _ = cost.cell_multipliers(sub_mode, s_mode, extra)
    ok = np.isfinite(mult)
    sa = _nearest_open(ok, ra - r0, ca - c0)
    sb = _nearest_open(ok, rb - r0, cb - c0)
    if mode == "trail":                  # like a GPS's "follow road": a click near a trail goes onto it
        on = (sub.layers["trail"] > 0) & ok
        k = int(TRAIL_SNAP_M / g.res)
        sa = _nearest_open(on, *sa, max_cells=k, fallback=sa)
        sb = _nearest_open(on, *sb, max_cells=k, fallback=sb)
    G = cost.build_graph(sub_mode, s_mode, extra)
    Cs = sub.shape[1]
    ia, ib = sa[0] * Cs + sa[1], sb[0] * Cs + sb[1]
    dist, pred = dijkstra(G, directed=True, indices=ia, return_predecessors=True)
    if not np.isfinite(dist[ib]):
        raise PlanError("No way through between these two points with your class setting. "
                        "Add a stop in between, or try the other mode.")
    path = [ib]
    while path[-1] != ia:
        path.append(int(pred[path[-1]]))
    path = np.array(path[::-1])
    G_true = cost.build_graph(sub, s)
    times = tripmod.path_times(G_true, path)
    pr, pc = np.divmod(path, Cs)
    nodes = (pr + r0) * C + (pc + c0)
    P = tripmod.make_profile(g, nodes, times)
    gain, loss = P.gain_loss(0, len(P.z) - 1) if len(P.z) > 1 else (0.0, 0.0)
    _legs[_key(area_name, a, b, mode)] = nodes
    keep = _thin(P.lat, P.lon)
    return dict(mode=mode, mi=round(float(P.dist[-1]) / M_PER_MI, 2), gain_ft=round(gain * FT_PER_M),
                loss_ft=round(loss * FT_PER_M), hours=round(float(P.t[-1]) / 3600, 2),
                on_trail_pct=round(100 * float(near_trail(g, P.rows, P.cols).mean())), high_ft=round(float(P.z.max()) * FT_PER_M),
                max_slope=round(float(P.slope.max())),
                a=[round(float(P.lat[0]), 6), round(float(P.lon[0]), 6)], b=[round(float(P.lat[-1]), 6), round(float(P.lon[-1]), 6)],
                coords=[[round(float(P.lat[i]), 6), round(float(P.lon[i]), 6), round(float(P.z[i]) * FT_PER_M)] for i in keep])


def near_trail(g, rows, cols):
    """On a trail or right beside one (mapped trails are one cell wide)."""
    t = g.layers["trail"] > 0
    R, C = t.shape
    out = np.zeros(len(rows), bool)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            out |= t[np.clip(rows + dr, 0, R - 1), np.clip(cols + dc, 0, C - 1)]
    return out


def _thin(lat, lon, tol_deg=0.00004):
    """Drop points on straight runs (the map line looks the same, the answer is smaller)."""
    n = len(lat)
    if n < 3:
        return list(range(n))
    keep = [0]
    for i in range(1, n - 1):
        j = keep[-1]
        dx1, dy1 = lon[i] - lon[j], lat[i] - lat[j]
        dx2, dy2 = lon[i + 1] - lon[i], lat[i + 1] - lat[i]
        if abs(dx1 * dy2 - dy1 * dx2) > tol_deg * tol_deg or (i - j) > 40:
            keep.append(i)
    keep.append(n - 1)
    return keep


def nearest_name(area_name, lat, lon, root=ROOT):
    A = load_area(area_name, root)
    if A["names"] is None:
        return None
    r = A["names"].nearest(lon, lat, max_m=400)
    return r["name"] if r else None


def folder_name(title: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_") or "Clicked_trip"


def save_trip(plan: dict, root=ROOT, log=print):
    """plan: dict(area, name, start_date, stops=[{lat, lon, name, camp}], modes=[per leg]).
    Writes trips/<name>/ like plan_trip.py and returns its folder name."""
    area, stops = plan.get("area"), plan.get("stops") or []
    modes = plan.get("modes") or []
    title = (plan.get("name") or "").strip()
    if len(stops) < 2:
        raise PlanError("Click at least a start and an end.")
    if not title:
        raise PlanError("Give the trip a name.")
    if len(modes) != len(stops) - 1:
        raise PlanError("Each leg needs a mode.")
    A = load_area(area, root)
    parts, starts = [], []
    for i, (sa, sb) in enumerate(zip(stops[:-1], stops[1:])):
        a, b = (sa["lat"], sa["lon"]), (sb["lat"], sb["lon"])
        k = _key(area, a, b, modes[i])
        if k not in _legs:
            route_leg(area, a, b, modes[i], root)
        n = _legs[k]
        starts.append(sum(len(p) for p in parts))
        parts.append(n if not parts else n[1:] if n[0] == parts[-1][-1] else n)
    nodes = np.concatenate(parts)

    # place labels: the name you typed, else the nearest named place, else "Stop n"
    keys, lookup = [], {}
    for i, st in enumerate(stops):
        k = f"{st['lat']:.6f},{st['lon']:.6f}"
        while k in lookup:                     # a loop ends where it started
            k += " "
        lab = (st.get("name") or "").strip() or nearest_name(area, st["lat"], st["lon"], root) or \
            ("Start" if i == 0 else "End" if i == len(stops) - 1 else f"Stop {i}")
        lookup[k] = (st["lon"], st["lat"], lab)
        keys.append(k)

    from . import run as runmod
    s = copy.deepcopy(A["settings"])
    if plan.get("start_date"):
        s.start_date = plan["start_date"]
    if plan.get("days"):
        s.days = max(1, min(30, int(plan["days"])))
    night = 0
    s.camps = {}
    for k, st in zip(keys[1:-1], stops[1:-1]):
        if st.get("camp"):
            night += 1
            s.camps[str(night)] = k
    req = dict(area=area, start=keys[0], via=keys[1:-1], end=keys[-1], loop=False, name=title, alternatives=0)
    out = root / "trips" / folder_name(title)

    orig_resolve, orig_route, orig_root = runmod._resolve, router.Router.route, runmod.ROOT

    def resolve(names, ref, txt):
        return lookup[txt] if txt in lookup else orig_resolve(names, ref, txt)

    def clicked_route(self, _nodes, graph=None):
        return nodes, tripmod.path_times(self.G, nodes), starts

    with _lock:                                  # one save at a time: the patches are global
        runmod._resolve, router.Router.route, runmod.ROOT = resolve, clicked_route, root
        try:
            runmod.run(req, s, out, log=log)
        finally:
            runmod._resolve, router.Router.route, runmod.ROOT = orig_resolve, orig_route, orig_root
    (out / "clicked_plan.json").write_text(json.dumps(dict(plan, stops=stops, modes=modes), indent=1), encoding="utf-8")
    return out.name


def load_clicked(folder: str, root=ROOT):
    p = root / "trips" / folder / "clicked_plan.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
