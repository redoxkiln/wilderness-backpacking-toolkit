"""Read a trip's full GPS tracks, clean them up automatically, split them into days and describe them.

Nothing here changes a GPX file. Cleanup only decides which points to use, and every fix
can be turned off again (the "off" set), which brings those points back.

Points inside this module are tuples (t, lat, lon, ele_m) with t in seconds since 1970 (UTC).
"""
from __future__ import annotations

import math
import statistics as st
from datetime import datetime, timedelta, timezone

M_PER_MI = 1609.344
FT_PER_M = 3.28084
VERSION = 5          # bump when results change, so cached analyses are redone

# Your usual walking speed (km/h) by slope (%), worked out from about 1,700 stretches of your
# own tracks. Replaced by a curve from the whole library once it has been worked out.
DEFAULT_CURVE = [(-40, -25, 2.92), (-25, -15, 3.44), (-15, -8, 3.85), (-8, -3, 4.06), (-3, 3, 3.71),
                 (3, 8, 3.55), (8, 15, 3.25), (15, 25, 2.71), (25, 99, 2.2)]
CURVE_BINS = [(a, b) for a, b, _ in DEFAULT_CURVE]

FIXES = {
    "drives": "Took out driving (car or shuttle) at the start or end",
    "jumps": "Took out GPS jumps (points that leap away and back)",
    "strays": "Took out stray points far from the rest of the trip",
    "wobble": "Ignored GPS wobble while you were stopped",
}


# ---------- time and distance ----------

def hav_m(a_lat, a_lon, b_lat, b_lon):
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b_lon - a_lon) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(min(1.0, h)))


def _us_dst(d: datetime) -> bool:
    """US daylight saving time (rules since 2007): 2nd Sunday of March to 1st Sunday of November."""
    y = d.year
    mar = datetime(y, 3, 8 + (6 - datetime(y, 3, 8).weekday()) % 7, 10, tzinfo=timezone.utc)
    nov = datetime(y, 11, 1 + (6 - datetime(y, 11, 1).weekday()) % 7, 9, tzinfo=timezone.utc)
    return mar <= d < nov


def utc_offset_h(t: float, lat: float, lon: float) -> int:
    """Clock offset where you were: hours from your longitude, plus summer time in the US (not Arizona)."""
    off = round(lon / 15)
    in_us = 24 < lat < 50 and -125.5 < lon < -66
    arizona = 31.3 < lat < 37 and -114.8 < lon < -109.05
    if in_us:
        off = -8 if lon < -114.5 else -7 if lon < -102 else -6 if lon < -87 else -5   # rough US time zones
        if not arizona and _us_dst(datetime.fromtimestamp(t, timezone.utc)):
            off += 1
    return off


def local(t: float, lat: float, lon: float) -> datetime:
    return datetime.fromtimestamp(t, timezone.utc) + timedelta(hours=utc_offset_h(t, lat, lon))


def clock(t, lat, lon) -> str:
    d = local(t, lat, lon)
    return d.strftime("%I:%M %p").lstrip("0")


# ---------- reading tracks ----------

def trip_track_ids(lib, trip):
    """The trip's tracks, plus a recording from the same file on the first or last day that the
    planner left out because it ends with the drive home (cleanup takes the driving out)."""
    ids = list(trip.get("tracks", []))
    if not trip.get("start") or not trip.get("end"):
        return ids
    files = {f for k in ids for f in lib["tracks"].get(k, {}).get("files", [])}
    lo = (datetime.fromisoformat(trip["start"]) - timedelta(days=1)).date().isoformat()
    hi = (datetime.fromisoformat(trip["end"]) + timedelta(days=1)).date().isoformat()
    for k, t in lib["tracks"].items():
        if k not in ids and t.get("kind") in ("drive", "bike", "run") and t.get("date") and lo <= t["date"] <= hi \
                and files.intersection(t.get("files", [])):
            ids.append(k)
    return ids


def trip_points(lib, trip, library_mod, cache=None):
    """Full-resolution timed points of a trip's tracks, read again from the GPX files.

    The planner's library keeps only a simplified line without times, so we go back to the files
    it lists for each track and pick the track with the same id."""
    cache = {} if cache is None else cache
    out = []
    for tid in trip_track_ids(lib, trip):
        tr = lib["tracks"].get(tid)
        if not tr:
            continue
        for f in tr.get("files", []):
            if f not in cache:
                try:
                    cache[f] = library_mod.read_gpx(f)
                except Exception:   # a file that moved or can't be read: skip it
                    cache[f] = None
            got = cache[f]
            if not got:
                continue
            tracks = got[0] if isinstance(got, tuple) else got.get("tracks", [])
            match = next((t for t in tracks if t["pts"] and library_mod.track_id(t["pts"]) == tid), None)
            if match:
                out += [(p[3].timestamp(), p[0], p[1], p[2]) for p in match["pts"] if p[3] is not None]
                break
    out.sort()
    # the same moment recorded twice (merged files): keep one
    dedup = []
    for p in out:
        if not dedup or p[0] > dedup[-1][0]:
            dedup.append(p)
    return dedup


# ---------- cleanup ----------

def clean(pts, off=()):
    """Returns (points to use, fixes made). Each fix: dict(id, label, n, mi, on)."""
    off = set(off)
    n = len(pts)
    if n < 3:
        return list(pts), []
    drop = {k: set() for k in FIXES}

    def kmh(i, j):
        dt = pts[j][0] - pts[i][0]
        return hav_m(pts[i][1], pts[i][2], pts[j][1], pts[j][2]) / dt * 3.6 if dt > 0 else 0.0

    # GPS jumps: a point you would have to run to and back from
    for i in range(1, n - 1):
        a, b = pts[i - 1], pts[i + 1]
        out_m = hav_m(a[1], a[2], pts[i][1], pts[i][2])
        back_m = hav_m(pts[i][1], pts[i][2], b[1], b[2])
        if out_m > 40 and back_m > 40 and kmh(i - 1, i) > 15 and kmh(i, i + 1) > 15 \
                and hav_m(a[1], a[2], b[1], b[2]) < 0.5 * min(out_m, back_m):
            drop["jumps"].add(i)

    # Driving: over about 2 minutes you moved faster than anyone walks (12 km/h, 7.5 mph)
    j = 0
    for i in range(n):
        while pts[i][0] - pts[j][0] > 120:
            j += 1
        if i > j and pts[i][0] - pts[j][0] >= 30:
            d = sum(hav_m(pts[k][1], pts[k][2], pts[k + 1][1], pts[k + 1][2]) for k in range(j, i) if k + 1 not in drop["jumps"])
            if d / (pts[i][0] - pts[j][0]) * 3.6 > 12 and d > 150:
                drop["drives"].update(range(j, i + 1))
    for i in range(1, n):                    # single long fast hops (a car with few points)
        dt = pts[i][0] - pts[i - 1][0]
        d = hav_m(pts[i - 1][1], pts[i - 1][2], pts[i][1], pts[i][2])
        if dt > 0 and d > 300 and d / dt * 3.6 > 12:
            drop["drives"].update((i - 1, i))
    drop["drives"] -= drop["jumps"]

    # Stray points: a lone point days away in time, or far from everything around it
    keep = [i for i in range(n) if not ((i in drop["jumps"] and "jumps" not in off) or (i in drop["drives"] and "drives" not in off))]
    if len(keep) > 10:
        mid_lat = st.median(pts[i][1] for i in keep)
        mid_lon = st.median(pts[i][2] for i in keep)
        # "far" grows with the trip, so the ends of a long through-hike are never cut off
        spread = sorted(hav_m(pts[i][1], pts[i][2], mid_lat, mid_lon) for i in keep)
        far_m = max(80000, 1.5 * spread[int(len(spread) * 0.9)])
        for k, i in enumerate(keep):
            prev_gap = pts[i][0] - pts[keep[k - 1]][0] if k else 0
            next_gap = pts[keep[k + 1]][0] - pts[i][0] if k + 1 < len(keep) else 0
            alone = (k == 0 and next_gap > 86400) or (k == len(keep) - 1 and prev_gap > 86400) \
                or (prev_gap > 86400 and next_gap > 86400)
            far = hav_m(pts[i][1], pts[i][2], mid_lat, mid_lon) > far_m
            if alone or far:
                drop["strays"].add(i)

    used = [p for i, p in enumerate(pts) if not any(i in drop[k] and k not in off for k in ("jumps", "drives", "strays"))]

    fixes = []
    for k in ("drives", "jumps", "strays"):
        if drop[k]:
            idx = sorted(drop[k])
            mi = sum(hav_m(pts[i][1], pts[i][2], pts[i + 1][1], pts[i + 1][2]) for i in idx if i + 1 < n and i + 1 in drop[k]) / M_PER_MI
            fixes.append(dict(id=k, label=FIXES[k], n=len(idx), mi=round(mi, 1), on=k not in off))
    return used, fixes


# ---------- days ----------

def split_days(pts):
    """Groups points by the local date, with the day starting at 3 AM (so a late walk stays with its day)."""
    days = {}
    for p in pts:
        d = (local(p[0], p[1], p[2]) - timedelta(hours=3)).date().isoformat()
        days.setdefault(d, []).append(p)
    return [(d, ps) for d, ps in sorted(days.items()) if len(ps) >= 5]


def smooth_ele(pts, k=4):
    el = [p[3] for p in pts]
    if any(e is None for e in el):
        known = [e for e in el if e is not None]
        fill = known[0] if known else 0.0
        el2 = []
        for e in el:
            fill = e if e is not None else fill
            el2.append(fill)
        el = el2
    return [st.fmean(el[max(0, i - k):i + k + 1]) for i in range(len(el))]


def expected_kmh(grade, curve):
    for a, b, v in curve:
        if a <= grade < b:
            return v
    return curve[0][2] if grade < 0 else curve[-1][2]


def day_stats(date, pts, curve, wobble=True):
    """Distance, climb, time moving, breaks, and how your pace compared with your usual pace on that slope."""
    sm = smooth_ele(pts)
    has_ele = any(p[3] is not None for p in pts)
    gain = loss = 0.0
    ref = sm[0]
    for v in sm:
        if v - ref > 5:
            gain += v - ref
            ref = v
        elif ref - v > 5:
            loss += ref - v
            ref = v
    gaps = [pts[i + 1][0] - pts[i][0] for i in range(len(pts) - 1)]
    med_dt = st.median(gaps) if gaps else 1
    sparse = med_dt > 45
    max_dt = max(180, 3 * med_dt)
    dist = moving = 0.0
    breaks = []
    stop_start = None
    stop_i = 0
    chunks = []
    cd = ct = 0.0
    ce = sm[0]
    first_move = last_move = None
    seg_speed = [0.0] * len(pts)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        d = hav_m(a[1], a[2], b[1], b[2])
        dt = b[0] - a[0]
        if dt <= 0:
            continue
        v = d / dt * 3.6
        is_moving = 0.6 < v < 9 and dt <= max_dt
        seg_speed[i] = v if is_moving else 0.0
        if is_moving or not wobble:
            dist += d
        if is_moving:
            moving += dt
            first_move = first_move if first_move is not None else a[0]
            last_move = b[0]
            if stop_start is not None:
                dur = a[0] - stop_start
                if dur >= 600:
                    breaks.append(dict(t=stop_start, min=round(dur / 60), lat=pts[stop_i][1], lon=pts[stop_i][2],
                                       ele_ft=round(sm[stop_i] * FT_PER_M) if has_ele else None))
                stop_start = None
            cd += d
            ct += dt
            if cd >= 250:
                g = (sm[i + 1] - ce) / cd * 100
                sp = cd / 1000 / (ct / 3600)
                chunks.append(dict(t=b[0], grade=g, kmh=sp, rel=sp / expected_kmh(g, curve), ele=sm[i + 1]))
                cd = ct = 0.0
                ce = sm[i + 1]
        else:
            if stop_start is None:
                stop_start, stop_i = a[0], i
            cd = ct = 0.0
            ce = sm[i + 1]
    lat0, lon0 = pts[0][1], pts[0][2]
    for b in breaks:
        b["clock"] = clock(b["t"], b["lat"], b["lon"])
    rel = st.median(c["rel"] for c in chunks) if len(chunks) >= 4 and not sparse else None
    t0 = first_move or pts[0][0]
    t1 = last_move or pts[-1][0]
    return dict(
        date=date, t0_min=round(local(pts[0][0], lat0, lon0).hour * 60 + local(pts[0][0], lat0, lon0).minute
                                 + local(pts[0][0], lat0, lon0).second / 60, 1),
        weekday=local(pts[0][0], lat0, lon0).strftime("%a"),
        start=clock(t0, lat0, lon0), end=clock(t1, pts[-1][1], pts[-1][2]),
        mi=round(dist / M_PER_MI, 1), gain_ft=round(gain * FT_PER_M) if has_ele else None,
        loss_ft=round(loss * FT_PER_M) if has_ele else None,
        high_ft=round(max(sm) * FT_PER_M) if has_ele else None, low_ft=round(min(sm) * FT_PER_M) if has_ele else None,
        moving_h=round(moving / 3600, 1), out_h=round((t1 - t0) / 3600, 1),
        mph=round(dist / M_PER_MI / (moving / 3600), 1) if moving > 600 else None,
        pace_pct=round(rel * 100) if rel else None, sparse=sparse,
        breaks=breaks, chunks=chunks, seg_speed=seg_speed, ele=sm,
        first=[pts[0][1], pts[0][2]], last=[pts[-1][1], pts[-1][2]],
        pace_am=_pct([c["rel"] for c in chunks if local(c["t"], lat0, lon0).hour < 12]),
        pace_pm=_pct([c["rel"] for c in chunks if local(c["t"], lat0, lon0).hour >= 12]),
        pace_up=_pct([c["rel"] for c in chunks if c["grade"] >= 8]),
        pace_down=_pct([c["rel"] for c in chunks if c["grade"] <= -8]),
        pace_flat=_pct([c["rel"] for c in chunks if -3 <= c["grade"] < 3]),
    )


def _pct(xs):
    return round(st.median(xs) * 100) if len(xs) >= 3 else None


# ---------- the whole trip ----------

def analyze(pts, curve=None, off=()):
    """Everything the Trip screen shows: cleaned line by day, day stats, breaks, missing days, insights."""
    curve = curve or DEFAULT_CURVE
    used, fixes = clean(pts, off)
    days = []
    for date, dp in split_days(used):
        ds = day_stats(date, dp, curve, wobble="wobble" not in off)
        ds["line"] = display_line(dp, ds)
        days.append(ds)
    if days and any(b for d in days for b in d["breaks"]):
        fixes.append(dict(id="wobble", label=FIXES["wobble"], n=None, mi=None, on="wobble" not in off))
    for i, d in enumerate(days):
        d["n"] = i + 1
    missing = []
    for a, b in zip(days, days[1:]):
        gap = (datetime.fromisoformat(b["date"]) - datetime.fromisoformat(a["date"])).days
        if 1 < gap <= 4:
            moved = hav_m(a["last"][0], a["last"][1], b["first"][0], b["first"][1]) / M_PER_MI
            for k in range(1, gap):
                md = (datetime.fromisoformat(a["date"]) + timedelta(days=k)).date().isoformat()
                missing.append(dict(date=md, after=a["n"], moved_mi=round(moved, 1)))
    for d in days:
        for k in ("chunks", "seg_speed", "ele"):
            d.pop(k, None)
    tot = dict(mi=round(sum(d["mi"] for d in days), 1),
               gain_ft=sum(d["gain_ft"] or 0 for d in days),
               high_ft=max((d["high_ft"] or 0 for d in days), default=None),
               moving_h=round(sum(d["moving_h"] for d in days), 1),
               days=len(days) + len(missing))
    res = dict(days=days, missing=missing, fixes=fixes, total=tot, version=VERSION)
    res["insights"] = insights(res)
    return res


def display_line(dp, ds):
    """Points for the map, about every 20 m: [lon, lat, ele_ft, minutes into the day, mph, slope %]."""
    sm = ds["ele"]
    sp = ds["seg_speed"]
    has_ele = ds["high_ft"] is not None
    out = []
    last = None
    t0 = dp[0][0]
    for i, p in enumerate(dp):
        if last is not None and i < len(dp) - 1 and hav_m(last[1], last[2], p[1], p[2]) < 20:
            continue
        lo, hi = max(0, i - 6), min(len(dp) - 1, i + 6)
        moving = [s for s in sp[lo:hi] if s > 0]
        mph = round(st.fmean(moving) / 1.609, 1) if moving else 0
        dd = sum(hav_m(dp[k][1], dp[k][2], dp[k + 1][1], dp[k + 1][2]) for k in range(lo, hi))
        slope = round((sm[hi] - sm[lo]) / dd * 100) if dd > 15 and has_ele else 0
        out.append([round(p[2], 6), round(p[1], 6), round(sm[i] * FT_PER_M) if has_ele else None,
                    round((p[0] - t0) / 60, 1), mph, max(-60, min(60, slope))])
        last = p
    return out


def insights(res):
    """A few plain sentences. Only things the tracks clearly show."""
    days = [d for d in res["days"] if d["mi"] >= 0.5]
    out = []
    if not days:
        return out
    if len(days) == 1:
        d = days[0]
        if d["pace_pct"]:
            out.append(f"You walked at {d['pace_pct']}% of your usual pace for this kind of ground.")
    else:
        longest = max(days, key=lambda d: d["mi"])
        out.append(f"Day {longest['n']} was the longest: {longest['mi']} miles in {longest['moving_h']} hours of walking.")
        if all(d["gain_ft"] is not None for d in days):
            climb = max(days, key=lambda d: d["gain_ft"])
            if climb["gain_ft"] > 800 and climb is not longest:
                out.append(f"Day {climb['n']} had the most climbing: {climb['gain_ft']:,} feet.")
        hrs = [d["moving_h"] for d in days if d["moving_h"] >= 0.5]
        if len(hrs) >= 3:
            out.append(f"Your walking days ran {min(hrs)} to {max(hrs)} hours of moving time.")
        paced = [d for d in days if d["pace_pct"]]
        if len(paced) >= 3:
            first, last = paced[0], paced[-1]
            mid = [d["pace_pct"] for d in paced[1:-1]]
            if last["pace_pct"] > max(mid) and last["pace_pct"] >= first["pace_pct"]:
                out.append(f"The last day was your fastest ({last['pace_pct']}% of your usual pace), "
                           "so the slower days in the middle were the ground, not tiredness.")
            elif all(b["pace_pct"] <= a["pace_pct"] + 3 for a, b in zip(paced, paced[1:])) and last["pace_pct"] < first["pace_pct"] - 10:
                out.append("Your pace dropped a little each day. That can be tiredness, or rougher ground later in the trip.")
            if first["pace_pct"] < st.median(mid or [last["pace_pct"]]) - 5:
                out.append(f"Day 1 was slower than the days after it ({first['pace_pct']}% of usual), which is normal with a full pack.")
            slow = min(paced, key=lambda d: d["pace_pct"])
            if slow is not first and slow is not last and slow["pace_pct"] < st.median(d["pace_pct"] for d in paced) - 10:
                why = ""
                if slow.get("pace_up") and slow["pace_up"] < 80:
                    why = " Most of that was on the steep climbs."
                elif slow["high_ft"] and slow["high_ft"] == res["total"]["high_ft"]:
                    why = " It was also your highest day."
                out.append(f"Day {slow['n']} was the slowest for the ground ({slow['pace_pct']}% of usual).{why}")
    br = [(d, b) for d in days for b in d["breaks"] if b["min"] < 600]
    if br:
        d, b = max(br, key=lambda x: x[1]["min"])
        if b["min"] >= 45:
            out.append(f"Longest break: {_dur(b['min'])} on day {d['n']}, starting at {b['clock']}.")
    for m in res["missing"]:
        out.append(f"No track for {_nice_date(m['date'])}. Your next camp was {m['moved_mi']} miles from the last one."
                   if m["moved_mi"] >= 0.3 else f"No track for {_nice_date(m['date'])}. You stayed in the same camp.")
    am = [d["pace_am"] for d in days if d.get("pace_am")]
    pm = [d["pace_pm"] for d in days if d.get("pace_pm")]
    if len(am) >= 2 and len(pm) >= 2 and abs(st.median(am) - st.median(pm)) >= 10:
        better = "mornings" if st.median(am) > st.median(pm) else "afternoons"
        out.append(f"You moved better in the {better} on this trip.")
    return out


def _dur(m):
    h, mm = divmod(int(m), 60)
    hours = f"{h} hour" + ("s" if h > 1 else "")
    return f"{hours} {mm} min" if h and mm else hours if h else f"{mm} min"


def _nice_date(iso):
    d = datetime.fromisoformat(iso)
    return d.strftime("%B %d").replace(" 0", " ")


# ---------- your usual pace ----------

def pace_curve(all_points):
    """Your usual speed by slope from many trips: median km/h of 250 m moving stretches in each slope band."""
    bins = {b: [] for b in CURVE_BINS}
    for pts in all_points:
        used, _ = clean(pts)
        for date, dp in split_days(used):
            ds = day_stats(date, dp, DEFAULT_CURVE)
            if ds["sparse"]:
                continue
            for c in ds["chunks"]:
                for a, b in CURVE_BINS:
                    if a <= c["grade"] < b:
                        bins[(a, b)].append(c["kmh"])
    curve = []
    for (a, b), default in zip(CURVE_BINS, DEFAULT_CURVE):
        v = bins[(a, b)]
        curve.append((a, b, round(st.median(v), 2) if len(v) >= 20 else default[2]))
    n = sum(len(v) for v in bins.values())
    return curve, n


def group_summary(rows):
    """Plain sentences about several trips. rows: dict(name, start, analysis)."""
    out = []
    multi = [r for r in rows if len(r["analysis"]["days"]) >= 3]
    if len(rows) >= 2:
        mph = [(r, st.fmean(d["mph"] for d in r["analysis"]["days"] if d["mph"])) for r in rows
               if any(d["mph"] for d in r["analysis"]["days"])]
        if len(mph) >= 2:
            fast = max(mph, key=lambda x: x[1])
            slow = min(mph, key=lambda x: x[1])
            out.append(f"Fastest walking: {fast[0]['name']} ({fast[1]:.1f} mph). Slowest: {slow[0]['name']} ({slow[1]:.1f} mph).")
    if len(multi) >= 2:
        hrs = [d["moving_h"] for r in multi for d in r["analysis"]["days"] if d["moving_h"] >= 1]
        if hrs:
            out.append(f"On multi-day trips you usually walk {st.median(hrs):.1f} hours a day "
                       f"(most days between {sorted(hrs)[len(hrs) // 5]} and {sorted(hrs)[len(hrs) * 4 // 5]}).")
        outs = [r for r in multi if _paced(r)[-1] > max(_paced(r)[1:-1] or [0]) ]
        if len(outs) >= max(2, len(multi) * 2 // 3):
            out.append(f"On {len(outs)} of {len(multi)} trips the hike out was your fastest day.")
        slow1 = [r for r in multi if len(_paced(r)) >= 3 and _paced(r)[0] < st.median(_paced(r)[1:])]
        if len(slow1) >= max(2, len(multi) * 2 // 3):
            out.append(f"On {len(slow1)} of {len(multi)} trips day 1 was slower than the days after it.")
    return out


def _paced(r):
    return [d["pace_pct"] for d in r["analysis"]["days"] if d["pace_pct"]] or [0]
