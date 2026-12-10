"""Say in plain words what a revision changed."""
import math

from .logistics import haversine_km

LABELS = {
    "day_shape": "day shape", "longest_day": "longest day", "shortest_day": "shortest day",
    "shape_strength": "how much longer or shorter", "day_weights": "day factors", "max_day_hours": "most hours in a day",
    "day_hours": "fixed day lengths", "camps": "chosen camps", "miles_per_day": "miles per day", "days": "number of days",
    "camp_water": "camp water", "camp_prefer_lakes": "lakes to aim for", "camp_avoid_lakes": "lakes to avoid",
    "start_date": "start date", "pack_in": "pack-in", "avoid_repeat": "avoid past tracks", "track_roles": "track roles",
    "max_class": "hardest class", "fatigue_per_day": "tiredness per day", "fresh_start": "day 1 freshness",
    "group_size": "group size", "entry_trailhead": "entry trailhead", "exit_trailhead": "exit trailhead",
}


def _fmt(v):
    if v is None:
        return "auto"
    if isinstance(v, dict):
        return ", ".join(f"{k}: {x}" for k, x in v.items()) or "none"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    return str(v)


def settings_diff(old, new):
    rows = []
    for k in new:
        if old.get(k) != new.get(k):
            rows.append((LABELS.get(k, k), _fmt(old.get(k)), _fmt(new.get(k))))
    return rows


def route_diff(old_req, new_req):
    rows = []
    for k in ("start", "via", "end", "loop"):
        if old_req.get(k) != new_req.get(k):
            rows.append((k, _fmt(old_req.get(k)), _fmt(new_req.get(k))))
    return rows


def day_rows(trip):
    out = {}
    if trip.get("pack_in") and trip.get("day_offset"):
        out[1] = dict(miles=0.0, hours=0.0, gain_ft=0.0, camp=f"{trip['pack_in']['drop']} (pack-in)", lat=None, lon=None, stock=True)
    for d in trip["days"]:
        c = d.get("camp") or {}
        out[d["day"]] = dict(miles=d["miles"], hours=d["hours"], gain_ft=d["gain_ft"], camp=c.get("label", "exit"),
                             lat=c.get("lat"), lon=c.get("lon"))
    return out


def compare(old, new, old_settings, new_settings, old_req, new_req):
    """Returns (markdown, sentences)."""
    A, B = day_rows(old), day_rows(new)
    S = []
    nA, nB = len(A), len(B)
    if nA != nB:
        S.append(f"The trip is now {nB} days instead of {nA}.")
    big = []
    L = ["| Day | Miles | Moving h | Gain ft | Camp |", "|---|---|---|---|---|"]
    for d in sorted(set(A) | set(B)):
        a, b = A.get(d), B.get(d)
        if not b:
            L.append(f"| {d} | removed | | | |")
            continue
        if b.get("stock"):
            L.append(f"| {d} | stock | | | {b['camp']} |")
            continue
        if not a:
            L.append(f"| {d} (new) | {b['miles']:.1f} | {b['hours']:.1f} | {b['gain_ft']:,.0f} | {b['camp']} |")
            continue
        dm, dh, dg = b["miles"] - a["miles"], b["hours"] - a["hours"], b["gain_ft"] - a["gain_ft"]
        moved = ""
        if a.get("lat") is not None and b.get("lat") is not None:
            km = haversine_km(a["lon"], a["lat"], b["lon"], b["lat"])
            if km > 0.15:
                moved = f" (moved {km / 1.609344:.1f} mi from {a['camp']})"
        elif a["camp"] != b["camp"]:
            moved = f" (was {a['camp']})"
        L.append(f"| {d} | {b['miles']:.1f} ({dm:+.1f}) | {b['hours']:.1f} ({dh:+.1f}) | {b['gain_ft']:,.0f} ({dg:+,.0f}) | {b['camp']}{moved} |")
        if abs(dh) >= 0.3 or abs(dm) >= 0.5 or moved:
            big.append((abs(dh), d, b, dm, dh, moved))
    per_day = {}
    for d in sorted(set(B) - set(A)):
        b = B[d]
        per_day[d] = (f"New day {d}: {b['miles']:.1f} mi and {b['hours']:.1f} h moving"
                      + (f", camping at {b['camp']}." if b["camp"] != "exit" else ", walking out."))
    for _, d, b, dm, dh, moved in big:
        if b.get("stock"):
            continue
        txt = f"Day {d} is now {b['miles']:.1f} mi and {b['hours']:.1f} h moving ({dm:+.1f} mi, {dh:+.1f} h)"
        if moved:
            txt += f", camping at {b['camp']}{moved}"
        per_day[d] = txt + "."
    S += [per_day[d] for d in sorted(per_day)]
    if not big and nA == nB:
        S.append("The days barely changed.")
    tA, tB = old["totals"], new["totals"]
    if abs(tB["miles"] - tA["miles"]) >= 0.3:
        S.append(f"The whole route is {tB['miles']:.1f} mi ({tB['miles'] - tA['miles']:+.1f}) and {tB['hours']:.1f} h moving "
                 f"({tB['hours'] - tA['hours']:+.1f}).")
    hrs = [b["hours"] for b in B.values() if not b.get("stock")]
    if hrs:
        i_long = max((d for d in B if not B[d].get("stock")), key=lambda d: B[d]["hours"])
        i_short = min((d for d in B if not B[d].get("stock") and B[d]["camp"] != "exit") or [i_long], key=lambda d: B[d]["hours"])
        S.append(f"Longest day: day {i_long} ({B[i_long]['hours']:.1f} h). Shortest: day {i_short} ({B[i_short]['hours']:.1f} h).")
    if old_settings.get("camps") != new_settings.get("camps") and new_settings.get("camps"):
        S.append("A chosen camp splits the trip at that night, so the day shape applies on each side of it.")
    if old_settings.get("day_hours") != new_settings.get("day_hours") and new_settings.get("day_hours"):
        S.append("A fixed day length takes its hours first; the other days share the rest.")
    oa = {o["name"]: o for o in old.get("tracks_overlap", [])}
    for o in new.get("tracks_overlap", []):
        was = f" (was {oa[o['name']]['pct']:.0f}%)" if o["name"] in oa else ""
        S.append(f"The route shares {o['pct']:.0f}% ({o['miles']:.1f} mi) with your track {o['name']}{was}.")
    newwarn = [w for w in new.get("warnings", []) if w not in old.get("warnings", [])]
    gone = [w for w in old.get("warnings", []) if w not in new.get("warnings", [])]
    md = ["# What changed", ""] + S + [""]
    sd = settings_diff(old_settings, new_settings)
    rd = route_diff(old_req, new_req)
    if rd or sd:
        md += ["## Your changes", "", "| Setting | Was | Now |", "|---|---|---|"]
        md += [f"| {k} | {a} | {b} |" for k, a, b in rd + sd]
        md += [""]
    md += ["## Day by day", ""] + L
    if new.get("shape") and new.get("shape") != old.get("shape"):
        md += ["", new["shape"]]
    if newwarn:
        md += ["", "## New warnings", ""] + [f"- {w}" for w in newwarn]
    if gone:
        md += ["", "## Warnings that went away", ""] + [f"- {w}" for w in gone]
    return "\n".join(md) + "\n", S
