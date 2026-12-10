"""Imported GPS tracks (your own past trips, downloaded tracks, OpenStreetMap
public traces) and OpenStreetMap trails.

Tracks live in areas/<area>/tracks/<kind>/*.gpx with an index.json. Each
track has a role the planner uses when routing:

  evidence  someone walked it: the router may use terrain one class steeper
            right on the track, but the track is not otherwise favored
  prefer    as evidence, and travel on it is a little faster (a known line)
  avoid     you have done this one: the router is pushed away from it so the
            new trip differs, but can still use it where it is the only way
            through (a pass, a gap in a cliff band)
  ignore    shown on the map only

Defaults: every kind is "evidence". Change a role for one trip with
--track-role "NAME=avoid", or for all your own tracks with --avoid-repeat.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

ROLES = ("evidence", "prefer", "avoid", "ignore")
KINDS = ("mine", "downloaded", "osm")


def read_gpx(path: Path, blank_unnamed=False):
    """Return list of (name, [(lat, lon), ...]) for every track and route in a GPX file.
    With blank_unnamed, a track with no name gets "" (OSM marks private, unordered points that way)."""
    root = ET.parse(path).getroot()
    ns = {"g": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
    q = (lambda t: f"g:{t}") if ns else (lambda t: t)
    out = []
    for trk in root.findall(q("trk"), ns):
        nm = trk.findtext(q("name"), default="", namespaces=ns) or ("" if blank_unnamed else path.stem)
        pts = []
        for seg in trk.findall(q("trkseg"), ns):
            seg_pts = [(float(p.get("lat")), float(p.get("lon"))) for p in seg.findall(q("trkpt"), ns)]
            if len(seg_pts) >= 2:
                out.append((nm, seg_pts))
            pts += seg_pts
    for rte in root.findall(q("rte"), ns):
        nm = rte.findtext(q("name"), default="", namespaces=ns) or path.stem
        pts = [(float(p.get("lat")), float(p.get("lon"))) for p in rte.findall(q("rtept"), ns)]
        if len(pts) >= 2:
            out.append((nm, pts))
    return out


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:60] or "track"


def import_files(area_dir: Path, files, kind="mine", name=None, role=None):
    tdir = area_dir / "tracks" / kind
    tdir.mkdir(parents=True, exist_ok=True)
    idx = load_index(area_dir)
    added = []
    for f in files:
        f = Path(f)
        segs = read_gpx(f)
        if not segs:
            print(f"  {f.name}: no tracks or routes found, skipped")
            continue
        nm = name if (name and len(files) == 1) else f.stem
        dest = tdir / f"{slug(nm)}.gpx"
        dest.write_bytes(f.read_bytes())
        npts = sum(len(p) for _, p in segs)
        idx = [t for t in idx if t["name"] != nm]
        idx.append(dict(name=nm, kind=kind, file=dest.relative_to(area_dir).as_posix(), points=npts,
                        role=role or "evidence"))
        added.append(nm)
        print(f"  {nm}: {len(segs)} track part(s), {npts} points, kind {kind}")
    save_index(area_dir, idx)
    return added


def load_index(area_dir: Path):
    p = area_dir / "tracks" / "index.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def save_index(area_dir: Path, idx):
    p = area_dir / "tracks" / "index.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(idx, indent=1), encoding="utf-8")


def roles_for(idx, settings):
    """Role of each track for this trip, after the trip's settings."""
    out = {}
    for t in idx:
        r = t.get("role", "evidence")
        if settings.avoid_repeat and t["kind"] == "mine":
            r = "avoid"
        r = settings.track_roles.get(t["name"], r)
        out[t["name"]] = r if r in ROLES else "evidence"
    return out


def track_masks(area_dir: Path, grid, settings):
    """Boolean rasters: cells on 'evidence/prefer' tracks, on 'prefer' tracks,
    and near 'avoid' tracks; plus per-track cell sets for overlap reports."""
    idx = load_index(area_dir)
    shape = grid.shape
    on_ev = np.zeros(shape, bool)
    on_pref = np.zeros(shape, bool)
    near_avoid = np.zeros(shape, bool)
    per = {}
    if not idx:
        return dict(evidence=on_ev, prefer=on_pref, avoid=near_avoid, per=per, roles={}, lines={})
    from pyproj import Transformer
    from scipy import ndimage
    tr = Transformer.from_crs(4326, grid.crs, always_xy=True)
    roles = roles_for(idx, settings)
    lines = {}
    for t in idx:
        f = area_dir / t["file"]
        if not f.exists():
            continue
        cells = np.zeros(shape, bool)
        lines[t["name"]] = []
        for seg_name, pts in read_gpx(f, blank_unnamed=(t["kind"] == "osm")):
            lat = np.array([p[0] for p in pts])
            lon = np.array([p[1] for p in pts])
            x, y = tr.transform(lon, lat)
            if t["kind"] == "osm" and not seg_name:
                # OSM private traces: points only, in no particular order, so don't join them
                r, c = grid.xy_to_rc(np.asarray(x), np.asarray(y))
                inb = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1])
                cells[r[inb], c[inb]] = True
                continue
            lines[t["name"]].append([[round(a, 5), round(b, 5)] for a, b in zip(lat[::3], lon[::3])])
            # densify to half a cell so no cells are skipped between fixes;
            # a jump over 2 km is a GPS glitch or a gap between days, not a line
            d = np.hypot(np.diff(x), np.diff(y))
            xs, ys = [x[:1]], [y[:1]]
            for i in range(len(d)):
                n = max(1, int(d[i] / (grid.res / 2))) if d[i] < 2000 else 1
                xs.append(np.linspace(x[i], x[i + 1], n + 1)[1:])
                ys.append(np.linspace(y[i], y[i + 1], n + 1)[1:])
            xs, ys = np.concatenate(xs), np.concatenate(ys)
            ok = np.isfinite(xs)
            r, c = grid.xy_to_rc(xs[ok], ys[ok])
            inb = (r >= 0) & (r < shape[0]) & (c >= 0) & (c < shape[1])
            cells[r[inb], c[inb]] = True
        cells = ndimage.binary_dilation(cells, iterations=1)       # GPS noise, ~15 m
        per[t["name"]] = cells
        role = roles[t["name"]]
        if role in ("evidence", "prefer"):
            on_ev |= cells
        if role == "prefer":
            on_pref |= cells
        if role == "avoid":
            on_ev |= cells
            near_avoid |= ndimage.binary_dilation(cells, iterations=max(1, int(settings.avoid_radius_m / grid.res)))
    return dict(evidence=on_ev, prefer=on_pref, avoid=near_avoid, per=per, roles=roles, lines=lines)


def overlap_report(P, masks, grid):
    """Share of the planned route that lies on each imported track."""
    from scipy import ndimage
    out = []
    for name, cells in masks["per"].items():
        near = ndimage.binary_dilation(cells, iterations=1)
        on = near[P.rows, P.cols]
        if on.any():
            step = np.diff(P.dist, prepend=P.dist[0])
            out.append(dict(name=name, role=masks["roles"].get(name, ""), pct=float(100 * step[on].sum() / P.dist[-1]),
                            miles=float(step[on].sum() / 1609.344)))
    out.sort(key=lambda x: -x["pct"])
    return out


# ------------------------------------------------------------ OpenStreetMap
OVERPASS = "https://overpass-api.de/api/interpreter"
OSM_API = "https://api.openstreetmap.org/api/0.6"
OSM_UA = "sierra-route-planner/0.3 (personal trip planner; one-time area download)"


def _http(url, data=None, timeout=180):
    import ssl
    import urllib.parse
    import urllib.request
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        ctx = ssl.create_default_context()
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": OSM_UA})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read()


def overpass_query(bbox):
    w, s, e, n = bbox
    return (f"[out:json][timeout:120];"
            f"way[\"highway\"~\"^(path|footway|track|bridleway|steps)$\"]({s},{w},{n},{e});"
            f"out tags geom;")


def osm_trails_geojson(overpass_json):
    feats = []
    for el in overpass_json.get("elements", []):
        if el.get("type") != "way" or "geometry" not in el:
            continue
        tags = el.get("tags", {})
        coords = [[g["lon"], g["lat"]] for g in el["geometry"]]
        if len(coords) < 2:
            continue
        feats.append({"type": "Feature",
                      "properties": {"kind": "osm_trail", "name": tags.get("name", ""), "highway": tags.get("highway", ""),
                                     "sac_scale": tags.get("sac_scale", ""), "informal": tags.get("informal", ""),
                                     "osm_id": el.get("id")},
                      "geometry": {"type": "LineString", "coordinates": coords}})
    return {"type": "FeatureCollection", "features": feats,
            "attribution": "(c) OpenStreetMap contributors, ODbL 1.0, openstreetmap.org/copyright"}


def fetch_osm(area_dir: Path, bbox, traces=True, max_pages=20, http=_http):
    """One-time download of OSM trails (Overpass) and public GPS traces (OSM API)."""
    import time
    report = {}
    data = http(OVERPASS, {"data": overpass_query(bbox)})
    gj = osm_trails_geojson(json.loads(data.decode("utf-8")))
    (area_dir / "osm_trails.geojson").write_text(json.dumps(gj), encoding="utf-8")
    report["osm_trails"] = len(gj["features"])
    if traces:
        w, s, e, n = bbox
        tdir = area_dir / "tracks" / "osm"
        tdir.mkdir(parents=True, exist_ok=True)
        pages = []
        for page in range(max_pages):
            try:
                gpx = http(f"{OSM_API}/trackpoints?bbox={w},{s},{e},{n}&page={page}")
            except Exception as exc:  # noqa: BLE001  (e.g. 429 Too Many Requests): keep the trails
                report["trace_error"] = f"public GPS traces stopped at page {page}: {exc}"
                break
            npts = gpx.count(b"<trkpt")
            if npts == 0:
                break
            f = tdir / f"osm_public_traces_p{page:02d}.gpx"
            f.write_bytes(gpx)
            pages.append(f)
            if npts < 5000:
                break
            time.sleep(1.0)        # be gentle with the OSM servers
        report["trace_pages"] = len(pages)
        if pages:
            idx = [t for t in load_index(area_dir) if t["kind"] != "osm"]
            save_index(area_dir, idx)
            for f in pages:
                import_files(area_dir, [f], kind="osm")
    (area_dir / "osm_info.json").write_text(json.dumps(dict(report, bbox=bbox,
                                                             attribution=gj["attribution"])), encoding="utf-8")
    return report


def osm_trail_mask(area_dir: Path, grid):
    p = area_dir / "osm_trails.geojson"
    if not p.exists():
        return None
    from rasterio.features import rasterize
    from shapely.geometry import shape
    from shapely.ops import transform as stransform
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, grid.crs, always_xy=True).transform
    fc = json.loads(p.read_text(encoding="utf-8"))
    shapes = [(stransform(tr, shape(f["geometry"])), 1) for f in fc["features"]
              if f["properties"].get("highway") != "track" or True]
    if not shapes:
        return None
    return rasterize(shapes, out_shape=grid.shape, transform=grid.transform, all_touched=True, fill=0, dtype="uint8") > 0
