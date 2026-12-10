"""Trip logistics: horse or mule pack-in, permits, trailheads and car shuttles.

Facts come from data/sierra_reference.json (official and pack-station pages,
each with its source and the date read). This module never books, reserves,
pays or contacts anyone; it tells you who to contact and what to ask.
"""
from __future__ import annotations

import json
import math
import re
import urllib.parse
from datetime import timedelta

from .lands import load_reference, permit_area_for


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _loose(s):
    """Normalized name with filler words removed, for matching 'Emigrant Lake'
    against 'Emigrant Lake (Pack drop)' or 'Emigrant Meadow (Lake)'."""
    return _norm(re.sub(r"\(.*?\)", "", s or ""))


# ------------------------------------------------------------- pack stations
def find_station(text, ref):
    n = _norm(text)
    best = None
    for st in ref.get("pack_stations", []):
        names = [st["name"]] + st.get("serves_trailheads", [])
        if any(n and (n in _norm(x) or _norm(x).startswith(n)) for x in names):
            best = st
            break
    return best


def stations_for(ref, area_key=None):
    out = []
    for st in ref.get("pack_stations", []):
        if area_key is None or area_key in st.get("area_keys", []):
            out.append(st)
    return out


def drop_check(station, drop_name):
    """Is this drop point one the station publishes? Returns (dest or None, note)."""
    want = _loose(drop_name)
    for d in station.get("published_destinations", []):
        if _loose(d["name"]) == want:
            mi = d.get("miles_from_trailhead")
            return d, (f"on {station['name']}'s published list"
                       + (f", {mi:g} mi from the trailhead" if mi else "") + (f" ({d['notes']})" if d.get("notes") else ""))
    for d in station.get("published_destinations", []):
        if want and (want in _loose(d["name"]) or _loose(d["name"]) in want):
            mi = d.get("miles_from_trailhead")
            return d, (f"matches '{d['name']}' on {station['name']}'s published list"
                       + (f", {mi:g} mi" if mi else ""))
    return None, (f"'{drop_name}' is not on {station['name']}'s published destinations: check with the station "
                  f"whether they go there and how far they will take you one way")


def pack_in_plan(pack_in, ref):
    """Resolve the pack-in settings into a stock leg description."""
    st = find_station(pack_in.get("station", ""), ref)
    if not st:
        names = ", ".join(s["name"] for s in ref.get("pack_stations", []))
        raise SystemExit(f"Pack station '{pack_in.get('station')}' is not in the reference list. Known: {names}")
    dest, note = drop_check(st, pack_in["drop"])
    warn = []
    if dest is None:
        warn.append(note)
    mi = (dest or {}).get("miles_from_trailhead")
    if mi and mi > 20:
        warn.append(f"{pack_in['drop']} is {mi:g} mi from the trailhead: the ride in may take more than a day; "
                    f"ask {st['name']} how they schedule it.")
    if st.get("one_way_drop_offered") is not True:
        warn.append(f"{st['name']}: one-way drops are {st.get('one_way_drop_offered')}: check with the station.")
    return dict(station=st["name"], site=st.get("official_or_own_site", ""), trailhead=(st.get("serves_trailheads") or [""])[0],
                drop=pack_in["drop"], drop_listed=dest is not None, drop_note=note,
                miles=(dest or {}).get("miles_from_trailhead"), range_note=st.get("max_range_note", ""),
                one_way=st.get("one_way_drop_offered"), one_way_detail=st.get("one_way_detail", ""),
                pricing=st.get("pricing", ""), season=st.get("season", ""),
                hike_same_day=bool(pack_in.get("hike_same_day", False)),
                questions=ref.get("booking_questions_one_way", {}).get("questions", []),
                sources=st.get("sources", []), warnings=warn)


# ----------------------------------------------------------------- trailheads
def find_trailhead(text, ref):
    if not text:
        return None
    n = _loose(text)
    for th in ref.get("trailheads", []):
        if _loose(th["name"]).startswith(n) or n.startswith(_loose(th["name"])):
            return th
    return None


def nearest_trailhead(lon, lat, ref, max_km=3.0):
    best = None
    for th in ref.get("trailheads", []):
        if th.get("lat") is None:
            continue
        d = haversine_km(lon, lat, th["lon"], th["lat"])
        if d <= max_km and (best is None or d < best[0]):
            best = (d, th)
    return best[1] if best else None


def haversine_km(lon1, lat1, lon2, lat2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


# -------------------------------------------------------------------- shuttle
OSRM = "https://router.project-osrm.org/route/v1/driving/"


def drive(a, b, cache=None, online=False):
    """Car drive between two trailheads. Uses the cached result, or the public
    OSRM demo router when online is True (light, personal use)."""
    key = f"{a['lat']:.4f},{a['lon']:.4f}>{b['lat']:.4f},{b['lon']:.4f}"
    if cache is not None and key in cache:
        return cache[key]
    out = None
    if online:
        try:
            import ssl
            import urllib.request
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:  # noqa: BLE001
                ctx = ssl.create_default_context()
            url = f"{OSRM}{a['lon']},{a['lat']};{b['lon']},{b['lat']}?overview=false"
            req = urllib.request.Request(url, headers={"User-Agent": "sierra-route-planner/0.3"})
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                j = json.loads(r.read().decode())
            rt = j["routes"][0]
            out = dict(miles=round(rt["distance"] / 1609.344, 1), hours=round(rt["duration"] / 3600, 1),
                       source="OpenStreetMap road data via the OSRM demo router (cars, no traffic or road closures)")
        except Exception as exc:  # noqa: BLE001
            out = dict(error=str(exc))
    if cache is not None and out and "error" not in out:
        cache[key] = out
    return out


def directions_link(a, b):
    return ("https://www.google.com/maps/dir/?api=1&travelmode=driving&origin="
            + urllib.parse.quote(f"{a['lat']},{a['lon']}") + "&destination=" + urllib.parse.quote(f"{b['lat']},{b['lon']}"))


def shuttle_plan(entry, exit_, ref, cache, online):
    if not entry or not exit_ or entry.get("lat") is None or exit_.get("lat") is None:
        return None
    if _norm(entry["name"]) == _norm(exit_["name"]):
        return dict(loop=True)
    d = drive(entry, exit_, cache, online)
    # match a shuttle only on a trailhead's own distinctive name (not words like "Meadows" or "Lake")
    generic = {"meadow", "meadows", "lake", "lakes", "creek", "camp", "trailhead", "national", "forest", "pass",
               "highway", "springs", "canyon", "river", "valley", "station", "cabin", "pocket", "little"}
    words = set()
    for th in (entry, exit_):
        nm = re.sub(r"\(.*?\)", "", th["name"])
        ws = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", nm)]
        key = [w for w in ws if w not in generic]
        if key:
            words.add(" ".join(ws))      # the full name, e.g. "kennedy meadows"
            words |= {w for w in key if len(w) >= 6}
    shuttles = [s for s in ref.get("shuttles", []) if any(re.search(r"\b" + re.escape(w) + r"\b", (s["serves"] + " " + s.get("notes", "")).lower()) for w in words)]
    return dict(loop=False, entry=entry["name"], exit=exit_["name"],
                straight_mi=round(haversine_km(entry["lon"], entry["lat"], exit_["lon"], exit_["lat"]) / 1.609344, 1),
                drive=d, link=directions_link(entry, exit_), shuttles=shuttles)


# -------------------------------------------------------------------- permits
def permit_plan(entry_unit, crossed_units, entry_th, ref):
    """Which agency issues the permit, and the rules of every area crossed."""
    issuing = permit_area_for(entry_unit, ref) if entry_unit else None
    if entry_th and entry_th.get("area_key"):
        k = entry_th["area_key"]
        issuing = next((p for p in ref.get("permit_areas", []) if p["key"] == k), issuing)
    crossed, seen = [], set()
    for u in crossed_units:
        pa = permit_area_for(u, ref)
        if pa and pa["key"] not in seen:
            seen.add(pa["key"])
            crossed.append(pa)
    if issuing and issuing["key"] not in seen:
        crossed.insert(0, issuing)
    return dict(issuing=issuing, areas=crossed, retrieved=ref.get("retrieved", ""))


def trip_summary_text(title, start_date, n_days, group_size, entry, exit_, pack, nights, crossings, permits, off_trail_pct=None):
    """Plain text you can paste into a permit application or email to a ranger station."""
    L = [f"Trip: {title}"]
    if start_date:
        end = start_date + timedelta(days=n_days - 1)
        L.append(f"Entry date: {start_date:%A, %B %d, %Y}".replace(" 0", " "))
        L.append(f"Exit date: {end:%A, %B %d, %Y}".replace(" 0", " "))
        L.append(f"Nights: {n_days - 1}")
    else:
        L.append(f"Dates: not set ({n_days - 1} nights). Add --start-date YYYY-MM-DD.")
    L.append(f"Group size: {group_size} people")
    L.append(f"Entry trailhead: {entry['name'] if entry else 'not set (add --entry-trailhead)'}")
    L.append(f"Exit trailhead: {exit_['name'] if exit_ else 'not set (add --exit-trailhead)'}")
    if pack:
        L.append(f"Stock: one-way pack-in with {pack['station']} to {pack['drop']}"
                 + (f" ({pack['miles']:g} mi)" if pack.get("miles") else "") + "; packer and stock may need to be on the permit.")
    if permits.get("issuing"):
        L.append(f"Permit from: {permits['issuing']['manager']}")
    L.append("Itinerary (camps):")
    for n in nights:
        L.append(f"  Night {n['night']}" + (f" ({n['date']})" if n.get("date") else "") + f": {n['where']}, "
                 f"{n['elev_ft']:,.0f} ft, {n['lat']:.5f}, {n['lon']:.5f}" + (f" [{n['land']}]" if n.get("land") else ""))
    if crossings:
        L.append("Boundary crossings:")
        for c in crossings:
            L.append(f"  Day {c['day']}, mile {c['mile']:.1f}: {c['from_']} into {c['to']}")
    if off_trail_pct is not None:
        L.append(f"Route: about {off_trail_pct:.0f}% cross-country, {100 - off_trail_pct:.0f}% on trail; GPX available.")
    return "\n".join(L)
