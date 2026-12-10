"""GNIS place names: resolve waypoints, name passes, build trip-report searches."""
from __future__ import annotations

import csv
import math
import re
import urllib.parse
from pathlib import Path


class Names:
    def __init__(self, path: Path):
        with open(path, encoding="utf-8") as f:
            self.rows = [dict(name=r["name"], cls=r["feature_class"], lat=float(r["lat"]),
                              lon=float(r["lon"]), quad=r["quad"]) for r in csv.DictReader(f)]

    def resolve(self, text: str):
        """'Pingree Lake' or '38.1344,-119.7986' -> (lon, lat, label)."""
        m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", text)
        if m:
            lat, lon = float(m.group(1)), float(m.group(2))
            return lon, lat, f"{lat:.5f}, {lon:.5f}"
        hits = [r for r in self.rows if r["name"].lower() == text.strip().lower()]
        if not hits:
            close = [r["name"] for r in self.rows if text.strip().lower() in r["name"].lower()]
            raise KeyError(f"'{text}' is not a place name in this area."
                           + (f" Did you mean: {', '.join(sorted(set(close))[:8])}?" if close else ""))
        if len(hits) > 1:
            print(f"  note: {len(hits)} places named '{text}' in this area; using the first ({hits[0]['quad']} quad)")
        h = hits[0]
        return h["lon"], h["lat"], h["name"]

    def nearest(self, lon, lat, classes=None, max_m=1500):
        best = None
        for r in self.rows:
            if classes and r["cls"] not in classes:
                continue
            d = haversine_m(lon, lat, r["lon"], r["lat"])
            if d <= max_m and (best is None or d < best[0]):
                best = (d, r)
        if not best:
            return None
        d, r = best
        return dict(name=r["name"], cls=r["cls"], dist_m=d,
                    bearing=compass(bearing_deg(r["lon"], r["lat"], lon, lat)))

    def describe(self, lon, lat):
        """Human description of a spot, e.g. 'Brown Bear Pass' or 'saddle 0.4 mi NE of Granite Dome'."""
        gap = self.nearest(lon, lat, {"Gap"}, 600)
        if gap:
            return gap["name"]
        ref = self.nearest(lon, lat, {"Summit", "Lake", "Ridge"}, 3000)
        if ref:
            mi = ref["dist_m"] / 1609.344
            return f"{mi:.1f} mi {ref['bearing']} of {ref['name']}"
        return f"{lat:.4f}, {lon:.4f}"


def haversine_m(lon1, lat1, lon2, lat2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def bearing_deg(lon1, lat1, lon2, lat2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def compass(deg):
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg + 22.5) // 45) % 8]


TRIP_REPORT_SITES = ["highsierratopix.com", "peakbagger.com", "summitpost.org"]


def trip_report_searches(place: str, region: str):
    q = f'"{place}" {region} cross-country trip report'
    out = [("Web", "https://duckduckgo.com/?q=" + urllib.parse.quote(q))]
    for site in TRIP_REPORT_SITES:
        out.append((site, "https://duckduckgo.com/?q=" + urllib.parse.quote(f'"{place}" site:{site}')))
    return q, out
