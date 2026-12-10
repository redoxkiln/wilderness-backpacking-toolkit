"""Turn a routed path into a trip: profile, days, water, lunch, camps, cruxes."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage
from scipy.signal import find_peaks

from .settings import CLASS_SLOPE_LIMITS, FT_PER_M, M_PER_MI, TripSettings

LB_PER_KG = 2.20462


# ------------------------------------------------------------------ profile
@dataclass
class Profile:
    rows: np.ndarray
    cols: np.ndarray
    lon: np.ndarray
    lat: np.ndarray
    z: np.ndarray            # m, lightly smoothed
    dist: np.ndarray         # m, cumulative horizontal
    t: np.ndarray            # s, cumulative moving time
    on_trail: np.ndarray
    slope: np.ndarray

    def gain_loss(self, i0, i1):
        dz = np.diff(self.z[i0:i1 + 1])
        return float(dz[dz > 0].sum()), float(-dz[dz < 0].sum())


def make_profile(grid, nodes, times):
    C = grid.shape[1]
    rows, cols = np.divmod(nodes, C)
    lon, lat = grid.rc_to_lonlat(rows, cols)
    step = grid.res * np.hypot(np.diff(rows), np.diff(cols))
    dist = np.concatenate([[0.0], np.cumsum(step)])
    z = grid.z[rows, cols].astype(np.float64)
    if len(z) > 7:
        z = ndimage.uniform_filter1d(z, 5, mode="nearest")   # damp DEM noise
    return Profile(rows=rows, cols=cols, lon=np.asarray(lon), lat=np.asarray(lat), z=z, dist=dist,
                   t=np.asarray(times, float), on_trail=grid.layers["trail"][rows, cols] > 0,
                   slope=grid.layers["slope"][rows, cols])


def path_times(G, nodes):
    """Cumulative seconds along a node path using the (unpenalized) graph."""
    out = [0.0]
    for a, b in zip(nodes[:-1], nodes[1:]):
        out.append(out[-1] + float(G[a, b]))
    return np.array(out)


# --------------------------------------------------------------- pack load
def pandolf_watts(body_kg, load_kg, v=1.0, grade_pct=5.0, terrain=1.5):
    """Pandolf (1977) metabolic rate for load carriage, watts."""
    W, L = body_kg, load_kg
    return 1.5 * W + 2.0 * (W + L) * (L / W) ** 2 + terrain * (W + L) * (1.5 * v * v + 0.35 * v * grade_pct)


def day_loads_lb(s: TripSettings, n_days):
    """Average pack weight while walking on each day (food is eaten as you go)."""
    return [s.base_weight_lb + s.water_lb + s.food_lb_per_day * (n_days - i + 0.5) for i in range(1, n_days + 1)]


SHAPES = {"auto": (None, None), "even": (None, None), "custom": (None, None),
          "easy-first": (None, 1), "big-first": (1, None),
          "easy-last": (None, -1), "big-last": (-1, None)}


def shape_weights(s: TripSettings, n_days):
    """Per-day factors from the day shape (1.0 = no change)."""
    if s.day_shape not in SHAPES:
        raise ValueError(f"day_shape must be one of: {', '.join(SHAPES)}")
    longest, shortest = SHAPES[s.day_shape]
    if s.longest_day is not None:
        longest = s.longest_day
    if s.shortest_day is not None:
        shortest = s.shortest_day
    w = [1.0] * n_days

    def ix(d):
        if d is None or n_days < 2:
            return None
        d = n_days if d == -1 else int(d)
        return d - 1 if 1 <= d <= n_days else None

    if ix(longest) is not None:
        w[ix(longest)] *= 1.0 + s.shape_strength
    if ix(shortest) is not None:
        w[ix(shortest)] *= max(0.2, 1.0 - s.shape_strength)
    if s.day_weights:
        for i, f in enumerate(s.day_weights[:n_days]):
            w[i] *= float(f)
    return w


def day_budgets_h(s: TripSettings, n_days, high_route):
    """Moving-time budget per day: your miles/day target, adjusted for that
    day's pack weight, acclimatization on high routes, tiredness later in the
    trip and the day shape you chose."""
    base = s.miles_per_day / s.flat_trail_mph
    loads = day_loads_lb(s, n_days)
    avg_load = s.base_weight_lb + s.water_lb + s.food_lb_per_day * n_days / 2
    W = s.body_weight_lb / LB_PER_KG
    ref = pandolf_watts(W, avg_load / LB_PER_KG)
    weights = shape_weights(s, n_days)
    body = s.day_shape != "even"
    out = []
    for i, L in enumerate(loads, start=1):
        load_factor = pandolf_watts(W, L / LB_PER_KG) / ref if body else 1.0
        acc = 1.0
        if body and s.acclimatize and high_route:
            acc = {1: 0.85, 2: 0.93}.get(i, 1.0)
        fatigue = 1.0 - min(s.fatigue_max, s.fatigue_per_day * max(0, i - 2)) if body else 1.0
        fresh = s.fresh_start if (body and i == 1) else 1.0
        out.append(dict(day=i, budget_h=base * acc * fatigue * fresh * weights[i - 1] / load_factor, pack_lb=L,
                        load_factor=load_factor, acclim=acc, fatigue=fatigue, fresh=fresh, shape=weights[i - 1]))
    return out


# ------------------------------------------------------------ site scoring
def lake_table(grid):
    """Label each perennial lake: name and size in acres."""
    lab, n = ndimage.label(grid.layers["lake"] > 0)
    acres = np.bincount(lab.ravel(), minlength=n + 1) * grid.res * grid.res / 4046.86
    names = ["" for _ in range(n + 1)]
    wid = grid.layers["water_id"]
    for k, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        ids = wid[sl][lab[sl] == k]
        ids = ids[ids > 0]
        if len(ids):
            names[k] = grid.water_names[int(np.bincount(ids).argmax())]
    return lab, acres, names


def camp_score_raster(grid, s: TripSettings, lakes=None):
    L = grid.layers
    flat = np.clip((15.0 - ndimage.uniform_filter(L["slope"], 3)) / 9.0, 0, 1)
    setback = s.camp_min_water_distance_ft / FT_PER_M

    def water_term(d):
        return np.where(d < setback, 0.3,
               np.where(d <= 300, 1.0, np.interp(d, [300, 700, 1500], [1.0, 0.25, 0.1])))

    d = L["water_dist"]
    if s.camp_water in ("lake", "big-lake") or s.camp_prefer_lakes or s.camp_avoid_lakes:
        lab, acres, names = lakes if lakes is not None else lake_table(grid)
    if s.camp_water in ("lake", "big-lake"):
        min_ac = max(s.camp_lake_min_acres, 10.0 if s.camp_water == "big-lake" else 0.0)
        ok = np.array([a >= min_ac and k > 0 for k, a in enumerate(acres)])
        d = ndimage.distance_transform_edt(~ok[lab], sampling=grid.res)
    elif s.camp_water == "stream":
        d = ndimage.distance_transform_edt(~(L["perennial_stream"] > 0), sampling=grid.res)
    w = water_term(d)
    if s.camp_water != "any":
        w = np.maximum(w * 1.0, 0.35 * water_term(L["water_dist"]))   # other water still beats none
    if s.camp_prefer_lakes or s.camp_avoid_lakes:
        want = {n.lower() for n in s.camp_prefer_lakes}
        avoid = {n.lower() for n in s.camp_avoid_lakes}
        sel_w = np.array([bool(n) and n.lower() in want for n in names])
        sel_a = np.array([bool(n) and n.lower() in avoid for n in names])
        if sel_w.any():
            dw = ndimage.distance_transform_edt(~sel_w[lab], sampling=grid.res)
            w = w * np.where(dw <= 500, 1.35, 1.0)
        if sel_a.any():
            da = ndimage.distance_transform_edt(~sel_a[lab], sampling=grid.res)
            w = w * np.where(da <= 500, 0.25, 1.0)
    elev_ft = grid.z * FT_PER_M
    elev = np.where(elev_ft <= s.camp_max_elev_ft, 1.0, 0.6)
    if s.camp_min_elev_ft:
        elev = elev * np.where(elev_ft >= s.camp_min_elev_ft, 1.0, 0.6)
    bad = (L["lake"] > 0) | (L["marsh"] > 0) | (L["ice"] > 0) | (L["trail"] > 0)
    trees = {"wooded": (1.2, 1.0), "open": (1.0, 1.2)}.get(s.camp_trees, (1.05, 1.0))
    score = flat * w * elev * np.where(L["wood"] > 0, trees[0], trees[1])
    score[bad] = 0
    return score.astype(np.float32)


def best_nearby(grid, score, r, c, radius_m=150):
    k = int(radius_m / grid.res)
    r0, c0 = max(0, r - k), max(0, c - k)
    sub = score[r0:r + k + 1, c0:c + k + 1]
    i = np.unravel_index(np.argmax(sub), sub.shape)
    return float(sub[i]), int(i[0] + r0), int(i[1] + c0)


# ------------------------------------------------------------------- trip
@dataclass
class Trip:
    profile: Profile
    days: list = field(default_factory=list)
    water: list = field(default_factory=list)
    seasonal: list = field(default_factory=list)
    dry_stretches: list = field(default_factory=list)
    cruxes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    scale_note: str = ""
    effort_scale: float = 1.0
    shape_weights: list = field(default_factory=list)


def _split_range(T, camp_route_score, budgets, i0, i1, forced):
    """Choose camp indices between route index i0 and i1 (inclusive) for
    len(budgets) days. Returns the end index of each day (last = i1)."""
    ends, start_i = [], i0
    start_t = T[i0]
    n = len(budgets)
    for d in range(n - 1):
        B = budgets[d]
        remaining_after_min = sum(budgets[d + 1:]) * (0.6 if not forced else 0.85)
        lo, hi = start_t + 0.8 * B, min(start_t + 1.12 * B, T[i1] - remaining_after_min)
        cand = np.nonzero((T >= lo) & (T <= hi))[0]
        cand = cand[(cand > start_i) & (cand < i1)]
        if len(cand) == 0:
            j = int(np.argmin(np.abs(T[start_i + 1:i1] - (start_t + B)))) + start_i + 1 if i1 - start_i > 1 else start_i + 1
            cand = np.array([min(j, i1 - 1)])
        target = start_t + B
        pref = camp_route_score[cand] - 0.25 * np.abs(T[cand] - target) / max(B, 0.1)
        i = int(cand[np.argmax(pref)])
        i = max(i, start_i + 1)
        ends.append(i)
        start_t, start_i = T[i], i
    ends.append(i1)
    return ends


def _split(P: Profile, budgets, camp_route_score, forced, pins=None):
    """Camp indices for the whole route; pins = {day: route index} fixes the
    end of those days (a camp you chose) and the days between are fitted."""
    T = P.t / 3600.0
    pins = {d: i for d, i in sorted((pins or {}).items()) if 1 <= d < len(budgets)}
    ends, start_i, start_day = [], 0, 1
    for d, idx in list(pins.items()) + [(len(budgets), len(T) - 1)]:
        idx = max(idx, start_i + 1)
        seg = list(budgets[start_day - 1:d])
        span = T[idx] - T[start_i]
        k = span / sum(seg) if sum(seg) > 0 else 1.0
        seg = [x * k for x in seg]
        ends += _split_range(T, camp_route_score, seg, start_i, idx, True if pins else forced)
        start_i, start_day = idx, d + 1
    return ends


def plan_trip(grid, P: Profile, s: TripSettings, names=None, pins=None, day_offset=0):
    """pins: {day: route index} for camps you chose. day_offset: days before
    the first walking day (a horse pack-in day), for dates and labels."""
    trip = Trip(profile=P)
    total_h = P.t[-1] / 3600.0
    high = float(np.median(P.z)) * FT_PER_M > 8900
    lakes = lake_table(grid)
    camp = camp_score_raster(grid, s, lakes)
    rad = 300 if s.camp_water != "any" or s.camp_prefer_lakes else 150
    camp_max = ndimage.maximum_filter(camp, size=2 * int(rad / grid.res) + 1)
    camp_route = camp_max[P.rows, P.cols]
    pins = dict(pins or {})
    pin_hours = {int(k): float(v) for k, v in (s.day_hours or {}).items()}
    base_h = s.miles_per_day / s.flat_trail_mph

    def budgets_for(n):
        b = day_budgets_h(s, n, high)
        for d, h in pin_hours.items():
            if 1 <= d <= n:
                b[d - 1]["budget_h"] = h
                b[d - 1]["pinned"] = True
        return b

    # ---- how many days
    min_n = max([1] + [d + 1 for d in pins] + list(pin_hours))
    if s.days:
        n = max(s.days, min_n)
        if n > s.days:
            trip.warnings.append(f"Your pinned camps need at least {n} days, so the plan uses {n}, not {s.days}.")
    else:
        n = max(min_n, math.ceil(total_h / base_h))
        for _ in range(30):
            b = budgets_for(n)
            free = sum(x["budget_h"] for x in b if not x.get("pinned"))
            fixed = sum(x["budget_h"] for x in b if x.get("pinned"))
            fits = free + fixed >= total_h - 1e-6
            k = (total_h - fixed) / free if free > 0 else 1.0
            too_long = s.max_day_hours and any(x["budget_h"] * k > s.max_day_hours for x in b if not x.get("pinned"))
            if fits and not too_long:
                break
            n += 1

    # ---- each day's share: fit the budgets to the route exactly
    b = budgets_for(n)
    free = sum(x["budget_h"] for x in b if not x.get("pinned"))
    fixed = sum(x["budget_h"] for x in b if x.get("pinned"))
    k = (total_h - fixed) / free if free > 0 else 1.0
    if k <= 0:
        trip.warnings.append("Your pinned day lengths add up to more than the whole route; they were scaled down.")
        for x in b:
            x["budget_h"] *= total_h / max(fixed, 1e-6)
        k = 1.0
    for x in b:
        if not x.get("pinned"):
            x["budget_h"] *= k
    trip.effort_scale = k
    implied = s.miles_per_day * k
    if s.days or k > 1.02:
        trip.scale_note = (f"Fitting this route into {n} days means about {implied:.1f} flat-trail miles of effort "
                           f"per day (your target is {s.miles_per_day:g}).")
        if implied > s.miles_per_day * 1.1:
            trip.warnings.append(trip.scale_note + " That is harder than your target; add a day or shorten the route.")
    elif k < 0.97:
        trip.scale_note = (f"{n} days at your pace leaves some slack, so each day is about {100 * (1 - k):.0f}% easier "
                           f"than your {s.miles_per_day:g}-mile target (about {implied:.1f} flat-trail miles of effort).")
    budgets = [x["budget_h"] for x in b]
    ends = _split(P, budgets, camp_route, bool(s.days), pins)
    trip.shape_weights = [x["shape"] for x in b]

    # ---- day summaries, camps and lunch
    start = 0
    for d, (e, bx) in enumerate(zip(ends, b), start=1):
        g, l = P.gain_loss(start, e)
        dist_mi = (P.dist[e] - P.dist[start]) / M_PER_MI
        hours = (P.t[e] - P.t[start]) / 3600.0
        off = 1.0 - P.on_trail[start:e + 1].mean()
        day = dict(day=d + day_offset, walk_day=d, start_i=start, end_i=e, miles=dist_mi, gain_ft=g * FT_PER_M,
                   loss_ft=l * FT_PER_M, hours=hours, budget_h=bx["budget_h"], pack_lb=bx["pack_lb"], acclim=bx["acclim"],
                   fatigue=bx["fatigue"], shape=bx["shape"], pinned_hours=bool(bx.get("pinned")),
                   pinned_camp=(d in pins),
                   off_trail_pct=100 * off, high_ft=float(P.z[start:e + 1].max() * FT_PER_M),
                   flat_equiv_mi=hours * s.flat_trail_mph)
        if d < len(ends):
            sc, cr, cc = best_nearby(grid, camp, int(P.rows[e]), int(P.cols[e]))
            clon, clat = grid.rc_to_lonlat(cr, cc)
            wd = float(grid.layers["water_dist"][cr, cc])
            wname = grid.water_names[int(grid.layers["water_id"][cr, cc])]
            day["camp"] = dict(lon=float(clon), lat=float(clat), score=sc, elev_ft=float(grid.z[cr, cc] * FT_PER_M),
                               water_ft=wd * FT_PER_M, water_name=wname,
                               label=(names.describe(float(clon), float(clat)) if names else ""))
            if sc < 0.35:
                trip.warnings.append(f"Day {d + day_offset} camp is marginal (steep, high or far from water). Look at the map before you commit.")
        if hours > 3.0:
            T = P.t / 3600.0
            t0, t1 = T[start], T[e]
            cand = np.nonzero((T >= t0 + 0.4 * (t1 - t0)) & (T <= t0 + 0.62 * (t1 - t0)))[0]
            if len(cand):
                wd = grid.layers["water_dist"][P.rows[cand], P.cols[cand]]
                fl = np.clip((20 - P.slope[cand]) / 15, 0, 1)
                sc = np.where(wd <= 150, 1.0, np.interp(wd, [150, 600], [0.6, 0.0])) * (0.5 + 0.5 * fl)
                i = int(cand[np.argmax(sc)])
                rr, cc = int(P.rows[i]), int(P.cols[i])
                day["lunch"] = dict(i=i, lon=float(P.lon[i]), lat=float(P.lat[i]),
                                    water_ft=float(grid.layers["water_dist"][rr, cc] * FT_PER_M),
                                    water_name=grid.water_names[int(grid.layers["water_id"][rr, cc])],
                                    mile=float(P.dist[i] / M_PER_MI))
        if day["pinned_camp"] and hours > 1.25 * bx["budget_h"] / max(trip.effort_scale, 1e-6) and hours - bx["budget_h"] > 0.75:
            trip.warnings.append(f"Day {d + day_offset} runs {hours:.1f} h moving, longer than its share, because of the camp you chose for that night.")
        if s.max_day_hours and hours > s.max_day_hours + 0.25:
            trip.warnings.append(f"Day {d + day_offset} is {hours:.1f} h moving, over your {s.max_day_hours:g} h limit.")
        trip.days.append(day)
        start = e

    # ---- water along the route
    wd = grid.layers["water_dist"][P.rows, P.cols]
    near = wd <= 100
    lab, nlab = ndimage.label(near)
    for k in range(1, nlab + 1):
        idx = np.nonzero(lab == k)[0]
        i = int(idx[np.argmin(wd[idx])])
        nm = grid.water_names[int(grid.layers["water_id"][P.rows[i], P.cols[i]])]
        trip.water.append(dict(i=i, mile=float(P.dist[i] / M_PER_MI), lon=float(P.lon[i]), lat=float(P.lat[i]), name=nm))
    # seasonal streams only matter where perennial water is far away
    sd = grid.layers["seasonal_dist"][P.rows, P.cols]
    lab, nlab = ndimage.label((sd <= 30) & (wd > 400))
    last = -1e9
    for k in range(1, nlab + 1):
        idx = np.nonzero(lab == k)[0]
        i = int(idx[0])
        if P.dist[i] - last < 480:
            continue
        last = P.dist[i]
        trip.seasonal.append(dict(i=i, mile=float(P.dist[i] / M_PER_MI), lon=float(P.lon[i]), lat=float(P.lat[i])))
    miles = [0.0] + [w["mile"] for w in trip.water] + [P.dist[-1] / M_PER_MI]
    for a, bm in zip(miles[:-1], miles[1:]):
        if bm - a >= s.dry_stretch_warn_miles:
            trip.dry_stretches.append((a, bm))
            trip.warnings.append(f"No mapped perennial water from mile {a:.1f} to {bm:.1f} ({bm - a:.1f} mi). Carry extra.")

    # ---- passes and steep off-trail cruxes
    soft, hard = CLASS_SLOPE_LIMITS[s.max_class]
    if len(P.z) > 10:
        pk, props = find_peaks(P.z, prominence=60)
        for i in pk:
            win = (P.dist >= P.dist[i] - 250) & (P.dist <= P.dist[i] + 250)
            ms = float(P.slope[win].max())
            trip.cruxes.append(dict(kind="pass", i=int(i), mile=float(P.dist[i] / M_PER_MI),
                                    lon=float(P.lon[i]), lat=float(P.lat[i]),
                                    elev_ft=float(P.z[i] * FT_PER_M), max_slope=ms,
                                    on_trail=bool(P.on_trail[win].mean() > 0.5),
                                    guess=class_guess(ms, bool(P.on_trail[win].mean() > 0.5)),
                                    label=(names.describe(float(P.lon[i]), float(P.lat[i])) if names else "")))
    steep = (P.slope >= soft - 4) & ~P.on_trail
    lab, nlab = ndimage.label(steep)
    for k in range(1, nlab + 1):
        idx = np.nonzero(lab == k)[0]
        length = P.dist[idx[-1]] - P.dist[idx[0]]
        if length < 60:
            continue
        i = int(idx[np.argmax(P.slope[idx])])
        if any(abs(c["i"] - i) < 25 for c in trip.cruxes):
            continue
        ms = float(P.slope[i])
        trip.cruxes.append(dict(kind="steep", i=i, mile=float(P.dist[i] / M_PER_MI), lon=float(P.lon[i]),
                                lat=float(P.lat[i]), elev_ft=float(P.z[i] * FT_PER_M), max_slope=ms,
                                on_trail=False, guess=class_guess(ms, False), length_ft=float(length * FT_PER_M),
                                label=(names.describe(float(P.lon[i]), float(P.lat[i])) if names else "")))
    trip.cruxes.sort(key=lambda c: c["mile"])
    return trip


def class_guess(max_slope, on_trail):
    if on_trail:
        return "trail"
    if max_slope < 25:
        return "class 1 terrain on the map"
    if max_slope < 32:
        return "class 2 likely"
    if max_slope < 40:
        return "steep class 2, maybe 3: check"
    return "class 3 possible: verify"
