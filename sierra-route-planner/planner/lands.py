"""Land managers, designations, boundary crossings and permit guidance.

Boundaries come from the GU_Reserve layer of the same free USGS TopoMapVector
packages the area build already downloads (national forests, national parks,
wilderness areas, with the managing agency), so no extra download is needed.
Permit facts come from data/sierra_reference.json, gathered from official
pages (each fact carries its source and the date it was read). Rules change:
the plan always says to confirm on the official page before you go.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from .settings import M_PER_MI

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "data" / "sierra_reference.json"

KIND = {671: "National Forest", 674: "National Park", 675: "Wilderness"}


def save_boundaries(vector_files, out_path: Path):
    """Extract forest, park and wilderness polygons from the quad packages."""
    import pandas as pd
    import pyogrio

    parts = []
    for _, gpkg in vector_files:
        try:
            df = pyogrio.read_dataframe(gpkg, layer="GU_Reserve")
        except Exception:  # noqa: BLE001
            continue
        if df is not None and len(df):
            parts.append(df)
    feats = []
    if parts:
        df = pd.concat(parts, ignore_index=True)
        df = df[df.geometry.notna()]
        df["FType"] = df["FType"].astype(int)
        df = df[df["FType"].isin(KIND)]
        df = df.to_crs(4326)
        # one feature per unit name (quads clip the same unit into pieces)
        for (name, ftype), grp in df.groupby(["Name", "FType"]):
            geom = grp.geometry.union_all() if hasattr(grp.geometry, "union_all") else grp.geometry.unary_union
            agency = str(grp["OwnerOrManagingAgency_desc"].iloc[0]) if "OwnerOrManagingAgency_desc" in grp else ""
            feats.append({"type": "Feature",
                          "properties": {"name": name, "kind": KIND[ftype], "agency": agency},
                          "geometry": geom.simplify(0.00005).__geo_interface__})
    out_path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    return len(feats)


def load_reference():
    if REFERENCE.exists():
        return json.loads(REFERENCE.read_text(encoding="utf-8"))
    return {}


# ------------------------------------------------------------ on the route
class Lands:
    """Which units each route point lies in."""

    def __init__(self, area_dir: Path, grid):
        self.units = []
        self.manager = np.zeros(grid.shape, np.int16)     # forest or park id
        self.wild = np.zeros(grid.shape, np.int16)        # wilderness id
        p = area_dir / "boundaries.geojson"
        if not p.exists():
            return
        from rasterio.features import rasterize
        from shapely.geometry import shape
        from shapely.ops import transform as stransform
        from pyproj import Transformer
        tr = Transformer.from_crs(4326, grid.crs, always_xy=True).transform
        fc = json.loads(p.read_text(encoding="utf-8"))
        man, wil = [], []
        for f in fc["features"]:
            self.units.append(f["properties"])
            uid = len(self.units)
            g = stransform(tr, shape(f["geometry"]))
            (wil if f["properties"]["kind"] == "Wilderness" else man).append((g, uid))
        # parks drawn after forests, so a park wins where data overlap slightly
        man.sort(key=lambda x: self.units[x[1] - 1]["kind"] == "National Park")
        if man:
            self.manager = rasterize(man, out_shape=grid.shape, transform=grid.transform, fill=0, dtype="int16")
        if wil:
            self.wild = rasterize(wil, out_shape=grid.shape, transform=grid.transform, fill=0, dtype="int16")
        # boundary layers don't line up exactly: inside a wilderness, a cell with no forest or park
        # takes the agency that manages most of that wilderness (Yosemite Wilderness -> the park)
        for wid in np.unique(self.wild[self.wild > 0]):
            inside = self.wild == wid
            vals = self.manager[inside]
            vals = vals[vals > 0]
            if vals.size:
                gap = inside & (self.manager == 0)
                self.manager[gap] = np.bincount(vals).argmax()

    @property
    def available(self):
        return bool(self.units)

    def label(self, mid, wid):
        parts = []
        if mid:
            parts.append(self.units[mid - 1]["name"])
        if wid:
            parts.append(self.units[wid - 1]["name"])
        return " / ".join(parts) if parts else "outside mapped units"

    def along(self, P, days):
        """Segments of the route by unit, and the boundary crossings."""
        if not self.available:
            return [], []
        m = self.manager[P.rows, P.cols]
        w = self.wild[P.rows, P.cols]
        key = m.astype(np.int32) * 1000 + w
        # ignore flicker shorter than ~100 m along a boundary
        segs, start = [], 0
        for i in range(1, len(key) + 1):
            if i == len(key) or key[i] != key[start]:
                segs.append([start, i - 1, int(m[start]), int(w[start])])
                start = i
        merged = []
        for s in segs:
            if merged and (P.dist[s[1]] - P.dist[s[0]] < 100) and s is not segs[-1]:
                merged[-1][1] = s[1]
                continue
            if merged and merged[-1][2] == s[2] and merged[-1][3] == s[3]:
                merged[-1][1] = s[1]
            else:
                merged.append(s)
        out, crossings = [], []

        def day_of(i):
            for d in days:
                if d["start_i"] <= i <= d["end_i"]:
                    return d["day"]
            return days[-1]["day"] if days else 1

        for k, (i0, i1, mid, wid) in enumerate(merged):
            out.append(dict(start_mile=float(P.dist[i0] / M_PER_MI), end_mile=float(P.dist[i1] / M_PER_MI),
                            manager=self.units[mid - 1]["name"] if mid else "",
                            agency=self.units[mid - 1]["agency"] if mid else "",
                            wilderness=self.units[wid - 1]["name"] if wid else "",
                            label=self.label(mid, wid)))
            if k:
                prev = merged[k - 1]
                crossings.append(dict(i=int(i0), mile=float(P.dist[i0] / M_PER_MI), day=day_of(i0),
                                      lon=float(P.lon[i0]), lat=float(P.lat[i0]),
                                      from_=self.label(prev[2], prev[3]), to=self.label(mid, wid)))
        return out, crossings

    def at(self, grid, lon, lat):
        r, c = grid.lonlat_to_rc(lon, lat)
        r, c = int(r), int(c)
        if not (0 <= r < grid.shape[0] and 0 <= c < grid.shape[1]):
            return ""
        return self.label(int(self.manager[r, c]), int(self.wild[r, c]))


# --------------------------------------------------------------- permits
def _norm(s):
    return re.sub(r"[^a-z]", "", s.lower())


def permit_area_for(name, ref):
    """Match a unit name like 'Emigrant Wilderness' or 'Yosemite National Park'
    to an entry in the reference file."""
    n = _norm(name)
    for pa in ref.get("permit_areas", []):
        pn = _norm(pa["name"])
        if pn and (pn in n or n in pn):
            return pa
        # 'Yosemite Wilderness' and 'Yosemite National Park' share one permit system
        first = _norm(pa["name"].split()[0])
        if first and n.startswith(first) and first not in ("john", "sequoia"):
            return pa
    if "kingscanyon" in n or "sequoia" in n:
        for pa in ref.get("permit_areas", []):
            if pa["key"] == "sequoia_kings_canyon":
                return pa
    return None


def find_trailhead(text, ref):
    if not text:
        return None
    n = _norm(text)
    for th in ref.get("trailheads", []):
        if _norm(th["name"]).startswith(n) or n.startswith(_norm(th["name"])):
            return th
    return None
